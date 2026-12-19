# Melhorias da Produção

Plano de implementação a partir da pesquisa de 19/12/2026 sobre as pendências da área Produção
de `docs/pendencias.md` que não dependem do usuário: a produção narrativa (fases A a C) e os
anúncios verticais (fases D a I). A arquitetura está em `docs/index.html#producao-narrativa` e
`#composicoes-verticais`; os comandos do anúncio, na Skill `clipforge-vertical-ad`.
As decisões que ainda faltam estão no fim.

As fases J (gravação real), K (sombra de contato na etapa `base`) e M (palavra solta na
legenda) do `docs/melhorias-cenario-3d.md` já tocam o anúncio vertical e **não se repetem
aqui**; quando uma fase deste plano esbarra nelas, está dito. Nada aqui mexe nas declarações do
agendador (`job-resources.json`).

## O que a pesquisa concluiu

- **O desenho não precisa mudar.** Os itens são, quase todos, medição que falta, uma regra mais
  esperta num script que já existe, ou um teste que nunca rodou com material real.
- **Duas pendências já estão (parcialmente) resolvidas no código** e só pedem reconferência: o
  cache da transcrição por take (item 8 dos anúncios: `build.py` já cacheia as palavras pelo
  conteúdo da fonte, o intervalo e as hotwords, sem o texto da legenda), o detector de rosto
  opcional (item 11: `face.py` já usa o Haar do OpenCV quando há `cv2`).
- **Os dois itens «futuros» da narrativa (5 e 6) continuam futuros.** A pesquisa só deixou um fato
  novo, em «O que fica de fora».
- **A tabela de incertezas** (o que a pesquisa não conseguiu confirmar) está no relatório; as
  fases abaixo medem antes de escolher quando a escolha depende de um número.

### Itens que entram, sem pesquisa extra

| Item | O que é |
|---|---|
| Anúncios 5 | Roteiro de teste como usuário (cancelamento via HTTP, tiras de olhar, âncora da trilha, UNC, «Trocar legenda», `Idempotency-Key` com corpo diferente): automatizar o que der como teste de API e rodar o resto à mão, com o app de pé. |
| Anúncios 7 (parte) | Rodar a revisão automática da Shiva na regressão (nunca rodou): comando de fila, sem mudança de código. |
| Anúncios 8 | Reconferir com `build.py --plan`: mudar só a caixa ou a pontuação de uma legenda não pode pedir Whisper. Se confirmar, um teste de regressão e a baixa do item. |
| Anúncios 14 | Gerar a imagem de diferença dos quadros 481–486 entre o exemplo aprovado e o render atual para o usuário julgar; o ajuste vem depois do juízo dele. |

## Fases: produção narrativa

### Fase A: consultas autenticadas de Pexels, Pixabay e vidIQ

**Problema.** Os três só foram validados com fixtures, sem credencial. Falta saber se o conector
real se comporta como o contrato esperado e se respeita os limites de cada provedor.

**O que se sabe.**
- Pexels: 200 requisições por hora e 20.000 por mês por padrão, 429 ao passar; a API pede crédito
  visível ao Pexels e ao fotógrafo; relatos de terceiros (não confirmados no site) dizem que a
  emissão de chaves novas foi pausada.
- Pixabay: 100 requisições a cada 60 s por padrão; os resumos de terceiros falam em guardar a
  resposta por 24 h e não fazer hotlink permanente. Não achei a página oficial dos termos: conferir.
- vidIQ: não há API REST pública documentada; existe o servidor MCP deles (planos Free, Boost e
  Max, 5 créditos na maioria das consultas de pesquisa, gastos do mesmo saldo do app). O
  `clipforge.opportunity-import` v1 já recebe observações vidIQ com proveniência e custo.

**Soluções.**
1. *Só fixtures gravadas de chamadas reais.* Barato, sem credencial no teste; não pega mudança do
   provedor depois.
2. *Teste vivo opt-in* (variável de ambiente com a chave, uma consulta por provedor, resposta
   gravada como fixture nova): pega a divergência de formato e confirma o 429 e os cabeçalhos de
   limite. Custo: a chave do usuário.
3. *Chamar o vidIQ do runtime.* Recusada: quebra a regra de troca por arquivos versionados.

**Escolhida: 1 + 2, e o vidIQ só por arquivo.** O agente que tiver o conector vidIQ na sessão
grava as observações no pacote `opportunity-import` (campos de custo e proveniência já existem);
o ClipForge não chama o vidIQ.
- Cache da resposta de busca por 24 h (atende o Pixabay e poupa a cota do Pexels); a chave nunca
  entra na URL gravada nem no log (hoje o Pixabay a leva na URI: o cache usa a consulta sem a chave).
- O 429 já vira `asset_provider_quota`; acrescentar o tempo de espera quando o provedor o informar.
- Crédito do provedor gravado com o asset (Pexels exige), conferido contra o que a UI mostra.

| Parte | Muda? |
|---|---|
| Contrato | Não. `clipforge.sequence-broll-asset` v1 já tem créditos. |
| Persistência | Cache de busca em arquivo sob a pasta do app, descartável. |

Arquivos: `backend/src/ClipForge.Api/Services/VisualAssets/VisualAssetProviderService.cs`,
`VisualAssetServiceTests.cs`, `ProductionVisualAssetsPanel.tsx` (crédito visível), seção de
`#producao-narrativa`. Esforço: ~1 dia. **Depende do usuário** para a chave (Pexels pode estar
sem emissão) e para autorizar qualquer download de teste.

### Fase B: tempo ativo e intervenções do editor humano

**Problema.** O piloto vertical (Marco 0C) não registrou quanto tempo uma pessoa gastou nem
quantas vezes interveio. Sem isso não há como dizer se o fluxo poupa trabalho.

**Soluções.**
1. *Cronômetro manual.* Zero código, depende de a pessoa lembrar. Já falhou uma vez.
2. *Batimentos do editor com tempo ocioso.* O editor emite um evento por comando (já há comandos
   com desfazer e refazer) e por interação; o tempo ativo é a soma dos intervalos entre eventos
   menores que um limite de ocioso (60 s, configurável). É o desenho de ferramentas como WakaTime
   e ActivityWatch (batimentos + tempo ocioso).
3. *Gravação de tela.* Pesada, invasiva e inútil para contar intervenções.

**Escolhida: 2.** Os eventos ficam locais, por revisão da sequência: ativos, ocioso, nº de
comandos por tipo, nº de desfazer e de recusas de gate. O agente conta como intervenção o que
a pessoa muda depois de uma proposta do agente (operação aplicada por humano numa revisão cuja
origem é agente). Relatório por piloto em JSON e texto. Só eventos, nunca conteúdo de tela.

| Parte | Muda? |
|---|---|
| Contrato | Novo `clipforge.editor-activity` v1 (eventos agregados por sessão e por revisão). |
| Persistência | Tabela nova e aditiva; bancos antigos seguem válidos; migração com backup verificado. |

Arquivos: `frontend/src/ProductionTimelineEditor.tsx` e `EditingSequence.tsx` (emitir),
`backend/src/ClipForge.Api` (endpoint, tabela, relatório), `ClipForge.Api.Tests`, `#contratos`,
`#dados`. Esforço: ~2 dias. A medição em si exige uma pessoa editando um corte real: **o
usuário**. A fase só entrega o instrumento.

### Fase C: paridade de áudio, efeitos e composição em vídeo longo

**Problema.** O spike do editor mediu virtualização, navegação e seek, com proxies sintéticos. O
preview de aprovação e o render são o mesmo plano de FFmpeg (`#producao-editor`), mas ninguém
mediu se continuam iguais em 30, 60 ou 120 minutos: deriva de sincronia, nível de áudio, efeitos
e memória.

**Riscos já identificados no código e na literatura.**
- O render do narrativo normaliza com `loudnorm` de uma passada (`NarrativeRenderer.cs`, linha
  do `voice`). Num trecho de preview, o ganho que o `loudnorm` calcula é outro que no render
  inteiro. Para o nível bater, o preview e o render precisam usar o mesmo ganho medido na
  mixagem inteira (duas passadas, `linear=true`), não o ajuste dinâmico.
- `amix` sem a duração fixada e `apad` sem limite fazem o fim do áudio depender do `atrim`
  seguinte; relatos recentes de projetos que usam essa cadeia mostram duração inconsistente.
  Limitar com `apad=whole_dur=D` e `-t D`.
- A doc já escolhe render por chunks com GOP fechado para vídeo longo; falta medir a emenda.

**Soluções.**
1. *Teste de paridade por amostragem.* Uma fixture longa sem mídia (fontes `lavfi`: `testsrc2` e
   senoides, mais vozes sintéticas), compilada duas vezes (preview e render); em N instantes
   comparar o quadro (SSIM/PSNR) e em janelas de 10 s comparar RMS e LUFS (`ebur128`). Mede e
   pega regressão.
2. *Um compilador só, e um teste de igualdade do filtergraph.* Garante que os dois usam o mesmo
   plano, não que o resultado é igual.
3. *Render do preview na íntegra em tamanho menor.* Resolve o nível, custa o tempo de um render.

**Escolhida: 1 + o ganho único da mixagem de 2.** Primeiro medir (30 min, 60 min, 120 min),
depois decidir se o `loudnorm` precisa de duas passadas. Métricas gravadas num relatório
(`parity-report.json`) com tolerância declarada, em vez de «igual».

| Parte | Muda? |
|---|---|
| Contrato | Não, a menos que a medição peça o ganho gravado: nesse caso, campo aditivo no recibo do render. |

Arquivos: `backend/src/ClipForge.Api/Services/Timeline/NarrativeRenderer.cs`,
`ClipForge.Api.Tests/NarrativeRendererTests.cs` (teste longo atrás de uma variável de ambiente,
como o E2E de animação), `#producao-editor`. Esforço: ~2 dias, mais o tempo de máquina dos
renders longos (pela fila: Whisper primeiro, máquina depois).

## Fases: anúncios verticais

### Fase D: determinismo do render

**Problema.** O Chrome não é uma função pura de `t` (ruído ±1, até ~45 dB na tela final conforme a
sessão) e a mixagem do FFmpeg varia nos últimos ~0,15 s. Pronto quando dois renders seguidos
tiverem áudio idêntico e vídeo dentro de uma tolerância documentada.

**O que as pessoas fazem.**
- *Vídeo.* O padrão é o `chrome-headless-shell` com `HeadlessExperimental.beginFrame` e os
  parâmetros `--deterministic-mode`, `--enable-begin-frame-control` e
  `--run-all-compositor-stages-before-draw`, mais relógio virtual. Ressalvas das fontes: não
  funciona no `--headless=new` comum; no Windows muitos projetos caem no caminho de
  `Page.captureScreenshot`, mais lento; mesmo com tempo virtual, o `performance.now()` é
  granulado com jitter.
- *Áudio.* Limitar a duração (`apad=whole_dur`, `-t`), `-threads 1` nos codificadores,
  `-fflags +bitexact`/`-flags +bitexact` na saída, e comparar o hash do PCM antes do AAC.

**Soluções.**
1. *Medir e documentar a tolerância.* Rodar os mesmos 20 quadros duas vezes em três
   configurações (a atual; rasterização por software com `--disable-gpu`, `--disable-lcd-text`,
   `--font-render-hinting=none`; e `chrome-headless-shell` com BeginFrame) e comparar PSNR. A
   mais estável que couber no tempo de render vira o padrão.
2. *Trocar para BeginFrame já.* Mais determinístico no Linux; no Windows (a máquina do usuário) a
   vantagem é incerta e o custo é um navegador a mais, que pede download autorizado.
3. *Aceitar o ruído e fixar só o áudio.* O que o item pede no mínimo.

**Escolhida: 3 agora, 1 em seguida.** No áudio: fixar o fim das entradas em `total` (o trecho
`apad,atrim` de `build.py` e o `apad ... -shortest` do `mux_delivery`; o PCM é comparado antes
do AAC, porque o AAC acrescenta preenchimento próprio), e teste com dois renders do mesmo
trecho. No vídeo: a medição da solução 1 decide; só se nenhuma configuração do Chrome chegar à
tolerância é que se pede ao usuário o `chrome-headless-shell`.

| Parte | Muda? |
|---|---|
| Contrato | Não. A tolerância vai na Skill e no `#composicoes-verticais`. |

Arquivos: `skills/clipforge-vertical-ad/scripts/build.py` (cadeia de áudio, `mux_delivery`),
`renderer/frames.js` (flags), testes `test_build_music_endings.py` e um novo `test_determinism.py`.
Esforço: áudio ~0,5 dia; medição do Chrome ~1 dia. Toca o `build.py` no trecho de áudio e de
mux: combinar com quem mexe no agendamento e com a fase M do 3D (que mexe no agrupamento da
legenda, outro trecho).

### Fase E: limites de fala e ditado (`takes.py`, `speakers.py`, `review.py`)

**Problema (itens 7, 9 e 10).**
- `takes.py` sai com a primeira palavra colada ao início do intervalo: erro de borda do Whisper,
  que gera falso alerta.
- `speakers.py` erra o limite de frase do Whisper (ditado em 91,00 s; a energia diz 91,45 s), uma
  conversa de bastidor perto do limiar vira «apresentador» e roda em ~12 min para 99 s de bruto com
  a máquina carregada.
- `review.py` (`check_cut_edges`) usa só o envelope de energia do bruto e ignora o
  `speakers.json`.

**O que se sabe.** O erro médio de início de palavra do Whisper por atenção cruzada é da ordem de
dezenas de ms (um artigo mede ~41 ms contra ~16 ms de um alinhador CTC sobre o mesmo modelo), e
o primeiro trecho de um recorte é o pior caso: o modelo vê a fala começar no primeiro quadro. O
WhisperX resolve com um alinhamento forçado por wav2vec2, o que exige baixar um modelo.

**Soluções para a borda (item 9).**
1. *Contexto no começo.* Transcrever com 0,5 s de áudio real antes do intervalo e descartar as
   palavras que começam antes dele. Pouco código, sem modelo novo.
2. *Ajuste pela energia.* Puxar o início da primeira palavra ao começo da fala medido pelo
   envelope (`adlib.speech_edges`, que a `takes.py` já usa).
3. *Alinhamento forçado (wav2vec2).* O mais exato; modelo novo, com download autorizado, pinagem
   SHA-256 e mais GPU. Só se 1 + 2 não bastarem.

**Escolhida: 1 + 2.** Medida antes e depois sobre os raws de 30/11 (a lista de falsos alertas é
a régua).

**Soluções para o limite de frase (item 10).** Refinar cada limite da frase do Whisper para o
vale de energia mais próximo dentro de ±0,6 s (o caso 91,00 → 91,45 vira o teste); o limiar
ganha caso de teste com a conversa de bastidor; o tempo é medido por etapa (Whisper sem VAD,
nível, tom, movimento de boca) antes de otimizar, e a transcrição por região passa pelo cache de
palavras já existente. Separar vozes por embedding (ECAPA, do SpeechBrain) ou pelo pyannote
exigiria modelo novo (o do pyannote é fechado e pede token): fica de fora enquanto nível + tom +
movimento de boca derem conta; se um dia entrar, o ECAPA sem conta é o caminho.

**Soluções para o `review.py` (item 7).** Quando existe `speakers.json` do mesmo take, a decisão
«há ditado a X s da borda» usa as palavras rotuladas como fora de câmera; o envelope continua
como reserva e quando os dois discordam o item sai com os dois motivos. O caso «Shiva 001 R4 fim»
e os outros da fila `review/listen.json` viram testes.

| Parte | Muda? |
|---|---|
| Contrato | `clipforge.speaker-map` v1 recebe só campos aditivos (`refined`, `boundaryShiftMs`). |

Arquivos: `skills/clipforge-vertical-ad/scripts/takes.py`, `speakers.py`, `review.py`,
`adlib.py` (borda), testes `test_speakers.py`, `test_review.py`, `test_ingest.py`, fixtures com
áudio sintético. Esforço: ~3 dias. A fase não decide quais itens da fila de escuta são ditado de
verdade: isso é do usuário.

### Fase F: rosto e olhar (`face.py`)

**Problema (item 11).** A detecção sem OpenCV é heurística (falha com câmera em movimento, várias
pessoas ou rosto fora do centro) e `gaze` é sempre `unknown`.

**Estado.** O Haar frontal do OpenCV já entra quando `cv2` importa (opcional). Ele não acha rosto
de perfil nem muito inclinado.

**Soluções.**
1. *Só documentar.* Os limites e o uso do Haar na Skill, e dizer em `face.json` quando o
   detector foi o heurístico. Sem custo.
2. *MediaPipe Face Landmarker.* 478 pontos, com a íris (468–477); dá pose da cabeça e a posição
   da íris entre os cantos do olho, de onde se tira «olhando para a câmera». Exige instalar o
   pacote e baixar o arquivo `face_landmarker.task` (a fonte consultada fala em ~231 MB: conferir
   o tamanho e o SHA-256 no pedido). Íris sozinha não basta: precisa da pose.
3. *YuNet do OpenCV (`FaceDetectorYN`).* Detector pequeno e mais robusto que o Haar, sem íris.

**Escolhida: 1 agora; 2 depois de o usuário autorizar o download.** Passo 1: documentação e o
campo `detector` já existente passa a aparecer no resumo do review. Passo 2: o arquivo pinado em
`%USERPROFILE%\.cache\clipforge\`, fora do repositório, `gaze` com os valores `camera`, `away`
e `unknown`, calibrados contra as tiras de olhar que o usuário já conferiu (a régua é a
concordância com o que ele marcou).

| Parte | Muda? |
|---|---|
| Contrato | `gaze` já existe no `speaker-map`; os valores novos são aditivos. |

Arquivos: `skills/clipforge-vertical-ad/scripts/face.py`, `SKILL.md` e
`references/pre-requisitos.md`, `test_face.py`, `test_face_detector.py`. Esforço: passo 1
~0,5 dia; passo 2 ~2 dias. **Passo 2 depende do usuário** (download e instalação).

### Fase G: cenas da biblioteca (`template/scenes`)

**Problema (item 6).** Faltam cenas específicas (notebook, entrada de ar ou ventilação); o
termômetro só sobe; nos cortes, a cena que sai se sobrepõe à que entra.

**Solução, por parte.**
- **Cenas novas.** Toda cena da biblioteca é uma função pura de `t` sobre SVG e CSS, sem texto de
  cliente (`core.js`). Duas opções: Lottie (dependência externa, fora das regras) ou SVG montado
  à mão com o mesmo padrão do `thermometer.js`. Escolhida: SVG. `Scenes.airflow` (silhueta do
  aparelho, setas de entrada e saída, parâmetro `blocked` que fecha uma das entradas e esquenta
  a cor) e, se a prova pedir, `Scenes.device`. Quando o aparelho precisar ser o notebook de
  verdade, a cena 3D (fase P do 3D, tela viva) cobre; aqui fica o esquema.
- **Termômetro que desce.** Trocar `rise` por uma lista de marcos `track: [[t, valor], ...]` com
  suavização entre pontos; `rise` continua aceito como açúcar para a lista de dois pontos, sem
  mudar o que já foi renderizado. A cor «problema» passa a valer em qualquer ponto acima de `hot`.
- **Sobreposição nos cortes.** Hoje cada cena sai no seu `out` (0,35 s) sem saber da seguinte.
  Dar a cada cena um `slot` (padrão: a coluna esquerda); o `core.js` guarda as cenas por slot e,
  no render, encurta a saída da anterior para terminar quando a seguinte entra (função pura dos
  marcos, determinística). Quem quer sobreposição de propósito usa `slot` diferente.

| Parte | Muda? |
|---|---|
| Contrato | Não (`timeline.js` e a Skill). Os `edit.json` antigos renderizam igual (testes de quadros dos exemplos aprovados). |

Arquivos: `skills/clipforge-vertical-ad/template/scenes/` (`core.js`, `thermometer.js`,
`airflow.js` novo, `scenes.css`), `references/scenes.md`, `test_scenes.py`. Esforço: ~2,5 dias.
Toca os exemplos aprovados: rodar a comparação de quadros antes e depois.

### Fase H: prévia (`preview.py`)

**Problema (item 12).** Os quadros padrão não pegam o fim de cada cena e um `--sample` pequeno
corta inícios de take.

**Solução.** Em `select_frames`:
- o `fim` de cada cena entra como momento obrigatório, com a janela das cenas vinda do
  `timing`: se o `timing` ainda não a expõe, o `core.js` registra `{id, in, out}` ao montar e o
  build a grava no `timing.json` (campo aditivo);
- a prioridade quando o `n` não cabe passa a ser capa, inícios de take, tela final, fim das
  cenas, último quadro; e a prévia **diz** quantos obrigatórios ficaram de fora e o `--sample`
  mínimo, em vez de descartar sem avisar.

Arquivos: `scripts/preview.py`, `template/scenes/core.js`, `build.py` (campo do `timing`),
`test_preview.py`. Esforço: ~1 dia. Depende da fase G só no registro das janelas (podem sair
juntas).

### Fase I: bruto 4K60 sintético

**Problema (item 15).** O bruto real (Cygana `IMG_0034`) não está em `_brutos`; só o sintético
foi testado, e ele não cobre tamanho, taxa e metadados de celular.

**Solução.** Gerar um bruto sintético com as características do real, só com `ffmpeg` local
(`lavfi`, `libx265`), sem baixar nada: 3840×2160 a 60 fps, HEVC 10 bits, HLG com os metadados de
cor do celular, rotação por *side data*, linha do tempo com quadros variáveis. 20 s bastam.
Rodar `ingest`, `probe` e a etapa `base` e registrar tempo, memória de pico e o resultado do
tone mapping. O arquivo real só confirma, quando o usuário o devolver.

Arquivos: `skills/clipforge-vertical-ad/tests/` (gerador de fixture e teste lento atrás de variável
de ambiente), `scripts/probe.py`, `ingest.py`, `build.py` (só se a medição achar problema),
`references/pre-requisitos.md`. Esforço: ~1 dia, mais o tempo da fila. O arquivo real depende do
usuário, mas a fase não espera por ele.

## Ordem e paralelismo

```
Trilha 1 (narrativa):  A     B     C        (três frentes independentes)
Trilha 2 (anúncio):    D ──► (medição do Chrome)
Trilha 3 (anúncio):    E     F1 ──► F2 (depois do OK)
Trilha 4 (anúncio):    G ──► H
Trilha 5 (anúncio):    I
```

| Fase | Depende de | Arquivos principais | Pode rodar junto com |
|---|---|---|---|
| A | chave do usuário só para o teste vivo | `Services/VisualAssets/` | B, C, D a I |
| B | — | `frontend/src/ProductionTimelineEditor.tsx`, `EditingSequence.tsx`, API nova | A, C, D a I |
| C | — | `Services/Timeline/NarrativeRenderer.cs`, testes | A, B, D a I |
| D | — | `build.py` (áudio e mux), `renderer/frames.js` | A a C, E a I (mesmo `build.py` que as fases M e J do 3D, em trechos diferentes) |
| E | — | `takes.py`, `speakers.py`, `review.py`, `adlib.py` | tudo |
| F | OK do usuário para o passo 2 | `face.py` | tudo |
| G | — | `template/scenes/` | tudo, menos H no `core.js` |
| H | G (registro das janelas) | `preview.py`, `core.js`, `build.py` (timing) | tudo, menos G no `core.js` |
| I | — | testes, `probe.py`, `ingest.py` | tudo |

- Pontos de contato no `build.py`: D (áudio e mux), H (campo do `timing`) e as fases J, K e M do
  3D (áudio, etapa `base` e agrupamento da legenda). São trechos diferentes; combinar com quem
  estiver nele, como já está dito no plano do 3D.
- Cada fase atualiza a sua seção de `docs/index.html`, a Skill dona (versão e `CHANGELOG`) e os
  testes. O `scripts/check_skills.py` precisa passar.

## O que fica de fora

- **Publicação, analytics e otimização local (itens 5 e 6 da narrativa).** Seguem futuros e
  dependem do item 1. Um fato novo para quando chegarem: a página oficial de auditoria da
  YouTube Data API diz hoje que o `videos.insert` de projetos não verificados deixou de ser
  forçado a privado, com a mudança datada de 2 de novembro de 2026 no histórico de revisões
  (a doc de referência do método ainda mostra a regra de 2020). A regra do projeto continua
  sendo upload privado ou não listado por padrão, com aprovação exata; a mudança do Google não
  a altera.
- **Alinhamento forçado (wav2vec2) e diarização por embedding.** Só entram se as fases E
  medirem que nível, tom e energia não bastam; pedem modelo novo e download autorizado.
- **`chrome-headless-shell` com BeginFrame no Windows**, enquanto a medição da fase D não
  mostrar ganho que valha o navegador a mais.
- **Lottie e outras bibliotecas de animação** para as cenas.
- **Chamar o vidIQ, o Pexels ou o Pixabay de dentro do render.** A consulta é sempre
  explícita e a troca com agentes é por arquivo.

## Decisões do usuário antes de começar

1. **Fase A:** ter (ou não) as chaves do Pexels e do Pixabay para o teste vivo. A emissão de
   chaves novas do Pexels pode estar pausada: se for o caso, o teste vivo fica só no Pixabay.
2. **Fase B:** o limite de ocioso (60 s é a sugestão) e se as intervenções contam só operações
   aplicadas depois de uma proposta de agente ou todo comando humano.
3. **Fase D:** se, para um render mais estável, vale instalar o `chrome-headless-shell`
   (download) caso a medição da configuração atual não chegue à tolerância.
4. **Fase E:** se o limite de frase puxado para o vale de energia vale também para os vídeos já
   aprovados (que mudariam) ou só para os novos (recomendado).
5. **Fase F, passo 2:** autorizar o download do modelo de rosto (nome, origem, tamanho e
   SHA-256 no pedido) e instalar o pacote no `.venv`.
6. **Fase G:** quais cenas novas valem (ventilação e entrada de ar são as da pendência) e se o
   encurtamento da saída pelo `slot` vale para os vídeos aprovados (recomendado: só para os novos).
7. **Fase I:** devolver o `IMG_0034` da Cygana à pasta `_brutos`, se quiser a confirmação com o
   arquivo real.
