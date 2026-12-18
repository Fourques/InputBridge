<h1 align="center">InputBridge</h1>
<p align="center"><strong>One keyboard and mouse across Windows, macOS and Linux.</strong><br>Copy on one computer. Paste on another.</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://fourques.github.io/InputBridge/#try"><strong>Try the interactive demo</strong></a> ·
  <a href="#get-started">Get started</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.1">Download source</a>
</p>

InputBridge is an open-source **software KVM**. Move the pointer past the screen edge and your keyboard follows. Each computer runs its own apps on its own display. Files travel directly over your local network, with no account or cloud storage.

<p align="center">
  <a href="https://fourques.github.io/InputBridge/#try">
    <img src="docs/images/desk.jpg" alt="One pointer crossing Windows, macOS and Linux X11 screens. Open the interactive demo." width="920">
  </a>
</p>

## What crosses the screen edge?

- **Keyboard, mouse and text.** Copy a command on your laptop, move to your workstation and paste it into a terminal. No hotkey to switch computers.
- **Screenshots, files and folders.** Paste a screenshot straight into an editor on another computer, or copy an entire project folder. File sharing works even with input sharing off.
- **A file you’re dragging.** Drag between Finder and Nautilus in either direction. Watch progress on the receiving screen and check each item in **Last drop**.

<details>
<summary>Watch a file move between Finder and Nautilus</summary>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handoff.png">
  <img src="docs/images/handoff.gif" alt="Dawn.png moves from Finder to Files on Linux and back" width="920">
</picture>
</details>

## Get started

Choose the **desktop build** for keyboard, mouse and text sharing. For files and images alone, run the **Python app** without compiling the input core. Both interfaces support English and Simplified Chinese.

| Platform | Desktop build | Files and images only |
| --- | --- | --- |
| Windows x64 | [Windows setup](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |
| macOS · Apple Silicon | [Mac build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Homebrew](docs/Quickstart.md#homebrew-on-apple-silicon) or [Python](docs/Quickstart.md#1-preview-the-workspace) |
| Linux · GNOME on X11 | [Linux build](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop) | [Python](docs/Quickstart.md#1-preview-the-workspace) |

1. Follow the instructions above on each computer. For the [v0.2.1 source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.1), choose `InputBridge-0.2.1-source.tar.gz`.
2. [Pair on a trusted LAN](docs/Quickstart.md#2-pair-two-computers) with a one-time invite. Turn on the sharing options you need.
3. [Arrange 2–8 computers](docs/MultiDevice.md) to match your desk. Choose one keyboard and mouse for the group. On Mac, tune [local and remote scrolling](docs/Scroll.md) independently.

<details>
<summary><strong>See the app and multi-computer layout</strong></summary>

Layouts with three or more computers are experimental. A drag crosses one edge between directly paired neighbors.

<img src="docs/images/workspace-en.png" width="556" alt="Example layout with a Linux workstation on the left, a MacBook on the right and independent input and file switches">
</details>

## Copy or move?

**Copy and paste keeps the original.** Wait for the file to arrive before pasting. **Dragging between Finder and Nautilus** can move the original to Trash after the destination confirms the save. Copy-only destinations leave it in place. If the result is unclear, check both computers. On Windows, use copy and paste. Linux drag and drop requires X11, not Wayland.

**Privacy:** file transfers use TLS with pinned certificates. Copied files and images can reach **all directly paired computers before you paste**. Input sharing can also sync text. Turn off both switches or quit before copying sensitive content. [Security and privacy](SECURITY.md)

[Release notes](docs/CHANGELOG.md) · [Architecture](docs/Quickstart.md#how-it-works) · [Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/Fourques/InputBridge/issues)

InputBridge application code is [GPL-3.0-or-later](LICENSE). The modified Deskflow core, TwinDesk-derived Swift code and other components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
