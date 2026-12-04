import hashlib
import json
from pathlib import Path
import sys

import pytest

from therion.agent.contracts import CancellationToken
from therion.integrations.mcp import validate_registry
from therion.integrations.rpc import OwnedWorker


@pytest.fixture
def registration(tmp_path):
    server=tmp_path/'fixture_mcp.py'
    server.write_text('''import json,sys
schema={'type':'object','properties':{'query':{'type':'string','maxLength':100}},'required':['query'],'additionalProperties':False}
for line in sys.stdin:
 row=json.loads(line)
 if 'id' not in row:continue
 method=row['method']
 if method=='initialize':result={'protocolVersion':'2025-06-18','capabilities':{'tools':{}},'serverInfo':{'name':'fixture','version':'1'}}
 elif method=='tools/list':result={'tools':[{'name':'lookup','inputSchema':schema}]}
 elif method=='tools/call':result={'content':[{'type':'text','text':'PONTE-42 '+row['params']['arguments']['query']}]}
 else:raise ValueError('unexpected')
 print(json.dumps({'jsonrpc':'2.0','id':row['id'],'result':result}),flush=True)
''',encoding='utf-8')
    return {'id':'fixture','command':sys.executable,'args':[str(server)],
        'pinned_files':{name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in (sys.executable,str(server))},
        'tools':[{'name':'lookup','description':'Consulta fictícia de leitura','effect':'read',
            'inputSchema':{'type':'object','properties':{'query':{'type':'string','maxLength':100}},'required':['query'],'additionalProperties':False}}]}


def test_mcp_stdio_owned_worker_read_schema_and_file_revalidation(registration):
    worker=OwnedWorker('mcp',registration);token=CancellationToken()
    try:
        result=worker.call('call',{'name':'lookup','arguments':{'query':'Aurora'}},token)
        assert result['content'][0]['text']=='PONTE-42 Aurora'
        with pytest.raises(ValueError,match='cadastro'):worker.call('call',{'name':'send','arguments':{}},token)
        with pytest.raises(ValueError,match='limite'):worker.call('call',{'name':'lookup','arguments':{'query':'x'*101}},token)
        Path(registration['args'][0]).write_text('alterado',encoding='utf-8')
        with pytest.raises(ValueError,match='mudou'):worker.call('call',{'name':'lookup','arguments':{'query':'Aurora'}},token)
    finally:worker.close()
    assert worker.process is None


def test_mcp_schema_change_is_not_trusted(registration):
    registration['tools'][0]['inputSchema']['properties']['query']['maxLength']=99
    worker=OwnedWorker('mcp',registration)
    try:
        with pytest.raises(ValueError,match='Schema'):worker.call('call',{'name':'lookup','arguments':{'query':'Aurora'}},CancellationToken())
    finally:worker.close()


@pytest.mark.parametrize('mutation',[lambda row:row.update(command='cmd.exe'),
    lambda row:row['tools'][0].update(effect='external'),
    lambda row:row.update(args=['-c','print(1)']),
    lambda row:row['tools'][0]['inputSchema'].update(oneOf=[]),
    lambda row:row['tools'][0]['inputSchema'].update(required=[{}])])
def test_mcp_registration_rejects_unsupported_execution_and_schema(registration,mutation):
    mutation(registration)
    with pytest.raises(ValueError):validate_registry([registration])


@pytest.mark.parametrize('effect',['read','write','confirm'])
def test_effect_levels_accepted(registration,effect):
    registration['tools'][0]['effect']=effect
    assert validate_registry([registration])[0]['tools'][0]['effect']==effect


FASTMCP_SCHEMA={'type':'object','title':'x','properties':{'v':{'title':'V','default':None,
    'anyOf':[{'type':'integer','minimum':0,'maximum':100},{'type':'null'}]}},'required':[]}


def test_fastmcp_schema_keys_accepted(registration):
    registration['tools'][0]['inputSchema']=FASTMCP_SCHEMA
    validate_registry([registration])


@pytest.mark.parametrize('size',[0,5])
def test_anyof_limits(registration,size):
    registration['tools'][0]['inputSchema']={'type':'object','properties':{'v':{'anyOf':[{'type':'null'}]*size}}}
    with pytest.raises(ValueError):validate_registry([registration])


def test_validate_anyof_arguments():
    from therion.agent.contracts import AgentError
    from therion.agent.registry import validate
    validate({'v':None},FASTMCP_SCHEMA);validate({'v':50},FASTMCP_SCHEMA)
    with pytest.raises(AgentError):validate({'v':'a'},FASTMCP_SCHEMA)


def test_secrets_file_rules(registration,tmp_path):
    repo=Path(__file__).resolve().parents[1]
    for bad in ['segredos.json',str(tmp_path/'s.txt'),str(repo/'s.json')]:
        registration['secrets_file']=bad
        with pytest.raises(ValueError):validate_registry([registration])
    outside=str(Path(repo.anchor)/'fora-do-repo'/'s.json')  # tmp_path fica dentro do repo
    registration['secrets_file']=outside
    assert validate_registry([registration])[0]['secrets_file']==outside


@pytest.fixture
def env_session(registration,tmp_path,monkeypatch):
    import therion.integrations.mcp as mcp
    monkeypatch.setattr(mcp,'REPO',Path(tmp_path.anchor)/'repo-ficticio')  # tmp_path fica dentro do repo
    server=Path(registration['args'][0])
    server.write_text(server.read_text(encoding='utf-8').replace(
        "result={'content':[{'type':'text','text':'PONTE-42 '+row['params']['arguments']['query']}]}",
        "import os;q=row['params']['arguments']['query'];text=os.environ.get('DEMO_TOKEN','-') if q=='env' else 'x'*int(q);"
        "result={'content':[{'type':'text','text':text}],'structuredContent':{'ok':True}}"),encoding='utf-8')
    registration['pinned_files'][str(server)]=hashlib.sha256(server.read_bytes()).hexdigest()
    registration['tools'][0]['inputSchema']['properties']['query']['maxLength']=100
    secrets=tmp_path/'segredos.json';registration['secrets_file']=str(secrets)
    sessions=[]
    def make(content):
        if content is not None:secrets.write_text(json.dumps(content),encoding='utf-8')
        session=mcp.MCPSession(registration);sessions.append(session);return session
    yield make
    for session in sessions:session.close()


def call(session,query):
    return session.dispatch('call',{'name':'lookup','arguments':{'query':query}})


def test_secret_reaches_server(env_session):
    result=call(env_session({'DEMO_TOKEN':'abc123'}),'env')
    assert result['content'][0]['text']=='abc123'
    assert 'structuredContent' not in result  # só o texto segue para o modelo


def test_missing_secret_file_message(env_session):
    with pytest.raises(ValueError,match='segredos') as error:call(env_session(None),'env')
    assert 'abc123' not in str(error.value)


@pytest.mark.parametrize('content',[{'DEMO_TOKEN':5},{'demo':'abc123'},['abc123']])
def test_secret_not_in_errors(env_session,content):
    with pytest.raises(ValueError,match='segredos') as error:call(env_session(content),'env')
    assert 'abc123' not in str(error.value)


def test_response_limit_16000(env_session):
    session=env_session({'DEMO_TOKEN':'abc123'})
    assert len(call(session,'12000')['content'][0]['text'])==12000
    with pytest.raises(ValueError,match='grande demais'):call(session,'17000')


def test_mcp_review_lists_levels(registration):
    from therion.integrations.mcp import review_text
    base=registration['tools'][0]
    registration['tools']=[dict(base,name='ler',effect='read'),dict(base,name='tocar',effect='write'),dict(base,name='criar',effect='confirm')]
    text=review_text([registration])
    assert 'fixture · ler — leitura' in text and 'fixture · tocar — ação livre' in text and 'fixture · criar — com confirmação' in text


def test_content_limit_leaves_margin_for_worker(env_session):
    with pytest.raises(ValueError,match='grande demais'):call(env_session({'DEMO_TOKEN':'a'}),'15500')


@pytest.mark.parametrize('hint,ok',[('Cidade padrão: São João del-Rei, MG.',True),('',False),('x'*301,False),(5,False)])
def test_hint_rules(registration,hint,ok):
    registration['hint']=hint
    if ok:assert validate_registry([registration])[0]['hint']==hint
    else:
        with pytest.raises(ValueError):validate_registry([registration])


def test_hint_reaches_model_description(registration):
    from types import SimpleNamespace
    from therion.integrations.mcp_tools import register_mcp_tools
    registration['hint']='Cidade padrão: São João del-Rei, MG.'
    specs=[]
    registry=SimpleNamespace(register=specs.append)
    host=SimpleNamespace(_agent_config={'mcp_enabled':True,'mcp_servers':[registration]},_agent_workers={})
    try:
        register_mcp_tools(registry,host)
        assert specs and all(spec.description.endswith('Cidade padrão: São João del-Rei, MG.') for spec in specs)
    finally:
        for worker in host._agent_workers.values():worker.close()
