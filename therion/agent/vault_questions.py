"""12/12 ao vivo: perguntas sobre o cofre respondiam "não há registros" sem buscar, listavam notas que só
tinham uma das palavras e perdiam o seguimento ("e de engenharia econômica").

Aqui a busca vem primeiro, sem o modelo. Sem nota com todas as palavras do assunto, "não achei".
Com nota, ela é lida e o modelo só redige a resposta (sem ferramentas, para caber no contexto).
"""
import json
import re
import unicodedata

from .contracts import AgentDecision, ToolCall

PLACE = r'(?:no (?:meu )?(?:cofre|segundo c[eé]rebro)|nas (?:minhas )?notas)'
ASK = r'(?:o )?que (?:é que )?(?:tem|h[aá]|existe|eu tenho|tenho|eu anotei|anotei|diz)'
QUESTIONS = (re.compile(rf'{ASK} {PLACE} sobre (.+)'),
             re.compile(rf'{ASK} sobre (.+?) {PLACE}'),
             re.compile(r'(?:tem|existe|h[aá]) (?:alguma )?nota (?:sobre|de|do|da) (.+)'))
FOLLOWUP = re.compile(r'e (?:(de|do|da|dos|das)|sobre) (.+)')
STOP = {'de', 'da', 'do', 'das', 'dos', 'a', 'o', 'as', 'os', 'e', 'em', 'no', 'na', 'nos', 'nas', 'um', 'uma',
        'sobre', 'para', 'pra', 'com', 'que', 'meu', 'minha', 'meus', 'minhas'}


def _fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold()) if unicodedata.category(c) != 'Mn')


def _clean(text):
    return ' '.join(text.casefold().split()).strip(' .!?"\'')


def _topic(text):
    return re.sub(r'^(?:a|o|as|os|um|uma)\s+', '', text.strip(' .!?"\'')) or None


def vault_question(command, previous=None):
    """Assunto da pergunta sobre o cofre; com `previous`, aceita também o seguimento "e de Y"."""
    text = re.sub(r'^(?:therion|terion|eterion)[, ]+', '', _clean(command))
    for pattern in QUESTIONS:
        found = pattern.fullmatch(text)
        if found:
            return _topic(found.group(1))
    found = FOLLOWUP.fullmatch(text) if previous else None
    if not found:
        return None
    head = re.match(r'(.+) (?:de|do|da|dos|das) ', previous)
    if found.group(1) and head:   # "prova de circuitos" + "e de engenharia" → "prova de engenharia"
        return head.group(1) + ' ' + found.group(1) + ' ' + _topic(found.group(2))
    return _topic(found.group(2))


def relevant(items, topic):
    """Só trechos com todas as palavras do assunto (no caminho ou no trecho)."""
    # shortcut: confere só caminho + trecho, não a nota inteira; se perder nota boa, ler o texto completo.
    words = [word for word in re.split(r'[^\w-]+', _fold(topic)) if len(word) > 1 and word not in STOP]
    found = [item for item in items
             if all(word in _fold(str(item.get('path', '')) + ' ' + str(item.get('snippet', ''))) for word in words)]
    # 13/12 18h17: "Testes pendentes" (que cita as perguntas) vinha antes da nota "DEC-002 - …" e era a lida.
    # Nota com o assunto no nome vai primeiro; o resto mantém a ordem da busca.
    name = lambda item: _fold(re.split(r'[\\/]', str(item.get('path', '')))[-1])
    return sorted(found, key=lambda item: -sum(word in name(item) for word in words))


ABSENCE = re.compile(r'\b(?:nao h[aá]|nao encontr\w*|nao foi encontrad\w*|nenhum\w*|nao exist\w*|nao (?:tem|possui|cont[eé]m))\b'
                     r'[^.?!\n]{0,80}\b(?:cofre|segundo cerebro)\b')


def vault_absence_claim(message, results):
    """"Não há … no cofre" sem nenhuma busca nas notas neste turno é invenção."""
    if any(call.name == 'search_notes' for call, _ in results):
        return False
    return ABSENCE.search(_fold(message)) is not None


class VaultQuestionProvider:
    def __init__(self, delegate, topic):
        self.delegate, self.topic = delegate, topic
        self.step = 'search'
        self.found = []
        self.usage = {}

    async def decide(self, messages, tools, budget, token, emit):
        token.check()
        observation = next((json.loads(row['content']) for row in reversed(messages) if row.get('role') == 'tool'), None)
        step, self.step = self.step, None
        if step == 'search':
            self.step = 'read'
            return AgentDecision('tools', calls=(ToolCall('search_notes', {'query': self.topic}),))
        if observation is None:
            return AgentDecision('final', 'Não recebi o resultado da busca. Não repeti a operação.')
        if step == 'read':
            if observation.get('status') != 'success':
                return AgentDecision('final', observation.get('message') or 'Não consegui buscar no cofre agora.')
            self.found = relevant(observation.get('data') or [], self.topic)
            if not self.found:
                return AgentDecision('final', f'Não achei nada sobre {self.topic} no cofre.')
            self.step = 'answer'
            return AgentDecision('tools', calls=(ToolCall('read_source', {'source_id': self.found[0]['id'], 'limit': 3000}),))
        notes = ', '.join(f"{item['path']} [{item['id']}]" for item in self.found[:5])
        if self.delegate is None:
            return AgentDecision('final', f'Achei sobre {self.topic}: {notes}.')
        # 13/12 ao vivo: com as chamadas anteriores no histórico e sem ferramentas, o modelo local escrevia
        # outra chamada como texto (<tool_call>…) e isso era falado. Ele recebe só a pergunta e a leitura.
        question = next((row['content'] for row in reversed(messages) if row.get('role') == 'user'), '')
        rows = [dict(messages[0]), {'role': 'user', 'content':
                f'{question}\n\nLeitura de {self.found[0]["id"]}:\n{json.dumps(observation, ensure_ascii=False)}'}]
        rows[0]['content'] += (f'\nO pedido é sobre o cofre. As notas com o assunto "{self.topic}" são: {notes}. '
            'A primeira foi lida abaixo. Responda em até 5 frases curtas só com o que a leitura e os trechos mostram, '
            'citando os IDs reais. Se não bastar, diga quais notas tratam do assunto. '
            'Não fale de offset, caracteres nem leitura parcial.')
        result = await self.delegate.decide(rows, [], budget, token, emit)
        self.usage = getattr(self.delegate, 'usage', {})
        # 13/12 17h25: nota real maior que a leitura → "não contém…" seria recusado pela trava de leitura
        # integral do runtime ("Não há leitura integral verificada…"). Melhor listar as notas achadas.
        from .reading import reading_required
        partial = (observation.get('data') or {}).get('partial') is not False
        if (result.kind != 'final' or '<tool_call>' in result.message
                or partial and reading_required(question, result.message)):
            return AgentDecision('final', f'Achei sobre {self.topic}: {notes}.')
        return result
