# API local do motor de animação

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
| 422 | `animation.lint_blocking` | Render `delivery` recusado: o lint de layout da revisão tem erros. Traz `errors`, `warnings` e `issues` (veja [`lint.md`](lint.md)); nenhum job foi criado. |
| 503 | `environment.*` | Falta algo na máquina; `hint` diz o comando. |
| 500 | `render.*` | O renderer falhou num pedido de quadro; `failure` traz o detalhe. |
| 500 | `animation.storage_corrupted` | Um documento gravado não bate mais com o SHA-256 registrado. |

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
| `environment.manifest_invalid` | O manifesto gerado não passa no Core (`issues`). | Corrija o manifesto do template e rode o build. |
| `environment.renderer_missing`, `environment.renderer_not_installed` | Falta `animation/render/cli.mjs` ou `node_modules`. | `scripts/setup-animation.ps1`. |
| `environment.browser_missing`, `environment.browser_mismatch` | Headless-shell ausente ou com outro SHA-256. | `scripts/setup-animation.ps1` (apague a pasta indicada no caso de hash diferente). |
| `environment.ffmpeg_missing` | FFmpeg ou ffprobe fora do PATH. | Instale o FFmpeg ou configure `Animation:Ffmpeg`/`Animation:Ffprobe`. |
| `environment.gpu_unavailable`, `environment.gpu_mode_invalid` | Sem adaptador DXGI utilizável no modo `gpu`. | `Animation:GpuMode = software` ou confira `node animation/render/tools/gpu-adapter.mjs`. |
| `environment.font_missing` | Fonte de marca ausente ou alterada (só no relatório). | Restaure o arquivo pelo Git. |

Configuração opcional (`appsettings`, seção `Animation`): `Node`, `Ffmpeg`,
`Ffprobe`, `BrowserCacheDirectory`, `GpuMode` (`auto`, `gpu`, `software`;
padrão `auto`), `GpuNameHint` e `PreferHardwareEncoder` (padrão `true`; `false`
força `libx264`).

## Rotas

### Ambiente e manifesto

- `GET /environment` → `{ ready, components[] }`, cada componente com `name`
  (`manifest`, `runtime`, `renderer`, `fonts`, `ffmpeg`, `browser`, `gpu`),
  `ok`, `code`, `message`, `hint` e `detail`.
- `GET /manifest` → o `animation.manifest.json` byte a byte, com `ETag` igual
  ao SHA-256. É o catálogo de marcas, templates, elementos e schemas de props.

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
renderer recebe.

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
| `PUT /projects/{id}/current` | `{ "revisionId": "…", "expectedCurrentRevisionId": "…" \| null }` | Projeto com o novo ponteiro. |

`expectedCurrentRevisionId`: omitido não confere nada; `none` (na query) ou
`null` (no corpo) exige projeto sem revisão; um UUID exige que seja o atual.

Uma revisão tem `id`, `number`, `documentSha256`, `documentBytes`,
`manifestSha256` (do manifesto que a admitiu), `durationFrames`, `sceneCount`,
`warnings` (as issues de aviso da gravação) e `createdAt`. As revisões nunca
mudam; trocar a atual só move o ponteiro.

### Quadros

| Rota | Resposta |
|---|---|
| `GET /projects/{id}/revisions/{rev}/frames/{frame}` | PNG 1080 × 1920, `ETag` com o SHA-256. |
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

`POST /projects/{id}/revisions/{rev}/lint` (sem corpo) → 200 `{ blocking,
errors, warnings, layoutFrames, motionFrames, captureMethod, lintedAt, cached,
issues, next }`. Área segura, tamanho de texto, traço, corte de texto,
contraste no quadro renderizado, flash, trecho parado e gancho; cada issue tem
`frame`. Em cache por revisão e ambiente; um navegador por vez, como os
quadros. Códigos e correções em [`lint.md`](lint.md).

### Render

`POST /projects/{id}/revisions/{rev}/renders` com `{ "profile": "draft" }` ou
`{ "profile": "delivery" }` → 202 (`Location: /api/animation/renders/{jobId}`)
ou 200 se já concluído. A revisão é validada de novo e o ambiente é resolvido
antes de criar o job: documento que não valida mais dá 422 e máquina
incompleta dá 503, sem job. Um job `delivery` novo exige lint sem erros (roda
o lint ou usa o cache; com erro, 422 `animation.lint_blocking`); o `draft` sai
mesmo com erros de lint, e a resposta traz `lint` quando há lint em cache. Repetir o pedido devolve o mesmo job enquanto ele
estiver na fila, rodando, ou concluído com o MP4 presente.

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

- `stage`: `preparing`, `capture`, `concat`, `mux`, `probing`.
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
- `projects/{id}/renders/{rev}-{perfil}.json`: ponteiro do job da revisão;
- `projects/{id}/previews/{rev}/{chave}/frame-{n}.png` e
  `contact-sheet-{samples}.png`;
- `renders/{jobId}/`: `request.json`, `render-input.json`, `work/` (só durante
  o render), `animation.mp4`, `result.json`, `frame-hashes.json` e, em falha,
  `failure.json`.
- `scratch/{id}/`: pasta curta e temporária de cada pedido de quadros (os
  perfis do Chromium ficam nela e precisam caber no limite de 260 caracteres
  do Windows); apagada ao fim do pedido.
