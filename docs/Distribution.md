# InputBridge · Distribution and directory kit

[Source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2) · [Setup](Quickstart.md) · [中文安装](Installation.md) · [Release checks](Release.md)

**Release covered here — v0.2.2, Windows x64 and Ubuntu 22.04 / 24.04 amd64 X11 (DEB and AppImage), unsigned binaries and source.** Check the version linked from each listing before updating its claims.

## Listing copy

**GitHub About**

> Share a keyboard, mouse and clipboard across Windows, macOS and Linux X11. Open-source software KVM with Finder ↔ Nautilus drag and drop.

**English**

> Move the pointer from your Mac to a Linux workstation and keep typing. Paste screenshots and folders across computers, or drag files directly between Finder and Nautilus. InputBridge shares one keyboard and mouse over a local network. Windows x64, macOS and Linux X11 are supported. On Windows, transfer files with copy and paste.

**简体中文**

> InputBridge 让 Windows、macOS 和 Linux X11 共用一套键鼠和剪贴板。鼠标移到哪台电脑，就在哪台输入。文字、截图和文件可以跨机粘贴，Finder 与 Nautilus 之间还能双向拖放。文件在局域网内加密直传，无需账号。

**Demo** · [Try it in your browser](https://fourques.github.io/InputBridge/#try) · [在线体验键鼠、滚轮与拖放](https://fourques.github.io/InputBridge/index-zh.html#try)

| Field | Value |
| --- | --- |
| Name | InputBridge |
| Project | [Fourques/InputBridge](https://github.com/Fourques/InputBridge) |
| Category | Software KVM · keyboard and mouse sharing |
| Tags | windows, macos, linux, x11, software-kvm, keyboard-sharing, mouse-sharing, clipboard-sharing, drag-and-drop, file-transfer |
| License | Free and open source. [GPL-3.0-or-later](../LICENSE) for the application. [Third-party terms](../THIRD_PARTY_NOTICES.md) apply to bundled components. |
| Media | [Three-screen desk](images/desk.jpg) · [Desktop UI](images/workspace.png) · [Demo GIF](images/demo-en.gif) · [中文动图](images/demo-zh.gif) · [English card](../site/card-en.jpg) · [中文分享图](../site/card-zh.jpg) |
| Privacy | With file sharing enabled, copied files and images can reach **all directly paired peers** before paste. [Pairing and privacy](../SECURITY.md) |

Describe native drag and drop specifically as Finder ↔ Nautilus on macOS and Linux X11. Use copy and paste for Windows. Do not advertise Wayland or multi-hop drag. See [transfer behavior](../README.md#copy-or-move).

## Directory checks

Directory notes updated on 2026-12-21. Recheck current rules before submitting. Search for an existing entry and pending suggestions first.

| Destination | Next check |
| --- | --- |
| [AppImageHub](https://github.com/AppImage/appimage.github.io#how-to-submit-appimages-to-the-catalog) | Use one file, `data/InputBridge`, pointing to the upstream GitHub repository. Verify the public x86_64 asset, X11 launch, desktop entry and offline startup before submitting. |
| [AlternativeTo](https://alternativeto.net/faq/) | Verify the submitter's email, select Windows, macOS and Linux, and use English text without links or contact details in the description. Update the language and version sentence to match the release. |
| [OpenAlternative](https://openalternative.co/about) | The directory focuses on alternatives to proprietary products. Describe the overlap with Synergy as LAN keyboard and mouse sharing. Limit the claim to the tested pair. The [submission form](https://openalternative.co/submit) requires sign-in. Check its current fields and terms before proceeding. |
| [Awesome Linux Software](https://github.com/luong-komorebi/Awesome-Linux-Software/blob/master/CONTRIBUTING.md) | Repository archived. If reopened, place one entry under **Remote Desktop**, alongside Barrier, alphabetized between Connections and PushBullet if the order holds. Link the open-source icon to the repository and the name to the setup guide. |
| [Awesome Mac](https://github.com/jaywcjlove/awesome-mac/blob/master/docs/CONTRIBUTING.md) | [Four-language submission #5929](https://github.com/jaywcjlove/awesome-mac/pull/5929). Merged on 2026-12-16. Check the existing entry before proposing a correction. |
| [Open Source macOS Apps](https://github.com/serhii-londar/open-source-mac-os-apps/blob/master/PULL_REQUEST_TEMPLATE.md) | The five-star minimum was met on the last check. Check for duplicates and follow the [contribution guide](https://github.com/serhii-londar/open-source-mac-os-apps/blob/master/CONTRIBUTING.md) for one alphabetical entry in `applications.json`. |

## Package channels

### macOS

The [project Homebrew tap](https://github.com/Fourques/homebrew-inputbridge) provides file and image sharing on Apple Silicon. See the [automated installation check](https://github.com/Fourques/homebrew-inputbridge/actions/workflows/test.yml). The following checks apply separately to desktop binaries.

1. Complete the [binary release checks](Release.md) and [license review](Licensing.md). For a public Mac download, use a Developer ID signature and notarization. Verify the downloaded artifact on a clean Apple Silicon Mac, including Gatekeeper, Accessibility, upgrades and removal.
2. For a [maintainer-owned Homebrew tap](https://docs.brew.sh/How-to-Create-and-Maintain-a-Tap), use a distinct cask token, a versioned public URL and the SHA-256 of that exact download. Audit the cask and test install, upgrade and uninstall. Only publish install instructions once the tap and artifact are accessible.
3. [Homebrew Cask](https://docs.brew.sh/Acceptable-Casks) has a separate review process for public binaries. The [central repository policy](https://docs.brew.sh/Package-Acceptance-Policy) normally requires a project age of 30 days and, for owner submissions, at least one of 90 forks, 90 watchers or 225 stars. Exceptions are discretionary. These thresholds apply to central submission, not a project's own tap.

### Linux

The [Ubuntu 22.04 / 24.04 DEB and AppImage](Quickstart.md#ubuntu-x11) target amd64 and X11. Test each release on a clean GNOME X11 workstation. Check the desktop launcher, tray, native dependencies, pairing, file access, mixed-name drops and pointer return. Verify the shipped libraries against the corresponding source inventory. AppImage and Debian packages need separate installation and removal tests.

[Flathub's requirements](https://docs.flathub.org/docs/for-app-authors/requirements) call for demonstrated use, maintenance history, English localization, a stable release, reproducible source inputs, valid desktop metadata and minimal sandbox permissions. Check real X11 input and file transfer inside the sandbox first. A human maintainer must independently author the manifest and submission communications, handle the review and disclose AI involvement in the project as required by Flathub. The listing text above is for other directories only.
