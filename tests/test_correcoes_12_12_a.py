"""12/12 (A): perguntas sobre o cofre buscam primeiro, sem o modelo; "não achei" quando nenhuma nota tem todas as palavras."""
import json
import re

import pytest

from therion.agent.contracts import AgentDecision, ToolResult
from therion.agent.vault_questions import vault_question, relevant, vault_absence_claim
from tests.test_personal_context_flow import case
from tests.test_agent_voice_calendar_search import enable, send


@pytest.mark.parametrize('command,topic', [
    ('O que tem no cofre sobre ROAS de empate?', 'roas de empate'),
    ('o que tem no cofre sobre a prova de Circuitos Lógicos?', 'prova de circuitos lógicos'),
    ('O que tem no segundo cérebro sobre o DEC-002 do Aetherion?', 'dec-002 do aetherion'),
    ('Tem alguma nota sobre Roadmap?', 'roadmap'),
    ('O que eu anotei sobre flip-flops no cofre?', 'flip-flops'),
])
def test_vault_questions_give_the_topic(command, topic):
    assert vault_question(command) == topic


@pytest.mark.parametrize('command', ['O que tem na agenda amanhã?', 'O que tem sobre a prova?', 'Procura no cofre Roadmap', 'Que horas são?'])
def test_other_phrases_are_not_vault_questions(command):
    assert vault_question(command) is None


def test_followup_reuses_the_previous_subject():
    assert vault_question('e de engenharia econômica.', previous='prova de circuitos lógicos') == 'prova de engenharia econômica'
    assert vault_question('E sobre Spotify?', previous='prova de circuitos lógicos') == 'spotify'
    assert vault_question('e de engenharia econômica.') is None


def test_loose_words_must_all_appear():
    items = [{'path': 'Aula 10.1.md', 'snippet': 'A receita de bolo é um fluxo fixo'},
             {'path': 'Bolo.md', 'snippet': 'Receita de bolo de cenoura com cobertura'}]
    assert relevant(items, 'receita de bolo de cenoura') == items[1:]
    assert relevant(items, 'DEC-002') == []


def test_absence_claim_without_search_is_caught():
    from therion.agent.contracts import ToolCall
    message = 'Não há registros no cofre sobre o DEC-002 do Aetherion.'
    assert vault_absence_claim(message, [])
    searched = [(ToolCall('search_notes', {'query': 'DEC-002'}), ToolResult('success', data=[]))]
    assert not vault_absence_claim(message, searched)
    assert not vault_absence_claim('Não há eventos na agenda hoje.', [])


class Reader:
    """Modelo fictício: responde citando a primeira nota lida."""
    def __init__(self):
        self.calls = []

    async def decide(self, rows, schemas, budget, *args):
        self.calls.append((rows, schemas))
        ids = re.findall(r'note:\d+', json.dumps(rows))
        return AgentDecision('final', f'A nota fala da prova [{ids[0]}].')


@pytest.fixture
def vault(case):
    host, provider, _, profile = case
    root = profile.parent.parent / '02 - Faculdade'
    root.mkdir()
    (root / 'Circuitos Lógicos.md').write_text('# Circuitos Lógicos\n\n## Prova 1\nPortas lógicas e De Morgan.', encoding='utf-8')
    (root / 'Engenharia Econômica.md').write_text('# Engenharia Econômica\n\n## Prova 2\nVPL e TIR.', encoding='utf-8')
    (root / 'Aula.md').write_text('# Aula\nA receita de bolo é um fluxo fixo.', encoding='utf-8')
    enable(host)
    host._agent_provider = Reader()
    return host


def test_absent_subject_says_not_found_without_model(vault):
    result = send(vault, 'O que tem no cofre sobre receita de bolo de cenoura?')
    assert result.message == 'Não achei nada sobre receita de bolo de cenoura no cofre.'
    assert vault._agent_provider.calls == []


def test_found_subject_is_read_before_the_model_answers(vault):
    result = send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    assert result.status == 'success', result.message
    rows, schemas = vault._agent_provider.calls[0]
    assert schemas == [] and 'Portas lógicas' in json.dumps(rows, ensure_ascii=False)
    result = send(vault, 'e de engenharia econômica.')
    assert result.status == 'success', result.message
    assert 'VPL e TIR' in json.dumps(vault._agent_provider.calls[-1][0], ensure_ascii=False)


def test_explicit_search_drops_notes_without_every_word(vault):
    vault._agent_provider = None
    result = send(vault, 'Procura no cofre receita de bolo de cenoura')
    assert result.message == 'Não achei nada sobre receita de bolo de cenoura no cofre.'
