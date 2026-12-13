"""12/12: 'Não' depois de uma oferta do agente ('Deseja seguir com isso?') é recusa local, sem o modelo."""
import pytest
from therion.agent.contracts import AgentDecision
from tests.test_gmail_explicit_queries import host


def test_no_after_agent_offer_is_polite_without_model(host):
    orch,_=host
    calls=[]

    class OfferProvider:
        async def decide(self,rows,schemas,budget,*args):
            calls.append(rows)
            return AgentDecision('final','A nota pede confirmação. Posso ler a versão integral. Deseja seguir com isso?')

    orch._agent_provider=OfferProvider()
    orch.process_command('Que horas são?')   # resposta local antes: o quadro de conversa fica "atualizado"
    orch.process_command('O que a nota diz sobre ação arriscada?')
    assert len(calls)==1
    result=orch.process_command('Não')
    assert (result.status,result.message)==('success','Tudo bem.')
    assert len(calls)==1


def test_explicit_memory_phrase_keeps_the_date():
    from therion.memory.commands import memory_request
    assert memory_request('Guarde na memória: amanhã eu preciso comprar pão') == {'operation':'add','text':'amanhã eu preciso comprar pão'}


@pytest.mark.parametrize('answer,expected', [
    ('Um lembrete no calendário', 'quando eu te lembro'),
    ('na memória.', 'conteúdo: amanhã eu preciso comprar pão'),
])
def test_answer_to_memory_or_calendar_question_uses_the_pending_note(host,answer,expected,tmp_path,monkeypatch):
    from therion.core import voice_reminders
    monkeypatch.setattr(voice_reminders,'_shared',voice_reminders.ReminderStore(tmp_path/'lembretes.json'))
    orch,_=host
    orch.desktop_timers=True
    result=orch.process_command('Anota que amanhã eu preciso comprar pão')
    assert result.status=='clarification' and 'calendário' in result.message
    result=orch.process_command(answer)
    assert expected in result.message.lower(),result.message
    assert orch._memory_kind_offer is None
