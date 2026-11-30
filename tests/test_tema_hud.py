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
from PySide6.QtCore import QPointF, QRectF, Qt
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


# ---- Tarefa 4: estrutura do painel ----
from datetime import date, datetime
from unittest.mock import MagicMock
from PySide6.QtWidgets import QPushButton, QLabel


def nav_titles(d):
    lay = d.nav_layout
    items = [lay.itemAt(i).widget() for i in range(lay.count())]
    return [w.text() for w in items if isinstance(w, QPushButton) and not w.isHidden()]


def test_menu_a_esquerda_com_nomes(window):
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents(); d._arrange_scene()
    assert nav_titles(d) == ['Início', 'Conversas', 'Agenda', 'Tarefas', 'E-mails', 'Conhecimento']
    assert d.nav.geometry().x() < d.width()/4 and d.nav.width() >= 200
    assert d.gear_button.isVisible()   # Configurações pela engrenagem


def test_cartao_do_dia_tem_agenda_tarefas_e_botoes(app):
    from therion.interface.home_column import DayCard
    card = DayCard(); opened = []
    card.open_agenda.connect(lambda: opened.append('agenda')); card.open_tasks.connect(lambda: opened.append('tasks'))
    card.render_agenda([{'time': '09:00', 'title': 'Reunião'}, {'time': '15:00', 'title': 'Planejamento'}])
    card.render_tasks([{'title': 'Lista de Cálculo', 'state': 'pending', 'due': '2026-11-28T12:00:00+00:00'},
                       {'title': 'Revisar Prismion', 'state': 'pending', 'due': '2026-11-29T12:00:00+00:00'},
                       {'title': 'Feita', 'state': 'completed', 'due': None}], today=date(2026, 11, 28))
    assert card.agenda_button.text() == 'VER AGENDA ›' and card.tasks_button.text() == 'VER TAREFAS ›'
    assert [r.title.text() for r in card.task_rows] == ['Lista de Cálculo', 'Revisar Prismion']
    assert card.task_rows[0].due.text() == 'HOJE' and card.task_rows[0].due.property('tone') == 'amber'
    assert card.task_rows[1].due.text() == 'DOM 29'
    assert card.footer.text() == '1 para hoje · 1 nos próximos dias'
    assert [r.time.text() for r in card.agenda_rows] == ['09:00', '15:00']
    card.agenda_button.click(); card.tasks_button.click(); assert opened == ['agenda', 'tasks']


def test_painel_mostra_cartoes_da_coluna_direita(window):
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents(); d._arrange_scene()
    for card in (d.day_card, d.system_card):
        assert card.isVisible() and card.mapTo(d, card.rect().topLeft()).x() > d.width()*.7
    assert not d.confirm_card.isVisible()   # só aparece com pendência


def test_mutar_bloqueia_a_escuta_e_marca_o_botao(window):
    d = scene(window)
    d.mute_button.click()
    assert window.mic_muted and d.mute_button.isChecked()
    window._voice_pipeline = MagicMock(); window._processing = False; window._pending_plan = None
    window._on_voice_pressed()
    window._voice_pipeline.start.assert_not_called()
    window.set_mic_muted(False); assert not d.mute_button.isChecked()


def test_conversa_ao_vivo_mostra_as_ultimas_falas(window):
    d = scene(window)
    for i in range(5): d.live_chat.add('Você' if i % 2 == 0 else 'Therion', f'fala {i}')
    texts = [row.text.text() for row in d.live_chat.rows]
    assert texts == ['fala 1', 'fala 2', 'fala 3', 'fala 4']
    assert d.live_chat.rows[-1].who.text().startswith('VOCÊ')


@pytest.mark.parametrize('size', [(1920, 1080), (1440, 900), (960, 640)])
def test_nada_fica_fora_da_tela(window, size):
    d = scene(window); window.resize(*size); QApplication.processEvents(); d._arrange_scene()
    for w in (d.mute_button, d.composer, d.nav):
        top_left = w.mapTo(d, w.rect().topLeft())
        assert d.rect().contains(top_left) and d.rect().contains(top_left + w.rect().bottomRight()), w


# ---- Tarefa 5: confirmação âmbar ----
def test_proposta_usa_quadro_ambar_e_cartao_da_coluna(window):
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents()
    try:
        show_confirmation_preview(window); d._arrange_scene(); QApplication.processEvents()
        assert d.proposal_bar.property('tone') == 'amber'
        assert d.confirm_card.isVisible() and 'Concluir tarefa X' in d.confirm_card.text.text()
        assert d.confirm_card.confirm.isEnabled() and d.confirm_card.cancel.isEnabled()
    finally:
        window._processing = False


def test_cartao_de_confirmacao_some_sem_pendencia(window):
    d = scene(window); window.resize(1920, 1080); d.poll(); QApplication.processEvents()
    assert not d.confirm_card.isVisible()


# ---- Tarefa 7: Conversas, Agenda e Tarefas ----
from types import SimpleNamespace


@pytest.mark.parametrize('action,target,expected', [
    ('calendário hoje', '', 'consultou Agenda'), ('criar evento calendário', '', 'preparou evento na Agenda'),
    ('buscar segundo cérebro', 'x', 'consultou o Segundo Cérebro'), ('abrir aplicativo', 'Discord', 'abriu Discord'),
    ('listar aliases', '', ''),
])
def test_linha_de_acao_pelo_pedido(action, target, expected):
    from therion.interface.desktop import action_line
    assert action_line(SimpleNamespace(action=action, target=target)) == expected
    assert action_line(None) == ''


def test_resposta_ganha_linha_de_acao(window):
    d = scene(window)
    window._append('Therion', 'Você tem 4 eventos.', action='consultou Agenda')
    assert '◇ consultou Agenda' in window._history.toPlainText()
    window._append('Therion', 'Sem ação.')
    assert window._history.toPlainText().count('◇') == 1


def test_contador_de_mensagens(window):
    d = scene(window)
    d.response('Você', 'oi'); d.response('Therion', 'olá')
    assert d.message_count.text() == '2 mensagens'


def test_agenda_marca_agora_e_apaga_o_passado(window):
    d = scene(window); today = window._orchestrator._calendar_now().date(); d.day = today
    d.render_calendar({'state': 'ready', 'items': [{'time': '00:00', 'title': 'Antes'},
                                                   {'time': '23:59', 'title': 'Depois'}]}, today)
    listing = next(l for l, _, compact in d.calendar_lists if not compact)
    rows = [listing.item(i).data(Qt.UserRole) for i in range(listing.count())]
    assert [r.get('title') or ('AGORA' if r.get('now') else '') for r in rows] == ['Antes', 'AGORA', 'Depois']
    assert rows[0]['past'] is True and not rows[2].get('past')


def test_tarefas_aba_da_conversa_avisa_que_e_temporaria(window):
    d = scene(window)
    tabs, lists, compact = next(t for t in d.task_tabs if not t[2])
    note = tabs.widget(1).findChild(QLabel, 'note')
    assert note.text() == 'Temporárias, apagadas ao limpar ou encerrar.'


# ---- Tarefa 8: E-mails, Conhecimento e Configurações ----
def test_consultas_recentes_guardam_as_ultimas_5(window):
    d = scene(window); d.command = lambda text: None   # sem orquestrador: só a lista da sessão
    for i in range(7):
        d.knowledge_query.setText(f'q{i}'); d.search_knowledge()
    assert [r.text() for r in d.recent_queries.rows] == ['q6', 'q5', 'q4', 'q3', 'q2']
    d.knowledge_query.setText('q4'); d.search_knowledge()
    assert [r.text() for r in d.recent_queries.rows][:2] == ['q4', 'q6']   # repetida sobe, sem duplicar


def test_diagnostico_mostra_os_pontos_de_saude(window):
    d = scene(window)
    levels = {'ai': 'ok', 'voice': 'error', 'stt': 'ok', 'mail': 'warn'}
    d._render_health({'levels': levels, 'words': {k: k for k in levels}})
    assert d.diagnostic_card.dots['voice'].property('level') == 'error'
    assert d.system_card.summary.text() == 'ATENÇÃO'


# ---- Tarefa 10: diálogos HUD ----
from PySide6.QtCore import QTimer


def _inspect_modal(d, check):
    seen = {}
    def run():
        dialog, layer, _ = d.surfaces.modals[-1]
        from therion.interface.workspace import ScenePanel
        seen['tone'] = layer.findChild(ScenePanel).property('tone'); seen.update(check(dialog) or {})
        dialog.reject()
    QTimer.singleShot(0, run)
    return seen


def test_excluir_historico_e_ambar_e_diz_o_que_apaga(window):
    from therion.interface.surface_dialogs import MessageBox
    d = scene(window)
    seen = _inspect_modal(d, lambda dlg: {'what': dlg.informativeText()})
    MessageBox.destructive(d, 'Excluir histórico?', 'Excluir todas as conversas e seus índices?',
                           what='todas as conversas e os índices delas. Não dá para desfazer.', accept='Excluir')
    assert seen['tone'] == 'amber' and seen['what'].startswith('Vai apagar: todas as conversas')


def test_erro_e_vermelho(window):
    from therion.interface.surface_dialogs import MessageBox
    d = scene(window)
    seen = _inspect_modal(d, lambda dlg: {})
    MessageBox.critical(d, 'Erro ao ligar o navegador', 'O navegador não abriu.')
    assert seen['tone'] == 'danger'


def test_pergunta_comum_e_ciano(window):
    from therion.interface.surface_dialogs import MessageBox
    d = scene(window)
    seen = _inspect_modal(d, lambda dlg: {})
    MessageBox.question(d, 'Descartar as mudanças?', 'As mudanças não salvas serão perdidas.')
    assert seen['tone'] == 'accent'


# ---- Tarefa 12: compacto, jogo e ícones ----
def test_compacto_mostra_o_essencial(window):
    d = scene(window); d.set_compact(True); QApplication.processEvents(); d._arrange_scene()
    try:
        assert window.width() == 420
        assert d.mute_button.isVisible() and d.composer.isVisible()
        assert not d.nav.isVisible() and not d.right_column.isVisible() and not d.state_line.isVisible()
        assert [b.text().split()[0] for b, _ in d.compact_shortcuts.values()] == ['AGENDA', 'TAREFAS', 'E-MAILS']
        show_confirmation_preview(window); d._arrange_scene(); QApplication.processEvents()
        assert d.compact_wait.isVisible() and 'Concluir tarefa X' in d.compact_wait.text.text()
        assert d.rect().contains(d.compact_wait.geometry())
    finally:
        window._processing = False; d.set_compact(False)


def test_modo_de_jogo_troca_ciano_por_vermelho_e_volta(window):
    d = scene(window)
    window._set_game_mode(True); QApplication.processEvents()
    try:
        sheet = d.styleSheet().lower()
        assert '#ff4d64' in sheet and '#3fd8ff' not in sheet
        assert '#ff4d64' in d.day_card.styleSheet().lower()
    finally:
        window._set_game_mode(False); QApplication.processEvents()
    assert '#3fd8ff' in d.styleSheet().lower() and '#ff4d64' not in d.styleSheet().lower()


def test_icone_simplificado_tem_os_tamanhos():
    from PySide6.QtGui import QIcon
    from pathlib import Path
    ico = Path(__file__).resolve().parents[1]/'therion'/'assets'/'therion-orb.ico'
    sizes = {s.width() for s in QIcon(str(ico)).availableSizes()}
    assert {16, 24, 32, 48} <= sizes


def test_janela_larga_nao_cobre_a_linha_de_estado(window):
    d = scene(window); window.resize(1920, 1080); d.open_mail(); d._arrange_scene(); QApplication.processEvents()
    assert not d.workspace.panels['mail'].geometry().intersects(d.state_line.geometry())


def test_detalhe_sozinho_abre_no_tamanho_normal(window):
    from PySide6.QtWidgets import QLabel as _L
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents()
    detail = d.workspace.register('detail-solo', 'Detalhes', _L('fictício'))
    d.workspace.open('detail-solo'); d._arrange_scene(); QApplication.processEvents()
    assert detail.geometry() == d.panel_opening_rect() and d.workspace.layout_mode() == 'single'


def test_grade_some_com_janelas_largas_para_a_orbe_ficar_a_60fps(window):
    d = scene(window); window.resize(1920, 1080); QApplication.processEvents(); d._arrange_scene()
    assert d.grid_layer.isVisible()
    d.workspace.open('tasks'); d.workspace.open('calendar'); d._arrange_scene()
    assert d.workspace.layout_mode() == 'wide' and not d.grid_layer.isVisible()
