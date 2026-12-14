# Windows x64 开发构建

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

生成的开发运行目录是 `C:\ib\core-check\windows-dev`，其中包含 Python 界面和可自动发现的 `local\engine\inputbridge-core.exe`。脚本把核心用到的 Qt DLL、平台插件与 OpenSSL DLL 放入同一开发目录，再清除子进程 PATH 中的 SDK 路径执行冒烟检查。目标机仍需匹配的 x64 MSVC 运行库。桌面会话中的 Windows 主控、受控、滚轮以及跨平台切屏仍需实机检查。

### 验证 Python 前端

在生成的开发目录中创建专用 Python 环境：

```bat
cd /d C:\ib\core-check\windows-dev
py -3.11 -m venv .venv-win
.venv-win\Scripts\python -m pip install -r requirements.lock.txt
.venv-win\Scripts\python -m inputbridge --address 127.0.0.1 --preview local\windows-preview.png
```

预览使用临时配置，不监听网络，可单独检查界面。要在已准备好的桌面会话中配对并测试键鼠，从同一目录运行 `.venv-win\Scripts\python -m inputbridge`。普通 CI 在 Windows 上运行 Python 测试和双节点文件传输冒烟测试。手动运行 **Windows native developer build** 工作流可在 Windows Server 2022 上验证私有 Qt 和输入核心的编译及配置解析。

### Windows x64 实验安装包

在单独的 Windows Server 2022 构建环境中手动运行 [Windows 工作流](../.github/workflows/windows-native.yml)。安装包使用 Inno Setup 和 PyInstaller，按用户安装，不添加自启。工作流在临时中文路径静默安装，检查许可证、核心启动、中英文界面和卸载，再保存 EXE、SHA-256 和两张预览图。请在隔离环境核对校验值后试用。

此工件未签名。CI 的双节点测试使用回环网络，无法验证物理键鼠、跨屏拖放、UAC 桌面和多显示器切换。请勿用它替换日常版本。
