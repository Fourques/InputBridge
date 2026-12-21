from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = runpy.run_path(str(ROOT / 'packaging/appimage.py'))


class PortableDesktopTests(unittest.TestCase):
    def test_metadata_matches_desktop(self):
        xml = ET.fromstring(PACKAGE['META'])
        self.assertEqual(xml.findtext('id'), PACKAGE['ID'])
        self.assertEqual(xml.findtext('launchable'), PACKAGE['ID'] + '.desktop')
        self.assertIn('X11', ''.join(xml.itertext()))

    def test_portable_runtime_lock(self):
        files = {}
        for line in (ROOT / 'packaging/appimage-packages.txt').read_text().splitlines():
            sha, name = line.split()
            self.assertRegex(sha, r'^[a-f0-9]{64}$')
            self.assertEqual(Path(name).name, name)
            self.assertTrue(name.endswith('_amd64.deb'))
            package = name.split('_')[0]
            self.assertNotIn(package, files)
            files[package] = sha
        for required in ('python3.10-minimal', 'python3-cryptography', 'libxcb-cursor0', 'libxkbregistry0'):
            self.assertIn(required, files)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'runtime'
            bad.write_bytes(b'not the upstream runtime')
            with self.assertRaises(ValueError):
                PACKAGE['check'](bad, PACKAGE['RUNTIME'])
