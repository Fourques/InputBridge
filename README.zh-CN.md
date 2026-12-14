<h1 align="center">InputBridge</h1>
<p align="center"><strong>两台电脑，一个工作空间。</strong></p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="docs/Installation.md">安装与配对</a> ·
  <a href="https://github.com/Fourques/InputBridge/releases/tag/v0.2.1">下载源码</a> ·
  <a href="docs/CHANGELOG.md">版本更新</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handoff.png">
    <img src="docs/images/handoff.gif" alt="操作示意：把 Dawn.png 从 Mac 的 Finder 拖进 Linux 文件管理器，再拖回 Mac" width="920">
  </picture>
</p>

InputBridge 是一款开源的局域网键鼠共享工具（软件 KVM）。Mac 和 Linux 各用自己的屏幕。鼠标移过屏幕边缘，键盘就跟着切过去。你可以在 Mac 上截图，直接粘贴到 Linux 的图片编辑器里，也可以把整个文件夹拖回 Finder。

**v0.2.1 源码版** · 支持中英文。已实测 Apple Silicon Mac 主控与 GNOME X11 副屏。[官网与交互演示](https://fourques.github.io/InputBridge/index-zh.html)

## 从哪里开始

| 我想做什么 | 准备工作 |
| --- | --- |
| 先看界面 | [生成双屏预览](docs/Installation.md#先试文件和图片)。单机即可，不监听网络，不读取剪贴板。 |
| 在两台电脑间复制文件、粘贴图片 | [运行 Python 应用并配对](docs/Installation.md#首次连接)。Apple Silicon 可用 [Homebrew 文件版](https://github.com/Fourques/homebrew-inputbridge)。 |
| 共用键鼠、直接拖放 | [分别构建 Mac 和 Linux 的桌面包](docs/Packaging.md)。包内包含改造后的 Deskflow 核心，无需另装 Deskflow。 |

<details>
<summary><strong>查看实际界面</strong> · 示例布局</summary>
<br>
<img src="docs/images/workspace.png" width="556" alt="左侧是 Linux 工作站，右侧是 MacBook，底部可单独开关键鼠和文件共享">
</details>

## 复制还是移动

- **要保留原件**，在 Finder 按 ⌘C，等 Linux 接收完成，在目标文件夹按 Ctrl+V。反过来也可以。网页和聊天应用需要提供实际图片数据，复制链接不会传图片。
- **要移动文件**，按住文件拖过屏幕边缘，在目标文件夹松手。支持移动的文件管理器逐项确认保存后，源端才会把对应原件移入废纸篓。只接收副本的应用会保留原件。
- **遇到重名**，从托盘打开「上次拖放明细」，逐项查看目标是否保存、原件是否保留。遇到「未确认」，请先检查两端再决定是否删除。

文件共享开启时，复制的文件和图片可能同步给**所有直接配对的设备**。复制敏感内容前可单独关闭「文件共享」。[配对和隐私](SECURITY.md)

## 平台与实验功能

| 使用场景 | 当前状态 |
| --- | --- |
| Mac 主控 ↔ Linux X11 | 实机验证双向切屏、Finder 与 Nautilus 拖放、文件和图片剪贴板、[鼠标滚轮调节](docs/Scroll.md)。 |
| 三台及以上设备 | [实验功能](docs/MultiDevice.md)。支持排列 2–8 台设备，每次拖放跨一条相邻边，收发两端需直接配对。三节点测试使用模拟输入事件。 |
| Windows x64 | [输入核心开发构建](docs/Windows.md)，未支持原生文件拖放。 |
| Wayland、Intel Mac、Linux 主控 | 尚未完成实机验收。Wayland 暂无原生拖放。 |

[参与项目](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [构建说明](docs/Packaging.md) · [版本记录](docs/CHANGELOG.md)

InputBridge 原创应用代码采用 [GPL-3.0-or-later](LICENSE)。修改后的 Deskflow 核心、源自 TwinDesk 的 Swift 代码和其他组件保留各自许可，详见[第三方声明](THIRD_PARTY_NOTICES.md)和[许可复核](docs/Licensing.md)。
