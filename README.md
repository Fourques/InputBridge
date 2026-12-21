<h1 align="center">InputBridge</h1>
<p align="center"><strong>One desk. One cursor.</strong><br>Share a keyboard, mouse and clipboard across Windows, macOS and Linux X11.</p>

<p align="center">
  <a href="https://fourques.github.io/InputBridge/#try">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/demo-en.png">
      <img src="docs/images/demo-en.gif" alt="Drag a photo from Mac to Linux, paste a copy back, type across screens and compare smooth and reversed scrolling" width="920">
    </picture>
  </a>
</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://fourques.github.io/InputBridge/#try"><strong>Try the demo</strong></a> ·
  <a href="#get-started">Install</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">Downloads</a>
</p>

InputBridge is an open-source software KVM. Each computer runs its own apps. Files travel directly over your LAN through an encrypted connection. No account or cloud storage required.

- **[Keyboard & mouse](https://fourques.github.io/InputBridge/#try-keys)** · Move past a screen edge to type, select text and scroll on the next computer.
- **[Scrolling](https://fourques.github.io/InputBridge/#try-wheel)** · Set wheel direction separately on your Mac and the computers it controls. Smooth the Mac mouse wheel without changing trackpad gestures.
- **[Clipboard](https://fourques.github.io/InputBridge/screenshots.html)** · Paste text, screenshots, files and folders across computers. Input sharing includes text. Images and files have their own switch.
- **[Drag & drop](https://fourques.github.io/InputBridge/finder-nautilus.html)** · Drag between Finder and Nautilus in either direction. Move the pointer back while the receiving screen shows progress.

## Get started

**[Download for Windows x64](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe)** · [Checksums and source](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

The Windows installer is unsigned and installs for the current user. Build the desktop app from source on macOS or Linux.

| Platform | Desktop build | Files and images only |
| --- | --- | --- |
| macOS · Apple Silicon | [Mac build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Homebrew](docs/Quickstart.md#homebrew-on-apple-silicon) or [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Linux · GNOME on X11 | [Linux build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Windows x64 | [Windows setup](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |

[Pair on a trusted LAN](docs/Quickstart.md#2-pair-two-computers) with a one-time invite. [Arrange the screens](docs/MultiDevice.md) on the computer with your keyboard and mouse, then select it on the others. Layouts with 3–8 computers are experimental.

<details>
<summary><strong>See the app and multi-computer layout</strong></summary>

A drag crosses one edge between directly paired neighbors.

<img src="docs/images/workspace-en.png" width="556" alt="Example layout with a Linux workstation on the left, a MacBook on the right and independent input and file switches">
</details>

## Copy or move?

**Copy and paste keeps the original.** Paste once the transfer finishes. Use this method on Windows.

**A drop can move the original.** Between Finder and Nautilus (X11), a confirmed save can send the original to Trash. Copy-only apps leave it in place. Check each item in **Last drop** in the tray. If a save is unconfirmed, check both computers. Native drops require X11 on Linux and do not work on Wayland.

**[Privacy](SECURITY.md)** · Files and images may reach every directly paired computer before you paste. Turn off both sharing switches or quit before copying sensitive data.

[Release notes](docs/CHANGELOG.md) · [Architecture](docs/Quickstart.md#how-it-works) · [Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/Fourques/InputBridge/issues)

InputBridge application code is [GPL-3.0-or-later](LICENSE). The modified Deskflow core, TwinDesk-derived Swift code and other components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
