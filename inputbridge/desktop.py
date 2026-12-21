"""Small native Qt window and tray. No webview, screen streaming or input hooks."""
from .i18n import tr
import os
from pathlib import Path
import queue
import re
import time
import subprocess
import sys

from PySide6.QtCore import Qt, QProcess, QTimer, QSize, QEvent, QObject, QRectF, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QNetworkInterface, QAbstractSocket
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLayout, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
    QPushButton, QSystemTrayIcon, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .art import glyph, mark, tone
from .clipboard import FileClipboard, GNOME_FILES
from .engine import InputEngine, find_core
from .files import TransferError
from .input_settings import InputWorkspace, WheelSettings

STYLE = """
QWidget { color: #181818; font-size: 13px; }
QMainWindow, QDialog { background: #ffffff; }
QLabel { background: transparent; }
QLabel#title { font-size: 22px; font-weight: 650; }
QLabel#wordmark { font-size: 18px; font-weight: 700; }
QLabel#workspaceTitle { font-size: 16px; font-weight: 650; }
QLabel#sectionTitle { font-size: 15px; font-weight: 650; }
QLabel#muted, QLabel#deviceStatus { color: #606060; font-size: 12px; }
QLabel#small { color: #626262; font-size: 11px; }
QLabel#status { color: #181818; font-size: 12px; }
QWidget#deviceList { background: #ffffff; }
QFrame#deviceRow { background: #ffffff; border: 1px solid transparent; border-top-color: #ededed; }
QFrame#deviceRow[selected="true"] { background: #f7f7f7; border-left: 2px solid #19191b; }
QFrame#fileControls { border-top: 1px solid #e7e7e7; }
QFrame#heading { border-bottom: 1px solid #e7e7e7; }
QFrame#separator { background: #e7e7e7; }
QWidget#dropProgress { background: #ffffff; border: 1px solid #bcbcbc; border-radius: 14px; }
QLabel#transferName, QLabel#transferPercent { font-weight: 600; font-size: 14px; }
QLabel#switchTitle { font-size: 14px; font-weight: 550; }
QFrame#transfer { background: #f6f6f6; border: 1px solid #e5e5e5; border-radius: 9px; }
QPushButton { min-height: 17px; padding: 6px 12px; background: #ffffff; border: 1px solid #dddddd; border-radius: 6px; }
QPushButton:hover { background: #f3f3f3; border-color: #bcbcbc; }
QPushButton:focus { border-color: #929292; }
QPushButton:disabled { color: #777777; background: #f4f4f4; border-color: #e8e8e8; }
QPushButton#primary { background: #19191b; color: #ffffff; border-color: #19191b; font-weight: 650; }
QPushButton#primary:hover { background: #39393b; }
QPushButton#primary:focus { border-color: #78787b; }
QPushButton#primary:disabled { color: #777777; background: #f1f1f1; border-color: #f1f1f1; }
QPushButton#plain, QPushButton#plainMenu, QPushButton#deviceName, QPushButton#more { border-color: transparent; background: transparent; }
QPushButton#plain, QPushButton#plainMenu { padding: 4px 8px; }
QPushButton#deviceName { text-align: left; padding: 1px 2px; font-weight: 650; }
QPushButton#deviceName:disabled { color: #555555; background: transparent; }
QPushButton#more { padding: 0; font-size: 18px; color: #5a5a5a; }
QPushButton#plain:hover, QPushButton#plainMenu:hover, QPushButton#deviceName:hover, QPushButton#more:hover { background: #efefef; }
QPushButton#plain:focus, QPushButton#plainMenu:focus, QPushButton#deviceName:focus, QPushButton#more:focus { border-color: #929292; }
QPushButton#plainMenu::menu-indicator, QPushButton#more::menu-indicator { image: none; width: 0; }
QComboBox { background: #ffffff; color: #181818; }
QToolButton { border: 1px solid transparent; border-radius: 5px; padding: 4px; }
QToolButton:hover { background: #efefef; }
QToolButton:focus { border-color: #929292; }
QMenu { background: #ffffff; color: #181818; }
QMenu::item:selected { background: #efefef; }
QMenu::item:disabled { color: #777777; }
QSpinBox, QTreeWidget { background: #ffffff; color: #181818; selection-background-color: #181818; selection-color: #ffffff; }
QCheckBox { spacing: 10px; }
QLineEdit { background: #ffffff; border: 1px solid #dddddd; border-radius: 7px; padding: 9px; selection-background-color: #181818; }
QLineEdit:focus { border-color: #929292; }
QProgressBar { border: none; border-radius: 2px; background: #e6e6e6; height: 3px; text-align: center; }
QProgressBar::chunk { border-radius: 2px; background: #19191b; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 6px; }
QScrollBar:horizontal { background: transparent; height: 6px; }
QScrollBar::handle { background: #bdbdbd; border-radius: 3px; min-height: 22px; min-width: 22px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""


def apply_theme(app, night):
    app.setProperty('night', night)
    palette = {'#ffffff': '#212123', '#181818': '#f6f6f7', '#19191b': '#f6f6f7',
               '#39393b': '#dfdfe2', '#606060': '#b9b9bf', '#626262': '#b9b9bf',
               '#555555': '#bbbbbf', '#5a5a5a': '#dddddf', '#777777': '#99999d'}
    def color(match):
        key = match.group()
        return palette.get(key, '#303033' if int(key[1:3], 16) > 226 else '#565659')
    app.setStyleSheet(re.sub(r'#[0-9a-f]{6}\b', color, STYLE) if night else STYLE)


def label(text, role=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    if role:
        widget.setObjectName(role)
    return widget


def icon_pixmap(size, *, template=False, light_tile=False):
    return mark(size, template=template, light_tile=light_tile)


def app_icon(size=64, tray=False):
    template = tray and sys.platform == 'darwin'
    icon = QIcon()
    for pixels in sorted({16, 20, 24, 32, 48, 64, size}):
        icon.addPixmap(icon_pixmap(pixels, template=template, light_tile=tray and not template))
    icon.setIsMask(template)
    return icon


def best_lan_address():
    choices = []
    flags = QNetworkInterface.InterfaceFlag
    for interface in QNetworkInterface.allInterfaces():
        if not interface.flags() & flags.IsUp or not interface.flags() & flags.IsRunning or interface.flags() & flags.IsLoopBack:
            continue
        priority = 0 if interface.type() == QNetworkInterface.InterfaceType.Ethernet else 1
        for entry in interface.addressEntries():
            address = entry.ip()
            text = address.toString()
            if address.protocol() == QAbstractSocket.IPv4Protocol and not text.startswith(("127.", "169.254.")):
                choices.append((priority, text))
    return sorted(choices)[0][1] if choices else "127.0.0.1"


class PairDialog(QDialog):
    completed = Signal(object)

    def __init__(self, controller):
        super().__init__(controller)
        self.controller = controller
        self.future = None
        self.completed.connect(self.check_pair, Qt.QueuedConnection)
        self.setWindowTitle(tr('添加设备'))
        self.setMinimumWidth(410)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 22, 24, 22)
        box.setSpacing(12)
        self.invite_timer = QTimer(self)
        self.invite_timer.timeout.connect(self.invite_status)
        invite_row = QHBoxLayout()
        self.invitation = label(tr('本机邀请'), "muted")
        invite_row.addWidget(self.invitation, 1)
        self.copy = QPushButton(tr('复制邀请'))
        self.copy.clicked.connect(self.copy_invite)
        invite_row.addWidget(self.copy)
        box.addLayout(invite_row)

        self.input = QLineEdit()
        self.input.setAccessibleName(tr('另一台电脑的邀请'))
        self.input.setPlaceholderText(tr('粘贴另一台电脑的邀请'))
        self.input.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        self.input.textChanged.connect(self.invitation_changed)
        self.input.returnPressed.connect(self.connect_peer)
        self.connect_button = QPushButton(tr('连接'))
        self.connect_button.setObjectName("primary")
        self.connect_button.setEnabled(False)
        self.connect_button.clicked.connect(self.connect_peer)
        input_row = QHBoxLayout()
        input_row.addWidget(self.input, 1)
        input_row.addWidget(self.connect_button)
        box.addLayout(input_row)
        self.result = label("", "small")
        self.result.setWordWrap(True)
        self.result.hide()
        box.addWidget(self.result)

    def invitation_changed(self, value):
        self.connect_button.setEnabled(bool(value.strip()) and self.future is None)

    def copy_invite(self):
        QApplication.clipboard().setText(self.controller.service.create_invite())
        self.copy.setText(tr('已复制'))
        self.invite_timer.start(1000)
        self.invite_status()

    def invite_status(self):
        remaining = int(self.controller.service.invite_expiry - time.monotonic() + .999)
        if remaining < 1 or not self.controller.service.invite:
            self.invite_timer.stop()
            self.invitation.setText(tr('邀请已失效') if remaining < 1 else tr('已配对'))
            self.copy.setText(tr('复制邀请'))
        else:
            self.invitation.setText(tr('本机邀请 · {}:{}').format(remaining // 60, format(remaining % 60, '02d')))

    def connect_peer(self):
        invite = self.input.text().strip()
        if self.future or not invite:
            return
        self.connect_button.setEnabled(False)
        self.input.setEnabled(False)
        self.result.setText(tr('连接中…'))
        self.result.show()
        self.future = self.controller.service.io_pool.submit(self.controller.service.pair, invite)
        self.future.add_done_callback(self.completed.emit)

    def check_pair(self, future):
        self.future = None
        try:
            future.result()
        except Exception as error:
            self.result.setTextFormat(Qt.PlainText)
            self.result.setText(tr(str(error)))
            self.input.setEnabled(True)
            self.input.setFocus()
            self.invitation_changed(self.input.text())
        else:
            self.accept()


class QuitFilter(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Quit:
            self.window.quitting = True
        return False


class Switch(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(38, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(tr('文件共享'))

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(.4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(tone('#19191b', '#ffffff') if self.isChecked() else tone('#bcbcc0', '#69696b'))
        painter.drawRoundedRect(2, 3, 34, 20, 10, 10)
        painter.setBrush(tone('#ffffff', '#19191b') if self.isChecked() else QColor('#ffffff'))
        painter.drawEllipse(19 if self.isChecked() else 5, 6, 14, 14)
        if self.hasFocus() and self.testAttribute(Qt.WA_KeyboardFocusChange):
            painter.setPen(QPen(QColor('#666666'), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(0.5, 0.5, 37, 25), 11, 11)
        painter.end()


class DropProgress(QWidget):
    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setObjectName('dropProgress')
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(304)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 14, 17, 14)
        layout.setSpacing(6)
        heading = QHBoxLayout()
        self.title = label('', 'transferName')
        self.percent = label('', 'transferPercent')
        self.percent.setAlignment(Qt.AlignRight)
        self.percent.setFixedWidth(40)
        heading.addWidget(self.title, 1)
        heading.addWidget(self.percent)
        layout.addLayout(heading)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        layout.addWidget(self.bar)
        footer = QHBoxLayout()
        self.stage = label('', 'small')
        self.amount = label('', 'small')
        self.amount.setAlignment(Qt.AlignRight)
        footer.addWidget(self.stage)
        footer.addStretch()
        footer.addWidget(self.amount)
        layout.addLayout(footer)
        self.drag_id = None
        self.dismiss = QTimer(self)
        self.dismiss.setSingleShot(True)
        self.dismiss.timeout.connect(self.reset)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(tone('#ffffff', '#212123'))
        painter.setPen(QPen(tone('#d8d8dc', '#515156'), 1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, 14)
        painter.end()

    def update_drop(self, drag_id, position, name, done, total, saving):
        if self.drag_id != drag_id:
            self.reset()
            self.drag_id = drag_id
            self.title.setText(self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, 215))
        percent = min(99, 100 * done // max(1, total))
        self.percent.setText('' if saving else f'{percent}%')
        self.stage.setText(tr('正在保存') if saving else tr('正在接收'))
        unit = 1024**3 if total >= 1024**3 else 1024**2
        abbreviation = 'GiB' if unit == 1024**3 else 'MiB'
        digits = 1 if unit == 1024**3 else 0
        self.amount.setText(f'{done / unit:.{digits}f} / {total / unit:.{digits}f} {abbreviation}')
        self.bar.setRange(0, 0 if saving else 100)
        if not saving:
            self.bar.setValue(percent)
        if not self.isVisible():
            screen = QApplication.screenAt(position) or QApplication.primaryScreen()
            self.adjustSize()
            area = screen.availableGeometry()
            self.move(area.right() - self.width() - 16, area.bottom() - self.height() - 16)
            self.show()

    def finish(self, drag_id, rows):
        if self.drag_id != drag_id or not self.isVisible():
            return
        saved = sum(row['destination'] == 'saved' for row in rows)
        self.stage.setText(tr('已保存') if saved == len(rows) else tr('已保存 {}/{} 项').format(saved, len(rows))
                           if saved else tr('落盘未确认'))
        self.percent.clear()
        self.amount.clear()
        self.bar.setRange(0, 100)
        self.bar.setValue(100 * saved // max(1, len(rows)))
        self.dismiss.start(3000)

    def reset(self):
        self.dismiss.stop()
        self.drag_id = None
        self.hide()


class Window(QMainWindow):
    events_ready = Signal()
    reconnect_ready = Signal(object)
    def __init__(self, service, clipboard_enabled=True):
        super().__init__()
        self.quitting = False
        self.reconnect_task = None
        self.reconnect_ready.connect(self.finish_reconnect, Qt.QueuedConnection)
        self.quit_filter = QuitFilter(self)
        QApplication.instance().installEventFilter(self.quit_filter)
        self.service = service
        self.drop_progress = DropProgress()
        self.engine = InputEngine(service, self)
        self.clipboard = FileClipboard(
            QApplication.clipboard(), self,
            accept_content=lambda: bool(service.peers) and not service.paused,
        ) if clipboard_enabled else None
        if self.clipboard:
            self.clipboard.changed.connect(service.clipboard_changed)
        self.setWindowTitle("InputBridge")
        self.setWindowIcon(app_icon())
        close_action = QAction(tr('关闭窗口'), self)
        close_action.setShortcut(QKeySequence.Close)
        close_action.triggered.connect(self.close)
        self.addAction(close_action)
        self.setMinimumWidth(470)
        self.resize(556, 389 if service.peers else 320)
        base = QWidget()
        self.setCentralWidget(base)
        layout = QVBoxLayout(base)
        layout.setSizeConstraint(QLayout.SetMinimumSize)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        heading = QFrame()
        heading.setObjectName('heading')
        top = QHBoxLayout(heading)
        top.setContentsMargins(23, 14, 17, 14)
        top.setSpacing(9)
        symbol = self.symbol = QLabel()
        top.addWidget(symbol)
        top.addWidget(label("InputBridge", "wordmark"))
        top.addStretch()
        reconnect = self.reconnect_button = QPushButton()
        reconnect.setAccessibleName(tr('重新连接'))
        reconnect.setObjectName('plain')
        reconnect.setToolTip(tr('重新探测文件连接，并恢复已启用的键鼠'))
        reconnect.clicked.connect(self.reconnect)
        reconnect.setIconSize(QSize(19, 19))
        top.addWidget(reconnect)
        add = self.add_button = QPushButton()
        add.setObjectName('more')
        add.setFixedSize(32, 32)
        add.setAccessibleName(tr('添加设备'))
        add.setToolTip(tr('添加设备'))
        add.setIconSize(QSize(21, 21))
        add.clicked.connect(self.add_peer)
        top.addWidget(add)
        if sys.platform == 'darwin':
            options = QPushButton('⋯')
            options.setObjectName('more')
            options.setFixedSize(34, 34)
            options.setAccessibleName(tr('设置'))
            options.setToolTip(tr('设置'))
            settings_menu = QMenu(options)
            settings_menu.addAction(tr('鼠标滚轮…'), self.open_wheel_settings)
            options.setMenu(settings_menu)
            top.addWidget(options)
        layout.addWidget(heading)

        file_controls = self.file_controls = QFrame(base)
        file_controls.setObjectName('fileControls')
        footer = QHBoxLayout(file_controls)
        footer.setContentsMargins(23, 16, 23, 16)
        footer.setSpacing(10)
        self.key_glyph = QLabel()
        footer.addWidget(self.key_glyph)
        footer.addWidget(label(tr('键鼠共享'), 'switchTitle'), 1)
        self.input_switch = Switch()
        self.input_switch.setAccessibleName(tr('键鼠共享'))
        self.input_switch.clicked.connect(self.toggle_input)
        footer.addWidget(self.input_switch)
        footer.addSpacing(13)
        divider = QFrame()
        divider.setFixedSize(1, 21)
        divider.setObjectName('separator')
        footer.addWidget(divider)
        footer.addSpacing(13)
        self.file_glyph = QLabel()
        footer.addWidget(self.file_glyph)
        footer.addWidget(label(tr('文件共享'), 'switchTitle'), 1)
        self.enabled = Switch()
        self.enabled.setChecked(not service.paused)
        self.enabled.clicked.connect(self.toggle_files)
        self.enabled.setToolTip(tr('文件、图片与拖放'))
        footer.addWidget(self.enabled)

        self.workspace = InputWorkspace(self)
        self.update_icons()
        self.input_status = self.workspace.status
        self.engine.status_changed.connect(self.set_input_status)
        self.engine.link_state_changed.connect(self.refresh_engine)
        self.engine.permission_needed.connect(self.request_input_permission)
        self.permission_timer = QTimer(self)
        self.permission_timer.setInterval(4000)
        self.permission_timer.timeout.connect(self.retry_permission)
        self.permission_attempts = 0
        layout.addWidget(self.workspace, 1)

        refresh_action = QAction(tr('重新连接'), self)
        refresh_action.setShortcut(QKeySequence.Refresh)
        refresh_action.triggered.connect(self.reconnect)
        self.addAction(refresh_action)
        cancel_layout = QAction(tr('取消排列'), self)
        cancel_layout.setShortcut(Qt.Key_Escape)
        cancel_layout.triggered.connect(self.cancel_arrangement)
        self.addAction(cancel_layout)

        transfer = self.transfer = QFrame()
        transfer.setObjectName("transfer")
        transfer_box = QVBoxLayout(transfer)
        transfer_box.setContentsMargins(17, 14, 17, 14)
        transfer_box.setSpacing(7)
        self.dismiss_transfer = QTimer(self, singleShot=True)
        self.dismiss_transfer.timeout.connect(self.hide_completed_transfer)
        self.transfer_title = label("", "status")
        self.transfer_hint = label("", "muted")
        self.transfer_hint.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)
        self.progress.hide()
        self.cancel = QPushButton(tr('取消'))
        self.cancel.setObjectName("plain")
        self.cancel.clicked.connect(self.cancel_transfer)
        self.cancel.hide()
        self.drop_result_id, self.drop_result_rows = None, []
        self.drop_details = QPushButton(tr('拖放明细'))
        self.drop_details.setObjectName('plain')
        self.drop_details.clicked.connect(self.open_drop_details)
        self.drop_details.hide()
        transfer_box.addWidget(self.transfer_title)
        transfer_box.addWidget(self.transfer_hint)
        transfer_box.addWidget(self.progress)
        transfer_box.addWidget(self.cancel, alignment=Qt.AlignLeft)
        transfer_box.addWidget(self.drop_details, alignment=Qt.AlignLeft)
        layout.addWidget(transfer)
        transfer.hide()

        layout.addWidget(self.file_controls)

        self.workspace.canvas.setFocusPolicy(Qt.StrongFocus)
        self.workspace.canvas.setFocus()
        self.tray = QSystemTrayIcon(app_icon(64, tray=True), self)
        self.tray.setToolTip("InputBridge")
        menu = QMenu()
        show = menu.addAction(tr('打开 InputBridge'))
        show.triggered.connect(self.show_window)
        menu.addAction(tr('重新连接'), self.reconnect)
        menu.addSeparator()
        self.input_action = menu.addAction(tr('键鼠共享'))
        self.input_action.setCheckable(True)
        self.input_action.triggered.connect(self.toggle_input)
        self.pause_action = menu.addAction(tr('文件共享'))
        self.pause_action.setCheckable(True)
        self.pause_action.setChecked(not service.paused)
        self.pause_action.triggered.connect(self.toggle_files)
        menu.aboutToShow.connect(self.sync_tray)
        menu.addSeparator()
        self.history = menu.addAction(tr('上次拖放明细'), self.open_drop_details)
        self.history.setVisible(False)
        menu.addAction(tr('退出 InputBridge'), self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray_menu = menu
        self.tray.activated.connect(lambda reason: self.show_window() if reason == QSystemTrayIcon.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.workspace.refresh()
        self.engine_timer = QTimer(self)
        self.engine_timer.timeout.connect(self.refresh_engine)
        self.engine_timer.start(15000)
        self.engine.process.started.connect(self.permission_timer.stop)
        self.engine.process.started.connect(self.refresh_engine)
        QTimer.singleShot(0, self.refresh_engine)
        from .drag_bridge import DragBridge
        self.drag = DragBridge(self)
        self.events_ready.connect(self.drain_events, Qt.QueuedConnection)
        self.cache_job = None
        if self.clipboard:
            self.cache_timer = QTimer(self)
            self.cache_timer.timeout.connect(self.collect_cache)
            self.cache_timer.start(60000)
        self.service.event_wakeup = self.events_ready.emit
        self.events_ready.emit()

    def collect_cache(self):
        if self.quitting or self.drag_busy() or (self.cache_job and not self.cache_job.done()):
            return
        cache = self.service.cache
        if time.monotonic() - cache.last_run < 3600 and cache.last_run:
            return
        mime = self.clipboard.clipboard.mimeData()
        if mime is None:
            return
        # Never decode clipboard images/text on the housekeeping path.
        protected = []
        if mime.hasUrls() or mime.hasFormat(GNOME_FILES):
            if not mime.hasUrls():
                return
            urls = mime.urls()
            if not urls:
                return
            protected.extend(url.toLocalFile() for url in urls if url.isLocalFile())
        with self.service.lock:
            offers = [d['offer'] for d in self.service.drags.outgoing.values()]
            if self.service.offer:
                offers.append(self.service.offer)
            for offer in offers:
                protected.extend(offer.tree[name][0] for name in offer.manifest['roots'] if name in offer.tree)
        cache.last_run = time.monotonic()
        self.cache_job = self.service.work_pool.submit(cache.collect, protected)

    def update_icons(self):
        logo = mark(52, bare=True)
        logo.setDevicePixelRatio(2)
        self.symbol.setPixmap(logo)
        self.reconnect_button.setIcon(QIcon(glyph('refresh')))
        self.add_button.setIcon(QIcon(glyph('add')))
        self.workspace.arrange.setIcon(QIcon(glyph('arrange')))
        self.key_glyph.setPixmap(glyph('keyboard'))
        self.file_glyph.setPixmap(glyph('folder'))

    def sync_tray(self):
        self.input_action.setChecked(self.input_switch.isChecked())
        self.input_action.setEnabled(self.input_switch.isEnabled() and self.workspace.draft is None)
        self.pause_action.setChecked(not self.service.paused)

    def toggle_files(self, enabled):
        if self.drag_busy():
            self.enabled.setChecked(not self.service.paused)
            self.sync_tray()
            self.tray.showMessage('InputBridge', tr('拖放结束后可切换文件共享'))
            return
        self.service.set_paused(not enabled)

    def refresh_engine(self):
        if (self.engine.process.state() == QProcess.Running and
                not self.engine.reconnecting and not self.engine.stopping):
            active = self.engine.active_layout
            if active:
                try:
                    if active != self.engine.layout():
                        self.set_input_status(tr('布局待应用 · 请重新连接'))
                        return
                except (OSError, TransferError, ValueError):
                    pass
                host = active['controller_id']
                name = tr('本机主控') if host == self.service.device_id else self.service.peers.get(host, {}).get('name', tr('主控设备'))
                if self.engine.link_state == 'Listening':
                    total = len(active['positions']) - 1
                    self.set_input_status(tr('{} · {}/{} 台副屏已连接键鼠').format(name, len(self.engine.input_peers), total))
                elif self.engine.link_state == 'Connected':
                    self.set_input_status(tr('键鼠已连接 · {}').format(name))
                elif self.engine.link_state == 'Disconnected':
                    self.set_input_status(tr('等待主控 · {}').format(name))
                else:
                    self.set_input_status(tr('{} · 键鼠已启动').format(name))
        elif not self.input_status.text() or not self.engine.path.exists():
            self.set_input_status(tr('键鼠待配置') if find_core() else tr('输入核心待构建'))

    def set_input_status(self, text):
        text = tr(text)
        if text == tr('需要辅助功能权限') and not self.permission_timer.isActive():
            self.permission_attempts = 0
            self.permission_timer.start()
        self.input_status.setText(tr('请先退出其他键鼠共享服务') if text.startswith(tr('现有键鼠服务')) else text)
        self.workspace.update_view()

    def reconnect(self):
        self.service.refresh_connections()
        if (self.reconnect_task is not None or self.engine.reconnecting or self.engine.start_request or
                self.workspace.future or self.workspace.draft is not None):
            return
        if self.drag_busy():
            self.set_input_status(tr('拖放完成后可重新连接键鼠'))
            self.tray.showMessage('InputBridge', tr('拖放完成后可重新连接键鼠。'))
            return
        try:
            if not self.engine.enabled():
                return
            layout = self.engine.layout()
            if layout and layout['version'] == 2 and layout['controller_id'] != self.service.device_id:
                self.set_input_status(tr('正在同步主控布局'))
                self.reconnect_task = self.service.io_pool.submit(
                    self.service.follow_input_controller, layout['controller_id'], expected_layout=layout)
                self.reconnect_task.add_done_callback(self.reconnect_ready.emit)
            else:
                self.engine.reconnect()
        except Exception as error:
            self.set_input_status(tr(str(error)))
            self.tray.showMessage('InputBridge', tr(str(error)))

    def drag_busy(self):
        return bool(self.drag.context or self.drag.incoming or self.drag.resume_delivery or self.drag.resumed_local)

    def finish_reconnect(self, future):
        self.reconnect_task = None
        if self.quitting:
            return
        try:
            layout = future.result()
            if layout == self.engine.layout() and not self.drag_busy():
                self.engine.reconnect()
            else:
                self.refresh_engine()
        except Exception as error:
            self.set_input_status(tr(str(error)))
            self.tray.showMessage(tr('主控未同步'), tr(str(error)))

    def cancel_arrangement(self):
        if self.workspace.draft is None and self.workspace.selected is not None:
            self.workspace.select(self.workspace.selected)
        elif self.workspace.draft is not None and self.workspace.future is None:
            self.workspace.toggle_arrangement()
            self.workspace.show_hint('')

    def open_wheel_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('鼠标滚轮'))
        dialog.setMinimumWidth(340)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(22, 20, 22, 20)
        box.addWidget(WheelSettings(self))
        dialog.exec()
        dialog.deleteLater()

    def toggle_input(self):
        self.permission_timer.stop()
        self.workspace.refresh_power()
        if not self.input_switch.isEnabled() or self.workspace.draft is not None:
            return
        if self.drag_busy():
            self.set_input_status(tr('拖放结束后可切换键鼠状态'))
            return
        try:
            if self.engine.process.state() != QProcess.NotRunning:
                self.engine.stop_async()
                return
            self.engine.start_async(prompt_permission=True)
        except (OSError, TransferError, ValueError, subprocess.SubprocessError) as error:
            self.set_input_status(tr(str(error)))

    def retry_permission(self):
        if self.engine.process.state() != QProcess.NotRunning or self.quitting or self.permission_attempts >= 30:
            self.permission_timer.stop()
            return
        self.permission_attempts += 1
        if not self.engine.start_request and not self.workspace.future and self.workspace.draft is None:
            try:
                if self.engine.enabled() and self.engine.layout():
                    self.engine.start_async()
                else:
                    self.permission_timer.stop()
            except (ValueError, OSError, TransferError):
                self.permission_timer.stop()

    def request_input_permission(self):
        from .engine import mac_drag_helper
        try:
            subprocess.Popen([str(mac_drag_helper()), '--request-accessibility'], stdout=subprocess.DEVNULL)
        except OSError as error:
            self.set_input_status(tr(str(error)))

    def apply_saved_input(self, layout):
        try:
            if layout == self.engine.layout() and self.engine.enabled() and not self.drag_busy():
                self.engine.reconnect()
        except (OSError, TransferError, ValueError, subprocess.SubprocessError) as error:
            self.set_input_status(tr(str(error)))

    def confirm_remove_peer(self, ident):
        peer = self.service.peers.get(ident)
        if peer and QMessageBox.question(self, tr('取消配对'),
               tr('取消与「{}」的配对？').format(peer['name']),
               QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes:
            self.service.remove_peer(ident)

    def add_peer(self):
        dialog = PairDialog(self)
        dialog.exec()
        if not dialog.future:
            dialog.deleteLater()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def cancel_transfer(self):
        self.service.cancel_clipboard_transfer()

    def hide_completed_transfer(self):
        if not self.drag_busy() and self.cancel.isHidden():
            self.transfer.hide()
            self.drop_details.hide()

    def begin_transfer(self):
        self.dismiss_transfer.stop()
        self.drop_details.hide()
        self.progress.hide()
        self.cancel.hide()
        self.transfer_hint.clear()
        self.transfer.show()

    def show_drop_result(self, drag_id, rows, update=False):
        if update and self.drop_result_id != drag_id:
            return
        self.drop_result_id, self.drop_result_rows = drag_id, rows
        self.history.setVisible(True)
        self.drop_progress.finish(drag_id, rows)
        if update and self.drop_details.isHidden():
            return
        self.dismiss_transfer.stop()
        saved = sum(row['destination'] == 'saved' for row in rows)
        moved = sum(row['source'] == 'moved' for row in rows)
        unresolved = sum(row['source'] in ('unknown', 'recovery') for row in rows)
        retained = len(rows) - moved - unresolved
        outcome = [tr('已保存 {}/{} 项').format(saved, len(rows))]
        if retained:
            outcome.append(tr('保留原件 {} 项').format(retained))
        if unresolved:
            outcome.append(tr('原件待确认 {} 项').format(unresolved))
        if saved == moved == len(rows):
            outcome = [tr('已移动 {} 项').format(moved)]
            self.dismiss_transfer.start(4000)
        self.transfer_title.setText(' · '.join(outcome))
        self.transfer_hint.setText('')
        self.progress.hide()
        self.cancel.hide()
        self.drop_details.show()
        self.transfer.show()

    def open_drop_details(self):
        destination = {'saved': tr('已落盘'), 'failed': tr('落盘失败'), 'unconfirmed': tr('落盘未确认')}
        source = {'moved': tr('已移入废纸篓'), 'retained': tr('已保留'), 'recovery': tr('留在来源目录的暂存文件夹'),
                  'unknown': tr('状态待确认')}
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('拖放明细'))
        dialog.resize(600, 305)
        content = QTreeWidget(dialog)
        content.setHeaderLabels([tr('文件'), tr('目标'), tr('原件')])
        content.setRootIsDecorated(False)
        content.setUniformRowHeights(True)
        content.header().setSectionResizeMode(0, QHeaderView.Stretch)
        content.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        content.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for row in self.drop_result_rows:
            item = QTreeWidgetItem([row['name'], destination[row['destination']], source[row['source']]])
            item.setToolTip(0, row['name'])
            content.addTopLevelItem(item)
        QVBoxLayout(dialog).addWidget(content)
        dialog.exec()
        dialog.deleteLater()

    def drain_events(self):
        while True:
            try:
                event = self.service.events.get_nowait()
            except queue.Empty:
                break
            self.apply_event(event)

    def apply_event(self, event):
        kind = event["kind"]
        if "revision" in event and event["revision"] != self.service.revision:
            return
        if "generation" in event and event["generation"] != self.service.receive_generation:
            return
        if kind == "peers":
            self.engine.revoke_removed_peers()
            self.workspace.refresh()
        elif kind == 'input-layout':
            layout = event['layout']
            try:
                if layout != self.engine.layout():
                    return
            except (OSError, TransferError, ValueError):
                return
            self.workspace.refresh()
            if self.engine.apply_layout_revocation(layout):
                self.set_input_status(tr('布局已更新 · 请重新连接'))
            else:
                self.set_input_status(self.engine.layout_saved_status(layout))
        elif kind == 'drop-result':
            self.show_drop_result(event['drag_id'], event['rows'])
        elif kind.startswith('drag-'):
            try:
                self.drag.service_event(event)
            except Exception as error:
                self.drag.fail(error)
        elif kind == "paused":
            if event['paused']:
                self.drag.stop()
            else:
                from PySide6.QtCore import QProcess
                if self.engine.process.state() == QProcess.Running:
                    self.drag.start()
            self.enabled.blockSignals(True)
            self.enabled.setChecked(not event["paused"])
            self.enabled.blockSignals(False)
            self.pause_action.setChecked(not event['paused'])
            self.workspace.update_view()
            self.transfer.hide()
            self.progress.hide()
            self.cancel.hide()
        elif kind == "preparing":
            self.begin_transfer()
            self.transfer_title.setText(tr('准备文件…'))
            self.transfer_hint.setText("")
            self.cancel.show()
        elif kind == "offered":
            self.begin_transfer()
            self.dismiss_transfer.start(3000)
            self.transfer_title.setText(tr('已准备 %s 项') % event["count"])
            self.transfer_hint.setText(human_size(event["total"]))
            self.cancel.hide()
        elif kind == "receiving":
            self.begin_transfer()
            if self.clipboard:
                self.clipboard.retire_previous_receive()
            self.transfer_title.setText(tr('正在接收'))
            self.transfer_hint.setText(event["peer"])
            self.progress.setValue(0)
            self.progress.show()
            self.cancel.show()
        elif kind == "progress":
            self.progress.setValue(int(100 * event["done"] / max(event["total"], 1)))
        elif kind == "ready":
            with self.service.lock:
                valid = (event["revision"] == self.service.revision and not self.service.paused and
                         event["generation"] == self.service.receive_generation)
            if not valid:
                return
            if self.clipboard:
                try:
                    self.clipboard.publish(event["paths"], event["offer_id"], event.get("image", False))
                    self.service.clipboard_changed(None)
                except OSError as error:
                    self.apply_event({"kind": "error", "message": tr(str(error))})
                    return
            self.transfer.show()
            self.dismiss_transfer.start(3500)
            self.transfer_title.setText(tr('已接收图片') if event.get("image") else tr('已接收 %s 项') % len(event["paths"]))
            self.transfer_hint.setText("")
            self.progress.hide()
            self.cancel.hide()
        elif kind in ("error", "cancelled"):
            self.begin_transfer()
            if kind == "cancelled":
                self.dismiss_transfer.start(3000)
            self.transfer_title.setText(tr('传输失败') if kind == "error" else tr('已取消'))
            self.transfer_hint.setTextFormat(Qt.PlainText)
            self.transfer_hint.setText(tr(event.get("message", "")))
            self.progress.hide()
            self.cancel.hide()

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
            return
        if self.tray.isVisible():
            self.hide()
        else:
            self.showMinimized()
        event.ignore()

    def quit_app(self):
        self.quitting = True
        self.service.event_wakeup = None
        self.drag.stop()
        self.drop_progress.close()
        self.engine.stop()
        self.tray.hide()
        QApplication.quit()


def human_size(value):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return ("%.1f %s" if unit != "B" else "%.0f %s") % (value, unit)
        value /= 1024
