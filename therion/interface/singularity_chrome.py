"""Acabamento vetorial da Singularidade; preserva os widgets e seus sinais."""
import math
from .design_system import COLORS
from PySide6.QtCore import QObject,QEvent,QRectF,QSize,Qt,QPointF
from PySide6.QtGui import QColor,QPainter,QPen,QRadialGradient,QFont
from PySide6.QtWidgets import QWidget,QToolButton,QToolTip,QStyledItemDelegate,QStyle
from PySide6.QtSvg import QSvgRenderer


class OrbBrand(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.setFixedSize(48,48)
        self.setAccessibleName('Símbolo do Therion')

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for i in range(21):
            angle=i*2.39996;radius=3.+math.sqrt(i)*3.5
            x,y=24+math.cos(angle)*radius,24+math.sin(angle)*radius
            color=QColor(COLORS['accent']);color.setAlpha(100+i*7)
            p.setBrush(color);p.drawEllipse(QRectF(x-1.2,y-1.2,2.4,2.4))
        p.setBrush(QColor(COLORS['text']));p.drawEllipse(QRectF(21.5,21.5,5,5))


class OrbShortcut(QToolButton):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        glow=QRadialGradient(self.width()-5,7,4)
        glow.setColorAt(0,QColor(63,216,255,190 if self.isChecked() else 100));glow.setColorAt(1,QColor(63,216,255,0))
        p.setPen(Qt.NoPen);p.setBrush(glow);p.drawEllipse(QRectF(self.width()-9,3,8,8))
        p.setBrush(QColor('#3fd8ff' if self.isChecked() else '#1f6f86'))
        p.drawEllipse(QRectF(self.width()-7,5,4,4))


class GlyphSkin(QObject):
    """Pinta o botão original, sem interceptar clique, pressão ou teclado."""
    def __init__(self,button,path,*,send=False):
        super().__init__(button);self.button=button;self.path=path;self.send=send
        self.original=(button.minimumSize(),button.maximumSize(),button.sizePolicy())
        button.setFixedSize(32,32)
        button.installEventFilter(self)

    def detach(self):
        self.button.removeEventFilter(self)
        minimum,maximum,policy=self.original
        self.button.setMinimumSize(minimum);self.button.setMaximumSize(maximum);self.button.setSizePolicy(policy)
        self.deleteLater()

    def eventFilter(self,widget,event):
        if event.type()==QEvent.ToolTip:
            QToolTip.showText(event.globalPos(),widget.text() or widget.accessibleName(),widget);return True
        if event.type()!=QEvent.Paint:return False
        p=QPainter(widget);p.setRenderHint(QPainter.Antialiasing)
        if not widget.isEnabled():p.setOpacity(.48)
        rect=QRectF(widget.rect()).adjusted(1,1,-1,-1)
        if self.send:
            halo=QRadialGradient(rect.center(),rect.width()/2)
            halo.setColorAt(0,QColor(63,216,255,10));halo.setColorAt(.8,QColor(63,216,255,26));halo.setColorAt(1,QColor(63,216,255,0))
            p.setBrush(halo);p.setPen(Qt.NoPen);p.drawEllipse(rect.adjusted(-3,-3,3,3))
            p.setPen(QPen(QColor('#dbe7ef' if widget.underMouse() else '#3fd8ff'),1.1))
            p.setBrush(QColor(COLORS['accent']));p.drawRoundedRect(rect,11,11)
        elif widget.underMouse() or widget.hasFocus():
            p.setPen(QPen(QColor('#2a3f4e'),1));p.setBrush(QColor(18,52,69,120));p.drawEllipse(rect)
        if widget.hasFocus():
            p.setPen(QPen(QColor('#3fd8ff'),1,Qt.DashLine));p.setBrush(Qt.NoBrush);p.drawEllipse(rect.adjusted(-2,-2,2,2))
        color=('#0a1118' if self.send else '#9fb7c7') if not widget.isDown() else '#dbe7ef'
        svg=('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="'+self.path+'" fill="none" stroke="'+color+'" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        target=QRectF(widget.width()/2-10,widget.height()/2-10,20,20)
        QSvgRenderer(svg.encode()).render(p,target)
        return True


class AgendaDelegate(QStyledItemDelegate):
    """Linha do tempo da agenda: hora em Consolas ciano, passado apagado e a marca AGORA."""
    def sizeHint(self,option,index):
        row=index.data(Qt.UserRole)
        if isinstance(row,dict) and row.get('now'):return QSize(240,26)
        return QSize(240,44) if isinstance(row,dict) else super().sizeHint(option,index)

    def paint(self,painter,option,index):
        row=index.data(Qt.UserRole)
        if not isinstance(row,dict):return super().paint(painter,option,index)
        painter.save();painter.setRenderHint(QPainter.Antialiasing)
        rect=option.rect;mid=rect.center().y()
        if row.get('now'):
            painter.setPen(QPen(QColor(COLORS['accent']),1));painter.drawLine(rect.x()+4,mid,rect.right()-4,mid)
            font=QFont('Consolas');font.setPixelSize(11);painter.setFont(font)
            label=' AGORA '+str(row.get('time',''))+' '
            width=painter.fontMetrics().horizontalAdvance(label)+8
            painter.fillRect(QRectF(rect.x()+40,mid-8,width,16),QColor(COLORS['background']))
            painter.drawText(QRectF(rect.x()+44,mid-8,width,16),Qt.AlignVCenter,label);painter.restore();return
        past=bool(row.get('past'))
        if option.state & QStyle.State_Selected:painter.fillRect(rect,QColor(18,52,69,140))
        font=QFont('Consolas');font.setPixelSize(13);painter.setFont(font)
        painter.setPen(QColor(COLORS['faint'] if past else COLORS['accent']))
        painter.drawText(rect.adjusted(12,0,0,0),Qt.AlignVCenter,str(row['time']))
        font=QFont(option.font);font.setPixelSize(13);painter.setFont(font)
        painter.setPen(QColor(COLORS['faint'] if past else COLORS['text']))
        text=painter.fontMetrics().elidedText(str(row['title']),Qt.ElideRight,max(0,rect.width()-90))
        painter.drawText(rect.adjusted(80,0,-4,0),Qt.AlignVCenter,text)
        painter.setPen(QPen(QColor(COLORS['line']),1));painter.drawLine(rect.x()+8,rect.bottom(),rect.right()-8,rect.bottom())
        painter.restore()


class TaskDelegate(QStyledItemDelegate):
    """Controle de conclusão na linha; a ação continua passando pelo orquestrador."""
    def __init__(self,listing,callback):
        super().__init__(listing);self.listing=listing;self.callback=callback

    def sizeHint(self,option,index):return QSize(240,46)

    def paint(self,painter,option,index):
        row=index.data(Qt.UserRole)
        if not isinstance(row,dict):return super().paint(painter,option,index)
        from datetime import date
        from .home_column import due_label
        painter.save();painter.setRenderHint(QPainter.Antialiasing);rect=option.rect
        done=row.get('state')=='completed' or row.get('completed') is True
        if option.state & QStyle.State_Selected:painter.fillRect(rect,QColor(18,52,69,140))
        check=QRectF(rect.x()+10,rect.center().y()-7,14,14)
        painter.setPen(QPen(QColor(COLORS['accent'] if done else '#1f6f86'),1.2))
        painter.setBrush(QColor(COLORS['accent']) if done else QColor('#081018'));painter.drawRect(check)
        if done:
            painter.setPen(QPen(QColor(COLORS['background']),1.6));painter.drawLine(check.topLeft()+QPointF(3,7),check.topLeft()+QPointF(6,10))
            painter.drawLine(check.topLeft()+QPointF(6,10),check.topLeft()+QPointF(11,4))
        due,tone=('',None) if done else due_label(row.get('due'),date.today())
        pill=0
        if due:
            font=QFont('Consolas');font.setPixelSize(10);painter.setFont(font)
            pill=painter.fontMetrics().horizontalAdvance(due)+14
            box=QRectF(rect.right()-pill-8,rect.center().y()-9,pill,18)
            color=QColor(COLORS['amber'] if tone=='amber' else COLORS['muted'])
            painter.setPen(QPen(QColor(COLORS['amber'] if tone=='amber' else COLORS['line']),1));painter.setBrush(Qt.NoBrush)
            painter.drawRect(box);painter.setPen(color);painter.drawText(box,Qt.AlignCenter,due)
        font=QFont(option.font);font.setPixelSize(13);font.setStrikeOut(done);painter.setFont(font)
        painter.setPen(QColor(COLORS['faint'] if done else COLORS['text']))
        title=painter.fontMetrics().elidedText(row['title'],Qt.ElideRight,max(0,rect.width()-56-pill))
        painter.drawText(rect.adjusted(36,0,-12-pill,0),Qt.AlignVCenter,title)
        painter.setPen(QPen(QColor(COLORS['line']),1));painter.drawLine(rect.left()+8,rect.bottom(),rect.right()-8,rect.bottom());painter.restore()

    def editorEvent(self,event,model,option,index):
        click=event.type()==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton and event.position().x()<option.rect.left()+34
        key=event.type()==QEvent.KeyPress and event.key()==Qt.Key_Space
        if (click or key) and isinstance(index.data(Qt.UserRole),dict):
            self.callback(self.listing.item(index.row()));return True
        return super().editorEvent(event,model,option,index)
