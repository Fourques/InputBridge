# InputBridge · Distribution and directory kit

[Source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.0) · [Setup](Quickstart.md) · [中文安装](Installation.md) · [Release checks](Release.md)

**Release covered here — v0.2.0, source only.** The examples below are drafts. They do not imply availability in any directory or package manager. Check the version linked from each listing before updating its claims.

## Listing copy

**English**

Share a keyboard and mouse between a Mac and a Linux X11 desktop. Drag files between Finder and Nautilus.

> Move the pointer across the edge of your Mac screen to control a Linux workstation on the same local network. Copy a screenshot on one computer and paste it on the other. Drag a folder into the destination window and check which files arrived and which originals remain. InputBridge was tested with an Apple Silicon Mac controlling GNOME on X11. Version 0.2.0 ships as source with a Simplified Chinese interface. Keyboard sharing and native drag and drop require a build on each computer.

**简体中文**

一套键鼠操作 Mac 和 Linux，文件直接在 Finder 和 Nautilus 之间拖放。

> 两台电脑连上同一个局域网，在 Mac 上把鼠标移过屏幕边缘，就能操作 Linux 工作站。截图可以跨电脑粘贴，文件夹可以拖进目标窗口。遇到重名时，打开托盘里的拖放明细，逐项查看文件是否送达、原件是否保留。已实测 Apple Silicon Mac 主控搭配 GNOME X11。v0.2.0 提供源码和简体中文界面，使用键鼠共享和原生拖放需在两端构建桌面包。

| Field | Value |
| --- | --- |
| Name | InputBridge |
| Project | [Fourques/InputBridge](https://github.com/Fourques/InputBridge) |
| Category | Software KVM · keyboard and mouse sharing |
| Tags | macOS, Linux, X11, drag and drop, clipboard sharing, file transfer |
| License | Free and open source. [GPL-3.0-or-later](../LICENSE) for the application. [Third-party terms](../THIRD_PARTY_NOTICES.md) apply to bundled components. |
| Media | [Desktop UI with example devices](images/workspace.png) · [Illustrated file transfer](images/handoff.gif) · [Cover](images/cover.png) |
| Privacy | With file sharing enabled, copied files and images can reach **all directly paired peers** before paste. [Pairing and privacy](../SECURITY.md) |

Keep Windows, Wayland and multi-hop drag out of the tested-platform fields. If a form asks about moving originals, distinguish copy and paste from a confirmed move. See [transfer behavior](../README.md#copy-or-move).

## Directory checks

Policies checked on 2026-12-14. Recheck current rules before submitting. Search for an existing entry and pending suggestions first.

| Destination | Next check |
| --- | --- |
| [AlternativeTo](https://alternativeto.net/faq/) | **Wait for a public build with English support.** The English guide alone does not qualify the Chinese-only v0.2.0 app. Verify the submitter's email, select Mac and Linux, and use English text without links or contact details in the description. Update the language and version sentence to match the release. |
| [OpenAlternative](https://openalternative.co/about) | The directory focuses on alternatives to proprietary products. Describe the overlap with Synergy as LAN keyboard and mouse sharing. Limit the claim to the tested pair. The [submission form](https://openalternative.co/submit) requires sign-in. Check its current fields and terms before proceeding. |
| [Awesome Linux Software](https://github.com/luong-komorebi/Awesome-Linux-Software/blob/master/CONTRIBUTING.md) | Place one entry under **Remote Desktop**, alongside Barrier, alphabetized between Connections and PushBullet if the order holds. Link the open-source icon to the repository and the name to the setup guide. |
| [Awesome Mac](https://github.com/jaywcjlove/awesome-mac/blob/master/docs/CONTRIBUTING.md) | Suggest one app under **Productivity**, alongside MagicInput. Keep each entry to one sentence, match local badges and alphabetical order, and check the English, Chinese, Japanese and Korean lists together. |

### Example entries

Awesome Linux Software

```md
- [![Open-Source Software][oss icon]](https://github.com/Fourques/InputBridge) [InputBridge](https://github.com/Fourques/InputBridge/blob/main/docs/Quickstart.md) - Control a Linux X11 desktop from a Mac and drag files between Nautilus and Finder over a local network.
```

Awesome Mac · EN / ZH / JA / KO

```md
* [InputBridge](https://github.com/Fourques/InputBridge) - Share a Mac keyboard and mouse with Linux X11 and drag files between Finder and Nautilus. [![][OSS]](https://github.com/Fourques/InputBridge) ![][FREE]
* [InputBridge](https://github.com/Fourques/InputBridge) - 用 Mac 的键鼠操作 Linux X11 桌面，在 Finder 和 Nautilus 之间拖放文件。 [![][OSS]](https://github.com/Fourques/InputBridge) ![][FREE]
* [InputBridge](https://github.com/Fourques/InputBridge) - Mac のキーボードとマウスで Linux の X11 デスクトップを操作し、Finder と Nautilus の間でファイルをドラッグ＆ドロップできます。 [![][OSS]](https://github.com/Fourques/InputBridge) ![][FREE]
* [InputBridge](https://github.com/Fourques/InputBridge) - Mac의 키보드와 마우스로 Linux X11 데스크톱을 제어하고 Finder와 Nautilus 사이에서 파일을 끌어다 놓을 수 있습니다. [![][OSS]](https://github.com/Fourques/InputBridge) ![][FREE]
```

## Package channels

### macOS

1. Complete the [binary release checks](Release.md) and [license review](Licensing.md). For a public Mac download, use a Developer ID signature and notarization. Verify the downloaded artifact on a clean Apple Silicon Mac, including Gatekeeper, Accessibility, upgrades and removal.
2. For a [maintainer-owned Homebrew tap](https://docs.brew.sh/How-to-Create-and-Maintain-a-Tap), use a distinct cask token, a versioned public URL and the SHA-256 of that exact download. Audit the cask and test install, upgrade and uninstall. Only publish install instructions once the tap and artifact are accessible.
3. [Homebrew Cask](https://docs.brew.sh/Acceptable-Casks) has a separate review process for public binaries. The [central repository policy](https://docs.brew.sh/Package-Acceptance-Policy) normally requires a project age of 30 days and, for owner submissions, at least one of 90 forks, 90 watchers or 225 stars. Exceptions are discretionary. These thresholds apply to central submission, not a project's own tap.

### Linux

Test the release on a clean GNOME X11 workstation. Check the desktop launcher, tray, native dependencies, pairing, file access, mixed-name drops and pointer return. Verify the shipped libraries against the corresponding source inventory. AppImage and Debian packages need separate installation and removal tests.

[Flathub's requirements](https://docs.flathub.org/docs/for-app-authors/requirements) call for demonstrated use, maintenance history, English localization, a stable release, reproducible source inputs, valid desktop metadata and minimal sandbox permissions. Check real X11 input and file transfer inside the sandbox first. A human maintainer must independently author the manifest and submission communications, handle the review and disclose AI involvement in the project as required by Flathub. The listing text above is for other directories only.
