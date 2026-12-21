"""Bounded file offers and private, transactional receive staging."""
from dataclasses import dataclass, field
import hashlib
from io import BytesIO
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import threading
import time
import unicodedata
import uuid

CHUNK = 256 * 1024
MAX_ENTRIES = 10000
MAX_BYTES = 64 * 1024**3
MAX_IMAGE_BYTES = 32 * 1024**2
OFFER_TTL = 30 * 60
ID = re.compile(r"^[0-9a-f]{32}$")
RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", re.I)


class TransferError(Exception):
    pass


class Cancelled(TransferError):
    pass


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled("传输已取消")


def valid_path(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise TransferError("文件路径不合法")
    parts = value.split("/")
    if any(p in ("", ".", "..") or p.endswith((" ", ".")) or
           any(ord(c) < 32 or c in '\\:*?"<>|\x7f' for c in p) or RESERVED.match(p)
           for p in parts):
        raise TransferError("文件名不能安全地在三系统之间使用")
    if PurePosixPath(value).is_absolute():
        raise TransferError("不接受绝对路径")
    return parts


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, stat.S_IMODE(info.st_mode))


@dataclass
class Offer:
    manifest: dict
    sources: dict
    stamps: dict
    expires: float
    image: bytes = b""
    tree: dict = field(default_factory=dict)
    child_counts: dict = field(default_factory=dict)

    def open_file(self, entry_id):
        if self.image:
            if time.monotonic() > self.expires or entry_id != self.manifest["entries"][0]["id"]:
                raise TransferError("复制的图片已过期，请重新复制")
            return BytesIO(self.image)
        if time.monotonic() > self.expires or entry_id not in self.sources:
            raise TransferError("复制的文件已过期，请重新复制")
        fd = os.open(self.sources[entry_id], os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        handle = os.fdopen(fd, "rb")
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or stamp(info) != self.stamps[entry_id]:
            handle.close()
            raise TransferError("源文件已改变，请重新复制")
        return handle

    def file_size(self, entry_id):
        return len(self.image) if self.image else self.stamps[entry_id][2]


def build_image_offer(image):
    if not 0 < len(image) <= MAX_IMAGE_BYTES or not image.startswith(b"\x89PNG\r\n\x1a\n"):
        raise TransferError("图片无效或超过 32 MiB")
    name = "图片.png"
    entry = {"id": uuid.uuid4().hex, "path": name, "kind": "file", "size": len(image),
             "sha256": hashlib.sha256(image).hexdigest()}
    manifest = {"version": 1, "id": uuid.uuid4().hex, "roots": [name],
                "entries": [entry], "total_bytes": len(image), "clipboard_image": True}
    return Offer(manifest, {}, {}, time.monotonic() + OFFER_TTL, image)


def build_offer(paths, cancel=None, stream_digest=False):
    entries, sources, stamps, roots, names = [], {}, {}, [], set()
    tree, child_counts = {}, {}
    total = 0

    def visit(path, relative):
        nonlocal total
        check_cancel(cancel)
        valid_path(relative)
        canonical = unicodedata.normalize("NFD", relative).casefold()
        if canonical in names:
            raise TransferError("文件名在大小写或 Unicode 规范化后冲突")
        names.add(canonical)
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)):
            raise TransferError("初版不传输符号链接，请选择实际文件")
        if len(entries) >= MAX_ENTRIES:
            raise TransferError("单次复制最多包含 10000 个文件和目录")
        item = {"id": uuid.uuid4().hex, "path": relative}
        tree[relative] = (str(path), stat.S_IFMT(info.st_mode), stamp(info))
        if stat.S_ISDIR(info.st_mode):
            item["kind"] = "directory"
            entries.append(item)
            children = sorted(path.iterdir(), key=lambda p: p.name)
            child_counts[relative] = len(children)
            for child in children:
                visit(child, relative + "/" + child.name)
        elif stat.S_ISREG(info.st_mode):
            total += info.st_size
            if total > MAX_BYTES:
                raise TransferError("初版单次复制上限为 64 GiB")
            if not stream_digest:
                digest = hashlib.sha256()
                fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(fd, "rb") as handle:
                    if stamp(os.fstat(handle.fileno())) != stamp(info):
                        raise TransferError("源文件在准备期间发生变化")
                    while True:
                        check_cancel(cancel)
                        chunk = handle.read(CHUNK)
                        if not chunk:
                            break
                        digest.update(chunk)
                    if stamp(os.fstat(handle.fileno())) != stamp(info):
                        raise TransferError("源文件在准备期间发生变化")
                item['sha256'] = digest.hexdigest()
            item.update(kind="file", size=info.st_size,
                        executable=os.name != "nt" and bool(info.st_mode & stat.S_IXUSR))
            entries.append(item)
            sources[item["id"]] = str(path)
            stamps[item["id"]] = stamp(info)
        else:
            raise TransferError("只能复制普通文件和目录")

    for value in paths:
        path = Path(os.path.abspath(value))
        if not path.name:
            raise TransferError("不能复制整个磁盘根目录")
        roots.append(path.name)
        visit(path, path.name)
    if not roots:
        raise TransferError("没有选中文件")
    manifest = {"version": 1, "id": uuid.uuid4().hex, "roots": roots,
                "entries": entries, "total_bytes": total}
    if stream_digest:
        manifest['stream_digest'] = True
    return Offer(manifest, sources, stamps, time.monotonic() + OFFER_TTL, tree=tree, child_counts=child_counts)


def validate_manifest(data, allow_stream_digest=False):
    if (not isinstance(data, dict) or data.get("version") != 1 or
            not isinstance(data.get("id"), str) or not ID.fullmatch(data["id"])):
        raise TransferError("不支持的文件清单")
    stream_digest = data.get('stream_digest', False)
    if type(stream_digest) is not bool or (stream_digest and not allow_stream_digest):
        raise TransferError('不支持的拖放校验方式')
    entries, roots = data.get("entries"), data.get("roots")
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_ENTRIES:
        raise TransferError("文件清单超出限制")
    if not isinstance(roots, list) or not 1 <= len(roots) <= MAX_ENTRIES:
        raise TransferError("没有有效的顶层文件")
    if any(not isinstance(r, str) or len(valid_path(r)) != 1 for r in roots):
        raise TransferError("顶层文件不合法")
    root_set = set(roots)
    if len(root_set) != len(roots):
        raise TransferError("顶层文件重复")
    names, ids, known, total = set(), set(), {}, 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise TransferError("文件清单格式错误")
        relative = entry.get("path")
        parts = valid_path(relative)
        key = unicodedata.normalize("NFD", relative).casefold()
        ident = entry.get("id")
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in ids or key in names:
            raise TransferError("文件清单包含重复或无效对象")
        ids.add(ident)
        names.add(key)
        if parts[0] not in root_set:
            raise TransferError("文件不属于本次复制范围")
        if len(parts) > 1 and known.get("/".join(parts[:-1])) != "directory":
            raise TransferError("缺少目录或目录层次不合法")
        kind = entry.get("kind")
        if kind == "file":
            size = entry.get("size")
            has_digest = re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256", "")))
            if type(size) is not int or size < 0 or (not stream_digest and not has_digest):
                raise TransferError("文件大小或校验值不合法")
            if "executable" in entry and type(entry["executable"]) is not bool:
                raise TransferError("文件权限标记不合法")
            total += size
        elif kind != "directory":
            raise TransferError("文件类型不支持")
        known[relative] = kind
    if total > MAX_BYTES or type(data.get("total_bytes")) is not int or total != data["total_bytes"]:
        raise TransferError("传输总量不合法")
    if any(r not in known for r in roots):
        raise TransferError("缺少顶层文件")
    if "clipboard_image" in data and (
            data["clipboard_image"] is not True or len(entries) != 1 or
            entries[0]["kind"] != "file" or not roots[0].lower().endswith(".png") or
            not 0 < total <= MAX_IMAGE_BYTES):
        raise TransferError("图片剪贴板清单无效")
    return data


def receive_offer(manifest, fetch_file, cache, cancel=None, progress=None, allow_stream_digest=False):
    manifest = validate_manifest(manifest, allow_stream_digest)
    stream_digest = manifest.get('stream_digest', False)
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    if shutil.disk_usage(cache).free < manifest["total_bytes"] + 16 * 1024**2:
        raise TransferError("接收端磁盘空间不足")
    ident = uuid.uuid4().hex
    staging, completed = cache / (ident + ".part"), cache / ident
    staging.mkdir(mode=0o700)
    received = 0
    try:
        for entry in manifest["entries"]:
            check_cancel(cancel)
            target = staging.joinpath(*valid_path(entry["path"]))
            if entry["kind"] == "directory":
                target.mkdir(mode=0o700)
                continue
            digest, written = hashlib.sha256(), 0
            with fetch_file(entry) as response, target.open("xb") as handle:
                os.chmod(target, 0o600)
                while written < entry['size']:
                    check_cancel(cancel)
                    chunk = response.read(min(CHUNK, entry["size"] - written))
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > entry["size"]:
                        raise TransferError("接收的数据超过声明大小")
                    handle.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    if progress:
                        progress(received, manifest["total_bytes"])
                check_cancel(cancel)
                valid = (response.read(32) == digest.digest() if stream_digest else
                         digest.hexdigest() == entry['sha256'])
                if written != entry["size"] or not valid or response.read(1):
                    raise TransferError("文件不完整或校验不一致，未发布到剪贴板")
                handle.flush()
                if os.name != "nt" and entry.get("executable", False):
                    os.fchmod(handle.fileno(), 0o700)
                os.fsync(handle.fileno())
        check_cancel(cancel)
        staging.rename(completed)
        return [completed / name for name in manifest["roots"]]
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
