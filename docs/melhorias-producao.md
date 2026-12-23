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
| S11 | Constantes escolhidas sem material real: janela de 0,6 s, contraste de 10 dB, `nearThreshold` de 3 dB e giros de olho de 30° e 25°. | Conferir com os brutos e ajustar. | `speakers.py`, `gaze.py` | S5 |
| S16 | Um `output` relativo no `edit.json` parte da raiz do repositório, não da pasta do `edit.json`, e o vídeo pode cair onde ninguém espera. Está documentado, mas surpreende. | Resolver a partir da pasta do `edit.json`, com aviso quando o arquivo já existir no lugar antigo. Muda o comportamento: decidir antes. | `verticalad/scripts/montagem/build.py` | resposta do usuário |

### Clipes verticais de live

Pedido de 22/12/2026, a partir do relatório do repositório Content Creation (`Relatórios do ClipForge/2026-12-22 - Clipes
verticais de live no ClipForge.md`), que tem as evidências, os sete clipes de referência e os documentos de montagem. O
usuário aprovou o da vovó. Os números de linha do relatório são do commit 42b252d; ele não rodou o aplicativo.

Em ordem de prioridade. Tudo entra como campo opcional ou versão nova: documento e revisão gravados não mudam.

| # | O que falta | O que fazer | Pronto quando | Arquivos |
|---|---|---|---|---|
| S37 | Partes da live longa e das telas novas que só um uso de verdade confirma: baixar um intervalo com o yt-dlp, arrastar a janela com o dedo num celular e o motivo da espera nas telas da sequência. | Conferir na primeira live autorizada: pedir de 60 a 90 s e ver o começo do arquivo. | O arquivo começa no segundo pedido e a janela segue o dedo. | `YoutubeDownloadService.cs`, `frontend/src/` |
| S38 | Importar só um intervalo existe para link, não para arquivo local: legendar meio minuto de uma live de três horas transcreve a live inteira. | Intervalo no projeto de arquivo local, sem copiar a fonte, com a transcrição só dele. | O texto e os tempos do intervalo batem com os da transcrição inteira. | `LocalSourceImporter.cs`, `TranscriptionAudioCache.cs` |
| S39 | O clipe e a sequência não aceitam música: a trilha entra depois, fora do ClipForge. | Trilha local por baixo da fala, com volume e entrada escolhidos pela pessoa, na prévia e no render. | A prévia e o vídeo final têm a mesma trilha. | `SequenceAssembler.cs`, `frontend/src/` |

### A conferir com trabalho real

Entre parênteses, a data e o resultado do que já se conferiu; linha sem data nunca foi conferida. O que passou por inteiro sai.

- MVP numa produção real: as decisões humanas foram feitas sobre fixtures sintéticas. Pronto quando uma produção real
  exportar o ZIP com a aprovação do usuário registrada.
- Pacote do vidIQ vindo de uma conta real.
- Paridade em 30, 60 e 120 min, uma duração por vez, com a máquina livre, cerca de 1 h 30 (21/12: passou em 1 e 5 min):
  `CLIPFORGE_NARRATIVE_PARITY_MINUTES` e `CLIPFORGE_NARRATIVE_PARITY_OUT`, com
  `run_tests.py api -- --filter FullyQualifiedName~NarrativeParity`.
- Primeira abertura do app com o banco real: cinco migrações na mesma vez (23/12: passaram em bancos temporários). Conferir a
  cópia `...-before-20261222005213_AddEditorActivity-...db` em `data/database/backups/`.
- O painel «Tempo de edição» na timeline narrativa e na primeira edição de um corte promovido (22/12: visto só na sequência).
- Espera do 429 com resposta real dos provedores (21/12: passou com respostas simuladas).
- `captions.joinShort` num vídeo real (22/12: só em testes); aviso de sapato perdido numa gravação em que isso aconteça
  (22/12: só simulado).
- Limitador do volume de clipes com fala real (23/12: com som sintético e muito pico, −14,9 LUFS para um alvo de −14).
- A escolha de aparência na tela de candidatos e o aviso de pico na tela de volume (23/12: só tipos e lint).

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
