"""Portable checks on Linux release inputs. The DEB itself needs an X11 host."""
from pathlib import Path
import runpy
import tempfile
import unittest


builder = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'packaging/linux_deb.py'))


class LinuxPackageTests(unittest.TestCase):
    def test_native_features_have_required_runtime_files(self):
        include = builder['include']
        for name in ('PySide6/QtNetwork.abi3.so', 'shiboken6/Shiboken.abi3.so',
                     'PySide6/Qt/plugins/platforms/libqxcb.so',
                     'PySide6/Qt/plugins/platforminputcontexts/libibusplatforminputcontextplugin.so',
                     'PySide6/Qt/plugins/imageformats/libqwebp.so',
                     'PySide6/Qt/translations/qtbase_zh_CN.qm'):
            self.assertTrue(include(name), name)
        for name in ('PySide6/QtTest.abi3.so', 'PySide6/Qt/plugins/platforms/libqvnc.so',
                     'PySide6/Qt/plugins/sqldrivers/libqsqlmysql.so', 'local/profile/private-key.pem'):
            self.assertFalse(include(name), name)
        for package in ('libxcb-cursor0', 'libxtst6', 'python3-cryptography', 'libxkbregistry0'):
            self.assertIn(package, builder['DEPENDS'].split(', '))

    def test_debug_paths_do_not_shift_offsets_or_change_loader_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'example.so'
            before = b'\x00/opt/runtime/lib\x00'
            after = b'\x00$ORIGIN/lib\x00'
            source = b'qtbase-everywhere-src-6.7.3/src/widgets/widgets/qdatetimeedit.cpp'
            original = before + b'/build/root/' + source + after
            lib.write_bytes(original)
            builder['normalize_qt_sources'](lib)
            result = lib.read_bytes()
            self.assertEqual(len(result), len(original))
            self.assertTrue(result.startswith(before + source + b'\x00'))
            self.assertTrue(result.endswith(after))
            self.assertNotIn(b'/build/root', result)
