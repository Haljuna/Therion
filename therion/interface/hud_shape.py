"""Quadro HUD: cantos cortados, traço ciano no topo e marca de canto. Só desenho, sem serviços."""
from PySide6.QtCore import QObject, QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame
from .design_system import COLORS, accent

_TONES = {'accent': COLORS['accent'], 'amber': COLORS['amber'], 'danger': COLORS['danger']}
FILL = QColor(15, 26, 36, 219)   # surface #0f1a24 a 86%, como no protótipo


def cut_path(rect: QRectF, cut: float) -> QPainterPath:
    """Chanfro no canto superior esquerdo e no inferior direito (o `.cut` do protótipo)."""
    x, y, r, b = rect.left(), rect.top(), rect.right(), rect.bottom()
    path = QPainterPath(QPointF(x+cut, y))
    for point in ((r, y), (r, b-cut), (r-cut, b), (x, b), (x, y+cut)):
        path.lineTo(QPointF(*point))
    path.closeSubpath()
    return path


def paint_hud_box(p: QPainter, rect: QRectF, *, cut=12., tone='accent', accent_len=72.,
                  corner_mark=False, fill=FILL) -> None:
    color = QColor(accent() if tone not in ('amber', 'danger') else _TONES[tone])
    line = QColor(COLORS['line']) if tone == 'accent' else QColor(color.red(), color.green(), color.blue(), 150)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    inner = QRectF(rect).adjusted(.5, .5, -.5, -.5)
    path = cut_path(inner, cut)
    p.setPen(QPen(line, 1)); p.setBrush(fill); p.drawPath(path)
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setPen(Qt.NoPen); p.setBrush(color)
    p.drawRect(QRectF(rect.left()+cut, rect.top(), min(accent_len, rect.width()-2*cut), 2))
    if corner_mark:
        p.setPen(QPen(color, 1.5))
        right, bottom = rect.right()-cut-6, rect.bottom()-3
        p.drawLine(QPointF(right-14, bottom), QPointF(right, bottom))
    p.restore()


class _CardPainter(QObject):
    """Pinta o quadro antes do conteúdo do widget (filtro do evento Paint)."""
    def eventFilter(self, widget, event):
        if event.type() == QEvent.Paint:
            p = QPainter(widget)
            paint_hud_box(p, QRectF(widget.rect()), cut=widget.property('cut') or 10.,
                          tone=widget.property('tone') or 'accent', accent_len=widget.property('accentLen') or 60.)
            p.end()
        return False


_painter = None


def make_card(widget, *, cut=10., tone='accent', accent_len=60.):
    """Qualquer QWidget vira cartão HUD; o QSS dele deve deixar fundo e borda transparentes."""
    global _painter
    if _painter is None:
        _painter = _CardPainter()
    widget.setAttribute(Qt.WA_TranslucentBackground)
    widget.setProperty('cut', float(cut)); widget.setProperty('tone', tone); widget.setProperty('accentLen', float(accent_len))
    widget.removeEventFilter(_painter); widget.installEventFilter(_painter)
    return widget


class HudFrame(QFrame):
    """QFrame que se pinta como quadro HUD; `tone` pode mudar depois (setProperty + update)."""
    def __init__(self, parent=None, *, cut=12., tone='accent', accent_len=72., corner_mark=False):
        super().__init__(parent)
        self.setProperty('cut', float(cut)); self.setProperty('tone', tone)
        self.setProperty('accentLen', float(accent_len)); self.setProperty('cornerMark', corner_mark)

    def set_tone(self, tone):
        self.setProperty('tone', tone); self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_hud_box(p, QRectF(self.rect()), cut=self.property('cut'), tone=self.property('tone'),
                      accent_len=self.property('accentLen'), corner_mark=bool(self.property('cornerMark')))
        p.end()
