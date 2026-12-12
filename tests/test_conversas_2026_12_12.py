"""Erros dos testes ao vivo de 12/12/2026: cada teste reproduz um turno real que falhou."""
import pytest

from therion.context.conversation_frame import current_date_request
from therion.core.local_reports import game_mode_fragment, game_mode_request


@pytest.mark.parametrize('command', ['E o dia', 'e o dia?', 'E a data'])
def test_e_o_dia_responde_a_data(command):
    # 18:21 no modo de jogo: "E o dia" (depois de "que horas?") foi para a IA.
    assert current_date_request(command)


@pytest.mark.parametrize('command', ['do modo de jogo.', 'Do modo de jogo'])
def test_pedaco_sem_verbo_nao_liga_o_modo_de_jogo(command):
    # 18:24: o Whisper cortou o "sair" e o pedaço ligava o modo de jogo.
    assert game_mode_request(command) is None
    assert game_mode_fragment(command)


@pytest.mark.parametrize('command', ['Mada de jogo.', 'Sai do mato de jogo'])
def test_grafias_do_whisper(command):
    assert game_mode_request(command) is not None


import therion.core.pc_cleanup as pc_cleanup  # noqa: E402
from tests.test_agent_basic_questions import enable  # noqa: E402
from tests.test_personal_context_flow import case  # noqa: E402,F401  (fixture)


@pytest.mark.parametrize('command,answer', [('Therion?', 'Pois não?'), ('do modo de jogo.', 'Ligar ou desligar o modo de jogo?')])
def test_respostas_locais_curtas(case, command, answer):
    # 18:32 "Therion?" e 18:24 "do modo de jogo." foram para a IA / religaram o modo.
    host, provider, _, _ = case
    agent = enable(host)
    result = host.process_command(command)
    assert result.message == answer and result.ui_action is None, result.message
    assert provider.mock_calls == [] and not agent.observations


def test_pode_limpar_os_temporarios_seguros(case, monkeypatch):
    # 17:45: resposta à oferta do vigia foi para a IA, que recusou.
    host, provider, _, _ = case
    agent = enable(host)
    monkeypatch.setattr(pc_cleanup, 'run', lambda: 'Limpei 0,4 GB.')
    result = host.process_command('Pode limpar os temporários seguros')
    assert result.message.startswith('Limpei 0,4 GB'), result.message
    assert provider.mock_calls == [] and not agent.observations
