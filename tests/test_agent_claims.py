from therion.agent.claims import unsupported_claim
from therion.agent.contracts import ToolCall,ToolResult
from tests.test_personal_context_flow import case
import pytest


def proof(operation):
    return [(ToolCall('prepare',{}),ToolResult('success',side_effect_state='verified',evidence=({'id':'receipt:fixture','operation':operation},)))]


def test_negation_of_one_effect_does_not_hide_another_claim():
    assert unsupported_claim('Não salvei, mas enviei a mensagem.',[])
    assert not unsupported_claim('Não enviei a mensagem.',[])


def test_verified_draft_does_not_prove_delivery_or_archival():
    assert unsupported_claim('Enviei a mensagem.',proof('gmail.save_draft'))
    assert unsupported_claim('Arquivei a mensagem.',proof('gmail.save_draft'))
    assert not unsupported_claim('Salvei o rascunho.',proof('gmail.save_draft'))
    assert not unsupported_claim('Enviei a mensagem.',proof('gmail.send_draft'))


def test_passive_opening_and_closing_require_matching_receipts():
    for message in ('O Obsidian foi aberto conforme solicitado.','O Obsidian foi fechado conforme solicitado.','Fechei o Obsidian.'):
        assert unsupported_claim(message,[])
        assert unsupported_claim(message,proof('gmail.save_draft'))
    assert not unsupported_claim('Não foi fechado.',[])
    assert not unsupported_claim('O Obsidian foi aberto.',proof('apps.open'))
    assert not unsupported_claim('O Obsidian foi fechado.',proof('apps.close'))


@pytest.mark.parametrize('message',['O Obsidian foi fechado conforme solicitado.','O Obsidian foi aberto conforme solicitado.'])
def test_legacy_chat_cannot_publish_passive_effect_without_receipt(case,message):
    from therion.core.ai_provider import AIResponse
    host,provider,_,_=case
    provider.generate.return_value=AIResponse(type='chat',message=message)
    result=host.process_command('Me conta uma novidade')
    assert result.status=='clarification',result.message
    assert 'Não há execução verificada' in result.message
    assert 'foi aberto' not in result.message and 'foi fechado' not in result.message


def test_passive_effect_claim_without_any_tool_is_unsupported():
    # 16/11: fala mal transcrita e o modelo "confirmou" efeitos que nunca existiram.
    assert unsupported_claim('Entendido, senhor. O passeio foi registrado e o crédito foi aplicado conforme informado.',[])
    assert unsupported_claim('Entendido, senhor. A tarefa foi encerrada. Até logo.',[])
    assert unsupported_claim('Os lembretes foram cancelados.',[])
    assert not unsupported_claim('Nada foi registrado nem alterado.',[])
    assert not unsupported_claim('A tarefa não foi encerrada.',[])


def test_state_claim_with_esta_without_any_tool_is_unsupported():
    # 24/11: murmúrio virou "Tarefa, ..." e o modelo disse que a tarefa "já está registrada" sem ferramenta.
    assert unsupported_claim('A tarefa "Comprar pão" já está registrada na lista desta sessão.',[])
    assert unsupported_claim('Os lembretes estão agendados.',[])
    assert not unsupported_claim('Nada está registrado ainda.',[])
    assert not unsupported_claim('A tarefa não está registrada.',[])


def test_passive_wording_after_a_successful_read_is_not_blocked():
    # Relatar o que uma leitura mostrou ("foi concluída ontem") não é anunciar efeito.
    from therion.agent.contracts import ToolCall,ToolResult
    read=[(ToolCall('list_inbox',{}),ToolResult('success',data={'tasks':[]}))]
    assert not unsupported_claim('A tarefa foi concluída ontem.',read)
