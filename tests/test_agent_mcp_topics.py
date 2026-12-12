"""Pedidos de clima e música anunciam as ferramentas MCP ao modelo pequeno."""
import pytest
from therion.integrations.mcp_tools import mcp_topic_tools

NAMES={'mcp_clima_get_current_weather','mcp_clima_get_weather_byDateTimeRange','mcp_clima_get_air_quality',
    'mcp_spotify_get_playback_state','mcp_spotify_search_music','mcp_spotify_list_devices','mcp_spotify_list_playlists',
    'mcp_spotify_get_queue','mcp_spotify_control_playback','mcp_spotify_add_to_queue','mcp_spotify_transfer_playback',
    'mcp_spotify_create_playlist','mcp_spotify_add_tracks_to_playlist','search_notes','calendar_day'}
WEATHER={n for n in NAMES if n.startswith('mcp_clima')}
MUSIC={n for n in NAMES if n.startswith('mcp_spotify')}


@pytest.mark.parametrize('phrase',['Vai chover hoje?','Vai chover?','Como está o clima em São João del-Rei?','Qual a temperatura agora?'])
def test_weather_phrases_bring_weather_tools(phrase):
    assert mcp_topic_tools(phrase,NAMES)==WEATHER


@pytest.mark.parametrize('phrase',['O que está tocando?','Quais aparelhos do Spotify estão disponíveis?',
    'Cria uma playlist chamada teste','Coloca Coldplay na fila','Qual a próxima música?','Lista os dispositivos disponíveis na rede'])
def test_music_phrases_bring_music_tools(phrase):
    assert mcp_topic_tools(phrase,NAMES)==MUSIC


# 03/12 ao vivo: com as 10 ferramentas, "continua a música" e "próxima música" viraram consulta (ou invenção).
# Ordem de tocar/pausar/pular só recebe control_playback.
@pytest.mark.parametrize('phrase',['Pauza a música','Continua a música.','Próxima música','Volume 30','Pausa',
    'Pula a música','Música anterior','Volta a música anterior','Toca a música','Despausa a música','Retoma a música'])
def test_playback_orders_bring_only_control(phrase):
    assert mcp_topic_tools(phrase,NAMES)=={'mcp_spotify_control_playback'}


@pytest.mark.parametrize('phrase',['Aumenta o volume','Abaixa o volume da música'])
def test_relative_volume_also_reads_current_state(phrase):
    assert mcp_topic_tools(phrase,NAMES)=={'mcp_spotify_control_playback','mcp_spotify_get_playback_state'}


@pytest.mark.parametrize('phrase',['Transfere para outro dispositivo','Passa a música para o Echo Show','Muda o Spotify para o PC'])
def test_transfer_brings_devices_and_transfer(phrase):
    assert mcp_topic_tools(phrase,NAMES)=={'mcp_spotify_list_devices','mcp_spotify_transfer_playback'}


@pytest.mark.parametrize('phrase',['Que horas são?','Abre o Discord','Quanto tempo falta para a prova?','Lista meus e-mails'])
def test_other_phrases_bring_nothing(phrase):
    assert mcp_topic_tools(phrase,NAMES)==set()


@pytest.fixture
def host(tmp_path,monkeypatch):
    from therion.agent.contracts import ToolSpec,ToolResult
    from therion.agent.registry import object_schema
    from therion.core.ai_core import AICore
    from therion.core.ai_provider_ollama import OllamaProvider
    from therion.core.orchestrator import Orchestrator
    servers=[{'id':'clima','tools':[{'name':'get_current_weather'}]},
             {'id':'spotify','tools':[{'name':'control_playback'},{'name':'create_playlist'}]}]
    called=[];failing=[]
    playing={'content':[{'type':'text','text':'{"is_playing": true, "track": {"name": "Fumaça do ice", "artist": "Mc Menor Rf"}, "device": "MARCUS"}'}]}
    def fake_register(registry,host):
        for row in servers:
            for tool in row['tools']:
                name='mcp_'+row['id']+'_'+tool['name']
                async def handler(arguments,token,name=name):
                    called.append((name,arguments))
                    if failing:return ToolResult('failed',message='Não aconteceu no spotify: Playback is restricted',side_effect_state='none')
                    return ToolResult('success',data=playing,side_effect_state='verified')
                schema=({'type':'object','properties':{'action':{'type':'string'},'volume_percent':{'type':'integer'}},'required':['action'],'additionalProperties':False}
                    if tool['name']=='control_playback' else object_schema())
                registry.register(ToolSpec(name,'fixture',schema,handler,effect='write' if tool['name']=='control_playback' else 'read',authorize=lambda args:True,verify=lambda args,result:True))
    monkeypatch.setattr('therion.integrations.mcp_tools.register_mcp_tools',fake_register)
    seen=[]
    async def decide(self,rows,schemas,budget,*args,**kwargs):
        from therion.agent import AgentDecision
        seen.append({row['function']['name'] if 'function' in row else row['name'] for row in schemas})
        return AgentDecision('final','ok')
    monkeypatch.setattr('therion.agent.ollama.OllamaAgentProvider.decide',decide)
    instance=Orchestrator(simulate=True,vault_root=str(tmp_path/'vault'),log_dir=str(tmp_path/'logs'),
        ai_core=AICore(OllamaProvider(),[]),agent_config={'enabled':True,'mcp_enabled':True,'mcp_servers':servers},agent_state_root=tmp_path/'agent')
    instance._agent_config.update(mcp_enabled=True,mcp_servers=servers)  # cadastro fictício não passa na validação real
    instance._fixture_called=called;instance._fixture_failing=failing
    yield instance,seen
    instance.close()


@pytest.mark.parametrize('phrase,tool',[('Vai chover hoje?','mcp_clima_get_current_weather'),
    ('Toca Coldplay no Spotify','mcp_spotify_control_playback'),('Cria uma playlist chamada teste','mcp_spotify_create_playlist')])
def test_model_receives_mcp_tool_for_topic(host,phrase,tool):
    instance,seen=host
    instance.process_command(phrase)
    assert seen and tool in seen[0]


def test_topic_answer_without_calling_the_service_is_not_accepted(host):
    """03/12 ao vivo: "Próxima música" respondeu uma fila inventada sem chamar o Spotify."""
    instance,seen=host
    result=instance.process_command('Quais aparelhos do Spotify estão disponíveis?')   # "Próxima música" agora vai direto
    assert len(seen)==2   # uma correção pedindo a ferramenta
    assert result.status!='success' and 'spotify' in result.message.casefold() and 'ok' not in result.message


@pytest.mark.parametrize('phrase',['Marca na agenda a próxima consulta amanhã às 10h','Cria um evento pausa para o café amanhã às 15h'])
def test_calendar_with_music_word_stays_calendar(host,phrase):
    """12/12: "próxima", "pausa", "álbum" e "volume" derrubavam o pedido de agenda quando o MCP estava ligado."""
    instance,seen=host
    instance.process_command(phrase)
    assert seen==[]   # foi pela agenda, não pelo modelo com ferramentas de música


def test_playlist_is_not_a_calendar_event(host):
    instance,seen=host
    instance.process_command('Cria uma playlist chamada treino amanhã')
    assert seen and 'mcp_spotify_create_playlist' in seen[0]


# 12/12 ao vivo: "Para o Spotify" virou play com faixa inventada (400 Invalid track uri). Ordem simples não passa pelo modelo.
@pytest.mark.parametrize('phrase,arguments,reply',[
    ('Para o Spotify',{'action':'pause'},'Pausei.'),
    ('Pausa a música',{'action':'pause'},'Pausei.'),
    ('Pauza',{'action':'pause'},'Pausei.'),
    ('Continua a música',{'action':'play'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Retoma o Spotify',{'action':'play'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Despausa a música',{'action':'play'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Toca a música',{'action':'play'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Próxima música',{'action':'next'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Pula a música',{'action':'next'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Música anterior',{'action':'previous'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Volta a música anterior',{'action':'previous'},'Tocando Fumaça do ice de Mc Menor Rf.'),
    ('Volume 30',{'action':'volume','volume_percent':30},'Volume em 30%.'),
])
def test_simple_music_order_goes_straight_to_the_action(host,phrase,arguments,reply):
    instance,seen=host
    result=instance.process_command(phrase)
    assert seen==[]   # o modelo não foi chamado
    assert instance._fixture_called==[('mcp_spotify_control_playback',arguments)]
    assert result.message.split('\n\nFontes consultadas:',1)[0]==reply


@pytest.mark.parametrize('phrase',['Toca Coldplay no Spotify','Volume 300','Aumenta o volume'])
def test_music_request_with_details_still_goes_to_the_model(host,phrase):
    instance,seen=host
    instance.process_command(phrase)
    assert seen


def test_music_order_refused_by_server_says_why(host):
    instance,seen=host
    instance._fixture_failing.append(True)
    result=instance.process_command('Para o Spotify')
    assert result.message=='Não aconteceu no spotify: Playback is restricted'


def test_model_music_reply_keeps_only_first_paragraph(host,monkeypatch):
    """12/12 ao vivo: "Toca X" vinha com "Detalhes da faixa" e o rodapé de fontes copiado pelo modelo."""
    from therion.agent import AgentDecision
    from therion.agent.contracts import ToolCall
    instance,seen=host
    steps=iter([AgentDecision('tools',calls=(ToolCall('mcp_spotify_control_playback',{'action':'play'}),)),
        AgentDecision('final','Tocando Coldplay.\n\nDetalhes da faixa:\n- Álbum: X\n\nFonte consultada:\nmcp:spotify:control_playback')])
    async def decide(self,*args,**kwargs):return next(steps)
    monkeypatch.setattr('therion.agent.ollama.OllamaAgentProvider.decide',decide)
    result=instance.process_command('Toca Coldplay no Spotify')
    assert result.message.split('\n\nFontes consultadas:',1)[0]=='Tocando Coldplay.'
    assert 'Fonte consultada' not in result.message
