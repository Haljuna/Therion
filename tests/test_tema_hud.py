"""Tema HUD (Modelo A V3): cores, QSS, quadro e arrumação. Dados fictícios, sem serviços."""
import re
from therion.interface import design_system as ds, surface_dialogs, autonomy_widgets

STYLES = {'COMPONENT_STYLE': ds.COMPONENT_STYLE, 'PANEL_STYLE': ds.PANEL_STYLE,
          'SURFACE_STYLE': surface_dialogs.SURFACE_STYLE, 'autonomy PANEL_STYLE': autonomy_widgets.PANEL_STYLE}


def _colors(qss):
    found = {c.lower() for c in re.findall(r'#[0-9A-Fa-f]{6}\b', qss)}
    for r, g, b in re.findall(r'rgba?\((\d+),\s*(\d+),\s*(\d+)', qss):
        found.add('#%02x%02x%02x' % (int(r), int(g), int(b)))
    return found


def test_tokens_sao_os_da_spec():
    spec = dict(background='#0a1118', surface='#0f1a24', line='#2a3f4e', text='#dbe7ef',
                muted='#9fb7c7', faint='#3b5160', accent='#3fd8ff', amber='#ff9a3c', voice='#ffd25a',
                success='#5fe3a1', danger='#ff5a5a')
    assert {k: ds.COLORS[k] for k in spec} == spec
    assert ds.FONT_UI == '"Bahnschrift"' and ds.FONT_MONO == '"Consolas"'


def test_estilos_so_usam_cores_do_tema():
    allowed = set(ds.COLORS.values()) | set(ds.SHADES.values()) | {'#000000', '#ffffff'}
    for name, qss in STYLES.items():
        assert _colors(qss) <= allowed, (name, sorted(_colors(qss) - allowed))


def test_estilos_sem_cantos_arredondados_e_com_bahnschrift():
    for name, qss in STYLES.items():
        radii = {int(v) for v in re.findall(r'border-radius:\s*(\d+)px', qss)}
        assert radii <= {0, 2, 3}, (name, radii)   # cantos vêm do quadro HUD
    assert 'Bahnschrift' in ds.COMPONENT_STYLE


def test_historico_voce_amarelo_therion_ciano():
    assert '#ffd25a' in ds.history_html('<b style="color:#fb923c">VOCÊ</b>').lower()
    assert '#3fd8ff' in ds.history_html('<b style="color:#fb923b">THERION</b>').lower()


# ---- Tarefa 2: quadro HUD ----
import pytest
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtWidgets import QApplication, QFrame
from tests.test_constellation import app, window, settle   # noqa: F401  (fixtures)


def scene(window):
    window._select_interface('constellation', persist=False)
    window.resize(1440, 900); window.show(); QApplication.processEvents()
    d = window._dashboard; settle(lambda: not d.workers)
    return d


def test_cut_path_tira_os_dois_cantos():
    from therion.interface.hud_shape import cut_path
    path = cut_path(QRectF(0, 0, 200, 100), 12)
    assert not path.contains(QPointF(1, 1)) and not path.contains(QPointF(199, 99))
    assert path.contains(QPointF(199, 1)) and path.contains(QPointF(100, 50))


def test_janela_hud_tem_canto_vazio_e_traco_ciano(window):
    d = scene(window); d.navigate(3); QApplication.processEvents()
    panel = d.workspace.panels['tasks']
    import inspect; assert 'SLIDE_MS=220' in inspect.getsource(type(panel))   # conftest zera nos testes
    img = panel.grab().toImage()
    assert img.pixelColor(1, 1).alpha() == 0
    assert img.pixelColor(30, 0).name() == '#3fd8ff'


def test_cartao_tem_canto_cortado(app):
    from therion.interface.hud_shape import make_card
    card = QFrame(); card.resize(200, 80); make_card(card)
    img = card.grab().toImage()
    assert img.pixelColor(1, 1).alpha() == 0 and img.pixelColor(100, 40).alpha() > 0


# ---- Tarefa 3: arrumação da cena ----
def show_confirmation_preview(window):
    """Proposta pendente pelo mesmo caminho do teste da barra de proposta (test_constellation)."""
    from types import SimpleNamespace
    from therion.agent.proposals import ActionProposals
    d = window._dashboard; orch = window._orchestrator
    orch._get_agent_store()
    orch._agent_proposals = ActionProposals(orch._agent_store, lambda: orch.session_id)
    orch._agent_proposals.prepare('fixture', {}, 'Concluir tarefa X', lambda args: None, lambda *a: True, lambda a: True)
    orch._agent_runtime = SimpleNamespace(waiting_confirmation=True, active=True, sources=())
    window._processing = True
    d.poll(); QApplication.processEvents()
    return d


def test_terceira_janela_fecha_a_mais_antiga(window):
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents()
    for key in ('tasks', 'calendar', 'conversations'):
        d.workspace.open(key); QApplication.processEvents()
    assert set(d.workspace.visible_keys()) == {'calendar', 'conversations'}
    assert d.workspace.panels['tasks'].window_state == 'minimized'


def test_uma_janela_fica_a_direita_e_a_orbe_encolhe(window):
    d = scene(window); d.workspace.open('tasks'); d._arrange_scene(); QApplication.processEvents()
    area = d.workspace_rect(); rect = d.workspace.panels['tasks'].geometry()
    assert rect.width() <= .62*area.width()+1 and rect.center().x() > area.center().x()
    assert d.workspace.layout_mode() == 'single' and d.orb_scale() == .78


def test_janela_larga_ou_duas_janelas_apagam_a_orbe(window):
    d = scene(window); d.open_mail(); d._arrange_scene()
    assert d.workspace.layout_mode() == 'wide' and d.orb_scale() == .16
    d.workspace.panels['mail'].dismiss(); d.workspace.open('tasks'); d.workspace.open('calendar'); d._arrange_scene()
    assert d.workspace.layout_mode() == 'wide' and d.orb_scale() == .16
    for key in d.workspace.visible_keys():
        assert not d.workspace.panels[key].geometry().intersects(d.composer.geometry())


def test_sem_janelas_orbe_inteira(window):
    d = scene(window); assert d.workspace.layout_mode() == 'none' and d.orb_scale() == 1.


def test_confirmacao_fica_por_cima_de_duas_janelas(window):
    d = scene(window); d.open_mail(); d.workspace.open('tasks'); d._arrange_scene()
    try:
        show_confirmation_preview(window); d._arrange_scene(); QApplication.processEvents()
        assert d.confirm_overlay.isVisible() and not d.proposal_bar.isHidden()
        hit = d.childAt(d.confirm_overlay.geometry().center())
        assert hit is d.confirm_overlay or d.confirm_overlay.isAncestorOf(hit)
    finally:
        window._processing = False
