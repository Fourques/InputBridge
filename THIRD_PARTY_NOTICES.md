# Third-party notices

InputBridge application code is GPL-3.0-or-later; see [LICENSE](LICENSE).
The following components keep their own notices and license terms. Windows release assets include the source archive, modified and original
engine sources, corresponding Qt sources, and checksums.

## Deskflow input engine

`inputbridge-core` is a separate executable built from [Deskflow v1.27.0, commit
081f6478e654a112168879e67a41ce7d7e4ae3af](https://github.com/deskflow/deskflow/tree/081f6478e654a112168879e67a41ce7d7e4ae3af).
It retains upstream per-file copyright and license notices, including
GPL-2.0-only and the OpenSSL exception on files carrying that exception.
That exception concerns OpenSSL; it is not a Qt or GPLv3 exception.
Original InputBridge contributions to the generated engine patches, including
its wheel implementation, use the MIT terms in
[native/engine/wheel/LICENSE.txt](native/engine/wheel/LICENSE.txt).
They add private configuration/IPC, input focus, drag coordination and wheel
handling and exclude the upstream GUI. `native/engine/prepare.py` adds change
notices and the build produces both the original checkout snapshot and the
modified engine source archive. Deskflow-derived code remains under the
applicable upstream terms; it is not relicensed by the MIT or GPLv3 notices.

## Qt and Qt for Python

Qt 6.7.3, Copyright The Qt Company Ltd. and the contributors identified in the
upstream files. The macOS build bundles Qt Base (Core, GUI, Widgets, Network and
DBus), Qt SVG, image-format plugins, and related Qt Base plugins. It also uses
PySide6 Essentials and Shiboken6 6.7.3 from Qt for Python. The input engine uses
a private Qt Base build and a small set of platform plugins on Windows, macOS and Linux.
The Linux development archive requires a separate PySide6 installation.
The Ubuntu amd64 DEB ships the private engine runtime and a separate selection
from the unmodified PySide6 Essentials and Shiboken6 6.7.3 Linux wheels. These
include the UI Qt Base, SVG, image plugins, Chinese translation and ICU 73.2.
The UI runtime is independent of the MIME-disabled engine runtime.
For the Linux DEB, InputBridge (2026-12-21) normalized two Qt Widgets
diagnostic source paths in the private engine build. The transformation is
included in packaging/linux_deb.py and does not change library lookup paths. ICU copyright
and license terms are in /usr/share/doc/inputbridge/ICU.txt. Ubuntu supplies
the Python interpreter, python3-cryptography, OpenSSL and X11 libraries.
The Linux source supplement and the application and engine archives are
available together from https://github.com/Fourques/InputBridge/releases/tag/v0.2.2.
See packaging/linux_deb.py for the exact wheel hashes and file selection.
These modules incorporate third-party code described by their upstream
attributions; [Qt-source-attributions.json](third_party/Qt-source-attributions.json)
is a source inventory and not a statement that every listed option was compiled.

The inspected 6.7.3 runtime sources offer GPL-2.0-only, GPL-3.0-only and
LGPL-3.0-only alternatives, alongside Qt commercial terms. Check the terms of
each actual shipped component rather than applying one license to the whole
bundle. The GPLv2 route for the Deskflow core relies on Qt files actually
available under compatible terms. The reference QtCore binaries include Apache
Tika MIME data under Apache-2.0 (Copyright 2024 The Apache Software Foundation).
The private build disables the embedded MIME database. The GPLv3 route remains
available for eligible Qt components on the Python application side. The
remaining components require review against each final release artifact.
See [reference runtime evidence](third_party/Qt-runtime-audit.json).
See [official license texts](third_party/licenses) and the
[versioned source manifest](third_party/SOURCE-MATERIALS.json).
The manifest also identifies the official release sources and PyPI wheels of the
matching version. Downstream availability of corresponding source, wheel build
provenance, and distribution of a specific signed package are separate checks.

## Linux AppImage

The x86_64 AppImage reuses the Ubuntu DEB application and engine. It adds
a private Ubuntu 22.04 CPython 3.10 interpreter, python3-cryptography, CFFI
backend, decimal and X11 support libraries. The exact packages and hashes
are in packaging/appimage-packages.txt. Extract with --appimage-extract to
read usr/share/doc/inputbridge/Ubuntu and to replace compatible components.
The host supplies glibc, OpenSSL 3 and standard desktop libraries.

[AppImage type 2 runtime](https://github.com/AppImage/type2-runtime/tree/fedfad51acc2860b2916a1eef32ba4a500ff31ef)
is distributed unmodified. Notices for the runtime, musl, libfuse,
squashfuse, zlib and zstd are in usr/share/doc/inputbridge. The AppImage
source supplement in the same GitHub release includes the launcher,
packaging script, runtime sources and Ubuntu source packages. Use it
together with the Linux and input engine sources listed above.

## OpenSSL

The local macOS candidate statically links OpenSSL 3.6.3. Linux uses the
target distribution's shared OpenSSL 3 libraries. The Deskflow license
text includes its upstream OpenSSL exception. See the
[OpenSSL license](third_party/licenses/OpenSSL/LICENSE.txt) and the pinned Mac
source archive in the [source manifest](third_party/SOURCE-MATERIALS.json).

## TwinDesk native drag source

[native/drag/macos/Drag.swift](native/drag/macos/Drag.swift) is derived from
[TwinDesk’s Drag.swift](https://raw.githubusercontent.com/InukaAsith/TwinDesk/375fae38e9408eaa2ab7acd652e11cd32b63bc37/mac-helper/Sources/macshare-helper/Drag.swift)
at commit `375fae38e9408eaa2ab7acd652e11cd32b63bc37`.
Copyright (C) 2026 inukaasith; the file declares GPL-3.0 and the project retains
the [upstream GPLv3 text](third_party/licenses/TwinDesk/LICENSE.txt).
InputBridge modified drag session scoping, button release, file promise cleanup
and previews. The upstream and local file hashes are recorded in
[vendor.json](native/drag/macos/vendor.json).
It is built with the original InputBridge Swift entry point and edge capture
into the separate GPLv3 native drag helper, not linked into the Deskflow core.
No TwinDesk app, UI, or runtime installation is shipped.

Other runtime and build dependencies (including CPython, PyInstaller, OpenSSL,
cryptography, cffi and pycparser) keep their respective terms. Review the exact
runtime, bootloader, optional plugins and nested third-party code before any
public binary release. This audit does not assume that an externally installed
or system library is a redistribution exception for every target.
See [license review](docs/Licensing.md) and the [release checklist](docs/Release.md).

### Windows desktop

The Windows package includes a separate input engine linked to a private Qt Base
6.7.3 runtime (embedded MIME database disabled) and OpenSSL from the pinned
vcpkg checkout. The user interface uses CPython 3.11 and PySide6. Licenses
are installed under `_internal/licenses`. The update does not include the
macOS-only Swift helper. See the [release files](https://github.com/Fourques/InputBridge/releases/tag/v0.2.2)
for source archives, build information and the installed-file inventory.

### Windows font fallback

The Windows installer includes an unmodified copy of [Noto Sans CJK SC Regular](https://github.com/notofonts/noto-cjk/tree/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans)
and its [SIL Open Font License 1.1](https://github.com/notofonts/noto-cjk/blob/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans/LICENSE)
under `_internal/fonts`. The packaging script checks both file hashes.
The font is loaded in the application process only when needed for Chinese.
