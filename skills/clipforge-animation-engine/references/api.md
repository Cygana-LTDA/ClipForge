# API local do motor de animação

Conteúdo:

- [Formato de erro](#formato-de-erro)
- [Rotas](#rotas)
- [Onde ficam os arquivos](#onde-ficam-os-arquivos)

Base: `http://127.0.0.1:5187/api/animation`. Implementação em
`backend/src/ClipForge.Api/Services/Animation/`; resumo das rotas em
`docs/index.html#api` ("Motor de animação").

## Formato de erro

Todo erro tem o mesmo corpo:

```json
{ "code": "animation.document_invalid", "error": "mensagem em português", "hint": "o que rodar", "issues": [ … ] }
```

| HTTP | `code` | Quando |
|---|---|---|
| 400 | `animation.invalid_request` | Corpo JSON malformado, campo desconhecido, perfil inválido, quadro fora da revisão. |
| 404 | `animation.not_found` | Projeto, revisão ou job inexistente (ou de outro projeto). |
| 409 | `animation.revision_conflict` | `expectedCurrentRevisionId` diferente do ponteiro atual; o corpo traz `expected` e `actual`. |
| 413 | `animation.document_too_large` | Corpo acima de 4 MiB (o contrato admite até 2 MiB; acima disso o Core responde `json.invalid`). |
| 422 | `animation.document_invalid` | O Core recusou o documento. `issues` é a lista do Core sem alteração. |
| 422 | `animation.format_fixed` | O documento é de outro formato que o do projeto (`expected`, `actual`; na importação, também `issues`). Nada foi gravado: refaça no formato do projeto ou crie outra animação. |
| 422 | `animation.lint_blocking` | Render `delivery` recusado: o lint de layout da revisão tem erros. Traz `errors`, `warnings` e `issues` (veja [`lint.md`](lint.md)); nenhum job foi criado. |
| 413 | `animation.asset_too_large` | Asset acima de 2 GiB (Lottie: 2 MiB). |
| 415 | `animation.asset_unsupported` | Extensão de `fileName` fora da lista de imagem, vídeo, áudio e Lottie. |
| 422 | `animation.asset_invalid` | Conteúdo vazio ou que não é do tipo da extensão (imagem sem bytes de JPEG/PNG/WebP; vídeo ou áudio sem a faixa no ffprobe). Num Lottie recusado, `issues` traz `code` e `path` dentro do arquivo ([`elements-lottie.md`](elements-lottie.md)). |
| 422 | `animation.video_frames_limit` | Os vídeos da composição pedem mais de 10 800 quadros extraídos, ou 72 000 na horizontal (render ou Player); nenhum job foi criado. |
| 422 | `animation.video_start_after_end` | `startSeconds` depois do fim do vídeo (`assetId` no corpo). |
| 500 | `animation.video_frames_failed` | O FFmpeg saiu sem erro mas não produziu os quadros que a composição mostra. |
| 503 | `environment.*` | Falta algo na máquina; `hint` diz o comando. |
| 500 | `render.*` | O renderer falhou num pedido de quadro; `failure` traz o detalhe. |
| 500 | `animation.storage_corrupted` | Um documento gravado não bate mais com o SHA-256 registrado. |
| 409 | `animation.import_stale` | Importação feita sobre um pacote velho: a revisão atual ou o manifesto mudou depois da exportação (`import.revision_stale`, `import.manifest_changed` em `issues`). Exporte um pacote novo. |
| 422 | `animation.import_invalid` | A importação não passou: envelope, `basis` ou documento (`issues`, com o caminho do documento prefixado por `/document`). Nada foi gravado. |
| 422 | `animation.package_*` | O pacote não pode ser montado: `package_brand_not_found`, `package_narration_not_found`, `package_transcript_missing` (áudio ainda não transcrito), `package_transcript_mismatch`, `package_transcript_not_found`, `package_transcript_incompatible`. |

Cada item de `issues` tem `severity` (`error` ou `warning`), `code`, `path`
(JSON Pointer no documento como foi escrito), `message` e, quando ajudam,
`expected`, `actual` e `hint`. O catálogo de códigos está em
`docs/index.html#animacao-validacao` e as correções em
[`document-contract.md`](document-contract.md).

### Erros de ambiente

| `code` | Causa | Correção |
|---|---|---|
| `environment.manifest_missing`, `environment.runtime_missing` | `animation/dist` não foi gerado. | `npm ci` e `npm run build` em `animation/`. |
| `environment.runtime_stale`, `environment.runtime_invalid` | Os arquivos do bundle não batem com `build-info.json`. | `npm run build` em `animation/`. |
| `environment.build_stale` | O manifesto ou o runtime compilado está atrás de `animation/src` (só no relatório, com `ok: true`). | `npm run build` em `animation/`. |
| `environment.manifest_invalid` | O manifesto gerado não passa no Core (`issues`). | Corrija o manifesto do template e rode o build. |
| `environment.renderer_missing`, `environment.renderer_not_installed` | Falta `animation/render/cli.mjs` ou `node_modules`. | `scripts/setup-animation.ps1`. |
| `environment.browser_missing`, `environment.browser_mismatch` | Headless-shell ausente ou com outro SHA-256. | `scripts/setup-animation.ps1` (apague a pasta indicada no caso de hash diferente). |
| `environment.ffmpeg_missing` | FFmpeg ou ffprobe fora do PATH. | Instale o FFmpeg ou configure `Animation:Ffmpeg`/`Animation:Ffprobe`. |
| `environment.gpu_unavailable`, `environment.gpu_mode_invalid` | Sem adaptador DXGI utilizável no modo `gpu`. | `Animation:GpuMode = software` ou confira `node animation/render/tools/gpu-adapter.mjs`. |
| `environment.font_missing` | Fonte de marca ausente ou alterada (só no relatório). | Restaure o arquivo pelo Git. |
| `environment.disk_space` | O pior caso do trabalho não cabe no disco (só na horizontal). | Libere o que `hint` diz e peça de novo; os trechos prontos continuam guardados. |
| `environment.brand_guides_missing`, `environment.brand_guides_invalid` | `animation/dist/animation.brand-guides.json` não existe ou cita token, valor, fonte ou template que o manifesto atual não tem (`issues`). | `npm run build` em `animation/`. |

Configuração opcional (`appsettings`, seção `Animation`): `Node`, `Ffmpeg`,
`Ffprobe`, `BrowserCacheDirectory`, `GpuMode` (`auto`, `gpu`, `software`;
padrão `auto`), `GpuNameHint` e `PreferHardwareEncoder` (padrão `true`; `false`
força `libx264`).

## Rotas

### Ambiente e manifesto

- `GET /environment` → `{ ready, components[] }`, cada componente com `name`
  (`manifest`, `runtime`, `renderer`, `fonts`, `ffmpeg`, `browser`, `gpu`),
  `ok`, `code`, `message`, `hint` e `detail`. `environment.build_stale` com `ok: true` é um aviso: o manifesto ou o runtime
  compilado está atrás de `animation/src`. Rode `npm run build` em `animation/`.
- `GET /manifest` → o `animation.manifest.json` byte a byte, com `ETag` igual
  ao SHA-256. É o catálogo de marcas, templates, elementos e schemas de props. O cabeçalho `X-ClipForge-Build: stale` diz que
  ele está atrás do código; o mesmo texto vem em `buildNotice` no `POST /validate`.
- `GET /tracks` → `{ tracks[], searched[], notice }`: as trilhas que `audio.music.trackId`
  aceita (`trackId`, `available`, `durationSeconds`). Sem o catálogo na máquina
  a resposta continua 200, com a lista vazia, os caminhos procurados em
  `searched` e o motivo em `notice`; o mesmo texto vira o `hint` de
  `audio.music.track_not_found`.
- `GET /brands/{marca}/guide` → o guia de marca e movimento do kit
  (`clipforge.animation-brand-guide` v1), com `ETag` igual ao SHA-256 do arquivo:
  `summary`, `tone`, `do`, `dont`, `pacing`, `colors[]` e `fonts[]` (token, valor
  ou família, quando usar), `motion[]` (`enterFrames`, `enterCurve`, `spring`),
  `templates[]` (quais servem ao kit) e `sources`. Leia antes de animar. Os
  valores vêm do código da marca; o guia nunca discorda do manifesto (senão 503).

### Validar sem gravar

`POST /validate[?includeComposition=true]` com o documento cru no corpo →
200 sempre:

```json
{
  "valid": true,
  "documentSha256": "…",
  "manifestSha256": "…",
  "issues": [],
  "summary": {
    "durationFrames": 90, "durationSeconds": 3, "fps": 30, "brand": "pixel", "narration": false,
    "scenes": [{ "index": 0, "id": "…", "name": "Gancho", "kind": "template",
                 "template": { "id": "basic.title-card", "version": 1 },
                 "startFrame": 0, "endFrame": 90, "durationFrames": 90, "middleFrame": 44, "layers": null }]
  },
  "composition": null
}
```

`summary` só existe quando `valid`. `includeComposition=true` devolve a
composição resolvida (defaults aplicados, quadros absolutos), a mesma que o
renderer recebe. Com `projectId=<uuid>` as props `asset` são conferidas contra os
assets desse projeto, como ao salvar (404 se o projeto não existe); sem ele,
nenhum asset existe e toda prop `asset` dá `props.asset.not_found`.

### Assets do projeto

| Rota | Corpo | Resposta |
|---|---|---|
| `POST /projects/{id}/assets?fileName=clip.mp4` | o arquivo cru | 201 `{ asset, created: true }`; 200 com `created: false` e o asset existente quando o projeto já tem os mesmos bytes (idempotente por SHA-256). |
| `GET /projects/{id}/assets` | — | Assets do projeto, do mais antigo ao mais novo. |
| `GET /projects/{id}/assets/{asset}` | — | Um asset. |
| `GET /projects/{id}/assets/{asset}/content` | — | O arquivo (com Range). |
| `POST /projects/{id}/player-assets` | documento cru | `{ assets: { "<assetId>": { kind, url, frames, data } }, extractedFrames }` (`data`: a animação, só em Lottie): os assets do boot do Player para esse documento (salvo ou não; 422 se não valida com o contexto do projeto). |
| `GET /projects/{id}/assets/{asset}/frames/f-000123.jpg` | — | Um quadro extraído (nome exato `f-` + 6 dígitos + `.jpg`; 404 se ainda não foi extraído). |

Um asset tem `assetId`, `projectId`, `kind` (`image`, `video`, `audio` ou `lottie`, pela
extensão: `.jpg`, `.jpeg`, `.png`, `.webp`; `.mp4`, `.mov`, `.m4v`, `.webm`,
`.mkv`; `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`; `.json`), `fileName`, `mediaType`,
`bytes`, `sha256`, `createdAt`, `video` (`width`, `height`, `durationSeconds`, só
em vídeo), `lottie` (`width`, `height`, `frameRate`, `frames`, só em Lottie) e `url` (a rota do conteúdo). Os bytes nunca mudam depois da
importação; use o `assetId` nas props `asset`.

`player-assets` extrai com o FFmpeg, na hora, os quadros de vídeo que o
documento mostra, com a mesma regra e os mesmos argumentos do renderer, num cache
por asset; a segunda chamada com o mesmo documento não extrai nada
(`extractedFrames: 0`). `frames.urlPattern` tem o token `%06d`. Erros:
`animation.video_frames_limit`, `animation.video_start_after_end` (422) e
`animation.process_failed` (FFmpeg falhou).

### Projetos e revisões

| Rota | Corpo | Resposta |
|---|---|---|
| `GET /projects` | — | Projetos, do mais recente ao mais antigo. |
| `POST /projects` | `{ "name": "…" }` (1–100) | 201 com `{ id, name, currentRevisionId: null, revisionCount: 0, … }`. |
| `GET /projects/{id}` | — | `{ project, revisions[] }`. |
| `GET /projects/{id}/revisions` | — | Revisões em ordem de `number`. |
| `POST /projects/{id}/revisions[?expectedCurrentRevisionId=…]` | documento cru | 201 `{ project, revision, created: true, summary, links }`; 200 com `created: false` quando os bytes são os da revisão atual; 422 inválido; 409 ponteiro desatualizado. |
| `GET /projects/{id}/revisions/{rev}` | — | `{ revision, current, renders: { draft?: jobId, delivery?: jobId }, links }`. |
| `GET /projects/{id}/revisions/{rev}/document` | — | Os bytes gravados. |
| `GET /projects/{id}/revisions/{rev}/composition` | — | Composição resolvida com o manifesto atual (422 se não valida mais). |
| `GET /projects/{id}/revisions/{rev}/tone` | — | CSV com o tom do Sonify em cada quadro ([`audio.md`](audio.md)); 400 sem `audio.sonify` ligado. |
| `PUT /projects/{id}/current` | `{ "revisionId": "…", "expectedCurrentRevisionId": "…" \| null }` | Projeto com o novo ponteiro. |

`expectedCurrentRevisionId`: omitido não confere nada; `none` (na query) ou
`null` (no corpo) exige projeto sem revisão; um UUID exige que seja o atual.

Uma revisão tem `id`, `number`, `documentSha256`, `documentBytes`,
`manifestSha256` (do manifesto que a admitiu), `durationFrames`, `sceneCount`,
`warnings` (as issues de aviso da gravação) e `createdAt`. As revisões nunca
mudam; trocar a atual só move o ponteiro.

### Intercâmbio com GPT/Claude (pacote e importação)

Para quem escreve o documento fora do ClipForge (outra conversa do Claude, GPT):
a API exporta um pacote com tudo o que o autor precisa e importa a resposta. A
especificação está em `docs/index.html#animacao-intercambio`.

| Rota | Corpo | Resposta |
|---|---|---|
| `POST /projects/{id}/package` | `{ "language": "pt-BR" \| "en", "brief"?, "narrationRevisionId"?, "transcriptRevisionId"?, "brand"? }` | O arquivo `clipforge.animation-package` v1 (`application/json`); não grava nada e é determinístico. |
| `POST /projects/{id}/imports/preview` | o arquivo `clipforge.animation-import` cru | 200 sempre: `{ valid, stale, alreadyApplied, importSha256, documentSha256, manifestSha256, currentRevisionId, nextRevisionNumber, issues, summary }`. |
| `POST /projects/{id}/imports/apply` | o mesmo arquivo | 201 `{ project, revision, created: true, replayed: false, summary, links }`; 200 com `created: false` e `replayed: true` quando o arquivo já foi aplicado; 409 `animation.import_stale`; 422 `animation.import_invalid`. |

O pacote traz `basis` (projeto, revisão atual esperada, `manifestSha256`, marca
e narração), `expectedImport`, `instructions` no idioma pedido, `brief`,
`format` e `limits`, `brand` (cores, fontes e `guide`), `catalog` (templates e
elementos do manifesto como gerados), `assets`, `tracks`, `narration` (com
`words[]`: `index`, `text` e os segundos só como contexto) e `currentRevision`
(o documento atual, para ajustes por cena nomeada).

A resposta do autor é:

```json
{
  "contract": "clipforge.animation-import",
  "version": 1,
  "basis": { "…": "copiado do pacote sem alterar" },
  "document": { "contract": "clipforge.animation-document", "version": 2, "…": "…" }
}
```

- `document` é o documento de sempre (v2; v1 aceito). As séries de dados com
  fonte ficam em `document.data[]`. A revisão guarda o texto desse membro
  exatamente como foi escrito.
- Com narração no pacote, `document.audio.narration` precisa ser exatamente
  `basis.narration`; sem narração, o documento não declara uma
  (`import.narration_mismatch`). A marca é a de `basis.brand`
  (`import.brand_mismatch`).
- `import.project_mismatch` (outro projeto) dá 422; `import.revision_stale` e
  `import.manifest_changed` dão 409: exporte um pacote novo.
- `import.format_mismatch` (documento de outro formato) aparece na prévia; o `apply`
  responde 422 `animation.format_fixed`.
- A validação do documento é a mesma do `POST …/revisions`, com o contexto do
  projeto; os erros voltam com o caminho prefixado por `/document`.
- Idempotente pelo SHA-256 do arquivo: repetir o mesmo arquivo devolve a mesma
  revisão (`replayed: true`), mesmo com o ponteiro já movido.

```powershell
$pkgReq = '{"language":"pt-BR","brief":"Comparar a área do Brasil com a de Portugal"}'
Invoke-WebRequest -UseBasicParsing "$api/projects/$id/package" -Method Post -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($pkgReq)) -OutFile pacote.json
# … o autor devolve resposta.json …
$file = [IO.File]::ReadAllBytes("resposta.json")
Invoke-RestMethod "$api/projects/$id/imports/preview" -Method Post -ContentType "application/json; charset=utf-8" -Body $file
Invoke-RestMethod "$api/projects/$id/imports/apply" -Method Post -ContentType "application/json; charset=utf-8" -Body $file
```

### Quadros

| Rota | Resposta |
|---|---|
| `GET /projects/{id}/revisions/{rev}/frames/{frame}` | PNG no tamanho do documento, `ETag` com o SHA-256. |
| `GET /projects/{id}/revisions/{rev}/frames?at=0,45,89` | `{ frames: [{ frame, sha256, url }] }` (1 a 32 quadros; renderiza o que faltar numa chamada). |
| `GET /projects/{id}/revisions/{rev}/contact-sheet?samples=6` | PNG da folha de contato; cabeçalho `X-Animation-Frames`. |

- Quadros vão de 0 a `durationFrames − 1` da revisão.
- O cache é por revisão e pelo par (SHA-256 do runtime, SHA-256 do manifesto):
  um build novo do pacote gera quadros novos.
- A folha de contato junta o quadro do meio de cada cena (`início + (duração −
  1) / 2`, marcado "(meio)") e `samples` (0–24) quadros espaçados do primeiro
  ao último, sem repetição e até 48 blocos de 270 × 480, seis por linha, com
  "quadro · nome da cena" embaixo.
- Um navegador por vez; os pedidos de quadro não entram na fila de jobs.
- Um PNG avulso e o mesmo quadro no vídeo vêm de históricos diferentes:
  compare visualmente, não por hash.

### Lint de layout

`POST /projects/{id}/revisions/{rev}/lint` (sem corpo) → com o resultado em
cache, 200 `{ blocking,
errors, warnings, layoutFrames, motionFrames, captureMethod, lintedAt, cached,
issues, next }`. Área segura, tamanho de texto, traço, corte de texto,
contraste no quadro renderizado, flash, trecho parado e gancho; cada issue tem
`frame`. Sem cache, 202 com um job `animation_lint` na fila da máquina: siga
como um render (`/renders/{jobId}/wait`, `/cancel`) e, quando ele terminar,
peça o lint de novo para ler o resultado. Pedir duas vezes devolve o mesmo job.
O cache é por revisão e ambiente. Códigos e correções em [`lint.md`](lint.md).

### Render

`POST /projects/{id}/revisions/{rev}/renders` com `{ "profile": "draft" }` ou
`{ "profile": "delivery" }` → 202 (`Location: /api/animation/renders/{jobId}`)
ou 200 se já concluído. A revisão é validada de novo e o ambiente é resolvido
antes de criar o job: documento que não valida mais dá 422 e máquina
incompleta dá 503, sem job. Um job `delivery` só renderiza com lint sem erros.
Se o cache já tem erros, 422 `animation.lint_blocking`. Se ninguém rodou o lint,
o job o roda primeiro (`stage: "lint"`), numa vez pequena; com erro, falha com
`failure.code: "animation.lint_blocking"` e as mesmas issues em `lint.issues`;
sem erro, volta para a fila e espera a vez do render. O `draft` sai
mesmo com erros de lint, e a resposta traz `lint` quando há lint em cache. Repetir o pedido devolve o mesmo job enquanto ele
estiver na fila, rodando, ou concluído com o MP4 presente.

Para a sequência de edição, `{ "profile": "overlay", "startFrame": 0, "endFrame": 90 }`
renderiza só esse trecho com alpha e sem áudio (MOV de PNG em
`/renders/{jobId}/video`, `video/quicktime`), idempotente por revisão e trecho,
sem portão de lint. Trecho recusado: 422 `animation.overlay_invalid` com
`issues`; `startFrame`/`endFrame` em outro perfil: 400. O status traz
`overlay: { startFrame, endFrame }`. Veja [`overlay.md`](overlay.md).

Status (`GET /renders/{jobId}`, `GET /renders/{jobId}/wait?timeoutSeconds=1..30`
e a resposta do POST):

```json
{
  "job": { "id": "…", "kind": "animation_render", "status": "running", "progress": 47, "stage": "capture", "errorMessage": null, … },
  "projectId": "…", "revisionId": "…", "profile": "draft",
  "output": null,
  "failure": null,
  "next": "Aguarde com GET /api/animation/renders/{jobId}/wait."
}
```

- `stage`: `lint` (só na entrega e no job de lint), `preparing`, `capture`, `concat`, `mux`, `probing`.
- `/wait` volta quando o status muda ou termina, ou no prazo (padrão 20 s).
- Concluído, `output` traz `video`, `frameHashes`, `sha256`, `bytes`,
  `probe` (codec, tamanho, `pixelFormat`, `frameRate`, `averageFrameRate`,
  `frames`, `durationSeconds`, tags de cor, faixas de áudio), `encoder`,
  `captureMethod`, `elapsedMs`, `warnings` do renderer e `environment`.
- Falhou, `failure` traz `code`, `message`, `exitCode`, `detail` (só se
  pequeno), `stderrTail` (até 20 linhas), `garbageLines`, `garbageSamples` e
  `warnings`. `job.errorMessage` começa pelo código.
- `POST /renders/{jobId}/cancel` (ou `/api/jobs/{jobId}/cancel`) cancela; o
  renderer recebe o fechamento do stdin, encerra navegadores e FFmpeg, e a API
  apaga a pasta de trabalho.
- `GET /renders/{jobId}/video` → MP4 com Range; `GET /renders/{jobId}/frame-hashes`
  → `frame-hashes.json` (SHA-256 de cada quadro capturado; dois renders da
  mesma revisão, perfil e ambiente têm a mesma lista).

## Onde ficam os arquivos

Tudo em `data/animation/`:

- `projects/{id}/project.json`, `revisions/{rev}/document.json` (bytes
  recebidos) e `revision.json`;
- `projects/{id}/imports/{sha256}.json`: recibo de cada importação aplicada
  (SHA-256 do arquivo → revisão), que torna a repetição idempotente;
- `projects/{id}/renders/{rev}-{perfil}.json`: ponteiro do job da revisão (também `lint`);
- `projects/{id}/previews/{rev}/{chave}/frame-{n}.png` e
  `contact-sheet-{samples}.png`;
- `renders/{jobId}/`: `request.json`, `render-input.json`, `work/` (só durante
  o render), `animation.mp4`, `result.json`, `frame-hashes.json`, `lint.json`
  (quando o job rodou o lint) e, em falha, `failure.json`.
- `scratch/{id}/`: pasta curta e temporária de cada pedido de quadros (os
  perfis do Chromium ficam nela e precisam caber no limite de 260 caracteres
  do Windows); apagada ao fim do pedido.
- `projects/{id}/assets/{asset}/`: `asset.json`, `content.<ext>` (os bytes
  importados) e `frames-v1/` (quadros do Player e `ranges/`, um marcador por
  extração concluída); `assets/.incoming/` guarda só uploads em andamento.
