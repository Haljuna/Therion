"""Símbolo do Therion (variação 2): hexágono, esfera de pontos e duas órbitas. Só desenho."""
import math
from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QWidget

# Órbitas: raio x, raio y, inclinação (graus), traço, opacidade, voltas/s, fase, raio do satélite, cor.
ORBITS = ((45, 12, -24, 2., .9, .1, 0., 3.2, '#dbe7ef'), (37, 9, 40, 1.4, .6, -.16, .4, 2.4, '#78d7e8'))
_N = 162
_SPHERE = []
for _i in range(_N):
    _y = 1-(_i+.5)/_N*2; _r = math.sqrt(1-_y*_y); _a = _i*2.39996
    _SPHERE.append((math.cos(_a)*_r, _y, math.sin(_a)*_r))


def _hex(r):
    return QPolygonF([QPointF(50+r*math.cos(math.radians(i*60-90)), 50+r*math.sin(math.radians(i*60-90))) for i in range(6)])


def _rgba(hex_color, alpha):
    color = QColor(hex_color); color.setAlphaF(max(0., min(1., alpha)))
    return color


def _orbit(p, o, front, t, simple):
    rx, ry, tilt, w, op, speed, phase, sr, col = o
    p.save(); p.translate(50, 50); p.rotate(tilt)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(_rgba(col, op if front else op*.32), (w if front else w*.8)*(1.6 if simple else 1.), Qt.SolidLine, Qt.RoundCap))
    # Meia elipse da frente (em baixo) ou de trás (em cima).
    p.drawArc(QRectF(-rx, -ry, 2*rx, 2*ry), 0 if front else 180*16, -180*16 if front else -180*16)
    if not simple:
        a = (t*speed+phase)*math.tau
        x, y = rx*math.cos(a), ry*math.sin(a)
        if (math.sin(a) >= 0) == front:
            if front:
                halo = QRadialGradient(QPointF(x, y), sr*2.6)
                halo.setColorAt(0, QColor('#e9fbff')); halo.setColorAt(.35, _rgba('#9eeeff', .55)); halo.setColorAt(1, _rgba('#3fd8ff', 0))
                p.setPen(Qt.NoPen); p.setBrush(halo); p.drawEllipse(QPointF(x, y), sr*2.6, sr*2.6)
                p.setBrush(QColor('#f2fdff')); p.drawEllipse(QPointF(x, y), sr, sr)
            else:
                p.setPen(Qt.NoPen); p.setBrush(_rgba('#cfefff', .35)); p.drawEllipse(QPointF(x, y), sr*.75, sr*.75)
    p.restore()


def paint_logo(p: QPainter, rect: QRectF, t: float, simple: bool = False) -> None:
    """Desenha o símbolo em `rect` (quadrado). `simple`: versão de ícone (16–48 px), sem pontos e sem animação;
    abaixo de 20 px fica só uma órbita."""
    side = min(rect.width(), rect.height())
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(rect.center().x()-side/2, rect.center().y()-side/2); p.scale(side/100, side/100)
    grad = QLinearGradient(0, 10, 0, 90); grad.setColorAt(0, QColor('#7beaff')); grad.setColorAt(1, QColor('#2aa6d8'))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(grad, 7 if simple else 4, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin)); p.drawPolygon(_hex(40))
    if not simple:
        dashed = QPen(_rgba('#3fd8ff', .45), 1); dashed.setDashPattern([1.5, 3.5]); p.setPen(dashed); p.drawPolygon(_hex(34))
    orbits = ORBITS[:1] if simple and side < 20 else ORBITS
    for o in reversed(orbits):
        _orbit(p, o, False, t, simple)
    glow = QRadialGradient(QPointF(50, 50), 34)
    glow.setColorAt(0, _rgba('#6e5ae6', .75)); glow.setColorAt(.5, _rgba('#6e5ae6', .22)); glow.setColorAt(1, _rgba('#6e5ae6', 0))
    p.setPen(Qt.NoPen); p.setBrush(glow); p.drawEllipse(QPointF(50, 50), 34, 34)
    if simple:
        ball = QRadialGradient(QPointF(45, 44), 20)
        ball.setColorAt(0, QColor('#d6d0ff')); ball.setColorAt(.45, QColor('#7d6cf0')); ball.setColorAt(1, QColor('#2a1f78'))
        p.setBrush(ball); p.drawEllipse(QPointF(50, 50), 18, 18)
    else:
        p.setBrush(_rgba('#2a1f78', .55)); p.drawEllipse(QPointF(50, 50), 18, 18)
        ay = t*.35; cy, sy, cx, sx = math.cos(ay), math.sin(ay), math.cos(.3), math.sin(.3)
        for x0, y0, z0 in _SPHERE:
            x1 = x0*cy+z0*sy; z1 = -x0*sy+z0*cy; y2 = y0*cx-z1*sx; z2 = y0*sx+z1*cx; d = (z2+1)/2
            p.setBrush(_rgba('#d6fffb' if d > .82 else '#c8b9ff', .15+.85*d))
            r = .35+.75*d; p.drawEllipse(QPointF(50+x1*18, 50+y2*18), r, r)
    for o in orbits:
        _orbit(p, o, True, t, simple)
    p.restore()


class LogoMark(QWidget):
    """Símbolo animado a 30 FPS; parado quando `reduced` é verdadeiro."""
    def __init__(self, size=40, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size); self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.reduced = False; self._clock = QElapsedTimer(); self._clock.start()
        self._timer = QTimer(self); self._timer.timeout.connect(self.update); self._timer.start(33)

    def set_reduced(self, reduced):
        self.reduced = bool(reduced)
        self._timer.stop() if reduced else self._timer.start(33)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_logo(p, QRectF(self.rect()), 0. if self.reduced else self._clock.elapsed()/1000.)
        p.end()
