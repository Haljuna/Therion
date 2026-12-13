"""Publica as ferramentas MCP do cadastro revisado: leitura, ação livre (write) e ação com confirmação (confirm)."""
import json
import re

from therion.agent.contracts import Cancelled,ToolSpec,ToolResult
from therion.agent.execution import cooperative_call
from therion.agent.proposals import fingerprint
from .mcp import PRE_CALL,TOOL_FAILED,read_secrets,validate_registry,verify_pins
from .rpc import OwnedWorker


# O modelo pequeno não abre o catálogo: pedidos de clima e música já anunciam as ferramentas certas.
TOPICS=((re.compile(r'\b(?:chov\w*|chuv\w*|clima|temperatura|previsao do tempo|graus|umidade|vento|qualidade do ar)\b'),('weather','air_quality')),
    (re.compile(r'\b(?:musicas?|tocando|spotify|playlists?|pausa|pauza|proxima|volume|fila|faixas?|album|artista|dispositivos?)\b'),('playback','music','devices','playlist','queue')))
# 03/12 ao vivo: com as 10 ferramentas de música, o 4B consultava (ou inventava) em vez de agir.
# Ordem simples recebe só a ferramenta da ação; pergunta continua com o conjunto todo.
MUSIC_NOUN=r'(?:\s+(?:a\s+|o\s+)?(?:musica|som|spotify))?'
ORDER=re.compile(r'(?:continua|continue|retoma|retome|despausa|toca|play)\s+(?:a\s+|o\s+)?(?:musica|som|spotify)'
    r'|(?:pausa|pauza|pause|para)'+MUSIC_NOUN+r'|(?:proxima|pula|avanca)\b.*|(?:volta\s+(?:a\s+)?)?(?:musica\s+)?anterior'
    r'|volume\b.*')
# 12/12 ao vivo: com "para o Spotify" o 4B mandava play com faixa inventada. Ordem simples vira a ação, sem o modelo.
DIRECT=((re.compile(r'(?:pausa|pauza|pause|para)'+MUSIC_NOUN),'pause'),
    (re.compile(r'(?:continua|continue|retoma|retome|despausa|toca|play)\s+(?:a\s+|o\s+)?(?:musica|som|spotify)'),'play'),
    (re.compile(r'(?:proxima|pula|avanca)(?:\s+(?:a\s+|essa\s+)?(?:musica|faixa))?'),'next'),
    (re.compile(r'(?:volta\s+(?:a\s+)?)?(?:musica\s+)?anterior'),'previous'),
    (re.compile(r'volume\s+(?:em\s+|para\s+|no\s+)?(\d{1,3})(?:\s*%|\s+por\s*cento)?'),'volume'))


def music_order(command):
    """Argumentos de control_playback para ordem simples; None manda o pedido ao modelo."""
    from therion.context.language import control
    text=control(command).strip(' .!?')
    for pattern,action in DIRECT:
        found=pattern.fullmatch(text)
        if not found:continue
        if action!='volume':return {'action':action}
        if int(found.group(1))<=100:return {'action':'volume','volume_percent':int(found.group(1))}
    # 12/12 ao vivo: "Toca Coldplay" pelo modelo buscou 3 vezes e estourou o contexto. Uma busca e toca.
    found=PLAY_BY_NAME.fullmatch(text)
    if found and not NOT_A_NAME.search(found.group(1)):return {'action':'play','query':found.group(1)}
    return None


PLAY_BY_NAME=re.compile(r'(?:toca|toque|tocar|coloca|bota|poe)\s+(?:(?:a|as|uma)\s+)?(?:musicas?\s+(?:(?:do|da|de|dos|das)\s+)?)?(.+?)(?:\s+(?:no|pelo)\s+spotify)?')
NOT_A_NAME=re.compile(r'\b(?:fila|playlists?|proxima|anterior|volume)\b|^(?:a\s+|o\s+)?(?:musica|som|spotify)$')


REFUSALS={'no_active_device':'Não aconteceu: o Spotify não está ativo em nenhum aparelho. Abra o aplicativo, dê play uma vez e repita.',
    'playback_restricted':'Não aconteceu: o Spotify recusou essa ação agora (restrição da música ou do aparelho).',
    'premium_required':'Não aconteceu: essa ação precisa do Spotify Premium.'}


RELATIVE_VOLUME=re.compile(r'(?:aumenta|abaixa|diminui|sobe|baixa)\s+(?:o\s+)?(?:volume|som)\b.*')
# 13/12 ao vivo: o Whisper escreve "Transferar" e "Transfer"; o pedido escapava para o modelo, que inventou o resultado.
TRANSFER=re.compile(r'\b(?:transf\w*|passa|muda|joga)\b.*\b(?:para|pro|pra)\b')
# 12/12 ao vivo: "Transfere a música pro computador" pelo modelo virou "API indisponível". Aparelho por nome vai direto.
TRANSFER_TO=re.compile(r'(?:transf\w*|passa|muda|joga)\s+(?:(?:a|o)\s+)?(?:musica|som|spotify)\s+(?:para|pro|pra)\s+(?:(?:o|a)\s+)?(.+)')
DEVICE_KINDS={'computador':'Computer','pc':'Computer','notebook':'Computer','celular':'Smartphone','telefone':'Smartphone'}


def transfer_target(command):
    """Nome do aparelho em "transfere a música para X"; None para pedido vago ("outro aparelho")."""
    from therion.context.language import control
    found=TRANSFER_TO.fullmatch(control(command).strip(' .!?'))
    if not found or re.search(r'\boutro\b',found.group(1)):return None
    return found.group(1)


def pick_device(devices,target):
    from therion.context.language import control
    from difflib import SequenceMatcher
    kind=DEVICE_KINDS.get(target)
    if kind:return next((row for row in devices if row.get('type')==kind),None)
    # 13/12 ao vivo: o Whisper escreve "Eco Show de Marcos" para "Echo Show de Marcus". Palavra parecida vale.
    near=lambda a,b:a==b or SequenceMatcher(None,a,b).ratio()>=.75
    inside=lambda some,every:all(any(near(word,other) for other in every) for word in some)
    wanted=control(target).split()
    fits=[(abs(len(name)-len(wanted)),index) for index,row in enumerate(devices)
          for name in [control(row.get('name') or '').split()] if name and (inside(wanted,name) or inside(name,wanted))]
    return devices[min(fits)[1]] if fits else None


def mcp_topic_tools(command,names):
    from therion.context.language import control
    text=control(command).strip(' .!?');found=set()
    for pattern,keys in TOPICS:
        if pattern.search(text):found|={name for name in names if name.startswith('mcp_') and any(key in name.casefold() for key in keys)}
    if TRANSFER.search(text) and (found or re.search(r'\bdispositivo\b',text)):
        return {name for name in names if name.startswith('mcp_') and name.endswith(('_list_devices','_transfer_playback'))}
    if found and ORDER.fullmatch(text):
        return {name for name in found if name.endswith('_control_playback')} or found
    if found and RELATIVE_VOLUME.fullmatch(text):
        return {name for name in found if name.endswith(('_control_playback','_get_playback_state'))} or found
    return found


def register_mcp_tools(registry,host):
    if host._agent_config.get('mcp_enabled') is not True:return
    servers=validate_registry(host._agent_config.get('mcp_servers',[]))
    def register(server):
        digest=fingerprint(server)
        def allowed(args):
            if host._agent_config.get('mcp_enabled') is not True:return False
            return any(row.get('id')==server['id'] and fingerprint(row)==digest for row in host._agent_config.get('mcp_servers',[]))
        key='mcp:'+server['id'];worker=host._agent_workers.get(key)
        if worker is not None and worker.config!=server:worker.close();worker=None
        if worker is None:worker=OwnedWorker('mcp',server,max_response_chars=16000);host._agent_workers[key]=worker
        def tool(spec):
            def available():
                try:
                    verify_pins(server)
                    if 'secrets_file' in server:read_secrets(server['secrets_file'])
                except (OSError,ValueError):return False
                return True
            def verified(args,result):
                try:verify_pins(server)
                except (OSError,ValueError):return False
                return allowed(args)
            name='mcp_'+server['id']+'_'+spec['name']
            def evidence(data):
                return ({'id':'mcp:'+server['id']+':'+spec['name'],'source':'Servidor MCP cadastrado: '+server['id'],
                    'version':fingerprint(data),'registration':digest},)
            def failed(error):
                text=str(error)
                if text.startswith(PRE_CALL):
                    return ToolResult('unavailable',message=server['id']+' indisponível; nada foi feito. '+text[len(PRE_CALL):],side_effect_state='none')
                if text.startswith(TOOL_FAILED):
                    # O servidor respondeu que falhou (isError): falha clara, sem trava. Rede/prazo continuam incertos.
                    detail=text[len(TOOL_FAILED):].strip(': ')
                    reason=(re.findall(r'\[([a-z_]+)\]',detail) or [''])[-1]
                    if reason not in REFUSALS:   # 12/12 ao vivo: o erro vinha cru, em inglês e com URL
                        detail=re.sub(r'^Error executing tool \w+:\s*','',detail)
                        detail=' '.join(re.sub(r'\s*-?\s*https?://\S+|\s*\[[a-z_]+\]','',detail).split())[:160]
                    return ToolResult('failed',data={'reason':reason} if reason else None,issue_key=name,
                        message=REFUSALS.get(reason) or 'Não aconteceu no '+server['id']+(': '+detail if detail else '.'),side_effect_state='none')
                return ToolResult('uncertain',message='Não confirmei a ação no '+server['id']+'. Confira antes de repetir.',side_effect_state='uncertain')
            async def read(arguments,token):
                data=await cooperative_call(worker.call,'call',{'name':spec['name'],'arguments':arguments},token,token=token)
                token.check()
                if not allowed(arguments):return ToolResult('blocked',message='Cadastro MCP foi revogado durante a consulta.')
                return ToolResult('success',data=data,evidence=evidence(data))
            async def write(arguments,token):
                try:data=await cooperative_call(worker.call,'call',{'name':spec['name'],'arguments':arguments},token,token=token)
                except Cancelled:raise
                except Exception as error:return failed(error)
                # Sucesso depois de uma recusa da mesma ferramenta (ex.: repetir no PC) resolve a falha do turno.
                return ToolResult('success',data=data,evidence=evidence(data),side_effect_state='verified',resolves=(name,))
            async def confirm(arguments,token):
                def execute(frozen,cancel):
                    try:data=worker.call('call',{'name':spec['name'],'arguments':frozen},cancel)
                    except Cancelled:raise
                    except Exception as error:return failed(error)
                    return ToolResult('success',data=data,evidence=evidence(data),side_effect_state='verified')
                preview=(server['id']+': '+spec['name']+' com '+json.dumps(arguments,ensure_ascii=False))[:500]
                row=host._agent_proposals.prepare(name,arguments,preview,execute,lambda frozen,result,cancel:result.status=='success',
                    lambda frozen,cancel:allowed(frozen),token_aware=True,preparation_token=token)
                return ToolResult('awaiting_confirmation',data={'proposal_id':row.id},message='Preparei a prévia: '+preview[:300]+'\nRevise a ação no painel Capacidades.',side_effect_state='pending')
            handler,effect={'read':(read,'read'),'write':(write,'write'),'confirm':(confirm,'external')}[spec['effect']]
            registry.register(ToolSpec(name,(spec['description']+' '+server['hint']) if 'hint' in server else spec['description'],spec['inputSchema'],handler,effect=effect,authorize=allowed,
                verify=verified,available=available))
        for spec in server['tools']:tool(spec)
    for server in servers:register(server)
