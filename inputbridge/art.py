"""Small native illustrations. The panorama never captures desktop contents."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication


def dark():
    return bool(QApplication.instance().property('night'))


def tone(day, night):
    return QColor(night if dark() else day)


def mark(size, template=False, light_tile=False, bare=False):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 32, size / 32)
    p.setPen(Qt.NoPen)
    if not template and not bare:
        p.setBrush(QColor('#ffffff' if light_tile else '#171719'))
        p.drawRoundedRect(QRectF(1, 1, 30, 30), 7, 7)
        p.translate(4, 4)
        p.scale(.75, .75)
    ink = tone('#19191b', '#f7f7f7') if bare else QColor('#111111' if light_tile or template else '#ffffff')
    p.setBrush(ink)
    p.drawRoundedRect(QRectF(1, 4, 20, 15), 4, 4)
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.drawRoundedRect(QRectF(9, 11, 22, 17), 5, 5)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    p.drawRoundedRect(QRectF(11, 13, 20, 15), 4, 4)
    if not template:
        p.setBrush(QColor('#ed372d'))
        p.drawRoundedRect(QRectF(11, 13, 10, 6), 2.8, 2.8)
    p.end()
    return pix


def gradient(x, y, w, h, a, b):
    g = QLinearGradient(x, y, x+w, y+h)
    g.setColorAt(0, QColor(a))
    g.setColorAt(1, QColor(b))
    return g


def panorama():
    img = QImage(1600, 500, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.fillRect(img.rect(), gradient(0, 0, 1550, 490, '#f6f6f7', '#747477'))
    for start, curve, colors in [
        (88, (560, 231, 1150, 473, 1600, 323), ('#dededf', '#49494c')),
        (491, (640, 519, 918, 92, 1600, 55), ('#f5f5f5', '#29292d')),
        (410, (820, 440, 930, 27, 1600, 199), ('#29292c', '#b2b2b4')),
        (218, (833, 492, 1100, 151, 1600, 300), ('#121215', '#656569')),
        (325, (610, 528, 1110, 289, 1600, 431), ('#101013', '#27272a')),
    ]:
        ridge = QPainterPath(QPointF(0, start))
        ridge.cubicTo(*curve)
        ridge.lineTo(1600, 500)
        ridge.lineTo(0, 500)
        p.fillPath(ridge, gradient(0, 0, 1480, 500, *colors))
    p.end()
    return img


def monitor(p, frame, image, crop, laptop, pointer, selected, targeted):
    p.save()
    p.translate(frame.topLeft())
    p.scale(frame.width()/160, frame.height()/105)
    p.setPen(Qt.NoPen)
    if laptop:
        body = QRectF(7, 6, 146, 94)
        p.setBrush(gradient(0, 99, 0, 6, '#dfdfe1', '#85858a'))
        p.drawRoundedRect(QRectF(0, 99, 160, 6), 4, 4)
        p.setBrush(QColor('#858589'))
        p.drawRoundedRect(QRectF(66, 99, 28, 3), 1.5, 1.5)
    else:
        body = QRectF(0, 0, 160, 89)
        p.setBrush(gradient(0, 87, 0, 15, '#626265', '#dbdbdd'))
        p.drawRect(QRectF(69, 88, 22, 15))
        p.setBrush(QColor('#acacae'))
        p.drawRoundedRect(QRectF(55, 102, 50, 3), 1.5, 1.5)
    p.setBrush(QColor('#151517'))
    p.setPen(QPen(tone('#28282a', '#77777a'), 1))
    p.drawRoundedRect(body, 9, 9)
    if selected or targeted:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor('#ec3d33') if targeted else tone('#19191b', '#ffffff'), 2.1))
        p.drawRoundedRect(body.adjusted(-4, -4, 4, 4), 12, 12)
    content = body.adjusted(4, 4, -4, -4)
    clip = QPainterPath()
    clip.addRoundedRect(content, 5, 5)
    p.setClipPath(clip)
    p.drawImage(content, image, crop)
    p.setPen(Qt.NoPen)
    if laptop:
        p.setBrush(QColor('#151517'))
        p.drawRoundedRect(QRectF(67, 7, 26, 7), 3, 3)
    if pointer:
        path = QPainterPath(QPointF(96, 42))
        for point in [(118, 55), (108, 58), (103, 68)]:
            path.lineTo(*point)
        path.closeSubpath()
        p.setPen(QPen(QColor('#ffffff'), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor('#ef392f'))
        p.drawPath(path)
    p.restore()


def glyph(kind, size=20):
    pix = QPixmap(size*2, size*2)
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(2)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size/24, size/24)
    p.setPen(QPen(tone('#19191b', '#f6f6f8'), 1.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == 'add':
        p.drawLine(4, 12, 20, 12)
        p.drawLine(12, 4, 12, 20)
    elif kind == 'keyboard':
        p.drawRoundedRect(QRectF(1.5, 5, 21, 14), 2, 2)
        for x in (6, 10, 14, 18):
            for y in (9, 12):
                p.drawPoint(x, y)
        p.drawLine(8, 15, 16, 15)
    elif kind == 'folder':
        path = QPainterPath(QPointF(2, 7))
        path.lineTo(2, 5)
        path.lineTo(9, 5)
        path.lineTo(12, 8)
        path.lineTo(22, 8)
        path.lineTo(22, 20)
        path.lineTo(2, 20)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(2, 11, 22, 11)
    elif kind == 'refresh':
        for _ in range(2):
            p.drawArc(QRectF(3.5, 3.5, 17, 17), 14*16, 142*16)
            p.drawLine(4, 3, 4, 9)
            p.drawLine(4, 9, 10, 9)
            p.translate(24, 24)
            p.rotate(180)
    elif kind == 'arrange':
        p.drawRoundedRect(QRectF(2, 5, 9, 10), 1, 1)
        p.drawRoundedRect(QRectF(14, 8, 8, 11), 1, 1)
    p.end()
    return pix
