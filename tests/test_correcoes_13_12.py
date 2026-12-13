"""Testes ao vivo de 13/12/2026 (bloco 9): cada teste reproduz um turno real que falhou."""
import json
import re

import pytest

from therion.agent.contracts import AgentDecision
from therion.integrations.mcp_tools import pick_device, transfer_target


# 1. A entrada do desktop (process_session_command) não tratava a resposta a "memória ou calendário?".
@pytest.mark.parametrize('answer,expected', [
    ('Lembrete no calendário', 'quando eu te lembro'),
    ('Na memória', 'conteúdo: amanhã eu preciso comprar pão'),
])
def test_resposta_memoria_ou_calendario_pela_entrada_do_desktop(answer, expected, tmp_path, monkeypatch):
    from tests.test_gmail_explicit_queries import host
    from therion.core import voice_reminders
    monkeypatch.setattr(voice_reminders, '_shared', voice_reminders.ReminderStore(tmp_path / 'lembretes.json'))
    orch, _ = next(host.__wrapped__(tmp_path))
    orch.desktop_timers = True
    send = lambda text: orch.process_session_command(text, orch.session_id, orch.confirmation_id)
    result = send('Anota que amanhã eu preciso comprar pão')
    assert result.status == 'clarification' and 'calendário' in result.message
    result = send(answer)
    assert expected in result.message.lower(), result.message


# 2. "Ligar ou desligar o modo de jogo?" → "ligar" ia para a IA.
from tests.test_agent_basic_questions import enable  # noqa: E402
from tests.test_personal_context_flow import case  # noqa: E402,F401  (fixture)


@pytest.mark.parametrize('answer,on', [('ligar', True), ('Desligar.', False)])
def test_resposta_a_pergunta_do_modo_de_jogo(case, answer, on):
    host, provider, _, _ = case
    agent = enable(host)
    send = lambda text: host.process_session_command(text, host.session_id, host.confirmation_id)
    assert send('do modo de jogo.').message == 'Ligar ou desligar o modo de jogo?'
    result = send(answer)
    assert result.ui_action == 'game_mode' and result.ui_payload == {'on': on}, (result.message, result.ui_action, result.ui_payload)
    assert provider.mock_calls == [] and not agent.observations
    assert send('ligar').ui_action != 'game_mode'   # a pergunta vale só para a próxima frase


# 3. Perguntas sobre o cofre: o modelo real, chamado sem ferramentas mas com o histórico das chamadas,
#    escrevia a chamada como texto (<tool_call>{"name": "read_source", ...}) e isso era falado.
from tests.test_correcoes_12_12_a import vault  # noqa: E402,F401  (fixture)
from tests.test_agent_voice_calendar_search import send as agent_send  # noqa: E402


class Imitator:
    """Como o modelo local: com chamadas no histórico, devolve outra chamada em texto."""
    def __init__(self, always=False):
        self.always, self.calls = always, []

    async def decide(self, rows, schemas, budget, *args):
        self.calls.append(rows)
        if self.always or any(row.get('tool_calls') or row.get('role') == 'tool' for row in rows):
            return AgentDecision('final', '<tool_call>\n{"name": "read_source", "arguments": {"source_id": "note:2"}}\n</tool_call>')
        note = re.findall(r'note:\d+', json.dumps(rows))[0]
        return AgentDecision('final', f'A prova 1 cobre portas lógicas e De Morgan [{note}].')


def test_resposta_do_cofre_sem_historico_de_ferramentas(vault):
    vault._agent_provider = Imitator()
    result = agent_send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    assert result.message.startswith('A prova 1 cobre portas lógicas'), result.message
    assert 'Portas lógicas' in json.dumps(vault._agent_provider.calls[-1], ensure_ascii=False)


def test_chamada_em_texto_nunca_vira_resposta(vault):
    vault._agent_provider = Imitator(always=True)
    result = agent_send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    assert '<tool_call>' not in result.message and 'Circuitos Lógicos.md' in result.message, result.message


# 4. Spotify: o Whisper escreve "Transferar"/"Transfer" e "Eco Show de Marcos"/"Marcos".
@pytest.mark.parametrize('phrase,target', [
    ('Transferar a música para o computador', 'computador'),
    ('Transfer a música para a TV', 'tv'),
    ('Transfere a música para a Eco Show de Marcos', 'eco show de marcos'),
])
def test_variacoes_do_verbo(phrase, target):
    assert transfer_target(phrase) == target


DEVICES = [{'id': 'pc', 'name': 'MARCUS', 'type': 'Computer'}, {'id': 'eco', 'name': 'Echo Show  de Marcus', 'type': 'Speaker'}]


@pytest.mark.parametrize('target,device', [
    ('eco show', 'eco'), ('eco show de marcos', 'eco'), ('echo show', 'eco'),
    ('marcos', 'pc'), ('marcus', 'pc'), ('computador', 'pc'),
    ('tv', None), ('tv da sala', None),
])
def test_aparelho_por_semelhanca(target, device):
    found = pick_device(DEVICES, target)
    assert (found and found['id']) == device
