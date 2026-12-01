"""Componentes visuais do painel. Não executam aplicativos nem concedem autoridade."""
import os
import weakref
from pathlib import Path

from PySide6.QtCore import Qt,Signal,QTimer,QFileInfo,QEvent
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractButton,QFrame,QLabel,QVBoxLayout,QHBoxLayout,QToolButton,
    QCheckBox,QWidget,QFileIconProvider,QStyle,QDialog,QLineEdit,QPushButton,
    QScrollArea,QGridLayout,QSizePolicy)
from shiboken6 import isValid
from .hud_shape import make_card
from .surface_dialogs import Dialog as QDialog


from .surface_dialogs import SURFACE_STYLE as PANEL_STYLE   # um tema só para janelas e diálogos


def label(text='',role=None):
    widget=QLabel(text);widget.setTextFormat(Qt.PlainText);widget.setWordWrap(True)
    if role:widget.setProperty('role',role)
    return widget


def button(text,callback,primary=False):
    widget=QPushButton(text);widget.setProperty('primary',primary);widget.clicked.connect(callback)
    return widget


def scroll_column():
    area=QScrollArea();area.setWidgetResizable(True)
    content=QWidget();layout=QVBoxLayout(content);layout.setContentsMargins(0,0,6,0)
    layout.setSpacing(10);layout.setAlignment(Qt.AlignTop);area.setWidget(content)
    return area,content,layout


def app_icon(path, name):
    """Ícone do .exe; sem ícone (ou sem arquivo), um quadrado com a inicial. Devolve (ícone, inicial ou '')."""
    from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QFont
    if path and Path(path).is_file():
        icon = QFileIconProvider().icon(QFileInfo(str(path)))
        if not icon.isNull():
            return icon, ''
    letter = (str(name).strip()[:1] or '?').upper()
    pixmap = QPixmap(64, 64); pixmap.fill(Qt.transparent)
    p = QPainter(pixmap); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor('#1f6f86'), 2)); p.setBrush(QColor('#0f1a24')); p.drawRect(2, 2, 60, 60)
    font = QFont('Bahnschrift'); font.setPixelSize(30); font.setWeight(QFont.DemiBold); p.setFont(font)
    p.setPen(QColor('#3fd8ff')); p.drawText(pixmap.rect(), Qt.AlignCenter, letter); p.end()
    return QIcon(pixmap), letter


class LedToggle(QAbstractButton):
    """Bolinha liga/desliga: ligada fica verde com brilho que pulsa devagar (2,6 s); desligada, apagada."""
    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtCore import QVariantAnimation
        self.setCheckable(True); self.setChecked(True); self.setFixedSize(24, 24); self.setCursor(Qt.PointingHandCursor)
        self._glow = 0.
        self._pulse = QVariantAnimation(self); self._pulse.setStartValue(0.); self._pulse.setKeyValueAt(.5, 1.)
        self._pulse.setEndValue(0.); self._pulse.setDuration(2600); self._pulse.setLoopCount(-1)
        self._pulse.valueChanged.connect(self._set_glow)
        self.toggled.connect(self._sync); self._sync(True)

    def _set_glow(self, value):
        self._glow = float(value); self.update()

    def _sync(self, on):
        self.setToolTip('Ligado · clique para desligar' if on else 'Desligado · clique para ligar')
        self.setAccessibleName('Ligado' if on else 'Desligado')
        self._pulse.start() if on else self._pulse.stop()
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient
        from PySide6.QtCore import QPointF
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width()/2, self.height()/2)
        if self.isChecked():
            halo = QRadialGradient(c, 6+4*self._glow)
            halo.setColorAt(0, QColor(95, 227, 161, 110)); halo.setColorAt(1, QColor(95, 227, 161, 0))
            p.setPen(Qt.NoPen); p.setBrush(halo); p.drawEllipse(c, 6+4*self._glow, 6+4*self._glow)
            p.setPen(QPen(QColor('#9ff0c8'), 1)); p.setBrush(QColor('#5fe3a1'))
        else:
            p.setPen(QPen(QColor('#33505f'), 1)); p.setBrush(QColor('#24394a'))
        p.drawEllipse(c, 6, 6); p.end()


class IconCache(QWidget):
    """Ícones nativos carregados um por evento, exclusivamente na thread Qt."""
    def __init__(self,parent):
        super().__init__(parent);self.hide()
        self.provider=QFileIconProvider();self.cache={};self.pending=[];self.scheduled=False
        self.fallback=parent.style().standardIcon(QStyle.SP_ComputerIcon)

    def fill(self,target,path,size=32,name=''):
        key=os.path.normcase(str(path))
        if name and not Path(key).is_file():
            target.setPixmap(app_icon(key,name)[0].pixmap(size,size));return   # sem .exe: quadrado com a inicial
        target.setPixmap(self.cache.get(key,self.fallback).pixmap(size,size))
        if key not in self.cache:
            self.pending.append((weakref.ref(target),key,size))
            if not self.scheduled:self.scheduled=True;QTimer.singleShot(0,self.pump)

    def pump(self):
        if not isValid(self):return
        if not self.pending:self.scheduled=False;return
        target,key,size=self.pending.pop(0)
        try:
            if key not in self.cache:
                icon=self.provider.icon(QFileInfo(key)) if Path(key).is_file() else self.fallback
                self.cache[key]=icon if not icon.isNull() else self.fallback
            widget=target()
            if widget is not None and isValid(widget):widget.setPixmap(self.cache[key].pixmap(size,size))
        except (OSError,RuntimeError):pass
        QTimer.singleShot(5,self.pump)


class ExpandableRow(QFrame):
    selected=Signal(str)

    def __init__(self,identifier,title,check_text='',remove=False,parent=None,*,led=False):
        super().__init__(parent);self.identifier=identifier;self.pinned_details=False;self.setProperty('role','card');make_card(self)
        self.expandable=bool(check_text or remove)
        self.setProperty('selected',False);self.setFocusPolicy(Qt.StrongFocus if self.expandable else Qt.NoFocus)
        root=QVBoxLayout(self);root.setContentsMargins(14,12,14,12);root.setSpacing(10)
        header=QHBoxLayout();header.setSpacing(12);root.addLayout(header)
        self.icon=QLabel();self.icon.setFixedSize(32,32);header.addWidget(self.icon)
        texts=QVBoxLayout();texts.setSpacing(4);header.addLayout(texts,1)
        self.title=QPushButton(title) if self.expandable else label(title)
        self.title.setProperty('role','rowtitle')
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);self.title.setMinimumWidth(0)
        self.title.setToolTip(title)
        self.title.setAccessibleName('Detalhes de '+title if self.expandable else title)
        if self.expandable:self.title.clicked.connect(lambda:self.selected.emit(identifier))
        texts.addWidget(self.title)
        self.subtitle=label('', 'muted');texts.addWidget(self.subtitle)
        if self.expandable:
            self.subtitle.installEventFilter(self);self.icon.installEventFilter(self)
        else:self.icon.hide()
        self.led=None
        if led:
            self.led=LedToggle(self);header.addWidget(self.led)
            self.led.toggled.connect(self._show_enabled)
        self.check=QCheckBox(check_text,self);self.check.setVisible(bool(check_text))
        self.check.setAccessibleName(check_text+' — '+title);header.addWidget(self.check)
        self.remove=QToolButton(self);self.remove.setText('×');self.remove.setProperty('role','remove')
        self.remove.setAccessibleName('Remover '+title);self.remove.setToolTip('Remover cadastro de '+title)
        self.remove.setVisible(remove);header.addWidget(self.remove)
        self.body=QWidget();self.body_layout=QVBoxLayout(self.body);self.body_layout.setContentsMargins(44 if self.expandable else 0,0,0,0)
        self.body_layout.setSpacing(9);root.addWidget(self.body);self.body.hide()
        self.info=label('', 'muted');self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body_layout.addWidget(self.info)
        self.actions=QHBoxLayout();self.actions.setSpacing(8);self.actions.addStretch()
        self.body_layout.addLayout(self.actions)

    def set_enabled(self,on):
        """Mostra o aplicativo ligado ou desligado sem emitir o clique (o painel decide a gravação)."""
        if self.led is not None:
            self.led.blockSignals(True);self.led.setChecked(bool(on));self.led.blockSignals(False);self.led._sync(bool(on))
        self._show_enabled(bool(on))

    def _show_enabled(self,on):
        self.setProperty('off',not on)
        for widget in (self.title,self.subtitle,self.icon):
            effect=None
            if not on:
                from PySide6.QtWidgets import QGraphicsOpacityEffect
                effect=QGraphicsOpacityEffect(widget);effect.setOpacity(.4)
            widget.setGraphicsEffect(effect)

    def add_action(self,text,callback):
        action=button(text,callback);self.actions.insertWidget(self.actions.count()-1,action);return action

    def expand(self,value):
        self.setProperty('selected',value);self.body.setVisible(value or self.pinned_details)
        self.style().unpolish(self);self.style().polish(self)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.MouseButtonPress:
            self.selected.emit(self.identifier)
            return True
        return super().eventFilter(obj,event)

    def mousePressEvent(self,event):
        if self.expandable:self.selected.emit(self.identifier)
        super().mousePressEvent(event)

    def keyPressEvent(self,event):
        if self.expandable and event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            self.selected.emit(self.identifier);event.accept()
        else:super().keyPressEvent(event)


class BatchReview(QDialog):
    def __init__(self,panel,rows,on_added=None):
        super().__init__(panel);self.panel=panel;self.on_added=on_added
        self.phase='idle';self.cancelled=False
        self.setWindowTitle('Revisar aplicativos');self.resize(660,530);self.setStyleSheet(PANEL_STYLE)
        root=QVBoxLayout(self);root.addWidget(label('Revisar cadastro','title'))
        root.addWidget(label('Confira nomes e apelidos. Aberturas continuarão exigindo confirmação.','muted'))
        area,_,column=scroll_column();root.addWidget(area,1);self.fields=[]
        for row in rows:
            frame=QFrame();frame.setProperty('role','card');make_card(frame);box=QVBoxLayout(frame)
            name=QLineEdit(row['name']);name.setAccessibleName('Nome do aplicativo')
            aliases=QLineEdit(', '.join(row.get('aliases',())));aliases.setPlaceholderText('Apelidos separados por vírgula')
            aliases.setAccessibleName('Apelidos de '+row['name'])
            box.addWidget(name);box.addWidget(label(row['path'],'muted'));box.addWidget(aliases)
            column.addWidget(frame);self.fields.append((row,name,aliases))
        self.error=label('', 'notice');self.error.hide();root.addWidget(self.error)
        footer=QHBoxLayout();root.addLayout(footer)
        self.cancel=button('Cancelar',self.reject);footer.addWidget(self.cancel);footer.addStretch()
        self.submit=button('Adicionar aplicativos',self.publish,True);footer.addWidget(self.submit)

    def publish(self):
        if self.phase!='idle':return
        rows=[dict(row,name=name.text(),aliases=tuple(a.strip() for a in aliases.text().split(',') if a.strip()))
            for row,name,aliases in self.fields]
        self.phase='validating';self.cancelled=False
        self.submit.setEnabled(False);self.error.setText('Validando a seleção…');self.error.show()
        for _,name,aliases in self.fields:name.setReadOnly(True);aliases.setReadOnly(True)
        def failed(message):
            self.phase='idle';self.cancel.setEnabled(True)
            if self.cancelled:return
            self.submit.setEnabled(True);self.error.setText(message);self.error.show()
            for _,name,aliases in self.fields:name.setReadOnly(False);aliases.setReadOnly(False)
        def prepared(proposal):
            if self.cancelled:return
            self.phase='publishing';self.cancel.setEnabled(False)
            self.error.setText('Publicando os cadastros. Aguarde a confirmação…')
            def done(apps):
                self.phase='idle'
                self.accept()
                if self.on_added:self.on_added(apps)
            if not self.panel.job(lambda:self.panel.catalog.commit_many(proposal),done,on_error=failed):
                failed('Aguarde a operação atual e tente novamente.')
        if not self.panel.job(lambda:self.panel.catalog.preview_many(rows),prepared,on_error=failed):
            failed('Aguarde a operação atual e tente novamente.')

    def reject(self):
        if self.phase=='publishing':return
        self.cancelled=True;super().reject()

    def closeEvent(self,event):
        if self.phase=='publishing':event.ignore();return
        self.cancelled=True;super().closeEvent(event)


class GalleryTile(QFrame):
    def __init__(self,row,registered,icons,changed):
        super().__init__();self.row=row;self.setProperty('role','card');make_card(self);self.setProperty('chosen',False)
        self.setMinimumWidth(145);box=QVBoxLayout(self);box.setContentsMargins(12,12,12,12)
        top=QHBoxLayout();box.addLayout(top)
        image=QLabel();image.setFixedSize(40,40);icons.fill(image,row['path'],40);top.addWidget(image);top.addStretch()
        self.check=QCheckBox();self.check.setAccessibleName('Selecionar '+row['name'])
        self.check.setEnabled(not registered);top.addWidget(self.check)
        title=label(row['name']);title.setMinimumHeight(38);box.addWidget(title)
        self.caption=label('Já cadastrado' if registered else 'Disponível','muted');box.addWidget(self.caption)
        self.setToolTip(row['path']);self.check.toggled.connect(lambda value:self.toggle(value,changed))
        self.setFocusPolicy(Qt.StrongFocus)
        image.installEventFilter(self);title.installEventFilter(self)

    def toggle(self,value,changed):
        self.setProperty('chosen',value);self.style().unpolish(self);self.style().polish(self);changed()

    def eventFilter(self,obj,event):
        if event.type()==QEvent.MouseButtonPress and self.check.isEnabled():self.check.toggle();return True
        return super().eventFilter(obj,event)

    def mousePressEvent(self,event):
        if self.check.isEnabled():self.check.toggle()
        super().mousePressEvent(event)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Space,Qt.Key_Return) and self.check.isEnabled():self.check.toggle()
        else:super().keyPressEvent(event)


class ApplicationGallery(QDialog):
    def __init__(self,panel,rows):
        super().__init__(panel);self.panel=panel;self.setStyleSheet(PANEL_STYLE)
        self.setWindowTitle('Aplicativos encontrados');self.resize(850,630);self.setMinimumSize(620,440)
        root=QVBoxLayout(self);root.addWidget(label('Aplicativos encontrados','title'))
        root.addWidget(label('Selecione os aplicativos que deseja adicionar ao Therion.','muted'))
        self.search=QLineEdit();self.search.setPlaceholderText('Buscar aplicativo…');root.addWidget(self.search)
        self.area=QScrollArea();self.area.setWidgetResizable(True);root.addWidget(self.area,1)
        self.content=QWidget();self.grid=QGridLayout(self.content);self.grid.setAlignment(Qt.AlignTop)
        self.grid.setSpacing(12);self.area.setWidget(self.content)
        registered={a.identity['path'] for a in panel.catalog.entries()}
        self.tiles=[GalleryTile(row,os.path.normcase(os.path.realpath(row['path'])) in registered,
            panel.icons,self.count_selection) for row in rows]
        self.search.textChanged.connect(self.relayout)
        self.message=label('', 'muted');root.addWidget(self.message)
        footer=QHBoxLayout();root.addLayout(footer)
        self.count=label();footer.addWidget(self.count);footer.addStretch()
        footer.addWidget(button('Fechar',self.reject))
        self.review=button('Revisar seleção',self.review_selection,True);footer.addWidget(self.review)
        self.count_selection();self.relayout()

    def count_selection(self):
        count=sum(tile.check.isChecked() for tile in self.tiles) if hasattr(self,'tiles') else 0
        if hasattr(self,'count'):self.count.setText(f'{count} selecionado(s)');self.review.setEnabled(count>0)

    def relayout(self):
        from therion.context.language import control
        query=control(self.search.text());visible=[]
        while self.grid.count():self.grid.takeAt(0)
        for tile in self.tiles:
            show=query in control(tile.row['name']);tile.setVisible(show)
            if show:visible.append(tile)
        columns=max(2,min(5,self.area.viewport().width()//175))
        for i,tile in enumerate(visible):self.grid.addWidget(tile,i//columns,i%columns)
        if hasattr(self,'message'):
            if not visible:self.message.setText('Nenhum aplicativo corresponde à busca.')
            elif self.message.text()=='Nenhum aplicativo corresponde à busca.':self.message.clear()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'tiles'):self.relayout()

    def review_selection(self):
        rows=[tile.row for tile in self.tiles if tile.check.isChecked()]
        if not rows:return
        self.review_dialog=BatchReview(self.panel,rows,self.added)
        self.review_dialog.setWindowModality(Qt.WindowModal);self.review_dialog.show()

    def added(self,apps):
        paths={app.identity['path'] for app in apps}
        for tile in self.tiles:
            if os.path.normcase(os.path.realpath(tile.row['path'])) in paths:
                tile.check.setChecked(False);tile.check.setEnabled(False)
                tile.caption.setText('Já cadastrado')
                tile.setToolTip(tile.row['path']+' — já cadastrado')
        self.message.setText(f'{len(apps)} aplicativo(s) adicionado(s). Nenhuma autonomia foi concedida.')
        self.count_selection()
