# Produção: o que falta

Só o que ainda não foi implementado na produção narrativa, nos anúncios verticais e nos clipes de live. O que está pronto está descrito em
`docs/index.html#producao-narrativa` e `#composicoes-verticais` e na Skill `clipforge-vertical-ad`; as decisões do
usuário, em `docs/pendencias.md`. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum,
apague o arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número: um número que falta já
foi feito ou descartado.

## Itens em aberto

### Dependem do usuário

As perguntas estão em `docs/pendencias.md`.

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S1 | Padrão do navegador nos vídeos novos. | Se ele aprovar o software, a autoria escreve `"browser": "software"` no `overlay` dos vídeos novos. A regra «sem o campo é GPU» não muda. Rodar antes um build completo, com áudio. | documentos novos, `scene3d/author/`, Skill do anúncio |
| S2 | Teste vivo de Pexels e Pixabay. | Com as chaves no ambiente, rodar o teste e revisar as respostas gravadas como fixtures novas. | `VisualAssetLiveProviderTests.cs` |
| S3 | Primeira medição do editor. | Ler o painel «Tempo de edição» depois de um corte real. Os itens S6 e S7 dependem desse número. | nenhum |
| S4 | Olhar para a câmera. | Se ele autorizar o MediaPipe: `gaze.py --install --accept-metrics`, conferir a lista de pacotes (o `opencv-contrib-python` 5.1 é versão maior nova) e calibrar com 5 palavras olhando e 5 não. O instalador e o `gaze_worker.py` nunca rodaram com o pacote real. | `gaze.py`, `gaze_worker.py` |
| S5 | Material de 30/11: brutos, IRISAC 003 aprovado e pasta da Shiva. | Com ele: comparar os limites de fala (`speakers.py` com e sem `--no-refine`); `review.py --summary` da Shiva; quadros 481 a 486 do IRISAC 003; ingestão e cor do 4K60 real (`CLIPFORGE_VA_RAW4K60` só aceita o sintético). | nenhum |
| S26 | Endereço no fim dos vídeos. Os `brand.json` da AtomX, Cygana e Shiva Labs e o documento de identidade já usam `lotussquad.com/<braço>` (30/11), com domínio próprio só no IRISAC; Pixel e IRISAC não têm o endereço no `brand.json`. | Com a confirmação dele, escrever o endereço da Pixel e do IRISAC e usar o mesmo em todo fecho novo. | `skills/clipforge-vertical-ad/brands/`, `docs/identidade-animacao-lotus.md` |
| S27 | Sobretítulo da Pixel: «Terceirização de T.I.» (site) ou «Suporte de T.I.» (manual). | Gravar o escolhido na marca e usar nos vídeos novos. | `skills/clipforge-vertical-ad/brands/pixel/`, `docs/identidade-animacao-lotus.md` |
| S28 | Desenho do fluxo de ar (`Scenes.airflow`): pronto, à espera da resposta. | Se aprovado, nada muda; se não, versão nova do desenho. | `verticalad/template/scenes/airflow.js` |
| S29 | Regras da produção narrativa ainda sem decisão: duração e nicho do canal piloto, catálogo e licença da música de fundo, por quanto tempo guardar assets baixados, caches de modelo, `agentRunId` e trilha de auditoria, limite mensal de créditos do vidIQ e aviso de conteúdo sintético e de voz gerada. | Decidir junto do MVP e então: limpeza com prazo e confirmação, limite de créditos no importador e o aviso como campo do pacote editorial. | API de produção, `#dados`, `#producao-narrativa`, Skills da produção |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S6 | O tempo depois do último evento da sessão não conta (até 60 s), e tocar o vídeo original também não. | Evento de fechamento e ligação do player, só se a medição mostrar que importa. | `frontend/src/editorActivity.ts` | S3 |
| S7 | Corte criado por intervalo avulso fica com origem desconhecida: a tela e um script fazem o mesmo pedido. | Gravar quem criou o corte, numa coluna nova. | API e banco | S3 |
| S9 | A mixagem narrativa fica abaixo do alvo de −16 LUFS quando as vozes variam muito: −19,5 em 1 min e −17,8 em 5 min, numa fixture com 20 dB de variação. | Medir com uma narração real antes de decidir por duas passadas, que mudam o som das próximas peças. | `NarrativeRenderer.cs` | narração real |
| S10 | O motivo da espera só aparece no job de trilha. Render, transcrição, narração e animação mostram só «Na fila». | Usar `JobWaitReasons.Read` em `/api/jobs/{id}` e nas listas dessas telas. | `JobEndpoints.cs`, telas do frontend | nenhuma |
| S31 | Na tela da publicação dá para mudar o título de um capítulo, mas não criar, mover nem apagar: só pela API. | Botões no painel. | `frontend/src/ProductionPublicationPanel.tsx` | nenhuma |
| S32 | A miniatura do pacote sai sempre em 1280 × 720, mesmo em vídeo vertical. | Tamanho pelo formato do vídeo. | `PublicationArchive.cs` | nenhuma |
| S33 | A duração prevista do roteiro em português usa o ritmo de uma voz só. | Ritmo por voz. | `EnglishScriptValidation.cs` | nenhuma |
| S34 | O `musicgen.py` do anúncio tem três climas; o carrossel já aceita clima próprio por arquivo (`trilha_clima.py`). | `--mood-file`, com uma chave de família no lugar das comparações com o nome do clima; os três de fábrica saem iguais. | `verticalad/scripts/trilha/musicgen.py` | nenhuma |
| S35 | Os últimos 0,08 s do `mix.wav` do anúncio às vezes saem em silêncio entre dois builds iguais. Já era assim antes de 23/12; a causa não foi procurada. | Achar a causa e repetir o build com a cauda igual. | `verticalad/scripts/montagem/build.py` | nenhuma |
| S36 | Pacote de publicação com narração sintética e sem o aviso ao público (`disclosure`) não acusa nada. | Um item em `warnings`; quem decide continua sendo o usuário. | `PublicationService.cs` | nenhuma |
| S11 | Constantes escolhidas sem material real: janela de 0,6 s, contraste de 10 dB, `nearThreshold` de 3 dB e giros de olho de 30° e 25°. | Conferir com os brutos e ajustar. | `speakers.py`, `gaze.py` | S5 |
| S16 | Um `output` relativo no `edit.json` parte da raiz do repositório, não da pasta do `edit.json`, e o vídeo pode cair onde ninguém espera. Está documentado, mas surpreende. | Resolver a partir da pasta do `edit.json`, com aviso quando o arquivo já existir no lugar antigo. Muda o comportamento: decidir antes. | `verticalad/scripts/montagem/build.py` | resposta do usuário |

### Clipes verticais de live

Pedido de 22/12/2026, a partir do relatório do repositório Content Creation (`Relatórios do ClipForge/2026-12-22 - Clipes
verticais de live no ClipForge.md`), que tem as evidências, os sete clipes de referência e os documentos de montagem. O
usuário aprovou o da vovó. Os números de linha do relatório são do commit 42b252d; ele não rodou o aplicativo.

Em ordem de prioridade. Tudo entra como campo opcional ou versão nova: documento e revisão gravados não mudam.

| # | O que falta | O que fazer | Pronto quando | Arquivos |
|---|---|---|---|---|
| S18 | A Edição não destaca a palavra falada, e trocar uma palavra no corte perde o tempo de todas. Fonte desconhecida vira Arial sem aviso. | Legenda com palavras e tempos próprios; texto exibido separado do transcrito; estilo «só a palavra atual» com cor e escala; máximo de palavras por bloco; posição por trecho; uma fonte pesada; aviso de fonte que não existe. O tempo continua vindo da transcrição. | No máximo uma palavra em destaque por quadro; trocar o texto exibido mantém o tempo; a medição de legibilidade continua valendo. | `SequenceDocument.cs`, `SequenceAss.cs`, `CaptionStyles.cs`, `SequenceFonts.cs`, `TranscriptService.cs` |
| S19 | Montar um clipe pede mais de 80 operações com ids e quadros à mão, e o lote aceita 50. | Um documento de montagem (fonte, trechos em segundos, layout por trecho, legendas, título, volume), compilado para uma revisão da sequência atual. Layouts: `cheio`, `dividido` e `camera-jogo`. Sem segundo renderizador: o `SequenceRenderPlan` continua único. É contrato novo. | Uma chamada de prévia e uma de aplicação montam o equivalente a `montagem-nabo.json`; o erro aponta trecho e campo; repetir o pedido não duplica nada. | sobre `SequenceAssembler`, rota própria, `#contratos` |
| S22 | O envio copia a fonte inteira para o projeto, não dá para baixar só um intervalo e a única limpeza é apagar o projeto. | Usar arquivo local sem copiar; baixar só um intervalo; «guardar trechos e liberar a fonte», com margem, conferência, confirmação e o tamanho liberado. A sequência é presa ao SHA-256 do original: gravar a correspondência de tempo, não só trocar o caminho. | Uma live de 3 h vira trechos curtos, e os clipes já feitos exportam de novo a partir deles. | `Program.cs`, `JobQueue.cs`, `SequenceService.cs`, `ProjectDeletionService.cs`, `#dados` |
| S23 | O reenquadramento assistido propõe uma posição parada e não enche a tela. | Propor pontos no tempo, sempre com a tela cheia. Depende da S17. | Num giro rápido, marca o trecho para revisão em vez de perder a pessoa em silêncio. | `SequenceReframing.cs` |
| S25 | Não há Skill para clipe de live: `clipforge-clip-producer` e `clipforge-end-to-end` levam ao corte com faixa desfocada. | Skill curta que usa o documento único, com o enquadramento e o estilo vindos do pedido. Depende das S17 a S20. | Um agente faz um clipe como os de referência sem script próprio. | `skills/`, `AGENTS.md` |
| S30 | Os pontos do recorte que se move são uma lista de números, muito longa com 30 pontos. | Arrastar a janela sobre o vídeo. | A pessoa ajusta um ponto sem digitar número. | `frontend/src/SequenceFramingFields.tsx` |

### A conferir com trabalho real

- MVP numa produção real: as decisões humanas foram feitas sobre fixtures sintéticas. Pronto quando uma produção real
  exportar o ZIP com a aprovação do usuário registrada.
- Pacote do vidIQ vindo de uma conta real.
- Paridade em 30, 60 e 120 min, uma duração por vez, com a máquina livre (cerca de 1 h 30):
  `CLIPFORGE_NARRATIVE_PARITY_MINUTES` e `CLIPFORGE_NARRATIVE_PARITY_OUT`, com
  `run_tests.py api -- --filter FullyQualifiedName~NarrativeParity`.
- Primeira abertura do app com o banco real: duas migrações na mesma vez. Conferir a cópia
  `...-before-20261222005213_AddEditorActivity-...db` em `data/database/backups/`.
- O painel «Tempo de edição» na timeline narrativa e na primeira edição de um corte promovido.
- Espera do 429 com resposta real dos provedores.
- `captions.joinShort` num vídeo real; aviso de sapato perdido numa gravação em que isso aconteça.
- Limitador do volume de clipes com fala real: só foi medido com som sintético. Com muito pico, para perto de −15 LUFS.
- Reenquadramento assistido num vídeo com rosto, depois do conserto do detector publicado.
- A escolha de aparência na tela de candidatos e o aviso de pico na tela de volume: só tipos e lint foram conferidos.

## O que fica de fora

- Publicação, analytics e otimização local seguem futuros. Fato para quando chegarem: a página de
  auditoria da YouTube Data API diz que o `videos.insert` de projetos não verificados deixou de ser
  forçado a privado (mudança datada de 02/11/2026; a referência do método ainda mostra a regra de
  2020). A regra do projeto não muda: upload privado ou não listado por padrão, com aprovação exata.
- Alinhamento forçado (wav2vec2) e separação de vozes por embedding: só se nível, tom e energia não
  bastarem. Pedem modelo novo.
- `chrome-headless-shell` com BeginFrame: o modo por software já repete os pixels.
- Lottie e outras bibliotecas de animação para as cenas do anúncio.
- Chamar vidIQ, Pexels ou Pixabay de dentro do render.
