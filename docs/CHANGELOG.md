# Release notes · 版本记录

## 0.2.1.dev1 · Unreleased / 开发中

English and Simplified Chinese UI, interactive website, offline installer checks and local traffic reports. No public binaries.

新增中英文界面、双屏交互演示、三种本地安装包校验和仓库流量报告。尚未公开分发二进制包。

## v0.2.0 · 2026-12-14

**First full source release · 首个正式源码版**

[Download source](https://github.com/Fourques/InputBridge/releases/tag/v0.2.0) · [English guide](Quickstart.md) · [中文安装](Installation.md)

Use one keyboard and mouse on an Apple Silicon Mac and a GNOME X11 workstation. The desktop app can also share files and images on its own. This release contains source and build tools. It does not include signed installers.

### Two computers · 双机工作流

- Arrange screens, check file and input connections separately, and reconnect from the tray.
- Copy files, folders or image data between desktops. Drag into Finder or Nautilus to use a supported move workflow. Check destination and original status for each item.
- Adjust Mac wheel smoothing and remote wheel direction independently. A held mouse button no longer changes the configured direction.
- Use a fixed local signing identity for Mac development builds. The package builder checks the previous signature when supplied. The first switch may require a new Accessibility grant.
- Keep active clipboard entries and unresolved transfers during automatic cache cleanup. [Retention policy](../SECURITY.md#local-data)

在主界面按实际位置排列屏幕，从托盘重新连接。复制粘贴会保留源文件；拖放时可以逐项查看目标保存情况和原件状态。Mac 本机滚轮和跨屏滚轮可独立调节。本版还加入了本机固定签名、缓存回收和离线双屏预览。

### Experimental · 实验功能

The workspace accepts 2–8 devices. Three-node tests exercise adjacent transfers, returns, wrong destinations and revocation with simulated input. A single gesture cannot skip an intermediate computer. Windows x64 has a developer build path. Windows and Wayland native drops are not available.

三台以上设备的拖放需要相邻且直接配对。三节点自动化测试不能替代三台实体设备验收。Windows x64 仅提供开发构建流程。Windows 与 Wayland 暂未支持原生拖放。

### Upgrading · 升级

Preserve your local profile and quit the running app before replacing it. Use the same signing identity and path on macOS. Do not overwrite a fixed-signature installation with an ad hoc build. For early previews see [previous releases](https://github.com/Fourques/InputBridge/releases).

升级前先保留配置并退出旧版。Mac 请沿用同一签名身份和应用路径，避免用临时签名包覆盖固定签名版。
