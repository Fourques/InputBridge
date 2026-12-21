<h1 align="center">InputBridge</h1>
<p align="center"><strong>One desk. One cursor.</strong><br>Share a keyboard, mouse and clipboard across Windows, macOS and Linux X11.</p>

<p align="center">
  <a href="https://fourques.github.io/InputBridge/#try">
    <img src="docs/images/desk.jpg" alt="One pointer across Windows, Mac and Linux. Open the interactive demo." width="920">
  </a>
</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://fourques.github.io/InputBridge/#try"><strong>Try the demo</strong></a> ·
  <a href="#get-started">Install</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">Release notes</a>
</p>

Copy a screenshot on your Mac and paste it on Windows. Drag a project folder from Finder to your Linux workstation, then move the pointer back while the files transfer.

InputBridge is an open-source software KVM. Move the pointer across a screen edge and your keyboard follows. Files travel directly between paired computers over an encrypted connection on your LAN. No account required.

<details>
<summary>Watch the demo · typing, scrolling, copy and paste, drag and drop</summary>

<img src="docs/images/demo-en.gif" alt="Watch the demo · typing, scrolling, copy and paste, drag and drop" width="920">
</details>

## Get started

**[v0.2.2 source archive](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-source.tar.gz)** · [Checksums](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS)

| Platform | Desktop app | Files and images only |
| --- | --- | --- |
| Windows x64 | [Download installer](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe) · [Unsigned, verify before installing](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |
| macOS · Apple Silicon | [Build from source](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Homebrew](docs/Quickstart.md#homebrew-on-apple-silicon) or [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Linux · Ubuntu 22.04 / 24.04 x64 · X11 | [DEB](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-linux-amd64.deb) · [Portable AppImage](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-x86_64.AppImage) · [Install & verify](docs/Quickstart.md#ubuntu-x11) · [Build](docs/Quickstart.md#linux--gnome-x11) | [Python](docs/Quickstart.md#1-preview-the-workspace) |

**For keyboard, mouse and text sharing**, install the desktop app on both computers. [Pair them](docs/Quickstart.md#2-pair-two-computers), then [arrange the screens and enable input](docs/Quickstart.md#connect-the-desktop-apps). Layouts with 3–8 computers are experimental.

<details>
<summary>First test · Type on the other computer and copy a file back</summary>

1. Move the pointer across the shared edge. Type a line in a blank document and save it as a test file.
2. With file sharing on at both ends, copy the file in the file manager. Move back to the first computer.
3. When the transfer finishes, paste into an empty folder. Open the file and check the line. The original should still be on the other computer.

[Share your setup and what worked](https://github.com/Fourques/InputBridge/issues/new?template=first-use.yml)
</details>

**[Mac scrolling](https://fourques.github.io/InputBridge/#try-wheel)** · Set local and remote wheel direction independently. Adjust speed, step and easing on the Mac without changing trackpad gestures.

<details>
<summary><strong>See the app and multi-computer layout</strong></summary>

A drag crosses one edge between directly paired neighbors.

<img src="docs/images/workspace-en.png" width="556" alt="Example layout with a Linux workstation on the left, a MacBook on the right and independent input and file switches">
</details>

## Copy or move?

**[Copy and paste](https://fourques.github.io/InputBridge/screenshots.html)** keeps the original. Share text, images, files and folders. Wait for files to arrive before pasting. Use this method on Windows.

**[Drag and drop](https://fourques.github.io/InputBridge/finder-nautilus.html)** works both ways between Finder and Nautilus (X11). A confirmed move can send the original to Trash. Copy-only apps leave it in place. Check each item in **Last drop** in the tray. If a save is unconfirmed, check both computers. Native drops require X11 on Linux and do not work on Wayland.

**[Privacy](SECURITY.md)** · Files and images may reach every directly paired computer before you paste. Turn off both sharing switches or quit before copying sensitive data.

[Release notes](docs/CHANGELOG.md) · [Architecture](docs/Quickstart.md#how-it-works) · [Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/Fourques/InputBridge/issues)

InputBridge application code is [GPL-3.0-or-later](LICENSE). The modified Deskflow core, TwinDesk-derived Swift code and other components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
