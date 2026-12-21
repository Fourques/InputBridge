# Windows x64

[English setup](Quickstart.md) · [中文安装指南](Installation.md) · [Windows builds](https://github.com/Fourques/InputBridge/actions/workflows/windows-native.yml)

## Desktop app / 桌面版

Use the desktop build for keyboard, mouse and text sharing. For files and folders, use **Ctrl+C** and **Ctrl+V** in Explorer. Native cross-screen drag and drop is available between Finder and Nautilus.

共用键鼠、同步文字请使用桌面版。传文件和文件夹时，在资源管理器中用 **Ctrl+C** 和 **Ctrl+V**。原生跨屏拖放适用于 Finder 和 Nautilus 之间。

**[Download Windows x64 · v0.2.2](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-windows-x64.exe)** · [SHA256SUMS](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS) · [Build from source](#windows-x64-开发构建)

The installer is unsigned. Compare the SHA-256 below with the matching filename in SHA256SUMS before running it. If the values differ, stop. Close InputBridge before updating. Installation is per user and leaves startup preferences unchanged.

安装包未签名。运行前在下载目录用 PowerShell 计算校验值，与 SHA256SUMS 中同名文件的值核对。不一致时请勿运行。升级前先退出 InputBridge，安装仅面向当前用户，不更改自启设置。

```powershell
Get-FileHash .\InputBridge-0.2.2-windows-x64.exe -Algorithm SHA256
```

[Pair the computers](Quickstart.md#2-pair-two-computers), choose **Arrange** on the computer with the keyboard and mouse, and apply the layout. On the other computer, open that device’s menu and select **Use this device’s keyboard and mouse**. Enable **Input sharing** on both.

[配对设备](Installation.md#首次连接)后，在接键鼠的电脑上点「排列」，调整屏幕位置并应用。在另一台电脑打开主控设备菜单，选择「跟随这台电脑的键鼠」，两端开启「键鼠共享」。

## File sharing

**只传文件和图片**

Use Python 3.11 on Windows x64. In PowerShell, open the extracted `InputBridge-0.2.2-source.tar.gz` directory from the [source release](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2). This starts the desktop UI **without** the input core.

安装 Python 3.11 后，在解压的 InputBridge 源码目录打开 PowerShell，运行以下命令。此方式不包含键鼠核心。

```powershell
py -3.11 -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv-win\Scripts\python.exe -m inputbridge
```

[Pair with another computer](Quickstart.md#2-pair-two-computers) on a trusted LAN. Try a disposable file first. To test just the transfer service on one machine, run `.\.venv-win\Scripts\python.exe scripts\smoke_two_nodes.py`.

在可信局域网上[配对另一台电脑](Installation.md#首次连接)，先用临时文件测试。只有一台电脑时，可用上面的 `smoke_two_nodes.py` 命令单独检查传输服务。

## Windows x64 开发构建

在 Windows x64 的 Visual Studio 2022 开发者命令提示符中运行。需要 MSVC C++ 工具链、Windows SDK、Git、Python 3.11.9 或更高补丁版本、CMake、Ninja，以及 x64 OpenSSL 3 开发目录。目录应包含 `include/openssl/ssl.h`、导入库和运行时 DLL。`windows-native.yml` 使用独立固定的 vcpkg 基线 `d07e37a8b507a250a09696253b41e1a82df0240e` 构建 OpenSSL 3.5.10。该版本用于复验固定输入。端口文件校验 OpenSSL 归档的 SHA-512。QtBase 在校验后由 Python 解压，避免系统 tar 对盘符路径的处理差异。OpenSSL 和 Qt SDK 各自缓存。CI 使用 Windows Server 2022 镜像提供的 MSVC、Windows SDK、CMake、Ninja。vcpkg 工具由上述固定提交引导安装，其余工具随镜像更新。

### 编译并检查输入核心

从项目的 `third_party/SOURCE-MATERIALS.json` 获取 QtBase 6.7.3 的源码归档，准备固定版本的 Deskflow checkout。在仓库根目录执行。示例使用 cmd.exe，路径可按实际位置调整。

```bat
set PYTHONUTF8=1
git clone --branch v1.27.0 https://github.com/deskflow/deskflow.git C:\ib\deskflow
python packaging\build_engine_qt.py --source C:\ib\qtbase-everywhere-src-6.7.3.tar.xz --out C:\ib\qt-build
python packaging\build.py windows-dev --deskflow-checkout C:\ib\deskflow --qt-prefix C:\ib\qt-build\sdk --openssl-prefix C:\ib\vcpkg\installed\x64-windows --out C:\ib\core-check
```

两个输出目录都应为新目录。脚本先核对 QtBase 归档的 SHA-256，以及 Deskflow 提交 `081f6478e654a112168879e67a41ce7d7e4ae3af`。它在独立副本应用 InputBridge 补丁，以 Release 编译目标 `deskflow-core`，随后运行 `inputbridge-core.exe --version` 和两台设备左右相邻的 `--validate-config`。两项均通过后才写入 `build-info.json` 和 `SHA256SUMS`。在这个步骤中核心只读取测试配置。

生成的开发运行目录是 `C:\ib\core-check\windows-dev`，其中包含 Python 界面和可自动发现的 `local\engine\inputbridge-core.exe`。脚本把核心用到的 Qt DLL、平台插件与 OpenSSL DLL 放入同一开发目录，再清除子进程 PATH 中的 SDK 路径执行冒烟检查。目标机仍需匹配的 x64 MSVC 运行库。

### 验证 Python 前端

在生成的开发目录中创建专用 Python 环境：

```bat
cd /d C:\ib\core-check\windows-dev
py -3.11 -m venv .venv-win
.venv-win\Scripts\python -m pip install -r requirements.lock.txt
.venv-win\Scripts\python -m inputbridge --address 127.0.0.1 --preview local\windows-preview.png
```

预览使用临时配置，不监听网络，可单独检查界面。要在已准备好的桌面会话中配对并测试键鼠，从同一目录运行 `.venv-win\Scripts\python -m inputbridge`。普通 CI 在 Windows 上运行 Python 测试和双节点文件传输冒烟测试。手动运行 **Windows x64 desktop** 工作流可在 Windows Server 2022 上验证私有 Qt 和输入核心的编译及配置解析。

### Windows x64 安装包校验

在单独的 Windows Server 2022 构建环境中手动运行 [Windows 工作流](../.github/workflows/windows-native.yml)。安装包使用 Inno Setup 和 PyInstaller，按用户安装，不添加自启。工作流在临时中文路径静默安装，检查许可证、核心启动、中英文界面和卸载，再保存 EXE、SHA-256 和两张预览图。请在隔离环境核对校验值后试用。

工作流工件名为 `InputBridge-windows-x64`，包含安装包、校验值、构建记录、文件清单和中英文界面预览，保留 14 天。此工件未签名。CI 的双节点测试使用回环网络，与维护者的 Windows 实机测试分开记录。UAC 安全桌面和多显示器切换需要单独验证。
