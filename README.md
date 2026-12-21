<h1 align="center">InputBridge</h1>
<p align="center"><strong>One desk. One cursor.</strong><br>Share a keyboard and mouse. Copy text, images and files between computers.</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://fourques.github.io/InputBridge/#try"><strong>Try the interactive demo</strong></a> ·
  <a href="#get-started">Get started</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">Downloads</a>
</p>

InputBridge is an open-source **software KVM for Windows, macOS and Linux X11**. Move past a screen edge and your keyboard follows the pointer. Set wheel direction separately on a Mac and the screens it controls. Drag folders between Finder and Nautilus. Files travel directly over your LAN through an encrypted connection. No account or cloud storage required.

<p align="center">
  <a href="https://fourques.github.io/InputBridge/#try">
    <img src="docs/images/desk.jpg" alt="One pointer crossing Windows, macOS and Linux X11 screens. Open the interactive demo." width="920">
  </a>
</p>

## Work across computers as if they were one

| On your desk | What you can do |
| --- | --- |
| **Switch screens** | Put your Linux workstation to the left of your Mac in the layout. Move left to type, select text and scroll on Linux. Move right to come back. |
| **Match wheel direction** | With a Mac in control, [set local and remote scrolling separately](https://fourques.github.io/InputBridge/scrolling.html) for each axis. Tune smoothing, speed, step and easing on the Mac without changing the trackpad. |
| **Copy here, paste there** | Copy a paragraph on Windows and keep writing on Mac. Paste screenshots or images copied from the web into a chat. Copy a folder and paste it on another computer once it arrives. Both copies stay. |
| **Drag to a folder** | Drag photos from Finder into a Nautilus folder on Linux, then drag the finished folder back. Move the mouse back as the transfer runs. Watch progress on the receiver and check **Last drop** in the tray for each file and its original. |

**Input sharing** includes text. **File sharing** handles images, files and folders and can run independently. If the connection drops, choose **Reconnect** in the tray.

<details>
<summary>Watch a file move between Finder and Nautilus</summary>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handoff.png">
  <img src="docs/images/handoff.gif" alt="Dawn.png moves from Finder to Files on Linux and back" width="920">
</picture>
</details>

## Get started

**[Download for Windows x64](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe)** · [Checksums and source](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

The Windows installer is unsigned and installs for the current user. Build the desktop app from source on macOS or Linux. Python and Homebrew cover files and images only.

| Platform | Desktop build | Files and images only |
| --- | --- | --- |
| macOS · Apple Silicon | [Mac build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Homebrew](docs/Quickstart.md#homebrew-on-apple-silicon) or [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Linux · GNOME on X11 | [Linux build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Windows x64 | [Windows setup](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |

1. Follow the instructions above on each computer. For the [v0.2.2 source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2), choose `InputBridge-0.2.2-source.tar.gz`.
2. [Pair on a trusted LAN](docs/Quickstart.md#2-pair-two-computers) with a one-time invite. Turn on the sharing options you need.
3. [Arrange 2–8 computers](docs/MultiDevice.md) to match your desk. Layouts with three or more computers are experimental. Choose one keyboard and mouse for the group.

<details>
<summary><strong>See the app and multi-computer layout</strong></summary>

A drag crosses one edge between directly paired neighbors.

<img src="docs/images/workspace-en.png" width="556" alt="Example layout with a Linux workstation on the left, a MacBook on the right and independent input and file switches">
</details>

## Copy or move?

**Copy and paste keeps the original.** Wait for the file to arrive before pasting. **Dragging between Finder and Nautilus** can move the original to Trash after the destination confirms the save. Copy-only destinations leave it in place. If the result is unclear, check both computers. On Windows, use copy and paste. Linux drag and drop requires X11, not Wayland.

**Privacy** · File transfers use TLS with pinned certificates. Copied files and images can reach **all directly paired computers before you paste**. Input sharing can also sync text. Turn off both switches or quit before copying sensitive content. [Security and privacy](SECURITY.md)

[Release notes](docs/CHANGELOG.md) · [Architecture](docs/Quickstart.md#how-it-works) · [Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/Fourques/InputBridge/issues)

InputBridge application code is [GPL-3.0-or-later](LICENSE). The modified Deskflow core, TwinDesk-derived Swift code and other components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
