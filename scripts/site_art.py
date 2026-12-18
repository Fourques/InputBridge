"""Draw a two-screen ink landscape and brand exports. No external artwork."""
import os
from pathlib import Path
import random
import sys

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QLinearGradient, QPen
from PySide6.QtWidgets import QApplication
from inputbridge.art import mark, monitor
from PySide6.QtGui import QFont


def wallpaper():
    rng = random.Random(466)
    image = QImage(2880, 900, QImage.Format_RGB32)
    p = QPainter(image)
    p.scale(1.5, 1.5)
    p.setRenderHint(QPainter.Antialiasing)
    def fade(top, bottom, start, end):
        g = QLinearGradient(0, top, 0, bottom)
        g.setColorAt(0, QColor(start))
        g.setColorAt(1, QColor(end))
        return g
    p.fillRect(0, 0, 1920, 600, fade(0, 407, '#ebebea', '#ffffff'))
    p.setPen(Qt.NoPen)
    p.setBrush(fade(60, 254, '#ff4430', '#e92a19'))
    p.drawEllipse(QPointF(324, 189), 114, 114)
    layers = [
        ([256, 165, 228, 186, 270, 235, 280, 288, 247, 285, 218, 165, 203, 117, 212, 169, 232], '#b0b1b2', '#fefefe', 33),
        ([199, 249, 221, 292, 250, 288, 302, 322, 291, 314, 247, 267, 220, 260, 194, 218, 160], '#8c8d8e', '#f9f9f9', 28),
        ([312, 278, 316, 354, 329, 368, 309, 326, 356, 300, 327, 319, 354, 294, 263, 221, 273], '#747578', '#f0f0f0', 22),
        ([234, 311, 338, 390, 370, 350, 395, 426, 390, 379, 406, 382, 333, 338, 377, 293, 265], '#4c4d50', '#e2e2e2', 15),
        ([379, 360, 412, 437, 441, 470, 424, 412, 446, 424, 449, 474, 433, 390, 370, 344, 293], '#303136', '#b0b1b4', 11),
        ([357, 425, 456, 498, 517, 496, 512, 476, 434, 463, 504, 500, 469, 463, 449, 418, 397], '#16171b', '#626368', 8),
        ([401, 467, 517, 560, 565, 552, 558, 537, 546, 515, 555, 549, 534, 500, 480, 444, 380], '#121216', '#25262a', 6)]
    for i, (heights, c1, c2, roughness) in enumerate(layers):
        values = heights
        for k in range(8):
            tmp = []
            for a, b in zip(values, values[1:]):
                tmp += [a, (a+b)/2 + rng.uniform(-1,1) * roughness * .59**k]
            values = tmp + [values[-1]]
        path = QPainterPath(QPointF(0,600))
        for x, y in enumerate(values):
            path.lineTo(1920*x/(len(values)-1), y-rng.random()**5*max(i-2,0)*2.6)
        path.lineTo(1920,600)
        p.fillPath(path, fade(min(values), max(values)+60, c1, c2))
    p.setPen(QPen(QColor('#454548'), 2))
    p.setBrush(Qt.NoBrush)
    for x,y,r in [(1270,129,10),(1235,146,7),(1304,114,6),(1207,120,5),(1355,124,4)]:
        path=QPainterPath(QPointF(x-r,y-r/3))
        path.quadTo(x-r/2,y-r/3,x,y+r/3)
        path.quadTo(x+r/2,y-r/2,x+r,y-r/2)
        p.drawPath(path)
    p.end()
    raw = image.bits().cast('B')
    for n in range(0,len(raw),4):
        grain = rng.randrange(-7,8)
        for dc in range(3):
            raw[n+dc]=min(255,max(0,raw[n+dc]+grain))
    return image


def desk(image):
    tile = QImage(1920, 540, QImage.Format_RGB32)
    tile.fill(QColor('#fafafa'))
    p = QPainter(tile)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(1.5, 1.5)
    font = QFont('Helvetica Neue')
    font.setWeight(QFont.DemiBold)
    font.setPixelSize(27)
    font.setLetterSpacing(QFont.AbsoluteSpacing, -0.7)
    p.setFont(font)
    for i, name in enumerate(('Windows', 'macOS', 'Linux X11')):
        x = 232 + 408*i
        crop = QRectF(960*i, 76, 960, 600 if i == 1 else 512)
        monitor(p, QRectF(x-187, 35, 374, 246), image, crop, i == 1, False, False, False)
        p.setPen(QColor('#181819'))
        p.drawText(QRectF(x-180, 295, 360, 42), Qt.AlignCenter, name)
    start = QPointF(309, 157)
    path = QPainterPath(start)
    path.cubicTo(452, 14, 625, 259, 793, 149)
    path.quadTo(876, 94, 987, 113)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor('#ed3628'), 4, Qt.DotLine, Qt.RoundCap))
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor('#ed3628'))
    p.drawEllipse(start, 6, 6)
    p.translate(998, 114)
    cursor = QPainterPath(QPointF(0, 0))
    for x, y in [(40, 25), (22, 30), (14, 49)]:
        cursor.lineTo(x, y)
    cursor.closeSubpath()
    p.setPen(QPen(QColor('#ffffff'), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(cursor)
    p.end()
    return tile


def social(workspace, zh):
    tile = QImage(1280, 640, QImage.Format_RGB32)
    tile.fill(QColor('#fafafa'))
    p = QPainter(tile)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    def line(y, text, px, weight=QFont.Bold, color='#181819', x=640):
        f = QFont('PingFang SC' if zh else 'Helvetica Neue')
        f.setPixelSize(px)
        f.setWeight(weight)
        f.setLetterSpacing(QFont.AbsoluteSpacing, -px*.037)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(QRectF(x-630,y-50,1260,100), Qt.AlignCenter,text)
    p.drawPixmap(523, 32, mark(48))
    line(55,'InputBridge',32,x=672)
    line(137,'鼠标跨屏，键盘跟随。' if zh else 'Cross the edge. Keep typing.',61)
    line(202,'在 Windows、macOS 和 Linux 之间共享键鼠、剪贴板和文件。' if zh else
         'Share a keyboard, mouse and files across Windows, macOS and Linux.',27,QFont.Normal,'#454549')
    p.drawImage(QRectF(0, 244, 1280, 360), workspace)
    p.end()
    return tile


if __name__ == '__main__':
    app = QApplication([])
    dest = ROOT / 'site'
    if not mark(256).save(str(dest/'mark.png')):
        raise RuntimeError('Cannot save mark')
    image = wallpaper()
    if not image.save(str(dest/'ridge.jpg'), 'JPEG', 89):
        raise RuntimeError('Cannot save panorama')
    workspace = desk(image)
    if not workspace.save(str(ROOT/'docs/images/desk.jpg'), 'JPEG', 94):
        raise RuntimeError('Cannot save workspace')
    for zh, name in enumerate(('card-en.jpg','card-zh.jpg')):
        if not social(workspace, zh).save(str(dest/name), 'JPEG', 95):
            raise RuntimeError('Cannot save '+name)
