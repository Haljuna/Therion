# Therion — todas as telas no tema HUD (Modelo A V3)

Data: 27/11/2026 · Estado: **para conferência do Marcus** · Nada implementado no app ainda.

## Por que

Marcus quer a interface do Therion com cara de assistente de filme, no estilo Jarvis, sem copiar nenhuma interface existente. O painel principal já foi desenhado e aprovado em HTML. Agora todas as outras telas precisam seguir o mesmo tema, para o app inteiro parecer uma coisa só. Primeiro Marcus confere os modelos visuais; só depois a mudança vai para o código Qt.

## Referências aprovadas (em `tmp/jarvis-modelos-2026-11-27/`)

- `modelo-a-v3-orbe-atual.html` — painel principal aprovado: menu à esquerda, orbe HUD atual no centro, mini chat "Conversa ao vivo", coluna direita (Agenda de hoje + Minhas tarefas, Sistema, Aguardando confirmação), chat discreto embaixo da orbe com o botão de mutar, engrenagem discreta no canto, brilho âmbar que respira no estado "Aguardando você".
- `simbolos-orbita.html`, variação 2 — o símbolo: hexágono com uma esfera de pontos e duas órbitas.
- `prototipo-telas.html` — protótipo clicável das telas dos lotes 1 e 2, com os diálogos do lote 3.
- `prototipo-lote3.html` — telas do lote 3 fora do painel: carregamento, modo compacto (normal e jogo), mini orbe com Saúde do PC e ícones (`?tela=`).

## Metas, não metas e o que seria fracasso

- **Metas:** todas as telas no mesmo tema. Nenhuma função atual se perde. A orbe continua a 60 FPS. O que o Therion está fazendo, o que só sugere e o que espera o "sim" do Marcus fica sempre visível.
- **Não metas:** criar funções novas, exceto as já aprovadas no painel (mutar o microfone, mini chat e a linha do que ele está fazendo). Trocar a orbe ou a voz. Mudar regras de autonomia ou permissões.
- **Fracasso, mesmo funcionando:** a aparência esconder uma confirmação pendente; telas lentas ou com a orbe travando; perder atalhos (Esc, Ctrl+Tab, Ctrl+W, Ctrl+F, F11); texto pequeno demais para ler.

## Estrutura escolhida: janelas HUD por cima da cena

Abordagens consideradas:

- **A · Janelas HUD por cima da cena (escolhida).** Cada seção abre como janela flutuante, que se arrasta, recolhe e fecha. A orbe desliza para a esquerda e encolhe. É como o app já funciona (`ScenePanel` + `SceneWorkspace`), então a troca é sobretudo de visual, com pouco risco.
- B · A seção toma o centro e a orbe vira um selo pequeno. Foi descartada: mostra uma tela por vez e muda a estrutura do app.
- C · Misto. Foi descartada: dois comportamentos para aprender e manter.

Regras de arrumação (como no protótipo):

- Com 1 janela normal, ela fica à direita do centro, até 62% da largura, e a orbe vai para a esquerda em 78% do tamanho.
- Janelas largas (E-mails) ou duas janelas ocupam todo o centro, e a orbe fica apagada atrás (16%).
- No máximo 2 janelas por vez no centro; abrir uma terceira fecha a mais antiga. *Decisão minha; o app hoje permite mais. Dá para mudar.*
- Clicar de novo na seção da janela da frente fecha a janela. "Núcleo" fecha todas.
- Atalhos mantidos: Esc fecha a da frente, Ctrl+Tab alterna, Ctrl+W fecha e Ctrl+F abre Conversas com a busca.
- O chat discreto e a linha de estado continuam embaixo, por cima de tudo.

## Sistema visual (vale para todas as telas)

- **Cores:** fundo `#0a1118` com grade fina; linhas `#2a3f4e`; texto `#dbe7ef`; apagado `#9fb7c7` e `#3b5160`; destaque ciano `#3fd8ff`; âmbar `#ff9a3c` (aguardando você, prazo hoje, prévia); amarelo `#ffd25a` (fala do Marcus); verde `#5fe3a1` (serviço ok); vermelho `#ff5a5a` (erro). A orbe mantém as cores de `hud_style.py`.
- **Letra:** Bahnschrift para a interface e Consolas para números, horas e códigos. Títulos em caixa alta com espaçamento largo.
- **Formas:** cantos cortados (chanfro de 8 a 16 px), traço ciano de 60 a 90 px no topo de cada quadro, marca de canto no pé direito das janelas.
- **Peças:** botão (normal, principal ciano, âmbar, fantasma, pequeno), campo com linha embaixo, abas com sublinhado ciano, seletor segmentado, caixinha quadrada, chave liga/desliga quadrada, ponto de saúde, etiqueta (pill), cartão, linha de lista e contador no menu.
- **Janela HUD:** título em caixa alta + subtítulo apagado, botões "–" (recolher) e "×" (fechar). Arrasta pelo título e entra deslizando da direita em 220 ms.

## As telas

### Lote 1 · seções do menu (prontas no protótipo)

- **Início / Núcleo:** é o painel aprovado. Na coluna direita, o primeiro cartão junta **Agenda de hoje** (compromissos com hora) e, logo abaixo no mesmo cartão, **Minhas tarefas** (caixinha para concluir, prazo em etiqueta, âmbar quando é hoje; rodapé "1 para hoje · 3 nos próximos dias"). Cada título tem o seu botão à direita, no lugar do contador: "Ver agenda ›" abre a janela Agenda e "Ver tarefas ›" abre a janela Tarefas. *Aprovado pelo Marcus (modelo 3, entre 3 opções).* O menu perde "Ferramentas", que estava vazia (tudo dela já está em Configurações). Agenda, Tarefas e E-mails ganham contadores. No cabeçalho entram, discretos, lupa (Ctrl+F), modo compacto, tela cheia, minimizar e sair.
- **Conversas:** busca na conversa atual, que destaca e filtra; "Sessões anteriores" (abre a janela do lote 2) e "Limpar". Histórico com rótulo VOCÊ em amarelo e THERION em ciano, horário, e uma linha de ação embaixo da resposta ("◇ consultou Agenda · 4 eventos"). No rodapé, total de mensagens e "Ir para o mais recente".
- **Agenda:** ‹ data ›, "Hoje" e ↻; linha do tempo por hora com a marca AGORA, e compromissos passados apagados. Cartão âmbar "Prévia aguardando você" com Confirmar/Cancelar; cartão "E-mails recentes" com "Ver caixa"; rodapé com o estado da conexão do Google Agenda. Quando a agenda não está conectada, o botão "Conectar Google Calendar" entra no lugar da linha do tempo.
- **Tarefas:** "Nova tarefa"; abas Salvas / Da conversa, esta com a nota "temporárias, apagadas ao limpar ou encerrar"; caixinha quadrada, prazo em etiqueta (âmbar quando é hoje) e concluída riscada; "Concluir / reabrir" e "Atualizar".
- **E-mails (janela larga):** filtros Essenciais / Caixa de entrada / Não lidos / Todos com contagem; lista com ponto de não lido e "Carregar mais"; leitor com modo Leitura limpa / Completa / Original, anexos e Anterior/Próximo. Atualiza a cada 30 s; "Atualizar" e "Configurar Gmail". Abaixo de 900 px, vira lista ou leitor, com "← Voltar à lista".
- **Conhecimento:** cartões das fontes autorizadas com estado; campo "O que deseja consultar…" com "Consultar fontes", "Estado da memória" e "Revisões disponíveis" (contador âmbar); "Consultas recentes". *O histórico de consultas recentes é novo; tiro se não quiser.*
- **Configurações (pela engrenagem):** menu interno com Ferramentas (cartões para Capacidades, Autonomia, Propostas pendentes, Procedimentos e Detalhes da tarefa), Aparência, Voz e modelo, Integrações e Diagnóstico, que mostra os pontos de saúde que hoje ficam na pílula do cabeçalho.

### Lote 2 · janelas grandes (prontas no protótipo)

- **Conversas anteriores** (abre por "Sessões anteriores" em Conversas): busca no histórico autorizado, lista de sessões com data e prévia, e as ações Reabrir, Exportar, Excluir conversa e Excluir histórico. As exclusões ficam em âmbar e sempre pedem confirmação.
- **Capacidades** (abre pelo cartão em Configurações, por "Configurar Gmail" e por "Permissões"; o cartão "Propostas pendentes" abre direto na aba Propostas; abas com sublinhado): *Capacidades* — cartões Documentos, Navegador e Gmail, com estado e botão; *Histórico*; *Propostas* — a proposta em âmbar, com o tempo restante dos 5 minutos, "Confirmar esta operação", "Parar" e "Abrir arquivo".
- **Autonomia:** menu interno com Aplicativos, Rotinas, Memória técnica e Evidências e Windows. Uma faixa âmbar fixa no topo quando há pausa global ou resultado novo. Os cartões abrem e fecham. Cada aplicativo mostra o ícone do próprio programa (lido do .exe no PC; sem ícone, um quadrado com a inicial), "Sem confirmação" em destaque âmbar, e uma bolinha que liga e desliga com um clique: ligada fica verde com um brilho discreto que pulsa devagar; desligada fica apagada, o aplicativo fica apagado e o Therion não o abre. Rotinas mostram o próximo horário. Memória técnica lista o que ele aprendeu, de onde veio e "Esquecer". Evidências e Windows junta as provas das últimas operações e as chaves do que ele pode fazer no Windows. *Abre largo, como E-mails.*
- **Procedimentos técnicos** (abre largo): lista à esquerda; à direita, os campos do procedimento em blocos (Objetivo, Pré-condições, Passos numerados, Como verificar); ações embaixo, com Ativar, Pausar e Desativar como seletor de estado.
- **Janelas de dentro da Autonomia:** Aplicativos encontrados (grade de blocos com caixinha, ícone do programa e contador de selecionados), Revisar aplicativos (cada um com "Pede confirmação / Sem confirmação"; o "Sem" fica âmbar), Configurar rotina (nome, horário, dias, o que fazer, pedir confirmação antes) e Resultado da operação (✓ grande, o que foi feito passo a passo e o que ficou pendente em âmbar). Abrem ao lado da Autonomia, dividindo o centro.

### Lote 3 · diálogos, sistema e flutuantes (prontos no protótipo)

- **Diálogos internos:** caixa HUD no centro, com fundo escurecido, selo em hexágono (? pergunta, ! atenção, i aviso, × erro, ▤ escolher pasta) e botões no pé, o principal à direita. Os que apagam ou mudam permissões são âmbar e repetem numa faixa "Vai apagar: …" o que vai acontecer e se dá para desfazer. Erro é vermelho, mostra a causa em letra de código e oferece "Tentar novamente". Escolher pasta usa o mesmo quadro, com campo do caminho e árvore de pastas. Esc ou clique fora fecha (vale como Cancelar). Exemplos no protótipo: excluir conversa, excluir histórico, excluir rotina, descartar mudanças, aparência salva, erro ao ligar o navegador e escolher pasta.
- **Faixa de confirmação na cena:** a "Confirmação necessária" e a barra de proposta passam a usar o quadro âmbar da coluna direita. Quando há pendência, a orbe já respira em âmbar.
- **Tela de carregamento:** a orbe HUD no centro, o símbolo e THERION, a frase do que está carregando, as quatro etapas (Serviços, Voz, IA, Interface) como barras que acendem, com o tempo de cada uma, e o tempo total com "etapa N de 4".
- **Mini orbe e "Saúde do PC":** a mini orbe continua igual. O painel abre ao lado dela como quadro HUD com barras de 20 segmentos (RAM, VRAM, memória virtual, disco C), âmbar a partir de 85% e um aviso âmbar no título; "quem mais usa"; "Liberar espaço rápido" e "Abrir Therion".
- **Modo compacto (420×640, segundo monitor):** símbolo e THERION com ⤢ (painel completo), – e ×; orbe; estado; chat discreto com mutar; faixa âmbar "! Aguarda" com Sim/Não quando há confirmação pendente; três atalhos com contadores. No modo de jogo, o que é ciano vira vermelho, inclusive o núcleo, as órbitas e a moldura da orbe; o símbolo continua nas cores dele.
- **Bandeja do sistema:** o menu do Windows não muda de visual. Só passa a mostrar o novo ícone.
- **Ícones de app (16 a 48 px):** versão simplificada do símbolo: esfera lisa com brilho no lugar dos pontos, hexágono mais grosso e, em 16 px, só uma órbita. Conferida em fundo escuro, fundo claro, barra de tarefas e bandeja.

## Como implementar no app (após a aprovação)

Por camadas, para cada etapa já mudar o app inteiro e poder ser testada:

1. **Tema:** trocar as cores e o QSS de `design_system.py` (`COLORS`, `COMPONENT_STYLE`, `PANEL_STYLE`), `surface_dialogs.py` (`SURFACE_STYLE`) e `autonomy_widgets.py` (`PANEL_STYLE`) pelo sistema visual acima. Isso já leva o visual a quase todas as janelas e diálogos.
2. **Quadro HUD:** cantos cortados e traço ciano em `ScenePanel` e `_TitleBar` (`workspace.py`), e nos cartões (`GlanceCard`, `ExpandableRow`, `GalleryTile`).
3. **Estrutura do painel:** menu à esquerda com nomes (hoje fica à direita, só com ícones), mini chat, coluna direita, chat discreto embaixo da orbe com o botão de mutar, engrenagem, símbolo novo e regras de arrumação da orbe (`dashboard.py`, `_arrange_scene`).
4. **Orbe:** brilho âmbar que respira no estado "aguardando" (`orb_renderer.py`, no mesmo ponto em que o modo de jogo troca o `CORE`); a linha do que ele está fazendo.
5. **Telas do lote 1**, depois **lote 2**, depois **lote 3**, cada uma comparada com o protótipo.

Cada etapa: testes existentes passando, conferência visual no app aberto (1920×1080, 1440×900 e 960×640) e a orbe medida em FPS.

## Decisões que tomei e que você pode mudar

- "Ferramentas" sai do menu.
- No máximo 2 janelas ao mesmo tempo no centro.
- E-mails abre largo e apaga a orbe atrás.
- "Consultas recentes" em Conhecimento é novidade.
- Diagnóstico passa a ser uma página de Configurações.
- A coluna direita (Agenda de hoje + Minhas tarefas, Sistema, Confirmação) fica sempre visível, mesmo com janelas abertas.
- Autonomia e Procedimentos abrem largos; as janelas de dentro da Autonomia abrem ao lado dela.
- Memória técnica com "Esquecer" em cada item.

## Fica para quem implementar

Tamanhos exatos de fonte e espaçamento no Qt, as animações possíveis em QSS e QPainter, e como dividir o trabalho em commits.
