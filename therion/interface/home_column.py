"""Coluna direita e mini chat do painel HUD. Só mostra dados já lidos pelo painel; não consulta serviços."""
from datetime import date, datetime
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QFrame
from .design_system import COLORS, qss
from .hud_shape import HudFrame

WEEKDAYS = ('SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SÁB', 'DOM')
STYLE = qss("""
QLabel#cardTitle {{ color:{text}; font-size:12px; font-weight:600; letter-spacing:3px; }}
QLabel#cardSub {{ color:{text}; font-size:11px; font-weight:600; letter-spacing:3px; }}
QPushButton#cardLink {{ color:{accent}; background:transparent; border:0; padding:2px 0; font-size:10px; letter-spacing:2px; }}
QPushButton#cardLink:hover {{ color:{text}; }}
QLabel#rowTime {{ color:{accent}; font-family:{mono}; font-size:13px; }}
QLabel#rowText {{ color:{text}; font-size:13px; }}
QLabel#rowNote {{ color:{faint}; font-size:11px; }}
QLabel#pill {{ color:{muted}; border:1px solid {line}; font-family:{mono}; font-size:10px; padding:1px 6px; }}
QLabel#pill[tone="amber"] {{ color:{amber}; border-color:{amber}; }}
QLabel#box {{ border:1px solid {accentDim}; background:{field}; }}
QFrame#rowLine {{ background:{line}; }}
QLabel#who {{ color:{accent}; font-size:10px; font-weight:600; letter-spacing:2px; }}
QLabel#who[voice="true"] {{ color:{voice}; }}
QLabel#chatText {{ color:{text}; font-size:12px; }}
QLabel#live {{ color:{accent}; font-size:10px; letter-spacing:2px; }}
QLabel#dot {{ font-size:12px; }}
QLabel#confirmText {{ color:{text}; font-size:13px; font-weight:600; }}
""")


def _label(text='', name='rowText'):
    widget = QLabel(text); widget.setObjectName(name); widget.setTextFormat(Qt.PlainText)
    return widget


def _line():
    line = QFrame(); line.setObjectName('rowLine'); line.setFixedHeight(1)
    return line


def _header(title, link_text=None, name='cardTitle'):
    row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(_label(title, name)); row.addStretch()
    link = None
    if link_text:
        link = QPushButton(link_text); link.setObjectName('cardLink'); link.setCursor(Qt.PointingHandCursor)
        row.addWidget(link)
    return row, link


def due_label(due, today):
    """'HOJE' (âmbar) para hoje ou atrasada; 'DOM 29' para os próximos dias; '' sem prazo."""
    if not due:
        return '', None
    try:
        day = datetime.fromisoformat(str(due)).astimezone().date()
    except ValueError:
        return '', None
    if day <= today:
        return 'HOJE', 'amber'
    return f'{WEEKDAYS[day.weekday()]} {day.day:02d}', None


class _AgendaRow(QWidget):
    def __init__(self, time, title):
        super().__init__()
        row = QHBoxLayout(self); row.setContentsMargins(0, 4, 0, 4); row.setSpacing(14)
        self.time = _label(time, 'rowTime'); self.time.setFixedWidth(48)
        self.title = _label(title); row.addWidget(self.time); row.addWidget(self.title, 1)


class _TaskRow(QWidget):
    def __init__(self, title, due_text, tone):
        super().__init__()
        row = QHBoxLayout(self); row.setContentsMargins(0, 4, 0, 4); row.setSpacing(10)
        box = _label('', 'box'); box.setFixedSize(13, 13); row.addWidget(box)
        self.title = _label(title); row.addWidget(self.title, 1)
        self.due = _label(due_text, 'pill'); self.due.setProperty('tone', tone or '')
        self.due.setVisible(bool(due_text)); row.addWidget(self.due)


class DayCard(HudFrame):
    """Agenda de hoje + Minhas tarefas no mesmo cartão (modelo 3 aprovado)."""
    open_agenda = Signal()
    open_tasks = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(STYLE)
        self.box = QVBoxLayout(self); self.box.setContentsMargins(16, 14, 16, 12); self.box.setSpacing(4)
        head, self.agenda_button = _header('AGENDA DE HOJE', 'VER AGENDA ›')
        self.box.addLayout(head)
        self.agenda_box = QVBoxLayout(); self.agenda_box.setSpacing(0); self.box.addLayout(self.agenda_box)
        self.box.addSpacing(6); self.box.addWidget(_line()); self.box.addSpacing(6)
        head, self.tasks_button = _header('MINHAS TAREFAS', 'VER TAREFAS ›', 'cardSub')
        self.box.addLayout(head)
        self.tasks_box = QVBoxLayout(); self.tasks_box.setSpacing(0); self.box.addLayout(self.tasks_box)
        self.footer = _label('', 'rowNote'); self.box.addWidget(self.footer)
        self.agenda_button.clicked.connect(self.open_agenda); self.tasks_button.clicked.connect(self.open_tasks)
        self.agenda_rows, self.task_rows = [], []
        self.render_agenda([], message='Consultando…'); self.render_tasks([], today=date.today(), message='Consultando…')

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def render_agenda(self, items, message='Nenhum compromisso hoje.'):
        self._clear(self.agenda_box)
        self.agenda_rows = [_AgendaRow(str(i.get('time', '')), str(i.get('title', ''))) for i in items[:4]]
        for row in self.agenda_rows:
            self.agenda_box.addWidget(row)
        if not self.agenda_rows:
            note = _label(message, 'rowNote'); note.setWordWrap(True); self.agenda_box.addWidget(note)

    def render_tasks(self, rows, today, message='Nenhuma tarefa pendente.'):
        self._clear(self.tasks_box)
        pending = [r for r in rows if r.get('state') != 'completed' and not r.get('completed')]
        labelled = [(r, *due_label(r.get('due'), today)) for r in pending]
        order = lambda item: (item[1] != 'HOJE', not item[1], str(item[0].get('due') or ''))
        labelled.sort(key=order)
        self.task_rows = [_TaskRow(str(r.get('title', '')), text, tone) for r, text, tone in labelled[:3]]
        for row in self.task_rows:
            self.tasks_box.addWidget(row)
        if not self.task_rows:
            note = _label(message, 'rowNote'); note.setWordWrap(True); self.tasks_box.addWidget(note)
        hoje = sum(text == 'HOJE' for _, text, _ in labelled)
        later = sum(bool(text) and text != 'HOJE' for _, text, _ in labelled)
        self.footer.setText(f'{hoje} para hoje · {later} nos próximos dias' if pending else '')
        self.footer.setVisible(bool(pending))


class SystemCard(HudFrame):
    """Pontos de saúde que antes ficavam na pílula do cabeçalho."""
    NAMES = (('ai', 'IA'), ('voice', 'Voz'), ('stt', 'Parakeet'), ('mail', 'Gmail'))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(STYLE)
        box = QVBoxLayout(self); box.setContentsMargins(16, 14, 16, 12); box.setSpacing(6)
        head = QHBoxLayout(); head.addWidget(_label('SISTEMA', 'cardTitle')); head.addStretch()
        self.summary = _label('', 'live'); head.addWidget(self.summary); box.addLayout(head)
        grid = QHBoxLayout(); grid.setSpacing(14); box.addLayout(grid)
        self.dots = {}
        for key, name in self.NAMES:
            dot = _label('● ' + name, 'dot'); grid.addWidget(dot); self.dots[key] = dot
        grid.addStretch()
        self.set_health({})

    def set_health(self, levels):
        colors = {'ok': COLORS['success'], 'warn': COLORS['amber'], 'error': COLORS['danger']}
        for key, dot in self.dots.items():
            level = levels.get(key, 'off')
            dot.setStyleSheet(f'color:{colors.get(level, COLORS["faint"])};'); dot.setProperty('level', level)
        bad = any(levels.get(k) in ('warn', 'error') for k in self.dots)
        self.summary.setText('ATENÇÃO' if bad else ('ESTÁVEL' if levels else ''))
        self.summary.setStyleSheet(f'color:{COLORS["amber"] if bad else COLORS["accent"]};')


class ConfirmCard(HudFrame):
    """Pedido que espera o sim do usuário, em âmbar. Os botões são ligados pelo painel."""
    def __init__(self, parent=None):
        super().__init__(parent, tone='amber')
        self.setStyleSheet(STYLE)
        box = QVBoxLayout(self); box.setContentsMargins(16, 14, 16, 14); box.setSpacing(8)
        head = QHBoxLayout(); title = _label('AGUARDANDO CONFIRMAÇÃO', 'cardTitle'); head.addWidget(title); head.addStretch()
        mark = _label('!', 'cardTitle'); mark.setStyleSheet(f'color:{COLORS["amber"]};'); head.addWidget(mark)
        box.addLayout(head)
        self.text = _label('', 'confirmText'); self.text.setWordWrap(True); box.addWidget(self.text)
        note = _label('O Therion só sugere. Nada é feito sem o seu sim.', 'rowNote'); note.setWordWrap(True); box.addWidget(note)
        buttons = QHBoxLayout(); box.addLayout(buttons)
        self.confirm = QPushButton('CONFIRMAR'); self.confirm.setProperty('tone', 'amber')
        self.cancel = QPushButton('CANCELAR')
        buttons.addWidget(self.confirm); buttons.addWidget(self.cancel)
        self.hide()

    def show_pending(self, text):
        self.text.setText(text); self.show()

    def clear(self):
        self.text.setText(''); self.hide()


class _ChatRow(QWidget):
    def __init__(self, sender, text, when):
        super().__init__()
        box = QVBoxLayout(self); box.setContentsMargins(0, 2, 0, 4); box.setSpacing(1)
        mine = sender.lower().startswith('voc')
        self.who = _label(('VOCÊ' if mine else 'THERION') + ' · ' + when, 'who'); self.who.setProperty('voice', mine)
        self.text = _label(text, 'chatText'); self.text.setWordWrap(True)
        box.addWidget(self.who); box.addWidget(self.text)


class LiveChat(HudFrame):
    """Conversa ao vivo: as últimas falas, VOCÊ em amarelo e THERION em ciano."""
    KEEP = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(STYLE)
        box = QVBoxLayout(self); box.setContentsMargins(14, 12, 14, 10); box.setSpacing(4)
        head = QHBoxLayout(); head.addWidget(_label('CONVERSA', 'cardTitle')); head.addStretch()
        head.addWidget(_label('● AO VIVO', 'live')); box.addLayout(head)
        self.rows_box = QVBoxLayout(); self.rows_box.setSpacing(2); box.addLayout(self.rows_box); box.addStretch()
        self.rows = []

    def add(self, sender, text, when=None):
        text = ' '.join(str(text).split())
        if len(text) > 140:
            text = text[:139] + '…'
        row = _ChatRow(sender, text, when or datetime.now().strftime('%H:%M'))
        self.rows.append(row); self.rows_box.addWidget(row)
        while len(self.rows) > self.KEEP:
            old = self.rows.pop(0); self.rows_box.removeWidget(old); old.deleteLater()


class MuteButton(QPushButton):
    """Microfone do chat discreto: clique muta (vermelho, com risco) e clique de novo religa."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True); self.setFixedSize(30, 30); self.setCursor(Qt.PointingHandCursor)
        self.setObjectName('muteButton'); self.setStyleSheet('QPushButton#muteButton { background:transparent; border:0; }')
        self.toggled.connect(self._sync); self._sync(False)

    def _sync(self, on):
        self.setToolTip('Microfone mudo · clique para ligar' if on else 'Microfone ligado · clique para mutar')
        self.setAccessibleName('Microfone mudo' if on else 'Mutar microfone'); self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QPen, QColor
        from PySide6.QtCore import QRectF, QPointF
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        color = QColor(COLORS['danger'] if self.isChecked() else (COLORS['accent'] if self.underMouse() else COLORS['muted']))
        p.setPen(QPen(color, 1.6)); p.setBrush(Qt.NoBrush)
        cx, cy = self.width()/2, self.height()/2
        p.drawRoundedRect(QRectF(cx-3.5, cy-9, 7, 12), 3.5, 3.5)
        p.drawArc(QRectF(cx-7, cy-6, 14, 13), 200*16, 140*16)
        p.drawLine(QPointF(cx, cy+7), QPointF(cx, cy+10))
        if self.isChecked():
            p.drawLine(QPointF(cx-8, cy-9), QPointF(cx+8, cy+9))
        p.end()


class GridLayer(QWidget):
    """Grade fina do fundo HUD (linhas de 48 px), por cima da cena e por baixo de tudo; não recebe cliques."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents); self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QPen, QColor
        p = QPainter(self); p.setPen(QPen(QColor(63, 216, 255, 9), 1))
        for x in range(0, self.width(), 48): p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 48): p.drawLine(0, y, self.width(), y)
        p.end()


class RecentQueries(QWidget):
    """Consultas recentes ao conhecimento, só na memória desta sessão (nada é gravado)."""
    KEEP = 5
    picked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(STYLE)
        self.box = QVBoxLayout(self); self.box.setContentsMargins(0, 0, 0, 0); self.box.setSpacing(2)
        self.box.addWidget(_label('CONSULTAS RECENTES', 'cardSub'))
        self.empty = _label('Nenhuma consulta nesta sessão.', 'rowNote'); self.box.addWidget(self.empty)
        self.rows = []

    def add(self, query):
        query = ' '.join(str(query).split())
        if not query:
            return
        for row in [r for r in self.rows if r.text() == query]:
            self.rows.remove(row); self.box.removeWidget(row); row.deleteLater()
        row = QPushButton(query); row.setObjectName('cardLink'); row.setCursor(Qt.PointingHandCursor)
        row.setStyleSheet('text-align:left;'); row.clicked.connect(lambda _=False, q=query: self.picked.emit(q))
        self.rows.insert(0, row); self.box.insertWidget(1, row)
        while len(self.rows) > self.KEEP:
            old = self.rows.pop(); self.box.removeWidget(old); old.deleteLater()
        self.empty.setVisible(not self.rows)
