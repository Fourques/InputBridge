<h1 align="center">InputBridge</h1>
<p align="center"><strong>多台电脑，用起来像一台。</strong><br>Windows、macOS 和 Linux X11 共用一套键鼠和剪贴板。</p>

<p align="center">
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/demo-zh.png">
      <img src="docs/images/demo-zh.gif" alt="在 Mac 和 Linux 之间拖放图片、复制粘贴、跨屏打字，对比平滑和反向滚动" width="920">
    </picture>
  </a>
</p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://fourques.github.io/InputBridge/index-zh.html#try"><strong>在线体验</strong></a> ·
  <a href="#开始使用">安装</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.2">下载与源码</a>
</p>

InputBridge 是开源的局域网键鼠共享工具（软件 KVM）。各台电脑独立运行应用，文件加密直传，无需账号或网盘。

- **[键鼠](https://fourques.github.io/InputBridge/index-zh.html#try-keys)**　鼠标移过屏幕边缘，就能在另一台电脑打字、拖选和滚动。
- **[滚轮](https://fourques.github.io/InputBridge/index-zh.html#try-wheel)**　Mac 主控时，本机和跨屏方向分开调。平滑滚动只作用于本机鼠标，触控板手感不变。
- **[剪贴板](https://fourques.github.io/InputBridge/screenshots-zh.html)**　文字、截图、文件和文件夹都能跨机粘贴。文字随键鼠共享，图片和文件可单独开启共享。
- **[拖放](https://fourques.github.io/InputBridge/finder-nautilus-zh.html)**　从 Finder 拖到 Nautilus，或反向拖回。松手后即可回屏，接收端显示进度。

## 开始使用

**[下载 Windows x64 安装包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe)** · [校验值与源码](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

Windows 安装包未签名，仅为当前用户安装。Mac 和 Linux 桌面版需从源码构建。

| 系统 | 桌面版 | 只传文件和图片 |
| --- | --- | --- |
| macOS · Apple Silicon | [构建 Mac 版](docs/Packaging.md) | [Homebrew](docs/Installation.md#homebrew--apple-silicon-mac) 或 [Python](docs/Installation.md#先试文件和图片) |
| Linux · GNOME X11 | [构建 Linux 版](docs/Packaging.md#生成-linux-x11-开发包) | [Python](docs/Installation.md#先试文件和图片) |
| Windows x64 | [Windows 安装与构建](docs/Windows.md) | [PowerShell](docs/Windows.md#file-sharing) |

在可信局域网内用一次性邀请[配对设备](docs/Installation.md#首次连接)。主控按桌面位置[排列屏幕](docs/MultiDevice.md)，其他电脑选择「跟随这台电脑的键鼠」。3–8 台布局仍属实验功能。

<details>
<summary><strong>查看应用界面与多机布局</strong></summary>

一次拖放只能跨到直接配对的相邻电脑。

<img src="docs/images/workspace.png" width="556" alt="示例布局：左侧是 Linux 工作站，右侧是 MacBook，底部可单独开关键鼠和文件共享">
</details>

## 复制还是移动？

**复制粘贴保留原件。** 传输完成后再粘贴。Windows 用这种方式传文件。

**拖放可以移动原件。** Finder 与 Nautilus（X11）之间，目标确认保存后，原件可能移入废纸篓。只接受副本的应用会保留原件。在托盘「上次拖放明细」逐项查看，遇到「未确认」请先核对两端。Wayland 暂不支持原生拖放。

**[隐私](SECURITY.md)**　文件和图片可能在粘贴前发往所有直接配对的设备。复制敏感内容前，请关闭键鼠和文件共享或退出应用。

[版本记录](docs/CHANGELOG.md) · [安装与配对](docs/Installation.md) · [参与项目](CONTRIBUTING.md) · [反馈问题](https://github.com/Fourques/InputBridge/issues)

InputBridge 原创应用代码采用 [GPL-3.0-or-later](LICENSE)。修改后的 Deskflow 核心、源自 TwinDesk 的 Swift 代码和其他组件保留各自许可，详见[第三方声明](THIRD_PARTY_NOTICES.md)。
