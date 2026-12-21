# InputBridge setup

[English overview](../README.md) · [中文安装指南](Installation.md) · [Source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

- **Files and images only:** use [Homebrew on Apple Silicon](#homebrew-on-apple-silicon) or [Python on macOS and Linux](#1-preview-the-workspace).
- **Windows x64** · Follow [Windows setup](Windows.md) for the desktop app or the PowerShell file-sharing commands.
- **Ubuntu 22.04 / 24.04 amd64** · [Choose DEB or AppImage](#ubuntu-x11) on an X11 session.
- **macOS and other Linux X11 setups:** [build the desktop app](#3-build-for-keyboard-mouse-and-drag-and-drop) for keyboard, mouse, text and native file drag and drop.

InputBridge follows the system language. Run with `--language en` or `--language zh` to override it.

For the source release, choose **InputBridge-0.2.2-source.tar.gz**. It contains the desktop app, tests, native integration sources and build scripts. The two Deskflow archives are not installers. Windows users can [install the desktop app](Windows.md) directly. The installer is unsigned.

<a id="ubuntu-2204"></a>

## Ubuntu X11

**Ubuntu 22.04 / 24.04 · x86_64**. Choose **Ubuntu on Xorg** at login. Confirm `echo "$XDG_SESSION_TYPE"` prints `x11`. Both packages include input sharing, clipboard and native drag and drop. Quit the previous instance and choose one format. Downloads are unsigned. Save the matching checksum file beside the download.

### DEB · Install to Applications

[Download DEB](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-linux-amd64.deb) · [SHA256SUMS-linux](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS-linux)

```sh
grep -F '  InputBridge-0.2.2-linux-amd64.deb' SHA256SUMS-linux | sha256sum -c - &&
sudo apt install ./InputBridge-0.2.2-linux-amd64.deb
```

Launch InputBridge from Applications. Remove it with `sudo apt remove inputbridge`.

### AppImage · Run without installing

[Download AppImage](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-x86_64.AppImage) · [SHA256SUMS-appimage](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS-appimage)

```sh
grep -F '  InputBridge-0.2.2-x86_64.AppImage' SHA256SUMS-appimage | sha256sum -c - &&
chmod +x InputBridge-0.2.2-x86_64.AppImage &&
./InputBridge-0.2.2-x86_64.AppImage
```

Run as your regular user. If mounting is unavailable, append `--appimage-extract-and-run` to the launch command. Quit and delete the AppImage to remove it.

[Pair both computers](#2-pair-two-computers). Both formats keep device data in `${XDG_DATA_HOME:-$HOME/.local/share}/inputbridge`. They leave custom profiles and login items untouched.

## Homebrew on Apple Silicon

The [project tap](https://github.com/Fourques/homebrew-inputbridge) provides file and image clipboard sharing only. For input and drag, skip this step and [build the desktop app](#3-build-for-keyboard-mouse-and-drag-and-drop). Quit other InputBridge instances first.

```sh
brew tap fourques/inputbridge
brew install fourques/inputbridge/inputbridge
inputbridge
```

For a previous tap installation, quit the app and run `brew update && brew upgrade fourques/inputbridge/inputbridge`.

Separate profile directory `~/Library/Application Support/InputBridge Files`.

## 1. Preview the workspace

Use a graphical Mac or Linux desktop with Python 3.11. From the extracted source directory, run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m inputbridge --version
.venv/bin/python -m inputbridge --preview local/preview.png
```

Open `local/preview.png`. This renders the actual UI with example devices in a temporary profile. It does not read your clipboard, connect to peers, or start the input core. To verify real transfers without a second computer, run `.venv/bin/python scripts/smoke_two_nodes.py`. The check pairs two local processes and compares the files in both directions.

## 2. Pair two computers

Connect both computers to a trusted private LAN. Start the app on each desktop. For a Python setup, run `.venv/bin/python -m inputbridge` on macOS or Linux, or [use PowerShell on Windows](Windows.md#file-sharing).

1. On the computer with the keyboard, click **Add device** or **+**, then **Copy invite**. Send the invite privately to the other computer. Each invite works once for ten minutes.
2. On the other computer, open **Add device**, paste the invite and choose **Connect**. Check that **File sharing** is on at both ends.
3. Copy a test file in Explorer, Finder or Nautilus. Wait for the transfer to finish, then paste in an empty folder on the other computer. Use **Ctrl+C / Ctrl+V** on Windows and Linux, or **⌘C / ⌘V** on macOS.

For keyboard and mouse sharing, [connect the desktop apps](#connect-the-desktop-apps).

The file channel is independent of input sharing. When enabled, it can send a copied file or image to all directly paired peers before anyone pastes. Pause file sharing before copying private content. Text clipboard sharing belongs to the separate input core.

## 3. Build for keyboard, mouse and drag and drop

On macOS, build the desktop app from source. On [Ubuntu X11](#ubuntu-x11) and [Windows x64](Windows.md), you can install a desktop package and skip to [Connect the desktop apps](#connect-the-desktop-apps). Homebrew and the Python app alone share files and images only.

Extract [InputBridge 0.2.2](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-source.tar.gz) and open a terminal in the extracted folder. Use Python 3.11 and fresh output directories. The build includes a modified Deskflow core. You do not need to install or run Deskflow separately.

- **macOS arm64** requires the Apple C++ and Swift toolchains, CMake, Ninja, Git, OpenSSL 3 development files and the Python packaging dependencies.
- **Linux x86_64** requires an X11 session, C++ compiler, CMake, Ninja, Git, pkg-config, patchelf, OpenSSL 3 and the X11, XTest, XCB, XKB, xkbcommon-x11, xkbregistry and D-Bus development libraries.

Download the [QtBase 6.7.3 source archive](https://download.qt.io/archive/qt/6.7/6.7.3/submodules/qtbase-everywhere-src-6.7.3.tar.xz). The commands below assume the archive is in `~/Downloads`. Adjust the path if needed. The build checks the archive and compiles a private Qt runtime.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
export QT_ARCHIVE="$HOME/Downloads/qtbase-everywhere-src-6.7.3.tar.xz"
git clone --branch v1.27.0 https://github.com/deskflow/deskflow.git deskflow-src
.venv/bin/python packaging/build_engine_qt.py --source "$QT_ARCHIVE" --out local/engine-qt
export QT_SDK_PREFIX="$PWD/local/engine-qt/sdk"
```

### macOS · Apple Silicon

Set `OPENSSL_PREFIX` to the OpenSSL 3 prefix containing the static libraries. For Homebrew OpenSSL, run `export OPENSSL_PREFIX="$(brew --prefix openssl@3)"`. Use this local build on your own Mac only. The default build uses an ad hoc signature. For repeat upgrades, see [local signing](Packaging.md#本机免费固定签名).

```sh
.venv/bin/python -m pip install -r packaging/requirements-macos.lock.txt
.venv/bin/python packaging/build.py macos --deskflow-checkout deskflow-src \
  --qt-prefix "$QT_SDK_PREFIX" --cmake-arg=-DOPENSSL_USE_STATIC_LIBS=ON \
  --cmake-arg="-DOPENSSL_ROOT_DIR=$OPENSSL_PREFIX" --out local/mac
```

Quit the source app before opening `local/mac/dist/InputBridge.app`. Grant Accessibility to the copy you intend to run. Approve local network access if macOS prompts you.

### Linux · GNOME X11

Run these commands from the same source folder after building QtBase.

```sh
.venv/bin/python packaging/build.py linux --deskflow-checkout deskflow-src \
  --qt-prefix "$QT_SDK_PREFIX" --out local/linux
cd local/linux/InputBridge-0.2.2-linux-x86_64
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
./packaging/start-linux.sh
```

### Connect the desktop apps

[Pair both computers](#2-pair-two-computers) if you have not already paired these profiles. Quit other keyboard-sharing tools before enabling input.

1. On the computer with the keyboard, choose **Arrange**, position the other screen and click **Apply**.
2. On the other computer, open the first computer’s menu and select **Use this device’s keyboard and mouse**.
3. Enable **Input sharing** on both. Move the pointer across the shared edge, type a line, then move back.
4. To test files, enable **File sharing** and copy a small image. Paste once it arrives. For [Finder ↔ Nautilus](https://fourques.github.io/InputBridge/finder-nautilus.html), try dragging a disposable copy. A confirmed move can send the original to Trash.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| File sharing works but the pointer stops at the edge | Confirm both native packages are running, the Mac has Accessibility permission, the layout was applied and Linux uses X11. |
| A paired device is offline | Try **Reconnect**. The default file port is TCP 24820 on each device. The controller also listens on TCP 24830 for input. Limit access to intended peers. |
| The wrong network interface is selected | Pass `--address` with the reachable LAN IPv4 address and pair again. This changes the advertised address. The file listener still binds all IPv4 interfaces. |
| The wheel reverses on the other screen | On the Mac choose **⋯ → Mouse wheel → Reverse remotely** and adjust the affected axis. |
| A browser image will not paste | Use Copy Image. A link or app-private clipboard object may contain no image bytes. |
| A file with the same name exists | Use the file manager’s conflict dialog. Check the last drop for each item and inspect both folders if any result is unknown. |

## How it works

The PySide6 app pairs devices using a one-time invitation and pins the peer's TLS certificate for file transfers. The modified Deskflow core handles keyboard, pointer and text clipboard events. A Swift helper and an X11 drag source bridge native file gestures. The input controller coordinates adjacent screens. File data travels directly between paired endpoints.

[Experimental layouts](MultiDevice.md) · [Security and local data](../SECURITY.md) · [Build details](Packaging.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md)
