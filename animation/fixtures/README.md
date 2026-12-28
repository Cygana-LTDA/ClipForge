# Fixtures dos contratos do motor de animação

Fixtures compartilhadas de `clipforge.animation-document` v2 (e v1),
`clipforge.animation-manifest` v1 e `clipforge.animation-render-input` v2 (e v1). A
especificação normativa está em `docs/index.html`, seção "Contratos
versionados › Motor de animação".

**O validador em C# (`ClipForge.Core`) e o validador em TypeScript (pacote
`animation/`) precisam passar em todas estas fixtures**, com o mesmo resultado.
Uma divergência entre os dois é um defeito, mesmo que um deles "pareça certo".
Não altere uma fixture para fazer um teste passar: mude a especificação primeiro
e atualize as fixtures e os dois validadores juntos.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `manifest/animation.manifest.json` | Manifesto de teste: marcas `pixel` e `test-missing-font`, o template trivial `basic.title-card` v1, entradas `test.*` que exercitam cada tipo de prop e cada `durationRule`, e os elementos `basic.solid`, `basic.text`, `test.image` e `test.square-only`. |
| `manifest/invalid/` | Manifestos inválidos, cada um com `*.expected.json`. |
| `context/default.context.json` | Contexto de validação usado pelas fixtures de documento (exceto as de regra por template). |
| `manifest/templates.manifest.json` e `context/templates.context.json` | Manifesto com versões mínimas de templates reais (`story.hook-reveal`, `story.myth-truth`, `curiosity.scene` e `dev-board.scene` v1, só com as props que a regra lê, mais `text.formula-block`, `media.lottie`, `layout.split-screen` e `character.client` v1) e o contexto que aponta para ele; usados pelas fixtures `documents/*/scene-frame*` da regra `template.frame_beyond_scene` (F5), cuja lista de props é por id e versão de template, e pelas `documents/*/tex-*` da regra `props.tex.invalid`, pelas `documents/*/layer-ref*` da regra `props.layer_ref.not_found` pela `documents/invalid/retired-clients` (personagens retirados) e pelas `documents/*/track*` do valor animado (`test.track` e `test.track-scene`, que só existem aqui; `track-word*` são os pontos por palavra), com versões curtas de `motion.move` v1 e v2 e de `data.ghost-icon` para `layer-ref-ground` e `squash` e um `map.route` v1 curto para a borda do mapa (`documents/invalid/route-crosses-border`). |
| `manifest/sonify.manifest.json` e `context/sonify.context.json` | Manifesto pequeno com `data-sound.metric` e o contexto que aponta para ele; usados pelas fixtures `documents/*/v2-sonify-scene-sounds*` (som por cena) e `v2-sonify-broken-props`. |
| `manifest/rooms.manifest.json` e `context/rooms.context.json` | Manifesto pequeno com `character.client` e `scene.lab-room` v2, e o contexto que aponta para ele; usados pelas fixtures `documents/*/v2-room-shot*` (quando cada tomada começa). |
| `manifest/formats.manifest.json` e `context/formats.context.json` | Manifesto pequeno com elementos das duas telas, só da vertical e só da horizontal, e o contexto que aponta para ele; usados pelas fixtures `documents/*/horizontal-*`, `documents/invalid/vertical-horizontal-only` e `documents/invalid/format-square`. |
| `transcripts/` | Revisão de transcrição de teste: o JSON bruto do worker (`narration-short.whisper.json`), o snapshot que o Core recebe (`narration-short.snapshot.json`) e um snapshot legado sem palavras. |
| `documents/valid/` | Documentos válidos. O `*.expected.json` traz os avisos e a resolução esperada. |
| `documents/invalid/` | Documentos inválidos. O `*.expected.json` traz os erros esperados. |
| `render-input/` | Um exemplo válido de entrada do renderer (v2) por perfil: `draft.json`, `delivery.json` (com `audio.mix`), `frame.json` e `lint.json` (perfil `lint`, com `frames` igual às amostras de `AnimationLint.SampleFrames` para `documents/valid/all-prop-types.json`); `overlay.json` é a única v3 (perfil `overlay`, trecho `[30, 120)` de `documents/valid/all-prop-types.json`, sem `encoder` nem `audio`, saída `.mov`); `compat/delivery-v1.json` é uma entrada v1 com `audio.narration`, que o renderer ainda aceita. |
| `render-plan/cases.json` | Plano de trechos do vídeo: cenas, quais estão em perspectiva, e o `plan` esperado, com e sem `cuts`. O `plan.mjs` do renderer e o `AnimationRenderPlan` em C# rodam todos os casos. |
| `video-frames/cases.json` | Regra de intervalos dos quadros de vídeo pré-extraídos (`media.video` e B-roll em vídeo dos templates; `docs/index.html#animacao-runtime`). Cada caso traz uma composição mínima, os assets e o tamanho simulado de cada vídeo (`videoFrames`), às vezes um cache (`known`) e janelas (`windows`), e espera os usos, os intervalos da fase 1, os quadros planejados, as extrações (na ordem) e o `count`, ou um erro (`frames_limit`, `start_after_end`). O `AnimationVideoFrames` em C# e o `video-frames.mjs` do renderer rodam todos os casos com um FFmpeg simulado (extrair `[s, s + L)` de um vídeo de N quadros produz `clamp(N − s, 0, L)`). |
| `imports/` | Importações `clipforge.animation-import` v1 (F6, `docs/index.html#animacao-intercambio`): `valid/` e `invalid/` com `*.import.json` e `*.expected.json` (`import`, `expectation`, `context`, `valid`, `issues`). `expectation.json` e `expectation-empty.json` são o estado do projeto que o harness compara com `basis` (formato do harness: `projectId`, `currentRevisionId`, `manifestSha256` = SHA-256 de `manifest/animation.manifest.json`). O harness faz o que a API faz: lê o envelope; se ele vale, confere o `basis` e valida o membro `document` com o contexto, com os caminhos do documento prefixados por `/document`. Só o C# roda estas fixtures: o pacote `animation/` não tem parser de importação, porque a Skill e o Studio importam pela API. |
| `brand-guide/brand-guides.json` | Guia de marca (`clipforge.animation-brand-guide` v1) que casa com o manifesto de teste; os testes do Core o mutam para conferir token, valor, fonte e template. |
| `tex/cases.json` | Gramática fechada de TeX (`props.tex.invalid`): as tabelas de comandos e os casos aceitos e recusados, com a posição do erro. O `tex.ts` e o `AnimationTex` em C# conferem as próprias tabelas contra ela; o teste em TypeScript ainda prova que o KaTeX desenha tudo o que a gramática aceita. |
| `lottie/cases.json` | O que um asset Lottie pode ter (`docs/index.html#animacao-assets`): um Lottie de base, os casos que o alteram e textos crus, cada um com os pares (`code`, `path`) esperados. O `lottie.ts` e o `AnimationLottie` em C# precisam devolver o mesmo conjunto; o teste em TypeScript ainda confere as listas aceitas contra o código do `lottie-web`. |
| `lint/passages.json` | Texto que cruza a borda da área segura levado por `motion.move` (`cases`) ou por `motion.path` (`walks`) (`docs/index.html#animacao-lint`): o movimento, os quadros medidos e se o lint aceita. O C# confere os quadros; o lint, que só existe em TypeScript, confere também a resposta. |
| `curves/curves.json` | Curvas de movimento e valores animados: os números esperados por quadro, os extremos, os textos e as listas inválidos com o motivo (`code` e `path`), as faixas, os avisos, o que não se confere sem duração ou palavras, o arredondamento para pixel e os vínculos (`links` com o relógio de cada fonte, `invalidLinks` e `linkRanges`). **Comparação por igualdade, sem tolerância**: `curve.ts` e `track.ts` (`animation/src/time`), o gêmeo em C# (`ClipForge.Core/Motion`) e o de Python, quando existir, fazem as mesmas contas na mesma ordem. Quem escreve é `curves/generate.py`, que não roda o motor e confere cada número com fração exata; sem `--write`, só compara. Uma curva já usada em vídeo nunca muda de número. |
| `paths/paths.json` | Caminhos por nós: comprimento, lugar de cada nó e pontos dentro e além das pontas, os inválidos com o motivo e o andamento que nomeia um nó. **Comparação por igualdade**, como a das curvas: `path.ts` e `MotionPath.cs`. Quem escreve é `paths/generate.py`, que não roda o motor. |
| `patterns/patterns.json` | Padrões: lugar, tamanho, giro e atraso de cada cópia, o quadro do desenho que ela mostra (`clock`) e as regras inválidas com o motivo. Quadros por igualdade; lugares, tamanhos e giros com folga de um milionésimo, por causa do seno. `pattern.ts` confere tudo; `MotionPattern.cs`, só o que o Core usa (lugar, atraso e cópia escondida). Quem escreve é `patterns/generate.py`, que não roda o motor. |
| `layer-hosting/cases.json` | `grounds`: os fundos que `motion.move` e `motion.path` recusam levar (`props.layer_ref.ground`). `squash`: o que o `motion.move` amassa no quique. `repeatable`: o que o `motion.pattern` repete. Cada lista existe em `layer-hosting.ts` e em `AnimationLayerHosting.cs`, e as duas precisam ser iguais a esta; o teste em TypeScript ainda confere os fundos com o catálogo. |
| `sonify/score.json` | Paridade do Sonify: uma composição mínima (a sequência da demo DataSound e duas cenas `data-sound.metric`) e os níveis por quadro esperados nas escalas `series`, `screen` e `range`. O `sonify.ts` e o `AnimationSonify` em C# precisam reproduzir os mesmos segmentos. |

## Como o harness roda uma fixture de documento

1. Leia o `*.expected.json`. `document` é o arquivo do documento e `context` é o
   contexto, ambos relativos ao próprio `*.expected.json`.
2. Carregue o contexto. `manifestFile` e `transcriptFiles` são relativos ao
   arquivo de contexto. Os demais campos (`narrations`, `assets`, `fonts`, `tracks`) vêm
   embutidos. Esse arquivo é um formato do harness, não um contrato público; a
   API monta o mesmo contexto a partir do banco e do disco.
3. Leia o documento como **texto UTF-8** e chame a entrada por texto do
   validador. Várias fixtures dependem do texto bruto: `json-invalid`,
   `json-duplicate-key` e `data-not-finite` (`1e400`, que o `JSON.parse` do
   JavaScript transforma em `Infinity` e o `JsonElement.TryGetDouble` do .NET
   recusa; os dois precisam devolver `number.not_finite`).
4. Compare `issues` como **conjunto** de trios `(severity, code, path)`. A ordem
   não é comparada. `message`, `expected`, `actual` e `hint` também não, mas
   precisam existir quando a especificação pede. A exceção é a `message` escrita
   na fixture (entradas retiradas do catálogo): essa é comparada letra por letra. Erro ou aviso a mais é falha.
5. `valid` precisa ser igual a "nenhuma issue com `severity: "error"`".
6. Nos documentos válidos, `resolved` é uma projeção da composição resolvida:
   `durationFrames` e, por cena, `id`, `startFrame`, `endFrame` e as `props`
   com os defaults aplicados (cena de template) ou `layers[].id` e
   `layers[].props` (cena de camadas). Compare `props` por igualdade de valor
   JSON; a ordem das chaves não importa. O documento armazenado continua como
   foi escrito: os defaults só aparecem na composição. Nas fixtures v2,
   `resolved` traz também `version`, `music` e `sonify` da composição; uma
   composição v1 não pode ter essas chaves. `width` e `height` são comparados quando `resolved` os traz (fixtures de formato). `destination` só aparece quando o
   documento o traz; sem ele em `resolved`, a composição não pode ter a chave. `scenes[].transition` aparece nas
   fixtures de transição; sem ela, a cena resolvida tem `{"kind":"cut"}`.

As fixtures de manifesto (`manifest/invalid/*.expected.json`) seguem as mesmas
regras, com `manifest` no lugar de `document` e sem contexto. O manifesto de
teste (`manifest/animation.manifest.json`) precisa validar sem issues.

As entradas de `render-input/` precisam passar na validação de entrada do
renderer (saída 2 quando falham). Os hashes de runtime, narração e asset
nesses exemplos são ilustrativos; `documentSha256` e `manifestSha256` são os
SHA-256 reais dos arquivos de fixture correspondentes.

## Dados de referência

- Transcrição `d1000000-0000-4000-8000-000000000001`: 19 palavras (índices 0 a
  18), 9,0 s, `contentHash` = SHA-256 dos bytes de
  `transcripts/narration-short.whisper.json`. As palavras foram escolhidas para
  exercitar o arredondamento: a palavra 9 termina em 3,35 s (quadro 100,5 →
  101), a 12 termina exatamente em 5,00 s (quadro 150) e a 18 em 8,31 s
  (249,3 → 250).
- Transcrição `d1000000-0000-4000-8000-000000000004` (`narration-zero-length`): 8
  palavras em inglês, 3,0 s. As palavras 3 ("Engineers", 1,00–1,00 s, em cima da
  fronteira do quadro 30) e 7 ("Done.", 2,51–2,51 s, no meio do quadro 75) têm
  duração zero, como o Whisper pode devolver; cada uma ocupa um quadro (fim =
  max(ceil(fim), início + 1)). A palavra 4 começa no mesmo quadro da 3.
- Narrações no contexto: `c1000000-…-01` (transcrição `narration-short`),
  `c1000000-…-02` (transcrição legada, incompatível), `c1000000-…-04` (aponta
  uma transcrição `d1000000-…-03` que não existe no contexto),
  `c1000000-…-05` (`transcriptRevisionId: null`: o áudio ainda não foi
  transcrito, caso `audio.narration.transcript_missing`) e `c1000000-…-06`
  (transcrição `narration-zero-length`, 3,0 s).
- Faixas do catálogo (`tracks`, documento v2): `trilha-teste-01` (aplicável,
  60 s), `trilha-curta` (aplicável, 5 s, para `start_after_end` e
  `ends_early`), `trilha-sem-licenca` (não aplicável) e `trilha-sem-duracao`
  (aplicável, sem duração medida).
- Assets: `e1000000-…-01` imagem, `e1000000-…-02` vídeo, `e1000000-…-03` áudio.
  No contexto de templates, também `e1000000-…-04` Lottie (só vale em documento v2).
- Fontes: só o `Exo2-VF.ttf` do kit Pixel está no contexto. A marca
  `test-missing-font` aponta uma fonte que não está, para o caso
  `brand.font_missing`.

## Manutenção

`.gitattributes` desta pasta desliga a conversão de fim de linha: o hash da
transcrição e os `documentSha256` dependem dos bytes exatos. Ao mudar um
arquivo hasheado, recalcule os hashes que apontam para ele.
