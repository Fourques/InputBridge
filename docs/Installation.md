# 安装与配对

[中文首页](../README.zh-CN.md) · [English guide](Quickstart.md) · [v0.2.2 源码](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)

共享键鼠和文字需要桌面版。[Windows x64](Windows.md) 与 [Ubuntu 22.04 / 24.04 x64](#ubuntu-x11) 可直接安装。[Mac](#macos) 和[其他 Linux X11 环境](#linuxgnome--x11)请从源码构建。两端安装后，按[首次连接](#首次连接)配对。

只传文件和图片，可用 [Homebrew](#homebrew--apple-silicon-mac) 或 [Python](#先试文件和图片)。

应用默认跟随系统语言，支持 `--language zh` 和 `--language en`。

<a id="ubuntu-2204"></a>

## Ubuntu X11

**Ubuntu 22.04 / 24.04 · x86_64**　登录时选择「Ubuntu on Xorg」，确认 `echo "$XDG_SESSION_TYPE"` 输出 `x11`。两种格式都包含键鼠、剪贴板和拖放，共用默认配置。任选一种，先退出旧版。文件未签名，请将对应校验文件放在同一目录。

### DEB · 安装到应用菜单

[下载 DEB](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-linux-amd64.deb) · [SHA256SUMS-linux](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS-linux)

```sh
grep -F '  InputBridge-0.2.2-linux-amd64.deb' SHA256SUMS-linux | sha256sum -c - &&
sudo apt install ./InputBridge-0.2.2-linux-amd64.deb
```

从应用菜单打开 InputBridge。卸载用 `sudo apt remove inputbridge`。

### AppImage · 免安装

[下载 AppImage](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-x86_64.AppImage) · [SHA256SUMS-appimage](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/SHA256SUMS-appimage)

```sh
grep -F '  InputBridge-0.2.2-x86_64.AppImage' SHA256SUMS-appimage | sha256sum -c - &&
chmod +x InputBridge-0.2.2-x86_64.AppImage &&
./InputBridge-0.2.2-x86_64.AppImage
```

无需管理员权限。若系统不允许挂载，在启动命令末尾加 `--appimage-extract-and-run`。退出后删除文件即可移除。

在两台电脑上[配对](#首次连接)。两种格式都保留 `${XDG_DATA_HOME:-$HOME/.local/share}/inputbridge` 下的设备数据，不自动迁移自定义目录或修改登录启动项。

## Homebrew · Apple Silicon Mac

[项目维护的 Tap](https://github.com/Fourques/homebrew-inputbridge) 仅提供文件和图片剪贴板共享。需要键鼠和拖放时，请直接[构建桌面版](Packaging.md)。启动前先退出其他 InputBridge 实例。

```sh
brew tap fourques/inputbridge
brew install fourques/inputbridge/inputbridge
inputbridge
```

独立配置目录为 `~/Library/Application Support/InputBridge Files`.

旧版用户请先退出应用，再运行 `brew update && brew upgrade fourques/inputbridge/inputbridge`。

## 先试文件和图片

在两台电脑的图形桌面上解压 v0.2.2 的 InputBridge 源码包，进入各自的源码根目录。推荐 Python 3.11。下面的命令适用于 macOS 和 Linux X11。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m inputbridge --version
.venv/bin/python -m inputbridge --preview local/preview.png
```

打开 `local/preview.png` 查看模拟的双屏布局。预览使用临时配置，不读取系统剪贴板，不监听网络，也不接管键鼠。

要试文件剪贴板，在两台电脑上分别运行 `.venv/bin/python -m inputbridge`，按下方「首次连接」前两步配对。在 Finder 复制一个测试文件，等对端接收完毕，在 Nautilus 的空目录粘贴。源文件应保留。源码运行默认把身份、配对和缓存保存在项目下的 `local/profile`，请勿分享这个目录。

键鼠、文字剪贴板和原生跨屏拖放需要另外构建原生组件，按[打包流程](Packaging.md)在各自系统上构建即可。原生包使用独立配置，首次启动需要配对。

## macOS

1. 在 Apple Silicon Mac 上解压 [v0.2.2 源码](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-source.tar.gz)，从[准备工具与依赖](Packaging.md#工具和输入)开始，编译 QtBase，再[构建 Mac 应用](Packaging.md#生成-mac-开发包)。完成后打开 `local/macos-review/dist/InputBridge.app`。仅供本机使用，反复升级可配置[固定签名](Packaging.md#本机免费固定签名)。
2. 打开一次应用，在「系统设置 → 隐私与安全性 → 辅助功能」为这份应用开启权限。部分系统把此项称为「设备控制和数据访问」。使用文件配对若遇到本地网络请求，按系统提示确认。重新编译的临时签名包可能需要重新授权。
3. 默认配置保存在 `~/Library/Application Support/InputBridge/`。只测试 UI 时用构建说明里的 `--preview`；它用临时配置，不启用键鼠、不读系统剪贴板。

## Linux（GNOME / X11）

在 Linux x86_64 上解压 [v0.2.2 源码](https://github.com/Fourques/InputBridge/releases/download/v0.2.2/InputBridge-0.2.2-source.tar.gz)，从[准备工具与依赖](Packaging.md#工具和输入)开始，编译 QtBase，再[构建 Linux 桌面版](Packaging.md#生成-linux-x11-开发包)。登录 GNOME X11，在源码根目录运行：

```sh
cd local/linux-review/InputBridge-0.2.2-linux-x86_64
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
./packaging/start-linux.sh
```

上述包带内置输入核心和核心专用 Qt。界面使用虚拟环境中的 PySide6。系统需提供 X11、XTest、XKB、xcb 扩展、xkbcommon-x11、xkbregistry、D-Bus 和 OpenSSL 3 所需的运行库。如果缺库，请用 `ldd local/engine/inputbridge-core` 和 `ldd local/engine/qt/plugins/platforms/libqxcbInputBridge.so` 检查。当前 Linux 开发包面向 X11 图形会话。

Linux 配置默认在 `${XDG_DATA_HOME:-$HOME/.local/share}/inputbridge`。在终端或无托盘会话里先以前台方式打开。两平台都不会自动添加登录自启；确认日常可用后，可用桌面自己的登录项功能启动，Linux 启动命令可加 `--background`。

## 首次连接

1. 所有设备在相互可达的可信局域网中运行 InputBridge。文件通道使用 **TCP 24820**，键鼠主控还需允许副屏访问其 **TCP 24830**。端口只对所需局域网设备开放。
2. 在主控点「添加设备」或「＋」→「复制邀请」，通过私密渠道传到副屏，在副屏点「添加设备」并粘贴，点「连接」。邀请限用一次，10 分钟有效。每台副屏都要与主控配对；需要彼此传文件或拖放的两台副屏也要直接配对。
3. 在主控首页点「排列」，加入设备，调整位置并应用。每台副屏打开主控设备的菜单，选择「跟随这台电脑的键鼠」，再在各台电脑上启用键鼠。启用前先退出当前接管键鼠的共享工具。
4. 跨屏输入一行字，再把鼠标移回来。两端开启文件共享后，复制一个测试文件，等传输完成再到对端粘贴，原件会保留。Finder 与 Nautilus（X11）之间还可以用临时文件测试拖放，确认移动后原件可能进入废纸篓。

修改布局后，从主控托盘点「重新连接」应用，再在各副屏点「重新连接」来同步对应主控。已保存的旧版双机布局可继续运行。创建新布局时，参与的电脑需使用新版。三台以上的布局可试用[相邻设备拖放](MultiDevice.md)。两个副屏之间拖文件前，先将它们直接配对。

多个网卡时可在启动参数里加 `--address <本机可被对端访问的局域网 IPv4>`。它用于发布可达地址，也是输入核心生成本地绑定地址的依据；文件服务仍按应用默认方式监听。若用 `--port` 改文件服务端口，就按指定端口放行并基于新地址重新配对。切屏失败先核对 X11 会话、辅助功能、主控选择、屏幕方向和端口，再检查是否有另一个键鼠引擎。

文件接收使用本地暂存并校验内容。复制后等提示准备好再粘贴；不会自动打开接收内容。需要清缓存时先退出应用，并确认要保留的文件已粘贴到目标目录。证书私钥、配对设置和缓存不要上传。


## 接收缓存

桌面端启用剪贴板时，空闲期间约每小时检查一次缓存。新版登记的完整副本至少保留 24 小时。已登记且已结束的副本合计超过 4 GiB 时从最早的开始回收，满 7 天的副本也会进入回收检查。4 GiB 是软目标，遇到保护项时占用可能更高。

当前剪贴板和发送列表引用的副本、未完成的接收、回执状态不明的拖放、修改过的目录、链接及旧版未登记数据均不会自动删除。需要长期保存的文件，请粘贴到自己的目录。清理范围仅限应用的接收缓存。
