"""Painéis organizados sobre a cena do Therion, independentes de serviços pessoais.

Novas superfícies (por exemplo, uma caixa de entrada) registram um QWidget.
Abrir ou recolher um painel não executa ações no serviço correspondente.
"""
from PySide6.QtCore import Qt, QObject, Signal, QEvent, QPoint, QRect, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QShortcut, QKeySequence, QPainter, QPen, QColor
from PySide6.QtWidgets import QFrame, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout
from .design_system import PANEL_STYLE, COLORS
from .hud_shape import paint_hud_box
from PySide6.QtCore import QRectF


def hud_caps(root):
    """Botões e abas das janelas em caixa alta com espaçamento (só a aparência; o texto continua o mesmo)."""
    from PySide6.QtWidgets import QTabBar
    from PySide6.QtGui import QFont
    for widget in [*root.findChildren(QPushButton),*root.findChildren(QTabBar)]:
        font=widget.font();font.setCapitalization(QFont.AllUppercase);font.setLetterSpacing(QFont.AbsoluteSpacing,2)
        font.setPixelSize(11);widget.setFont(font)


class _TitleBar(QFrame):
    def __init__(self, panel, title, subtitle=''):
        super().__init__(panel)
        self.panel=panel
        self.origin=None
        self.setObjectName('panelTitleBar')
        self.setToolTip('Arraste pelo título para mover o painel. Use Organizar para restaurar o layout.')
        self.setCursor(Qt.OpenHandCursor)
        row=QHBoxLayout(self); row.setContentsMargins(16,8,10,8); row.setSpacing(8)
        text=QLabel(title.upper()); text.setObjectName('panelTitle');self.label=text
        text.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.subtitle=QLabel(subtitle);self.subtitle.setObjectName('panelSubtitle')
        self.subtitle.setAttribute(Qt.WA_TransparentForMouseEvents);self.subtitle.setVisible(bool(subtitle))
        self.icon=QLabel();self.icon.setFixedSize(18,18);self.icon.hide();self.icon.setAttribute(Qt.WA_TransparentForMouseEvents)
        row.addWidget(self.icon);row.addWidget(text); row.addWidget(self.subtitle); row.addStretch()
        self.controls={}
        for key,glyph,name,hint,callback in [
                ('minimize','–','Recolher','Recolher para o menu · Ctrl+Tab reabre',panel.minimize),
                ('close','×','Fechar','Fechar · o conteúdo da sessão é mantido (Esc)',panel.dismiss)]:
            control=QPushButton(glyph)
            control.setObjectName('panelWindowControl'); control.setFixedSize(36,36)
            control.setAccessibleName(name+' '+title)
            control.setToolTip(hint)
            control.clicked.connect(callback)
            row.addWidget(control);self.controls[key]=control

    def set_icon(self,icon):
        self.icon.setPixmap(icon.pixmap(18,18));self.icon.show()

    def set_subtitle(self,text):
        self.subtitle.setText(text.upper());self.subtitle.setVisible(bool(text))

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.panel.manually_placed=True
            self.panel.activated.emit(self.panel.key)
            self.origin=(event.globalPosition().toPoint(),QRect(self.panel.geometry()))
            self.setCursor(Qt.ClosedHandCursor);event.accept()
        else:super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.origin is None:return super().mouseMoveEvent(event)
        point,geometry=self.origin
        moved=QRect(geometry);moved.moveTopLeft(geometry.topLeft()+event.globalPosition().toPoint()-point)
        self.panel.place(moved,manual=True);event.accept()

    def mouseReleaseEvent(self,event):
        if self.origin is None:return super().mouseReleaseEvent(event)
        self.origin=None;self.setCursor(Qt.OpenHandCursor)
        self.panel.settled.emit(self.panel.key);event.accept()


class _ResizeHandle(QWidget):
    def __init__(self,panel):
        super().__init__(panel);self.panel=panel;self.origin=None
        self.setFixedSize(24,20);self.setCursor(Qt.SizeFDiagCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Redimensionar '+panel.title)
        self.setToolTip('Arraste para redimensionar · setas ajustam o tamanho pelo teclado')

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(COLORS['text'] if self.hasFocus() else COLORS['accent']),1.5))
        for offset in (4,9,14):p.drawLine(20-offset,16,20,16-offset)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.panel.manually_placed=True
            self.panel.activated.emit(self.panel.key)
            self.origin=(event.globalPosition().toPoint(),QRect(self.panel.geometry()));event.accept()

    def mouseMoveEvent(self,event):
        if self.origin is None:return super().mouseMoveEvent(event)
        point,geometry=self.origin;delta=event.globalPosition().toPoint()-point
        resized=QRect(geometry);resized.setSize(QSize(geometry.width()+delta.x(),geometry.height()+delta.y()))
        self.panel.place(resized,manual=True);event.accept()

    def mouseReleaseEvent(self,event):
        if self.origin is not None:
            self.origin=None;self.panel.settled.emit(self.panel.key);event.accept()

    def keyPressEvent(self,event):
        deltas={Qt.Key_Left:(-16,0),Qt.Key_Right:(16,0),Qt.Key_Up:(0,-16),Qt.Key_Down:(0,16)}
        if event.key() not in deltas:return super().keyPressEvent(event)
        x,y=deltas[event.key()];rect=QRect(self.panel.geometry())
        rect.setSize(QSize(rect.width()+x,rect.height()+y))
        self.panel.place(rect,manual=True);self.panel.settled.emit(self.panel.key);event.accept()


class ScenePanel(QFrame):
    activated=Signal(str)
    dismissed=Signal(str)
    settled=Signal(str)

    def __init__(self,key,title,content,parent,bounds,subtitle=''):
        super().__init__(parent)
        self.key,self.title,self.content,self.bounds=key,title,content,bounds
        self.positioned=False
        self.manually_placed=False
        self.window_state='closed';self.restore_rect=None
        self.setObjectName('workspacePanel')
        self.setMinimumSize(300,240)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Painel: '+title)
        self.setStyleSheet(PANEL_STYLE)
        layout=QVBoxLayout(self); layout.setContentsMargins(0,0,0,3); layout.setSpacing(0)
        self.title_bar=_TitleBar(self,title,subtitle); layout.addWidget(self.title_bar)
        content.setParent(self); layout.addWidget(content,1)
        content.show()
        hud_caps(content)
        self.resize_handle=_ResizeHandle(self)
        self.escape=QShortcut(QKeySequence('Esc'),self)
        self.escape.setContext(Qt.WidgetWithChildrenShortcut)
        self.escape.activated.connect(self.dismiss)
        for child in [content,*content.findChildren(QWidget)]: child.installEventFilter(self)
        self.hide()

    def paintEvent(self,event):
        p=QPainter(self)
        paint_hud_box(p,QRectF(self.rect()),cut=14.,accent_len=84.,tone=self.property('tone') or 'accent')
        p.end()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'resize_handle'):
            self.resize_handle.move(self.width()-28,self.height()-22)
            self.resize_handle.raise_()

    def eventFilter(self,watched,event):
        # Keyboard focus in the main content must not dismiss its detail pane.
        return super().eventFilter(watched,event)

    SLIDE_MS=220   # gaveta entrando pela direita; 0 desliga (testes e movimento reduzido)

    def slide_in(self):
        if self.SLIDE_MS<=0:return
        end=self.pos();self._slide=QPropertyAnimation(self,b'pos',self)
        self._slide.setDuration(self.SLIDE_MS);self._slide.setEasingCurve(QEasingCurve.OutCubic)
        self._slide.setStartValue(end+QPoint(48,0));self._slide.setEndValue(end);self._slide.start()

    def place(self,geometry,*,manual=False):
        limits=self.bounds()
        width=min(max(300,geometry.width()),max(300,limits.width()))
        height=min(max(240,geometry.height()),max(240,limits.height()))
        x=max(limits.left(),min(geometry.x(),limits.right()-width+1))
        y=max(limits.top(),min(geometry.y(),limits.bottom()-height+1))
        slide=getattr(self,'_slide',None)
        if slide is not None and slide.state()==QPropertyAnimation.Running:
            if slide.endValue()==QPoint(x,y) and self.size()==QSize(width,height) and not manual:
                return   # o mesmo destino: deixa a gaveta terminar de entrar
            slide.stop()
        self.setGeometry(x,y,width,height)
        self.positioned=True
        self.manually_placed=self.manually_placed or manual

    def dismiss(self):
        self.window_state='closed'
        self.hide(); self.dismissed.emit(self.key)

    def minimize(self):
        self.window_state='minimized';self.hide();self.dismissed.emit(self.key)



class SceneWorkspace(QObject):
    """Registro reutilizável de janelas; uma única instância por chave."""
    changed=Signal(str)
    MAX_OPEN=2   # spec HUD: abrir a 3ª fecha a mais antiga

    def __init__(self,parent,bounds,opening_bounds=None):
        super().__init__(parent)
        self.host,self.bounds=parent,bounds
        self.opening_bounds=opening_bounds or bounds
        self.panels={}; self.preferred={}; self.order=[];self.anchors={};self.wide=set()
        self.origins={};self._return_to={};self._primary='';self._reflowing=False;self._opened=0
        self.primary_keys={'conversations','calendar','tasks','knowledge','tools','settings','mail'}
        self.cycle_shortcut=QShortcut(QKeySequence('Ctrl+Tab'),parent)
        self.cycle_shortcut.activated.connect(self.cycle)
        self.close_shortcut=QShortcut(QKeySequence('Ctrl+W'),parent)
        self.close_shortcut.activated.connect(lambda:self.panels[self.order[-1]].dismiss() if self.order else None)

    def cycle(self):
        keys=[key for key,panel in self.panels.items() if panel.window_state!='closed']
        if not keys:return
        current=self.order[-1] if self.order else ''
        self.open(keys[(keys.index(current)+1)%len(keys)] if current in keys else keys[0])

    def register(self,key,title,content,preferred=QSize(560,480),anchor='top',bounds=None,*,subtitle='',wide=False):
        if key in self.panels: raise ValueError('Esta janela já está registrada.')
        panel=ScenePanel(key,title,content,self.host,self.bounds,subtitle)
        panel.activated.connect(self.activate)
        panel.dismissed.connect(self._dismissed)
        panel.settled.connect(lambda item:self.changed.emit(item))
        self.panels[key]=panel; self.preferred[key]=QSize(preferred)
        if wide:self.wide.add(key)
        self.anchors[key]=anchor
        self.origins[key]=bounds or self.opening_bounds
        return panel

    def open(self,key,*,restore=False):
        panel=self.panels[key]
        free=any(p.manually_placed for p in self.panels.values() if not p.isHidden())
        if free:
            if not panel.positioned:
                area=self.opening_bounds();size=self.preferred[key]
                width=min(size.width(),area.width());height=min(size.height(),area.height())
                offset=min(24*len(self.visible_keys()),72)
                panel.place(QRect(area.x()+offset,area.y()+offset,width,height))
            panel.window_state='open';panel.show();self.activate(key)
            self.reflow();panel.setFocus(Qt.OtherFocusReason)
            return panel
        if panel.window_state=='open' and not panel.isHidden():
            self.activate(key)   # traz para a frente e avisa a tela (marca dos botões)
            self.reflow()
            return panel
        if not restore:self._return_to.pop(key,None)
        previous=self.order[-1] if self.order else ''
        if not restore and key not in self.primary_keys and previous and previous!=key:
            self._return_to[key]=previous
            self._primary=previous
        else:
            self._primary=key
        # Painéis principais continuam abertos lado a lado; um detalhe só os esconde enquanto estiver na frente.
        for other in self.visible_keys():
            if other not in self.primary_keys:
                self.panels[other].window_state='minimized';self.panels[other].hide()
        self.order=[item for item in self.order if item in self.primary_keys and self.panels[item].window_state=='open']
        appearing=panel.isHidden()
        if panel.window_state!='open':self._opened+=1;panel.opened_at=self._opened
        panel.window_state='open';panel.show()
        self.activate(key);self.reflow();panel.setFocus(Qt.OtherFocusReason)
        reduced=getattr(self.host,'reduced',None)
        if appearing and not (reduced is not None and reduced.isChecked()):panel.slide_in()
        return panel

    def toggle(self,key):
        panel=self.panels[key]
        if not panel.isHidden() and panel.window_state=='open': panel.dismiss()
        else: self.open(key)

    def activate(self,key):
        if key not in self.panels: return
        for item,panel in self.panels.items():
            active=item==key
            if panel.property('active')!=active:
                panel.setProperty('active',active);panel.style().unpolish(panel);panel.style().polish(panel)
        self.order=[item for item in self.order if item!=key]+[key]
        self.panels[key].raise_(); self.changed.emit(key)

    def _dismissed(self,key):
        previous=self._return_to.pop(key,'')
        self.order=[item for item in self.order if item!=key]
        if previous and previous in self.panels and self.panels[previous].window_state!='closed':
            self.open(previous,restore=True)
        else:
            self.changed.emit(self.order[-1] if self.order else '')

    def visible_keys(self):
        return [key for key,panel in self.panels.items() if not panel.isHidden()]

    def layout_mode(self):
        """'none' sem janelas; 'wide' com janela larga ou duas janelas (orbe apagada atrás); 'single'."""
        keys=self.visible_keys()
        if not keys:return 'none'
        return 'wide' if len(keys)>1 or self.wide.intersection(keys) else 'single'

    def hide_all(self):
        for panel in self.panels.values():
            if panel.window_state=='open':panel.window_state='minimized'
            panel.hide()
        self.order.clear(); self.changed.emit('')

    def organize(self,keys=None):
        keys=list(keys or self.visible_keys())
        if not keys:return
        for panel in self.panels.values():panel.manually_placed=False
        self.hide_all()
        for key in keys:self.open(key)

    def reflow(self):
        if self._reflowing:return
        self._reflowing=True
        try:
            keys=[key for key in self.order if self.panels[key].window_state=='open']
            if not keys:return
            if any(panel.manually_placed for panel in self.panels.values() if not panel.isHidden()):
                for panel in self.panels.values():
                    if not panel.isHidden():panel.place(panel.geometry())
                return
            area=self.opening_bounds();active=keys[-1]
            previous=self._return_to.get(active,'')
            if active not in self.primary_keys:
                # Detalhe: ao lado do painel de onde veio, se ele ainda estiver aberto.
                wide_rect=getattr(self.host,'wide_rect',None)
                room=wide_rect() if wide_rect and not getattr(self.host,'compact',False) else area   # lado a lado: o centro todo
                split=bool(previous in self.panels and self.panels[previous].window_state=='open'
                           and self.host.width()>=1000 and room.width()>=800)
                if split:area=room
                for key,panel in self.panels.items():
                    panel.setVisible(key==active or (split and key==previous))
                if split:
                    side=max(340,round(area.width()*.38));gap=16
                    self.panels[previous].place(QRect(area.x(),area.y(),area.width()-side-gap,area.height()))
                    self.panels[active].place(QRect(area.right()-side+1,area.y(),side,area.height()))
                else:self.panels[active].place(area)
                return
            self._tile(keys,area)
        finally:self._reflowing=False

    def _tile(self,keys,area):
        """O primeiro aberto fica junto da barra; cada novo abre à esquerda do anterior."""
        keys=sorted(keys,key=lambda item:getattr(self.panels[item],'opened_at',0))
        width_for=getattr(self.host,'drawer_width',None)
        left=self.bounds().left()+getattr(self.host,'tile_reserve',0);gap=16;minimum=300
        if getattr(self.host,'compact',False) or self.host.width()<1000:
            # Janela estreita (mesmo limite do detalhe): só o mais recente; os outros ficam recolhidos no menu.
            for oldest in keys[:-1]:self.order.remove(oldest);self.panels[oldest].window_state='minimized'
            keys=keys[-1:]
        for oldest in keys[:-self.MAX_OPEN]:
            self.order.remove(oldest);self.panels[oldest].window_state='minimized'
        keys=keys[-self.MAX_OPEN:]
        wide_rect=getattr(self.host,'wide_rect',None)
        if wide_rect and not getattr(self.host,'compact',False) and (len(keys)>1 or self.wide.intersection(keys)):
            # Janela larga ou duas janelas: ocupam o centro todo, divididas por igual.
            room=wide_rect();gap=16;width=(room.width()-gap*(len(keys)-1))//len(keys)
            for key,panel in self.panels.items():panel.setVisible(key in keys)
            for index,key in enumerate(reversed(keys)):   # a mais nova à esquerda, como antes
                self.panels[key].place(QRect(room.x()+index*(width+gap),room.y(),width,room.height()))
            return
        while True:
            widths=[width_for(key) if width_for else area.width() for key in keys]
            room=area.right()-left+1-gap*(len(keys)-1)
            if sum(widths)>room:widths=[round(width*room/sum(widths)) for width in widths]
            if len(keys)==1 or min(widths)>=minimum:break
            # Não cabe mais um: recolhe o mais antigo, que fica no menu.
            oldest=keys.pop(0);self.order.remove(oldest)
            self.panels[oldest].window_state='minimized'
        for key,panel in self.panels.items():
            panel.setVisible(key in keys)
        right=area.right()
        for key,width in zip(keys,widths):
            self.panels[key].place(QRect(right-width+1,area.y(),width,area.height()))
            right-=width+gap
