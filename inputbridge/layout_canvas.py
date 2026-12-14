"""The screen map uses the same grid as the input engine."""
from .i18n import tr
from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from .art import gradient, monitor, panorama, tone
from .engine import validate_layout
from .files import TransferError


def legal_slots(positions, current):
    if current not in positions or len(positions) < 2:
        return set()
    occupied = set(positions.values())
    slots = set()
    candidate = {k: list(v) for k, v in positions.items()}
    for key, (x, y) in positions.items():
        if key == current:
            continue
        for dx, dy in ARROWS.values():
            dest = (x + dx, y + dy)
            if dest in occupied or dest in slots:
                continue
            candidate[current] = list(dest)
            try:
                validate_layout(dict(version=2, controller_id=current, positions=candidate), current, positions)
            except TransferError:
                continue
            slots.add(dest)
    return slots


ARROWS = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0),
          Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}


class ScreenTile(QAbstractButton):
    def __init__(self, ident, parent):
        super().__init__(parent)
        self.ident = ident
        self.role = ''
        self.setCheckable(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        parent = self.parent()
        targeted = parent.destination == parent.positions.get(self.ident)
        selected = parent.selected == self.ident or (self.hasFocus() and self.testAttribute(Qt.WA_KeyboardFocusChange))
        x = parent.positions[self.ident][0]
        columns = [pos[0] for pos in parent.positions.values()]
        stride = 1600 / (1 + max(columns) - min(columns))
        crop = QRectF((x - min(columns)) * stride, 0, stride, 455)
        compact = self.height() < 76 or self.width() < 84
        label_height = 0 if compact else 25 if parent.editing else 51
        width = min(self.width()-12, (self.height()-label_height-10)*1.52)
        height = width / 1.52
        top = (self.height()-label_height-height)/2
        frame = QRectF((self.width()-width)/2, top, width, height)
        laptop = any(word in self.text().lower() for word in ('book', 'laptop', 'thinkpad'))
        if parent.press and parent.press[0] == self.ident and parent.destination is not None:
            painter.setOpacity(.5)
        monitor(painter, frame, parent.wallpaper, crop, laptop,
                self.ident == parent.controller and not parent.editing and not compact, selected, targeted)
        font = QFont(self.font())
        font.setPixelSize(12 if compact or parent.editing else 14)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        if compact:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 0, 0, 160))
            painter.drawRoundedRect(frame.adjusted(2, 1, -2, -4), 4, 4)
            painter.setPen(Qt.white)
            painter.drawText(self.rect(), Qt.AlignCenter, str(parent.number(self.ident)))
        else:
            rect = QRectF(1, frame.bottom()+8, self.width()-2, 20)
            painter.setPen(tone('#19191b', '#f7f7fa'))
            painter.drawText(rect, Qt.AlignCenter, painter.fontMetrics().elidedText(
                self.text(), Qt.ElideRight, int(rect.width())))
            if self.role and not parent.editing:
                font.setPixelSize(12)
                font.setWeight(QFont.Normal)
                painter.setFont(font)
                painter.setPen(tone('#bd251c', '#ff8178') if tr('未连接') in self.role else tone('#68686c', '#bfbfc4'))
                painter.drawText(rect.translated(0, 20), Qt.AlignCenter, painter.fontMetrics().elidedText(
                    self.role, Qt.ElideRight, int(rect.width())))
        painter.end()


class ScreenMap(QWidget):
    selected_screen = Signal(str)
    moved = Signal(str, int, int)
    removed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(155)
        self.setAccessibleName(tr('电脑屏幕布局'))
        self.wallpaper = panorama()
        self.controller = None
        self.targets = set()
        self.positions = {}
        self.tiles = {}
        self.selected = None
        self.editing = False
        self.press = None
        self.destination = None
        self.cell = (1, 1)
        self.origin = QPoint()
        self.tile_size = (1, 1)

    def set_screens(self, positions, names, roles, selected, editing):
        snapshot = {ident: tuple(point) for ident, point in positions.items()}
        if snapshot != self.positions or editing != self.editing:
            self.press = None
            self.destination = None
        self.positions = snapshot
        self.selected = selected
        self.editing = editing
        for ident in self.tiles.keys() - positions.keys():
            tile = self.tiles.pop(ident)
            tile.hide()
            tile.deleteLater()
        for ident in positions:
            if ident not in self.tiles:
                tile = self.tiles[ident] = ScreenTile(ident, self)
                tile.installEventFilter(self)
                tile.clicked.connect(lambda _checked, device=ident: self.selected_screen.emit(device))
                tile.show()
            tile = self.tiles[ident]
            name = names.get(ident, tr('其他屏幕'))
            role = roles.get(ident, '')
            tile.setText(name)
            tile.setChecked(ident == selected)
            tile.role = role
            tile.setAccessibleName('，'.join(filter(None, (name, role))))
            tile.setToolTip(' · '.join(filter(None, (name, role))))
            tile.setCursor(Qt.OpenHandCursor if editing else Qt.PointingHandCursor)
            tile.update()
        self.targets = legal_slots(self.positions, selected) if editing else set()
        y = [point[1] for point in [*self.positions.values(), *self.targets]]
        rows = max(y) - min(y) + 1 if y else 1
        self.setMinimumHeight(max(184 if not editing else 214, min(350, rows * 112)))
        self.position_tiles()
        self.update()

    def number(self, ident):
        return sorted(self.positions, key=lambda i: self.positions[i][::-1]).index(ident)+1

    def position_tiles(self):
        if not self.positions:
            return
        xs, ys = zip(*self.positions.values(), *self.targets)
        columns, rows = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        width = min(204 if columns < 3 else 175, (self.width() - 28) // columns)
        height = min(193, (self.height() - 8) // rows)
        self.tile_size = (max(24, width), max(26, height))
        cell_x, cell_y = self.cell = self.tile_size
        self.origin = QPoint(
            (self.width() - self.tile_size[0] - (min(xs) + max(xs)) * cell_x) // 2,
            (self.height() - self.tile_size[1] - (min(ys) + max(ys)) * cell_y) // 2,
        )
        for ident, (x, y) in self.positions.items():
            self.tiles[ident].setGeometry(self.tile_rect(x, y))

    def tile_rect(self, x, y):
        return QRect(self.origin.x() + x * self.cell[0], self.origin.y() + y * self.cell[1], *self.tile_size)

    def resizeEvent(self, event):
        self.position_tiles()
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), gradient(0, 0, 0, self.height(), tone('#ffffff','#212123'),
                                               tone('#f6f6f6','#19191b')))
        if self.editing:
            painter.setPen(QPen(tone('#dedede', '#424245'), 1.3, Qt.SolidLine, Qt.RoundCap))
            for x in range(8, self.width(), 14):
                for y in range(8, self.height(), 14):
                    painter.drawPoint(x, y)
            for point in self.targets:
                target = QRectF(self.tile_rect(*point)).adjusted(7, 7, -7, -7)
                active = point == self.destination
                painter.setBrush(tone('#202022', '#fefefe') if active else tone('#ffffff', '#212123'))
                painter.setPen(QPen(tone('#c5c5c7', '#69696b'), 1, Qt.DashLine))
                painter.drawRoundedRect(target, 7, 7)
                painter.setPen(tone('#ffffff', '#181818') if active else tone('#666668', '#bcbcbc'))
                painter.drawText(target, Qt.AlignCenter, '＋')
        painter.end()

    def mouseReleaseEvent(self, event):
        if self.editing and event.button() == Qt.LeftButton:
            for point in self.targets:
                if self.tile_rect(*point).contains(event.position().toPoint()):
                    self.moved.emit(self.selected, *point)
                    return
        super().mouseReleaseEvent(event)

    def set_drop_target(self, position):
        if position == self.destination:
            return
        previous = self.destination
        self.destination = position
        self.update()
        for ident, cell in self.positions.items():
            if cell in (previous, position) or (self.press and self.press[0] == ident):
                self.tiles[ident].update()

    def eventFilter(self, tile, event):
        if not self.editing:
            return super().eventFilter(tile, event)
        ident = tile.ident
        kind = event.type()
        if kind == QEvent.KeyPress and event.key() in ARROWS:
            x, y = self.positions[ident]
            dx, dy = ARROWS[event.key()]
            self.selected_screen.emit(ident)
            self.moved.emit(ident, x + dx, y + dy)
            return True
        if kind == QEvent.KeyPress and event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.removed.emit(ident)
            return True
        if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            self.press = (ident, tile.mapTo(self, event.position().toPoint()))
            self.targets = {point for point in legal_slots(self.positions, ident)
                            if self.rect().contains(self.tile_rect(*point).center())}
            self.update()
        elif kind == QEvent.MouseMove and self.press and self.press[0] == ident:
            point = tile.mapTo(self, event.position().toPoint())
            if self.destination is not None or (point - self.press[1]).manhattanLength() >= QApplication.startDragDistance():
                center = self.tile_rect(*self.positions[ident]).center()
                offset = point - self.press[1] + center - self.tile_rect(0, 0).center()
                self.set_drop_target((round(offset.x() / self.cell[0]), round(offset.y() / self.cell[1])))
                tile.setCursor(Qt.ClosedHandCursor)
                return True
        elif kind == QEvent.MouseButtonRelease and self.press and self.press[0] == ident:
            point = tile.mapTo(self, event.position().toPoint())
            destination = self.destination
            self.press = None
            self.set_drop_target(None)
            if destination is not None:
                tile.setDown(False)
                tile.setCursor(Qt.OpenHandCursor)
                tile.update()
                self.targets = legal_slots(self.positions, self.selected)
                self.update()
                if self.rect().contains(point) and (destination in self.positions.values() or
                                                     destination in legal_slots(self.positions, ident)):
                    self.selected_screen.emit(ident)
                    self.moved.emit(ident, *destination)
                return True
        return super().eventFilter(tile, event)
