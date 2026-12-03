# MCP com escrita aprovada por ferramenta + clima e Spotify

Data: 2026-12-03 · Ramo: `mcp-escrita` · Árvore: `F:\Therion\mcp-wt`

## Intenção

O usuário quer tirar proveito real de MCPs no Therion, começando por **clima** e **Spotify**
("toca minha playlist", "pausa", "vai chover hoje?"). Hoje o cliente MCP
(`therion/integrations/mcp.py`) só aceita ferramentas de leitura, o que impede controlar o Spotify.
O usuário pediu para liberar escrita e escolheu **aprovação por ferramenta**: quem cadastra decide,
ferramenta a ferramenta, se ela é leitura, ação livre ou ação com confirmação.

## Objetivos
1. Cadastro MCP aceita três níveis por ferramenta: `read`, `write` (ação livre, roda direto por voz) e
   `confirm` (prepara uma prévia e espera o usuário aprovar).
2. Servidores reais passam na validação: os schemas gerados por FastMCP (`title`, `default`, `anyOf`
   com `null`) e respostas com `structuredContent` precisam ser aceitos.
3. Segredos (Client ID/Secret do Spotify) chegam ao servidor sem ficar no `config.json`.
4. Clima e Spotify instalados, cadastrados e funcionando por voz.

## Não objetivos
- Conexão HTTP/OAuth para MCPs online (Nuvemshop, Hostinger) — outro projeto.
- Instalar servidores pela interface; o cadastro continua sendo um JSON revisado.
- Sampling, elicitation, recursos, prompts MCP.

## Anti-objetivos (falha mesmo que funcione)
- Uma ação `confirm` rodar sem aprovação, ou uma ação repetir sozinha depois de falha/timeout.
- Segredo aparecer em log, `audit.jsonl`, registro de conversa ou no repositório (repo público).
- A conversa por voz ficar mais lenta ou o modelo local errar mais por excesso de ferramentas.

## Restrições
- Mantém: trava por SHA-256 dos arquivos, proibição de `cmd/powershell/npx/uv`, conteúdo só texto,
  limite de 4 servidores e 10 ferramentas por servidor, conferência de que o schema do servidor não
  mudou desde o cadastro.
- Runtime já trata `effect` `write`/`external` com recibo durável e sem repetir no turno
  (`agent/runtime.py:209-270`). Confirmação já existe via `ActionProposals`
  (`agent/proposals.py`) e o caminho de `awaiting_confirmation` em `agent/host.py:578-600`.
- Mudar código muda o hash e derruba a autonomia: depois do merge o usuário reconcede no painel.

## Abordagens consideradas
- **A. Por ferramenta (escolhida pelo usuário):** `effect` por ferramenta = `read | write | confirm`.
  Ações simples rodam direto; destrutivas pedem aprovação. Equilibra fluidez e segurança.
- B. Toda escrita pede confirmação: seguro, mas "pausa a música" viraria dois passos. Descartada.
- C. Tudo livre: mais simples, mas um erro de transcrição pode apagar playlist. Descartada.

## Desenho

### 1. Cadastro (`validate_registry`)
- `effect` de cada ferramenta: `read`, `write` ou `confirm` (antes só `read`).
- Campo opcional novo na linha do servidor: `secrets_file` — caminho absoluto para um JSON
  `{ "NOME": "valor" }` fora do repositório (padrão: `%LOCALAPPDATA%\Therion\mcp\<id>.json`).
  Nomes de variável: `^[A-Z][A-Z0-9_]{0,63}$`, no máximo 10. O arquivo **não** é fixado por hash
  (segredo muda), mas não pode estar dentro da pasta do repositório.
- Chaves permitidas da linha passam a ser `{id, command, args, pinned_files, tools}` + `secrets_file` opcional.
- Textos de erro e do painel deixam de dizer "somente leitura".

### 2. Schemas (`validate_schema`)
- Aceitar também `title`, `default` (qualquer valor JSON pequeno) e `anyOf` (lista de 1–4 schemas,
  cada um validado; uso típico `[{type: X}, {type: null}]`).
- A comparação de schema cadastrado × servidor continua por `fingerprint` exato.

### 3. Execução (`MCPSession` e `mcp_tools.py`)
- Ao iniciar o processo, juntar ao `env` as variáveis lidas do `secrets_file` (só na hora do start;
  nunca registrar valores).
- Resposta: aceitar `structuredContent` junto do `content` texto; repassar ao modelo só o texto.
  Limite de resposta sobe de 8000 para 16000 bytes (o `OwnedWorker` já usa 16000).
- `mcp_tools.register`:
  - `read` → como hoje.
  - `write` → `ToolSpec(effect='write')`; resultado `success` com `side_effect_state='verified'`
    quando o servidor não devolve `isError`. Falha/timeout → `uncertain`, sem repetir.
  - `confirm` → handler prepara `ActionProposals.prepare(...)` com prévia legível
    ("Spotify: adicionar 3 músicas à playlist X") e devolve `awaiting_confirmation`, como em
    `host.py:578-593`. Ao aprovar, executa a chamada MCP uma vez.
- Evidência continua `mcp:<id>:<ferramenta>`.

### 4. Painel do agente (`interface/agent_panel.py`)
- Rótulo vira "Servidores MCP cadastrados (experimental)".
- A revisão do cadastro importado mostra, por ferramenta, o nível (leitura / ação livre / com confirmação).

### 5. Servidores (código lido em 2026-12-03, sem `subprocess`, `eval` ou rede além da API do serviço)
- **Clima:** `mcp_weather_server` 0.6.1 (isdaniel), Open-Meteo, sem chave. Fala só com
  `api.open-meteo.com`, `geocoding-api.open-meteo.com`, `air-quality-api.open-meteo.com`.
  Ferramentas: previsão/atual por cidade (`read`).
- **Spotify:** `spotify-mcp-jamiew` 0.9.2 (spotipy, já adaptado à API de fev/2026). 48 ferramentas;
  cadastrar até 10:
  | Ferramenta | Nível |
  |---|---|
  | `get_playback_state`, `search_music`, `list_devices`, `list_playlists`, `get_queue` | read |
  | `control_playback` (play/pause/next/previous/volume/shuffle/repeat), `add_to_queue`, `transfer_playback` | write |
  | `create_playlist`, `add_tracks_to_playlist` | confirm |
  Remoção e reordenação de playlist ficam fora do cadastro.
- Instalação: um venv por servidor em `F:\Therion\mcp-servers\<id>\venv` (pip, versões fixas);
  cadastro com `command` = `python.exe` do venv e `args[0]` = script de entrada `.py` fixado por hash
  (criar um `run.py` de uma linha se o pacote só tiver entry point `.exe`).
- Spotify: login OAuth do spotipy uma vez, rodado pelo usuário (abre o navegador); token em cache
  na pasta do servidor. Redirect `http://127.0.0.1:8888/callback`.

## Depende do usuário
- Conta **Spotify Premium** (exigida para controlar reprodução e, desde fev/2026, para apps em modo dev).
- Criar o app em developer.spotify.com e colocar Client ID/Secret no `secrets_file`.
- Fazer o primeiro login do Spotify no navegador.
- Depois do merge: reiniciar o Therion, reconceder a autonomia, ligar MCP no painel e testar por voz.

## Fica com quem constrói
- Texto exato das prévias de confirmação e das falas do Therion.
- Como mostrar `anyOf` no painel de revisão.
- Testes: validador (3 níveis, `anyOf`, `secrets_file`), confirmação não executa sem aprovação,
  escrita não repete após timeout, segredo não aparece em log; servidor MCP falso em teste.

## Decisões tomadas por Claude (conferir)
- Manter trava por hash e limite de 10 ferramentas mesmo com escrita liberada.
- `secrets_file` como JSON local em vez do Gerenciador de Credenciais do Windows (mais simples).
- Escolha dos servidores e da lista de 10 ferramentas do Spotify.
