<h1 align="center">InputBridge</h1>
<p align="center"><strong>一套键鼠，多台电脑。</strong><br>在 Windows、macOS 和 Linux X11 之间共享键鼠、剪贴板和文件。</p>

<p align="center">
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try">
    <img src="docs/images/desk.jpg" alt="一个指针穿过 Windows、Mac 和 Linux 三块屏幕。点击体验跨屏操作。" width="920">
  </a>
</p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try"><strong>在线体验</strong></a> ·
  <a href="#开始使用">安装</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">版本说明</a>
</p>

在 Mac 上复制截图，到 Windows 粘贴。把 Finder 里的项目文件夹拖到 Linux 工作站，传输时就能切回 Mac 继续工作。

InputBridge 是开源的局域网键鼠共享工具（软件 KVM）。鼠标跨屏，键盘跟随。文件在配对设备间加密直传，无需账号或网盘。

<details>
<summary>查看动图 · 跨屏输入、滚动、复制与拖放</summary>

<img src="docs/images/demo-zh.gif" alt="查看动图 · 跨屏输入、滚动、复制与拖放" width="920">
</details>

## 开始使用

**[v0.2.2 源码包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-source.tar.gz)** · [校验文件](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS)

| 系统 | 桌面版 | 仅传文件与图片 |
| --- | --- | --- |
| Windows x64 | [下载安装包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe) · [未签名，安装前校验](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |
| macOS · Apple Silicon | [从源码构建](docs/Installation.md#macos) | [Homebrew](docs/Installation.md#homebrew--apple-silicon-mac) 或 [Python](docs/Installation.md#先试文件和图片) |
| Linux · Ubuntu 22.04 / 24.04 x64 · X11 | [DEB](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-linux-amd64.deb) · [AppImage 免安装](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-x86_64.AppImage) · [安装与校验](docs/Installation.md#ubuntu-x11) · [源码构建](docs/Installation.md#linuxgnome--x11) | [Python](docs/Installation.md#先试文件和图片) |

**共享键鼠和文字需要桌面版。** 两台电脑安装后，[配对、排列屏幕并启用键鼠](docs/Installation.md#首次连接)。[3–8 台布局](docs/MultiDevice.md)为实验功能。

<details>
<summary>第一次试用 · 去另一台电脑打一行字，把文件复制回来</summary>

1. 鼠标移到另一台电脑，在空白文档里打一行字，保存为测试文件。
2. 确认两端都已开启文件共享。在文件管理器里复制这个文件，把鼠标移回来。
3. 等传输完成，粘贴到空文件夹。打开文件核对文字，另一台电脑上的原件应当还在。

[反馈设备组合和试用结果](https://github.com/Fourques/InputBridge/issues/new?template=first-use.yml)
</details>

**[Mac 滚轮](https://fourques.github.io/InputBridge/index-zh.html#try-wheel)** · Mac 和远端电脑的滚轮方向可以分别设置。本机平滑滚动可调速度、步长和缓动，保留触控板原有手感。

<details>
<summary><strong>查看应用界面与多机布局</strong></summary>

一次拖放只能跨到直接配对的相邻电脑。

<img src="docs/images/workspace.png" width="556" alt="示例布局：左侧是 Linux 工作站，右侧是 MacBook，底部可单独开关键鼠和文件共享">
</details>

## 复制还是移动？

**[复制粘贴](https://fourques.github.io/InputBridge/screenshots-zh.html)** 保留原件。文字、图片、文件和文件夹都能跨机粘贴。Windows 通过复制粘贴传文件。请等文件接收完成后再粘贴。

**[双向拖放](https://fourques.github.io/InputBridge/finder-nautilus-zh.html)** 支持 Finder 与 Nautilus（X11）。目标确认保存后，原件可能移入废纸篓。只接受副本的应用会保留原件。在托盘「上次拖放明细」逐项查看，遇到「未确认」请先核对两端。Wayland 暂不支持原生拖放。

**[隐私](SECURITY.md)**　文件和图片可能在粘贴前发往所有直接配对的设备。复制敏感内容前，请关闭键鼠和文件共享或退出应用。

[版本记录](docs/CHANGELOG.md) · [安装与配对](docs/Installation.md) · [参与项目](CONTRIBUTING.md) · [反馈问题](https://github.com/Fourques/InputBridge/issues)

InputBridge 原创应用代码采用 [GPL-3.0-or-later](LICENSE)。修改后的 Deskflow 核心、源自 TwinDesk 的 Swift 代码和其他组件保留各自许可，详见[第三方声明](THIRD_PARTY_NOTICES.md)。
