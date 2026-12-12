"""Ferramentas MCP de ação livre (write) e com confirmação (confirm)."""
import asyncio
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from therion.agent.contracts import CancellationToken, ToolCall
from therion.agent.proposals import ActionProposals
from therion.agent.registry import ToolRegistry
from therion.agent.store import SessionStore
from therion.integrations.mcp_tools import register_mcp_tools


@pytest.fixture
def setup(tmp_path):
    counter=tmp_path/'calls.txt'
    server=tmp_path/'fixture_mcp.py'
    server.write_text(f'''import json,sys
schema={{'type':'object','properties':{{'action':{{'type':'string','maxLength':20}}}},'required':['action'],'additionalProperties':False}}
for line in sys.stdin:
 row=json.loads(line)
 if 'id' not in row:continue
 method=row['method']
 if method=='initialize':result={{'protocolVersion':'2025-06-18','capabilities':{{'tools':{{}}}},'serverInfo':{{'name':'fixture','version':'1'}}}}
 elif method=='tools/list':result={{'tools':[{{'name':'act','inputSchema':schema}}]}}
 elif method=='tools/call':
  open({str(counter)!r},'a').write('x')
  action=row['params']['arguments']['action']
  if action=='morre':sys.exit()
  text={{'semaparelho':'Error executing tool act: No active Spotify device found (spotify reason: NO_ACTIVE_DEVICE) [no_active_device]',
   'sumiu':'Error executing tool act: Spotify API error: http status: 404, code: -1 - https://api.spotify.com/v1/me/player/pause:\\n Not found., reason: None [unknown_error]'}}.get(action,'feito '+action)
  result={{'content':[{{'type':'text','text':text}}],'isError':action in ('falha','semaparelho','sumiu')}}
 print(json.dumps({{'jsonrpc':'2.0','id':row['id'],'result':result}}),flush=True)
''',encoding='utf-8')
    def build(effect):
        row={'id':'demo','command':sys.executable,'args':[str(server)],
            'pinned_files':{name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in (sys.executable,str(server))},
            'tools':[{'name':'act','description':'Ação fictícia','effect':effect,
                'inputSchema':{'type':'object','properties':{'action':{'type':'string','maxLength':20}},'required':['action'],'additionalProperties':False}}]}
        proposals=ActionProposals(SessionStore(tmp_path/'state.sqlite3'),lambda:'fixture')
        host=SimpleNamespace(_agent_config={'mcp_enabled':True,'mcp_servers':[row]},_agent_workers={},_agent_proposals=proposals)
        registry=ToolRegistry();register_mcp_tools(registry,host)
        return host,registry,proposals
    hosts=[]
    def make(effect):
        built=build(effect);hosts.append(built[0]);return built
    yield make,lambda:len(counter.read_text()) if counter.exists() else 0
    for host in hosts:
        for worker in host._agent_workers.values():worker.close()


def run(registry,action):
    async def go():
        spec,blocked=registry.prepare(ToolCall('mcp_demo_act',{'action':action}));assert blocked is None
        return spec,await spec.handler({'action':action},CancellationToken())
    return asyncio.run(go())


def test_write_tool_runs_once(setup):
    make,calls=setup;_,registry,_=make('write')
    spec,result=run(registry,'pausa')
    assert spec.effect=='write' and result.status=='success' and result.side_effect_state=='verified'
    assert calls()==1


def test_write_failure_reported_by_server_is_failed(setup):
    """12/12 ao vivo: o Spotify respondeu isError (400 Invalid track uri) e a trava de incerteza bloqueou as tentativas seguintes."""
    make,calls=setup;_,registry,_=make('write')
    _,result=run(registry,'falha')
    assert result.status=='failed' and result.side_effect_state=='none'
    assert 'Não aconteceu' in result.message
    assert 'feito falha' in result.message   # o motivo do servidor (ex.: sem aparelho ativo) chega ao usuário
    assert calls()==1


def test_write_without_answer_stays_uncertain(setup):
    make,calls=setup;_,registry,_=make('write')
    _,result=run(registry,'morre')
    assert result.status=='uncertain' and result.side_effect_state=='uncertain'
    assert calls()==1


def test_server_failure_does_not_lock_next_attempt(setup,tmp_path):
    from therion.agent.store import SessionStore
    make,calls=setup;_,registry,_=make('write')
    store=SessionStore(tmp_path/'receipts.sqlite3')
    call=ToolCall('mcp_demo_act',{'action':'falha'})
    _,result=run(registry,'falha')
    store.begin(call,'s','t','write');store.finish(call.id,result.status)
    store.begin(ToolCall('mcp_demo_act',{'action':'falha'}),'s','t2','write')   # não levanta "Operação anterior incerta"


def test_confirm_does_not_call_before_approval(setup):
    make,calls=setup;_,registry,proposals=make('confirm')
    spec,result=run(registry,'criar')
    assert spec.effect=='external' and result.status=='awaiting_confirmation' and result.data['proposal_id']
    preview=proposals.list()[0].preview
    assert 'demo' in preview and 'act' in preview
    assert calls()==0


def test_confirm_runs_after_approval(setup):
    make,calls=setup;_,registry,proposals=make('confirm')
    run(registry,'criar');row=proposals.list()[0]
    assert proposals.approve_visual(row.id,row.digest,CancellationToken()).status=='success'
    assert calls()==1


def test_confirm_discarded_never_calls(setup):
    make,calls=setup;_,registry,proposals=make('confirm')
    run(registry,'criar');row=proposals.list()[0]
    proposals.discard(row.id)
    assert proposals.approve_visual(row.id,row.digest,CancellationToken()).status=='blocked'
    assert calls()==0


def test_confirm_blocked_if_registration_changed(setup):
    make,calls=setup;host,registry,proposals=make('confirm')
    run(registry,'criar');row=proposals.list()[0]
    host._agent_config['mcp_servers'][0]['tools'][0]['description']='Outra'
    assert proposals.approve_visual(row.id,row.digest,CancellationToken()).status=='blocked'
    assert calls()==0


@pytest.mark.parametrize('effect',['write','confirm'])
def test_failure_before_call_is_unavailable(setup,effect):
    make,calls=setup;host,registry,proposals=make(effect)
    row=host._agent_config['mcp_servers'][0]
    missing=str(Path(Path(row['args'][0]).anchor)/'nao-existe-therion'/'s.json')
    host._agent_config['mcp_servers'][0]=dict(row,secrets_file=missing)
    registry=ToolRegistry();register_mcp_tools(registry,host)
    spec,blocked=registry.prepare(ToolCall('mcp_demo_act',{'action':'pausa'}))
    assert blocked is not None  # ferramenta some antes de o modelo escolher
    result=asyncio.run(spec.handler({'action':'pausa'},CancellationToken()))
    if effect=='confirm':
        row=proposals.list()[0];result=proposals.approve_visual(row.id,row.digest,CancellationToken())
    assert result.status=='unavailable' and result.side_effect_state=='none'
    assert 'segredos' in result.message
    assert calls()==0


def test_known_spotify_refusal_is_said_in_portuguese(setup):
    """12/12 ao vivo: "No active Spotify device found ... [no_active_device]" aparecia cru, em inglês."""
    make,calls=setup;_,registry,_=make('write')
    _,result=run(registry,'semaparelho')
    assert result.status=='failed' and result.data=={'reason':'no_active_device'}
    assert result.message=='Não aconteceu: o Spotify não está ativo em nenhum aparelho. Abra o aplicativo, dê play uma vez e repita.'


def test_unknown_refusal_is_short_and_without_url(setup):
    make,calls=setup;_,registry,_=make('write')
    _,result=run(registry,'sumiu')
    assert result.message.startswith('Não aconteceu no demo: ')
    assert 'https' not in result.message and 'Error executing tool' not in result.message and len(result.message)<220


def test_later_success_of_same_tool_resolves_the_failure(setup):
    make,calls=setup;_,registry,_=make('write')
    _,failed=run(registry,'falha');_,ok=run(registry,'pausa')
    assert failed.issue_key and failed.issue_key in ok.resolves
