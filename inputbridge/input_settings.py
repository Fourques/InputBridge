"""Native setup for our bundled input engine; no upstream settings application."""
from .i18n import tr
from PySide6.QtCore import QProcess, QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton,
                               QScrollArea, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout, QWidget)

from . import scroll
from .engine import validate_layout
from .files import TransferError
from .layout_canvas import ScreenMap


def disclosure(label, content):
    toggle = QToolButton()
    toggle.setText(label)
    toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    toggle.setArrowType(Qt.RightArrow)
    toggle.setCheckable(True)
    content.hide()

    def reveal(visible):
        toggle.setArrowType(Qt.DownArrow if visible else Qt.RightArrow)
        content.setVisible(visible)
        if not visible:
            content.window().adjustSize()

    toggle.toggled.connect(reveal)
    return toggle


class WheelSettings(QWidget):
    def __init__(self, window):
        super().__init__()
        self.engine = window.engine
        current = scroll.load(window.service.profile)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.controls = {}
        for label, first, second in [
            (tr('本机平滑'), 'smooth_vertical', 'smooth_horizontal'),
            (tr('本机反向'), 'reverse_vertical', 'reverse_horizontal'),
            (tr('跨屏反向'), 'remote_reverse_vertical', 'remote_reverse_horizontal'),
        ]:
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addStretch()
            for key, title in [(first, tr('上下')), (second, tr('左右'))]:
                check = QCheckBox(title)
                check.setAccessibleName(label + title)
                check.setChecked(current[key])
                self.controls[key] = check
                row.addWidget(check)
            box.addLayout(row)

        def number(target, key, title, suffix, step):
            row = QHBoxLayout()
            row.addWidget(QLabel(title))
            row.addStretch()
            spin = QSpinBox()
            spin.setAccessibleName(title)
            spin.setRange(*scroll.LIMITS[key])
            spin.setSingleStep(step)
            spin.setSuffix(suffix)
            spin.setValue(current[key])
            self.controls[key] = spin
            row.addWidget(spin)
            target.addLayout(row)

        number(box, 'speed', tr('速度'), '%', 10)
        advanced = QWidget()
        more = QVBoxLayout(advanced)
        more.setContentsMargins(0, 0, 0, 0)
        number(more, 'step', tr('步长'), ' px', 2)
        number(more, 'duration_ms', tr('缓动'), ' ms', 10)
        box.addWidget(disclosure(tr('高级'), advanced), alignment=Qt.AlignLeft)
        box.addWidget(advanced)
        bottom = QHBoxLayout()
        self.status = QLabel('')
        self.status.setWordWrap(True)
        self.status.setContentsMargins(23, 0, 23, 0)
        apply = QPushButton(tr('应用'))
        apply.clicked.connect(self.save)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(apply)
        box.addLayout(bottom)

    def save(self):
        value = {key: control.isChecked() if key in scroll.FLAGS else control.value()
                 for key, control in self.controls.items()}
        try:
            self.status.setText(tr(self.engine.save_wheel(value)))
        except OSError:
            self.status.setText(tr('无法保存滚轮设置'))


class DeviceName(QPushButton):
    def __init__(self):
        super().__init__()
        self.full_name = ''
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def set_device_name(self, name):
        self.full_name = name
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.update_caption()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_caption()

    def update_caption(self):
        self.setText(self.fontMetrics().elidedText(self.full_name, Qt.ElideRight, max(0, self.width() - 4)))


class InputWorkspace(QWidget):
    applied = Signal(object)

    def __init__(self, window):
        super().__init__(window)
        self.main_window = window
        self.service = window.service
        self.engine = window.engine
        self.local_id = self.service.device_id
        self.saved = None
        self.draft = None
        self.selected = None
        self.normal_height = None
        self.future = None
        self.rows = {}
        self.applied.connect(self.finish_apply, Qt.QueuedConnection)

        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(9)
        header = QHBoxLayout()
        header.setContentsMargins(23, 0, 16, 0)
        section = self.counter = QLabel()
        section.setObjectName('muted')
        header.addWidget(section)
        header.addStretch()
        self.arrange = QPushButton(tr('排列'))
        self.arrange.setObjectName('plain')
        self.arrange.clicked.connect(self.toggle_arrangement)
        header.addWidget(self.arrange)
        self.commit = QPushButton(tr('应用'))
        self.commit.setObjectName('primary')
        self.commit.clicked.connect(self.save_draft)
        header.addWidget(self.commit)
        self.position = QPushButton(tr('移动'))
        position_menu = QMenu(self.position)
        for text, dx, dy in [(tr('向左移动'), -1, 0), (tr('向上移动'), 0, -1),
                             (tr('向下移动'), 0, 1), (tr('向右移动'), 1, 0)]:
            position_menu.addAction(text, lambda checked=False, x=dx, y=dy: self.nudge(x, y))
        self.position.setMenu(position_menu)
        self.position.setObjectName('plainMenu')
        header.insertWidget(2, self.position)
        self.power = window.input_switch
        self.add_first = QPushButton(tr('添加设备'))
        self.add_first.setObjectName('primary')
        self.add_first.clicked.connect(window.add_peer)
        header.addWidget(self.add_first)
        box.addLayout(header)

        self.canvas = ScreenMap(self)
        self.canvas.selected_screen.connect(self.select)
        self.canvas.moved.connect(self.move_screen)
        self.canvas.removed.connect(self.remove_screen)
        box.addWidget(self.canvas, 1)
        self.status = QLabel()
        self.status.setObjectName('muted')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setContentsMargins(23, 0, 23, 0)
        box.addWidget(self.status)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setObjectName('muted')
        self.hint.setContentsMargins(23, 0, 23, 0)
        self.hint.setWordWrap(True)
        self.hint.hide()
        box.addWidget(self.hint)

        self.devices_header = QWidget()
        devices = QHBoxLayout(self.devices_header)
        devices.setContentsMargins(23, 0, 16, 0)
        section = QLabel(tr('待排列'))
        section.setObjectName('muted')
        devices.addWidget(section)
        box.addWidget(self.devices_header)

        scroll = self.scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        list_content = QWidget()
        list_content.setObjectName('deviceList')
        scroll.viewport().setAutoFillBackground(False)
        self.device_list = QVBoxLayout(list_content)
        self.device_list.setContentsMargins(0, 0, 0, 0)
        self.device_list.setSpacing(0)
        self.device_list.addStretch()
        scroll.setWidget(list_content)
        box.addWidget(scroll)
        self.refresh()

    def refresh(self):
        with self.service.lock:
            self.names = {self.local_id: self.service.name, **{
                ident: peer['name'] for ident, peer in self.service.peers.items()
            }}
            self.online = dict(self.service.online)
            self.remote_paused = dict(self.service.remote_paused)
            self.platforms = dict(self.service.platforms)
            try:
                self.saved = self.engine.layout()
            except (OSError, TransferError, ValueError):
                self.saved = None
        if self.draft is not None:
            removed = self.draft.keys() - self.names.keys()
            for ident in removed:
                self.draft.pop(ident)
        for ident in self.rows.keys() - self.names.keys():
            self.rows.pop(ident).deleteLater()
        for ident in self.names:
            if ident != self.local_id and ident not in self.rows:
                self.create_row(ident)
        self.update_view()

    def create_row(self, ident):
        row = QFrame()
        row.setObjectName('deviceRow')
        row.setFixedHeight(41)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(21, 3, 15, 3)
        layout.setSpacing(8)
        name = row.name = DeviceName()
        name.setObjectName('deviceName')
        name.clicked.connect(lambda _checked: self.select(ident))
        layout.addWidget(name, 1)
        status = row.status = QLabel()
        status.setObjectName('deviceStatus')
        layout.addWidget(status)
        join = row.join = QPushButton(tr('加入'))
        join.setObjectName('plain')
        join.clicked.connect(lambda _checked: self.add_screen(ident))
        layout.addWidget(join)
        more = row.more = QPushButton('⋯')
        more.setObjectName('more')
        menu = QMenu(more)
        menu.aboutToShow.connect(lambda: self.device_menu(ident, menu))
        more.setMenu(menu)
        more.setFixedSize(28, 28)
        layout.addWidget(more)
        self.rows[ident] = row
        self.device_list.insertWidget(self.device_list.count() - 1, row)

    def device_menu(self, ident, menu):
        menu.clear()
        if self.draft is not None:
            if ident in self.draft:
                menu.addAction(tr('移出布局'), lambda: self.remove_screen(ident))
            else:
                join = menu.addAction(tr('加入布局'), lambda: self.add_screen(ident))
                join.setEnabled(len(self.draft) < 8)
            return
        if self.online.get(ident) is False:
            menu.addAction(tr('重新连接'), self.main_window.reconnect)
        elif self.saved and ident == self.saved['controller_id']:
            menu.addAction(tr('同步主控布局'), lambda: self.follow(ident))
        else:
            menu.addAction(tr('跟随这台电脑的键鼠'), lambda: self.follow(ident))
        menu.addSeparator()
        menu.addAction(tr('取消配对'), lambda: self.main_window.confirm_remove_peer(ident))

    def select(self, ident):
        self.selected = None if self.draft is None and self.selected == ident else ident
        self.update_view()

    def toggle_arrangement(self):
        if self.future is not None or self.main_window.reconnect_task is not None:
            return
        if self.draft is not None:
            self.draft = None
            self.selected = None
            self.show_hint('')
        else:
            self.normal_height = self.main_window.height()
            occupied = self.saved['positions'] if self.saved else {self.local_id: [0, 0]}
            self.draft = {ident: pos for ident, pos in occupied.items() if ident in self.names}
            if self.selected not in self.draft:
                self.selected = next((i for i in self.draft if i != self.local_id), self.local_id)
            if len(self.draft) == 1 and len(self.names) == 2:
                ident = next(ident for ident in self.names if ident != self.local_id)
                self.add_screen(ident)
        self.update_view()

    def file_status(self, ident):
        if self.service.paused:
            return tr('文件已暂停')
        if self.online.get(ident) is False:
            return tr('文件未连接')
        if self.remote_paused.get(ident):
            return tr('对端已暂停')
        return tr('文件已连接') if self.online.get(ident) else tr('文件待确认')

    def key_status(self, ident):
        layout = self.engine.active_layout
        if not layout:
            return tr('键鼠未启用')
        if ident not in layout['positions']:
            return tr('键鼠待配置')
        if layout['controller_id'] == self.local_id:
            if ident in self.engine.input_peers:
                return tr('键鼠已连接')
            if self.engine.link_state == 'Listening':
                return tr('键鼠未连接')
        elif layout['controller_id'] == ident:
            if self.engine.link_state == 'Connected':
                return tr('键鼠已连接')
            if self.engine.link_state == 'Disconnected':
                return tr('键鼠未连接')
        return tr('键鼠待确认')

    def update_view(self):
        editing = self.draft is not None
        has_peers = bool(self.rows)
        positions = self.draft if editing else (
            self.saved['positions'] if self.saved else {self.local_id: [0, 0]})
        host = self.local_id if editing or not self.saved else self.saved['controller_id']
        if self.selected not in positions:
            self.selected = self.local_id if editing else None
        roles = {self.local_id: tr('本机')}
        if editing or self.saved:
            roles[host] = tr('本机 · 主控') if host == self.local_id else tr('主控')
        alert = False
        for ident in positions:
            if ident == self.local_id:
                continue
            status = self.file_status(ident)
            if status in (tr('文件未连接'), tr('对端已暂停')):
                roles[ident] = status
                alert |= status == tr('文件未连接')
            elif self.key_status(ident) == tr('键鼠未连接'):
                roles[ident] = tr('键鼠未连接')
                alert = True
            elif ident not in roles:
                system = self.platforms.get(ident)
                roles[ident] = (system if system and system.lower() not in self.names.get(ident, '').lower()
                                else tr('副屏') if not self.online.get(ident) else tr('已连接'))
        self.canvas.controller = self.engine.active_layout['controller_id'] if self.engine.active_layout else None
        self.counter.setText(tr('排列屏幕') if editing else tr('{} 台设备').format(len(positions)) if has_peers else tr('尚未配对'))
        self.main_window.reconnect_button.setText(tr('重新连接') if alert else '')
        self.canvas.set_screens(positions, self.names, roles, self.selected, editing)
        self.canvas.setEnabled(self.future is None)
        self.counter.setTextFormat(Qt.PlainText)
        if not editing and len(positions) >= 6:
            focus = self.selected or host
            name = self.names.get(focus, tr('其他屏幕'))
            self.counter.setText(self.counter.fontMetrics().elidedText(
                f'{self.canvas.number(focus)} · {name}', Qt.ElideRight, 220))
        self.arrange.setIconSize(QSize(0, 0) if editing else QSize(17, 17))
        self.arrange.setText(tr('取消') if editing else tr('本机作为主控') if host != self.local_id else tr('排列'))
        self.arrange.setVisible(editing or has_peers)
        self.arrange.setEnabled(self.future is None and (editing or len(self.names) >= 2))
        self.commit.setVisible(editing)
        self.position.setVisible(editing)
        self.position.setEnabled(self.future is None and self.selected in positions)
        self.main_window.reconnect_button.setVisible(has_peers and not editing)
        self.main_window.add_button.setVisible(has_peers and not editing)
        self.main_window.file_controls.setVisible(has_peers and not editing)
        waiting = self.rows.keys() - positions.keys()
        self.devices_header.setVisible(bool(waiting))
        count = len(waiting) + int(self.selected in self.rows and self.selected in positions)
        self.scroll.setFixedHeight(min(123, count * 41))
        self.scroll.setVisible(bool(count))
        self.add_first.setVisible(not has_peers and not editing)
        self.power.setVisible(has_peers and not editing)
        self.refresh_status()
        for ident, row in self.rows.items():
            name = self.names[ident]
            joining = editing and ident not in positions
            row.name.set_device_name(name)
            row.setVisible(ident in waiting or self.selected == ident)
            device_status = self.file_status(ident)
            if ident in positions and not editing:
                device_status = self.key_status(ident) + ' · ' + device_status
            if editing and not joining:
                device_status = ''
            row.status.setText(device_status)
            row.name.setAccessibleDescription(device_status)
            row.join.setVisible(joining)
            row.join.setEnabled(self.future is None and len(positions) < 8)
            row.join.setAccessibleName(tr('将 {} 加入屏幕布局').format(name))
            row.name.setEnabled(ident in positions)
            row.more.setAccessibleName(tr('{} 的设备操作').format(name))
            row.more.setEnabled(self.future is None)
            selected = ident == self.selected and ident in positions
            if row.property('selected') != selected:
                row.setProperty('selected', selected)
                row.style().unpolish(row)
                row.style().polish(row)
        if editing:
            error = self.draft_error()
            self.commit.setEnabled(self.future is None and self.has_draft_changes() and not error)
            if len(self.draft) < 2:
                info = tr('将设备加入屏幕布局。')
            else:
                info = error
            if self.future is None:
                self.show_hint(info)
        self.refresh_power()
        if not editing and self.normal_height:
            from PySide6.QtCore import QTimer
            height, self.normal_height = self.normal_height, None
            QTimer.singleShot(0, lambda: self.main_window.resize(self.main_window.width(), height)
                              if self.draft is None else None)

    def refresh_status(self):
        inactive = {'', tr('键鼠未启用'), tr('键鼠已停止'), tr('布局已保存')}
        text = self.status.text()
        quiet = text.startswith(tr('键鼠已连接 · ')) or text.endswith(tr('台副屏已连接键鼠')) or text.endswith(tr(' · 键鼠已启动'))
        self.status.setVisible(bool(self.rows) and self.draft is None and text not in inactive and not quiet)

    def refresh_power(self):
        running = self.engine.process.state() != QProcess.NotRunning
        self.power.setChecked(running)
        self.power.setToolTip(tr('停止键鼠') if running else tr('启用键鼠') if self.saved else tr('先排列屏幕'))
        self.power.setEnabled((running or self.saved is not None) and
                              not self.engine.reconnecting and not self.engine.stopping and
                              self.engine.start_request is None and self.future is None)

    def show_hint(self, text):
        self.hint.setText(text)
        self.hint.setVisible(bool(text))

    def draft_error(self):
        if self.draft is None:
            return tr('请先排列屏幕')
        try:
            validate_layout({'version': 2, 'controller_id': self.local_id, 'positions': self.draft},
                            self.local_id, self.names)
        except TransferError as error:
            return tr(str(error))
        return ''

    def has_draft_changes(self):
        return (self.saved is None or self.saved['controller_id'] != self.local_id or
                self.saved['positions'] != self.draft)

    def add_screen(self, ident):
        if self.future is not None or self.draft is None or ident not in self.names or ident in self.draft or len(self.draft) >= 8:
            return
        occupied = {tuple(point) for point in self.draft.values()}
        for x, y in sorted(occupied, key=lambda point: (abs(point[0]) + abs(point[1]), point)):
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                nx, ny = x + dx, y + dy
                if -4 <= nx <= 4 and -4 <= ny <= 4 and (nx, ny) not in occupied:
                    self.draft[ident] = [nx, ny]
                    self.select(ident)
                    return

    def move_screen(self, ident, x, y):
        if self.future is not None or self.draft is None or ident not in self.draft or any(abs(n) > 4 for n in (x, y)):
            return
        point = [x, y]
        other = next((key for key, value in self.draft.items() if value == point), None)
        if other:
            self.draft[other] = self.draft[ident]
        self.draft[ident] = point
        self.select(ident)

    def nudge(self, dx, dy):
        if self.draft is not None and self.selected in self.draft:
            x, y = self.draft[self.selected]
            self.move_screen(self.selected, x + dx, y + dy)

    def remove_screen(self, ident):
        if self.future is None and self.draft is not None and ident != self.local_id and ident in self.draft:
            self.draft.pop(ident)
            self.select(self.local_id)

    def save_draft(self):
        if self.future is not None or not self.has_draft_changes() or self.draft_error():
            return
        if self.main_window.drag_busy():
            self.show_hint(tr('拖放结束后再应用布局。'))
            return
        layout = {'version': 2, 'controller_id': self.local_id, 'positions': dict(self.draft)}
        self.submit(self.service.configure_input, layout)

    def follow(self, ident):
        if self.main_window.drag_busy():
            self.show_hint(tr('拖放结束后再切换主控。'))
        elif self.future is None:
            self.submit(self.service.follow_input_controller, ident)

    def submit(self, operation, value):
        self.future = self.service.io_pool.submit(operation, value)
        self.future.add_done_callback(self.applied.emit)
        self.update_view()
        self.show_hint(tr('正在应用布局…'))

    def finish_apply(self, future):
        self.future = None
        if self.main_window.quitting:
            return
        try:
            layout = future.result()
        except (OSError, TransferError, ValueError) as error:
            self.update_view()
            self.show_hint(tr(str(error)))
            return
        self.draft = None
        self.selected = None
        self.refresh()
        self.show_hint('')
        self.main_window.apply_saved_input(layout)
