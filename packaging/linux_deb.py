"""Assemble an amd64 Ubuntu DEB from a Linux build and two verified wheels."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import tempfile
import zipfile

WHEELS = {
    'PySide6_Essentials-6.7.3-cp39-abi3-manylinux_2_28_x86_64.whl':
        'cda6fd26aead48f32e57f044d18aa75dc39265b49d7957f515ce7ac3989e7029',
    'shiboken6-6.7.3-cp39-abi3-manylinux_2_28_x86_64.whl':
        'f0852e5781de78be5b13c140ec4c7fb9734e2aaf2986eb2d6a224363e03efccc',
}
PLUGINS = {
    'platforms/libqxcb.so', 'platforms/libqoffscreen.so',
    'platforminputcontexts/libcomposeplatforminputcontextplugin.so',
    'platforminputcontexts/libibusplatforminputcontextplugin.so',
    *(f'imageformats/libq{x}.so' for x in ('jpeg', 'gif', 'ico', 'svg', 'tiff', 'webp')),
}
LIBS = {f'libQt6{x}.so.6' for x in ('Core','DBus','Network','Gui','Widgets','Svg','XcbQpa')}
LIBS.update(('libicudata.so.73','libicui18n.so.73','libicuuc.so.73'))
DEPENDS = """python3 (>= 3.10), python3 (<< 3.13), python3-cryptography, procps,
libc6 (>= 2.35), libstdc++6, libssl3, libx11-6, libxtst6, libxi6, libxrandr2,
libxinerama1, libxext6, libxkbcommon-x11-0, libxkbregistry0, libx11-xcb1,
libxcb-xfixes0, libxcb-sync1, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1,
libxcb-shape0, libxcb-randr0, libxcb-xkb1, libxcb-render-util0, libxcb-image0,
libgl1, libegl1, libdbus-1-3, libfontconfig1, libglib2.0-0, libxrender1,
libsm6, libice6, libxkbcommon0, libzstd1, zlib1g, libgssapi-krb5-2""".replace('\n', ' ')

DESKTOP = """[Desktop Entry]
Name=InputBridge
Comment=Share a keyboard, mouse and clipboard over a LAN
Comment[zh_CN]=在局域网内共享键鼠和剪贴板
Type=Application
Exec=/usr/bin/inputbridge
Icon=inputbridge
Terminal=false
Categories=Utility;Network;
"""
LAUNCH = """#!/usr/bin/python3 -IB
import os
import sys
from pathlib import Path
sys.path.insert(0, '/opt/inputbridge')
from inputbridge.__main__ import main
profile = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'inputbridge'
sys.argv[1:1] = ['--profile', str(profile)]
sys.exit(main())
"""


def include(name):
    if name.startswith('PySide6/Qt/plugins/'):
        return name.split('plugins/', 1)[1] in PLUGINS
    if name.startswith('PySide6/Qt/lib/'):
        return name.rsplit('/', 1)[-1] in LIBS
    if name == 'PySide6/Qt/translations/qtbase_zh_CN.qm':
        return True
    if name.count('/') != 1 or name.split('/')[0] not in ('shiboken6','PySide6'):
        return False
    return name.endswith('.py') or name.split('/')[1] in {
        'libpyside6.abi3.so.6.7', 'libshiboken6.abi3.so.6.7', 'Shiboken.abi3.so',
        'QtCore.abi3.so', 'QtGui.abi3.so', 'QtWidgets.abi3.so', 'QtNetwork.abi3.so'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_qt_sources(path):
    """Keep __FILE__ diagnostics relative without relocating any ELF offsets."""
    data = path.read_bytes()
    pattern = rb'(?<=\x00)/[ -~]+?/(qtbase-everywhere-src-6\.7\.3/src/widgets/widgets/q(?:datetimeedit|abstractspinbox)\.cpp)(?=\x00)'
    normalized = re.sub(pattern, lambda m: m[1].ljust(len(m[0]), b'\x00'), data)
    if normalized != data:
        path.write_bytes(normalized)


def package(args, root):
    build = args.build.resolve()
    info = json.loads((build/'build-info.json').read_text())
    version = info['version']
    if info['mode'] != 'linux' or info['architecture'] != 'x86_64' or info['qt_sdk'] != '6.7.3':
        raise SystemExit('Expected a Linux x86_64 build with Qt 6.7.3')
    stage = build / f'InputBridge-{version}-linux-x86_64'
    if runpy.run_path(str(stage/'inputbridge/__init__.py'))['__version__'] != version:
        raise SystemExit('Version mismatch')
    engine = stage/'local/engine'
    meta = json.loads((engine/'qt/inputbridge-engine-qt.json').read_text())
    if meta['mimetype_database'] is not False or meta['qt_version'] != info['qt_sdk']:
        raise SystemExit('Expected the private, MIME-disabled runtime')
    app = root/'opt/inputbridge'
    docs = root/'usr/share/doc/inputbridge'
    for d in (app/'inputbridge', docs, root/'DEBIAN', root/'usr/bin',
              root/'usr/share/applications', root/'usr/share/icons/hicolor/256x256/apps'):
        d.mkdir(parents=True)
    for f in (stage/'inputbridge').glob('*.py'):
        shutil.copyfile(f, app/'inputbridge'/f.name)
    for name in ['inputbridge-core','qt.conf','qt/inputbridge-engine-qt.json',
                 *('qt/'+n for n in meta['runtime_files'])]:
        if name.startswith('/') or '..' in Path(name).parts:
            raise SystemExit('Invalid runtime path')
        out = app/'local/engine'/name
        out.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(engine/name, out)
    normalize_qt_sources(app/'local/engine/qt/lib/libQt6WidgetsInputBridge.so.6')
    for name, sha in WHEELS.items():
        file = args.wheels / name
        if digest(file) != sha:
            raise SystemExit('Invalid wheel: '+name)
        with zipfile.ZipFile(file) as z:
            for path in z.namelist():
                if include(path):
                    z.extract(path, app)
    shutil.copytree(stage/'licenses/DeskflowCore', docs/'DeskflowCore')
    shutil.copytree(stage/'third_party', docs/'third_party')
    shutil.copyfile(stage/'LICENSE', docs/'copyright')
    if digest(args.icu_license) != 'f3005e195ff74d8812cc1f182a1c446fab678d70a10e3dada497585befee5416':
        raise SystemExit('Expected the ICU 73.2 license')
    shutil.copyfile(args.icu_license, docs/'ICU.txt')
    shutil.copyfile(Path(__file__).resolve().parents[1]/'THIRD_PARTY_NOTICES.md',docs/'THIRD_PARTY_NOTICES.md')
    (root/'usr/bin/inputbridge').write_text(LAUNCH)
    (root/'usr/share/applications/inputbridge.desktop').write_text(DESKTOP)
    icon = root/'usr/share/icons/hicolor/256x256/apps/inputbridge.png'
    subprocess.run(['/usr/bin/python3','-B','-c',
        'from PySide6.QtWidgets import QApplication; from inputbridge.art import mark; '
        'app=QApplication([]); import sys; sys.exit(not mark(256).save(sys.argv[1]))',icon],
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',PYTHONPATH=str(app),PYTHONNOUSERSITE='1'),
        cwd=app,check=True)
    (root/'DEBIAN/control').write_text(f"""Package: inputbridge
Version: {version}-1
Architecture: amd64
Section: utils
Priority: optional
Maintainer: InputBridge <207014765+Fourques@users.noreply.github.com>
Depends: {DEPENDS}
Recommends: fonts-dejavu-core
Installed-Size: {sum((f.stat().st_size+1023)//1024 for f in root.rglob('*') if f.is_file())}
Homepage: https://fourques.github.io/InputBridge/
Description: Share a keyboard, mouse and clipboard across computers on X11
 Includes the input core, clipboard transfer and native file drag and drop.
""")
    for file in root.rglob('*'):
        if file.is_file() and ('.so' in file.name or file.name == 'inputbridge-core'):
            content = file.read_bytes()
            for base in (build, Path.home(), Path(__file__).resolve().parents[1]):
                if base != Path('/') and (str(base)+'/').encode() in content:
                    raise SystemExit('Local path in '+file.name)
        if file.is_symlink() or file.name in ('__pycache__', 'profile') or file.suffix in ('.pyc','.pem'):
            raise SystemExit('Unexpected package content: '+str(file))
        file.chmod(0o755 if file.is_dir() or file.name in ('inputbridge','inputbridge-core') else 0o644)
    root.chmod(0o755)
    target = args.out / f'InputBridge-{version}-linux-amd64.deb'
    subprocess.run(['dpkg-deb','--root-owner-group','-Zxz','-z5','--build',root,target],check=True)
    print(digest(target),target.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('build','wheels','icu-license','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        parser.error('Build on Linux x86_64')
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as scratch:
        package(args,Path(scratch))
