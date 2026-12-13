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
