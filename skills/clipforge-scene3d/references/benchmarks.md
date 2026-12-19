# F0 do Cenário 3D: resultados das medições

Conteúdo:

- [Máquina e versões](#máquina-e-versões)
- [Sala de teste](#sala-de-teste)
- [1. Dispositivos e GPU certa](#1-dispositivos-e-gpu-certa)
- [2. Tempo por quadro e memória](#2-tempo-por-quadro-e-memória)
- [3. Amostras sem ruído visível](#3-amostras-sem-ruído-visível)
- [4. Cintilação (2 s, 60 quadros, semente fixa)](#4-cintilação-2-s-60-quadros-semente-fixa)
- [5. Determinismo](#5-determinismo)
- [6. Custo de abrir o Blender e custo das prévias](#6-custo-de-abrir-o-blender-e-custo-das-prévias)
- [7. Pessoa recortada com sombra](#7-pessoa-recortada-com-sombra)
- [8. `blender -b` chamado por scripts](#8-blender--b-chamado-por-scripts)
- [9. Calibração EEVEE × Cycles](#9-calibração-eevee--cycles)
- [10. Orçamento de memória de vídeo](#10-orçamento-de-memória-de-vídeo)
- [Números para o agendador (F1.5) e o validador (F1)](#números-para-o-agendador-f15-e-o-validador-f1)
- [Recomendação: decisão de renderizador](#recomendação-decisão-de-renderizador)
- [Limitações](#limitações)

Medido em 16/12/2026 no desktop principal, com os scripts de `scene3d/bench/`
(`bench.py` e `blender/job.py`). Os números são **medidos**, salvo onde está
escrito «estimativa». Os brutos (quadros, MP4, logs, JSON por execução e o
`runs.csv` com todas as execuções) ficam em
`%USERPROFILE%\.cache\clipforge\scene3d-f0\<suíte>\<data-hora>\`, fora do Git.
Cada seção indica a suíte. Para repetir:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-scene3d.ps1 -CheckAssets
& .venv/Scripts/python.exe scene3d/bench/bench.py <suíte> [--samples 64]
```

Toda suíte segura a trava de medição compartilhada
(`%USERPROFILE%\.cache\clipforge\animation-f0\heavy-measure.lock`, código do
`measure_lock.py`, dono `scene3d-f0`) e a solta no fim. Toda execução mede a
carga de CPU de fora (o que não é o Blender nem o amostrador de GPU). Acima de
10%, a execução curta (até 180 s) ou de CPU é repetida, e a descartada fica no
`runs.csv` com o sufixo `-descartado-carga`. As execuções longas de GPU só são
marcadas. Houve carga externa de 10 a 34% em alguns momentos (outros agentes
rodando testes). As execuções afetadas foram repetidas, e os números abaixo são
das repetições.

## Máquina e versões

| Item | Valor |
|---|---|
| CPU / RAM | Ryzen 5 7600X, 6 núcleos / 12 threads; 15,1 GiB visíveis |
| GPU dedicada | Radeon RX 9060 XT, 8.048 MiB (DXGI), driver 32.0.32031.5009 (Vulkan: «AMD proprietary driver 26.12.1 (LLPC)»). Vulkan `1002/7590/0`, HIP `HIP_AMD Radeon RX 9060 XT_0000:03:00` |
| GPU integrada | Radeon(TM) Graphics, driver 32.0.21045.35002. Vulkan `1002/164e/1`, HIP `..._0000:14:00` |
| SO | Windows 11 Pro 10.0.26300, pt-BR, monitor ligado na RX |
| Blender | 5.2.6 LTS portátil, hash de build `7ff2de0bb2c1`, em `%USERPROFILE%\.cache\clipforge\blender\5.2.6\`. Zip oficial com SHA-256 `005457c5…1f033e` (`scripts/setup-scene3d.ps1`) |
| FFmpeg | 9.0 full build (gyan.dev), com `h264_amf` e `libx264` |
| Linha de comando | `blender -b --factory-startup --gpu-backend vulkan --gpu-device <id da RX> --gpu-device-no-fallback -t 12 -P scene3d/bench/blender/job.py -- job.json` |

O driver da RX mudou desde a F0 do motor de animação (era 32.0.32029.2010).
Os LUIDs também mudaram (mudam a cada boot) e são lidos na hora pelo
`animation/render/tools/dxgi-adapters.ps1`.

## Sala de teste

`scene3d/bench/blender/room.py`. É uma sala fechada de 4 × 5 × 2,8 m, com a
parede atrás da câmera aberta para o HDRI entrar como uma porta. Tem:

- piso `concrete_floor_worn_001` e paredes e teto `painted_plaster_wall`
  (materiais `.blend` do Poly Haven, com os caminhos das imagens refeitos para
  absolutos);
- mesa `metal_office_desk`, estante `steel_frame_shelves_01`, quadro de força
  `power_box_01` e duas luminárias `mounted_fluorescent_lights` (glTF);
- duas luzes de área de 220 W sob as luminárias e o HDRI `storeroom_2k.exr` com
  intensidade 0,6;
- câmera a 1,35 m, lente de 26 mm (35 mm equivalentes no lado maior), em AgX.

Ao todo são 68 mil polígonos (0,13 milhão de triângulos) e 22 imagens: 16 de
8 bits em 2k, 5 em float 2k (normal e rugosidade em EXR, deslocamento em PNG de
16 bits) e o HDRI de 2048 × 1024.

**Os glTF carregam.** O `.bin` veio da pasta 8k do Poly Haven, mas o
`byteLength` bate com o arquivo e a geometria tem tamanho plausível. A malha do
glTF é a mesma em todas as resoluções.

**Problema encontrado:** o `steel_frame_shelves_01` vem dez vezes maior
(11 × 5 × 21,4 unidades para uma estante de cerca de 2,1 m). O banco aplica
escala 0,1 (`ASSET_SCALE` em `room.py`). O catálogo da F1 precisa registrar a
escala de cada asset, e o validador deveria recusar um tamanho implausível.

## 1. Dispositivos e GPU certa

Suítes `backend`, `hipmask` e `matrix`. A prova de qual adaptador trabalhou vem
dos contadores `\GPU Engine(pid_<blender>*)` por LUID
(`scene3d/bench/gpu_sampler.ps1`) e do `gpu.platform.renderer_get()` da sessão.

**Cycles (HIP):**

- A 5.2.6 lista a RX e a GPU integrada como dispositivos HIP, mais a CPU. Com
  `--factory-startup`, **todos vêm marcados**. O `job.py` marca só o
  dispositivo cujo nome contém «RX 9060 XT» e falha se ele não existir.
- **A RX renderiza sem cair para a CPU.** O motor `Compute 0` da RX fica em
  88–91% durante o render, e a GPU integrada em 0,1%. O processo do Blender
  usa cerca de 1,2 núcleo. A GPU é 10× mais rápida que a CPU (seção 2), e a
  imagem difere da CPU só no ruído do denoise (PSNR 56 dB).
- **HIP-RT funciona** (`use_hiprt`, ligado por padrão na 5.2). Veja a seção 2.
- **A GPU integrada desmarcada ainda ganha um contexto HIP:** 141 MiB de
  memória «dedicada» dela, que sai da RAM do sistema. Com
  `HIP_VISIBLE_DEVICES=0` no ambiente do Blender, a lista do Cycles fica só
  com a RX e a CPU, a GPU integrada fica em 0 MiB e o pico de RAM cai 90 MiB.
  O tempo não muda. É a mesma variável que o worker de narração já usa.
- **O OIDN roda na GPU.** O `has_oidn_gpu_devices()` dá `True`, e o
  `denoising_use_gpu` está ligado. Ligar o denoise sobe a VRAM do processo de
  1,74 para 3,26 GiB em 1080 × 1920, ou seja, os buffers do OIDN estão na
  placa. O custo é de cerca de 0,9 s por quadro em 1080 × 1920.

**EEVEE e Workbench (backend gráfico):**

| Execução (540 × 960, 3 quadros) | Renderer da sessão | 1º quadro | Regime | VRAM do processo |
|---|---|---|---|---|
| `--gpu-backend opengl` (primeira vez, sem cache) | OPENGL, RX 9060 XT | 15,45 s | 0,35 s | 2.982 MiB |
| `--gpu-backend vulkan`, sem `--gpu-device` | VULKAN, RX 9060 XT | 1,00 s | 0,31 s | 1.894 MiB |
| `vulkan --gpu-device 1002/7590/0 --gpu-device-no-fallback` | VULKAN, RX 9060 XT | 0,98 s | 0,30 s | 1.895 MiB |
| `vulkan --gpu-device 1002/164e/1` (GPU integrada, prova) | VULKAN, Radeon(TM) Graphics | 11,1 s | **6,40 s** | 145 MiB na integrada, RAM 3,6 GiB |
| Workbench `opengl` | OPENGL, RX | 0,60 s | 0,035 s | — |
| Workbench `vulkan` + RX | VULKAN, RX | 1,31 s | 0,041 s | 203 MiB |

O que isso mostra:

- **No Vulkan, a GPU é escolhida por flag.** O `--gpu-device` funciona: com o
  id da integrada, o EEVEE roda nela e fica 21× mais lento. Com o
  `--gpu-device-no-fallback`, um id inválido vira erro, em vez de cair na
  preferência salva. O `bench.py` lê o id pelo nome a cada execução
  (`blender --gpu-backend vulkan --gpu-device help`), porque o índice pode
  mudar.
- **No OpenGL, o Blender 5.2 não tem flag de dispositivo** (o `--gpu-device`
  só vale no Vulkan). Hoje ele pega a RX porque o monitor está nela. Forçar a
  RX no OpenGL exigiria a preferência gráfica do Windows para o `blender.exe`
  (Configurações > Sistema > Tela > Gráficos, que grava em
  `HKCU\Software\Microsoft\DirectX\UserGpuPreferences`). Nada disso foi
  alterado. Com o Vulkan, não é preciso.
- É o mesmo padrão do motor de animação, que escolhe o adaptador por flag
  (`--use-adapter-luid`) e confere o renderer ao abrir cada worker, sem mexer
  no Windows.

## 2. Tempo por quadro e memória

Suíte `matrix`, 64 amostras com OIDN na GPU (a escolha da seção 3), semente 7
fixa, câmera em deslize lento, `-t 12`, dados persistentes ligados. «Regime» é
a mediana dos quadros depois do primeiro. RAM é o pico do working set do
processo, e «commit» é o pico de memória privada (`GetProcessMemoryInfo`). VRAM
é o pico de `\GPU Process Memory(pid_*)\Dedicated Usage` na RX.

| Perfil | Quadro | 1º quadro | Regime | RAM | Commit | VRAM (RX) |
|---|---|---|---|---|---|---|
| Workbench (clay) | 540 × 960 | 0,28–0,38 s | 0,041 s | 1.048 MiB | 1,5 GiB | ~270 MiB |
| EEVEE, 64 amostras TAA | 540 × 960 | 1,05 s | 0,31 s | 1.584 MiB | 3,9 GiB | 1.895–2.236 MiB |
| EEVEE, 64 amostras TAA | 1080 × 1920 | 1,44 s | 0,69 s | 1.630 MiB | 4,1 GiB | 2.152–2.323 MiB |
| Cycles GPU, HIP-RT ligado | 540 × 960 | 2,97 s | 1,55 s | 1.412 MiB | 2,4 GiB | 2.168 MiB (+141 na integrada) |
| Cycles GPU, HIP-RT desligado | 540 × 960 | 2,84 s | 1,66 s | 1.415 MiB | 2,7 GiB | 2.392 MiB |
| Cycles GPU, HIP-RT ligado | 1080 × 1920 | 7,58 s | **6,12 s** | 1.559 MiB | 2,5 GiB | **3.189 MiB** |
| Cycles GPU, HIP-RT desligado | 1080 × 1920 | 7,75 s | 6,56 s | 1.562 MiB | 2,7 GiB | 3.005 MiB |
| Cycles GPU, HIP-RT, 128 amostras | 1080 × 1920 | 13,6 s | 12,0 s | 1.544 MiB | — | 3.189 MiB |
| Cycles CPU (12 threads) | 540 × 960 | 15,5 s | 15,2 s | 1.536 MiB | 1,9 GiB | — |
| Cycles CPU (12 threads) | 1080 × 1920 | 60,8 s | 60,4 s | 2.853 MiB | 3,1 GiB | — |

- **O HIP-RT acelera 7%** em 1080 × 1920 (6,12 contra 6,56 s). Em 540 × 960
  ganha 7% também, e a imagem fica igual (PSNR 59 dB entre os dois). A VRAM
  não tem sinal claro: em 1080 o HIP-RT usou 184 MiB a mais, e em 540, 224 a
  menos. Fica ligado.
- **A CPU é 10× mais lenta** e ocupa a máquina inteira (94% das 12 threads).
  Ela não serve nem de reserva para entrega.
- O tempo cresce quase linear com as amostras (cerca de 0,09 s por amostra em
  1080 × 1920). Há também um custo fixo por quadro de cerca de 2 s em 1080: o
  denoise, a leitura do filme, a conversão AgX e a gravação do PNG.
- A GPU fica em ~90% no Cycles. O gargalo é a placa, não a CPU.
- **A VRAM não varia com as amostras.** O pico de 4.096 amostras foi
  3.262 MiB.
- Durante as medições, o resto da máquina (Windows, navegador, Discord) ocupou
  de 0,90 a 1,25 GiB da RX (mediana de 0,95 GiB).

## 3. Amostras sem ruído visível

Suítes `ladder` e `speed`. Mesmo quadro em 1080 × 1920, com OIDN na GPU
(albedo + normal, pré-filtro `ACCURATE`) e sem amostragem adaptativa.
Referência: 4.096 amostras com denoise. A imagem foi aberta e comparada em
recortes de 200% (`ladder/*/zoom-drawers.png` e
`view-desk-16-64-256-4096.png`).

| Amostras | s/quadro | PSNR × ref. | SSIM × ref. | Sem denoise: PSNR × ref. |
|---|---|---|---|---|
| 16 | 3,9 | 45,2 dB | 0,9846 | 30,0 dB |
| 32 | 4,0 | 46,6 dB | 0,9889 | — |
| **64** | **6,8** | **47,8 dB** | **0,9911** | 36,6 dB |
| 128 | 12,6 | 48,9 dB | 0,9927 | — |
| 256 | 25,9 | 49,8 dB | 0,9939 | 42,7 dB |
| 512 | 49,9 | 50,7 dB | 0,9948 | — |
| 1.024 | 98,8 | 51,7 dB | 0,9958 | 48,0 dB |
| 4.096 | 389,5 | ref. | ref. | — |

- **Olhando as imagens:** com 16 amostras, a sombra sob a mesa e o piso ficam
  borrados e manchados. **Com 64, a 200% não se distingue da referência.**
  Acima disso, a diferença está abaixo do que se vê.
- **Luz «rápida»** (4 rebatimentos, sem cáustica, clamp indireto 10): só 7%
  mais rápida (11,6 contra 12,6 s com 128 amostras) e 0,8% mais escura. Não
  compensa. Ficam os rebatimentos padrão.
- **Amostragem adaptativa** (limiar 0,01, máximo 256): 21,4 s contra 25,9 s
  com 256 fixas, e qualidade igual. O ganho é pequeno, e com 64 fixas ela não
  é necessária.
- **Recomendação:** 64 amostras fixas + OIDN na GPU para a entrega desta sala.
  Uma sala mais escura, ou com mais luz só indireta, pode pedir 128. O N5 (2 s
  na qualidade da entrega) é quem confere, take a take.

## 4. Cintilação (2 s, 60 quadros, semente fixa)

Suítes `flicker` e `flickerref`. São 60 quadros em 1080 × 1920 a 30 fps, com
semente 7 fixa e a câmera deslizando 0,30 m em 2 s. O MP4 sai pelo
`h264_amf` (`-quality quality -rc vbr_peak -b:v 14M -maxrate 16M`). O encode
de 60 quadros leva de 1,1 a 1,4 s.

Para separar a cintilação do movimento da câmera, os quadros 29 a 31 foram
renderizados também com 1.024 amostras, no mesmo movimento. O erro de cada
quadro (quadro − referência) foi medido. A **variação do erro de um quadro para
o seguinte** é o que o olho lê como cintilação, e o movimento se cancela,
porque as duas sequências andam igual.

| Região (níveis de 0–255) | 64 amostras: erro médio | 64: variação por quadro | 128: erro médio | 128: variação por quadro |
|---|---|---|---|---|
| Parede lisa | 0,43 | 0,62 | 0,38 | 0,54 |
| Piso | 0,48 | 0,65 | 0,41 | 0,56 |
| Vão escuro sob a mesa | 0,68 | 0,74 | 0,63 | 0,68 |
| Quadro inteiro | 0,63 | 0,78 | 0,56 | 0,69 |

- **Sem cintilação visível com 64 amostras.** A variação fica abaixo de 1
  nível de 255 em todas as regiões. A média da parede não salta entre quadros
  (o maior salto de aceleração foi de 0,016 nível). Os recortes a 200% de
  quadros seguidos (`flicker/*/cycles-crop-desk-28-32.png`) ficam estáveis.
  A diferença ampliada 8× entre os quadros 30 e 31
  (`cycles-diff-30-31-x8.png`) mostra só as bordas que andam com a câmera,
  sem manchas do denoise.
- Subir para 128 amostras reduz a variação em ~12% e dobra o tempo. Não
  compensa nesta sala.
- **Limitação:** eu não assisto ao vídeo. A conclusão vem das métricas e dos
  quadros abertos. Os MP4 para o usuário ver estão em
  `flicker/20261216-205123/cycles-60f.mp4` (64 amostras) e
  `flicker/20261216-205907/cycles-60f.mp4` (128).

## 5. Determinismo

Suítes `determinism` e `detdiag`. É o mesmo quadro em duas execuções
seguidas, com o hash dos pixels decodificados (os metadados `use_stamp_*` do
PNG estão desligados).

| Perfil | Idêntico? | Maior diferença | Pixels diferentes |
|---|---|---|---|
| Workbench 540 | **sim** | 0 | 0 |
| EEVEE 540 (Vulkan) | não | 1 nível | 0,37–0,54% |
| EEVEE 1080 (Vulkan) | não | 1–2 níveis | 0,15% |
| EEVEE 540 (OpenGL) | não | 1 nível | 0,04% |
| Cycles GPU + OIDN GPU (com e sem HIP-RT) | não | 1 nível | 5,4% |
| Cycles GPU sem denoise | não | 1 nível | 0,0035% |
| Cycles GPU + OIDN na CPU | não | 1 nível | 0,014% |
| Cycles CPU + OIDN (12 threads) | não | 1 nível | 0,003–0,006% |
| Cycles CPU sem denoise | **sim** | 0 | 0 |
| Cycles CPU + OIDN com 1 thread | **sim** | 0 | 0 |

- **Hash idêntico só sai no Workbench e no Cycles na CPU com OIDN em 1
  thread.** Na prática, isso não serve para a entrega.
- A maior fonte é o **OIDN na GPU** (5% dos pixels mudam 1 nível). O path
  tracer na GPU e o EEVEE variam muito menos, mas também variam.
- Todas as diferenças são de no máximo 1 ou 2 níveis de 255, com PSNR entre
  65 e 98 dB. Ninguém enxerga isso.
- **Consequência para a F1:** o aceite «mesmos hashes de quadro» (hoje em
  `docs/index.html#cenario-3d-determinismo`) não se cumpre na GPU. A
  comparação de quadros precisa de tolerância, como o motor de animação já
  faz: diferença máxima de 2 níveis, no máximo 6% de pixels diferentes e
  PSNR de pelo menos 60 dB. A chave de
  cache e a aprovação continuam no hash do documento e dos assets, e não no
  dos pixels. Isso muda o plano, e precisa da confirmação do usuário.
- **Depois de reiniciar a máquina** (medido em 17/12/2026, depois do boot das
  17:53): a mesma suíte comparada com a linha de base
  `scene3d-f0/determinism-20261216-212545.json`, quadros 1 e 30 de cada perfil, com
  a tolerância decidida pelo usuário (2 níveis, 8% dos pixels, PSNR ≥ 60 dB, função
  `scene3d.render.images.compare`). Todos passam:

  | Perfil | Hash idêntico? | Maior diferença | Pixels diferentes | PSNR |
  |---|---|---|---|---|
  | Workbench 540 | **sim** | 0 | 0 | ∞ |
  | EEVEE 540 | não | 1 nível | 0,41–0,44% | 76,4–76,7 dB |
  | EEVEE 1080 | não | 1–2 níveis | 0,11–0,16% | 80,8–82,3 dB |
  | Cycles GPU + OIDN, com HIP-RT, 1080 | não | 1 nível | 5,46–5,51% | 65,4 dB |
  | Cycles GPU + OIDN, sem HIP-RT, 540 | não | 1 nível | 5,31–5,44% | 65,4–65,5 dB |
  | Cycles CPU + OIDN, 540 | não | 1 nível | 0,002–0,006% | 95,4–100 dB |

  O reinício não muda nada além da variação já vista entre duas execuções seguidas.
  O `sameAsBaseline` do `bench.py` compara só o hash exato, por isso marca `false`
  em tudo que não é Workbench. Vale a comparação com tolerância. Houve carga externa
  de 13–56% durante a medição: só os tempos foram afetados, e os quadros não.

## 6. Custo de abrir o Blender e custo das prévias

Suíte `startup`, e as marcas de tempo de todas as execuções
(`launch` no `record.json`).

| Etapa (sessão com cache quente) | EEVEE 540 | Cycles GPU 540 |
|---|---|---|
| Abrir o Blender até o script começar | 0,49–0,65 s | 0,49–0,67 s |
| Montar a sala (glTF, materiais, HDRI) | 1,06–1,10 s | 1,09–1,10 s |
| Sobra do 1º quadro (shaders, ou kernel + BVH + texturas) | 0,63–0,75 s | 1,18–1,47 s |
| Fechar | 0,24–0,25 s | 0,26–0,32 s |
| **Custo fixo por sessão** | **~2,5 s** | **~3,3 s** |

- `blender -b --factory-startup --python-expr "import bpy"`, sozinho, leva
  0,51 s no OpenGL e 0,58 s no Vulkan.
- **Primeira vez, com o cache frio** (a primeira execução da F0, logo depois
  de instalar): o 1º quadro do EEVEE no Vulkan levou 6,5 s, e no OpenGL
  15,1 s. O do Cycles levou 4,6 s (contra 3,0 s depois). O Blender guarda o
  cache em `%LOCALAPPDATA%\Blender Foundation\Blender\Cache`
  (`vk-spirv-cache`, `vk-pipeline-cache` e `gl-shader-cache`, cerca de 3 MB)
  e o lê pela API de pastas do Windows. Trocar a variável `LOCALAPPDATA` não
  esfria o cache (testado). Por isso o frio não foi repetido: seria preciso
  mexer no cache da máquina.
- **Para a F1.5 e a F3.5:** abrir o Blender de novo a cada pedaço custa cerca
  de 3,5 s, contra ~25 min de um take de 8 s na entrega. Um processo por take
  serve, e não é preciso juntar takes num pedaço.

**Escada de prévias para um take típico de 8 s** (240 quadros; suíte
`previews`, mais a `flicker` para o N5):

| Nível | O que roda | Medido |
|---|---|---|
| N0 | validador e projeção, sem render | — (F1) |
| N1 Esboço | Workbench 540, 6 quadros-chave | **2,4 s** de parede |
| N2 Animatic | Workbench 540, 240 quadros + MP4 | **12,0 s** + 0,5 s de encode |
| N3 Aparência | EEVEE 540, 6 quadros-chave | **4,4 s** |
| N4 Quadro de prova | Cycles 1080, 64 amostras, 3 quadros | **21,6 s** |
| N5 Trecho final | Cycles 1080, 64 amostras, 60 quadros + MP4 | **6,2 min** (12,2 min com 128 amostras) |
| N6 Rascunho completo | EEVEE 540, 240 quadros + MP4 | **73 s** + 0,5 s |
| N7 Entrega | Cycles 1080, 64 amostras, 240 quadros | estimativa: 3,5 s + 240 × 6,1 s ≈ **24,5 min** (≈ 48 min com 128) |

Estimativas para uma peça de 40 s toda em 3D (1.200 quadros): a entrega no
Cycles leva cerca de **2 h**, e o rascunho N6 cerca de 6 min. Uma entrega em
EEVEE 1080 levaria cerca de 14 min (0,69 s por quadro).

## 7. Pessoa recortada com sombra

Suíte `shadow`. **Não há recorte RVM real nesta máquina:** a busca por
`fgr.mp4`, `pha.mp4`, `*.pha.mp4` e `matte.json` em `artifacts/`, em `Clips/`,
no cache de recortes do anúncio vertical, no resto do perfil do usuário e no
worktree antigo não achou nada. O teste usou uma silhueta sintética de
1,80 m, com alfa suavizado (`room._person_image`), no mesmo lugar e no mesmo
quadro de 1080 × 1920. A comparação com um recorte real fica pendente.

| | Camada (plano só de sombra + pessoa por cima em 2D) | Cartão parado (plano visível) |
|---|---|---|
| EEVEE (5.2, Vulkan) | **funciona:** o plano com `visible_camera = False` e só `visible_shadow` projeta sombra e não aparece | funciona (`DITHERED` + `use_transparent_shadow`) |
| Cycles | funciona | funciona |

- **A dúvida da sombra no modo camada está resolvida: o EEVEE 5.2 respeita o
  plano invisível que só projeta sombra.** A sombra de fora da silhueta escurece o
  chão e a mesa em 15 níveis em média, nos dois motores (EEVEE: 283 mil pixels
  com mais de 2 níveis; Cycles: 331 mil). A forma é a mesma, com borda mais
  dura e granulada no EEVEE e mais macia no Cycles
  (`shadow/*/shadow-footprint-eevee-cycles.png`).
- A grade lado a lado está em `shadow/*/shadow-grid.png`, e o recorte em
  `shadow-crop.png`. A camada é composta com `over` em alfa direto, como o
  build do anúncio empilha uma camada RVM.
- Com as luzes de teto desta sala, a sombra cai quase sob os pés. Um preset de
  luz com a principal de lado (como a ficha de gravação pede) mostraria mais
  diferença entre os modos.
- O cartão no EEVEE não mostrou serrilhado nem a sombra retangular da placa.
  Com uma silhueta sintética, porém, isso não vale como prova para cabelo e
  bordas reais.

## 8. `blender -b` chamado por scripts

- **Funciona com o backend fixado**, inclusive o EEVEE, tanto no Vulkan quanto
  no OpenGL. Todas as execuções medidas da F0 (94, no `runs.csv`) foram
  `blender -b --factory-startup --gpu-backend vulkan …` chamadas pelo Python,
  sem janela e sem nenhuma falha.
- Ressalva: o desktop tem monitor e as chamadas rodaram na sessão interativa
  do usuário. Windows realmente sem tela, por área de trabalho remota ou num
  serviço na sessão 0, não foi testado.
- **Backend recomendado: Vulkan, com a RX fixada por `--gpu-device`.** Ele
  escolhe a GPU por flag, compila os shaders cerca de 2,4× mais rápido na primeira vez
  e usa 1,1 GiB de VRAM a menos que o OpenGL no EEVEE. O regime é igual ou
  melhor. O plano dizia apenas para fixar a 5.2, mas o padrão dela no Windows
  é o OpenGL. Esta é uma escolha nova, e precisa ir para o registro de
  decisões.

## 9. Calibração EEVEE × Cycles

Suíte `calibrate`: os mesmos quadros 1, 30 e 60 em 1080 × 1920. O Cycles com
64 amostras é a referência. A tabela traz a luma média (0–255) por faixa do
quadro (média de 3 colunas).

| Faixa | Cycles | EEVEE padrão | EEVEE sem ray tracing |
|---|---|---|---|
| Teto (só luz indireta) | 138,5 | **51,3 (−63%)** | 35,6 (−74%) |
| Parede do fundo | 193,7 | 186,3 (−4%) | 186,3 (−4%) |
| Mesa e base da parede | 133,1 | 128,5 (−3%) | 126,6 (−5%) |
| Piso | 167,4 | 164,6 (−2%) | 164,0 (−2%) |
| Quadro inteiro | 158,2 | 132,6 | 128,1 |

- **Nas superfícies com luz direta, o EEVEE fica de 2 a 5% abaixo do Cycles.
  Nas que só recebem luz rebatida, como o teto de uma sala com luminárias
  viradas para baixo e o vão sob a mesa, fica muito mais escuro.**
- Três tentativas não mudaram nada: 128 amostras, o «fast GI» em modo
  `GLOBAL_ILLUMINATION` com rastreio de tela e um volume de luz assado no
  `-b` (o bake levou 3,1 s e funcionou, mas o teto ficou igual). A calibração
  fina fica para a F1, com o preset de luz real.
- **Para as prévias:** o N3 (EEVEE) serve para composição, cor e materiais. A
  luz geral e a sombra suave só valem no N4 (Cycles), que o plano já exige
  antes de aprovar a luz. Uma luz de preenchimento só para o EEVEE quebraria a
  regra de a prévia e a entrega lerem o mesmo documento, então não é
  recomendada.

## 10. Orçamento de memória de vídeo

Suíte `budget`, em 1080 × 1920, 16 amostras e 2 quadros. A carga extra é
imagem de 2048² com 8 bits, cada uma num material próprio, e uma grade de
quadriláteros, tudo dentro do quadro.

| Cena | Cycles GPU: VRAM | Cycles: RAM | EEVEE: VRAM | EEVEE: RAM |
|---|---|---|---|---|
| Vazia (chão + 1 luz): base do motor | 2.622 MiB | 668 MiB | 1.381 MiB | 546 MiB |
| Sala de teste | 3.189 | 1.544 | 2.152 | 1.628 |
| Sala + 24 texturas 2k | 3.574 | 2.361 | — | — |
| Sala + 48 texturas 2k | 3.959 | 3.123 | 4.461 | 3.241 |
| Sala + 2 M de triângulos | 3.545 | 1.901 | — | — |
| Sala + 6 M de triângulos | 4.265 | 2.964 | 2.827 | 2.965 |

Inclinações medidas:

- **Cycles:** 16,0 MiB de VRAM por textura 2k de 8 bits, ou seja,
  2048² × 4 bytes, sem mipmap. Uma 2k em float custa 4× isso. Cada milhão de
  triângulos custa 179 MiB (com HIP-RT). A base, com kernels, filme de
  1080 × 1920 e buffers do OIDN, é de 2,6 GiB.
- **EEVEE:** 48 MiB por material extra com textura 2k (textura, mipmaps e o
  shader do material) e 113 MiB por milhão de triângulos. A base é de
  1,35 GiB.
- **RAM, nos dois motores:** cerca de 34 MiB por textura 2k (a cópia do
  Blender mais a do motor) e de 180 a 240 MiB por milhão de triângulos.

**Modelo para o validador.** Conte as texturas em «equivalentes 2k»: pixels ÷
2048², vezes 4 se a textura for float (EXR, PNG de 16 bits, HDRI). A sala de
teste soma 38 equivalentes e 0,13 M de triângulos. Fórmulas:

- Cycles: VRAM ≈ 2.622 + 16·T + 179·M MiB. Para a sala de teste, isso dá
  3.253 MiB, contra 3.189 medidos (erro de 2%).
- EEVEE: VRAM ≈ 1.381 + 48·T + 113·M MiB. Esta conta superestima: para a sala
  de teste, prevê 3.200 MiB contra 2.152 medidos.

**Proposta de limites** (proposta, para o usuário aprovar):

- Placa de 8.048 MiB, com limite de uso de 85% (proposta da escolha 3):
  6.841 MiB.
- Reserva para o resto da máquina: 1.250 MiB (máximo medido).
- Sobram 5.590 MiB para o Blender.

| Regra no validador | Valor | No limite: VRAM prevista |
|---|---|---|
| Texturas por cena | **erro acima de 64 equivalentes 2k**, aviso acima de 48 | Cycles 4,3 GiB · EEVEE 4,8 GiB |
| Triângulos por cena | **erro acima de 4 M**, aviso acima de 3 M | (já somado acima) |
| Margem que sobra | — | ≥ 680 MiB nos dois motores (pico + reserva ≤ 76% da placa) |

- Com os dois limites, o EEVEE, que é o mais pesado na conta, chega a cerca de
  4.905 MiB. Somando a reserva, dá 6.155 MiB, ou 76% da placa.
- A RAM no limite fica em cerca de 3,4 GiB por processo. Cabe nos 15 GiB,
  junto com um build do anúncio.
- **Dica para os kits:** use normal e rugosidade em JPG/PNG de 8 bits, e não
  em EXR. Cada EXR 2k conta 4 equivalentes. Só os 5 mapas float da sala de
  teste somam 20 dos 38.

## Números para o agendador (F1.5) e o validador (F1)

Valores medidos nesta sala, por processo do Blender. Para declarar, arredonde
para cima.

| Trabalho | s/quadro (regime) | Custo fixo por sessão | Pico de RAM (working set) | Pico de VRAM (RX) | Usa GPU |
|---|---|---|---|---|---|
| Workbench 540 (N1, N2) | 0,041 | ~2,1 s | 1,05 GiB | 0,3 GiB | sim |
| EEVEE 540 (N3, N6) | 0,30 | ~2,5 s | 1,6 GiB | 2,2 GiB | sim |
| EEVEE 1080 | 0,69 | ~2,7 s | 1,6 GiB | 2,3 GiB | sim |
| Cycles GPU 1080, 64 amostras (N4, N5, N7) | 6,1 | ~3,5 s | 1,6 GiB | 3,2 GiB (+0,14 na integrada sem `HIP_VISIBLE_DEVICES=0`) | sim |
| Cycles GPU 1080, 128 amostras | 12,0 | ~3,9 s | 1,6 GiB | 3,2 GiB | sim |
| Cycles CPU 1080, 64 amostras | 60,4 | ~2,5 s | 2,9 GiB | — | não (ocupa as 12 threads) |
| Cena no limite do validador | — | — | ~3,4 GiB | Cycles 4,3 · EEVEE 4,8 GiB | — |

- Abrir o Blender: 0,5–0,6 s. Com a sala montada, o 1º quadro e o fechamento,
  2,1 a 3,9 s por sessão (cache quente). Com o cache frio, depois de instalar ou atualizar o driver:
  +5,5 s no EEVEE (Vulkan) e +1,6 s no Cycles.
- O Blender usa cerca de 1,2 núcleo durante o render na GPU. Uma vaga de CPU
  basta.
- A VRAM do resto da máquina (Windows, navegador) fica entre 0,9 e 1,25 GiB.

## Recomendação: decisão de renderizador

**A decisão está confirmada, com quatro ajustes.**

1. **EEVEE no rascunho e nas prévias de aparência** (N3, N6), e Workbench no
   N1 e no N2. O EEVEE roda no `-b`, é 9× mais rápido que o Cycles por quadro
   e cabe com folga na memória. A luz rebatida, porém, sai bem mais escura
   (seção 9). Por isso o N3 não aprova luz.
2. **Cycles na GPU para o quadro de prova, o trecho final e a entrega** (N4,
   N5, N7). A RX renderiza pelo HIP sem cair para a CPU, com HIP-RT e OIDN na
   GPU, e cabe com folga: 3,2 de 8 GiB nesta sala. Com 64 amostras fixas, não
   há ruído nem cintilação visível, a cerca de 6,1 s por quadro: ~25 min por
   take de 8 s e ~2 h por peça de 40 s toda em 3D. É render de fila, longo e
   em pedaços por take, como o plano prevê. Não serve para uma volta
   interativa. **Não há motivo de memória nem de tempo para trocar a entrega
   para o EEVEE.** Trocar seria escolha de prazo, e cabe ao usuário.
3. **Ajustes ao plano:**
   - fixar o backend **Vulkan** com `--gpu-device <id da RX>
     --gpu-device-no-fallback`, com o id lido pelo nome a cada execução;
   - no Cycles, marcar só a RX pelo nome e rodar com `HIP_VISIBLE_DEVICES=0`;
   - perfil da entrega: 64 amostras fixas, semente fixa, OIDN na GPU com
     albedo e normal, HIP-RT ligado, rebatimentos padrão e dados persistentes
     dentro do take;
   - **trocar o aceite de determinismo por hash por uma comparação com
     tolerância** (seção 5);
   - o catálogo registra a escala de cada asset (seção da sala de teste).
4. **Pendente:** a comparação com um recorte RVM real (seção 7), o
   determinismo depois de reiniciar a máquina (seção 5) e o `-b` em Windows
   sem tela (seção 8).

## Limitações

- **Uma sala só.** A sala de teste tem 0,13 M de triângulos e 38 equivalentes
  2k. Salas com vidro, volume, muita luz de área ou cabelo de cartão podem
  custar mais por amostra. O N4 e o N5 de cada take continuam obrigatórios.
- **A VRAM vem de um amostrador de 1 s por leitura.** Em execuções de poucos
  segundos, ele pode perder o pico ou pegar um momento anterior a ele. Os
  números da tabela vêm de execuções com vários quadros. A variação entre
  execuções iguais chegou a cerca de 170 MiB no EEVEE.
- **A carga das texturas extras é sintética** (`UV_GRID` e `COLOR_GRID`
  geradas). O custo de 48 MiB por material no EEVEE junta a textura e o
  shader. Por isso o modelo do EEVEE é conservador.
- **O frio só foi medido uma vez** (a primeira execução depois de instalar).
  O cache do driver AMD também conta, e não foi isolado.
- **Silhueta sintética** no lugar de um recorte real (seção 7).
- Durante parte das medições, outros agentes rodavam testes de CPU. As
  execuções curtas afetadas foram repetidas. As longas de GPU
  (escada de amostras, cintilação) ficaram com 3 a 8% de carga externa, o que
  não muda o tempo de um quadro limitado pela GPU.
