"""Sistema visual Obsidiana: tokens e componentes compartilhados."""
import re

# Tema HUD (Modelo A V3, spec 2026-11-27-telas-tema-hud-design.md).
COLORS = dict(background='#0a1118', surface='#0f1a24', line='#2a3f4e', text='#dbe7ef',
              muted='#9fb7c7', faint='#3b5160', accent='#3fd8ff', amber='#ff9a3c', voice='#ffd25a',
              success='#5fe3a1', danger='#ff5a5a')
COLORS['warning'] = COLORS['amber']   # nome antigo, ainda lido por testes e telas
# Tons de apoio para fundos de campo, hover e realces apagados (derivados das cores acima).
SHADES = dict(field='#081018', hover='#12222e', sel='#123445', accentDim='#1f6f86', amberDim='#5a3a1a',
              dangerDim='#4a1c1f', ledOff='#24394a', ledRing='#33505f')
FONT_UI = '"Bahnschrift"'
FONT_MONO = '"Consolas"'
SPACING = 8
RADIUS = 0


# Modo de jogo: o que é ciano vira vermelho (spec HUD). Os pares são únicos para a troca voltar sem perda.
GAME_SWAP = (('#3fd8ff', '#ff4d64'), ('#1f6f86', '#7a2633'), ('#123445', '#3a141b'))
GAME = {'on': False}


def accent():
    """Ciano do tema, ou vermelho no modo de jogo (para quem desenha com QPainter)."""
    return '#ff4d64' if GAME['on'] else COLORS['accent']


def game_palette(sheet, on):
    """Troca as cores de destaque de um QSS para o modo de jogo (on) ou de volta (off)."""
    for cyan, red in GAME_SWAP:
        source, target = (cyan, red) if on else (red, cyan)
        sheet = sheet.replace(source, target).replace(source.upper(), target)
    return sheet


def qss(template):
    """Troca {nome} pelos tokens; chaves de CSS ficam duplicadas no modelo."""
    return template.format(**COLORS, **SHADES, ui=FONT_UI, mono=FONT_MONO)


COMPONENT_STYLE = qss("""
QWidget {{ background:transparent; }}
QLabel {{ background:transparent; }}
QDialog, QMenu, QToolTip {{ background:{surface}; color:{text}; border:1px solid {line}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QTimeEdit, QDoubleSpinBox {{ color:{text}; background:{field}; border:0; border-bottom:1px solid {line}; border-radius:0; padding:7px 4px; selection-background-color:{sel}; }}
QComboBox QAbstractItemView {{ background:{surface}; color:{text}; selection-background-color:{sel}; }}
QListWidget, QListView, QTreeView {{ color:{text}; background:transparent; border:0; }}
QListWidget::item {{ padding:9px 8px; border-bottom:1px solid {line}; }}
QListWidget::item:selected {{ color:{text}; background:{sel}; }}
QTabWidget::pane {{ border:0; background:transparent; }}
QTabBar::tab {{ color:{muted}; background:transparent; padding:7px 14px; font-size:12px; letter-spacing:2px; border-bottom:2px solid transparent; }}
QTabBar::tab:selected {{ color:{accent}; border-bottom:2px solid {accent}; }}
QScrollArea {{ border:0; background:transparent; }}
QScrollBar:vertical {{ width:6px; background:transparent; }}
QScrollBar:horizontal {{ height:6px; background:transparent; }}
QScrollBar::handle {{ background:{line}; border-radius:0; min-width:24px; min-height:24px; }}
QScrollBar::handle:hover {{ background:{accentDim}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
QCheckBox {{ spacing:8px; padding:4px 2px; }}
QCheckBox::indicator {{ width:14px; height:14px; border:1px solid {accentDim}; border-radius:0; background:{field}; }}
QCheckBox::indicator:checked {{ background:{accent}; border-color:{accent}; }}
QGroupBox {{ border:1px solid {line}; border-radius:0; margin-top:16px; padding:16px 12px 12px; }}
QGroupBox::title {{ color:{accent}; subcontrol-origin:margin; left:12px; padding:0 8px; }}
QWidget {{ color:{text}; font-family:{ui}, "Segoe UI"; font-size:13px; }}
QLabel#muted, QLabel[role="muted"] {{ color:{muted}; font-size:12px; }}
QLabel#clock {{ color:{muted}; font-family:{mono}; font-size:12px; }}
QLabel#brand {{ color:{text}; font-size:16px; font-weight:600; letter-spacing:8px; }}
QLabel#state {{ color:{accent}; font-size:13px; letter-spacing:2px; }}
QLabel#heading, QLabel[role="title"] {{ font-size:18px; font-weight:600; letter-spacing:3px; }}
QLabel[role="mono"] {{ font-family:{mono}; }}
QPushButton, QToolButton {{ border-radius:0; color:{text}; background:{hover}; border:1px solid {line}; padding:6px 12px; letter-spacing:1px; }}
QPushButton:hover, QToolButton:hover {{ color:{text}; background:{sel}; border-color:{accent}; }}
QPushButton:disabled, QToolButton:disabled {{ color:{faint}; background:transparent; border-color:{line}; }}
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QComboBox:focus, QSpinBox:focus, QCheckBox:focus, QListWidget:focus {{ border:1px solid {accent}; }}
QPushButton[primary="true"] {{ color:{accent}; background:rgba(63,216,255,20); border:1px solid {accent}; font-weight:600; }}
QPushButton[primary="true"]:hover {{ background:rgba(63,216,255,45); }}
QPushButton[tone="amber"] {{ color:{amber}; background:{amberDim}; border-color:{amber}; }}
QPushButton[tone="danger"] {{ color:{danger}; background:{dangerDim}; border-color:{danger}; }}
QPushButton[tone="ghost"] {{ color:{muted}; background:transparent; border-color:transparent; }}
QPushButton[tone="ghost"]:hover {{ color:{accent}; border-color:{line}; }}
QPushButton[size="sm"] {{ padding:3px 8px; font-size:11px; letter-spacing:2px; }}
QPushButton#nav {{ border:1px solid {line}; background:rgba(15,26,36,200); color:{muted}; padding:0 14px; text-align:left; font-size:13px; font-weight:600; }}
QPushButton#nav:hover {{ background:{hover}; color:{text}; border-color:{accentDim}; }}
QPushButton#nav:checked {{ background:{hover}; color:{text}; border:1px solid {accent}; border-right:2px solid {accent}; }}
QPushButton#nav[windowOpen="true"] {{ color:{text}; }}
QFrame#composer {{ background:transparent; border:0; border-bottom:1px solid {line}; border-radius:0; }}
QFrame#composer[focused="true"] {{ border:0; border-bottom:1px solid {accent}; }}
QPlainTextEdit#input {{ font-size:14px; border:0; padding:4px; background:transparent; }}
QPlainTextEdit#input:focus {{ border:0; }}
QFrame#composer QPlainTextEdit#input {{ font-size:12px; padding:2px 4px; }}
QFrame#responsePreview {{ background:rgba(15,26,36,200); border:1px solid {line}; border-radius:0; }}
QTextEdit#lastResponse {{ color:{text}; font-size:14px; border:0; background:transparent; }}
QFrame#proposal {{ background:transparent; border:0; }}
QPushButton#sessionButton {{ font-size:12px; padding:6px 10px; background:{surface}; }}
QPushButton#textLink {{ color:{accent}; background:transparent; border:0; padding:6px 2px; letter-spacing:2px; }}
QPushButton#btnSend, QPushButton#btnVoice {{ padding:0; border:0; background:transparent; }}
QToolButton#headerAction {{ padding:4px; background:transparent; border-color:transparent; color:{muted}; }}
QToolButton#headerAction:hover {{ color:{accent}; border-color:{line}; }}
QTextEdit#conversationHistory {{ background:rgba(15,26,36,200); border:0; padding:14px; font-size:14px; }}
""")
PANEL_STYLE = qss("""
QFrame#workspacePanel {{ background:transparent; border:0; }}
QFrame#panelTitleBar {{ background:transparent; border:0; border-bottom:1px solid {line}; }}
QLabel#panelTitle {{ color:{text}; font-size:14px; font-weight:600; letter-spacing:3px; }}
QLabel#panelSubtitle {{ color:{faint}; font-size:10px; letter-spacing:2px; padding-left:6px; }}
QPushButton#panelWindowControl {{ background:transparent; border:1px solid transparent; border-radius:0; color:{muted}; font-size:17px; padding:0; }}
QPushButton#panelWindowControl:hover {{ background:{hover}; color:{accent}; border-color:{line}; }}
QPushButton#panelWindowControl:focus {{ border:1px solid {accent}; }}
""")

# Cores do histórico antigo (desktop.py) -> tema HUD. '#fb923b' é o rótulo THERION.
_HISTORY_COLORS = {'#fb923c':'#ffd25a', '#fb923b':'#3fd8ff', '#21170e':'#1c1a10', '#171717':'#0f1a24',
                   '#f5f5f5':'#dbe7ef', '#6b3a14':'#4a4020', '#242424':'#2a3f4e'}

def history_html(markup, *, classic=False):
    """Theme HTML styles only; message text and escaped markup remain untouched."""
    palette={v.lower():k for k,v in _HISTORY_COLORS.items()} if classic else _HISTORY_COLORS
    def tag(match):
        value=match[0]
        value=re.sub(r'#[0-9a-fA-F]{6}\b',lambda color:palette.get(color[0].lower(),color[0]),value)
        if not classic:
            value=re.sub(r'font-size:\s*(?:13|16)px', 'font-size:14px',value)
            value=re.sub(r'font-size:\s*11px', 'font-size:12px',value)
        else:
            value=re.sub(r'font-size:\s*14px','font-size:13px',value)
        return value
    return re.sub(r'<[^>]+>',tag,markup)
