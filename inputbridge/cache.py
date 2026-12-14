"""Only evict complete, unchanged snapshots we created and released."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import stat
import time
import uuid

from .files import ID, MAX_ENTRIES
from .security import atomic_json

DAY = 86400
SOFT_LIMIT = 4 * 1024**3


def fingerprint(folder):
    """No file content reads. Refuse links, extra mounts or unexpected changes."""
    root = folder.lstat()
    if not stat.S_ISDIR(root.st_mode):
        raise ValueError('not a directory')
    digest = hashlib.sha256()
    total = 0
    queue = [folder]
    count = 0
    while queue:
        path = queue.pop()
        info = path.lstat()
        if info.st_dev != root.st_dev or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('external volume or junction')
        if stat.S_ISDIR(info.st_mode):
            queue.extend(sorted(path.iterdir()))
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            total += info.st_size
        else:
            raise ValueError('unexpected cache entry')
        count += 1
        if count > MAX_ENTRIES+1:
            raise ValueError('oversize tree')
        # Moving the top-level folder to quarantine changes its ctime.
        record = (str(path.relative_to(folder)), info.st_mode, info.st_ino, info.st_size,
                  info.st_mtime_ns, info.st_ctime_ns if path != folder else None)
        digest.update(json.dumps(record).encode())
    return digest.hexdigest(), total


class Cache:
    def __init__(self, profile):
        self.root = Path(profile).absolute() / 'cache'
        self.index = self.root.parent / 'cache-index'
        self.last_run = 0

    def record(self, paths, pending=False):
        # Call before exposing the received paths to native applications.
        try:
            folder = Path(paths[0]).absolute().parent
            if (self.root.is_symlink() or self.index.is_symlink() or folder.parent != self.root
                    or not ID.fullmatch(folder.name)):
                return
            self.index.mkdir(mode=0o700, exist_ok=True)
            digest, size = fingerprint(folder)
            atomic_json(self.index / (folder.name + ('.pending' if pending else '.json')),
                        dict(digest=digest, size=size, created=time.time()))
        except (OSError, ValueError, IndexError):
            return  # Never turn a successful receive into a failure.

    def release(self, paths):
        try:
            folder = Path(paths[0]).absolute().parent
            if folder.parent == self.root and ID.fullmatch(folder.name) and not self.index.is_symlink():
                (self.index / (folder.name + '.pending')).rename(self.index / (folder.name + '.json'))
        except (OSError, IndexError):
            pass

    def collect(self, protected=(), now=None, limit=SOFT_LIMIT):
        now = time.time() if now is None else now
        if not self.index.is_dir() or self.index.is_symlink() or self.root.is_symlink():
            return 0
        pinned = set()
        for item in protected:
            try:
                pinned.add(Path(item).resolve().relative_to(self.root.resolve()).parts[0])
            except (IndexError, ValueError, OSError, RuntimeError):
                continue
        entries = []
        for marker in self.index.glob('*.json'):
            if not ID.fullmatch(marker.stem) or marker.is_symlink():
                continue
            try:
                meta = json.loads(marker.read_text())
                if not isinstance(meta, dict) or type(meta.get('size')) is not int or meta['size'] < 0:
                    continue
                if type(meta.get('created')) not in (int, float) or not isinstance(meta.get('digest'), str):
                    continue
                if not math.isfinite(meta['created']) or not 0 < meta['created'] <= now:
                    continue
                entries.append((meta['created'], marker, meta['size'], meta['digest']))
            except (OSError, ValueError, OverflowError):
                continue
        total = sum(row[2] for row in entries)
        removed = 0
        for created, marker, size, digest in sorted(entries):
            age = now - created
            if marker.stem in pinned or age < DAY or (age < 7*DAY and total <= limit):
                continue
            folder = self.root / marker.stem
            hold = self.root / ('.evict-' + uuid.uuid4().hex)
            try:
                if fingerprint(folder) != (digest, size):
                    continue
                folder.rename(hold)
                try:
                    if fingerprint(hold) != (digest, size):
                        continue
                    shutil.rmtree(hold)
                finally:
                    if hold.exists() and not folder.exists():
                        hold.rename(folder)
                marker.unlink()
                total -= size
                removed += size
            except (OSError, ValueError):
                continue
        return removed
