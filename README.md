<h1 align="center">InputBridge</h1>
<p align="center"><strong>Two computers. One workspace.</strong></p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="docs/Quickstart.md">Get started</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.1">Download source</a> ·
  <a href="docs/CHANGELOG.md">What's new</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handoff.png">
    <img src="docs/images/handoff.gif" alt="Illustration of dragging Dawn.png from Finder on a Mac to Files on Linux and back" width="920">
  </picture>
</p>

InputBridge is an open-source **software KVM** for computers on the same local network. Move the pointer past the edge of your Mac to control a Linux desktop. Each computer keeps its own display. Copy an image, paste a folder, or drag a file straight into the window where you want it.

**v0.2.1 source release** · English and Simplified Chinese. Tested with an Apple Silicon Mac controlling GNOME on X11. [Website and interactive demo](https://fourques.github.io/InputBridge/)

## Try it

| Goal | What you need |
| --- | --- |
| See the workspace | [Render a preview](docs/Quickstart.md#1-preview-the-workspace) on one computer. No pairing, network listener or clipboard access. |
| Copy files and images | [Run the Python app](docs/Quickstart.md#2-pair-two-computers) on two computers and pair them. On Apple Silicon, try the [Homebrew file edition](https://github.com/Fourques/homebrew-inputbridge). |
| Share input and drag files | [Build the desktop packages](docs/Quickstart.md#3-build-for-keyboard-mouse-and-drag-and-drop). They include a modified Deskflow input core. No separate Deskflow installation required. |

<details>
<summary><strong>View the desktop UI</strong> · example layout</summary>
<br>
<img src="docs/images/workspace-en.png" width="556" alt="InputBridge settings with a Linux workstation on the left, MacBook on the right and separate input and file switches">
</details>

## Copy or move?

- **Keep the original.** Copy in Finder, wait for the receiving computer to finish, then paste in Files. The reverse works too. Copied screenshots can go straight into an image editor when the source app provides image data.
- **Move a file.** Drag it across the screen edge. After a supported file manager confirms the save, InputBridge can move the original to the source computer’s Trash. A copy-only destination leaves it in place.
- **Check each item.** If a name is already taken, check the last drop in the tray menu. Each row shows the destination result and the original’s status. If a receipt is missing, check both computers before deleting anything.

File sharing can send copied content to **all directly paired peers** while enabled. Pause it before copying sensitive material. [Pairing and privacy](SECURITY.md)

## Platform status

| Workflow | Status |
| --- | --- |
| Mac controller ↔ Linux X11 | Two-way screen switching, Finder ↔ Nautilus drops, file and image clipboard, and Mac mouse-wheel controls tested on physical devices. |
| Three or more devices | Experimental. The layout supports 2–8 devices. A drop crosses one edge between directly paired neighbors. The three-node tests simulate input events. |
| Windows x64 | [Developer build](docs/Windows.md) for the input core. Native file drops are unavailable. |
| Wayland, Intel Mac, Linux controller | Outside the tested setup. Native Wayland drops are unavailable. |

## Inside InputBridge

The PySide6 desktop app handles pairing, file transfers and screen layout. The input core runs in its own process. On macOS, a Swift helper handles file promises. On Linux, the app uses X11 drag and drop. [Architecture and limitations](docs/Quickstart.md#how-it-works)

[Contribute](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [Build from source](docs/Packaging.md) · [Release notes](docs/CHANGELOG.md)

InputBridge application code is [GPL-3.0-or-later](LICENSE). The modified Deskflow core, TwinDesk-derived Swift code and other components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
