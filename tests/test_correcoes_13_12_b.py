"""Testes ao vivo de 13/12/2026, 17h25 (bloco 10): o que ainda falhou depois das correções de 13/12."""
import json
import re
from pathlib import Path

import pytest

from therion.agent.contracts import AgentDecision
from tests.test_correcoes_12_12_a import vault  # noqa: F401  (fixture)
from tests.test_personal_context_flow import case  # noqa: F401  (fixture)
from tests.test_agent_voice_calendar_search import send as agent_send


# 1. Nota real maior que a leitura (3000 caracteres): o modelo diz "não contém…", a trava de leitura
#    integral recusa e saía "Não há leitura integral verificada…" em vez das notas achadas.
class Negador:
    def __init__(self):
        self.calls = []

    async def decide(self, rows, schemas, budget, *args):
        self.calls.append(rows)
        note = re.findall(r'note:\d+', json.dumps(rows))[0]
        return AgentDecision('final', f'A nota [{note}] não contém detalhes sobre a data da prova.')


def test_leitura_parcial_com_nao_contem_lista_as_notas(vault):
    note = Path(vault.second_brain.vault_root) / '02 - Faculdade' / 'Circuitos Lógicos.md'
    note.write_text('# Circuitos Lógicos\n\n## Prova 1\nPortas lógicas e De Morgan.\n' + 'Linha de conteúdo da aula.\n' * 300,
                    encoding='utf-8')
    vault._agent_provider = Negador()
    result = agent_send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    assert result.message.startswith('Achei sobre prova de circuitos lógicos'), result.message
    assert 'Circuitos Lógicos.md' in result.message


# 2. A voz lia "note:16", os caminhos das notas e "offset=3000".
def test_fala_sem_ids_caminhos_nem_offset():
    from therion.voice.speech_phrasing import phrase_for_speech
    spoken = phrase_for_speech('A nota **note:16** trata de testes.\n'
                               '- **note:17**: 02 - Faculdade/Trabalhos e Avalições.md\n'
                               '- 10 - Projetos/Therion/Roadmap.md [note:1]\n'
                               'A leitura parcial (offset=3000) continua.')
    assert 'note' not in spoken and '.md' not in spoken and 'offset' not in spoken and '/' not in spoken, spoken
    assert 'Trabalhos e Avalições' in spoken and 'Roadmap' in spoken and 'A nota trata de testes' in spoken, spoken


def test_fala_de_lista_de_notas_separada_por_virgula():
    # 13/12 18h20: o caminho atravessava as vírgulas e só o último nome era falado.
    from therion.voice.speech_phrasing import phrase_for_speech
    spoken = phrase_for_speech('Achei sobre prova de circuitos lógicos: 10 - Projetos/Therion/Testes pendentes.md [note:6], '
                               '02 - Faculdade/Trabalhos e Avalições.md [note:7], '
                               '02 - Faculdade/Disciplinas/2026.2/Circuitos Lógicos.md [note:10].')
    assert spoken == 'Achei sobre prova de circuitos lógicos: Testes pendentes, Trabalhos e Avalições, Circuitos Lógicos.', spoken
    assert phrase_for_speech('A leitura parcial de note:21 mostra que falta.') == 'A leitura parcial mostra que falta.'


def test_nota_com_o_assunto_no_nome_e_lida_primeiro(vault):
    root = Path(vault.second_brain.vault_root)
    (root / '10 - Projetos').mkdir()
    (root / '10 - Projetos' / 'Testes pendentes.md').write_text(
        '# Testes\n' + 'O que tem no cofre sobre a prova de Circuitos Lógicos? prova circuitos lógicos.\n' * 20, encoding='utf-8')
    class Reader:
        calls = []
        async def decide(self, rows, schemas, budget, *args):
            self.calls.append(rows)
            return AgentDecision('final', 'A prova 1 cobre portas lógicas.')
    vault._agent_provider = Reader()
    agent_send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    prompt = vault._agent_provider.calls[-1][1]['content']
    assert 'Portas lógicas' in prompt, prompt


def test_fala_sem_frase_de_offset():
    # 13/12 18h48: "A leitura foi parcial até o offset 3000 de 8833 caracteres, …" era falado.
    from therion.voice.speech_phrasing import phrase_for_speech
    spoken = phrase_for_speech('Bugs críticos bloqueiam a conclusão. A leitura foi parcial até o offset 3000 de 8833 '
                               'caracteres, indicando que há conteúdo não consultado.\nFim.')
    assert spoken == 'Bugs críticos bloqueiam a conclusão. Fim.', spoken


def test_pedido_ao_modelo_proibe_falar_de_offset(vault):
    from tests.test_correcoes_12_12_a import Reader
    vault._agent_provider = Reader()
    agent_send(vault, 'O que tem no cofre sobre a prova de Circuitos Lógicos?')
    system = vault._agent_provider.calls[-1][0][0]['content']
    assert 'offset' in system and 'caracteres' in system, system[-400:]


@pytest.mark.parametrize('phrase,text', [
    ('Anota na memória que eu prefiro letras menores', 'eu prefiro letras menores'),
    ('Guarda na memória que amanhã tenho prova', 'amanhã tenho prova'),
    ('Anote na minha memória que eu gosto de café.', 'eu gosto de café'),
])
def test_anota_na_memoria(phrase, text):
    # 13/12 19h13: "Anota na memória que…" ia para a IA (137 s) e não virava prévia.
    from therion.memory.commands import memory_request
    assert memory_request(phrase) == {'operation': 'add', 'text': text}


def test_pode_salvar_logo_depois_da_previa(tmp_path):
    # 13/12 17h26: "Pode salvar" depois da prévia ia para a IA: "Não há recibo verificado…".
    from tests.test_gmail_explicit_queries import host
    orch, _ = next(host.__wrapped__(tmp_path))
    send = lambda text: orch.process_session_command(text, orch.session_id, orch.confirmation_id)
    send('salve')
    assert orch.last_route == 'memória'   # "salve" sozinho é memória
    send('Pode salvar')
    assert orch.last_route != 'memória'   # sem prévia recente, "pode salvar" não é da memória
    assert 'Conteúdo: eu prefiro letras menores' in send('Lembre que eu prefiro letras menores').message
    result = send('Pode salvar')
    assert orch.last_route == 'memória' and 'recibo' not in result.message, result.message


def test_fala_mantem_caminho_do_windows_e_texto_comum():
    from therion.voice.speech_phrasing import phrase_for_speech
    assert phrase_for_speech('Salvei em C:\\dados\\nota.md.') == 'Salvei em C:\\dados\\nota.md.'
    assert phrase_for_speech('São 2 notas sobre 10 - 5 = 5.') == 'São 2 notas sobre 10 - 5 = 5.'


# 3. O registro marcava como "IA/conversa" as respostas às perguntas locais (sem o modelo).
def test_rota_das_respostas_a_perguntas_locais(tmp_path, monkeypatch):
    from tests.test_gmail_explicit_queries import host
    from therion.core import voice_reminders
    monkeypatch.setattr(voice_reminders, '_shared', voice_reminders.ReminderStore(tmp_path / 'lembretes.json'))
    orch, _ = next(host.__wrapped__(tmp_path))
    orch.desktop_timers = True
    send = lambda text: orch.process_session_command(text, orch.session_id, orch.confirmation_id)
    send('Anota que amanhã eu preciso comprar pão')
    assert orch.last_route == 'memória'
    send('Lembrete no calendário')
    assert orch.last_route == 'lembrete'
    send('às 9')
    assert orch.last_route == 'lembrete'


def test_rota_da_pergunta_do_modo_de_jogo(case):
    from tests.test_agent_basic_questions import enable
    host, _, _, _ = case
    enable(host)
    send = lambda text: host.process_session_command(text, host.session_id, host.confirmation_id)
    send('do modo de jogo.')
    assert host.last_route == 'modo jogo'
    send('ligar')
    assert host.last_route == 'modo jogo'
    send('qual é a capital da França?')
    assert host.last_route is None
