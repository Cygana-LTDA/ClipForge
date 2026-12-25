# Renderer do motor de animação — uso direto pela CLI

Conteúdo:

- [Preparar a máquina](#preparar-a-máquina)
- [Rodar](#rodar)
- [Entrada em resumo](#entrada-em-resumo)
- [Perfis](#perfis)
- [Conferir quadros (perfil `frame`)](#conferir-quadros-perfil-frame)
- [Stdout](#stdout)
- [Códigos de saída e o que fazer](#códigos-de-saída-e-o-que-fazer)
- [GPU e navegador: o que a F0 mediu](#gpu-e-navegador-o-que-a-f0-mediu)

O renderer (`animation/render/`) transforma uma entrada
`clipforge.animation-render-input` v2 (ou v1) em MP4 (perfis `draft` e `delivery`) ou
em PNGs de quadros avulsos (perfil `frame`). A API chama o mesmo programa no
job `AnimationRender` e no endpoint de PNG de quadro. Use a CLI direto para
conferir quadros enquanto escreve um documento, investigar uma falha de render
ou medir a máquina.

A especificação normativa fica em `docs/index.html#animacao-render-input`
(entrada, protocolo do stdout, códigos de saída), `#animacao-runtime`
(`window.__clipforge`) e `#animacao-determinismo` (`frame-hashes.json`). Este
arquivo resume o que um agente precisa para rodar e diagnosticar.

## Preparar a máquina

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1
```

O script é idempotente. Ele confere Node.js 22+, npm, FFmpeg e ffprobe, roda
`npm ci` em `animation/render/` (e em `animation/`, quando o pacote existe),
baixa o `chrome-headless-shell` 159.0.8154.59 para
`%USERPROFILE%\.cache\clipforge\chrome-headless-shell\` só se ele ainda não
estiver lá, confere o SHA-256 do executável
(`27323491c002802d135d847f02f240c1b6f666aa12a0067f6631ff4e7787adc4`) e mostra a
GPU escolhida com o LUID em decimal. `-SkipNpm` pula o `npm ci`. Um binário com
outro hash nunca é sobrescrito: apague a pasta indicada na mensagem e rode de
novo.

Ferramentas avulsas:

- `node animation/render/tools/install-browser.mjs --check`: confere o
  navegador sem baixar nada (`status` `present` ou `missing`).
- `node animation/render/tools/gpu-adapter.mjs [trecho do nome]`: lista os
  adaptadores DXGI e devolve `adapterLuid` e `expectedAdapter` prontos para a
  entrada. O LUID muda a cada boot; leia de novo antes de cada render.

## Rodar

```powershell
node animation/render/cli.mjs --input C:\caminho\render-input.json
node animation/render/cli.mjs --input C:\caminho\render-input.json --dry-run
```

| Opção | Efeito |
|---|---|
| `--dry-run` | Valida a entrada e os arquivos (pastas, hashes, navegador, FFmpeg) e imprime o plano num `result` com `status: "dry-run"`. Não abre navegador. |
| `--promote` | Depois da conferência com ffprobe, move `partialPath` para `finalPath` (sem sobrescrever). Só para uso direto: a API faz a própria promoção atômica. |
| `--watch-stdin` | Cancela quando o stdin fecha. Use quando o processo pai segura um pipe; sem a opção, stdin fechado não cancela. |
| `--force-fallback` | Captura com `capture.fallback` (`captureScreenshot`) em vez de `beginFrame`. Diagnóstico; o método aparece no resultado e nas flags. |
| `--resume-dir <pasta>` | Guarda ali os trechos prontos e começa dos que um render interrompido deixou (`docs/index.html#animacao-render-input`). |

A forma posicional `node animation/render/cli.mjs <render-input.json>` também
é aceita.

## Entrada em resumo

Objeto fechado: propriedade desconhecida é erro e `null` não equivale a
ausência. Caminhos absolutos com letra de unidade.

| Campo | O que pôr |
|---|---|
| `profile` | `draft` (720 × 1280, escala 2/3 do mesmo layout), `delivery` (1080 × 1920), `frame` (PNGs), `lint` (lint de layout, [`lint.md`](lint.md)) ou `overlay` (só na v3: trecho com alpha para a sequência, [`overlay.md`](overlay.md)). |
| `composition` | A composição resolvida da revisão, com `durationFrames`, 1080 × 1920 ou 1920 × 1080 e 30 fps; a captura, a janela e o arquivo seguem esse tamanho (as medidas verticais desta página se invertem). O renderer não altera nada nela e a entrega ao runtime em `window.__clipforgeBoot`. |
| `runtime.entry` | `index.html` do bundle do pacote `animation/`, dentro de uma pasta de `allowedRoots`. |
| `runtime.bundleSha256` | SHA-256 de `animation/dist/runtime/runtime.js` (o valor de `files["runtime.js"]` em `build-info.json`). O renderer confere o `runtime.js` da pasta de `entry` antes de abrir o navegador. |
| `browser` | Caminho, versão `159.0.8154.59`, SHA-256 do executável e `gpu`: `{ mode: "gpu", adapterLuid: "0,85225", expectedAdapter: "AMD Radeon RX 9060 XT" }` ou `{ mode: "software", adapterLuid: null, expectedAdapter: null }`. |
| `fonts[]`, `assets[]`, `audio` | Arquivos com SHA-256, todos dentro de `allowedRoots`. Na v2, `audio` é `{ mix: { path, sha256, durationSeconds } }`: o WAV 48 kHz estéreo que a API montou (narração, música e Sonify já em −14 LUFS), com `durationSeconds = durationFrames / 30`. Na v1, `{ narration: … }` com o WAV da narração. `null` sem áudio. |
| `allowedRoots[]` | Únicas pastas que a página pode ler. Nunca a raiz de uma unidade, nem uma pasta que contenha `workDir` ou esteja dentro dele. |
| `workDir` | Pasta existente e **vazia**. Tudo o que o renderer grava fica nela; `workDir/chunks` e `workDir/.renderer` são reservadas. |
| `capture` | Valores fixos por perfil: JPEG 92 com `deviceScaleFactor` 0.6666667 (draft) ou 1 (delivery); PNG sem qualidade no `frame`. `method` sempre `beginFrame`. |
| `plan` | Chunk `k` = `[chunkFrames·k, min(chunkFrames·(k+1), durationFrames))`, worker `k mod workers`. A API usa 300 quadros e `min(5, chunks)` workers. Com mais de uma cena em perspectiva há também `cuts[]`, os inícios de cena em que outro chunk começa (a conta recomeça ali e cada chunk abre um navegador novo); não escreva o campo vazio. No `frame`: `{ workers: 1, chunkFrames: null, chunks: [] }`. |
| `frames[]` | Só no `frame` (1 a 32 quadros crescentes) e no `lint` (as amostras de layout que a API calculou, até `durationFrames`). |
| `overlay` | Só na v3 e só no `overlay`: `{ startFrame, endFrame }`, trecho não vazio dentro de `durationFrames`; o plano é o de 300 quadros deslocado para o trecho. |
| `encoder.preference` | `["h264_amf", "libx264"]` ou `["libx264"]`; `null` no `frame` e no `overlay`. |
| `output` | `partialPath`, `finalPath` e `frameHashesPath` (vídeo), `framesDir` e `frameHashesPath` (`frame`) ou `lintPath` e `frameHashesPath` (`lint`). Os caminhos de escrita ficam dentro de `workDir`. |

As fixtures em `animation/fixtures/render-input/` são exemplos válidos de cada
perfil (com caminhos ilustrativos).

## Perfis

| Perfil | Saída | Vídeo | Áudio |
|---|---|---|---|
| `draft` | MP4 720 × 1280, 30 fps constantes | `h264_amf` VBR de pico 14/16 Mbps; sem AMF, `libx264 veryfast crf 23` | AAC 128 kbps, 48 kHz estéreo |
| `delivery` | MP4 1080 × 1920, 30 fps constantes | `h264_amf` VBR de pico 14/16 Mbps, buffer 32M; sem AMF, `libx264 slow crf 18` | AAC-LC 320 kbps, 48 kHz estéreo |
| `frame` | `frame-{n}.png` em `framesDir`, 1080 × 1920 | — | — |
| `lint` | `lint.json` em `lintPath` (issues), capturas PNG 1080 × 1920 nas amostras e 270 × 480 em todos os quadros, descartadas | — | — |
| `overlay` | MOV de PNG RGBA 8 bits, 1080 × 1920, 30 fps, fundo transparente, montado com `-c:v copy` na fase `pack`. Um quadro em que nada ficou transparente sai do Chromium sem alpha: o renderer acrescenta o alpha cheio, com as mesmas cores (erro `render.overlay_not_rgba` se a captura não for PNG RGBA nem RGB de 8 bits) | sem reencode | — |

Em todo vídeo: GOP de 30, cor convertida para BT.709 limitado com as quatro
tags (`setparams` no filtro e `-color_*` na saída), `+faststart`, sem faixa de
áudio quando a entrada não tem `audio`. O áudio só é codificado (AAC 128 kbps no
`draft`, AAC-LC 320 kbps no `delivery`, 48 kHz estéreo); mixagem e loudness são da
API ([`audio.md`](audio.md)). O encoder é escolhido uma vez por render, pelo
primeiro da preferência que codifica alguns quadros de teste; se ele falhar no
meio, o render falha (nunca mistura encoders).

O renderer confere o parcial com as mesmas regras da API (H.264, tamanho, 30 fps
constantes, número de quadros, duração ± 0,05 s, tags BT.709, AAC 48 kHz
estéreo só com áudio) e põe o resumo em `result.probe`.

## Conferir quadros (perfil `frame`)

Para ver um quadro sem renderizar o vídeo inteiro, monte a entrada com
`profile: "frame"` e os quadros em `frames` (por exemplo, o primeiro, um em
cada cena e o último). Um único navegador abre o runtime uma vez e grava os
PNGs; leva cerca de um a dois segundos mais o tempo de `ready`. O `result`
traz `files[]` com `frame`, `path` e `sha256`. Abra os PNGs para conferir
texto cortado, área segura e contraste.

Um PNG avulso e o mesmo quadro dentro do vídeo vêm de históricos de seek
diferentes e de formatos diferentes; compare-os visualmente, não por hash
(`#animacao-determinismo`).

## Stdout

Cada linha é de um de dois tipos:

- **só dígitos:** quadros já capturados e entregues ao FFmpeg (ou PNGs
  gravados), somados entre os workers, sem diminuir;
- **JSON numa linha** com `event`:
  - `started`: perfil, `captureMethod`, `encoder` e `environment`;
  - `phase`: `capture`, `concat` ou `mux`;
  - `warning`: `code` e `message`;
  - `result` ou `error`.

A última linha JSON é sempre um único `result` ou `error`. O stderr é
diagnóstico livre.

Avisos possíveis: `render.capture_fallback` (o `beginFrame` falhou na sondagem
e o render inteiro usa o fallback), `render.encoder_fallback` (o AMF não
funcionou e o `libx264` foi usado) e `render.probe_unavailable` (sem ffprobe ao
lado do FFmpeg; a conferência fica só com a API).

`frame-hashes.json` traz `revisionId`, `documentSha256`, `profile`, `plan`,
`environment` e o SHA-256 dos bytes de cada captura antes do FFmpeg. Dois
renders da mesma revisão, no mesmo perfil, plano e ambiente, precisam gerar o
mesmo arquivo. Se não gerarem, há estado fora do quadro no template (relógio,
aleatoriedade sem semente, animação CSS livre) ou o ambiente mudou (compare
`environment.flags`, `gpuRenderer` e versões).

## Códigos de saída e o que fazer

| Saída | Significado |
|---|---|
| 0 | Sucesso; a última linha é `result`. |
| 1 | O render falhou; os parciais já foram apagados. |
| 2 | Entrada inválida; nada foi iniciado. |
| 3 | Falta algo na máquina. |

| Código | Saída | O que fazer |
|---|---|---|
| `render.input_invalid` | 2 | `detail.issues[]` traz `path` e `message` de cada problema. Corrija o campo; não repare valores no renderer. |
| `render.workdir_not_empty` | 2 | Use uma pasta nova e vazia por pedido. Não apague arquivos de outro render. |
| `render.path_outside_roots` | 2 | O arquivo citado em `detail.path` está fora de `allowedRoots`. Use um arquivo de pasta autorizada ou acrescente a pasta certa (nunca a raiz de uma unidade). |
| `render.font_missing`, `render.asset_missing` | 2 | Arquivo ausente ou com outro SHA-256 (`detail.reason`). Gere a entrada de novo a partir do store; não edite o hash à mão. Também quando o FFmpeg não extrai os quadros de um vídeo. |
| `render.video_frames_limit` | 2 | Os vídeos da composição pedem mais de 10 800 quadros extraídos, ou 72 000 na horizontal ([`elements-media.md`](elements-media.md)). Encurte as camadas de vídeo. |
| `render.video_start_after_end` | 2 | `startSeconds` depois do fim do vídeo (`detail.assetId`). |
| `render.browser_missing`, `render.browser_mismatch` | 3 | Rode `scripts/setup-animation.ps1`. O renderer só aceita a versão fixada. |
| `render.bundle_mismatch` | 3 | O `runtime.js` ao lado de `runtime.entry` falta ou tem SHA-256 diferente de `runtime.bundleSha256` (`detail.reason`): o bundle mudou depois que a entrada foi gerada. Rode `npm ci && npm run build` em `animation/` e peça o render de novo; nunca edite o hash à mão. Conferido antes de abrir qualquer navegador. |
| `render.gpu_unexpected` | 3 | O renderer WebGL não é a GPU esperada. Veja "GPU" abaixo. |
| `render.lottie_invalid` | 2 | Lottie fora do que o player desenha; `detail.issues` traz `code` e `path` ([`elements-lottie.md`](elements-lottie.md)). |
| `render.validator_unavailable` | 3 | Só com Lottie: o Node não carregou `animation/src/validate/lottie.ts` (22.18 ou mais novo). |
| `render.lint_unavailable` | 3 | Só no `lint`: o Node não carregou `animation/src/lint/*.ts`. Use Node 22.18 ou mais novo (o renderer importa os analisadores em TypeScript). |
| `render.ffmpeg_missing`, `render.encoder_unavailable` | 3 | Instale ou aponte um FFmpeg com `libx264`; `detail.attempts` mostra por que cada encoder falhou. |
| `render.runtime_not_ready` | 1 | `ready` não resolveu em 30 s: fonte ou imagem que não carrega. Rode um `frame` de um quadro para isolar. |
| `render.runtime_error` | 1 | Exceção do runtime ou `seek` rejeitado; `frame` e `chunk` dizem onde. A mensagem começa pelo código do runtime (`runtime.font_load_failed`, `runtime.seek_out_of_range`…). |
| `render.seek_timeout` | 1 | `seek(frame)` passou de 10 s: o template espera algo que não chega (rAF, timer, rede). Só promises são permitidas. |
| `render.request_blocked` | 1 | A página pediu algo fora de `file://` autorizado ou `data:`; `detail.blocked` lista as URLs. Templates não usam rede nem CDN. |
| `render.capture_failed`, `render.frame_size_mismatch` | 1 | Captura sem imagem ou do tamanho errado. Tente `--force-fallback` para separar problema do `beginFrame` de problema da página. |
| `render.encoder_failed` | 1 | FFmpeg falhou num chunk ou no mux; `detail.stderr` traz o fim da saída (texto não confiável). |
| `render.stalled` | 1 | Um worker ficou 60 s sem avançar. Reduza `plan.workers` se a máquina estiver sem memória. |
| `render.concat_failed` | 1 | Concatenação falhou ou o MP4 montado não passou na conferência (`detail.problems`). |
| `render.io_failed` | 1 | Erro de disco, ou `--promote` com `finalPath` já existente. |
| `render.cancelled` | 1 | Ctrl+C, SIGTERM ou stdin fechado com `--watch-stdin`; parciais apagados. |

Quando a API cancela um job, ela encerra a árvore de processos inteira e apaga
`workDir`; nesse caso nenhuma linha de `error` é escrita.

## GPU e navegador: o que a F0 mediu

- **LUID em decimal.** `--use-adapter-luid` precisa de `HighPart,LowPart` em
  decimal (`0,85225`). Em hexadecimal (`0x0,0x14ce9`) o Chromium desliga a GPU
  sem avisar e o WebGL some. A validação recusa o formato hexadecimal.
- **Conferência por worker.** Cada navegador lê o `WEBGL_debug_renderer_info`
  ao iniciar. No modo `gpu`, WARP ("Microsoft Basic Render Driver"),
  SwiftShader, WebGL desligado ou um nome sem `expectedAdapter` dão
  `render.gpu_unexpected`; o render não troca de caminho sozinho. O nome lido
  fica em `environment.gpuRenderer`.
- **Placa errada:** a máquina de render tem também a GPU integrada do Ryzen.
  Se o erro mostrar "AMD Radeon(TM) Graphics", o LUID é o da iGPU ou ficou
  velho depois de um reboot: leia de novo com `tools/gpu-adapter.mjs`.
- **Sem GPU utilizável:** use `browser.gpu.mode = "software"`. Funciona em
  qualquer máquina; na cena típica fica perto da GPU, mas blur e sombras
  pesadas ficam cerca de 3,6 vezes mais lentos.
- **Graphite:** o renderer sempre passa `--disable-features=SkiaGraphite`. Com o
  Graphite, cada captura levou 1,3 a 2 s e a cena pesada perdeu o
  determinismo.
- **Texto LCD:** `--disable-lcd-text` está sempre ligado. Sem ele o texto sai
  com franjas coloridas de antialiasing subpixel.
- **Escala do rascunho:** com `beginFrame`, a escala da emulação não muda o
  tamanho do screenshot; por isso o rascunho lança o navegador com
  `--force-device-scale-factor=0.6666667`. Um `render.frame_size_mismatch` no
  rascunho aponta para essa flag.
- **beginFrame:** o alvo é criado com controle de quadros; durante o
  carregamento o renderer manda quadros `noDisplayUpdates` para fontes e
  layout avançarem (o rAF não dispara nesse modo). Se a sondagem falhar, o
  render inteiro usa `captureScreenshot` e avisa com `render.capture_fallback`.

Desempenho medido na F0 com 5 workers: cerca de 124 fps somados na cena típica
e 67 fps na pesada, só de captura; com o encode AMF em paralelo, cerca de
158 fps no rascunho.
