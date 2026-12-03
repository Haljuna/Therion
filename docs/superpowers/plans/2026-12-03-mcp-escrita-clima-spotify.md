# MCP com escrita por ferramenta + clima e Spotify — Plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O cadastro MCP do Therion aceita ferramentas `read`/`write`/`confirm`, servidores FastMCP reais e segredos fora do config; clima e Spotify ficam cadastrados.

**Architecture:** Validação em `therion/integrations/mcp.py` ganha níveis, `anyOf/title/default` e `secrets_file`; `MCPSession` injeta segredos no env e aceita `structuredContent`; `mcp_tools.py` registra `write` como `ToolSpec(effect='write')` e `confirm` via `host._agent_proposals.prepare` (mesmo padrão de `agent/host.py:578-593`). Servidores rodam de venvs próprios em `F:\Therion\mcp-servers`.

**Tech Stack:** Python 3 (venv do Therion), pytest via `scripts/test-v4.py`, MCP stdio JSON-RPC, `mcp_weather_server==0.6.1`, `spotify-mcp-jamiew==0.9.2`.

**Spec:** `docs/superpowers/specs/2026-12-03-mcp-escrita-clima-spotify-design.md`

## Global Constraints
- Trabalhar em `F:\Therion\mcp-wt` (ramo `mcp-escrita`). Sem merge e sem push sem ok do usuário.
- Testes sempre por `scripts/test-v4.py` (isola APPDATA); nunca `pytest` direto fora dele.
- Limites mantidos: 4 servidores, 10 ferramentas/servidor, schema ≤ 6 níveis, trava SHA-256, proibidos `cmd/powershell/pwsh/wscript/cscript/mshta/rundll32/regsvr32/bash/uv/npx/npm.exe`.
- `effect` ∈ `{'read','write','confirm'}`. `secrets_file`: absoluto, `.json`, fora de `F:\Therion\app` e `F:\Therion\mcp-wt`; ≤10 chaves `^[A-Z][A-Z0-9_]{0,63}$`, valores string ≤ 4000.
- Resposta MCP ≤ 16000 bytes; só texto vai ao modelo.
- Nenhum valor de segredo em mensagem de erro, log, evidência ou commit (repo público).
- Mensagens ao usuário em português.

## Review Focus
1. Arquivo de segredos ausente ou JSON quebrado → ferramenta indisponível com mensagem clara, sem citar valores. (Task 2)
2. Servidor demora/cai durante ação `write` → `uncertain`, sem segunda chamada. (Task 3)
3. Proposta `confirm` vencida ou descartada → servidor nunca recebe `tools/call`. (Task 3)
4. Cadastro muda entre a prévia e a aprovação → aprovação bloqueada. (Task 3)
5. Argumento `null` num campo `anyOf [X, null]` vindo do modelo → aceito; tipo errado → recusado. (Task 1)

---

### Task 1: Validação — níveis, anyOf/title/default, secrets_file

**Files:**
- Modify: `therion/integrations/mcp.py` (`validate_schema`, `validate_registry`)
- Modify: `therion/agent/registry.py:7-37` (`validate` com `anyOf`)
- Test: `tests/test_agent_mcp.py`

**Interfaces:**
- Produces: `validate_registry(rows) -> list[dict]` aceitando `effect` em `{'read','write','confirm'}` e chave opcional `secrets_file: str`; `validate(value, schema, path)` aceitando `anyOf`.

- [ ] **Step 1: Testes que falham** (no `test_agent_mcp.py`, reaproveitando a fixture `registration`)
  - `test_effect_levels_accepted`: para `e in ('read','write','confirm')`, `validate_registry([reg])[0]['tools'][0]['effect']==e`.
  - Atualizar o parametrize existente: `effect='external'` continua rejeitado.
  - `test_fastmcp_schema_keys_accepted`: schema `{'type':'object','title':'x','properties':{'v':{'title':'V','default':None,'anyOf':[{'type':'integer','minimum':0,'maximum':100},{'type':'null'}]}},'required':[]}` passa.
  - `test_anyof_limits`: `anyOf` com 0 ou 5 itens → `ValueError`.
  - `test_validate_anyof_arguments`: `validate({'v':None},schema)` ok; `validate({'v':50},schema)` ok; `validate({'v':'a'},schema)` → `AgentError`.
  - `test_secrets_file_rules`: `secrets_file` relativo, com sufixo ≠ `.json`, ou dentro de `F:\Therion\app` → `ValueError`; absoluto em `tmp_path/'s.json'` → aceito.
- [ ] **Step 2:** `python scripts/test-v4.py tests/test_agent_mcp.py` → FAIL nos testes novos.
- [ ] **Step 3: Implementar.** `validate_schema`: `allowed` += `title, default, anyOf`; se `anyOf`, lista de 1–4 schemas, cada um validado com `depth+1`; schema com `anyOf` pode não ter `type`. `default` precisa serializar em JSON ≤ 2000 bytes. `validate` (registry): se `'anyOf' in schema`, aceita se algum ramo validar, senão `AgentError(f'{path}: nenhum tipo permitido corresponde.')`. `validate_registry`: chaves = conjunto obrigatório ∪ `{'secrets_file'}` opcional; mensagem "Esta versão MCP aceita somente…" vira "Nível de ferramenta MCP inválido (use read, write ou confirm)."
- [ ] **Step 4:** mesmo comando → PASS.
- [ ] **Step 5:** commit `feat(mcp): níveis read/write/confirm, anyOf e secrets_file no cadastro`.

### Task 2: Sessão — segredos no env, structuredContent, limite 16000

**Files:**
- Modify: `therion/integrations/mcp.py` (`MCPSession._start`, `MCPSession.dispatch`)
- Test: `tests/test_agent_mcp.py`

**Interfaces:**
- Consumes: `secrets_file` da Task 1.
- Produces: `read_secrets(path: str) -> dict[str,str]` em `mcp.py` (levanta `ValueError('Arquivo de segredos MCP ausente ou inválido.')`, nunca com valores).

- [ ] **Step 1: Testes que falham** — nova fixture `env_server` (variação do script da fixture) cujo `tools/call` responde `{'content':[{'type':'text','text':os.environ.get('DEMO_TOKEN','-')}],'structuredContent':{'ok':True}}`.
  - `test_secret_reaches_server`: `secrets_file` com `{"DEMO_TOKEN":"abc123"}` → texto devolvido `=='abc123'`.
  - `test_missing_secret_file_message`: arquivo inexistente → `ValueError` cuja mensagem não contém `abc123` e contém `segredos`.
  - `test_secret_not_in_errors`: JSON `{"DEMO_TOKEN": 5}` (valor não string) → `ValueError` sem o valor.
  - `test_structured_content_accepted`: resultado tem `structuredContent` e não levanta.
  - `test_response_limit_16000`: texto de 12000 chars passa; 17000 → `ValueError` com `grande demais`.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3: Implementar.** `read_secrets` valida com as regras da Global Constraints; `_start` faz `env.update(read_secrets(...))` se houver `secrets_file`. `dispatch`: ignora `structuredContent` na checagem de `content`; limite 8000 → 16000.
- [ ] **Step 4:** rodar → PASS.
- [ ] **Step 5:** commit `feat(mcp): segredos por arquivo e respostas FastMCP`.

### Task 3: Ferramentas write e confirm

**Files:**
- Modify: `therion/integrations/mcp_tools.py`
- Test: `tests/test_agent_mcp_effects.py` (novo)

**Interfaces:**
- Consumes: `host._agent_config`, `host._agent_workers`, `host._agent_proposals` (`ActionProposals.prepare(operation, arguments, preview, execute, verify, revalidate, token_aware=True, preparation_token=token) -> Proposal`).
- Produces: ferramentas `mcp_<id>_<nome>` com `effect` `'read'`, `'write'` (para `write`) ou `'external'` (para `confirm`).

- [ ] **Step 1: Testes que falham.** Host falso com `_agent_config={'mcp_enabled':True,'mcp_servers':[reg]}`, `_agent_workers={}`, `_agent_proposals=ActionProposals(store, lambda:'s1')` usando o store de teste já usado em `tests/test_agent_*` (procure `ActionProposals(` nos testes existentes e copie o store). Servidor fixture conta chamadas `tools/call` num arquivo em `tmp_path`.
  - `test_write_tool_runs_once`: `spec.effect=='write'`; handler devolve `status=='success'`, `side_effect_state=='verified'`; contador = 1.
  - `test_write_failure_is_uncertain`: servidor responde `isError: true` → `status=='uncertain'`, contador = 1.
  - `test_confirm_does_not_call_before_approval`: handler devolve `status=='awaiting_confirmation'` com `data['proposal_id']`; contador = 0; prévia contém o id do servidor e o nome da ferramenta.
  - `test_confirm_runs_after_approval`: `approve_visual(id, digest, token)` → `success`; contador = 1.
  - `test_confirm_discarded_never_calls`: `discard(id)` → contador = 0.
  - `test_confirm_blocked_if_registration_changed`: muda `description` da ferramenta em `_agent_config` antes de aprovar → `blocked`; contador = 0.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3: Implementar.** Em `register.tool(spec)`: `effect = {'read':'read','write':'write','confirm':'external'}[spec['effect']]`. Chamada MCP comum extraída em `_call(arguments, token)`. `write`: sucesso → `ToolResult('success', ..., side_effect_state='verified')`; exceção ou `isError` → `ToolResult('uncertain', message='Não confirmei a ação no <id>. Confira antes de repetir.', side_effect_state='uncertain')`. `confirm`: prepara proposta com `operation='mcp.'+id+'.'+nome`, prévia `f'{id}: {nome} com {json.dumps(arguments, ensure_ascii=False)}'` (≤ 500 chars), `revalidate` = `allowed(arguments)` (já compara fingerprint do cadastro), `execute` roda `_call` e devolve `success`/`uncertain`; retorna `ToolResult('awaiting_confirmation', data={'proposal_id':p.id}, message='Revise a ação no painel Capacidades.', side_effect_state='pending')`. Docstring do módulo deixa de dizer "somente leitura".
- [ ] **Step 4:** rodar → PASS.
- [ ] **Step 5:** commit `feat(mcp): ferramentas de ação livre e com confirmação`.

### Task 4: Painel do agente

**Files:**
- Modify: `therion/interface/agent_panel.py:104,307-320`
- Test: teste do painel que já cobre `import_mcp` (procure `import_mcp` em `tests/`; se não houver, criar `tests/test_agent_panel_mcp.py`)

- [ ] **Step 1: Teste que falha:** `test_mcp_review_lists_levels` — texto da revisão do cadastro importado contém `leitura`, `ação livre` e `com confirmação` para um cadastro com os três níveis; rótulo do checkbox é `Servidores MCP cadastrados (experimental)`.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** implementar o texto (mapa `{'read':'leitura','write':'ação livre','confirm':'com confirmação'}`, uma linha por ferramenta `servidor · ferramenta — nível`).
- [ ] **Step 4:** rodar → PASS; depois suíte inteira `python scripts/test-v4.py` → 0 falhas (base: 4006 ok no master).
- [ ] **Step 5:** commit `feat(mcp): painel mostra o nível de cada ferramenta`.

### Task 5: Instalar clima e gerar o cadastro

**Files:**
- Create (fora do repo): `F:\Therion\mcp-servers\clima\venv`, `F:\Therion\mcp-servers\clima\run.py`
- Create (fora do repo): `F:\Therion\mcp-servers\gerar_cadastro.py`, `%LOCALAPPDATA%\Therion\mcp\cadastro.json`

- [ ] **Step 1:** `python -m venv F:\Therion\mcp-servers\clima\venv` e `pip install mcp_weather_server==0.6.1` nele (pacote já lido em 2026-12-03; conferir que o wheel baixado tem o mesmo SHA-256 do revisado no scratchpad).
- [ ] **Step 2:** `run.py` de uma linha que chama o `main` stdio do pacote (ver entry point em `*.dist-info/entry_points.txt`).
- [ ] **Step 3:** `gerar_cadastro.py <id> <python> <run.py> <nivel por ferramenta…>`: inicia o servidor, faz `initialize` + `tools/list`, copia `inputSchema` exato das ferramentas escolhidas, calcula SHA-256 de `python.exe` e `run.py`, grava/atualiza `cadastro.json`. Ferramentas que não passarem em `validate_registry` são listadas e ficam de fora.
- [ ] **Step 4:** importar o cadastro no `OwnedWorker('mcp', row)` num script e pedir o clima de "São João del-Rei" → texto com temperatura. Medir o tempo da 1ª e 2ª chamadas.
- [ ] **Step 5:** sem commit no repo (arquivos fora dele); anotar caminhos e hashes na memória do projeto.

### Task 6: Spotify (precisa do usuário)

- [ ] **Step 1:** venv `F:\Therion\mcp-servers\spotify\venv` + `pip install spotify-mcp-jamiew==0.9.2`; `run.py`.
- [ ] **Step 2:** criar `%LOCALAPPDATA%\Therion\mcp\spotify.json` modelo com `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` vazios e `SPOTIFY_REDIRECT_URI=http://127.0.0.1:8888/callback`.
- [ ] **Step 3 (usuário):** criar app em developer.spotify.com (redirect acima), preencher o JSON, rodar `F:\Therion\mcp-servers\spotify\login.py` (abre o navegador, grava o cache do token na pasta do servidor).
- [ ] **Step 4:** `gerar_cadastro.py spotify …` com a tabela de níveis do spec (5 read, 3 write, 2 confirm) e `secrets_file`.
- [ ] **Step 5:** teste por script: `get_playback_state` lê; `control_playback {"action":"pause"}` pausa (usuário confirma de ouvido).

### Task 7: Conferência com o usuário
- [ ] Ligar MCP no painel, importar `cadastro.json`, reiniciar o Therion pela árvore do ramo ou após merge (decisão do usuário), reconceder autonomia.
- [ ] Por voz: "vai chover hoje?", "pausa a música", "próxima", "volume 30", "cria uma playlist chamada Teste" (deve pedir confirmação).
- [ ] Merge e push só com ok explícito.
