"""Build the x86_64 portable desktop using a verified InputBridge DEB."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


RUNTIME = '617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46'
ID = 'io.github.Fourques.InputBridge'
LAUNCH = """#!/bin/sh
set -eu
root=$(dirname -- "$(readlink -f -- "$0")")
unset QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH PYTHONPATH PYTHONHOME
export LD_LIBRARY_PATH="$root/usr/lib/inputbridge"
exec "$root/usr/bin/python3.10" -IBS "$root/launch.py" "$@"
"""
BOOT = """import os
from pathlib import Path
import sys
root = Path(__file__).resolve().parent
sys.path[:0] = [str(root/'opt/inputbridge'), str(root/'usr/lib/python3/dist-packages')]
from inputbridge.__main__ import main
profile = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'inputbridge'
sys.argv[1:1] = ['--profile', str(profile)]
sys.exit(main())
"""
META = """<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>io.github.Fourques.InputBridge</id>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>GPL-3.0-or-later</project_license>
  <name>InputBridge</name>
  <summary>Share a keyboard, mouse and clipboard between computers</summary>
  <summary xml:lang="zh-CN">在多台电脑之间共享键鼠与剪贴板</summary>
  <description>
    <p>Move your pointer to the next screen and keep typing. Copy text, images and folders between paired computers on your local network.</p>
    <p>On Linux, use an X11 session. Drag files between Nautilus and Finder on a Mac. Windows supports file transfer through copy and paste.</p>
  </description>
  <launchable type="desktop-id">io.github.Fourques.InputBridge.desktop</launchable>
  <url type="homepage">https://fourques.github.io/InputBridge/</url>
  <url type="bugtracker">https://github.com/Fourques/InputBridge/issues</url>
  <provides><binary>inputbridge</binary></provides>
  <developer id="io.github.Fourques"><name>Fourques</name></developer>
  <content_rating type="oars-1.1"/>
  <releases><release version="@VERSION@" date="@DATE@"/></releases>
  <screenshots><screenshot type="default">
    <caption>Arrange a Linux workstation and a Mac</caption>
    <image>https://fourques.github.io/InputBridge/workspace-en.png</image>
  </screenshot></screenshots>
</component>
"""


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError('Wrong SHA-256 for ' + path.name)


def runtime_files(debs, usr, scratch):
    lock = Path(__file__).with_name('appimage-packages.txt')
    for line in lock.read_text().splitlines():
        checksum, name = line.split()
        if Path(name).name != name or not name.endswith('_amd64.deb'):
            raise ValueError(name)
        check(debs/name, checksum)
        subprocess.run(['dpkg-deb', '-x', debs/name, scratch], check=True)
    source = scratch/'usr'
    shutil.copy2(source/'bin/python3.10', usr/'bin/python3.10')
    lib = usr/'lib'
    # Only Python packages from the signed Ubuntu packages in the lockfile.
    for folder in ('python3.10', 'python3/dist-packages'):
        shutil.copytree(source/'lib'/folder, lib/folder, symlinks=True,
                        ignore=shutil.ignore_patterns('sitecustomize.py','__pycache__',
                            '_test*.so', '_xxtest*.so', '_ctypes_test*.so', 'nis.*.so', '_dbm.*.so',
                            '_sqlite3.*.so', 'readline.*.so', '_curses*.so', 'ossaudiodev.*.so'))
    private = lib/'inputbridge'
    private.mkdir()
    for file in (source/'lib/x86_64-linux-gnu').glob('*.so.*'):
        if file.is_symlink():
            shutil.copyfile(file.resolve(strict=True), private/file.name)
    notices = usr/'share/doc/inputbridge/Ubuntu'
    notices.mkdir()
    for file in (source/'share/doc').glob('*/copyright'):
        shutil.copyfile(file, notices/(file.parent.name+'.txt'))
    shutil.copyfile(lock, notices/lock.name)


def assemble(args, work):
    deb = args.deb.resolve()
    match = re.fullmatch(r'InputBridge-(\d+\.\d+\.\d+)-linux-amd64\.deb',deb.name)
    if not match:
        raise ValueError('Expected a versioned desktop DEB')
    version = match[1]
    check(deb, args.sha256)
    check(args.runtime, RUNTIME)
    root = work/'AppDir'
    subprocess.run(['dpkg-deb', '-x', deb, root], check=True)
    usr = root/'usr'
    (usr/'bin/inputbridge').unlink()
    runtime_files(args.packages, usr, work/'sysroot')
    for dep in ('runtime','musl','fuse','squashfuse','zlib','zstd'):
        file = args.licenses/(dep+'-license')
        if file.stat().st_size < 500:
            raise ValueError(file)
        shutil.copyfile(file, usr/'share/doc/inputbridge'/(dep+'.txt'))
    shutil.copyfile(Path(__file__).resolve().parents[1]/'THIRD_PARTY_NOTICES.md',
                    usr/'share/doc/inputbridge/THIRD_PARTY_NOTICES.md')
    (root/'AppRun').write_text(LAUNCH)
    (root/'AppRun').chmod(0o755)
    (root/'launch.py').write_text(BOOT)
    (usr/'bin/inputbridge').symlink_to('../../AppRun')
    desk = usr/'share/applications/inputbridge.desktop'
    text = desk.read_text().replace('Utility;Network;', 'Utility;').replace('Exec=/usr/bin/inputbridge','Exec=inputbridge').replace(
        'Icon=inputbridge', 'Icon='+ID)
    desk.unlink()
    desktop = ID+'.desktop'
    (usr/'share/applications'/desktop).write_text(text)
    shutil.copyfile(usr/'share/applications'/desktop,root/desktop)
    icon = usr/'share/icons/hicolor/256x256/apps/inputbridge.png'
    icon = icon.rename(icon.with_name(ID+'.png'))
    shutil.copyfile(icon, root/icon.name)
    (root/'.DirIcon').symlink_to(icon.name)
    meta = usr/'share/metainfo'/(ID+'.appdata.xml')
    meta.parent.mkdir()
    meta.write_text(META.replace('@VERSION@',version).replace('@DATE@',args.date))
    for file in root.rglob('*'):
        if file.is_symlink() and not file.resolve(strict=True).is_relative_to(root):
            raise ValueError(file)
        if not file.is_symlink():
            executable = file == root/'AppRun' or file.name in ('python3.10', 'inputbridge-core')
            file.chmod(0o755 if file.is_dir() or executable else 0o644)
        if file.name in ('__pycache__','profile','private-key.pem'):
            raise ValueError(file)
    root.chmod(0o755)
    subprocess.run(['desktop-file-validate', root/desktop],check=True)
    subprocess.run(['appstreamcli','validate','--no-net',meta],check=True)
    if subprocess.check_output([root/'AppRun','--version'],text=True).strip() != 'InputBridge '+version:
        raise ValueError('Wrong application version')
    payload = work/'payload.squashfs'
    subprocess.run(['mksquashfs',root,payload,'-noappend','-all-root','-no-xattrs',
                    '-comp','gzip','-processors','4','-no-progress'],check=True)
    out = args.out/f'InputBridge-{version}-x86_64.AppImage'
    with out.open('xb') as stream:
        for path in (args.runtime,payload):
            with path.open('rb') as source:
                shutil.copyfileobj(source,stream)
    out.chmod(0o755)
    print(hashlib.sha256(out.read_bytes()).hexdigest(),out.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('deb','runtime','packages','licenses','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--sha256',required=True,help='SHA-256 of the input DEB')
    parser.add_argument('--date',required=True,help='Release date in ISO format')
    options = parser.parse_args()
    options.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=options.out.resolve()) as folder:
        assemble(options,Path(folder))
