from .i18n import configure, tr
import argparse
import os
from pathlib import Path
import sys
import tempfile

from . import __version__


def default_profile():
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parents[1] / "local" / "profile"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "InputBridge"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "InputBridge"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "InputBridge"


def preview_layout(service):
    """Two sample screens in a disposable profile. No tokens or live devices."""
    peer = 'b' * 32
    service.peers[peer] = {'id': peer, 'name': 'Workstation'}
    service.platforms[peer] = 'Linux'
    service.online[peer] = True
    service.configure_input({'version': 2, 'controller_id': service.device_id,
                             'positions': {peer: [-1, 0], service.device_id: [0, 0]}})


def main():
    parser = argparse.ArgumentParser(description="Share a keyboard, mouse and files between computers on your LAN.")
    parser.add_argument("--version", action="version", version=f"InputBridge {__version__}")
    parser.add_argument("--profile", type=Path, default=default_profile(), help="Directory for local device data")
    parser.add_argument("--port", type=int, default=24820, help="File service TCP port (default 24820)")
    parser.add_argument("--address", help="Advertised LAN IP when creating a pairing invite")
    parser.add_argument("--background", action="store_true", help="Start in the tray when paired")
    parser.add_argument("--preview", type=Path, help="Save a sample workspace PNG without starting network or clipboard services")
    parser.add_argument('--language', choices=('auto', 'zh', 'en'), default='auto',
                        help='Interface language (default: system language)')
    args = parser.parse_args()
    if args.preview:
        # Only opt in to X11 for an explicit isolated-display package test.
        platform = "xcb" if sys.platform.startswith("linux") and os.getenv("INPUTBRIDGE_X11_PREVIEW") == "1" else "offscreen"
        # Qt's offscreen plugin has no Windows font database on clean runners.
        os.environ["QT_QPA_PLATFORM"] = "windows" if sys.platform == "win32" else platform
    from PySide6.QtCore import QLockFile, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from .desktop import apply_theme, Window, best_lan_address
    from .service import Service
    app = QApplication(sys.argv[:1])
    language = configure(args.language)
    if sys.platform == "win32":
        from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
        font = QFont("Segoe UI")
        if language == "zh":
            if "Microsoft YaHei UI" in QFontDatabase.families():
                font = QFont("Microsoft YaHei UI")
            elif getattr(sys, "frozen", False):
                face = Path(sys._MEIPASS) / "fonts" / "NotoSansCJKsc-Regular.otf"
                index = QFontDatabase.addApplicationFont(str(face))
                families = QFontDatabase.applicationFontFamilies(index) if index >= 0 else []
                if families:
                    font = QFont(families[0])
        app.setFont(font)
        if args.preview:
            sample = "InputBridge" + ("键鼠文件" if language == "zh" else "")
            metrics = QFontMetrics(font)
            if not all(metrics.inFont(ch) for ch in sample):
                raise RuntimeError("Windows preview is missing required glyphs")
    from PySide6.QtCore import QLibraryInfo, QTranslator
    qt_translator = QTranslator(app)
    if language == 'zh' and qt_translator.load('qtbase_zh_CN', QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_translator)
    app.setApplicationName("InputBridge")
    app.setOrganizationName("InputBridge")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    from PySide6.QtCore import Qt
    apply_theme(app, app.styleHints().colorScheme() == Qt.ColorScheme.Dark)
    preview_profile = tempfile.TemporaryDirectory(prefix="inputbridge-preview-") if args.preview else None
    profile = Path(preview_profile.name) if preview_profile else args.profile
    profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = QLockFile(str(profile / "app.lock"))
    if not lock.tryLock(50):
        QMessageBox.information(None, "InputBridge", tr('这份配置的 InputBridge 已经在运行，请从托盘打开。'))
        return 1
    service = None
    window = None
    try:
        service = Service(profile, name="MacBook" if args.preview else None)
        if args.preview:
            preview_layout(service)
        else:
            service.start(port=args.port, advertise_host=args.address or best_lan_address())
        window = Window(service, clipboard_enabled=not bool(args.preview))
        def theme_changed(scheme):
            apply_theme(app, scheme == Qt.ColorScheme.Dark)
            window.update_icons()
            window.workspace.canvas.update()
        app.styleHints().colorSchemeChanged.connect(theme_changed)
        if not args.preview:
            QTimer.singleShot(0, window.engine.restore)
        if args.preview and sys.platform == "win32":
            window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        if args.preview or not args.background or not service.peers or not window.tray.isVisible():
            window.show()
        if args.preview:
            args.preview.parent.mkdir(parents=True, exist_ok=True)
            app.processEvents()
            # Illustrate a paired workspace without starting a real input core.
            window.workspace.canvas.controller = service.device_id
            window.input_switch.setChecked(True)
            if window.focusWidget():
                window.focusWidget().clearFocus()
            if not window.grab().save(str(args.preview), "PNG"):
                raise RuntimeError("Could not save preview")
            window.quit_app()
            return 0
        return app.exec()
    except Exception as error:
        if args.preview:
            raise
        QMessageBox.critical(None, tr('InputBridge 启动失败'), tr(str(error)))
        return 1
    finally:
        if window:
            window.engine.stop()
        if service:
            service.event_wakeup = None
            service.stop()
        lock.unlock()
        if preview_profile:
            preview_profile.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
