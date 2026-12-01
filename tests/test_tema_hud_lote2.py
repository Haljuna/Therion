"""Tema HUD, lote 2: bolinha liga/desliga dos aplicativos, ícone do programa e janelas de dentro da Autonomia."""
import pytest
from PySide6.QtWidgets import QApplication
from tests import test_autonomy_v4 as autonomy_fixture
from tests.test_constellation import app, window, settle   # noqa: F401
from therion.autonomy.apps import ApplicationCatalog
from therion.autonomy.integration import implementation_version


@pytest.fixture
def catalog():
    fixture = autonomy_fixture.AutonomyTests(); fixture.setUp()
    path = fixture.root/'discord.exe'; path.write_bytes(b'fixture never execute')
    cat = ApplicationCatalog(fixture.runtime); app_ = cat.register('Discord', str(path), ('disc',))
    yield fixture, cat, app_
    fixture.tearDown()


def test_desligar_o_app_tira_ele_do_que_o_therion_abre(catalog):
    fixture, cat, app_ = catalog
    assert cat.resolve('discord')
    cat.set_enabled(app_.id, False)
    assert cat.resolve('discord') == [] and cat.resolve('disc') == []
    assert cat.entries()[0].enabled is False
    cat.set_enabled(app_.id, True)
    assert [a.id for a in cat.resolve('discord')] == [app_.id]


def test_ligado_nao_muda_a_versao_da_permissao(catalog):
    fixture, cat, app_ = catalog
    before = implementation_version(fixture.runtime, app_.as_dict())
    cat.set_enabled(app_.id, False); cat.set_enabled(app_.id, True)
    again = cat.entries()[0]
    assert again == app_ and implementation_version(fixture.runtime, again.as_dict()) == before


def test_led_liga_desliga_com_brilho_e_dica(app):
    from therion.interface.autonomy_widgets import LedToggle
    led = LedToggle(); assert led.isChecked() and led.toolTip() == 'Ligado · clique para desligar'
    led.click(); assert not led.isChecked() and led.toolTip() == 'Desligado · clique para ligar'
    img = led.grab().toImage(); assert img.width() >= 12


def test_app_sem_exe_mostra_a_inicial(app):
    from therion.interface.autonomy_widgets import app_icon
    icon, letter = app_icon('C:/nao/existe.exe', 'Epic Games')
    assert letter == 'E' and not icon.isNull()


def test_linha_do_app_desligado_fica_apagada(app):
    from therion.interface.autonomy_widgets import ExpandableRow
    row = ExpandableRow('x', 'Discord', 'Sem confirmação', True, led=True)
    assert row.led.isChecked() and row.property('off') is not True
    row.set_enabled(False)
    assert not row.led.isChecked() and row.property('off') is True


@pytest.mark.parametrize('seconds,text', [(252, '04:12'), (300, '05:00'), (0.4, '00:00'), (-3, '00:00'), (59.6, '00:59')])
def test_tempo_restante_da_proposta(seconds, text):
    from therion.interface.agent_panel import remaining_text
    assert remaining_text(seconds) == text


def test_aba_propostas_mostra_o_tempo_restante(window):
    from types import SimpleNamespace
    from therion.agent.proposals import ActionProposals
    window._select_interface('constellation', persist=False); window.show(); QApplication.processEvents()
    d = window._dashboard; orch = window._orchestrator; orch._get_agent_store()
    orch._agent_proposals = ActionProposals(orch._agent_store, lambda: orch.session_id)
    orch._agent_proposals.prepare('fixture', {}, 'Concluir tarefa X', lambda a: None, lambda *a: True, lambda a: True)
    d.agent_tab(2); panel = window._agent_panel; panel.refresh_proposals(); panel.proposal_list.setCurrentRow(0)
    panel.refresh_proposals()
    assert panel.proposal_countdown.text().startswith('Restam 0') and panel.proposal_countdown.isVisible()


# ---- Tarefa 11: Saúde do PC e carregamento ----
GB = 1024**3


def test_barra_de_20_segmentos_fica_ambar_aos_85(app):
    from therion.interface.mini_orb import SegmentBar
    bar = SegmentBar(); bar.set_value(.91); assert bar.lit == 18 and bar.tone == 'amber'
    bar.set_value(.61); assert bar.lit == 12 and bar.tone == 'accent'
    bar.set_value(.85); assert bar.tone == 'amber'
    bar.set_value(None); assert bar.lit == 0


def test_titulo_avisa_disco_cheio():
    from therion.interface.mini_orb import health_title
    assert health_title({'c_free': 10*GB, 'c_total': 111*GB}) == 'DISCO C: QUASE CHEIO!'
    assert health_title({'c_free': 50*GB, 'c_total': 111*GB}) == ''
    assert health_title({}) == ''


def test_painel_saude_parcial_mostra_lendo_e_barras_vazias(app):
    from therion.interface.mini_orb import _Panel
    p = _Panel(); p.show_reading({}, partial=True)
    assert p.bars['ram'].lit == 0 and 'lendo…' in p.rows['ram'][0].text()
    p.show_reading({'c_free': 10*GB, 'c_total': 111*GB, 'ram': .61, 'ram_used': 9.8*GB, 'ram_total': 16*GB})
    assert p.alert.text() == 'DISCO C: QUASE CHEIO!' and p.bars['c'].tone == 'amber' and p.bars['ram'].lit == 12


def test_abrir_therion_pelo_painel(app):
    from therion.interface.mini_orb import _Panel
    opened = []; p = _Panel(on_open_main=lambda: opened.append(1))
    p.open_button.click(); assert opened == [1]
    assert not p.free_button.isEnabled() and p.free_button.toolTip()


def test_carregamento_tem_4_etapas(app):
    from therion.interface.launcher import Splash
    s = Splash.__new__(Splash)   # sem iniciar o processo do app
    from therion.interface.launcher import STEP_NAMES
    assert STEP_NAMES == ('Serviços', 'Voz', 'IA', 'Interface')


def test_status_lights_three_colours():
    """Voz, modelo local e nuvem ao lado da engrenagem: verde ligado, amarelo ligando, vermelho desligado."""
    from therion.interface.home_column import light_levels
    health = dict(ai=True, tts=True, levels=dict(ai='ok', voice='ok', stt='ok'))
    assert light_levels(health, {}, preparing=False) == {'voice': 'on', 'model': 'on'}
    starting = dict(health, levels=dict(ai='ok', voice='ok', stt='warn'))
    assert light_levels(starting, {}, preparing=True) == {'voice': 'starting', 'model': 'starting'}
    off = dict(ai=False, tts=False, levels=dict(ai='off', voice='off', stt='error'))
    assert light_levels(off, {'ai': {'online': 'groq'}}, preparing=False) == {'voice': 'off', 'model': 'off', 'cloud': 'on'}
    broken = dict(health, levels=dict(ai='ok', voice='ok', stt='error'))
    assert light_levels(broken, {}, preparing=False)['voice'] == 'off'


def test_status_lights_sit_left_of_gear_and_header_has_no_chips(window):
    window._select_interface('constellation', persist=False); window.resize(1640, 1000); window.show(); QApplication.processEvents()
    d = window._dashboard; d.navigate(0); d._arrange_scene(); QApplication.processEvents()
    assert set(d.chips) == {'waiting'}
    lights = d.status_lights
    assert not lights.isHidden() and lights.geometry().right() < d.gear_button.geometry().left()
    assert abs(lights.geometry().center().y() - d.gear_button.geometry().center().y()) <= 2
    assert all(light.toolTip() for light in lights.lights.values() if not light.isHidden())
