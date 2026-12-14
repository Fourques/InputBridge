"""The source artifact must work without files from a developer checkout."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

from inputbridge import __version__


class SourceReleaseTests(unittest.TestCase):
    def test_archive_documents_and_preview(self):
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / 'package'
            subprocess.run([sys.executable, 'packaging/build.py', 'source', '--out', str(dest)],
                           check=True, cwd=project, timeout=45, capture_output=True)
            for row in (dest / 'SHA256SUMS').read_text().splitlines():
                sha, name = row.split('  ', 1)
                self.assertEqual(sha, hashlib.sha256((dest / name).read_bytes()).hexdigest())
            root = dest / f'InputBridge-{__version__}-source'
            names = set((dest / 'source-files.txt').read_text().splitlines())
            with tarfile.open(dest / (root.name + '.tar.gz')) as archive:
                self.assertEqual(names, {p.name.split('/', 1)[1] for p in archive if p.isfile()})
            for name in names:
                self.assertFalse(set(Path(name).parts) & {'local', '.git', '.venv', '__pycache__'}, name)
                self.assertNotIn(Path(name).suffix, {'.pem', '.p12', '.key', '.log', '.pfx'}, name)
                if not name.endswith('.md') or name.startswith(('third_party/', 'native/')):
                    continue
                doc = root / name
                links = re.findall(r'(?:\]\(|(?:href|src|srcset)=")([^")\s]+)', doc.read_text(encoding='utf-8'))
                for link in links:
                    parts = urlsplit(link)
                    if not parts.scheme and parts.path:
                        target = (doc.parent / unquote(parts.path)).resolve()
                        self.assertTrue(target.is_relative_to(root.resolve()) and target.exists(), (name, link))

            env = dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONDONTWRITEBYTECODE='1')
            env.pop('PYTHONPATH', None)
            cmd = [sys.executable, '-m', 'inputbridge']
            self.assertEqual(subprocess.check_output(cmd + ['--version'], cwd=root, env=env,
                                                    text=True).strip(), f'InputBridge {__version__}')
            picture = dest / 'preview.png'
            profile = dest / 'untouched'
            subprocess.run(cmd + ['--preview', str(picture), '--profile', str(profile)],
                           cwd=root, env=env, timeout=45, check=True)
            self.assertTrue(picture.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertFalse(profile.exists())
