"""Render the illustrated README loop using the application's native artwork.

Run from a checkout with PySide6 and ffmpeg. No live devices or screen capture.
"""
import math
import os
from pathlib import Path
import subprocess
import sys

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication
from inputbridge.art import gradient, mark, monitor, panorama

W, H, FPS = 1080, 410, 24
INK, RED = '#18181b', '#ee382e'


def label(p, x, y, text, size, bold=True, color=INK):
    f = QFont('Helvetica Neue')
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(x-520, y-34, 1040, 68), Qt.AlignCenter, text)
    p.setPen(Qt.NoPen)


def box(p, x, y, w, h, r, color):
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def window(p, x, name):
    p.save()
    p.translate(x-131, 106)
    for d in range(12, 0, -1):
        box(p, -d, 6-d, 262+2*d, 156+2*d, 14+d, '#05000000')
    box(p, 0, 0, 262, 156, 14, '#ffffff')
    for i in range(3):
        box(p, 15+13*i, 15, 8, 8, 4, '#c7c7ca')
    label(p, 131, 19, name, 16)
    box(p, 0, 38, 262, 1, 0, '#e9e9eb')
    p.restore()


def photo(p, x, y, opacity=1):
    p.save()
    p.setOpacity(opacity)
    p.translate(x, y)
    box(p, -39, -30, 78, 60, 6, '#19000000')
    box(p, -38, -30, 76, 58, 6, '#ffffff')
    box(p, -35, -27, 70, 52, 4, '#e4e4e6')
    box(p, 6, -20, 18, 18, 9, RED)
    hills = QPainterPath(QPointF(-35, 10))
    for a, b in [(-13, -10), (4, 7), (18, -3), (35, 12), (35, 24), (-35, 24)]:
        hills.lineTo(a, b)
    p.fillPath(hills, QColor(INK))
    label(p, 0, 43, 'Dawn.png', 14, False)
    p.restore()


def cursor(p, x, y, down):
    p.save()
    p.translate(x, y)
    if down:
        box(p, -23, -23, 46, 46, 23, '#30ee382e')
    shape = QPainterPath(QPointF(0, 0))
    for point in [(32, 17), (17, 21), (10, 35)]:
        shape.lineTo(*point)
    shape.closeSubpath()
    p.setPen(QPen(QColor('white'), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor(RED))
    p.drawPath(shape)
    p.restore()


def ease(x):
    u = min(1, max(0, x))
    return u*u*(3-2*u)


def scene(p, background, seconds):
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setPen(Qt.NoPen)
    p.fillRect(-100, -193, W+200, H+230, gradient(0, 0, 0, H, '#fcfcfd', '#efeff1'))
    start, end = 272, 808
    for i, (x, name, title) in enumerate([(start, 'macOS', 'Finder'), (end, 'Linux  /  X11', 'Files')]):
        frame = QRectF(x-232, 29 if not i else 51, 464, 304)
        monitor(p, frame, background, QRectF(800*i, 0, 800, 500), not i, False, False, False)
        window(p, x, title)
        label(p, x, 378, name, 20)
    reverse = seconds >= 3.5
    if reverse:
        start, end = end, start
    t = seconds % 3.5
    travel = ease((t-.60)/1.55)
    x = start+(end-start)*travel
    y = 195-76*math.sin(math.pi*travel)
    carrying = .60 <= t < 2.15
    if carrying:
        photo(p, start, 195, .25)
        photo(p, x, y)
        if travel > .52:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(RED), 2))
            p.drawRoundedRect(QRectF(end-135, 102, 270, 164), 17, 17)
            p.setPen(Qt.NoPen)
    else:
        photo(p, start if t < .60 else end, 195)
    rest = 1-ease(t/.48) if t < .60 else ease((t-2.19)/.46)
    cursor(p, x+18+rest*59, y+10+rest*11, .45 < t < 2.19)


def main():
    app = QApplication([])
    dest = ROOT/'docs/images'
    dest.mkdir(exist_ok=True)
    background = panorama()
    command = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-filter_complex',
               'split[a][b];[a]palettegen=stats_mode=full[pal];[b][pal]paletteuse=dither=none:diff_mode=rectangle',
               '-loop', '0', str(dest/'handoff.gif')]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for i in range(7*FPS):
            frame = QImage(W, H, QImage.Format_RGB888)
            with QPainter(frame) as p:
                scene(p, background, ((i + 33) % (7 * FPS)) / FPS)
            if i == 0:
                frame.save(str(dest/'handoff.png'))
            encoder.stdin.write(frame.constBits())
    if encoder.returncode:
        raise SystemExit(encoder.returncode)
    card = QImage(1280, 640, QImage.Format_RGB32)
    with QPainter(card) as p:
        p.translate(100, 193)
        scene(p, background, 33/FPS)
        p.resetTransform()
        p.drawPixmap(443, 32, mark(76))
        label(p, 670, 70, 'InputBridge', 50)
        label(p, 640, 146, 'Share a keyboard, mouse and files across Windows, macOS and Linux.', 26, False)
    card.save(str(dest/'cover.png'))


if __name__ == '__main__':
    main()
