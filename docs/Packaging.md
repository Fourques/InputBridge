# 本地打包

`packaging/build.py` 只向一个新的输出目录写入文件；它不安装应用，不设置登录项，不启动真实键鼠核心，不上传、不发布。所有二进制产物文件名以 `-local` 标明本地验证用途。

## 工具和输入

- Python 3.9+（Mac 已测试现有 Python 3.9 开发环境；公开包需在选定的受支持 Python 版本上复验）。运行依赖见根目录 `requirements.lock.txt`。
- Git、CMake、Ninja 和 C++ 编译器。输入核心使用下面从官方归档构建的私有 QtBase 6.7.3。界面使用锁定的 PySide6 wheel。Mac 使用 Xcode Command Line Tools 提供的 Clang、Swift、`otool`、`install_name_tool` 和 `codesign`。
- Linux 需 pkg-config、patchelf、OpenSSL 3 和 X11 开发库，包括 Xext、Xtst、Xi、Xrandr、Xinerama、XKB、xkbregistry、QtBase 所需的 XCB 扩展、xkbcommon-x11 及 D-Bus。准备完整的发行版开发库后构建。打包脚本只收集核心所需的 Qt 动态库和所选平台插件。
- Deskflow 本地 checkout。固定提交读取自 `native/engine/upstream.json`，和 tag 一起核对：

```sh
git clone --branch v1.27.0 https://github.com/deskflow/deskflow.git ./deskflow-src
git -C ./deskflow-src rev-parse HEAD
# 081f6478e654a112168879e67a41ce7d7e4ae3af
```

打包脚本按固定提交另建工作副本，再用 `native/engine/prepare.py` 生成不带上游 GUI 的输入核心；不会修改传入的 checkout。核心使用相对编译路径，打包时会检查是否残留构建机的本地路径。清单、源码和对应输入核心处于同一输出目录，便于对账。

## 编译输入核心专用 QtBase

下载 [QtBase 6.7.3 源码](https://download.qt.io/archive/qt/6.7/6.7.3/submodules/qtbase-everywhere-src-6.7.3.tar.xz)。脚本按[源码清单](../third_party/SOURCE-MATERIALS.json)校验。每台电脑各运行一次，按实际下载位置调整路径。

```sh
python3 packaging/build_engine_qt.py \
  --source "$HOME/Downloads/qtbase-everywhere-src-6.7.3.tar.xz" \
  --out ./local/engine-qt
export QT_SDK_PREFIX="$PWD/local/engine-qt/sdk"
```

脚本校验归档哈希、关闭内嵌 MIME 数据库，并生成 SDK 清单。发布包中的 Qt 依赖指向引擎旁的 `qt/`，界面和引擎各自选择平台插件。Apple Silicon 的构建脚本记录了 Apple Clang 的兼容改动。

## 生成审阅用源码

```sh
python3 packaging/build.py source --deskflow-checkout ./deskflow-src --out ./local/source-review
```

可省略 checkout，只准备 InputBridge 自身源码。产出一个通过显式名单筛选的源码目录与归档、固定版本 Deskflow 原始与改版源码归档（提供 checkout 时）、`source-files.txt`、`build-info.json` 和 `SHA256SUMS`。源码归档包含应用代码、Swift helper 源码、构建脚本和原生核心补丁生成器；不会导出机器配置、历史实机笔记、测试回退脚本、启动快捷方式或私有构建树。上传前仍须人工审阅并定版。第三方官方源码归档不嵌入每个开发包，来源和核验命令见[许可复核](Licensing.md)。

## 生成 Mac 开发包

先设置 OpenSSL 3 的安装路径。使用 Homebrew 的 openssl@3 时，运行 `export OPENSSL_PREFIX="$(brew --prefix openssl@3)"`。在项目根目录执行：

```sh
python3 -m venv ./local/package-venv
./local/package-venv/bin/python -m pip install -r requirements.lock.txt -r packaging/requirements-macos.lock.txt
./local/package-venv/bin/python packaging/build.py macos \
  --deskflow-checkout ./deskflow-src --qt-prefix "$QT_SDK_PREFIX" \
  --cmake-arg=-DOPENSSL_USE_STATIC_LIBS=ON \
  --cmake-arg="-DOPENSSL_ROOT_DIR=$OPENSSL_PREFIX" \
  --out ./local/macos-review
```

将 `OPENSSL_PREFIX` 设为选定的 OpenSSL 3 开发前缀并记录实际链接版本。脚本编译 Swift helper、冻结 Python，随后把独立的 Qt 运行库和原生程序放进应用包并校验签名结构。输出 `dist/InputBridge.app`、ZIP、源码及校验文件。默认使用临时签名，仅用于开发。

可在不接管键鼠的情况下验证：

```sh
app=./local/macos-review/dist/InputBridge.app
codesign --verify --deep --strict "$app"
QT_QPA_PLATFORM=offscreen DYLD_PRINT_LIBRARIES=1 \
  "$app/Contents/Frameworks/engine/inputbridge-core" --version
"$app/Contents/MacOS/InputBridge" --preview ./local/macos-review/preview.png
```

### 本机免费固定签名

在同一台 Mac 上反复开发和使用时，可自行创建一张仅用于代码签名的证书。此路径不调整系统信任，不申请 Apple 开发者会员。仅限自用，不要将此包作为面向公众的 Developer ID 安装包发布。

首次在登录钥匙串创建一次，使用上文的打包环境运行：

```sh
./local/package-venv/bin/python packaging/local_identity.py --create
```

命令将私钥通过内存管道导入登录钥匙串并设置为不可导出，指定系统 `codesign` 工具使用。若已有同名证书则停止。后续复用打印的参数 `--mac-local-identity <40位指纹>`，将它加在上面的 macOS 打包命令后。可用 `security find-identity -p codesigning` 查找 `InputBridge Local Signing`。自签名不在 Apple 信任链中，列表可能显示 `CSSMERR_TP_NOT_TRUSTED`。无需手动设为始终信任。仅在自己发起构建并核实身份后，才在系统提示中授权钥匙串使用私钥。

从第二个本机签名包起，同时传入 `--mac-upgrade-from /path/to/previous/InputBridge.app`。该检查绑定主程序和两个辅助程序的标识及证书指纹。更换 Mac、丢失私钥、证书到期或切换至 Apple 证书都需要重新建立签名基线，可能需要重新授权。省略两个签名选项会生成临时签名，勿用于覆盖本机固定签名包。

### Apple 签名和升级检查

运行 `security find-identity -v -p codesigning` 查看本机有效身份。在上述 macOS 构建命令中追加 `--mac-sign-identity "$SIGNING_SHA1"`，变量值为 Apple Development（开发）或 Developer ID Application（直接分发）的 40 位证书指纹。私钥保留在钥匙串。指定身份缺失或签名失败时打包中止。保持正式应用的 `org.inputbridge.desktop` 标识、安装路径和签名团队稳定。

首次从临时签名迁移时使用固定身份构建，可能需重新授权。保留这份经过验证的签名包。后续构建同时追加 `--mac-upgrade-from /path/to/previous/InputBridge.app`，校验主程序、输入核心和拖放组件的标识、团队与旧包的指定要求。不要把临时签名包作为基线。签名验证通过后，还需在同一用户下覆盖升级并实测辅助功能、切屏和原生拖放。参见 [Apple 代码签名要求](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/)。

打包脚本不执行公证或发布。Apple 的 [公证文档](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)说明了 Developer ID 和公证流程。

## 生成 Linux X11 开发包

在目标发行版和架构上原生编译：

```sh
python3 packaging/build.py linux \
  --deskflow-checkout ./deskflow-src --qt-prefix "$QT_SDK_PREFIX" \
  --out ./local/linux-review
```

如果使用 Ninja，可追加 `--ninja /path/to/ninja`。自定义 sysroot 可用多个 `--cmake-arg=-DNAME=value`。Linux 工件包含应用源码、内置核心及核心专用 Qt 库和平台插件。界面通过独立虚拟环境安装，系统提供基础运行库。请在目标发行版的干净环境检查 `ldd`，再以 `QT_QPA_PLATFORM=offscreen LD_DEBUG=libs local/engine/inputbridge-core --version` 检查核心加载路径。检查日志里 Core、Gui 等 Qt 库和平台插件的位置均位于 `engine/qt/`。实际 X11 使用、配对和双向切屏还要在图形会话验收。

## Ubuntu 22.04 / 24.04 amd64 DEB

面向用户的[安装步骤](Installation.md#ubuntu-x11)。维护者在 Ubuntu 22.04 x86_64 上完成上面的原生构建后，使用 [Linux 源码补充包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-linux-sources.zip) 里的 BUILD.md、打包脚本和声明。依赖清单见 `packaging/linux_deb.py`。构建时会核对两份界面依赖和 ICU 许可文本的 SHA-256，仅收集所需模块。系统提供 Python 3、python3-cryptography 和 X11 运行库。

```sh
python3 -m pip download --dest wheels --no-deps --only-binary=:all: PySide6-Essentials==6.7.3 shiboken6==6.7.3
tar -xOf icu4c-73_2-src.tgz icu/LICENSE > ICU.txt
python3 packaging/linux_deb.py --build local/linux-review --wheels wheels --icu-license ICU.txt --out dist
dpkg-deb --info dist/*.deb
```

发布前用干净 Ubuntu 环境分别检查普通用户启动、中英文预览、X11 双节点共享、文件拖放、重装与卸载。检查包内文件清单、许可证和对应源码，禁止打包用户配置或自启项。

## Linux AppImage

从[发行页](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)取得同版本 DEB、SHA256SUMS-linux 和 [AppImage 源码补充包](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-appimage-sources.zip)。按照其中 BUILD.md 准备 Type 2 运行时和 Ubuntu 软件包，在解压目录执行

```sh
python3 packaging/appimage.py --deb InputBridge-0.2.2-linux-amd64.deb \
  --sha256 c4607eb06123b0cebbf685654b9f3af7206a6348c5fdcca364b29fb5fc153f91 \
  --runtime runtime-x86_64 --packages debs --licenses . --out dist --date 2026-12-21
```

构建器验证 DEB、17 个运行时依赖与 AppImage 启动器的校验值。使用自行构建的 DEB 时，请复核输入后替换哈希。验收覆盖 Ubuntu 22.04 和 24.04 的 X11 会话。断网运行中英文预览，分别验证正常挂载和 `--appimage-extract-and-run`，检查双屏键鼠与原生拖放。另见[验收步骤](Launch.md)。

## 校验

在构建输出目录运行 `shasum -a 256 -c SHA256SUMS`（Linux 可用 `sha256sum -c SHA256SUMS`）。公共源码测试：

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
python scripts/smoke_two_nodes.py
c++ -std=c++17 -I native/engine/wheel tests/native/wheel_motion.cpp -o /tmp/inputbridge-wheel-test
/tmp/inputbridge-wheel-test
```

回环 TLS、离屏窗口和核心启动检查不会证明物理设备兼容。发布所需的双机项目见[检查清单](Release.md)。

检查打包后的 QtCore，可用 `python3 packaging/audit_qtcore_mime.py <引擎的QtCore库> <原始QtBase归档> --require-absent`。若本机未自动发现 Zstandard，使用 `--zstd-library` 指定已安装的 libzstd。将结果和 Qt 构建配置一起留作复审。
