<h1 align="center">InputBridge</h1>
<p align="center"><strong>一套键鼠，多台电脑。</strong><br>在 Mac 上复制截图，到 Linux 上粘贴。再把整个文件夹拖回来。</p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try"><strong>在线体验跨屏拖放</strong></a> ·
  <a href="#开始使用">开始使用</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">下载源码</a>
</p>

InputBridge 是开源的局域网键鼠共享工具（软件 KVM）。Windows、macOS 和 Linux X11 共用一套键鼠，鼠标移过去，键盘就跟过去。每台电脑运行自己的应用，文件在设备之间直传，无需账号或网盘。

<p align="center">
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try">
    <img src="docs/images/desk.jpg" alt="一条鼠标轨迹穿过 Windows、macOS 和 Linux X11 三块屏幕，点击进入交互演示" width="920">
  </a>
</p>

## 从笔记本到工作站

| 想做什么 | 怎么操作 |
| --- | --- |
| 接着打字 | 鼠标移到另一屏，直接输入、滚动或粘贴文字。 |
| 两边都留一份 | 复制截图、文件或文件夹，等另一台电脑接收完成后粘贴。 |
| 移到指定目录 | 在 Finder 和 Nautilus 之间双向拖放。接收屏显示进度，托盘的「上次拖放明细」可逐项核对保存结果和原件去向。 |

<details>
<summary>查看 Finder 与 Nautilus 之间的拖放动图</summary>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handoff.png">
  <img src="docs/images/handoff.gif" alt="把 Dawn.png 从 Finder 拖进 Linux 文件管理器，再拖回去" width="920">
</picture>
</details>

## 开始使用

**[下载 Windows x64 安装包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe)** · [校验值与源码](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

Windows 安装包未签名，按当前用户安装。Mac 与 Linux 请从源码构建桌面版。只传文件和图片可用 Python 或 Homebrew 文件版。

| 系统 | 桌面版 | 只传文件和图片 |
| --- | --- | --- |
| macOS · Apple Silicon | [构建 Mac 版](docs/Packaging.md) | [Homebrew](docs/Installation.md#homebrew--apple-silicon-mac) 或 [Python](docs/Installation.md#先试文件和图片) |
| Linux · GNOME X11 | [构建 Linux 版](docs/Packaging.md#生成-linux-x11-开发包) | [Python](docs/Installation.md#先试文件和图片) |
| Windows x64 | [Windows 安装与构建](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |

1. 按上表在各台电脑上安装。使用 [v0.2.2 源码](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)时，选择 `InputBridge-0.2.2-source.tar.gz`。
2. 在可信局域网内用一次性邀请[配对设备](docs/Installation.md#首次连接)，开启需要的共享功能。
3. 在主控电脑上按桌面位置[排列 2–8 台电脑](docs/MultiDevice.md)，其他电脑选择「跟随这台电脑的键鼠」。Mac 还可分开调节[本机和跨屏滚轮](docs/Scroll.md)。

<details>
<summary><strong>查看应用界面与多机布局</strong></summary>

一次拖放只能跨到直接配对的相邻电脑。

<img src="docs/images/workspace.png" width="556" alt="示例布局：左侧是 Linux 工作站，右侧是 MacBook，底部可单独开关键鼠和文件共享">
</details>

## 复制还是移动？

**复制粘贴会保留原件**，等接收完成后再粘贴。**在 Finder 和 Nautilus 之间拖放**时，目标确认保存后，源端可能会把相应原件移入废纸篓。只接收副本的应用会保留原件。明细显示「未确认」时请先核对两端。Windows 请用复制粘贴。Linux 原生拖放需要 X11，不支持 Wayland。

**隐私提醒**　文件通过 TLS 加密传输，并核对配对时记录的证书指纹。文件和图片可能在粘贴前就传给**所有直接配对的设备**。键鼠共享也可能同步文字。复制敏感内容前，请关闭两个开关或退出应用。[安全与隐私](SECURITY.md)

[版本记录](docs/CHANGELOG.md) · [安装与配对](docs/Installation.md) · [参与项目](CONTRIBUTING.md) · [反馈问题](https://github.com/Fourques/InputBridge/issues)

InputBridge 原创应用代码采用 [GPL-3.0-or-later](LICENSE)。修改后的 Deskflow 核心、源自 TwinDesk 的 Swift 代码和其他组件保留各自许可，详见[第三方声明](THIRD_PARTY_NOTICES.md)。
