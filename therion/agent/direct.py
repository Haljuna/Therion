"""Pedido explícito de aplicativo: ferramenta governada, sem interpretação LLM."""
import json

from .contracts import AgentDecision, AgentError, ToolCall


class ExplicitAppProvider:
    """Escolhe a ponte existente; não executa, autoriza ou confirma operações.

    O host só seleciona este decisor após o reconhecedor de intenções aceitar
    o pedido humano. Schema, política, confirmação e verificação continuam no
    registro/runtime. A resposta final reproduz a observação do executor.
    """
    model_free = True

    def __init__(self, command):
        self.command = command
        self.called = False
        self.usage = {}

    async def decide(self, messages, tools, budget, token, emit):
        token.check()
        if not self.called:
            self.called = True
            return AgentDecision('tools', calls=(ToolCall('prepare_existing_action', {'command': self.command}),))
        for row in reversed(messages):
            if row.get('role') == 'tool':
                observation = json.loads(row['content'])
                message = observation.get('message')
                if isinstance(message, str) and message.strip():
                    return AgentDecision('final', message)
                break
        raise AgentError('Não recebi resultado operacional da abertura. Não repeti a ação.')


class ExplicitTaskStateProvider:
    """Concluir/reabrir tarefa salva sem o modelo decidir se ela existe.

    Lista a fonte real; só prepara quando há exatamente uma candidata. A prévia e a
    confirmação continuam com prepare_task_state e o runtime, como em qualquer escrita.
    """
    model_free = True  # não envia contexto a modelo; o orçamento de tokens não se aplica

    def __init__(self, state, hint):
        self.state = state
        self.hint = hint
        self.step = 0
        self.usage = {}

    @staticmethod
    def _key(text):
        from therion.context.language import control
        return control(text)

    async def decide(self, messages, tools, budget, token, emit):
        token.check()
        if self.step == 0:
            # As ferramentas de tarefas não começam anunciadas; o runtime exige carregá-las.
            self.step = 1
            return AgentDecision('tools', calls=(ToolCall('load_tools', {'names': ['list_inbox', 'prepare_task_state']}),))
        observation = next((json.loads(row['content']) for row in reversed(messages) if row.get('role') == 'tool'), None)
        if observation is None:
            raise AgentError('Não recebi a lista de tarefas. Não alterei nada.')
        if self.step == 1:
            if observation.get('status') != 'success':
                return AgentDecision('final', observation.get('message') or 'As ferramentas de tarefas não estão disponíveis. Não alterei nada.')
            self.step = 1.5
            source = 'pending' if self.state == 'completed' else 'completed'
            return AgentDecision('tools', calls=(ToolCall('list_inbox', {'state': source, 'limit': 10}),))
        if self.step == 2:
            return AgentDecision('final', observation.get('message') or 'Preparei a alteração da tarefa para confirmação.')
        if observation.get('status') != 'success':
            return AgentDecision('final', observation.get('message') or 'Não consegui consultar as tarefas salvas. Não alterei nada.')
        rows = (observation.get('data') or {}).get('tasks') or []
        if self.hint:
            wanted = self._key(self.hint)
            rows = [row for row in rows if wanted in self._key(row['title'])]
        label = 'pendente' if self.state == 'completed' else 'concluída'
        if not rows:
            extra = f' com "{self.hint}"' if self.hint else ''
            return AgentDecision('final', f'Não encontrei tarefa {label}{extra} nas tarefas salvas. Não alterei nada.')
        if len(rows) > 1:
            names = '; '.join(row['title'] for row in rows[:6])
            return AgentDecision('final', f'Há {len(rows)} tarefas {label}s: {names}. Qual delas? Diga o nome.')
        self.step = 2
        return AgentDecision('tools', calls=(ToolCall('prepare_task_state', {'id': rows[0]['id'], 'state': self.state}),))


class ExplicitSearchProvider:
    """Busca explícita publica trechos verificados sem rodadas de inferência."""
    model_free = True

    def __init__(self, query):
        self.query = query
        self.called = False
        self.usage = {}

    async def decide(self, messages, tools, budget, token, emit):
        token.check()
        if not self.called:
            self.called = True
            return AgentDecision('tools', calls=(ToolCall('search_notes', {'query': self.query}),))
        for row in reversed(messages):
            if row.get('role') != 'tool':
                continue
            observation = json.loads(row['content'])
            if observation.get('status') != 'success':
                return AgentDecision('final', observation.get('message') or 'Não consegui concluir a busca autorizada.')
            from .vault_questions import relevant
            matches = observation.get('data') or []
            if not matches:
                return AgentDecision('final', 'A busca retornou zero correspondências no escopo permitido. Isso não comprova ausência de informação nas notas.')
            # 12/12 ao vivo: "receita de bolo de cenoura" listou 4 aulas que só tinham "receita".
            matches = relevant(matches, self.query)
            if not matches:
                return AgentDecision('final', f'Não achei nada sobre {self.query} no cofre.')
            lines = [f"{index}. {item['path']} [{item['id']}]"
                     for index, item in enumerate(matches, 1)]
            return AgentDecision('final', 'Resultados da busca no Segundo Cérebro:\n\n' + '\n'.join(lines)
                                 + '\n\nQual nota você quer consultar? A busca selecionou caminhos e trechos; ainda falta ler a nota escolhida.')
        raise AgentError('Não recebi o resultado da busca. Não repeti a operação.')


class ExplicitTransferProvider:
    """'Transfere a música para <aparelho>': lista os aparelhos, escolhe pelo nome e transfere, sem o modelo."""
    model_free = True

    def __init__(self, tool, target):
        self.tool = tool
        self.prefix = tool[:-len('transfer_playback')]
        self.target = target
        self.step = 'devices'
        self.name = ''
        self.usage = {}

    async def decide(self, messages, tools, budget, token, emit):
        from therion.integrations.mcp_tools import pick_device
        token.check()
        observation = next((json.loads(row['content']) for row in reversed(messages) if row.get('role') == 'tool'), None)
        step, self.step = self.step, None
        if step == 'devices':
            self.step = 'pick'
            return AgentDecision('tools', calls=(ToolCall(self.prefix + 'list_devices', {}),))
        if observation is None:
            raise AgentError('Não recebi resultado do Spotify. Não repeti a ação.')
        if step == 'pick':
            if observation.get('status') != 'success':
                return AgentDecision('final', observation.get('message') or 'Não consegui listar os aparelhos do Spotify.')
            devices = [row for row in ExplicitMusicProvider._payload(observation.get('data')).get('devices') or []
                       if isinstance(row, dict) and row.get('id')]
            device = pick_device(devices, self.target)
            if device is None:
                names = ', '.join(row.get('name') or '?' for row in devices)
                return AgentDecision('final', f'Não achei {self.target} no Spotify. '
                                     + (f'Aparelhos abertos: {names}.' if names else 'Abra o Spotify no aparelho e repita.'))
            self.name = device.get('name') or self.target
            self.step = 'done'
            return AgentDecision('tools', calls=(ToolCall(self.tool, {'device_id': device['id'], 'play': True}),))
        if observation.get('status') != 'success':
            return AgentDecision('final', observation.get('message') or 'Não aconteceu.')
        return AgentDecision('final', f'Passei a música para {self.name}.')


class ExplicitMusicProvider:
    """Ordem simples de música (pausa, toca, toca <nome>, próxima, volume): ação direta, resposta de uma frase.

    "Toca <nome>" faz uma busca e toca o resultado. Sem aparelho ativo, um "tocar" tenta de novo
    no aparelho listado (de preferência o computador), uma vez.
    """
    model_free = True

    def __init__(self, tool, arguments):
        self.tool = tool
        self.prefix = tool[:-len('control_playback')]
        self.query = arguments.get('query')
        self.arguments = {key: value for key, value in arguments.items() if key != 'query'}
        self.step = 'search' if self.query else 'control'
        self.found = ''
        self.usage = {}

    @staticmethod
    def _payload(data):
        try:
            return json.loads(data['content'][0]['text'])
        except (KeyError, IndexError, TypeError, ValueError):
            return {}

    @staticmethod
    def _track(item):
        try:
            return item['name'] + ' de ' + item['artist']
        except (KeyError, TypeError):
            return ''

    async def decide(self, messages, tools, budget, token, emit):
        token.check()
        observation = next((json.loads(row['content']) for row in reversed(messages) if row.get('role') == 'tool'), None)
        step, self.step = self.step, None
        if step == 'search' and observation is None:
            self.step = 'found'
            return AgentDecision('tools', calls=(ToolCall(self.prefix + 'search_music', {'query': self.query, 'limit': 5}),))
        if step == 'control' and observation is None:
            self.step = 'done'
            return AgentDecision('tools', calls=(ToolCall(self.tool, self.arguments),))
        if observation is None:
            raise AgentError('Não recebi resultado do Spotify. Não repeti a ação.')
        if step == 'found':
            if observation.get('status') != 'success':
                return AgentDecision('final', observation.get('message') or 'Não consegui buscar no Spotify.')
            items = [item for item in self._payload(observation.get('data')).get('items') or [] if isinstance(item, dict) and item.get('id')]
            if not items:
                return AgentDecision('final', f'Não achei {self.query} no Spotify.')
            self.found = self._track(items[0])
            self.arguments = {'action': 'play', 'track_ids': [item['id'] for item in items]}
            self.step = 'done'
            return AgentDecision('tools', calls=(ToolCall(self.tool, self.arguments),))
        if step == 'load':
            self.step = 'devices'
            return AgentDecision('tools', calls=(ToolCall(self.prefix + 'list_devices', {}),))
        if step == 'devices':
            devices = [row for row in self._payload(observation.get('data')).get('devices') or [] if isinstance(row, dict) and row.get('id')]
            if observation.get('status') != 'success' or not devices:
                return AgentDecision('final', 'Não aconteceu: nenhum aparelho com o Spotify aberto. Abra o aplicativo e repita.')
            device = next((row for row in devices if row.get('type') == 'Computer'), devices[0])
            self.step = 'retried'
            return AgentDecision('tools', calls=(ToolCall(self.tool, dict(self.arguments, device_id=device['id'])),))
        if observation.get('status') != 'success':
            reason = (observation.get('data') or {}).get('reason') if isinstance(observation.get('data'), dict) else None
            if step == 'done' and reason == 'no_active_device' and self.arguments['action'] == 'play':
                self.step = 'load'
                return AgentDecision('tools', calls=(ToolCall('load_tools', {'names': [self.prefix + 'list_devices', self.tool]}),))
            return AgentDecision('final', observation.get('message') or 'Não aconteceu.')
        action = self.arguments['action']
        if action == 'pause':
            return AgentDecision('final', 'Pausei.')
        if action == 'volume':
            return AgentDecision('final', f"Volume em {self.arguments['volume_percent']}%.")
        # Depois de tocar o resultado da busca, o estado do Spotify pode ainda mostrar a faixa anterior.
        track = self.found or self._track(self._payload(observation.get('data')).get('track'))
        if track:
            return AgentDecision('final', 'Tocando ' + track + '.')
        return AgentDecision('final', {'play': 'Tocando.', 'next': 'Pulei para a próxima.', 'previous': 'Voltei para a anterior.'}[action])
