---
name: clipforge-animation-engine
description: Cria, valida, confere e renderiza animações verticais 1080 × 1920 e horizontais 1920 × 1080 do motor de animação do ClipForge pela API local (/api/animation). Use para escrever ou salvar um clipforge.animation-document, conferir o manifesto, ver quadros em PNG e gerar o MP4; não para carrosséis do /motion, anúncios com vídeo gravado ou edição de cortes.
metadata:
  version: "0.57.3"
  requests: "que modelos de animação existem?; valida esse documento de animação; cria um template novo; renderiza a revisão tal; esse erro do lint, como resolvo?"
  creates: "no: é a mecânica do motor; a história e o estilo vêm da clipforge-animation-composer"
  why-own-skill: "Não é capítulo de clipforge-animation-composer: serve também a quem só opera a API, muda o motor ou faz um trecho para outro vídeo."
---

# Motor de animação do ClipForge

O motor transforma um documento JSON versionado (`clipforge.animation-document`
v2; a v1 continua aceita) em MP4 vertical ou, quando pedido, horizontal
(`references/document-contract.md`, «Horizontal»). O documento descreve cenas de template ou de camadas; o
renderer Node (`animation/render/`) desenha cada quadro num
`chrome-headless-shell` fixado e codifica com FFmpeg. Tudo roda na máquina: a
API valida, guarda revisões imutáveis e controla os jobs.

Referências desta Skill:

- [Como achar uma rota](../rotas-da-api.md): para que serve cada rota da API, o
  que recebe e o que responde.
- [`references/api.md`](references/api.md): o que a rota não diz, como os perfis
  do render, o ponteiro da revisão, os quadros e onde ficam os arquivos.
- [`references/api.md`](references/api.md#intercâmbio-com-gptclaude-pacote-e-importação):
  pacote de intercâmbio para GPT/Claude (`clipforge.animation-package` →
  `clipforge.animation-import`) e o guia de marca e movimento do kit
  (`GET /brands/{marca}/guide`).
- [`references/document-contract.md`](references/document-contract.md): como
  escrever o documento, a transição na entrada de cada cena e como corrigir
  cada código de validação.
- [`references/package-and-templates.md`](references/package-and-templates.md):
  o pacote `animation/`, os templates e elementos e como criar novos.
- [`references/new-template.md`](references/new-template.md): criar um
  template ou elemento novo no repositório (scaffold `npm run new`, manifesto,
  determinismo, lint, versões, quadros dourados, revisão no Git e checklist de
  qualidade). Leia quando o manifesto não tem o template ou elemento que a
  história precisa; é mudança de código, não de documento.
- [`references/renderer-cli.md`](references/renderer-cli.md): o renderer
  direto pela CLI, códigos de saída e diagnóstico de GPU e navegador.
- [`references/elements-brand.md`](references/elements-brand.md): o gesto de
  cada marca, o fundo `texture.brand-ground`, o fecho `brand.sign-off` e
  `basic.block`; leia antes de animar para Lotus, Pixel, Cygana, AtomX, Shiva
  Labs ou IRISAC.
- [`references/elements-data.md`](references/elements-data.md): elementos de
  dados (gráfico de linha, contador, nota de fonte) e as séries `data[]`.
- [`references/template-data-sound.md`](references/template-data-sound.md): os
  templates DataSound ("If X Had Sound"), passo a passo e Sonify.
- [`references/audio.md`](references/audio.md): música do catálogo de trilhas,
  Sonify, mix e loudness (documento v2), e como escolher a faixa.
- [`references/studio.md`](references/studio.md): o Studio `/animation`, para
  quando o usuário quer ver ou ajustar pela interface.
- [`references/lint.md`](references/lint.md): lint de layout no navegador
  (área segura, estouro de texto, contraste) e como corrigir cada achado.
- [`references/captions.md`](references/captions.md): legenda `text.caption`
  sincronizada às palavras da transcrição (modos `punch`, `progressive`,
  `pill` e `minimal`), palavras-chave por índice, agrupamento e posições.
- [`references/template-tech-stage.md`](references/template-tech-stage.md):
  template "Palco preto tech" (`tech-stage.scene`), narrado por palavras, e os
  elementos SelectionBox, chip, linha-guia, mockup, mascote e tabela de specs.
- [`references/elements-media.md`](references/elements-media.md): assets do
  projeto, imagem, Ken Burns e vídeo (quadros extraídos pelo FFmpeg), faixa de
  título, selo de acelerado, CTA, @handle e seta.
- [`references/template-keyword-pill.md`](references/template-keyword-pill.md):
  template "Pill na palavra-chave" (`keyword-pill.scene`) sobre B-roll.
- [`references/template-curiosity.md`](references/template-curiosity.md):
  template "Curiosidade pt-BR" (`curiosity.scene`) com legenda punch e anotações.
- [`references/narrative-structures.md`](references/narrative-structures.md):
  Gancho → Revelação, Top N, Mito × Verdade e Fatos em sequência (`story.*`).
- [`references/template-maps.md`](references/template-maps.md): templates
  "Mapas" (`maps.compare` "A = B × N" e `maps.timeline`), com número só vindo
  de série com fonte.
- [`references/elements-map.md`](references/elements-map.md): mapa com
  destaques, rota entre lugares, país com bandeira, território que muda, enxame de ícones,
  comparação de tamanho; códigos ISO, projeções, bandeiras e licenças.
- [`references/template-dev-board.md`](references/template-dev-board.md):
  template "Lousa dev" (`dev-board.scene`): rótulo laranja, título digitado e um
  canvas que se constrói por passos com tempo (por quadro ou por palavra da
  narração), terminal, menu e lápis opcional.
- [`references/elements-diagram.md`](references/elements-diagram.md): elementos
  de diagrama (traço, ícone, seta curva, árvore, fluxograma, tabela, bits,
  anotação à mão, lápis, seta que segue), `text.typewriter`, `ui.terminal`, `ui.menu-cursor` e
  as fontes locais Caveat e JetBrains Mono (origem, versão, SHA-256, licença).
- [`references/elements-formula.md`](references/elements-formula.md): fórmula em
  TeX por termos (`text.formula-block`), o TeX aceito e as fontes do KaTeX.
- [`references/elements-kinetic-text.md`](references/elements-kinetic-text.md):
  palavra que troca, pilha de palavras, letras embaralhadas ou espalhadas e
  marca-texto, com a marca e a narração mandando no movimento.
- [`references/elements-frames.md`](references/elements-frames.md): elementos que
  desenham outra camada da cena: revelar, mover, pulsar, emoldurar e dividir.
- [`references/elements-metrics.md`](references/elements-metrics.md): contador,
  cards de número, barras, anel por item, linha do tempo e barra de progresso.
- [`references/elements-characters.md`](references/elements-characters.md): a
  personagem em pixel art (`character.client`), as falas dela e os personagens retirados.
- [`references/elements-perspective.md`](references/elements-perspective.md): a mesa
  da Pixel (`scene.support-desk`), a bancada da Shiva Labs (`scene.repair-bench`), a
  sala técnica da AtomX (`scene.network-room`), o estúdio de luz da Cygana
  (`scene.light-studio`), o balcão do IRISAC (`scene.reception-counter`) e a mesa de
  encontro da Lotus (`scene.meeting-table`) em perspectiva, as cinco salas fechadas em
  que o personagem entra, e como montar outra cena com a mesma base (câmera, sólidos, sombra, texto numa face).
- [`references/elements-lottie.md`](references/elements-lottie.md): animação
  Lottie do projeto (`media.lottie`), o que o arquivo pode ter e cada código
  `lottie.*`.
- [`references/template-flow-handoff.md`](references/template-flow-handoff.md):
  template "Empurra-empurra" (`flow.handoff` v1), um palco persistente com sete
  fases (bounce, fault, trace, mismatch, fix, merge, close) para mostrar quem
  empurra o problema para quem, com os ícones register, router e printer.
- [`references/overlay.md`](references/overlay.md): modo overlay, um trecho
  renderizado com alpha e sem áudio que a sequência de edição compõe sobre o
  vídeo (`put-graphics`), com os códigos `overlay.*` e `sequence.graphics.*`.

A especificação normativa e as decisões de desenho ficam em
`docs/index.html#motor-animacao`.

## Regras que não mudam

- A API valida antes de gravar e **nunca conserta** um documento. Erro volta
  com `code`, `path` (JSON Pointer) e `hint`; corrija o documento e envie de
  novo.
- Cada gravação cria uma revisão imutável com os bytes como foram enviados. O
  render usa sempre uma revisão salva.
- O tempo da narração vem da transcrição do áudio gerado. Nunca escreva
  segundos nem quadros de fala inventados: use `durationFrames` ou índices de
  palavras de uma revisão de transcrição.
- Renderizar, aprovar ou baixar não autoriza publicar. A publicação é decisão
  humana, fora do aplicativo.
- Do tema ao MP4, com a narrativa aprovada pelo usuário, o caminho é a
  [`clipforge-animation-composer`](../clipforge-animation-composer/SKILL.md).
- Antes de animar, leia o guia do kit: `Invoke-RestMethod "$api/brands/pixel/guide"`
  (tom, faça/não faça, ritmo, quando usar cada token de cor, fonte e movimento e
  cada template). Cores e fontes só pelos tokens da marca.
- Um autor fora do ClipForge (outra conversa, GPT) recebe o pacote
  (`POST $api/projects/{id}/package`) e devolve um `clipforge.animation-import`
  com o `basis` copiado sem alterar; confira com `…/imports/preview` e grave com
  `…/imports/apply`. Pacote velho dá 409: exporte outro.
- Marcas do manifesto: `pixel`, `lotus` (Lotus Squad), `cygana`, `atomx`,
  `shiva-labs` e `irisac`, cada uma com guia (`GET $api/brands/<marca>/guide`). O
  `lotus` reaproveita as cores e fontes do Pixel e tem guia próprio
  (`animation/src/brand/lotus.guide.ts`, `GET $api/brands/lotus/guide`): fonte
  Exo 2 e as regras de cor da marca. O guia vale só para a marca dele: não leve
  regra de um kit para outro. Canal sem kit precisa de um antes. Peça
  `brand` ao pedir o pacote com mais de uma marca.
- O motor não tem estilo próprio: os templates e exemplos mostram o que existe, e
  a escolha vem do canal ([`canais/README.md`](../../canais/README.md)).
- Antes de criar um template ou elemento, procure na
  [biblioteca](../clipforge-asset-library/SKILL.md) e pergunte ao usuário se ele é vertical, horizontal ou
  os dois, ou leia o formato do projeto, e passe a resposta em `--format`.
- O scaffold de template (`npm run new`) lê as margens conservadoras do lint
  (`CONSERVATIVE_MARGINS`); não copie números de área segura à mão.
- Use sempre a versão mais nova de um template no manifesto (as antigas ficam
  só para revisões salvas renderizarem igual): por exemplo `data-sound.*` v3,
  cujo layout padrão `safe` passa no lint de entrega.

## 1. Preparar e conferir a máquina

Na raiz do repositório:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1
Push-Location animation; npm ci; npm run build; Pop-Location
```

Com a API rodando (`http://127.0.0.1:5187`):

```powershell
$api = "http://127.0.0.1:5187/api/animation"
Invoke-RestMethod "$api/environment"
```

`ready: true` significa que manifesto, runtime, renderer, fontes, FFmpeg,
navegador e GPU estão prontos. Cada componente com `ok: false` traz `code` e
`hint` com o comando que resolve. A validação e a gravação só
precisam do manifesto e das fontes; quadros e vídeos precisam de tudo.

## 2. Ler o manifesto

```powershell
$manifest = Invoke-RestMethod "$api/manifest"
$manifest.templates | Select-Object id, version, name, durationRule
$manifest.brands | Select-Object id, @{n='cores';e={$_.colors.PSObject.Properties.Name -join ', '}}
```

O manifesto lista marcas (cores e fontes), templates (cena inteira) e
elementos (camadas), cada um com `durationRule`, `constraints` e o schema de
cada prop (`type`, `required`, `default`, limites). Use só o que está nele: um
template ou prop fora do manifesto é erro. Se a história precisa de algo que
não existe, o motor cresce sob demanda: primeiro tente reaproveitar um
template ou uma cena de camadas; só depois crie a entrada nova, pelo guia
[`references/new-template.md`](references/new-template.md) (um agente com
acesso ao repositório; quem só usa a API não cria templates). O catálogo atual é o que o
manifesto devolve; as descrições estão nas references de template e de elementos acima.

## 3. Escrever o documento

Comece pelo mínimo e cresça. Exemplo de 3 s:

```json
{
  "contract": "clipforge.animation-document",
  "version": 2,
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "brand": "pixel",
  "scenes": [
    {
      "id": "a0000000-0000-4000-8000-000000000001",
      "name": "Gancho",
      "kind": "template",
      "template": { "id": "basic.title-card", "version": 1 },
      "timing": { "durationFrames": 90 },
      "props": { "title": "Se o oceano tivesse som" }
    }
  ]
}
```

Dê a cada cena um UUID novo e um `name` único e descritivo: é por ele que você
e o usuário vão falar da cena nos ajustes. As regras de cada campo estão em
[`references/document-contract.md`](references/document-contract.md).

Som é opcional: `audio.narration` (narração), `audio.music` (faixa do catálogo,
abaixa sob a fala) e `audio.sonify` (tom que segue a linha DataSound). Os dois
últimos exigem `"version": 2`; veja [`references/audio.md`](references/audio.md).

## 4. Validar sem gravar

```powershell
$doc = Get-Content -Raw -Encoding UTF8 .\peca.json
$check = Invoke-RestMethod "$api/validate" -Method Post -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($doc))
$check.valid; $check.issues | Format-Table severity, code, path, message
$check.summary.scenes | Format-Table index, name, startFrame, endFrame, middleFrame
```

Corrija todos os erros de uma vez: a validação junta os erros independentes.
Avisos (`severity: warning`, como `document.duration_over_reels` ou
`text.reading_speed`) não bloqueiam, mas leia cada um e decida.

## 5. Criar o projeto e salvar a revisão

```powershell
$project = Invoke-RestMethod "$api/projects" -Method Post -ContentType "application/json" -Body '{"name":"Oceano"}'
$saved = Invoke-RestMethod "$api/projects/$($project.id)/revisions?expectedCurrentRevisionId=none" -Method Post `
  -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($doc))
$rev = $saved.revision.id
```

- O corpo é o documento cru; o SHA-256 dos bytes vira `documentSha256`.
- `expectedCurrentRevisionId` protege contra gravação concorrente: use `none`
  na primeira revisão e depois o `currentRevisionId` que você leu. Ponteiro
  desatualizado recebe 409 (`animation.revision_conflict`): releia o projeto.
- Documento inválido recebe 422 (`animation.document_invalid`) com `issues`, e
  nada é gravado.
- Reenviar os mesmos bytes da revisão atual devolve a mesma revisão
  (`created: false`).

## 6. Conferir quadros antes de renderizar

Renderize PNGs de quadros e olhe as imagens: texto cortado, área segura,
contraste, cena errada.

```powershell
Invoke-WebRequest "$api/projects/$($project.id)/revisions/$rev/contact-sheet?samples=6" -OutFile sheet.png
Invoke-WebRequest "$api/projects/$($project.id)/revisions/$rev/frames/45" -OutFile frame-45.png
Invoke-RestMethod "$api/projects/$($project.id)/revisions/$rev/frames?at=0,45,89"
```

- A **folha de contato** mostra o quadro do meio de cada cena e `samples`
  quadros espaçados do início ao fim (até 48 blocos), com o número do quadro e
  o nome da cena embaixo. O cabeçalho `X-Animation-Frames` lista os quadros.
- O PNG avulso tem o tamanho do documento. Os quadros ficam em cache por revisão e por
  versão do runtime e do manifesto; pedir de novo é instantâneo.
- Um navegador por vez: pedidos de quadro esperam um pelo outro.

Leia as imagens (abra os arquivos) antes de seguir. Se algo estiver errado,
corrija o documento e salve uma revisão nova; a anterior continua disponível.

## 7. Renderizar

```powershell
$job = Invoke-RestMethod "$api/projects/$($project.id)/revisions/$rev/renders" -Method Post `
  -ContentType "application/json" -Body '{"profile":"draft"}'
do { $status = Invoke-RestMethod "$api/renders/$($job.job.id)/wait?timeoutSeconds=20" } `
  while ($status.job.status -in 'queued','running')
$status.job.status; $status.output.probe; $status.next
Invoke-WebRequest "$api/renders/$($job.job.id)/video" -OutFile rascunho.mp4
```

- `draft` sai em 2/3 do tamanho com o mesmo layout; `delivery`, no tamanho cheio. A
  entrega é sempre um render novo do mesmo documento, nunca ampliação do
  rascunho.
- O pedido é idempotente por revisão e perfil: repetir devolve o job em
  andamento ou o concluído com MP4 presente.
- O render ocupa as duas vagas de trabalho pesado da máquina. Uma transcrição
  ou narração na fila passa na frente quando a vaga abre; espere.
- `output.probe` é a conferência da API (H.264, tamanho do perfil, 30 fps
  constantes, número de quadros, duração, BT.709 e, com áudio, AAC 48 kHz
  estéreo). Um MP4 que não passa nunca é promovido.
- Com narração, música ou Sonify, a API monta o áudio antes do render (fase
  `audio`, −14 LUFS) e `output.audio` traz as fontes e a loudness medida.
- Cancelar: `POST $api/renders/{jobId}/cancel`.
- Render que caiu, falhou ou foi cancelado: peça de novo a mesma revisão no mesmo
  perfil. Ele continua dos trechos prontos (`docs/index.html#animacao-retomada`).

## 8. Ler falhas e decidir o que fazer

Um job `failed` traz `failure` com `code`, `message`, `exitCode`,
`stderrTail` e `detail`, e `next` com a sugestão. Resumo:

| Código | O que fazer |
|---|---|
| `animation.document_invalid` | A revisão não valida mais (manifesto ou fontes mudaram). Rode `/validate`, corrija e salve outra revisão. |
| `environment.*` (503 ou falha do job) | Máquina incompleta. Rode o `hint` (setup ou `npm run build`) e confira `/environment`. |
| `render.browser_missing`, `render.browser_mismatch`, `render.gpu_unexpected`, `render.ffmpeg_missing`, `render.encoder_unavailable`, `render.bundle_mismatch` | Ambiente do renderer: veja [`references/renderer-cli.md`](references/renderer-cli.md#códigos-de-saída-e-o-que-fazer). |
| `render.runtime_not_ready`, `render.runtime_error`, `render.seek_timeout`, `render.request_blocked` | O template falhou no navegador. Peça o PNG do quadro indicado em `failure` para isolar a cena. |
| `render.probe_mismatch` | O MP4 saiu diferente do esperado (`message` lista o quê). Repita uma vez; se persistir, é defeito do renderer. |
| `render.timeout`, `render.stalled` | Máquina sobrecarregada ou travada. Feche outras cargas e repita. |
| `render.protocol_violation`, `render.process_failed` | Defeito do renderer: guarde `failure` e avise quem mantém o motor. |
| `audio.source_missing`, `audio.mix_failed`, `audio.loudness_failed`, `audio.timeout` | Falha ao montar o áudio: veja [`references/audio.md`](references/audio.md#conferir). |

Uma falha não apaga nada: repita o pedido de render para criar um job novo.

## Limites atuais

- Narração: a revisão de narração precisa de uma revisão de transcrição feita
  sobre o próprio WAV (mesmo SHA-256). A narração publicada pela produção já é
  transcrita sozinha (Skill `clipforge-narration-producer`); sem essa
  transcrição a validação devolve `audio.narration.transcript_missing`: espere a
  transcrição, peça uma nova ou use `durationFrames`.
- O lint de layout ([`references/lint.md`](references/lint.md)) mede área
  segura, contraste e estouro de texto; o que ele não cobre continua sendo
  conferido nos PNGs.
