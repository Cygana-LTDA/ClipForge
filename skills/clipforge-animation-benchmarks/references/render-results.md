# F0 — Resultados das medições de render

Conteúdo:

- [Máquina e versões](#máquina-e-versões)
- [1. GPU usada pelo headless-shell](#1-gpu-usada-pelo-headless-shell)
- [2. Método de captura: beginFrame contra captureScreenshot](#2-método-de-captura-beginframe-contra-capturescreenshot)
- [3. Formato do quadro: JPEG q80/q92 contra PNG](#3-formato-do-quadro-jpeg-q80q92-contra-png)
- [4. Curva de workers (GPU)](#4-curva-de-workers-gpu)
- [5. GPU contra software](#5-gpu-contra-software)
- [6. Encoders: libx264 contra h264_amf](#6-encoders-libx264-contra-h264_amf)
- [7. Estabilidade do AMF (10 minutos)](#7-estabilidade-do-amf-10-minutos)
- [8. Cópias de um padrão](#8-cópias-de-um-padrão)
- [Recomendações](#recomendações)
- [Limitações](#limitações)

Medido em 10–11/12/2026 no desktop de render, com a Skill
`clipforge-animation-benchmarks` 0.1.0 (`scripts/render/bench.mjs`). Os números
abaixo são **medidos**, salvo onde está escrito "estimativa". As evidências
brutas (JSON de cada execução, amostras de GPU/RAM, quadros de exemplo) ficam em
`artifacts/animation-f0/render/` no checkout principal, que é ignorado pelo Git;
cada seção indica a subpasta. Para repetir, siga o `SKILL.md`.

## Máquina e versões

| Item | Valor |
|---|---|
| CPU / RAM | AMD Ryzen 5 7600X, 6 núcleos / 12 threads; 16 GB (15,1 GiB visíveis) |
| GPU dedicada | AMD Radeon RX 9060 XT 8 GB, driver 32.0.32029.2010, DXGI adapter 0, LUID `0x0:0x14CE9` |
| GPU integrada | AMD Radeon(TM) Graphics, driver 32.0.21045.29003, DXGI adapter 1, LUID `0x0:0x16ECF` |
| Adaptador de software | Microsoft Basic Render Driver (WARP), DXGI adapter 2 |
| SO | Windows 11 Pro 10.0.26300, pt-BR |
| Node / npm | v26.7.0 / 11.19.0 |
| FFmpeg | 9.0 full build gyan.dev, com `libx264`, `h264_amf`, `hevc_amf`, `av1_amf`, `ssim`, `psnr`, `libvmaf` |
| puppeteer-core / @puppeteer/browsers | 26.1.0 / 3.3.2 (exatas, `scripts/render/package-lock.json`) |
| chrome-headless-shell | **159.0.8154.59** win64 |
| Origem do navegador | `https://storage.googleapis.com/chrome-for-testing-public/159.0.8154.59/win64/chrome-headless-shell-win64.zip` |
| Arquivo baixado | 130.024.795 bytes, SHA-256 `634e2d077112b1e86f8cdea50aaecd6c47e53c247009fe9c200c54aa281f2ea2` |
| `chrome-headless-shell.exe` | 226.483.712 bytes, SHA-256 `27323491c002802d135d847f02f240c1b6f666aa12a0067f6631ff4e7787adc4` |
| Local | `%USERPROFILE%\.cache\clipforge\chrome-headless-shell\` (fora do OneDrive; `browser.json` com os hashes) |

**Versão do navegador:** o documento previa 157/158. Em 10/12/2026 o canal
"stable" do Chrome for Testing já era 159.0.8154.59, que é também a revisão
testada pelo puppeteer-core 26.1.0. O Chrome instalado na máquina é 157 (não
usado pelo motor; está atrasado). Fixamos 159.

**Cenas de teste** (`scripts/render/scenes/`): 1080×1920, 900 quadros, fontes
locais do Windows carregadas por `FontFace` (Segoe UI Black/Bold/Regular,
Consolas), tudo função de `window.__clipforge.seek(frame)`.

- `typical`: estilo DataSound. Gradiente de fundo, pílula, título colorido,
  gráfico SVG de 240 pontos com área em gradiente e ponto-cabeça, eixos,
  contadores grandes, 24 formas pequenas e rodapé de fonte.
- `heavy`: tudo do `typical` mais 10 blobs de 520 px com `blur(80px)` e
  `mix-blend-mode`, cartão com `backdrop-filter: blur(30px)`, 30 cartões com
  `box-shadow` (um terço com `blur`), `conic-gradient` girando, `text-shadow`
  duplo e grão por quadro em canvas 2D (540×960, semente por quadro).

Rede: toda requisição que não é `file:`/`data:` falha pelo `Fetch` do CDP, e
há um proxy morto (`127.0.0.1:9`) para o tráfego do próprio navegador. Um
`fetch('http://clipforge-blocked.invalid/x')` dentro da cena falhou e foi
registrado como bloqueado. Nenhuma requisição foi bloqueada nas cenas (0 em
todas as execuções), ou seja, elas só carregam arquivos locais.

## 1. GPU usada pelo headless-shell

Método: `bench.mjs gpu`. Para cada conjunto de flags, lê o
`WEBGL_debug_renderer_info`, o `SystemInfo.getInfo` e o tempo de execução
acumulado (`\GPU Engine(*)\Running Time`) por LUID de todos os processos da
árvore do navegador, depois de 20 quadros da cena `typical`. Evidência:
`gpu/2026-12-10T23-47-51-494Z.json` (e `gpu/2026-12-10T23-37-31-688Z.json`,
com o formato hexadecimal do LUID, que falhou).

| Flags | Renderer WebGL | Compositing / raster | Adaptador com trabalho |
|---|---|---|---|
| nenhuma (padrão do headless-shell) | ANGLE Microsoft Basic Render Driver, D3D11 (**WARP**) | software / software | WARP |
| `--use-angle=d3d11 --enable-gpu-rasterization --ignore-gpu-blocklist` | ANGLE **AMD Radeon RX 9060 XT** (0x7590), Direct3D11 | GPU / GPU (Skia Graphite ligado) | RX 9060 XT |
| as mesmas + `--disable-features=SkiaGraphite` (conjunto `gpu` final) | ANGLE AMD Radeon RX 9060 XT, Direct3D11 | GPU / GPU (Ganesh) | RX 9060 XT |
| `gpu` + `--use-adapter-luid=0,85225` | ANGLE AMD Radeon RX 9060 XT, Direct3D11 | GPU / GPU | RX 9060 XT |
| `gpu` + `--use-adapter-luid=0,93903` (prova de que o LUID manda) | ANGLE **AMD Radeon(TM) Graphics** (0x164E), Direct3D11 | GPU / GPU | iGPU |
| `gpu` + `--use-adapter-luid=0x0,0x14ce9` (hex) | WebGL indisponível | software / software | nenhum |
| `--disable-gpu --disable-gpu-compositing` | WARP | software / software | WARP |
| `--use-angle=swiftshader --enable-unsafe-swiftshader` | SwiftShader (Vulkan) | — | nenhum adaptador DXGI |

Fatos:

- **Só flags bastam para usar a RX.** Nenhuma configuração do Windows, BIOS ou
  driver foi alterada. Sem flags, o headless-shell cai no WARP (CPU).
- Hoje as flags do documento já pegam a RX porque ela é o adaptador DXGI 0. Isso
  depende da ordem dos adaptadores (monitor ligado na placa dedicada).
- `--use-adapter-luid` funciona e escolhe qualquer adaptador, mas o formato é
  **decimal** `HighPart,LowPart`. Em hexadecimal, o Chromium rejeita o valor
  em silêncio e desliga a GPU inteira.
- O LUID muda a cada boot; precisa ser lido na hora (`dxgi-adapters.ps1`,
  DXGI `EnumAdapters1`/`GetDesc1`, sem instalar nada).

## 2. Método de captura: beginFrame contra captureScreenshot

Método: `bench.mjs capture --frames 60`. Um navegador por cena e método,
conjunto `gpu`, 1080×1920, 5 quadros de aquecimento por configuração e 60
quadros medidos (quadros 120–179). "total" = `seek` (Runtime.evaluate) +
captura + decodificação do base64. Evidência: `capture/2026-12-11T00-21-26-218Z.json`.

`HeadlessExperimental.beginFrame` **funciona no Windows** com o build 159:
alvo criado com `Target.createTarget({enableBeginFrameControl: true})`, flags
`--enable-begin-frame-control --run-all-compositor-stages-before-draw`,
navegação e espera de `ready`/fontes com `beginFrame({noDisplayUpdates: true})`
a cada 16 ms. O aquecimento levou de 74 a 253 ms com 1 a 5 desses pulsos. Não
houve quadro sem imagem.

ms por quadro (média; p95 da captura entre parênteses), 1 worker:

| Cena | Formato | beginFrame | captureScreenshot |
|---|---|---|---|
| typical | JPEG q92 | **30,8** (31,4) → 32,5 fps | 50,2 (61,3) → 19,9 fps |
| typical | JPEG q80 | 30,2 → 33,1 fps | 50,1 → 20,0 fps |
| typical | PNG | 100,0 → 10,0 fps | 132,4 → 7,6 fps |
| typical | PNG `optimizeForSpeed` | 45,0 → 22,2 fps | 71,3 → 14,0 fps |
| typical | rascunho 720×1280 JPEG q92 | **17,1** → 58,6 fps | 47,6 → 21,0 fps |
| heavy | JPEG q92 | **46,6** (43,6) → 21,5 fps | 51,7 (59,9) → 19,3 fps |
| heavy | PNG | 498,5 → 2,0 fps | 506,4 → 2,0 fps |
| heavy | PNG `optimizeForSpeed` | 92,9 → 10,8 fps | 103,6 → 9,7 fps |
| heavy | rascunho 720×1280 JPEG q92 | 36,1 → 27,7 fps | 50,0 → 20,0 fps |

Fatos:

- beginFrame é 1,6× mais rápido no `typical` e 1,1× no `heavy`, com p95 bem
  mais estável. No rascunho, 2,8× no `typical`.
- O `seek` custa 0,6–0,8 ms no `typical` e 4,4–5,8 ms no `heavy` (o grão em
  canvas 2D é JavaScript na thread principal).
- **Determinismo:** o quadro 100 capturado duas vezes na mesma sessão (com o
  400 no meio) deu o mesmo SHA-256 nas quatro combinações. Em dois lançamentos
  separados do navegador, com o mesmo histórico de seeks, também saiu idêntico
  nas quatro combinações. No `typical`, beginFrame e captureScreenshot deram o
  mesmo PNG. No `heavy`, os dois métodos dão PNGs diferentes entre si, e o
  quadro muda conforme os quadros visitados antes dele (ver "Limitações").
- **Escala de rascunho:** com beginFrame, `Emulation.setDeviceMetricsOverride`
  com `deviceScaleFactor: 2/3` **não muda** o tamanho do screenshot (saiu
  1080×1920). É preciso lançar o navegador com
  `--force-device-scale-factor=0.6666667`; aí sai 720×1280 com o layout em
  unidades de 1080×1920 (`innerWidth` 1080, `devicePixelRatio` 0,667).
  captureScreenshot respeita a emulação.
- **Skia Graphite deixa tudo ~40× mais lento.** Com as flags do documento sem
  `--disable-features=SkiaGraphite`, toda captura levou 1,3–2,0 s por quadro,
  em qualquer formato e nos dois métodos (`capture-gpu-graphite/2026-12-11T00-07-22-843Z.json`).
  Com Graphite, o `heavy` também **não foi determinístico** (hash diferente no
  mesmo quadro). Com Ganesh (`SkiaGraphite` desligado) tudo volta a 30–50 ms e
  ao hash idêntico.
- **Texto LCD:** sem `--disable-lcd-text`, o build 159 desenha texto com
  antialiasing subpixel (franjas coloridas), errado para vídeo. A flag entrou no
  conjunto base depois da curva de workers (item 4); a captura acima e os itens
  3, 6 e 7 já usam a flag. O custo de tempo não mudou (30,8 contra 30,7 ms no
  `typical`).

## 3. Formato do quadro: JPEG q80/q92 contra PNG

Tempo: tabela do item 2. `optimizeForSpeed` não muda nada no JPEG (mesmos
bytes, mesmo SSIM, mesmo tempo); no PNG troca compressão por velocidade
(2,2× a 5,4× mais rápido, 2,5× maior: 911 KiB contra 366 KiB no `typical`;
2,8 MiB no `heavy`). Tamanho médio por quadro: JPEG q80 79/223 KiB, q92
118/368 KiB (`typical`/`heavy`).

Legibilidade: `bench.mjs legibility`. Para os quadros 75, 310 e 620 de cada
cena, SSIM de cada formato contra o PNG sem perdas, no quadro inteiro e em 11
recortes de texto (pílula, título colorido de 58 px, valor de 124 px, ano
colorido, rodapé de 22 px com trecho colorido, escala e 5 rótulos de eixo de
28 px em cinza). Dois espaços: `yuv444p` (cor cheia) e `yuv420p` BT.709 limitado,
que é o que o encoder recebe. 720 comparações, 0 erros. Evidência:
`legibility/2026-12-11T00-21-40-204Z.json`.

| Cena | Formato | SSIM quadro (420) | SSIM texto, média (420) | SSIM texto, pior (420) | pior (444) |
|---|---|---|---|---|---|
| typical | JPEG q92 | 0,9956 | 0,9926 | **0,9875** | 0,9764 |
| typical | JPEG q80 | 0,9938 | 0,9855 | 0,9741 | 0,9629 |
| heavy | JPEG q92 | 0,9890 | 0,9835 | **0,9711** | 0,9268 |
| heavy | JPEG q80 | 0,9822 | 0,9672 | 0,9292 | 0,8647 |
| ambas | PNG `optimizeForSpeed` | 1 | 1 | 1 | 1 |

Fatos:

- Os piores recortes são sempre os rótulos de eixo de 28 px em cinza sobre
  fundo com grão e blur (`heavy`), e a perda está no croma (U/V ~0,80–0,83 em
  q80) mais que na luminância (Y ≥ 0,97). O vídeo final é 4:2:0, o que esconde
  parte dessa perda (coluna 420).
- q92 custa o mesmo tempo que q80 e ~50% mais bytes, irrelevantes no pipe para
  o FFmpeg local.
- Na primeira medição, ainda sem `--disable-lcd-text`, o pior recorte do
  `typical` em q80/444 tinha dado 0,838: a perda vinha das franjas do texto
  LCD, não do JPEG.

## 4. Curva de workers (GPU)

Método: `bench.mjs workers --method beginFrame --format jpeg --quality 92 --optimize`.
N processos `worker.mjs`, cada um com o próprio headless-shell (conjunto `gpu`,
ainda sem `--disable-lcd-text`) e uma faixa contígua de quadros (600 quadros no
`typical`, 300 no `heavy`), liberados juntos depois do aquecimento. Os quadros
são decodificados e descartados (sem encode; o encode concorrente está no item 6).
CPU = média de todos os núcleos na janela; GPU e VRAM pelo `gpu-sampler.ps1`
(~1 amostra/s, por isso as janelas de 4–6 s têm poucas amostras). Evidência:
`workers/2026-12-11T00-10-33-633Z.json` e `workers/samples-*.jsonl`.

| Cena | Workers | fps somados | fps por worker | captura ms/quadro | CPU % | headless-shell WS pico | RX 3D média / pico | RX VRAM pico |
|---|---|---|---|---|---|---|---|---|
| typical | 1 | 32,4 | 32,4 | 30 | 16 | 390 MB | 4 / 5% | 1,9 GB |
| typical | 3 | 96,0 | 32,0 | 30 | 33 | 1,0 GB | 7 / 9% | 2,3 GB |
| typical | 4 | 117,1 | 29,6 | 32 | 58 | 1,4 GB | 9 / 11% | 2,4 GB |
| typical | **5** | **124,1** | 25,0 | 38 | 73 | 1,7 GB | 10 / 13% | 2,6 GB |
| typical | 6 | 133,3 | 22,5 | 43 | 74 | 2,1 GB | 12 / 16% | 2,6 GB |
| typical | 8 | 146,8 | 18,7 | 51 | 95 | 2,9 GB | 13 / 18% | 2,8 GB |
| heavy | 1 | 20,7 | 20,7 | 43 | 15 | 425 MB | 11 / 13% | 2,0 GB |
| heavy | 3 | 49,7 | 16,8 | 52 | 34 | 1,3 GB | 22 / 30% | 2,8 GB |
| heavy | 4 | 60,5 | 15,3 | 58 | 47 | 1,6 GB | 24 / 33% | 3,1 GB |
| heavy | **5** | **66,5** | 13,9 | 64 | 67 | 2,1 GB | 26 / 36% | 3,4 GB |
| heavy | 6 | 70,8 | 12,2 | 72 | 83 | 2,6 GB | 30 / 39% | 3,8 GB |
| heavy | 8 | 78,8 | 10,1 | 86 | 96 | 3,5 GB | 32 / 42% | 4,3 GB |

Fatos:

- O gargalo é a CPU, não a GPU: a RX não passa de 42% em 3D, e a CPU chega a
  95% com 8 workers. Até 3 workers a escala é linear; depois disso cada worker
  a mais rende menos.
- Memória: ~350–430 MB de working set por headless-shell. 8 workers somaram
  3,5 GB. A RAM do sistema já estava em ~9 GB usados por outros programas,
  então 16 GB comportam a curva inteira, mas com pouca folga em 8.
- Nenhuma falha, nenhum quadro sem imagem e nenhum uso da iGPU (0% em 3D em
  todas as execuções).
- **Contra a estimativa do documento** (25–45 fps no típico, 10–20 fps com blur
  pesado): o medido foi 124 fps no `typical` e 67 fps no `heavy` com 5 workers,
  cerca de 3× acima. Um clipe de 60 s (1.800 quadros) sairia em ~15 s de
  captura no `typical` e ~27 s no `heavy`, contra 40–90 s estimados. Ressalva:
  as cenas são sintéticas e os workers não estão codificando.

## 5. GPU contra software

Método: igual ao item 4, com `--flags software` (`--disable-gpu
--disable-gpu-compositing`, raster e compositing na CPU). Evidência:
`workers-software/2026-12-11T00-12-57-027Z.json`.

| Cena | Workers | fps GPU | fps software | software/GPU | CPU % (software) | captura ms (software) |
|---|---|---|---|---|---|---|
| typical | 1 | 32,4 | 39,2 | 1,21× | 21 | 25 |
| typical | 3 | 96,0 | 88,2 | 0,92× | 55 | 32 |
| typical | 5 | 124,1 | 102,3 | 0,82× | 79 | 47 |
| heavy | 1 | 20,7 | 7,6 | 0,37× | 25 | 126 |
| heavy | 3 | 49,7 | 16,2 | 0,33× | 67 | 176 |
| heavy | 5 | 66,5 | 18,6 | **0,28×** | 93 | 251 |

Fatos:

- Na cena típica (gradientes, SVG, texto), o caminho só de CPU é competitivo:
  com 1 worker é até mais rápido (sem a ida e volta da GPU), e com 5 fica 18%
  atrás.
- Com blur grande, `backdrop-filter`, sombras e blend, a GPU rende 3,6× mais.
  O caminho de software satura a CPU com 5 workers em 18,6 fps, valor que cai
  dentro da estimativa de 10–20 fps do documento para blur pesado.
- O caminho de software serve como fallback para outras máquinas, mas efeitos
  pesados ficam lentos nele.

## 6. Encoders: libx264 contra h264_amf

Método: `bench.mjs encode`. Referências sem perdas (FFV1 `yuv420p` BT.709
limitado) de 300 quadros (10 s) de cada cena, capturadas em PNG por beginFrame:
1080×1920 para a entrega e 720×1280 (escala 2/3, render novo, sem redimensionar)
para o rascunho. Cada encode roda duas vezes: com a máquina ociosa e com 5
workers de captura em loop (`typical`, beginFrame JPEG q92), que mantiveram
~105 fps e CPU a 94–98% durante os encodes. Qualidade contra a referência,
quadro a quadro: SSIM, PSNR e VMAF (`libvmaf`, modelo padrão). Evidência:
`encode/2026-12-11T00-57-11-086Z.json`, `encode/samples-*.jsonl` e um MP4 de
cada perfil de rascunho em `encode/`.

`typical` (conteúdo fácil, fundo preto):

| Encoder | Mbps | fps ocioso | fps com 5 workers | SSIM | PSNR dB | VMAF |
|---|---|---|---|---|---|---|
| x264 `slow crf18` (perfil de entrega) | 2,11 | 104,5 | 57,6 | 0,9978 | 51,9 | 98,6 |
| AMF no bitrate da entrega | 1,90 | 230,8 | 157,1 | 0,9970 | 51,1 | 98,6 |
| x264 `veryfast` no bitrate da entrega | 1,98 | 239,0 | 130,2 | 0,9972 | 49,1 | 97,7 |
| x264 `slow` ABR no bitrate da entrega | 2,02 | 106,4 | 59,2 | 0,9976 | 50,7 | 98,4 |
| rascunho 720: AMF `vbr_peak 14M/16M` | 3,71 | 378,1 | 247,0 | 0,9985 | 56,8 | 99,0 |
| rascunho 720: x264 `veryfast crf23` | 0,74 | 516,6 | 275,1 | 0,9956 | 45,8 | 96,7 |
| rascunho 720: x264 `veryfast` no bitrate do AMF | 3,53 | 446,2 | 250,8 | 0,9986 | 53,9 | 98,7 |

`heavy` (blur, blend e grão por quadro, o pior caso para o encoder):

| Encoder | Mbps | fps ocioso | fps com 5 workers | SSIM | PSNR dB | VMAF |
|---|---|---|---|---|---|---|
| x264 `slow crf18` (perfil de entrega) | 17,23 | **33,6** | **19,0** | 0,9658 | 42,3 | 97,5 |
| AMF no bitrate da entrega | 18,50 | 169,9 | 91,4 | 0,9692 | 43,3 | 98,5 |
| x264 `veryfast` no bitrate da entrega | 17,79 | 94,4 | 52,4 | 0,9643 | 42,0 | 95,9 |
| x264 `slow` ABR no bitrate da entrega | 17,65 | 31,3 | 17,7 | 0,9650 | 42,2 | 97,4 |
| rascunho 720: AMF `vbr_peak 14M/16M` | 14,37 | 278,1 | 162,4 | 0,9668 | 42,8 | 99,0 |
| rascunho 720: x264 `veryfast crf23` | 5,38 | 240,7 | 133,5 | 0,9349 | 39,1 | 94,2 |
| rascunho 720: x264 `veryfast` no bitrate do AMF | 14,88 | 198,6 | 115,6 | 0,9649 | 41,9 | 97,7 |

Fatos:

- **Mesmo bitrate:** o `h264_amf` (`-quality quality`) empatou ou superou o
  x264 `veryfast` em VMAF nas duas cenas (98,6 contra 97,7; 98,5 contra 95,9) e
  ficou no nível do x264 `slow` (98,6 contra 98,6; 98,5 contra 97,5). No
  rascunho, no mesmo bitrate, AMF 99,0 contra x264 `veryfast` 98,7 (`typical`)
  e 99,0 contra 97,7 (`heavy`).
- **Velocidade sob carga:** o AMF não disputa a CPU. Com os 5 workers rodando,
  ele perdeu 32–46% da velocidade (o pipe e a conversão de cor ainda usam CPU),
  e o x264 perdeu 43–47%. No `heavy`, o x264 `slow` da entrega cai para
  **19 fps com os workers rodando, abaixo dos 67 fps de captura**: no conteúdo
  com grão e blur, o encode de entrega vira o gargalo, e não a captura.
- O rascunho x264 `veryfast crf23` gasta 5× menos bits que o AMF de 14 Mbps e
  perde qualidade visível no `heavy` (VMAF 94,2, SSIM 0,935). O rascunho AMF de
  14/16 Mbps ficou com 3,7 Mbps no `typical` (o `vbr_peak` economiza em
  conteúdo fácil) e 14,4 Mbps no `heavy`.
- Metadados de cor: no FFmpeg 9, `-color_primaries bt709 -color_trc bt709`
  sozinhos deixaram o MP4 com primárias e transferência "unknown". Os quadros
  precisam ser marcados com `setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv`
  (já no `encoders.mjs`; os MP4 desta medição saíram com as quatro tags BT.709).
- Uma primeira execução (`encode/2026-12-11T00-29-00-301Z.json`) teve as
  métricas de qualidade **inválidas**: o FFmpeg pareou os quadros pelo tempo, e
  a referência MKV tem timestamps em milissegundos (0, 33, 67…) enquanto o MP4
  tem 1/30 s exatos. O resultado foram quadros vizinhos comparados e ~31 dB
  para tudo. A medição válida pareia por índice
  (`settb=1/30,setpts=N` nas duas entradas). As velocidades das duas execuções
  são equivalentes.

## 7. Estabilidade do AMF (10 minutos)

Método: `bench.mjs stability --minutes 10`. 5 workers (beginFrame, JPEG q92,
rascunho 720×1280), cada um mandando os quadros por pipe para o próprio FFmpeg
`h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M`,
em chunks de 300 quadros (10 s) que são fechados, conferidos e apagados (o
primeiro e o último de cada worker são guardados e decodificados inteiros).
Watchdog: qualquer worker 60 s sem progresso conta como travamento e derruba
tudo. Ao fim, o log de Sistema do Windows é consultado (Display, amdkmdag,
dxgkrnl, LiveKernelEvent, WHEA, Kernel-Power, nível erro/aviso). Evidência:
`stability/2026-12-11T00-39-05-337Z.json`, `stability/samples-*.jsonl`,
`stability/sample-chunk.mp4`.

| Medida | Valor |
|---|---|
| Duração | 600 s de parede |
| Quadros capturados e codificados | 94.955 (≈ 52,7 min de vídeo a 30 fps) |
| fps somados | **158,2** (31,6 por worker, estável do início ao fim) |
| Sessões AMF simultâneas | 5; 315 chunks fechados |
| Travamentos (watchdog) | **nenhum** |
| Falhas de processo / quadros sem imagem | nenhuma / 0 |
| Chunks guardados (10) | todos decodificam sem erro; 10 s a ~6,1 Mbps (o último de cada worker é parcial) |
| Eventos do Windows no período | nenhum |
| CPU média | 64% |
| RX: 3D / Video Codec | média 10% / 19% (pico 15% / 37%), estável minuto a minuto |
| RX VRAM pico | 3,0 GB |
| headless-shell (5) WS / FFmpeg (5) WS | ~2,06 GB, sem crescimento em 10 min / 457 MB |
| RAM livre mínima | 5,96 GB |

Fatos:

- Nenhum sinal do travamento relatado para o motor de vídeo das RDNA 4 neste
  driver (32.0.32029.2010), com 5 codificações AMF simultâneas por 10 minutos.
- O bitrate real do rascunho ficou em ~6 Mbps, bem abaixo do alvo de 14 Mbps:
  com `vbr_peak` o AMF gasta menos em conteúdo fácil (fundo preto, poucas
  cores).
- A memória do headless-shell não cresceu ao longo de ~19 mil quadros por
  worker, o que não reproduz aqui a degradação de renders longos citada no §6.6.
  Mesmo assim os chunks continuam recomendados (paralelismo, recuperação).
- O motor de vídeo da RX já mostra ~5% de uso "Video Codec Engine" com a máquina
  parada (outro programa); os números acima incluem esse piso.

## 8. Cópias de um padrão

Medido em 25/12/2026 para o limite do `motion.pattern` (`docs/index.html#animacao-padrao`). Renderer real, 1080 × 1920, JPEG
q92, `beginFrame`, na RX, um navegador. Cada caso tem 3 s (90 quadros, sem contar os 10 primeiros) e foi medido duas vezes, na ida e
na volta. Mediana em ms por quadro, do pedido do quadro à imagem pronta:

| Desenho | 1 cópia | 30 | 60 | 120 |
|---|---|---|---|---|
| Ícone que balança | 16 a 32 | 32 | 32 | 48 |
| Cartão de 3 camadas que balança | 16 | 32 | 47 | 64 |
| Caixa | 30 a 32 | 32 | 31 a 32 | 32 |
| Caixa com sombra | 30 a 32 | 32 | 47 | 48 a 51 |

- **Precisão:** as duas passadas deram medianas a até 6% uma da outra, menos o ícone sozinho, que variou um degrau inteiro. O tempo anda em degraus de 16 ms, um quadro da tela, então uma
  diferença menor que um degrau não quer dizer nada. A segunda metade dos 3 s repetiu a primeira nas medidas de 120 cópias (até 4%): por
  isso 3 s, e não 10.
- **120 cópias custam no máximo 4 vezes uma só** (cartão: 64 ms, 16 quadros por segundo num navegador). A sombra custa um degrau a mais
  a partir de 60. Nada falhou, e 95% dos quadros ficaram abaixo de 80 ms.
- **Limite: 120 cópias por cena**, o maior número medido. Acima dele não há medida; para subir, meça de novo.
- Foi na vez da fila (`--measure-turn`), sem outro trabalho dela ao lado, mas com os programas do dia abertos.

## Recomendações

Separando fato de estimativa: tudo abaixo vem das medições acima, com cenas
sintéticas. A F2 deve repetir os itens 2, 4 e 6 com a primeira peça real.

1. **Método de captura:** `HeadlessExperimental.beginFrame` com
   `screenshot: {format: 'jpeg', quality: 92}` depois do `seek(frame)`. O
   alvo precisa ser criado com `Target.createTarget({enableBeginFrameControl: true})`,
   a navegação e a espera de `ready` precisam de pulsos `noDisplayUpdates`, e o
   rascunho exige `--force-device-scale-factor=0.6666667` no lançamento.
   `Page.captureScreenshot` funciona como fallback (1,1× a 1,6× mais lento,
   mesmo determinismo); a sondagem do beginFrame continua útil para outras
   máquinas. Obrigatório nos dois métodos: `--disable-features=SkiaGraphite`
   (com Graphite, 1,3–2 s por quadro e quadros não determinísticos) e
   `--disable-lcd-text`.
2. **Formato do quadro:** JPEG q92 para quadros opacos. Custa o mesmo tempo que
   q80 e mantém os recortes de texto em SSIM ≥ 0,987 (`typical`) e ≥ 0,971
   (`heavy`, texto cinza de 28 px sobre grão) no espaço 4:2:0 do vídeo.
   `optimizeForSpeed` não altera o JPEG. PNG só quando houver alpha (modo
   overlay), sempre com `optimizeForSpeed: true` (2–5× mais rápido que o PNG
   normal; 10–22 fps por worker contra 21–33 do JPEG).
3. **Número de workers:** **5** processos headless-shell, um por faixa de
   quadros. Rendem 124 fps (`typical`) e 67 fps (`heavy`) só de captura, com a
   CPU a 67–73%, e 158 fps no rascunho com 5 codificações AMF simultâneas (CPU
   64%). 6 workers dão só +6–7% e 8 saturam a CPU (95%). Na entrega com
   `libx264 slow`, o encode já é o gargalo no conteúdo pesado (19 fps sob
   carga), então mais workers não ajudam; a F1 deve dividir o encode por chunk
   ou aceitar esse teto.
4. **Encoder de rascunho:** `h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M`.
   Qualidade igual ou melhor que o x264 `veryfast` no mesmo bitrate, sem usar a
   CPU que a captura disputa, e 10 minutos com 5 sessões simultâneas sem
   travar. Fallback: `libx264 -preset veryfast -crf 23` (o mesmo perfil do
   §6.11) quando o AMF não existir ou falhar na sondagem. Entrega sem
   mudança: `libx264 slow crf18`. Os dados mostram que o AMF no mesmo bitrate
   empata com o x264 `slow` em VMAF, mas trocar o encoder de entrega é
   decisão do usuário e fica fora da F0.
5. **Seleção da GPU:** só por flags, sem configurações do Windows:
   `--use-angle=d3d11 --enable-gpu-rasterization --ignore-gpu-blocklist --disable-features=SkiaGraphite --use-adapter-luid=<HighPart>,<LowPart>`,
   com o LUID **em decimal**, lido do DXGI a cada render (`EnumAdapters1`: o
   adaptador não-software com mais VRAM ou o que tiver "RX 9060" no nome). Na
   inicialização de cada worker, conferir o `WEBGL_debug_renderer_info`: precisa
   conter o adaptador esperado e `Direct3D11`. Se vier WARP, SwiftShader ou outra
   placa, o render cai para o perfil de software ou falha com erro claro. As
   opções 1 e 2 do §6.6 (BIOS e configuração gráfica do Windows) não foram
   necessárias.

## Limitações

- **Cenas sintéticas.** Os números valem para as duas cenas daqui. Templates
  reais (imagens grandes, Lottie, muitos nós de texto) podem custar mais.
- **Janelas curtas na curva de workers.** De 4 a 19 s por ponto, por isso o
  amostrador de GPU (1 amostra/s) tem poucas amostras nos pontos com muitos
  workers. A medição de 10 minutos (item 7) confirma a taxa em regime para 5
  workers no rascunho.
- **Curva sem `--disable-lcd-text`.** A curva de workers (itens 4 e 5) rodou
  antes de a flag entrar no conjunto base. A captura com e sem a flag ficou
  igual (30,7 contra 30,8 ms no `typical`), então a curva não foi refeita.
- **Determinismo depende do histórico no `heavy`.** O mesmo quadro sai idêntico
  entre lançamentos quando a sequência de seeks é a mesma. Mas o quadro 100 do
  `heavy` depois de visitar outros quadros difere do quadro 100 visitado direto
  (PSNR 73,9 dB, ou seja, diferenças de 1 nível em poucos pixels; o `typical`
  não muda). Os dois métodos de captura também dão PNGs ligeiramente diferentes
  no `heavy`. Para o aceite "render duplo idêntico" da F1, compare chunks
  renderizados com a mesma faixa ou use a tolerância perceptual prevista no
  §6.5, e não hash de quadros vindos de históricos diferentes.
- **Medições divididas com a voz.** O lock garantiu exclusividade durante cada
  medição, mas outros programas do usuário seguiam abertos (~9 GB de RAM em
  uso e ~5% do motor de vídeo ocupado antes de qualquer teste).
- **O AMF entregou menos bitrate que o pedido** em conteúdo fácil (6 Mbps no
  rascunho do item 7 com alvo de 14). Isso não é falha, mas o tamanho do
  arquivo do rascunho varia com o conteúdo.
- **Driver e navegador fixos.** Driver AMD 32.0.32029.2010 e headless-shell
  159.0.8154.59. Uma troca de qualquer um dos dois pede uma nova rodada dos
  itens 1, 2 e 7.
- **Arquivos brutos podados.** Dos quadros salvos para o item 3, ficaram só os
  do quadro 310 (PNG, JPEG q92 e q80 de cada cena) e os retângulos de recorte.
  Para refazer a legibilidade, rode `capture` de novo antes.
