"""Make local distribution candidates from the output of build.py. Never install or publish."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from build import VERSION, PROJECT, file_hash, run

RUNTIME_SHA = '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46'


def disk_image(app, dest):
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise SystemExit('Build the disk image on Apple Silicon')
    run('codesign', '--verify', '--deep', '--strict', app)
    if subprocess.check_output(['plutil', '-extract', 'InputBridgeVersion', 'raw',
                                app / 'Contents/Info.plist'], text=True).strip() != VERSION:
        raise SystemExit('Unexpected application version')
    output = dest / f'InputBridge-{VERSION}-macos-arm64-local.dmg'
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp)
        run('ditto', app, stage / 'InputBridge.app')
        (stage / 'Applications').symlink_to('/Applications')
        run('hdiutil', 'create', '-fs', 'HFS+', '-volname', 'InputBridge',
            '-srcfolder', stage, '-format', 'UDZO', output)
    run('hdiutil', 'verify', output)
    return [output]


def linux(build, dest, runtime, sysroot):
    if sys.platform != 'linux' or platform.machine() != 'x86_64':
        raise SystemExit('Build on Linux x86_64')
    if not runtime or file_hash(runtime) != RUNTIME_SHA:
        raise SystemExit('Supply the verified AppImage x86_64 runtime')
    # Keep the UI and native core Qt loaders isolated after freezing.
    env = dict(os.environ, INPUTBRIDGE_PACKAGE_ENGINE_DIR=str(build / 'engine'),
               INPUTBRIDGE_PACKAGE_DESKFLOW_SOURCE=str(build / 'deskflow-checkout'))
    if not (build / 'engine/inputbridge-core').is_file():
        raise SystemExit('Missing input core')
    if not (build / 'deskflow-checkout/LICENSE.InputBridge-MIT.txt').is_file():
        raise SystemExit('Missing input core licenses')
    run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', dest / 'dist',
        '--workpath', dest / 'tmp', PROJECT / 'packaging/macos.spec', cwd=PROJECT, env=env)
    app = dest / 'dist/InputBridge'
    shutil.copytree(build / 'engine', app / '_internal/engine', symlinks=True)
    # XCB loads the cursor helper lazily. It must be visible to both independent
    # Qt runtimes, including when the host only has the X11 base packages.
    lib = 'libxcb-cursor.so.0'
    cursor = sysroot / 'usr/lib/x86_64-linux-gnu' / lib
    notice = sysroot / 'usr/share/doc/libxcb-cursor0/copyright'
    if not cursor.is_file() or not notice.is_file():
        raise SystemExit('Install libxcb-cursor0 in the build sysroot, including its copyright file')
    internal = app / '_internal'
    for folder in (internal, internal/'engine/qt/lib'):
        shutil.copy2(cursor, folder/lib)
    shutil.copy2(notice, internal/'licenses/libxcb-cursor0.txt')
    for folder, plugin in [(internal/'engine/qt','libqxcbInputBridge.so'),
                           (internal/'PySide6/Qt','libqxcb.so')]:
        check_env = dict(os.environ)
        check_env.pop('LD_LIBRARY_PATH',None)
        if folder.parent == internal/'PySide6':
            check_env['LD_LIBRARY_PATH'] = str(internal)
        deps = subprocess.check_output(['ldd',folder/'plugins/platforms'/plugin],env=check_env,text=True)
        if 'not found' in deps:
            raise SystemExit(deps)
    if subprocess.check_output([app / 'InputBridge', '--version'], text=True).strip() != 'InputBridge ' + VERSION:
        raise SystemExit('Unexpected app version')
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    run(app / 'InputBridge', '--language', 'en', '--preview', dest / 'preview.png', env=env)
    run(app / '_internal/engine/inputbridge-core', '--version', env=env)
    from PySide6.QtWidgets import QApplication
    sys.path.insert(0, str(PROJECT))
    from inputbridge.art import mark
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    gui = QApplication([])
    name = f'InputBridge-{VERSION}-linux-amd64-local'
    desktop = """[Desktop Entry]
Name=InputBridge
Comment=Share a keyboard, mouse and files over the local network
Comment[zh_CN]=在局域网中共享键鼠和文件
Type=Application
Exec=inputbridge
Icon=inputbridge
Terminal=false
Categories=Utility;Network;
"""
    root = dest / 'AppDir'
    root.mkdir()
    app.rename(root / 'app')
    (root / 'AppRun').write_text('#!/bin/sh\nexec "$(dirname "$0")/app/InputBridge" "$@"\n')
    (root / 'AppRun').chmod(0o755)
    if not mark(256).save(str(root / 'inputbridge.png')):
        raise SystemExit('Could not render icon')
    (root / '.DirIcon').symlink_to('inputbridge.png')
    (root / 'inputbridge.desktop').write_text(desktop)
    squash = dest / 'payload.squashfs'
    run('mksquashfs', root, squash, '-noappend', '-all-root', '-no-xattrs', '-comp', 'gzip',
        '-processors', '4', '-no-progress')
    image = dest / (name + '.AppImage')
    with image.open('xb') as stream:
        for component in (runtime, squash):
            with component.open('rb') as src:
                shutil.copyfileobj(src, stream)
    image.chmod(0o755)
    debroot = dest / 'debian'
    for directory in ('DEBIAN', 'opt', 'usr/bin', 'usr/share/applications',
                      'usr/share/icons/hicolor/256x256/apps'):
        (debroot / directory).mkdir(parents=True, exist_ok=True)
    shutil.copytree(root / 'app', debroot / 'opt/inputbridge', symlinks=True)
    (debroot / 'usr/bin/inputbridge').symlink_to('/opt/inputbridge/InputBridge')
    shutil.copy2(root / 'inputbridge.desktop', debroot / 'usr/share/applications')
    shutil.copy2(root / 'inputbridge.png', debroot / 'usr/share/icons/hicolor/256x256/apps')
    (debroot / 'DEBIAN/control').write_text(f"""Package: inputbridge
Version: {VERSION.replace('.dev','~dev')}
Architecture: amd64
Section: utils
Priority: optional
Maintainer: InputBridge <207014765+Fourques@users.noreply.github.com>
Depends: libc6 (>= 2.35), libstdc++6, libssl3, libx11-6, libxtst6, libxi6, libxrandr2, libxinerama1, libxext6, libxkbcommon-x11-0, libxkbregistry0, libx11-xcb1, libxcb-xfixes0, libxcb-sync1, libxcb-xinerama0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0, libxcb-randr0, libxcb-xkb1, libxcb-render-util0, libxcb-image0, libgl1, libegl1, libdbus-1-3, libfontconfig1
Homepage: https://github.com/Fourques/InputBridge
Description: Share keyboard, mouse and files on a LAN (X11 local build)
""")
    deb = dest / (name + '.deb')
    run('dpkg-deb', '--root-owner-group', '-Zgzip', '--build', debroot, deb)
    return [deb, image]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('build', type=Path, help='Output directory of a native build')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--runtime', type=Path, help='Pinned AppImage runtime (Linux only)')
    p.add_argument('--sysroot', type=Path, default=Path('/'), help='Linux root with libxcb-cursor0')
    args = p.parse_args()
    dest = args.out.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    build = args.build.resolve()
    artifacts = (disk_image(build / 'dist/InputBridge.app', dest) if sys.platform == 'darwin'
                 else linux(build, dest, args.runtime, args.sysroot.resolve()))
    (dest / 'SHA256SUMS').write_text(''.join(f'{file_hash(f)}  {f.name}\n' for f in artifacts))


if __name__ == '__main__':
    main()
