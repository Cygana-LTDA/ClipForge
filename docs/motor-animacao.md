# Motor de animação do ClipForge — contexto e plano de implementação

Planejamento aprovado em 10/12/2026. Nenhuma parte do motor existe ainda no código.

Este documento reúne o contexto e as decisões que as sessões de implementação
precisam conhecer. Ele resume pesquisas feitas em 10/12/2026: motores de vídeo
por código, licenças, desempenho de render, specs das redes sociais, vozes
locais e 54 vídeos virais analisados quadro a quadro.

## Como usar este documento

1. Leia `AGENTS.md`, `docs/index.html` e este documento antes de começar uma fase.
2. Cada fase da seção [10](#10-fases) cabe numa sessão própria e termina num
   resultado verificável.
3. Ao concluir uma fase, atualize a tabela [Estado das fases](#estado-das-fases)
   e o [Registro de decisões](#11-registro-de-decisões). Contratos e endpoints
   novos vão para `docs/index.html` e para a lista de contratos do `AGENTS.md`,
   como o projeto exige.
4. Uma decisão nova que contrarie este documento precisa de confirmação do
   usuário antes da implementação.

### Estado das fases

| Fase | Situação | Observação |
|---|---|---|
| F0 — Medições de render e voz | concluída | Render e voz medidos (`skills/clipforge-animation-benchmarks/references/`). Voz escolhida pelo usuário: pt-BR com o clone VoxCPM2 da referência v3, aprovada em 15/12/2026; inglês com o Kokoro `am_michael`, após o teste cego |
| F1 — Fundação | concluída | 11/12/2026: contratos v1, Core, pacote `animation/`, renderer, API e Skill `clipforge-animation-engine`; validação completa do `AGENTS.md` e E2E com render real passando |
| F2 — Primeira peça: DataSound | em andamento — parte 2 pronta (áudio v2, Sonify, mix, lint de layout); faltam dados reais revisados e a aprovação da peça pelo usuário | Parte 1 (11/12/2026): elementos de dados, `text.pill`, `text.number-badge`, `label.source-footnote`, `texture.grain` e os templates `data-sound.metric`/`data-sound.sequence`, com demo de dados placeholder. Parte 2 (11/12/2026): documento v2 com `audio.music`/`audio.sonify`, mix na API (−14 LUFS), render-input v2, lint de layout com portão da entrega e lint no Studio |
| F3 — Studio | concluída | 11/12/2026: página `/animation` com projetos, revisões, cenas, formulário gerado do manifesto, Player, paridade, validação e render; fluxo completo testado ao vivo; `npm run build` e `npm run lint` limpos |
| F4 — Voz e legendas | em andamento — implementação concluída e validada; falta a aprovação do usuário das peças refeitas com a voz v3 (`artifacts\animation-f4-v3\`, no worktree; as primeiras estão em `artifacts\animation-f4\`) | 11/12/2026: narração multimotor (Kokoro, Qwen3-TTS, VoxCPM2), transcrição automática da narração, pt-BR de ponta a ponta, legenda em 4 modos, elementos tech e template Palco preto tech; peça de demonstração com a narração pt-BR real (clone no VoxCPM2), mais uma versão com a legenda `punch` |
| F5 — Biblioteca e modo overlay | em revisão — implementação concluída e validada; as peças com B-roll e narração reais estão em `artifacts\animation-f5\pieces\` e esperam a aprovação do usuário | 14/12/2026: templates Lousa dev, Pill na palavra-chave, Curiosidade pt-BR, Mapas (`maps.compare`, `maps.timeline`) e as estruturas narrativas `story.*`; elementos de diagrama, mídia, mapa e UI; store de assets do projeto e quadros de vídeo no Player; modo overlay (sequência v5, render-input v3, MOV de PNG); chips em JetBrains Mono (`label.chip` v2, `tech-stage.scene` v2); validação de quadros da cena e aviso estático do lápis da Lousa. Exemplos com B-roll e números de demonstração; falta a peça de cada template com B-roll e narração reais aprovada pelo usuário |
| F6 — Autoria com Claude | concluída | 15/12/2026: Skill `clipforge-animation-composer` (narrativa aprovada → narração → documento → lint → prévia por cena → ajuste por cena nomeada → render), intercâmbio versionado `clipforge.animation-package`/`clipforge.animation-import` v1, guia de marca por kit (`pixel`, `lotus`), comando `npm run new` e guia `new-template.md`, templates `flow.handoff` e `cast.counter` com personagens 2.5D (`character.person`), vozes em `voices/` (ignorada pelo Git) e área segura orgânica no lint. Aceite: a peça Lotus Squad «Empurra-empurra» (`artifacts\animation-f6\lotus-01\`), feita pela Skill sem edição manual do documento e aprovada pelo usuário |
| F7 — Extras | não iniciada | sob demanda |

## 1. Objetivo e escopo

Criar um motor próprio de animação por quadros para vídeos verticais de
storytelling: explicativos animados, dados animados, tipografia cinética,
curiosidades e explicações de tecnologia. A saída vai para YouTube Shorts,
Instagram Reels, Facebook Reels e TikTok, com narração em português do Brasil e
em inglês.

O conceito é o mesmo do Remotion: composições React/HTML/CSS desenhadas quadro
a quadro num Chromium sem janela e codificadas pelo FFmpeg. O motor é próprio
por causa da licença do Remotion (seção [3](#3-o-que-não-fazer)).

**É um módulo novo e isolado.** O Carrossel em vídeo (`/motion`,
`clipforge.motion-document`) existe só para transformar carrosséis estáticos em
vídeo, um formato ainda em teste. O motor de animação não altera os arquivos do
carrossel e não depende dele. Em 10/12/2026 havia mudanças no motion que ainda
não estavam no `main`, outro motivo para manter a separação.

Fora do escopo: personagens 3D realistas (estilo Zack D. Films), geração de
vídeo por IA, publicação automática e clonagem de voz sem consentimento.

## 2. Decisões tomadas

Todas foram confirmadas pelo usuário em 10/12/2026.

| Tema | Decisão | Motivo |
|---|---|---|
| Motor | Próprio, em React/HTML/CSS, quadro a quadro em Chromium headless + FFmpeg | Licença do Remotion; o HTML dá mais repertório que o canvas do carrossel |
| Separação | Módulo novo, sem tocar no Carrossel em vídeo | Propósitos diferentes |
| Arquitetura | Inteiramente modular, com fronteiras por contrato versionado | Manutenção e evolução |
| Documento | Lista de cenas; cada cena é um template com props **ou** camadas livres | Estrutura de storytelling sem perder flexibilidade |
| Schema das props | Manifesto declarativo próprio, validado em C# e em TS, sem zod ou biblioteca de JSON Schema | O projeto evita dependências |
| Navegador | `chrome-headless-shell` com versão fixada, baixado na máquina pelo setup | Único com `HeadlessExperimental.beginFrame`; mais rápido e determinístico |
| Captura | `beginFrame` + seek determinístico, com fallback para `Page.captureScreenshot` | Melhor desempenho e determinismo |
| Formato | 30 fps; 1080×1920 na entrega, 720×1280 só no rascunho | Specs das redes; 60 fps não compensa em motion |
| Encode | `h264_amf` (GPU AMD) no rascunho e na entrega, `libx264` como alternativa (revisto na F0) | A F0 mediu o AMF com a mesma qualidade do `libx264 slow` no mesmo bitrate, sem disputar CPU com a captura |
| GPU | O render pesado roda no desktop com a RX 9060 XT | Os notebooks ficam com edição e carrosséis |
| Lint | Bloqueante para regras duras, aviso para as subjetivas | Qualidade sem travar a criatividade |
| GSAP | Proibido | Cláusula contra ferramentas que concorram com o construtor da Webflow |
| Narração | pt-BR e inglês, mais humana que o Kokoro atual | Público nos dois idiomas |
| Primeira peça | Template DataSound ("If [X] had sound") | Maior evidência viral, 100% viável e não depende de voz |
| Segunda peça | Template Palco preto tech, com narração | Testa voz, Whisper e legenda progressiva juntos |

## 3. O que não fazer

- **Remotion:** não usar. É source-available, não open source. Empresas com
  mais de 3 pessoas pagam (plano Automators: US$ 0,01 por render, mínimo de
  US$ 100/mês), e o Remotion 5.0 torna a telemetria obrigatória, o que
  contraria o local-first. Os conceitos (`useCurrentFrame`, `interpolate`,
  `spring`, `Sequence`) podem inspirar a API, sem copiar código.
- **GSAP:** não usar, nem através do HyperFrames.
- **Bibliotecas com licença restritiva:** não incorporar código de React Bits
  (Commons Clause), Aceternity (proíbe redistribuição e derivados),
  Animate.css (Hippocratic), Theatre.js studio (AGPL), Etro (GPL) nem Diffusion
  Studio (marca d'água ou chave paga).
- **Rede e fontes externas:** sem web fonts e sem CDN. `@remotion/google-fonts`
  e equivalentes ficam proibidos. Durante o render, a rede do Chromium fica
  bloqueada.
- **Código vindo de fora:** o runtime nunca executa código de documento,
  pacote importado ou arquivo externo. Templates são código do repositório,
  revisado no git.
- **Skills de terceiros:** não instalar skills de marketplace (`npx skills add`,
  plugins) nem rodar `curl | sh` de projetos pesquisados. A pesquisa achou
  instruções dirigidas a agentes e scripts que baixam código remoto em vários
  deles. Ideias sim, código não.
- **Relógio e aleatoriedade:** nada de `Date`, `Math.random`, `setTimeout`,
  `requestAnimationFrame` nem animação CSS rodando livre nas composições.
- **Vídeo-fonte no Chromium:** não decodificar vídeo-fonte dentro do Chromium.
  Vídeo entra extraído pelo FFmpeg ou composto pelo FFmpeg no modo overlay.
- **Upscale:** não ampliar um render de 720 para virar entrega. A entrega é
  sempre renderizada de novo a partir do mesmo documento.
- **Produção em massa:** evitar produção repetitiva em escala. O YouTube
  endureceu a regra de monetização para "conteúdo inautêntico".

## 4. Invariantes do projeto que se aplicam

Os invariantes do `AGENTS.md` aplicados a este módulo:

- **Local-first:** render, voz e validação rodam na máquina. Sem chamadas de IA
  em runtime e sem provedores locais de LLM. TTS local é permitido.
- **Intercâmbio por arquivos versionados:** GPT ou Claude produzem um
  documento ou pacote versionado. A API valida antes de persistir e nunca
  conserta silenciosamente um dado inválido.
- **Autoridade temporal:** o tempo de narração e legendas vem dos índices de
  palavras da revisão de transcrição (Whisper sobre o áudio gerado). Arquivos
  externos nunca fornecem timestamps autoritativos.
- **Imutabilidade:** cada mudança no documento grava uma revisão nova, e a saída
  fica ligada à revisão que a produziu.
- **Prévia e render coerentes:** o Player do Studio e o renderer usam os mesmos
  componentes e o mesmo documento. A paridade é conferida por PNG de quadro.
- **Jobs:** persistidos antes do disparo, idempotentes por revisão,
  cancelamento propagado aos processos filhos e saída do FFmpeg/Chromium
  tratada como não confiável (probe antes de promover).
- **Decisão humana:** aprovar uma peça não autoriza publicar. A publicação
  continua fora do aplicativo.
- **Comentários:** o código novo documenta invariantes, workarounds de
  FFmpeg/Chromium e regras de compatibilidade, como pede o `AGENTS.md`.

## 5. Ambiente-alvo

| Máquina | Uso |
|---|---|
| Desktop principal | Render do motor de animação e geração de voz |
| Dois notebooks de trabalho | Edição e carrosséis (mais leves); o motor não precisa rodar bem neles |

Desktop principal, verificado em 10/12/2026:

- **CPU e memória:** AMD Ryzen 5 7600X (6 núcleos / 12 threads), 16 GB de RAM.
- **GPU:** AMD Radeon RX 9060 XT 8 GB (RDNA 4, gfx1200), driver 32.0.32029.2010.
  A máquina **também tem a GPU integrada do Ryzen**: o Chromium e o PyTorch
  precisam ser direcionados para a RX.
- **Software:** Windows 11 Pro; Chrome 157 instalado (não usado pelo motor);
  FFmpeg 9.0 (build gyan.dev) com `h264_amf`, `hevc_amf`, `av1_amf`, `libx264`
  e `libsvtav1`.

Os 16 GB de RAM limitam o paralelismo mais do que a CPU. O motor precisa de um
caminho só com CPU, para não quebrar em outra máquina, mas é otimizado para o
desktop.

## 6. Arquitetura

### 6.1. Visão geral

```
Claude/GPT ──(arquivo versionado)──► import + validação (Core)
                                          │
                     revisões imutáveis (SQLite + arquivos, padrão do MotionStore)
                         │                                   │
           Studio /animation                         Job AnimationRender
           (Player no navegador)            (renderer Node → headless-shell → FFmpeg)
                         └──────── mesmos componentes ────────┘
                                          │
                       MP4 de entrega/rascunho  |  overlay com alpha → sequência (FFmpeg)
```

Fronteiras, cada uma com um contrato versionado:

- **Documento de animação:** autoria → API.
- **Manifesto de templates:** pacote `animation/` → API/Core.
- **Input do renderer:** API → renderer.

O backend não sabe como o quadro é desenhado. O renderer não sabe de onde veio
o documento.

### 6.2. Pacote `animation/` (raiz do repositório)

Pacote TypeScript + React com `package.json` próprio, versões exatas e lockfile.
O frontend importa os componentes por caminho ou alias do Vite; o renderer
carrega o runtime empacotado. Nada é acessado pela rede durante o render: tudo
entra no bundle ou vem de arquivo local.

Dependências de runtime (versões exatas em `animation/package.json`; licenças e
avisos em `animation/THIRD_PARTY_NOTICES.md`):

| Pacote | Versão | Licença | Uso |
|---|---|---|---|
| `react`, `react-dom` | 19.3.1 | MIT | Componentes e render dos quadros |
| `d3-geo` | 3.1.2 | ISC | Projeções dos elementos de mapa (F5); traz `d3-array` 3.2.5 e `internmap` 2.0.3 (ISC) |
| `topojson-client` | 3.1.0 | ISC | Decodifica o atlas e une territórios (`topojson.merge`) |
| `world-atlas` | 2.0.2 | ISC (dados Natural Earth, domínio público) | Atlas 110m dos países |
| `flag-icons` | 7.8.0 | MIT | Bandeiras SVG (só as de até 24 KB entram no bundle, gerado por `npm run build:map-data`) |

Fontes locais da marca, fora do npm: Exo 2 do kit Pixel (`display`, `body`),
**Caveat** 2.000 (`hand`, OFL, Lousa dev) e **JetBrains Mono** 2.304 (`mono`,
OFL: terminal, código, bits e chips), em `animation/fonts/<família>/` com o
`OFL.txt`; origem, versão e SHA-256 em
`skills/clipforge-animation-engine/references/elements-diagram.md`.

Módulos, com dependência só para baixo:

| Módulo | Responsabilidade | Depende de |
|---|---|---|
| `time/` | Primitivas puras: `interpolate` (com clamp), easings (incluindo `cubic-bezier`), `spring` determinística, `sequence`/`stagger`, `random(seed)` | nada |
| `runtime/` | Provedor do quadro atual (`useFrame()`), contexto de cena, `window.__clipforge`, espera de fontes e imagens, adaptadores seekable | `time/` |
| `elements/` | Biblioteca de elementos (seção [8.2](#82-elementos)) | `runtime/`, `brand/` |
| `templates/` | Composições de elementos com manifesto de props | `elements/`, `brand/` |
| `brand/` | Tokens por marca: cores, fontes locais dos kits, curvas e durações-padrão | nada |
| `lint/` | Regras que dependem de medir o layout no navegador (estouro de texto, contraste, área segura) | `runtime/` |
| `render/` | Renderer Node (seção [6.6](#66-renderer)) | só o runtime empacotado |

**Contrato do runtime** (o que o renderer e o Player usam):

```ts
window.__clipforge = {
  ready: Promise<void>,               // fontes, imagens e dados carregados
  durationFrames: number,
  seek(frame: number): Promise<void>, // resolve depois que o quadro está estável
};
```

**Animação CSS:** só é aceita se for pausada e posicionada pelo seek via Web
Animations API (`document.getAnimations()`, `pause()`, `currentTime`).
Adaptadores seekable (ideia do HyperFrames, Apache-2.0): um por tipo
(primitivas próprias, WAAPI, Lottie), todos avançados juntos pelo `seek`.

**Testes:** funções puras com `node:test` (sem dependência nova; confirmar o
suporte do Node a TypeScript) e testes de quadro dourado (renderizar quadros N
e comparar hash ou diferença perceptual).

### 6.3. Contrato `clipforge.animation-document` v1 (rascunho)

O nome e os campos finais são decididos na F1. A estrutura acordada:

```json
{
  "contract": "clipforge.animation-document",
  "version": 1,
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "brand": "pixel",
  "audio": {
    "narration": { "narrationRevisionId": "…", "transcriptRevisionId": "…" },
    "music": { "trackId": "…", "volume": 0.2, "duckUnderSpeech": true },
    "sonify": { "enabled": true }
  },
  "data": [
    {
      "id": "world-population",
      "label": "World population",
      "unit": "people",
      "curve": "linear",
      "points": [[1800, 9.85e8], [1900, 1.65e9]],
      "source": { "publisher": "…", "title": "…", "url": "…", "accessedAt": "2026-12-10" }
    }
  ],
  "scenes": [
    {
      "id": "uuid",
      "name": "Gancho",
      "kind": "template",
      "template": { "id": "data-sound.metric", "version": 1 },
      "timing": { "durationFrames": 105 },
      "props": { "dataRef": "world-population", "color": "accent.cyan", "icon": "person" },
      "transition": { "kind": "cut" }
    },
    {
      "id": "uuid",
      "name": "Cena livre",
      "kind": "layers",
      "timing": { "wordStart": 12, "wordEnd": 30 },
      "layers": [
        { "element": "word-reveal", "version": 1, "startFrame": 0, "endFrame": 60, "z": 1, "props": {} }
      ],
      "transition": { "kind": "cut" }
    }
  ]
}
```

Regras de validação, no Core, antes de persistir:

- **Formato:** `width`/`height` em 1080×1920 (outros formatos ficam para
  depois) e `fps` = 30.
- **Duração:** soma das cenas de até 180 s (o limite do Shorts). A F1 define o
  aviso para 90 s, que é o limite do Facebook Reels.
- **Tempo da cena:** `timing` é `durationFrames` **ou** um intervalo de índices
  de palavras da revisão de transcrição referenciada. O Core resolve os índices
  contra a revisão e o hash da transcrição, como o resto do projeto.
- **Cenas de template:** o template precisa existir no manifesto com aquela
  versão, e as props são validadas contra o manifesto.
- **Cenas de camadas:** cada elemento precisa existir no catálogo com aquela
  versão, as props são validadas, os quadros ficam dentro da cena e há limite
  de camadas.
- **Dados:** números finitos, `x` estritamente crescente, limite de pontos e
  `source` obrigatório com publicador e URL. Dado inválido é rejeitado, nunca
  ajustado.
- **Assets e fontes:** os assets existem no store do projeto; as fontes são
  locais e de um kit de marca. Fonte ausente falha o export, sem fallback para
  Arial (o mesmo comportamento do motion).
- **Lint estático:** as regras que não precisam de layout ficam no Core (seção
  [6.10](#610-lint)).

### 6.4. Manifesto de templates e elementos

Cada template e cada elemento declaram um manifesto, e o build do pacote gera
um `animation.manifest.json` único. A API carrega esse arquivo e o passa ao
Core, que continua sem acessar o sistema de arquivos.

Campos do manifesto:

- **Identificação:** `id`, `version`, `name`, `description` e categoria.
- **Duração:** `durationRule`, que pode ser `fixed`, `perItem` (por exemplo,
  por métrica) ou `fromWords`.
- **Restrições:** tamanhos aceitos, se aceita alpha (modo overlay) e se exige
  GPU.
- **Props:** cada prop declara tipo, se é obrigatória, um default e
  restrições. Tipos:
  - `text { maxChars, maxLines }`
  - `richText`, com marcação de palavra-chave
  - `number { min, max }` e `integer`
  - `boolean`
  - `enum { values }`
  - `color`, só tokens da marca ou hex validado
  - `asset { kinds }`
  - `dataRef`
  - `list { of, min, max }`
  - `object { fields }`

O validador em TypeScript (no Studio) e o validador em C# (no Core) leem o
mesmo manifesto e precisam ter testes com as mesmas fixtures.

### 6.5. Regras de determinismo

- Todo valor animado é função do quadro. A cena recebe o quadro relativo ao seu
  início.
- Aleatoriedade só com `random(seed)` (grain, partículas, scramble, glitch).
- Fontes carregadas antes de `ready` (FontFace API com arquivo local); imagens
  decodificadas antes do primeiro seek.
- Nenhuma dependência de layout assíncrono. Medição de texto, quando
  necessária, acontece depois de `ready` e de forma estável.
- O render duplo da mesma revisão tem que produzir os mesmos quadros (hash
  igual ou diferença perceptual dentro de um limite definido na F1).
- Um lint de código (regras do `oxlint` ou script próprio) bloqueia `Date`,
  `Math.random`, `setTimeout`, `setInterval`, `requestAnimationFrame` e
  `fetch` dentro de `animation/elements` e `animation/templates`.

### 6.6. Renderer

Processo Node em `animation/render/`, no estilo do
`skills/clipforge-vertical-ad/renderer/motion.cjs` (puppeteer-core já é usado
no projeto). Recomendação da pesquisa para o desktop, que a F0 deve confirmar:

- **Navegador:**
  - `chrome-headless-shell` com a mesma versão major do Chrome estável da
    época (157/158 em dez/2026), baixado por `@puppeteer/browsers` num script
    de setup.
  - Não empacotar o binário: os termos de redistribuição do Google não estão
    claros.
- **Conexão:** puppeteer-core com `pipe: true` e uma CDPSession direta.
- **Flags:**
  - `--use-angle=d3d11 --enable-gpu-rasterization --ignore-gpu-blocklist`
  - `--enable-begin-frame-control --run-all-compositor-stages-before-draw`
  - Desligar compositing e scrolling em threads e a decodificação incremental
    de imagens, como faz o HyperFrames.
- **GPU certa:** garantir a RX 9060 XT, e não a GPU integrada. Opções, da mais
  robusta para a menos:
  1. Desligar a GPU integrada na BIOS, se nenhum monitor estiver nela.
  2. Marcar o `chrome-headless-shell.exe` como "Alto desempenho" nas
     configurações gráficas do Windows.
  3. Usar `--use-adapter-luid`.

  Confirmar pelo `WEBGL_debug_renderer_info`, que deve mostrar a RX via
  Direct3D11.
- **Captura:**
  - `HeadlessExperimental.beginFrame` com screenshot e `optimizeForSpeed`,
    depois de `seek(frame)`. Warm-up com `noDisplayUpdates` para carregar
    fontes; o rAF não dispara nesse modo, então a espera usa `evaluate`.
  - Fallback para `Page.captureScreenshot`.
  - O beginFrame no Windows é recente (HyperFrames PR #9354, 04/12/2026):
    sondar o suporte e cair no fallback se falhar.
- **Formato do quadro:**
  - JPEG de alta qualidade (~q92) para opaco.
  - PNG quando o JPEG borrar texto colorido (a F0 decide) e sempre que houver
    alpha.
- **Escala:** o layout é sempre desenhado em unidades de 1080×1920. O rascunho
  usa `deviceScaleFactor = 2/3` para sair em 720×1280 com a composição
  idêntica.
- **Paralelismo:**
  - Começar com ~5 processos headless-shell, cada um com uma página e uma
    faixa de quadros, reservando ~2 threads para o FFmpeg.
  - Um processo por worker dá a cada um seu próprio processo de GPU.
  - Valores finais definidos pela curva medida na F0.
- **Chunks:** renderizar por faixa ou por cena, com GOP fechado, e concatenar
  no FFmpeg. Isso evita a degradação em renders longos (o Remotion tem um bug
  conhecido de lentidão quadrática, a issue #11911) e permite paralelismo.
- **Cor:** quadros JPEG (full range, BT.601) convertidos com
  `scale=out_color_matrix=bt709:out_range=tv` e tags
  `-colorspace bt709 -color_primaries bt709 -color_trc bt709`.
- **Rede:** interceptar as requisições e permitir só `file://` dos assets
  autorizados.
- **Processo:**
  - Progresso como números de quadro no stdout, compatível com o parser de
    progresso do `MotionRendering`.
  - Cancelamento encerra os navegadores e o FFmpeg.
  - Arquivos parciais sempre limpos.

### 6.7. Backend e Core

Pasta `backend/src/ClipForge.Api/Services/Animation/`, seguindo o padrão de
`Services/Motion/` (`MotionStore`, `MotionRendering`, `MotionEndpoints`,
`MotionTools`):

- **Store:** projetos, revisões imutáveis com ponteiro atual e assets, como no
  `MotionStore`.
- **Render:**
  - Job `AnimationRender`, persistido antes do disparo.
  - Idempotente por revisão: devolve o job existente se estiver na fila,
    rodando ou concluído com a saída presente.
  - Arquivos de pedido e ponteiro gravados antes de salvar o job.
- **Recursos:**
  - O render do motor satura a CPU e ocupa **todas as vagas** do
    `HeavyWorkGate` (`backend/src/ClipForge.Api/Services/JobResourcePolicy.cs`),
    que desde a F1.5 do Cenário 3D são as vagas de CPU do `machine.json`. Sem o
    arquivo, é 1 vaga.
  - Ele também pede ao agendador da máquina todas as vagas de CPU e a vaga de
    GPU (linha `animation-render` de
    `skills/clipforge-vertical-ad/scripts/job-resources.json`). Assim, nunca
    divide a RX com um Blender ou uma narração chamados por script
    (`docs/modulo-cenario-3d.md` §7.11).
  - A transcrição em espera continua com a reserva garantida.
- **Saída:**
  - Probe do MP4 antes de promover: codec, tamanho, fps, duração, presença de
    áudio e AAC.
  - Promoção atômica de `partial` para o arquivo final.
  - Recuperação após reinício como no motion.
- **Quadro avulso:** endpoint de PNG de um quadro (um Chromium por vez, como o
  `RenderFrameAsync`) para checar a paridade e para a autoverificação dos
  agentes.
- **Core** (`backend/src/ClipForge.Core`): `AnimationDocument` e validadores do
  documento, do manifesto e dos dados, sem banco, sem arquivo e sem rede.
- **Ferramentas:** um `AnimationTools` localiza o renderer, o runtime empacotado,
  o manifesto e as fontes dos kits, como o `MotionTools`.

### 6.8. Frontend — Studio `/animation`

Página nova, separada de `/motion`, com:

- lista de cenas (template ou camadas), ordem e duração;
- escolha de template e formulário de props gerado a partir do manifesto;
- Player com scrub usando os mesmos componentes do render (o quadro vem do
  scrubber; o tempo do navegador nunca dirige a animação);
- guias de área segura sobrepostas só na prévia;
- resultado do lint, pontos de aprovação (roteiro, voz, primeiro corte, final)
  e botões de rascunho e entrega;
- estados de carregamento, falha, progresso e cancelamento visíveis, como pede
  o `AGENTS.md`.

### 6.9. Áudio

- **Narração:**
  - O módulo de narração existente (`backend/src/ClipForge.Api/Services/Narration/`,
    `worker/narration/narrate.py`) gera o áudio.
  - O motor só referencia a revisão de narração e a revisão de transcrição
    correspondente.
  - Detalhes da troca de modelo na seção [9](#9-voz).
- **Tempo das palavras:** o Whisper do pipeline transcreve o WAV gerado e
  produz os índices de palavras, que são a autoridade temporal. O texto-fonte
  serve só para medir o WER.
- **Sonify:** trilha gerada a partir dos dados (o pitch acompanha o valor),
  para o DataSound. Esse comportamento foi inferido pelo nome do formato, sem
  ouvir os vídeos. A geração é determinística (síntese própria ou FFmpeg
  `aevalsrc`), feita na F2.
- **Música e efeitos:** do catálogo de faixas existente
  (`clipforge.track-catalog`), com ducking sob a fala.
- **Mix final:** AAC-LC 48 kHz estéreo, 320–384 kbps na entrega. Alvo de
  cerca de −14 LUFS integrado e −1 dBTP, que é convenção de mercado e não regra
  das plataformas. A narração atual normaliza a −16 LUFS por trecho.

### 6.10. Lint

O lint roda antes do render. As regras duras bloqueiam; as subjetivas só
avisam.

| Regra | Nível | Detalhe |
|---|---|---|
| Texto fora da área mínima | bloqueia | Margens mínimas: topo 120, base 340, esquerda 48, direita 130 px em 1080×1920 |
| Texto crítico fora da área conservadora | aviso | Topo 200, base 540 (y ≤ 1380), esquerda 70, direita 200 px; legendas podem descer até y 1460 (base 460). Uma entrada que encolhe (texto que entra maior e assenta, como o carimbo do `story.myth-truth`) não é julgada nas amostras logo após aparecer |
| Texto abaixo do tamanho mínimo | bloqueia | 24 px; traços com menos de 3 px também |
| Texto crítico ou legenda pequenos | aviso | De 24 a menos de 32 px (`lint.text.small`); texto secundário fica de fora |
| Flash (WCAG 2.3.1) | bloqueia | Mais de 3 flashes por segundo |
| Contraste de texto | bloqueia abaixo do mínimo, avisa perto dele | Medido no quadro renderizado |
| Estouro de texto | bloqueia | Texto cortado ou além de `maxLines` |
| Narração não cabe na cena | bloqueia | Palavras da cena × duração |
| Tempo de leitura | aviso | Texto na tela a 5–10 palavras por segundo no máximo |
| Trecho estático | aviso | Mais de 3 s sem mudança visual |
| Gancho | aviso | Nenhum texto ou elemento principal no primeiro quadro |
| Duração | aviso | Acima de 90 s (limite do Facebook Reels) |

Até a F6, as margens conservadoras vinham das specs de anúncio (Meta e Google).
Em 15/12/2026 passaram para a zona orgânica medida por terceiros no Reels,
TikTok e Shorts (pesquisa da F6), com +230 px de altura útil; nenhuma
rede publica pixels para conteúdo orgânico. As margens mínimas são uma proposta
derivada dos menores valores relatados por terceiros (TikTok e YouTube). Vídeos virais analisados põem valores e
legendas em 85–88% da altura, abaixo da margem conservadora; por isso só a área
mínima bloqueia. Ajuste os números na F2 com prévias reais.

### 6.11. Perfis de saída

| Perfil | Resolução | Vídeo | Áudio |
|---|---|---|---|
| Rascunho | 720×1280 (mesmo layout, escala 2/3), 30 fps constante | `h264_amf -quality quality -rc vbr_peak` com ~12–16 Mbps, ou `libx264 -preset veryfast -crf 23` | AAC 128 kbps, 48 kHz |
| Entrega | 1080×1920, 30 fps constante | `h264_amf -usage transcoding -quality quality -rc vbr_peak` com GOP de 30 quadros e `-maxrate 16M` (bitrate final na F1; decisão da F0). Alternativa e caminho sem GPU AMD: `libx264 -preset slow -crf 18 -profile:v high -pix_fmt yuv420p -maxrate 16M -bufsize 32M -g 30 -keyint_min 30 -sc_threshold 0 -bf 2 -movflags +faststart`, com tags BT.709 | AAC-LC 48 kHz estéreo, 320–384 kbps |
| Overlay (F5) | 1080×1920 com alpha | MOV de PNG RGBA (`-c:v copy`, escolhido por medição contra ProRes 4444), só no trecho com gráfico | sem áudio |

O ProRes 4444 ocupa cerca de 1 a 1,5 GB por 30 s (estimativa). WebM com alpha
(VP9) é lento demais e fica descartado.

Ao postar: ligar "Enviar na qualidade mais alta" no Instagram e "Upload HD" no
TikTok. Sem isso, o upload pode ser rebaixado.

## 7. Evidências da pesquisa de vídeos virais

Foram analisados 31 Shorts do YouTube e 23 Reels do Instagram, mais
relatórios e artigos de plataformas.

- **Texto no primeiro quadro (0,1–0,3 s):** 20 de 22 vídeos no YouTube, 22 de
  23 no Instagram.
- **Gancho:** o guia de anúncios do TikTok pede a proposta nos primeiros 3 s e
  o gancho até os 6 s; o playbook da Meta pede o gancho em até 2 s.
- **Transições:** predominam os cortes secos; glitch não apareceu em nenhuma
  rede. Também apareceram whip pan, canvas contínuo e morph de partículas.
- **Duração da cena:** 3–5 s em gráficos e mapas, 0,8–4 s em explicativos com
  personagem.
- **Legenda:** troca a cada 0,3–1 s.
- **Duração do vídeo:**
  - YouTube: mediana de 25 s. Um estudo com 108 mil Shorts deu mediana de
    views mais alta em 11–20 s.
  - Instagram: mediana de 74 s nos explicativos; os maiores duram 85–171 s.
  - Consequência: o motor precisa de timelines de até 180 s com trilha longa de
    legenda. O padrão de catálogo fica em 15–30 s para Shorts.
- **Legendas:**
  - Uma palavra por vez com contorno e palavra-chave colorida é o padrão das
    curiosidades.
  - Os formatos tech de maior audiência usam **legenda progressiva** (dito em
    branco, por dizer em cinza).
  - Há sinais de cansaço do estilo Hormozi (amarelo/verde, emoji e pop em
    tudo), mas a fonte é de fornecedor.
- **Loop e fala** (Emplifi, 10 mil Reels):
  - Loop perfeito em vídeos de até 7 s aumentou os replays em 18,7%.
  - Fala humana nos primeiros 3 s melhorou a retenção aos 10 s em ~25%.
  - O YouTube conta cada replay como view desde 31/03/2025.
- **Tendência visual de 2026:**
  - Textura e "imperfeição" (buscas na Envato: "film grain" +31%, "neon"
    +200%).
  - Tipografia cinética como protagonista.
  - 3D estilizado em vez de fotorrealismo.

## 8. Catálogo

### 8.1. Sistema de legenda

Um único componente `Caption`, sincronizado pelas palavras do Whisper, com
modos:

| Modo | Como é | Onde apareceu |
|---|---|---|
| `punch` | 1 palavra, branco heavy com contorno ou sombra preta, palavra-chave em amarelo, ~69–77% da altura | Curiosidades pt-BR (desmontandoomundo, explicando3d) |
| `progressive` | 1–4 palavras no topo (~18%), dito em branco bold, por dizer em cinza; palavra-chave com SelectionBox | Tech (speedy_devv) |
| `pill` | 2–5 palavras bold a ~70–75%, pill colorido na palavra-chave | Tech (charles.zhengg) |
| `minimal` | 1–2 palavras, sans fina em minúsculas, sem caixa, ~78% | Flat (kurzgesagt) |
| `phrase` | Blocos de 2–4 palavras, branco sem destaque | Zack D. Films, GaryVee |
| `window` | Legenda dentro de uma janela falsa de desktop, com palavras-chave coloridas | Doodley |

Os destaques usam a cor do kit da marca. EmojiBurst fica opcional.

### 8.2. Elementos

Prioridade: **P1** entra até a F2/F4; **P2** na F5; **P3** na F7 ou sob
demanda.

| Grupo | Elemento | Comportamento | Prioridade |
|---|---|---|---|
| Dados | DataLineChart | Linha ou área desenhada da esquerda para a direita com ponto-cabeça brilhante, eixo Y que reescala sozinho, curva `linear` ou `step`, marcas de eixo | P1 |
| Dados | NumberTicker | Número interpolado com easing e formatação (unidades, M, km²) | P1 |
| Dados | PaginationDots | Pontos marcando o segmento atual | P1 |
| Dados | GhostIcon | Ícone grande de traço fino atrás do gráfico, trocado a cada segmento | P1 |
| Dados | BarReveal / BarChartRace | Barras que crescem em sequência / que se reordenam no tempo | P2 |
| Dados | ProgressRing, StatCard, CounterWithMetric | Anel de progresso; card com rótulo, número grande e barra; contador com métrica secundária | P2 |
| Dados | MapReveal, FlagFill, Globe/TerritoryMorph | Mapa com regiões destacadas; país preenchido com bandeira; globo ortográfico e território que cresce (d3-geo) | P2 |
| Dados | SpriteSwarm, ScaleCompare | N cópias enchendo uma área; comparação de tamanho com câmera que se afasta | P2 |
| Dados | MirroredRankBars, TimelineScroll | Ranking espelhado com avatares; linha do tempo com marcadores | P3 |
| Texto | WordReveal | Palavras entram uma a uma (opacidade, y, blur) | P1 |
| Texto | KineticWordStack | Palavras gigantes empilhadas linha a linha (~0,6 s por palavra), tamanhos mistos | P1 |
| Texto | MarkerHighlight / pill | Destaque que cresce atrás de um trecho; pill que se ajusta ao texto | P1 |
| Texto | TitleBand, NumberBadge | Faixa de título no topo; pílula ou selo de número ("×40", ranking) | P1 |
| Texto | SelectionBox | Caixa com alças estilo Figma em volta de uma palavra | P1 |
| Texto | Typewriter, CharScramble, WordRotate | Digitação; letras com semente que se acomodam; troca de palavra num espaço fixo | P2 (não apareceram nos virais) |
| Texto | PerLetterScatter, TitlePopScale, AcronymReveal | Letras que giram até o lugar; título que entra com pop de escala ("DIA 1"); sigla com iniciais destacadas | P2 |
| Texto | FormulaBlock | Fórmula com KaTeX local (MIT) | P3 |
| Rótulos | LeaderLineLabel, ChipLabel | Rótulo com linha-guia; ponto + texto mono em caixa alta dentro de pill | P1 |
| Rótulos | SourceFootnote, HandleWatermark | Nota de fonte ou aviso em letra miúda; marca d'água @handle | P1 |
| Diagramas | LineDraw, CurvedArrow, FlowPath | Traço que se desenha (`stroke-dashoffset`); seta curva; fluxo animado ao longo de um caminho | P1 |
| Diagramas | TreeDiagram, Flowchart, TableDraw, BitBoxes | Primitivas da lousa dev | P2 |
| Diagramas | HandDrawnAnnotation, PenCursor | Círculo ou rabisco desenhado; lápis que segue a ponta da linha | P2 |
| Interface | DeviceMock, WindowFrame, UICursor/TapButton | Moldura de celular/notebook; janela falsa com barra; cursor clicando, botão "SEGUIR" tocado | P1 |
| Interface | SpecTableHighlight, WinnerBadge, ReactionMascot | Tabela de specs com coluna destacada; coroa no vencedor; avatar no canto que troca de pose | P2 |
| Composição | SplitScreen, Letterbox, SpeedBadge, CTAEndCard | Tela dividida; tarjas; selo de acelerado; card final de CTA | P2 |
| Fundos e textura | Grain, MeshGradient (CSS/canvas 2D) | Ruído com semente por quadro; gradiente com fase dada pelo quadro | P1 (Grain) / P2 |
| Fundos e textura | Particles, FilmDamage/LightLeak, PaperCutout, preset Neon/Retro | Partículas com semente; textura de filme; recorte de papel | P2 |
| Transições | Cut (padrão), ClipWipe, ZoomBlurPunch/whip | Corte seco; wipe com clip-path; zoom ou whip com blur | P1 (Cut, ZoomBlurPunch) / P2 |
| Transições | Glitch, GLTransition | Glitch com semente; shaders gl-transitions (MIT) só com GPU | P3 |
| Mídia | KenBurns, ImageLayer, VideoLayer | Zoom/pan em imagem; imagem; vídeo pré-extraído pelo FFmpeg | P1 |
| Mídia | LottieLayer | `lottie-web` com `goToAndStop(f, true)`, sem expressões (o lottie-web usa `eval` nelas) | P2 |
| Ritmo | ZoomPulse, SeamlessLoop | Pulso de zoom reutilizável; helper em que o último quadro casa com o primeiro | P2 |
| Áudio | Sonify | Trilha gerada pelos dados | P1 |

Marquee e Glitch não apareceram em nenhum vídeo analisado e ficam com
prioridade baixa. Fundos e transições ficam em CSS e canvas 2D: WebGL em
headless sem GPU depende do SwiftShader, que está sendo descontinuado.

### 8.3. Templates

**Prioridade 1** (forte evidência e 100% viáveis em HTML):

1. **DataSound — "If [X] had sound"**: especificação completa abaixo. É a
   primeira peça.
2. **Palco preto tech** (speedy_devv: 18,4 mi, 10,9 mi e 6,3 mi):
   - Fundo preto, legenda `progressive` no topo (~18%) e SelectionBox na
     palavra-chave; emoji pode vir dentro da frase.
   - Palco central de 25–70% com mockups de dispositivo ou imagens.
   - Rótulos curtos em caixa alta espaçada com linha-guia.
   - SourceFootnote em cinza (75–85%) e mascote reagindo no canto (75–100%).
   - Tabela de specs com coluna destacada e coroa no vencedor; lado a lado
     rotulado.
   - É a segunda peça.
3. **Lousa dev** (kodekloud: 7,7 mi e 2,6 mi):
   - Fundo preto e fonte manuscrita local (licença OFL, a escolher; sem web
     font).
   - Rótulo laranja pequeno em ~14% e título digitado palavra a palavra em
     17–23%, com sublinhado tracejado.
   - Canvas de diagrama em 25–80%, que vai se construindo por 2 a 3 minutos
     sem cortes: ícones e tabelas desenhados por traço, menu com cursor
     clicando, setas com contador, árvore, fluxograma, terminal com semáforo
     macOS.
4. **Pill na palavra-chave** (charles.zhengg: 12,7 mi):
   - Título-gancho com pill colorido na palavra-chave em 17–25%, por 2–3 s,
     que depois escurece sobre o B-roll.
   - Legenda `pill` em 70–75%. Precisa de camada de B-roll (imagem ou vídeo
     pré-extraído).
5. **Curiosidade pt-BR com palavra-soco** (desmontandoomundo: 20,7 mi e
   17,1 mi; explicando3d: 3,4 mi):
   - Legenda `punch`, TitleBand opcional (faixa escura com texto amarelo em
     caixa alta, ~12%), LeaderLineLabel, ChipLabel, setas vermelhas e
     SpeedBadge.
   - CTA "comenta X 👇" e HandleWatermark.
   - Os personagens 3D ficam fora; o visual vem de imagens com KenBurns e
     anotações.
6. **Mapas:**
   - Comparação "A = B × N": cabeçalho com equação de bandeiras (~8%) e
     SpriteSwarm enchendo o território, 3–5 s por comparação.
   - Linha do tempo de território: ano grande em itálico bold no terço
     superior, fronteiras que se transformam a cada 1,5–3 s.

**Prioridade 2:**

- Tipografia cinética (f9toeasyease: 644 mil curtidas): palavras empilhadas
  em tamanhos mistos, palavra-chave colorida, eco e impacto final.
- Flat estilo kurzgesagt.
- Demonstração matemática (traçado de epiciclos com ponta brilhante, contador,
  mapa preenchido no fim).
- Tela dividida com contador "DAY 1→100".
- Faixa de manchete + mídia + legenda em blocos.
- Palavras empilhadas no gancho → explicação → sigla.
- Produto com tipografia cinética (duas palavras por cena, logo e anéis no
  fim).
- Corte anotado (imagem com fluxos, setas e rótulos).
- Legenda em janela.

**Fora do escopo do motor:** personagens 3D realistas. Os templates de cena
narrativa entram como estruturas de cena: Gancho → Revelação, Contagem
regressiva / Top N com NumberBadge, Mito × Verdade com carimbo
"FALSO/VERDADE", Fatos em sequência rápida (um bloco a cada 5–7 s).

### 8.4. Especificação do DataSound

Medido em 5 canais (Vector_Fox, Sneaky Numbers, Inside The Surface,
HypnoPhysics, The History Chart), com vídeos de 1,9 a 28,3 mi de views.

- **Estrutura:**
  - 24–25 s com 5 a 7 métricas, ~3,3–4 s cada (de 2 a 6 s).
  - Sem intro: abre direto na primeira métrica.
  - Template com `durationRule: perItem`.
- **Cada métrica:**
  1. Corte seco, com nova cor saturada (ciano, rosa, roxo, laranja, verde,
     vermelho), novo GhostIcon, gráfico zerado e contadores recomeçando.
  2. A linha se desenha da esquerda para a direita, com tempo linear em x
     (anos), puxada por um ponto branco brilhante.
  3. O eixo Y é fixo durante a métrica (de 0, ou do mínimo, até o pico da
     série): a linha começa na altura real e só toca o topo no pico. A escala
     aparece no canto superior esquerdo do gráfico. O reescalonamento dos
     vídeos de referência fica como opção (`yScale: "rescale"`); decisão do
     usuário em 11/12/2026.
  4. Os contadores de ano e de valor acompanham a ponta da linha.
  5. Quando a linha chega à borda direita, corta para a próxima métrica.
- **Zonas** (% da altura de 1920):

  | Zona | Altura | Conteúdo |
  |---|---|---|
  | Pílula fixa | ~9–11% | Pílula branca com texto preto ("If History Had Sound 🔊"), 60–70% da largura, centralizada, igual o vídeo inteiro |
  | Título da métrica | ~18% | Caixa alta pequena, na cor da métrica |
  | Paginação | ~22% | PaginationDots |
  | Gráfico | 27–77% | GhostIcon em cinza ou na cor da métrica (~30% da largura), centralizado atrás |
  | Eixo X | ~77% | Marcas de ano |
  | Ano | ~85% | Pequeno, na cor da métrica |
  | Valor | ~88% | Branco, bold ("157M", "1.6M km²", "29.0 YEARS") |
  | Fonte | 90–95% | Letra miúda |

- **Fundo:** preto.
- **Variantes:**
  - área preenchida translúcida sob a linha;
  - linha em degraus (recordes);
  - mapa-múndi com o território preenchendo e a curva de km² sobreposta;
  - papel escuro texturizado com título serifado, linha vermelha e lápis
    desenhando.
- **Áudio:** Sonify. O tom provavelmente acompanha o valor (inferido, não
  verificado).
- **Dados:** cada métrica referencia uma série do `data[]` do documento, com
  fonte obrigatória. O rodapé mostra a fonte.

## 9. Voz

**Estado atual:**

- Kokoro ONNX 0.6.0 na CPU (`worker/narration/narrate.py`), 24 kHz mono, só
  `en-us`/`en-gb` (`NarrationService.cs`).
- A voz `am_michael` passou na audição cega como base, mas soa sintética.
- O Qwen3-TTS 0.6B foi tentado com PyTorch ROCm na RX 9060 XT: carregou, mas
  travou nas três tentativas sem gerar áudio (`docs/production-roadmap.md`,
  Marco 0).
- O roadmap registra "ROCm 10.2", mas a pesquisa só achou versões até 7.1x nas
  notas da AMD. Reconfira a versão no ambiente.

**Candidatos** (licença comercial e que cabem em 8 GB):

| Modelo | pt-BR | Inglês | Pontos | Licença | Caminho na RX 9060 XT |
|---|---|---|---|---|---|
| Qwen3-TTS 1.7B (CustomVoice, Base, VoiceDesign) | Sim, mas sem voz pronta nativa: clonar ou desenhar | Bom (Ryan, Aiden) | Controle de emoção e ritmo por instrução em texto; clonagem com ~3 s | Apache-2.0 (código e pesos) | A: GGUF via qwentts.cpp com Vulkan (foge do ROCm, não testado em AMD). B: PyTorch ROCm com correções |
| Chatterbox Multilingual V3 + finetune pt-BR | Sim (finetune MIT, sem métricas) | Bom | `exaggeration`/`cfg` | MIT; todo áudio sai com marca d'água Perth; projeto aposentado em ago/2026 | PyTorch ROCm ou ONNX DirectML da comunidade |
| VoxCPM2 | Sim | Bom | Design de voz por descrição; a saída varia entre gerações | Apache-2.0 | PyTorch ROCm; ~8 GB de VRAM (no limite da placa) |
| Kokoro 82M (atual) | `pm_alex`, `pf_dora` sem nota; fonética pt fraca | `af_heart` nota A | Só velocidade | Apache | CPU (já em uso), referência inferior |
| Piper pt_BR faber | Nativo, robótico | — | — | Vozes MIT | CPU, referência inferior |

**Descartados:**

- **Por licença:** Fish Audio Drama 3 (Community License: comercial só abaixo
  de US$ 500 mil de receita anual; também não cabe na placa), Voxtral (CC
  BY-NC), OmniVoice (pesos CC-BY-NC), F5-TTS pt-BR (CC-BY-NC), Higgs Audio e
  Breeze (não comerciais), XTTS-v2 (CPML) e Spark (NC).
- **Por qualidade baixa em pt-BR:** IndexTTS2 e os demais.

**Prováveis causas do travamento do Qwen** (hipóteses):

- FlashAttention 2 com bf16 no exemplo oficial: o FlashAttention 2 não existe
  no ROCm para Windows.
- bf16 em GPU AMD.
- Busca de kernels do MIOpen; uma issue com a mesma placa resolveu com
  `torch.backends.cudnn.enabled=False`.
- GPU integrada escolhida no lugar da RX.

Próxima tentativa: `attn_implementation="sdpa"` (ou `eager`), fp16, cuDNN
desligado, `HIP_VISIBLE_DEVICES` fixado e timeout por etapa. Limites oficiais
do ROCm no Windows: só PyTorch, Python 3.12, sem treino, e é preciso desligar o
Smart App Control.

**Voz pt-BR:** clonar exige uma voz real com consentimento e licença (do
usuário, de alguém da equipe ou de um locutor contratado). A alternativa é
desenhar uma voz por descrição. A decisão fica com o usuário na F0.

**Humanização, com qualquer modelo:**

- **Normalização pt-BR antes do TTS:** números, datas, R$, siglas, ordinais e
  horas (`num2words` tem `pt_BR`). Nunca deixar o modelo adivinhar.
- **Pausas:** dividir por frase, com 150–300 ms entre frases e 400–700 ms entre
  parágrafos.
- **Ênfase:** pela pontuação e por instruções de estilo por trecho (Qwen,
  VoxCPM). Nenhum candidato tem SSML de verdade.
- **Pós-processamento:** respiração real baixa (−30 a −40 dB) nos cortes de
  parágrafo, passa-altas ~80 Hz, de-esser leve, room tone baixo e loudnorm em
  dois passes.
- **Ritmo de Shorts:** 140–160 palavras por minuto (fonte: blogs; medir na
  prática).

**Plano de teste (F0):**

- **Corpus:** 30 frases por idioma: 10 narrativas, 5 com emoção ou fala de
  personagem, 5 com números/datas/R$/siglas já normalizados, 5 longas e 5
  ganchos de 3–8 palavras.
- **Geração:** 3 seeds por frase, normalização a −16 LUFS e nomes de arquivo
  aleatórios.
- **Audição cega:** nota de 1 a 5 em naturalidade, expressividade e
  pronúncia, com pelo menos 3 ouvintes (nativos de pt-BR para o pt-BR). Kokoro
  e Piper entram como âncoras.
- **Métricas objetivas:** WER/CER pelo Whisper do pipeline, RTF a frio e a
  quente, pico de VRAM, determinismo (mesma seed duas vezes, hash do PCM) e
  taxa de travamentos (timeout de 120 s).
- **Critério:** nota pelo menos 0,5 acima do Kokoro, WER de até 3% e RTF ≤ 1
  na GPU.

## 10. Fases

Cada fase termina com testes, diff revisado, documentação atualizada e
validação completa conforme o `AGENTS.md`. O commit só acontece quando o
usuário pedir.

### F0 — Medições de render e voz

Objetivo: confirmar com números as escolhas de render e escolher o modelo de
voz antes de escrever o motor.

- **Onde:** uma Skill de benchmark isolada, como
  `skills/clipforge-milestone-zero-benchmarks/`. Por exemplo,
  `skills/clipforge-animation-benchmarks/`, com scripts e um
  `references/results.md`. Não toca no código de produto.
- **Medições de render:**
  1. `WEBGL_debug_renderer_info` dentro do headless-shell mostra a RX 9060 XT
     via D3D11, e não a GPU integrada, WARP ou SwiftShader.
  2. `beginFrame` no Windows: sondagem, warm-up de fontes e ms por quadro em
     1080×1920, comparado com `Page.captureScreenshot`.
  3. JPEG q80/q92 contra PNG, com e sem `optimizeForSpeed`: ms por quadro e
     legibilidade de texto colorido (SSIM).
  4. Curva de 1/3/4/5/6/8 workers: fps somado, RAM, CPU e GPU.
  5. A mesma cena com e sem GPU (blur, sombras, gradientes).
  6. `libx264 slow` contra `h264_amf`: fps de encode com os workers rodando e
     qualidade no mesmo bitrate.
  7. Estabilidade: render de 10 minutos com AMF ligado. Há relatos de
     travamento do motor de vídeo das RDNA 4 com drivers recentes.
- **Medições de voz:** o plano de teste da seção [9](#9-voz), com os três
  candidatos e as âncoras.
- **Aceite:**
  - Números registrados.
  - Decisões anotadas no [Registro de decisões](#11-registro-de-decisões):
    método de captura, formato do quadro, número de workers, encoder de
    rascunho e modelo de voz com o caminho de execução.
  - O usuário escolhe a voz pela audição cega.
- **Estimativa da pesquisa,** a confirmar: 25–45 fps somados em motion
  típico e 10–20 fps com blur pesado; um clipe de 60 s em ~40–90 s. A pesquisa
  estimou (sem benchmark publicado) que render por navegador fica 3 a 10 vezes
  mais lento que overlays puros de FFmpeg.

### F1 — Fundação

Objetivo: o caminho completo do documento ao MP4 com um template trivial.

Entregas:

- **Pacote `animation/`:** `time/`, `runtime/`, `brand/`, um template
  trivial (título + fundo) e o lint de código de determinismo.
- **Manifesto:** formato definido e gerado no build.
- **Contrato:** `clipforge.animation-document` v1 com parser e validação no
  Core, e testes com fixtures válidas e inválidas.
- **Renderer:** headless-shell, captura escolhida na F0, workers, chunks,
  FFmpeg nos perfis de rascunho e entrega, rede bloqueada, progresso e
  cancelamento.
- **Backend:** store com revisões, job `AnimationRender` com as duas vagas do
  `HeavyWorkGate`, probe, promoção atômica, recuperação após reinício e
  endpoint de PNG de quadro.
- **Setup:** script que baixa o headless-shell com versão fixada (por exemplo,
  `scripts/setup-animation.ps1`) e instruções no `README.md`.

Aceite:

- O render duplo da mesma revisão sai idêntico.
- O probe confere tamanho, fps e duração.
- Cancelar no meio limpa os parciais.
- Documento inválido é rejeitado com erro claro.
- Contrato e endpoints aparecem no `docs/index.html` e no `AGENTS.md`.

### F2 — Primeira peça: DataSound

Objetivo: um vídeo DataSound completo de 24–25 s, em 1080×1920, com áudio.

Entregas:

- **Elementos:** DataLineChart (`linear` e `step`, área opcional),
  NumberTicker, PaginationDots, GhostIcon, pílula/NumberBadge,
  SourceFootnote, Grain e Cut.
- **Dados:** seção `data[]` do contrato com fonte obrigatória e validação.
- **Template:** `data-sound.metric` e a estrutura de cena com `perItem`.
- **Áudio:** Sonify determinístico e mix com música opcional do catálogo de
  faixas.
- **Lint:** área segura (mínima bloqueando, conservadora avisando), tamanho de
  texto, flash e contraste.

Aceite:

- O vídeo segue a especificação da seção [8.4](#84-especificação-do-datasound).
- Os quadros do Player e do render batem.
- O lint passa.
- O usuário aprova a peça.

### F3 — Studio

Objetivo: criar, ajustar e renderizar pela interface. Pode correr junto com a
F2 depois da F1, em arquivos separados.

Entregas:

- página `/animation` com cenas, escolha de template, formulário gerado pelo
  manifesto e Player com scrub;
- guias de área segura, resultado do lint e botões de rascunho e entrega;
- estados de carregamento, falha, progresso e cancelamento;
- checagem de paridade com o PNG de quadro do backend.

Aceite: o fluxo completo na interface, com `npm run build` e `npm run lint`
limpos.

### F4 — Voz e legendas

Objetivo: narração humana em pt-BR e inglês sincronizada com legendas.
Segunda peça: Palco preto tech.

Entregas:

- **Narração:** modelo escolhido na F0 integrado ao módulo de narração, com
  pt-BR e inglês, normalização de texto pt-BR, pausas e pós-processamento.
  Isso amplia o `NarrationService` além de `en-us`/`en-gb` e exige
  atualizar o contrato e os testes da narração.
- **Tempo:** Whisper sobre o áudio gerado → índices de palavras → `timing` das
  cenas e da legenda.
- **Legenda:** componente `Caption` com os modos `punch`, `progressive`,
  `pill` e `minimal`.
- **Elementos:** SelectionBox, DeviceMock, LeaderLineLabel, ChipLabel,
  ReactionMascot e SpecTableHighlight, conforme o template precisar.
- **Template:** Palco preto tech.

Aceite:

- A legenda bate com a fala.
- A narração passa no critério da audição.
- O lint "narração não cabe na cena" funciona.

### F5 — Biblioteca e modo overlay

Entregas:

- **Templates:** os restantes da prioridade 1 (Lousa dev, Pill na
  palavra-chave, Curiosidade pt-BR, Mapas).
- **Elementos:** os P2 necessários e as estruturas de cena narrativa.
- **Modo overlay:** render com alpha (PNG ou ProRes 4444) só dos trechos com
  gráfico, composto pelo FFmpeg sobre o vídeo na sequência de edição.
- **Contrato da sequência:** integrar o overlay exige mudar o contrato da
  sequência (uma faixa de gráficos), com compatibilidade com as versões
  anteriores, como pede o `AGENTS.md`.

Aceite: cada template tem fixture, quadros dourados e uma peça aprovada.

### F6 — Autoria com Claude

Entregas:

- Skill `skills/clipforge-animation-composer/`, com o fluxo:
  1. narrativa: gancho de até 3 s, arco e cenas nomeadas;
  2. aprovação do usuário;
  3. documento;
  4. lint;
  5. prévia com PNG de quadros (o do meio de cada cena e uma folha de
     contato);
  6. ajuste por cena nomeada;
  7. render.
- Pacote de intercâmbio versionado para GPT/Claude, que produz só o
  documento e os dados com fonte.
- Guia para o Claude Code criar templates novos no repositório: manifesto,
  testes, quadros dourados e revisão no git.
- Arquivo de marca/motion por kit, lido antes de animar: tokens, curvas,
  durações e tom.

Aceite: uma peça completa criada pela Skill sem edição manual do documento.

### F7 — Extras

Sob demanda:

- LottieLayer (sem expressões);
- GLTransition e efeitos WebGL quando houver GPU;
- Globe;
- SeamlessLoop;
- tipografia 3D em CSS;
- 60 fps e outros formatos de quadro, se um caso justificar.

## 11. Registro de decisões

Acrescente as decisões das fases aqui, com data.

| Data | Decisão | Origem |
|---|---|---|
| 10/12/2026 | Decisões da seção [2](#2-decisões-tomadas) | Conversa de planejamento com o usuário |
| 10/12/2026 | Navegador fixado em `chrome-headless-shell` **159.0.8154.59** (o estável do Chrome for Testing e a revisão do puppeteer-core 26.1.0 nessa data), no lugar de 157/158 | F0 render; confirmado pelo usuário |
| 10/12/2026 | Captura por `HeadlessExperimental.beginFrame` (30,8 ms/quadro contra 50,2 ms do `Page.captureScreenshot` em 1080×1920), com `captureScreenshot` como fallback | F0 render |
| 10/12/2026 | Flags obrigatórias além das do §6.6: `--disable-features=SkiaGraphite` (com o Graphite a captura leva 1,3–2 s e a cena pesada perde o determinismo), `--disable-lcd-text` (sem ela o texto sai com franjas coloridas) e `--force-device-scale-factor` no rascunho com beginFrame | F0 render |
| 10/12/2026 | GPU escolhida só por flags: `--use-angle=d3d11 --enable-gpu-rasterization --ignore-gpu-blocklist` e `--use-adapter-luid` com o LUID da RX lido do DXGI **em decimal** (em hexadecimal o Chromium desliga a GPU sem avisar); conferir `WEBGL_debug_renderer_info` ao iniciar cada worker. BIOS e configuração gráfica do Windows não foram necessárias | F0 render |
| 10/12/2026 | Quadro opaco em JPEG q92 (mesmo custo do q80, SSIM do pior recorte de texto 0,987/0,971); PNG com `optimizeForSpeed` só com alpha | F0 render |
| 10/12/2026 | 5 workers (124 fps somados em cena típica e 67 em cena pesada, cerca de 3× a estimativa; o gargalo é a CPU) | F0 render |
| 10/12/2026 | Encoder: `h264_amf` no rascunho **e na entrega** (VMAF igual ou maior que o `libx264 slow` no mesmo bitrate, sem disputar CPU com os workers); `libx264 slow` fica como alternativa e como caminho sem GPU AMD. As tags BT.709 exigem `setparams` no FFmpeg 9. Teste de 10 min com 5 sessões AMF sem travamento | F0 render; entrega confirmada pelo usuário |
| 10/12/2026 | Nome do módulo e do contrato mantidos: módulo Animation (`/animation`) e `clipforge.animation-document` | Orquestração da F1 |
| 11/12/2026 | Voz medida (1.395 gerações, WER pelo Whisper do pipeline): Qwen3-TTS 1.7B roda no ROCm sem travar (0 falhas em 372 gerações) com o melhor WER em pt-BR (voz desenhada 2,09%, clone 1,86%), mas RTF ~1,5; VoxCPM2 tem RTF ~0,9–1,0 e WER pt-BR 3,25%, com VRAM estourando 8 GB; Chatterbox pt-BR descartado por fala descontrolada (WER 10–16%). Nenhum candidato pt-BR passa WER ≤ 3% e RTF ≤ 1 ao mesmo tempo. A escolha fica com o usuário depois da audição cega | F0 voz |
| 11/12/2026 | Modelo de voz: **Qwen3-TTS 1.7B** via PyTorch ROCm na RX 9060 XT (caminho B), para pt-BR e inglês. O critério RTF ≤ 1 deixa de ser obrigatório: o render de voz roda no desktop e pode levar ~1,5× a duração do áudio. A identidade da voz pt-BR (desenhada ou clone do usuário, com consentimento) fica para depois da audição cega; a F4 suporta as duas | Usuário |
| 11/12/2026 | Audição cega (um ouvinte, o usuário) muda a escolha da voz: **pt-BR = clone da voz do usuário no VoxCPM2** (nota 5/5/5; o clone no Qwen soou robótico, 1/1/5) e **inglês = Kokoro `am_michael`**, que já está no pipeline. Substitui a escolha do Qwen feita antes da audição. A F4 precisa manter o VoxCPM2 abaixo de 8 GB de VRAM e fixar a seed | Usuário |
| 11/12/2026 | DataSound: eixo Y **fixo por métrica** (de 0 ou do mínimo até o pico da série) como padrão, no lugar do reescalonamento contínuo do §8.4: o usuário achou estranho a linha "já começar no topo" e o ponto ficar preso lá, e pediu a leitura normal de gráfico. O modo `rescale` fica como opção. Dados reais com fonte (6 métricas do Our World in Data) aceitos pelo usuário | Usuário |
| 11/12/2026 | Narração multimotor: Kokoro, Qwen3-TTS 1.7B e VoxCPM2 ficam selecionáveis por voz (`engine:voz`), com padrão por idioma em configuração (pt-BR → `voxcpm2:clone-user`, inglês → Kokoro `am_michael`). Nenhum motor é removido por não ser o padrão. Pesos só locais e com hash fixado; a referência da voz do usuário fica fora do repositório | Usuário e F4 |
| 11/12/2026 | Toda narração gerada é transcrita pelo Whisper do pipeline num job próprio (`narration_transcribe`): inglês mantém `small.en`, pt-BR usa `small` com `pt`. Essa transcrição dá os índices de palavras usados pelas cenas e pela legenda | F4 |
| 11/12/2026 | pt-BR de ponta a ponta: `clipforge.production-brief` v2, `clipforge.script-import` v2 e `clipforge.script-package` v2, com as v1 ainda aceitas; roteiro pt-BR estimado a 180 palavras por minuto (calibrar com produções reais) | F4 |
| 11/12/2026 | Legenda `text.caption` com os modos `punch`, `progressive`, `pill` e `minimal`; palavras-chave por índice de palavra da transcrição; legendas de baixo acima de y 1300 por padrão; template `tech-stage.scene` (Palco preto tech) | F4 |
| 11/12/2026 | Regra `scene.narration.does_not_fit` (bloqueia) nos dois validadores: o fim de uma cena não pode cortar uma palavra com mais de 3 quadros de cada lado | F4 |
| 11/12/2026 | Efeitos de blur e sombra borrada que mudavam pixels conforme a ordem dos quadros foram retirados dos elementos do Palco preto tech, para manter o render determinístico | F4 |
| 11/12/2026 | Palavra de duração zero do Whisper (início = fim) ocupa um quadro nos dois validadores (fim = max(teto, início + 1)); na legenda, blocos que entrariam no mesmo quadro se juntam mesmo passando do limite do modo, para nenhuma palavra sumir. Fixtures compartilhadas `narration-zero-length` | F4 fechamento |
| 11/12/2026 | Lint de layout: a escala desenhada de um elemento ignora a diferença de até 0,5 px do arredondamento do `offsetHeight` (uma borda de 3 px medida como 2,99 px dava `lint.stroke.too_thin` falso no SelectionBox da legenda) | F4 fechamento |
| 14/12/2026 | F5: o usuário autorizou baixar a fonte manuscrita **Caveat** (OFL) para a Lousa dev, a **JetBrains Mono** (OFL) para chips, rótulos e terminal, e, para Mapas, `d3-geo` e `topojson-client` (ISC), `world-atlas` (Natural Earth, domínio público) e as bandeiras SVG do `flag-icons` (MIT). Tudo fica local; nada é acessado durante o render | Usuário |
| 14/12/2026 | F5: templates feitos sob demanda, um por vez, e a meta de qualidade é a das referências analisadas (§7 e §13); cada template só fecha com a peça aprovada pelo usuário | Usuário |
| 14/12/2026 | Fontes da F5 instaladas: Caveat 2.000 (token `hand`) e JetBrains Mono 2.304 (token `mono`) como TTF variável em `animation/fonts/`, depois de `display` e `body` na marca Pixel; o Studio e o harness dourado carregam todas as fontes da marca | F5 Lousa dev |
| 14/12/2026 | Mapas: pacotes `d3-geo` 3.1.2, `topojson-client` 3.1.0, `world-atlas` 2.0.2 (o pacote é ISC; os dados são Natural Earth, domínio público) e `flag-icons` 7.8.0, com versões exatas; atlas 110m (não o 50m), só bandeiras de até 24 KB (14 com brasão ficam fora, entre elas Espanha e México); países como uniões de países atuais, sem fronteiras históricas. Números dos exemplos com fonte (World Bank `AG.SRF.TOTL.K2`, página "EU countries") | F5 Mapas |
| 14/12/2026 | Modo overlay: `clipforge.sequence-document` v5 (faixa `graphics:overlay` acima do B-roll, gravada só com item; retirar o último volta aos bytes da v1–v4) e `clipforge.animation-render-input` v3 (perfil `overlay`, trecho de quadros com fundo transparente; os outros perfis continuam v2). Formato **MOV de PNG** escolhido por medição (69 ms e 2,06 MB por 90 quadros, alpha exato) contra ProRes 4444 (1,8 s, 4,43 MB, alpha ±1). A cor do gráfico segue a do vídeo, como o B-roll | F5 overlay |
| 14/12/2026 | Overlay **sem áudio** (revisão com narração, música ou Sonify é recusada): decisão conservadora; levar o áudio da animação à mixagem da sequência fica pendente de regra do usuário | F5 overlay (pendente do usuário) |
| 14/12/2026 | Chips em **JetBrains Mono**: `label.chip` v2 e `tech-stage.scene` v2 (token `mono`, espaçamento 0,04 em); as v1 continuam no catálogo com os mesmos quadros; os templates novos da F5 já nascem com o chip mono | Usuário; F5 fechamento |
| 14/12/2026 | Store de assets do projeto de animação na API (importação idempotente por SHA-256) e quadros de vídeo extraídos só no intervalo que a composição mostra, iguais no Player e no render, até 10 800 por render; sai o teto de 30 s | F5 fechamento |
| 14/12/2026 | Erro de validação `template.frame_beyond_scene` nos dois validadores (quadro de entrada, revelação ou carimbo depois do fim da cena) e aviso estático `template.dev_board.pen_over_text` (lápis sobre texto), calculado pelo pacote `animation/` no Studio e no lint, fora dos validadores porque depende da geometria dos traços | Usuário; F5 fechamento |
| 14/12/2026 | `constraints.alpha: true` em todo elemento que só desenha as próprias formas (`text.*`, `label.*`, `diagram.*`, `map.*`, `data.*`, `ui.*`); templates, `basic.*`, `texture.grain` e `media.*` continuam sem alpha | F5 fechamento |
| 11/12/2026 | Contratos v1 fechados: `clipforge.animation-document`, `clipforge.animation-manifest` e `clipforge.animation-render-input`, com catálogo de erros comum ao C# e ao TS (`docs/index.html#motor-animacao`) | F1 |
| 11/12/2026 | Limites do documento: até 120 cenas, 32 camadas por cena, 32 séries de 2 a 2000 pontos, 2 MiB; acima de 5400 quadros (180 s) é erro e acima de 2700 (90 s) é aviso | F1 |
| 11/12/2026 | Texto mínimo de 24 px e traço mínimo de 3 px em 1080×1920 (bloqueiam); contraste e flash ficam para a F2 | F1 |
| 11/12/2026 | Entrega em `h264_amf` com `-b:v 14M -maxrate 16M -bufsize 32M`; conferir na F2 com a peça real (na cena pesada da F0 o x264 crf18 usou ~17 Mbps) | F1 |
| 11/12/2026 | `audio.music` e `audio.sonify` ficam fora da v1 do documento e entram na F2 numa v2 com leitura da v1 | F1 |
| 11/12/2026 | Camada referencia o elemento por `{ id, version }`, como o template; o manifesto ganha a regra de duração `range` (`minFrames`/`maxFrames`) | F1 |
| 11/12/2026 | Render duplo idêntico: mesma revisão, perfil, plano e ambiente geram o mesmo `frame-hashes.json` (SHA-256 de cada captura antes do FFmpeg); entre planos diferentes, PSNR ≥ 60 dB por quadro. Plano estático: chunk k no worker k mod W, página nova por chunk | F1 |
| 11/12/2026 | O renderer nunca promove o vídeo: grava o parcial e informa o probe; a API confere com ffprobe e promove. `runtime.bundleSha256` é o SHA-256 de `dist/runtime/runtime.js` e o renderer recusa bundle divergente (`render.bundle_mismatch`) | F1 |
| 11/12/2026 | Checagens da narração na ordem `not_found` → `transcript_missing` → `transcript_mismatch` → `transcript_not_found` → `transcript_hash_mismatch` → `transcript_incompatible` | F1 |
| 11/12/2026 | Revisões do motor guardadas em arquivos em `data/animation` (sem tabelas novas no SQLite); o `HeavyWorkGate` passou a ter peso e o render de animação ocupa as duas vagas, mantendo a reserva da transcrição | F1 |
| 11/12/2026 | `clipforge.animation-document` v2 acrescenta só `audio.music` (faixa do `clipforge.track-catalog`, volume, ducking, `startSeconds`) e `audio.sonify`; a v1 continua sendo lida, salva e renderizada com os mesmos quadros, e a composição v1 mantém a forma v1 | F2 áudio |
| 11/12/2026 | `clipforge.animation-render-input` v2: `audio` passa a ser `audio.mix` (WAV final montado pela API); o renderer ainda lê a v1 (`audio.narration`) e só codifica, sem mixar. O mesmo contrato ganha o perfil `lint` (resultado `lint.json`, validado pelo Core) | F2 áudio e lint |
| 11/12/2026 | Sonify: a altura segue o valor da cabeça da linha (`mode: "pitch"`), `scale: "series"` por padrão (domínio do último quadro da métrica; `screen` deixava séries crescentes coladas no agudo), 220–880 Hz em escala exponencial, onda triangular na demo. **Provisório** até o usuário ouvir a demo | F2 áudio |
| 11/12/2026 | Mix na API: −14 LUFS integrados e −1 dBTP (loudnorm em duas passadas, 48 kHz estéreo); música abaixada 12 dB sob as palavras da transcrição (ataque 120 ms, volta 350 ms) | F2 áudio |
| 11/12/2026 | Limites do lint de layout: contraste 4,5:1 (texto normal) e 3:1 (grande), aviso até +0,5; tolerância de 1 px nas áreas seguras (caixas sub-pixel); flash acima de 3 por segundo é erro; trecho sem variação por mais de 3 s é aviso | F2 lint |
| 11/12/2026 | Erros de lint bloqueiam o render de entrega (422 `animation.lint_blocking`); o rascunho nunca espera o lint e avisos nunca bloqueiam | F2 lint |
| 11/12/2026 | DataSound: rótulos de ano ainda não alcançados pela linha passam de `#5C5C5C` (2,93:1, `lint.contrast.low`) para `#858585` (~5,3:1 sobre o fundo medido); o traço do tique continua `#5C5C5C` | F2 fechamento |
| 15/12/2026 | Intercâmbio GPT/Claude: `clipforge.animation-package` v1 (exportação determinística com briefing, marca e guia, catálogo, limites, palavras da transcrição por índice e documento atual) e `clipforge.animation-import` v1 (só documento e dados com fonte, validado como `POST /revisions` antes de gravar). Idempotência pelo SHA-256 do arquivo com recibo em disco; 409 só para revisão atual ou manifesto que mudaram, 422 para o resto; sem parser TS | F6 intercâmbio |
| 15/12/2026 | Guia de marca e movimento por kit (`clipforge.animation-brand-guide` v1, `animation/src/brand/<kit>.guide.ts`): cita só nomes de tokens e templates, os valores vêm do kit; fica fora do manifesto (o `manifestSha256` não muda) | F6 intercâmbio |
| 15/12/2026 | Kit `lotus` próprio, com guia de tom institucional, reaproveitando os valores dos tokens da Pixel sem duplicá-los | Usuário |
| 15/12/2026 | Templates sob demanda pelo `npm run new` e pelo guia `new-template.md`; primeiro caso real: `flow.handoff` v1 | F6; usuário |
| 15/12/2026 | Área segura do lint: a mínima (bloqueia) não muda; a conservadora (aviso) passa da zona de anúncio para a orgânica (texto crítico y ≤ 1380, legenda y ≤ 1460); aviso novo `lint.text.small` (24 a menos de 32 px em texto crítico e legenda); rótulos de apoio de terminal, fluxograma, bits, tabela e chips marcados como secundários. Entrada que encolhe não gera falso erro | Usuário; pesquisa F6 |
| 15/12/2026 | Overlay **sem áudio** confirmado como regra: o som da peça sobreposta é feito na sequência | Usuário |
| 15/12/2026 | Lousa: anotações `circle`, `underline` e `scribble` ficam fora do aviso `pen_over_text` | Usuário |
| 15/12/2026 | DataSound: `data-sound.metric`/`data-sound.sequence` v2 com layout padrão `safe`; a v1 mantém `reference` e os mesmos quadros | Usuário |
| 15/12/2026 | Mapas: bandeiras de Espanha e México entram (+~168 KB); as outras 12 pesadas seguem sob demanda. `maps.timeline` mantém a contagem dos anos na transição | Usuário |
| 15/12/2026 | Render sem GPU continua falhando (`render.gpu_unexpected`), sem cair para CPU; texto mínimo 24 px e traço 3 px mantidos | Usuário |
| 15/12/2026 | Personagens em 2.5D (`character.person` v1 e `cast.counter` v1: rig vetorial, luz de recorte e sombra, cenário projetado por câmera com paralaxe e foco), sem WebGL nem pacote novo; o protótipo das cenas 01–05 da Lotus 01 foi aprovado como base e não será estendido às 11 cenas. Formato de roteiro para personagens na Skill de autoria (`references/character-script.md`). Rota 3D real (three.js) avaliada: fica para a F7 como prova de um plano | Usuário |
| 15/12/2026 | Voz pt-BR: nova referência do clone gravada pelo usuário (15,3 s, texto lido); vozes ficam no repositório em `voices/<idioma>/` (ignorada pelo Git, nunca commitada), achadas pela API sem variável de ambiente; venv e pesos da narração seguem em `%USERPROFILE%\.cache\clipforge` por causa do OneDrive; a configuração sempre vence a convenção | Usuário |
| 17/12/2026 | `text.reading_speed` conta só texto novo: valor idêntico ao da cena anterior não conta, e repetido nas mesmas props conta uma vez. Regra automática nos dois validadores, em vez de marca por prop no manifesto (sem mudança de contrato, vale para revisões salvas e templates futuros); os exemplos passam de 5 avisos para 1 | Usuário |
| 17/12/2026 | Peças de aceite da F4 refeitas com a voz v3 (clone VoxCPM2 da referência aprovada em 15/12/2026), em `artifacts\animation-f4-v3\`; aguardam a aprovação do usuário. A voz nova fala ~20% mais rápido, e o `tech-stage` tem 3 avisos `lint.text.small` em amostras de entrada de cena, ainda sem decisão | Usuário; P1 |
| 18/12/2026 | Quadros dourados: a página do harness decodifica as imagens antes do primeiro seek, como o `ready` do runtime; um JPEG desenhado abaixo de ½ dependia da corrida entre o raster e o `decode()` da página viva (`flow-handoff` 800 e 834, até 4 níveis no logotipo). Hashes 800 e 834 regravados com o pixel do renderer; verificação nova de ordem de decodificação em toda suíte | P1 |
| 18/12/2026 | Studio: abas Intercâmbio (exportar pacote; importar com prévia e confirmação explícita) e Guia da marca, sem mudança de contrato nem de API; o servidor de desenvolvimento passa a liberar `animation/fonts` (o Player não carregava Caveat e JetBrains Mono no `vite dev` desde a F5) | P1 |
| 18/12/2026 | Quadros de vídeo: os perfis `frame` e `overlay` extraem também o quadro 0, que o `ready` monta (antes, um pedido sem o 0 falhava com `runtime.asset_load_failed` quando o quadro 0 mostrava vídeo). A correção ficou na regra de janelas, TS e Core, com fixtures compartilhadas, e não no runtime: contrato e bundle iguais | P1 |

## 12. Pendências

- **Aprovação das peças:** F2 (DataSound com dados reais), F4
  (`artifacts\animation-f4\`) e F5 (`artifacts\animation-f5\pieces\`) esperam
  a aprovação do usuário.
- **Métricas do DataSound:** revisar com o usuário as métricas reais propostas
  (incluindo se a mortalidade infantil entra).
- **Sonify:** confirmar ouvindo a demo
  (`animation/examples/data-sound-demo-sonify.json`) se o tom acompanha o
  valor; o mapeamento atual é provisório.
- **Imagem nova no seek:** resolvido em 18/12/2026 (§11). Os quadros 800 e 834
  do `flow-handoff` oscilavam por causa da página de teste, não do renderer.
- **3D real:** prova de um plano em WebGL na F7 antes de decidir (pacote,
  contrato e arte de personagens); os personagens 2.5D já são a base.
- **Área segura do carrossel motion:** revisar depois as zonas do módulo de
  carrossel (fora do motor), alinhando com a zona orgânica onde o formato é
  9:16.

## 13. Referências

### Código e documentos do projeto

- Padrão de render por Chromium + FFmpeg: `backend/src/ClipForge.Api/Services/Motion/MotionRendering.cs`, `MotionStore.cs`, `MotionTools.cs`, `skills/clipforge-vertical-ad/renderer/motion.cjs`.
- Orçamento de CPU e fila: `backend/src/ClipForge.Api/Services/JobResourcePolicy.cs`, `JobQueue.cs`.
- Narração: `backend/src/ClipForge.Api/Services/Narration/`, `worker/narration/narrate.py`, `scripts/setup-narration.ps1`.
- Política de provedores e ROCm: `skills/clipforge-milestone-zero-benchmarks/references/provider-policies.md`.
- Benchmarks anteriores de voz e avaliação do Remotion: `docs/production-roadmap.md` (Marco 0 e seção 4.2).
- Arquitetura e contratos: `docs/index.html`.

### Vídeos de referência por template

Links públicos coletados em 10/12/2026. Os prints usados na análise não foram
guardados no repositório, por serem conteúdo de terceiros.

- **DataSound:** youtube.com/shorts/AifG3Mrb3xY, X3WPIeng2F0, sb3fOGYQDto, ghSMd_GZat8, tIw8lDM4Q8g, XE7AHg9Pogc.
- **Palco preto tech:** instagram.com/reels/DeW3kuNM2v5, DeZ-ddqMWFE, DfrdxmWMhY4.
- **Lousa dev:** instagram.com/reels/DezCgDWFFCG, Da2ulyCCC5s.
- **Pill na palavra-chave:** instagram.com/reels/Dev8BHVBea_, DfiQlwOP9CX.
- **Curiosidade pt-BR:** instagram.com/reels/DfK3j32JpGS, DezX76zgi47, Dgk-kiajQyv, Dgu9bQfkwsS; youtube.com/shorts/QvXR9tWHP20, s2ZKh01UZng.
- **Mapas:** youtube.com/shorts/IUl8gZC_cys, END7yMNhuow, KhWmxNUm2lo.
- **Tipografia cinética:** instagram.com/reels/DancUh8zLrN, C71bcTTCeiN.
- **Flat estilo kurzgesagt:** instagram.com/reels/Cx-zg5TsX6A, DffB6fAH3Kx.
- **Demonstração matemática:** instagram.com/reels/Deu22YADP5i.
- **Tela dividida:** youtube.com/shorts/jpj3u8o8pv0.
- **Faixa de manchete:** youtube.com/shorts/5FOry7apDjg, brZCOVlyPPo.
- **Palavras empilhadas:** youtube.com/shorts/MDtAgWRbj58.
- **Produto:** youtube.com/shorts/d51cpyc5exw, 0iWk1q_8Cq4.
- **Corte anotado:** youtube.com/shorts/9IHmNb-9uMo.
- **Legenda em janela:** youtube.com/shorts/wCPYtaVuW2w.
- **"Dia N":** instagram.com/reels/DgsrcoZH22H.
- **Não usar como referência:**
  - youtube.com/shorts/7bj3Dicxa4M, que abre com imagem violenta;
  - o perfil "visualcapitalist" no Instagram, que parece se passar pela Visual
    Capitalist (a conta real é visualcap).

### Fontes externas principais

- **Render:**
  - [chrome-headless-shell](https://developer.chrome.com/blog/chrome-headless-shell)
  - [GPU em headless Chrome](https://chromium.googlesource.com/chromium/src.git/+/main/docs/gpu/using-gpu-hardware-in-headless-chrome.md)
  - [HeadlessExperimental.beginFrame](https://raw.githubusercontent.com/ChromeDevTools/devtools-protocol/master/pdl/domains/HeadlessExperimental.pdl)
  - [HyperFrames](https://github.com/heygen-com/hyperframes), issue [#8888](https://github.com/heygen-com/hyperframes/issues/8888) e PR [#9354](https://github.com/heygen-com/hyperframes/pull/9354)
  - [Remotion: performance](https://www.remotion.dev/docs/performance), [GPU](https://www.remotion.dev/docs/gpu) e [transparência](https://www.remotion.dev/docs/transparent-videos)
  - [AMF no FFmpeg](https://github.com/GPUOpen-LibrariesAndSDKs/AMF/wiki/Recommended-FFmpeg-Encoder-Settings) e [recursos por GPU](https://github.com/GPUOpen-LibrariesAndSDKs/AMF/wiki/GPU-and-APU-HW-Features-and-Support)
- **Licenças:**
  - [Remotion pricing](https://www.remotion.dev/docs/license/pricing) e [FAQ](https://www.remotion.dev/docs/license/faq)
  - [GSAP standard license](https://gsap.com/standard-license/)
  - [React Bits](https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md)
  - [Aceternity](https://ui.aceternity.com/licence)
  - [LottieFiles](https://lottiefiles.com/page/license)
- **Bibliotecas usáveis:**
  - [lottie-web](https://github.com/airbnb/lottie-web)
  - [flubber](https://github.com/veltman/flubber)
  - [gl-transitions](https://github.com/gl-transitions/gl-transitions)
  - [anime.js](https://animejs.com/documentation/), como referência
- **Plataformas:**
  - [YouTube: configurações de upload](https://support.google.com/youtube/answer/1722171)
  - [Meta: Reels](https://developers.facebook.com/documentation/video-api/guides/reels-publishing)
  - [TikTok: mídia](https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide)
  - [TikTok: boas práticas criativas](https://ads.tiktok.com/help/article/creative-best-practices?lang=en)
- **Comportamento:**
  - [Emplifi: fala em Reels](https://www.socialmediatoday.com/news/human-speech-and-presence-help-drive-reels-engagement/815381)
  - [Quso: duração de Shorts](https://quso.ai/research/youtube-shorts-length)
  - [Kapwing: canais de IA](https://kapwing.com/blog/ai-slop-report-the-global-rise-of-low-quality-ai-videos/)
  - [Envato: tendências 2026](https://www.cepic.org/post/envato-launches-its-creative-trends-2026-series-the-future-of-design-music-filmmaking-and-more)
- **Voz:**
  - [ranking de TTS com pesos abertos](https://artificialanalysis.ai/text-to-speech/leaderboard/open-weights)
  - [Qwen3-TTS](https://raw.githubusercontent.com/QwenLM/Qwen3-TTS/HEAD/README.md) e [GGUF](https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF)
  - [Chatterbox pt-BR](https://huggingface.co/ResembleAI/Chatterbox-Multilingual-pt-br)
  - [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2)
  - [vozes do Kokoro](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)
  - [limitações do ROCm no Windows](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/limitations/limitationsrad.html)

Os números de tempo de render, de qualidade de voz e de comportamento das redes
vêm de terceiros ou de estimativas. As fases F0 e F2 os confirmam ou corrigem
nesta máquina.
