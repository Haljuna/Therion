# Telas no tema HUD — plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development (recomendado) ou superpowers:executing-plans para executar este plano tarefa por tarefa. Os passos usam caixinhas (`- [ ]`).

**Meta:** levar ao app Qt o visual HUD aprovado nos protótipos (painel Modelo A V3 + lotes 1, 2 e 3), sem perder nenhuma função atual.

**Arquitetura:** troca por camadas, e cada uma já muda o app inteiro: primeiro tokens e QSS, depois o quadro HUD desenhado com QPainter, as regras de arrumação da cena, a estrutura do painel e a orbe. Só então vêm as telas, lote por lote. A estrutura de janelas atual (`ScenePanel` + `SceneWorkspace` + `surfaces`) é mantida, e o trabalho é quase todo de visual.

**Stack:** Python 3.14, PySide6 (QSS, QPainter, QOpenGLWidget) e pytest com Qt offscreen.

**Spec:** `docs/superpowers/specs/2026-11-27-telas-tema-hud-design.md`. Os protótipos de referência ficam em `tmp/jarvis-modelos-2026-11-27/`: `modelo-a-v3-orbe-atual.html`, `prototipo-telas.html` (`?abrir=<chave>`, `?dialogo=<id>`) e `prototipo-lote3.html` (`?tela=carregando|compacto|jogo|mini|icones`).

**Ramo:** `tema-hud`, criado a partir de `orbe-modo-jogo`, porque o modo de jogo vermelho vem de lá. Commits pequenos por tarefa. O merge no `master` fica com a skill `juntar-ramo-therion`, só com o "ok" do Marcus.

## Restrições globais

- Cores: fundo `#0a1118` com grade fina; linhas `#2a3f4e`; texto `#dbe7ef`; texto apagado `#9fb7c7` e `#3b5160`; ciano `#3fd8ff`; âmbar `#ff9a3c`; amarelo `#ffd25a` (fala do Marcus); verde `#5fe3a1`; vermelho `#ff5a5a`. A orbe mantém as cores de `hud_style.py`.
- Letras: Bahnschrift na interface e Consolas em números, horas e códigos. Títulos em caixa alta, com espaçamento largo.
- Formas: cantos cortados com chanfro de 8 a 16 px, traço ciano de 60 a 90 px no topo de cada quadro e marca de canto no pé direito das janelas.
- Janela HUD: título em caixa alta e subtítulo apagado, botões "–" e "×", arrasta pelo título e entra deslizando da direita em 220 ms.
- No máximo 2 janelas no centro; abrir a 3ª fecha a mais antiga. Com janela larga ou duas janelas, a orbe fica a 16%. Com 1 janela normal, a janela vai até 62% da largura e a orbe vai para a esquerda em 78%.
- Atalhos mantidos: Esc, Ctrl+Tab, Ctrl+W, Ctrl+F e F11.
- Toda confirmação pendente continua visível. A orbe continua a 60 FPS.
- Nada de função nova, exceto as aprovadas: mutar o microfone, mini chat, a linha do que ele está fazendo e "Consultas recentes".
- Testes: `.venv\Scripts\python.exe scripts\test-v4.py tests\<arquivo>.py -q`. A suíte de interface inteira precisa passar no fim de cada tarefa: `.venv\Scripts\python.exe scripts\test-v4.py tests -q -k "interface or dashboard or orb or surface or autonomy or mini or scene or mailbox or agent_panel or constellation"`.
- Conferência visual em todas as tarefas que mudam tela: o app aberto em 1920×1080, 1440×900 e 960×640, lado a lado com o protótipo, no segundo monitor (`\\.\DISPLAY1`, x=1920). Só diga "feito" depois de ver no app.
- Textos da interface em pt-BR, sem o nome de usuário do Windows em caminhos de exemplo.

## Foco de revisão

1. **Confirmação pendente com duas janelas largas abertas:** a faixa âmbar e a coluna direita continuam por cima e clicáveis (teste na Tarefa 3).
2. **Janela de 960×640 e modo compacto:** nenhum botão de confirmação fica fora da tela e nenhum texto é cortado sem reticências (testes nas Tarefas 4 e 12).
3. **Modo de jogo + aguardando você:** o âmbar ganha do vermelho na orbe e na faixa (teste na Tarefa 6).
4. **App sem ícone no .exe ou caminho que não existe:** aparece o quadrado com a inicial, sem travar a lista (teste na Tarefa 9).
5. **Leitura da Saúde do PC incompleta:** as barras ficam vazias com "lendo…" ou "indisponível", nunca 0% verde (teste na Tarefa 11).

---

### Tarefa 1: Tokens e QSS do tema

**Arquivos:**
- Modificar: `therion/interface/design_system.py` (`COLORS`, `COMPONENT_STYLE`, `PANEL_STYLE`, `_HISTORY_COLORS`)
- Modificar: `therion/interface/surface_dialogs.py` (`SURFACE_STYLE`)
- Modificar: `therion/interface/autonomy_widgets.py` (`PANEL_STYLE`)
- Modificar: `QPushButton#composerAction` e os estilos locais em `therion/interface/dashboard.py:40-60`
- Teste: `tests/test_tema_hud.py` (novo)

**Interfaces:**
- Produz: `COLORS` com as chaves `background, surface, line, text, muted, faint, accent, amber, voice, success, danger`; `FONT_UI = '"Bahnschrift"'` e `FONT_MONO = '"Consolas"'`. Todas as tarefas seguintes leem as cores daqui, sem hex solto.

- [ ] **Passo 1: escrever o teste que falha**

```python
from therion.interface import design_system as ds, surface_dialogs, autonomy_widgets

def test_tokens_sao_os_da_spec():
    assert ds.COLORS == dict(background='#0a1118', surface='#0f1a24', line='#2a3f4e', text='#dbe7ef',
        muted='#9fb7c7', faint='#3b5160', accent='#3fd8ff', amber='#ff9a3c', voice='#ffd25a',
        success='#5fe3a1', danger='#ff5a5a')

def test_nenhum_estilo_guarda_o_roxo_antigo():
    for qss in (ds.COMPONENT_STYLE, ds.PANEL_STYLE, surface_dialogs.SURFACE_STYLE, autonomy_widgets.PANEL_STYLE):
        assert not {'#A78BFA', '#C4B5FD', '#14131E', '#625080'} & set(re.findall(r'#[0-9A-Fa-f]{6}', qss.upper()))
        assert 'border-radius:1' not in qss.replace(' ', '')      # cantos agora vêm do quadro HUD
    assert 'Bahnschrift' in ds.COMPONENT_STYLE

def test_historico_voce_amarelo_therion_ciano():
    html = ds.history_html('<b style="color:#fb923c">VOCÊ</b>')
    assert '#ffd25a' in html.lower()
```

(`surface` `#0f1a24` é o fundo dos quadros no protótipo, `rgba(15,26,36,.86)`.)

- [ ] **Passo 2:** rodar `scripts\test-v4.py tests\test_tema_hud.py -q`. Esperado: 3 FAIL.
- [ ] **Passo 3:** reescrever os três QSS com as cores e as letras da spec. Peças: botão normal, `primary` (ciano), `[tone="amber"]`, `[tone="ghost"]` e `[size="sm"]`; campo com só a linha de baixo; abas com sublinhado ciano de 2 px; caixinha quadrada; título `QLabel[role="title"]` em caixa alta com `letter-spacing:3px`. `history_html` mapeia a fala do Marcus para `#ffd25a` e a do Therion para `#3fd8ff`.
- [ ] **Passo 4:** rodar o teste novo e a suíte de interface. Esperado: PASS. Se algum teste antigo conferir uma cor roxa literal, atualize só a cor, nunca o que ele protege.
- [ ] **Passo 5:** conferência visual nos 3 tamanhos (ainda com cantos arredondados nos quadros; isso é a Tarefa 2) e commit `Tema HUD: cores e QSS`.

### Tarefa 2: Quadro HUD (cantos cortados e traço ciano)

**Arquivos:**
- Criar: `therion/interface/hud_shape.py`
- Modificar: `therion/interface/workspace.py` (`ScenePanel.paintEvent`, `_TitleBar`, `SLIDE_MS = 220`)
- Modificar: `therion/interface/dashboard.py` (`GlanceCard`) e `therion/interface/autonomy_widgets.py` (`ExpandableRow`, `GalleryTile`)
- Teste: `tests/test_tema_hud.py`

**Interfaces:**
- Produz:
  - `cut_path(rect: QRectF, cut: float) -> QPainterPath`, com chanfro no canto superior esquerdo e no inferior direito, como `.cut` do protótipo;
  - `paint_hud_box(p: QPainter, rect: QRectF, *, cut=12., tone='accent', accent_len=72., corner_mark=False) -> None`, com `tone` entre `'accent' | 'amber' | 'danger'`;
  - `class HudFrame(QFrame)`, que se pinta com `paint_hud_box` e tem as propriedades `cut`, `tone` e `cornerMark`.
  - Todo cartão e janela das tarefas seguintes é um `HudFrame` ou chama `paint_hud_box`.

- [ ] **Passo 1: escrever os testes que falham**

```python
def test_cut_path_tira_os_dois_cantos():
    path = cut_path(QRectF(0, 0, 200, 100), 12)
    assert not path.contains(QPointF(1, 1)) and not path.contains(QPointF(199, 99))
    assert path.contains(QPointF(199, 1)) and path.contains(QPointF(100, 50))

def test_janela_hud_tem_canto_vazio_e_traco_ciano(window):
    d = scene(window); d.navigate(3); panel = d.workspace.panels['tasks']
    img = panel.grab().toImage()
    assert img.pixelColor(1, 1).alpha() == 0
    assert img.pixelColor(30, 0).name() == '#3fd8ff'
    assert panel.SLIDE_MS == 220
```

(Os helpers `window` e `scene` vêm de `tests/test_surface_dialogs.py`.)

- [ ] **Passo 2:** rodar e ver FAIL.
- [ ] **Passo 3:** implementar `hud_shape.py`, que é desenho puro, sem serviços. `ScenePanel` passa a usar `WA_TranslucentBackground` e se pinta com `paint_hud_box(corner_mark=True)`. A barra de título mostra o título em caixa alta e o subtítulo apagado; o subtítulo é o novo parâmetro `register(..., subtitle='')` de `SceneWorkspace`. `_ResizeHandle` passa a desenhar a marca de canto em ciano.
- [ ] **Passo 4:** rodar o teste e a suíte de interface.
- [ ] **Passo 5:** conferência visual e commit `Tema HUD: quadro com cantos cortados`.

### Tarefa 3: Regras de arrumação da cena

**Arquivos:**
- Modificar: `therion/interface/workspace.py` (`SceneWorkspace.register`, `open`, `reflow`)
- Modificar: `therion/interface/dashboard.py` (`_arrange_scene`, `center_region`, `drawer_rect`)
- Teste: `tests/test_tema_hud.py`

**Interfaces:**
- Produz:
  - `SceneWorkspace.MAX_OPEN = 2`;
  - `register(..., wide: bool = False, subtitle: str = '', beside: str | None = None)`, onde `beside` abre a janela dividindo o centro com a chave dada (usado na Tarefa 9);
  - `SceneWorkspace.layout_mode() -> Literal['none', 'single', 'wide']`;
  - `Dashboard.orb_scale() -> float`, que vale 1.0, 0.78 ou 0.16.

- [ ] **Passo 1: escrever os testes que falham**

```python
def test_terceira_janela_fecha_a_mais_antiga(window):
    d = scene(window)
    for key in ('tasks', 'calendar', 'conversation'): d.workspace.open(key)
    assert d.workspace.visible_keys() == ['calendar', 'conversation']

def test_uma_janela_fica_a_direita_e_a_orbe_encolhe(window):
    d = scene(window); d.workspace.open('tasks'); rect = d.workspace.panels['tasks'].geometry()
    assert rect.width() <= .62*d.center_region().width() + 1 and rect.center().x() > d.center_region().center().x()
    assert d.orb_scale() == .78

def test_janela_larga_apaga_a_orbe(window):
    d = scene(window); d.open_mail(); assert d.workspace.layout_mode() == 'wide' and d.orb_scale() == .16

def test_confirmacao_fica_por_cima_de_duas_largas(window):
    d = scene(window); d.open_mail(); d.open_autonomy(); d.show_confirmation_preview()  # helper de teste
    assert d.confirm_overlay.isVisible() and d.confirm_overlay.geometry().intersects(d.rect())
    assert d.childAt(d.confirm_overlay.geometry().center()) is not None
```

`show_confirmation_preview` é um helper de teste em `tests/test_tema_hud.py`. Ele monta uma proposta falsa pelo mesmo caminho do teste de proposta já existente (`grep -n "proposal_bar" tests`).

- [ ] **Passo 2:** rodar e ver FAIL.
- [ ] **Passo 3:** implementar as regras. Clicar de novo na seção da janela da frente fecha essa janela, e "Início" fecha todas. A orbe só desliza e encolhe por `orb_scale()`; animar a escala segue a regra do protótipo, com suavização de cerca de 300 ms.
- [ ] **Passo 4:** rodar o teste e a suíte de interface. Atenção aos testes de `test_autonomy_transient_windows.py`, que hoje abrem mais de 2 janelas: ajuste a expectativa para as 2 mais recentes.
- [ ] **Passo 5:** conferência visual e commit `Cena: no máximo 2 janelas e orbe que encolhe`.

### Tarefa 4: Estrutura do painel (cabeçalho, menu, coluna direita, chat embaixo)

**Arquivos:**
- Criar: `therion/interface/hud_logo.py`
- Criar: `therion/interface/home_column.py`
- Modificar: `therion/interface/dashboard.py` (`_layout_ui`, `HomeGlance`, `_place_badges`)
- Modificar: `therion/interface/desktop.py` (`MainWindow.set_mic_muted`)
- Teste: `tests/test_tema_hud.py`

**Interfaces:**
- Produz:
  - `class LogoMark(QWidget)` (`hud_logo.py`): o símbolo da variação 2, um hexágono com esfera de pontos e duas órbitas, animado a 30 FPS e parado no modo reduzido. Também `paint_logo(p, rect, t: float, simple: bool = False)` para os ícones da Tarefa 12.
  - `class DayCard(HudFrame)` (`home_column.py`):
    - `render_agenda(events: list[tuple[str, str]])`, com pares (hora, título);
    - `render_tasks(tasks: list[Task], today: date)`;
    - os sinais `open_agenda` e `open_tasks`.
  - `class SystemCard(HudFrame)` com `set_health(health: dict[str, bool])`.
  - `class ConfirmCard(HudFrame)` com `show_pending(text: str) / clear()`.
  - `MainWindow.set_mic_muted(on: bool) -> None` e `MainWindow.mic_muted -> bool`.

- [ ] **Passo 1: escrever os testes que falham**

```python
def test_menu_a_esquerda_com_nomes(window):
    d = scene(window)
    assert [b.text() for b in d.nav_buttons if b.isVisible()] == ['Início', 'Conversas', 'Agenda', 'Tarefas', 'E-mails', 'Conhecimento']
    assert d.nav.geometry().x() < d.width()/4

def test_cartao_do_dia_tem_agenda_e_tarefas_com_os_botoes(window):
    d = scene(window); card = d.day_card
    card.render_tasks([Task('Lista de Cálculo', due=date(2026, 11, 28))], today=date(2026, 11, 28))
    assert card.findChild(QPushButton, 'verAgenda').text() == 'VER AGENDA ›'
    assert card.findChild(QPushButton, 'verTarefas').text() == 'VER TAREFAS ›'
    assert card.task_rows[0].due.property('tone') == 'amber'
    assert card.footer.text() == '1 para hoje · 0 nos próximos dias'

def test_mutar_bloqueia_a_escuta(window):
    window.set_mic_muted(True); window._conversation_mode = True
    with patch.object(window, '_voice_pipeline') as pipe:
        window._try_conversation_listen(); pipe.capture.assert_not_called()
    assert window._dashboard.mute_button.isChecked()

def test_960x640_nada_fora_da_tela(window):
    d = scene(window); window.resize(960, 640); QApplication.processEvents()
    for w in (d.mute_button, d.day_card, d.composer): assert d.rect().contains(w.geometry())
```

`Task` é o modelo de tarefa que `render_tasks` já recebe hoje (`grep -n "def render_tasks" -A 20 therion/interface/dashboard.py`). Use os mesmos campos dele.

- [ ] **Passo 2:** rodar e ver FAIL.
- [ ] **Passo 3:** montar a estrutura conforme `modelo-a-v3-orbe-atual.html`:
  - Cabeçalho: `LogoMark` + "THERION" e, à direita, ícones discretos para lupa (Ctrl+F), modo compacto, tela cheia, minimizar e sair. A pílula de saúde sai do cabeçalho e vai para o `SystemCard`.
  - Menu à esquerda com nomes e contadores (Agenda, Tarefas, E-mails). "Ferramentas" é removido de vez. A engrenagem fica no canto inferior esquerdo e abre Configurações.
  - Mini chat "Conversa ao vivo" à esquerda, com as últimas 4 falas: VOCÊ em amarelo, THERION em ciano.
  - Coluna direita, sempre visível: `DayCard`, `SystemCard` e `ConfirmCard`.
  - Embaixo da orbe: a linha de estado (nome do estado + o que está fazendo, que é o texto que hoje vai para `self.status`) e o chat discreto (`composer`) com o botão de mutar à esquerda do campo.
  - Mutar: `set_mic_muted` guarda a flag, `_try_conversation_listen` e o início da captura por voz retornam cedo quando mudo, e o botão fica vermelho com o tooltip "Microfone mudo · clique para ligar". Não persiste entre aberturas.
- [ ] **Passo 4:** rodar o teste e a suíte de interface.
- [ ] **Passo 5:** conferência visual nos 3 tamanhos e commit `Painel HUD: menu, coluna direita e chat com mutar`.

### Tarefa 5: Faixa de confirmação âmbar na cena

**Arquivos:** modificar `therion/interface/dashboard.py` (`proposal_bar`, `confirm_slot`, `_arrange_confirmations`); teste em `tests/test_tema_hud.py`.

**Interfaces:** usa `ConfirmCard` (Tarefa 4) e `paint_hud_box(tone='amber')` (Tarefa 2).

- [ ] **Passo 1: teste**

```python
def test_proposta_usa_o_quadro_ambar_e_o_cartao_da_coluna(window):
    d = scene(window); d.show_confirmation_preview()
    assert d.proposal_bar.property('tone') == 'amber'
    assert d.confirm_card.isVisible() and 'Confirmar' in d.approve.text()
```

- [ ] **Passo 2:** FAIL. **Passo 3:** `proposal_bar` vira `HudFrame(tone='amber')`, e o `ConfirmCard` repete o pedido com os botões Confirmar e Cancelar ligados aos mesmos `approve_proposal` e `discard_proposal`. **Passo 4:** PASS, e a suíte também. **Passo 5:** commit `Confirmação no quadro âmbar`.

### Tarefa 6: Orbe âmbar que respira quando aguarda o Marcus

**Arquivos:**
- Modificar: `therion/interface/hud_style.py` (`WAIT_CORE`)
- Modificar: `therion/interface/orb_motion.py` (`OrbMotion.wait`, `frame_state`, `advance`)
- Modificar: `therion/interface/orb_renderer.py` (`_aura`)
- Teste: `tests/test_orb_motion.py`

**Interfaces:**
- Produz:
  - `WAIT_CORE = (210, 130, 50)`;
  - `WAIT_STATES = ('awaiting_confirmation', 'clarification')`;
  - `OrbMotion.wait -> float`, que vai de 0 a 1 e segue o estado com suavização;
  - `OrbMotion.breath -> float`, que vale `1 + .35*wait*sin(1.6*clock)`, ou 1 no modo reduzido.

- [ ] **Passo 1: testes**

```python
def test_aguardando_vira_ambar_e_respira():
    m = OrbMotion(); m.set_visual('awaiting_confirmation')
    for _ in range(120): m.advance(1/60)
    assert m.wait > .95 and m.frame_state().amber > .95
    values = [m.breath for _ in range(200) if not m.advance(1/60)]
    assert 0.64 < min(values) < .7 and 1.3 < max(values) < 1.36

def test_ambar_ganha_do_vermelho_do_jogo():
    m = OrbMotion(); m.set_game(True); m.set_visual('awaiting_confirmation')
    for _ in range(240): m.advance(1/60)
    assert m.red < .05

def test_reduzido_nao_respira():
    m = OrbMotion(); m.set_visual('clarification'); m.advance(1/60, reduced=True); assert m.breath == 1.
```

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** implementar.
  - `frame_state(amber=max(look.amber, wait))`.
  - `red` usa `1 - max(look.amber, wait)`.
  - O giro da esfera e da moldura é multiplicado por `1 - .75*wait`.
  - Em `_aura`, o núcleo mistura `CORE → WAIT_CORE` por `wait` antes do vermelho do jogo, e a força é multiplicada por `(1 - .1*wait)*breath`.
- [ ] **Passo 4:** PASS e `tests/test_orb_renderer.py` inteiro. Medir FPS com o app aberto no estado aguardando (o contador existente ou `QElapsedTimer` no `paintGL`): 60 FPS em 1920×1080.
- [ ] **Passo 5:** commit `Orbe: âmbar que respira ao aguardar`.

### Tarefa 7: Lote 1 — Conversas, Agenda e Tarefas

**Arquivos:** modificar `therion/interface/dashboard.py` (as páginas registradas como `conversation`, `calendar` e `tasks`, além de `render_calendar`, `render_tasks` e `search_history`); teste em `tests/test_tema_hud.py`.

Referência: `prototipo-telas.html?abrir=conversas|agenda|tarefas`.

- [ ] **Passo 1: testes**

```python
def test_conversa_tem_linha_de_acao_e_rotulos(window):
    d = scene(window); d.response('Therion', 'Você tem 4 eventos.', action='consultou Agenda · 4 eventos')
    html = d.history.toHtml(); assert '◇ consultou Agenda · 4 eventos' in html and '#3fd8ff' in html.lower()

def test_agenda_marca_agora_e_apaga_o_passado(window):
    d = scene(window); d.render_calendar(fake_day(['08:00 Treino', '23:00 Ler']), day=date.today())
    assert d.calendar_timeline.now_marker.isVisible()
    assert d.calendar_timeline.rows[0].property('past') is True

def test_tarefas_aba_da_conversa_avisa_que_e_temporaria(window):
    d = scene(window); d.navigate(3); d.task_tabs.setCurrentIndex(1)
    assert 'temporárias, apagadas ao limpar ou encerrar' in d.task_tabs.currentWidget().findChild(QLabel, 'note').text()
```

`fake_day` monta o resultado de leitura da agenda no mesmo formato usado pelos testes atuais de `render_calendar`. `response(..., action=)` é um parâmetro novo e opcional: o texto curto da ferramenta usada, que o orquestrador já devolve no resultado (`grep -n "tool_name\|ui_action" therion/core/orchestrator.py`). Sem ele, a linha de ação não aparece.

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** montar cada página conforme o protótipo:
  - Conversas: busca que destaca e filtra; "Sessões anteriores" e "Limpar"; no rodapé, o total de mensagens e "Ir para o mais recente".
  - Agenda: ‹ data ›, "Hoje" e ↻; linha do tempo por hora; cartão âmbar "Prévia aguardando você"; cartão "E-mails recentes"; rodapé com o estado da conexão. Quando a agenda não está conectada, entra o botão "Conectar Google Calendar".
  - Tarefas: "Nova tarefa"; abas Salvas e Da conversa; prazo em etiqueta, âmbar quando é hoje; concluída riscada.
- [ ] **Passo 4:** PASS e suíte. **Passo 5:** conferência visual de cada página contra o protótipo e commit `Lote 1: Conversas, Agenda e Tarefas`.

### Tarefa 8: Lote 1 — E-mails, Conhecimento e Configurações

**Arquivos:** modificar `therion/interface/mailbox_panel.py` e `therion/interface/dashboard.py` (páginas `knowledge` e `settings`, `search_knowledge`, `_render_health`); teste em `tests/test_tema_hud.py`.

- [ ] **Passo 1: testes**

```python
def test_emails_abaixo_de_900_vira_lista_ou_leitor(window):
    d = scene(window); d.open_mail(); window.resize(880, 640); QApplication.processEvents()
    box = d.mailbox; assert box.list_view.isVisible() != box.reader.isVisible()
    assert box.findChild(QPushButton, 'voltarLista') is not None

def test_consultas_recentes_guardam_as_ultimas_5(window):
    d = scene(window)
    for i in range(7): d.knowledge_query.setText(f'q{i}'); d.search_knowledge()
    assert [r.text() for r in d.recent_queries.rows] == ['q6', 'q5', 'q4', 'q3', 'q2']

def test_diagnostico_mostra_os_pontos_de_saude(window):
    d = scene(window); d._render_health({'ai': True, 'voice': False, 'stt': True, 'mail': True})
    assert d.settings_pages['diagnostico'].dot('voice').property('ok') is False
```

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** montar as páginas:
  - E-mails, como janela larga: filtros com contagem e "Leitura limpa / Completa / Original" como seletor segmentado.
  - Conhecimento: cartões das fontes; "Consultas recentes" só na memória da sessão, sem gravar em disco.
  - Configurações: menu interno com Ferramentas (cartões Capacidades, Autonomia, Propostas pendentes, Procedimentos e Detalhes da tarefa), Aparência, Voz e modelo, Integrações e Diagnóstico.
- [ ] **Passo 4:** PASS e suíte. **Passo 5:** conferência visual e commit `Lote 1: E-mails, Conhecimento e Configurações`.

### Tarefa 9: Lote 2 — Capacidades, Autonomia, Procedimentos e janelas internas

**Arquivos:** modificar `therion/interface/agent_panel.py`, `therion/interface/autonomy_panel.py`, `therion/interface/autonomy_widgets.py` e `therion/interface/procedure_panel.py`; teste em `tests/test_tema_hud.py`.

Referência: `prototipo-telas.html?abrir=anteriores|capacidades|autonomia|procedimentos|apps|revisar|rotina|resultado`.

**Interfaces:**
- Produz:
  - `class LedToggle(QAbstractButton)` em `autonomy_widgets.py`: 12×12, `checkable`. Ligado fica `#5fe3a1` com brilho que pulsa num ciclo de 2,6 s (QPropertyAnimation na opacidade do brilho); desligado fica `#24394a` com borda `#33505f`. Tooltip "Ligado · clique para desligar" ou "Desligado · clique para ligar".
  - `app_icon(path: str, name: str) -> QIcon`, que devolve o ícone do .exe ou o quadrado com a inicial.

- [ ] **Passo 1: testes**

```python
def test_led_liga_desliga_e_apaga_a_linha(qtbot_window):
    row = ExpandableRow('Discord', path=r'C:\x\Discord.exe'); led = row.led
    assert led.isChecked(); led.click(); assert not led.isChecked() and row.property('off') is True
    assert led.toolTip() == 'Desligado · clique para ligar'

def test_app_sem_exe_mostra_a_inicial():
    icon = app_icon(r'C:\nao\existe.exe', 'Epic Games'); assert icon_letter(icon) == 'E'

def test_propostas_conta_os_5_minutos(window):
    d = scene(window); d.agent_tab(2); prop = window._agent_panel.proposal_card
    prop.start(300); prop.tick(48); assert prop.countdown.text() == '04:12'

def test_janela_interna_abre_ao_lado_da_autonomia(window):
    d = scene(window); d.open_autonomy(); d.workspace.open('apps')
    assert d.workspace.visible_keys() == ['autonomy', 'apps']
```

`icon_letter` é um helper de teste: lê o `QIcon.name()` ou a propriedade `letter` que `app_icon` grava no ícone de recurso.

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** implementar conforme o protótipo:
  - Conversas anteriores: as exclusões são âmbar e chamam os diálogos da Tarefa 10.
  - Capacidades: abas com sublinhado.
  - Autonomia, como janela larga: faixa âmbar fixa quando há pausa global ou resultado novo; cartões que abrem e fecham; "Sem confirmação" em etiqueta âmbar; `LedToggle` ligado à mesma regra que hoje habilita e desabilita o app (sem regra nova de permissão).
  - Procedimentos, como janela larga: Ativar, Pausar e Desativar num seletor segmentado.
  - As janelas internas usam `register(..., beside='autonomy')`.
- [ ] **Passo 4:** PASS e suíte (`test_autonomy_*` e `test_agent_panel.py`). **Passo 5:** conferência visual e commit `Lote 2: Capacidades, Autonomia e Procedimentos`.

### Tarefa 10: Lote 3 — Diálogos HUD

**Arquivos:** modificar `therion/interface/surface_dialogs.py` (`Dialog`, `MessageBox`, `FileDialog`); teste em `tests/test_surface_dialogs.py`.

**Interfaces:**
- Produz:
  - `MessageBox.ask(parent, *, kind: Literal['question', 'warn', 'info', 'error'], title: str, text: str, what: str = '', detail: str = '', buttons: list[tuple[str, str]]) -> str`, que devolve o id do botão clicado ou `'cancel'` com Esc ou clique fora;
  - `what` é a faixa "Vai apagar: …";
  - `detail` é a causa em Consolas, nos diálogos de erro.
  - As funções `information / warning / critical / question` passam a chamar `ask`, mantendo a mesma assinatura.

- [ ] **Passo 1: testes**

```python
def test_excluir_e_ambar_e_repete_o_que_apaga(window):
    d = scene(window)
    errors = respond(d, lambda dlg: (assert_(dlg.property('tone') == 'amber'), assert_('Vai apagar: 38 sessões' in dlg.what_label.text()), dlg.reject()))
    assert MessageBox.ask(d, kind='warn', title='Excluir histórico?', text='…', what='38 sessões', buttons=[('cancel', 'Cancelar'), ('ok', 'Excluir')]) == 'cancel'
    assert not errors

def test_erro_e_vermelho_com_tentar_novamente(window): ...   # tone == 'danger', botão 'retry' presente, detail em Consolas
def test_esc_e_clique_fora_valem_cancelar(window): ...
```

(`assert_` é um helper de teste que faz `assert` dentro do lambda.)

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** o diálogo vira `HudFrame` no centro, com fundo escurecido e selo em hexágono (`?`, `!`, `i`, `×`, `▤`). O botão principal fica à direita. `FileDialog` usa o mesmo quadro, com o campo do caminho e a árvore de pastas.
- [ ] **Passo 4:** PASS e o `test_surface_dialogs.py` inteiro. **Passo 5:** conferência visual com `?dialogo=` ao lado e commit `Lote 3: diálogos HUD`.

### Tarefa 11: Lote 3 — Carregamento e Saúde do PC

**Arquivos:** modificar `therion/interface/launcher.py` (`Splash`, `StepBar`) e `therion/interface/mini_orb.py` (`_Panel`); teste em `tests/test_mini_orb.py` e `tests/test_tema_hud.py`.

**Interfaces:**
- Produz:
  - `class SegmentBar(QWidget)` em `mini_orb.py` com `set_value(fraction: float | None)`. São 20 segmentos, âmbar quando `fraction >= .85` e todos apagados quando `None`.
  - `health_title(reading) -> str`, que devolve `'DISCO C: QUASE CHEIO!'` quando o disco C está a 85% ou mais, ou `''`.

- [ ] **Passo 1: testes**

```python
def test_barra_de_20_segmentos_fica_ambar_aos_85():
    bar = SegmentBar(); bar.set_value(.91); assert bar.lit == 18 and bar.tone == 'amber'
    bar.set_value(.61); assert bar.lit == 12 and bar.tone == 'accent'
    bar.set_value(None); assert bar.lit == 0

def test_titulo_avisa_disco_cheio():
    assert health_title({'c_free': 10*GB, 'c_total': 111*GB}) == 'DISCO C: QUASE CHEIO!'
    assert health_title({'c_free': 50*GB, 'c_total': 111*GB}) == ''

def test_leitura_parcial_mostra_lendo(app):
    p = _Panel(); p.show_reading({}, partial=True); assert p.bars['ram'].lit == 0 and 'lendo…' in p.rows['ram'][0].text()

def test_carregamento_tem_4_etapas_com_tempo(app):
    s = Splash(); assert [b.name for b in s.steps.bars] == ['Serviços', 'Voz', 'IA', 'Interface']
    s._go_step(2); assert s.total_label.text().endswith('etapa 3 de 4')
```

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** implementar.
  - Saúde do PC: `_Panel` vira `HudFrame` com `SegmentBar`, a lista "Quem mais usa" e os botões "Liberar espaço rápido" e "Abrir Therion". "Abrir Therion" usa o `on_open_main` que já existe. "Liberar espaço rápido" apaga só os temporários do próprio Therion (`%LOCALAPPDATA%\Therion\cache`); se não houver nada seguro para apagar, o botão fica desligado com tooltip. *Confirmar com o Marcus antes de ligar esse botão a qualquer limpeza fora da pasta do Therion.*
  - Carregamento: `Splash` mostra a orbe, `LogoMark` + THERION, a frase, as 4 barras com o tempo de cada etapa e o tempo total.
- [ ] **Passo 4:** PASS, `test_mini_orb*.py` e o launcher abrindo de verdade (`Iniciar Therion.cmd`). **Passo 5:** conferência visual com `?tela=carregando|mini` e commit `Lote 3: carregamento e Saúde do PC`.

### Tarefa 12: Lote 3 — Modo compacto, modo de jogo e ícones

**Arquivos:**
- Modificar: `therion/interface/dashboard.py` (`set_compact`, `sync_compact`)
- Modificar: `therion/interface/design_system.py`, com `game_palette(on: bool)` que troca `accent` por `#ff4d64`
- Criar: `scripts/gerar_icones.py`, que gera `therion/assets/therion-orb.ico` (16, 24, 32, 48 e 256) e `therion-icon.png` com `paint_logo(simple=True)`
- Teste: `tests/test_tema_hud.py`

- [ ] **Passo 1: testes**

```python
def test_compacto_mostra_o_essencial(window):
    d = scene(window); d.set_compact(True); QApplication.processEvents()
    assert window.size().width() == 420
    for w in (d.compact_header, d.composer, d.mute_button, d.compact_shortcuts): assert w.isVisible()
    assert not d.nav.isVisible() and not d.day_card.isVisible()
    d.show_confirmation_preview(); assert d.compact_wait_strip.isVisible()

def test_modo_de_jogo_troca_ciano_por_vermelho(window):
    d = scene(window); window._set_game_mode(True)
    assert '#ff4d64' in d.styleSheet().lower() and '#3fd8ff' not in d.styleSheet().lower()
    assert d.logo.property('game') is not True   # o símbolo mantém as cores

def test_icone_tem_os_tamanhos():
    sizes = {s.width() for s in QIcon('therion/assets/therion-orb.ico').availableSizes()}
    assert {16, 24, 32, 48} <= sizes
```

`window._set_game_mode` é o método que hoje liga o modo de jogo; use o nome real (`grep -n "def .*game" therion/interface/desktop.py`).

- [ ] **Passo 2:** FAIL.
- [ ] **Passo 3:** implementar.
  - Compacto: cabeçalho com `LogoMark`, ⤢, – e ×; orbe; linha de estado; chat com mutar; faixa âmbar "! AGUARDA" com Sim e Não ligados a `approve_proposal` e `discard_proposal`; atalhos Agenda, Tarefas e E-mails com contadores.
  - Jogo: aplica `game_palette` no QSS. A faixa de confirmação continua âmbar.
  - Ícones: rodar `scripts\gerar_icones.py` e conferir na barra de tarefas e na bandeja.
- [ ] **Passo 4:** PASS e a suíte de interface inteira. **Passo 5:** conferência visual com `?tela=compacto|jogo|icones` e commit `Lote 3: compacto, jogo e ícones`.

### Tarefa 13: Conferência final

- [ ] Rodar a suíte inteira: `.venv\Scripts\python.exe scripts\test-v4.py tests -q`. Esperado: tudo passa, ou só as falhas que já existiam antes do ramo (comparar com `git stash` no `orbe-modo-jogo`).
- [ ] Abrir o app real e passar por todas as telas nos 3 tamanhos, mais o compacto e o jogo, no segundo monitor. Medir a orbe em 60 FPS com 0, 1 e 2 janelas abertas.
- [ ] Conferir os atalhos Esc, Ctrl+Tab, Ctrl+W, Ctrl+F e F11.
- [ ] Mandar prints ao Marcus e pedir o "ok" para o merge (skill `juntar-ramo-therion`).
