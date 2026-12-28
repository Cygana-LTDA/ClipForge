# Elementos de mídia, texto e composição (F5)

Conteúdo:

- [Assets: imagem e vídeo do projeto](#assets-imagem-e-vídeo-do-projeto)
- [Mídia](#mídia)
- [Texto e composição](#texto-e-composição)
- [Imagens e vídeo de exemplo](#imagens-e-vídeo-de-exemplo)

Elementos de camada (`kind: "layers"`) da F5, em `animation/src/elements/`. Os
quadros de cada elemento são relativos ao início da **camada**. Os templates
`keyword-pill.scene`, `curiosity.scene` e `story.*` usam as mesmas peças.

## Assets: imagem e vídeo do projeto

Prop do tipo `asset` é o **ID de um asset do projeto**, nunca um caminho ou URL.
Importe o arquivo antes (`POST /api/animation/projects/{id}/assets?fileName=…`
com o arquivo cru no corpo; veja [`api.md`](api.md)) ou pelo campo do Studio, e
use o `assetId` devolvido. A validação confere nos dois validadores (C# e TS)
que o asset existe no projeto e que o tipo (`image`, `video`, `audio` ou `lottie`) é o
aceito pela prop (`props.asset.not_found`, `props.asset.kind_not_allowed`); para
validar sem gravar com os assets, use `/validate?projectId=…`. O renderer recebe
o arquivo e o SHA-256 em `assets[]` da entrada (só os assets usados) e só deixa
a página ler `file://` de `allowedRoots`.

**Vídeo nunca é decodificado no Chromium.** Antes de abrir qualquer navegador, o
renderer extrai com o FFmpeg (`animation/render/lib/video-frames.mjs`) **só os
quadros que a composição mostra**, em JPEGs de 30 fps numerados pelo índice
absoluto do vídeo (`f-<i>.jpg` = o vídeo em `i / 30` s), e entrega ao runtime
`assets[id].frames` (`urlPattern` com `%06d`, `count`, `fps`). O elemento mostra
só o JPEG do quadro atual: `round(startSeconds × 30) + quadro da camada`
(`loop` dá a volta; sem `loop` segura o último). Vídeo longo funciona em qualquer
ponto: `startSeconds` escolhe o trecho. O áudio do vídeo não entra no mix.

Regra dos intervalos (a mesma no Core em C# e no renderer; fixtures em
`animation/fixtures/video-frames/`):

- `media.video` usa `[round(startSeconds × 30), + L)`, com `L` = quadros da
  camada dentro da cena. Nos templates, todo objeto com `asset` de vídeo (o
  `broll`) toca do quadro 0 da cena em velocidade real, pela cena inteira;
  template novo que tocar vídeo de outro jeito precisa mudar a regra nos dois
  lados.
- Se o vídeo acaba antes do intervalo, `count` vira o total exato de quadros e o
  renderer extrai também os quadros da volta (`loop`) ou o último (sem `loop`).
- No máximo **10 800 quadros de vídeo** por render (72 000 na horizontal): acima disso,
  `render.video_frames_limit` (API: 422 `animation.video_frames_limit`, já ao
  pedir o render). Encurte as camadas de vídeo ou use menos vídeos ao mesmo
  tempo.
- Um quadro ou trecho visto sozinho depois do fim do vídeo procura o fim para trás, até o começo da camada, e mostra
  o mesmo que a peça inteira.
- `startSeconds` depois do fim do vídeo (sem nenhum outro intervalo que revele
  o fim) é `render.video_start_after_end` (API: 422
  `animation.video_start_after_end`). Confira a duração em `video` do asset.
- FFmpeg que falha continua `render.asset_missing`.

No **Player do Studio**, a API extrai os mesmos quadros, com a mesma regra e os
mesmos argumentos do FFmpeg, num cache por asset
(`POST …/projects/{id}/player-assets`); sem `frames` no boot o elemento falha
com `runtime.render_failed`, nunca desenha vazio.

## Mídia

| Elemento | Props principais | Comportamento |
|---|---|---|
| `media.image` | `asset` (imagem), `x`, `y`, `width`, `height` (tela cheia por padrão), `fit` (`cover`/`contain`), `focusX`/`focusY` (%), `dim` (0–90, escurece), `background` (atrás de `contain`; na v2, sem valor não pinta nada), `fadeFrames` | Imagem numa caixa recortada. |
| `media.ken-burns` | as de `media.image` (sem `fadeFrames`) + `zoomFrom` (1), `zoomTo` (1,18), `fromX`/`fromY`/`toX`/`toY` (foco %, 50), `easing` (`linear`, `ease-in-out`, `ease-out`) | Zoom e pan do primeiro ao último quadro da camada, função pura do quadro. O foco é limitado para a caixa nunca mostrar o fundo. A v2 desliza também com `zoomFrom` e `zoomTo` em 1, quando a imagem é maior que a caixa. |
| `media.video` | `asset` (vídeo), `startSeconds`, `loop` (`true`), caixa, `fit`, `focusX`/`focusY`, `dim`, `background` | Quadros extraídos pelo FFmpeg, em velocidade real, sem áudio. |
| `media.lottie` | `asset` (Lottie), caixa, `fit` (`contain`), `speed`, `startSeconds`, `loop` (`false`) | Animação Lottie sem fundo: [`elements-lottie.md`](elements-lottie.md). |

**PNG recortado** (com transparência): use a v2 de `media.image` ou `media.ken-burns`, sem `background`. A v1 pinta a cor de
fundo atrás da imagem inteira. Exemplo: `animation/examples/media-cutout-demo.json`.

**Na tela deitada**, `fit` ganha dois valores, que a vertical recusa. O padrão continua `cover`, que numa foto em pé mostra só
uma faixa. O lint avisa quando menos da metade da altura aparece (`lint.picture.cropped`); escolher outro `focusY` o cala.

- `whole` (`media.image`, `media.ken-burns`, `media.video`): a imagem inteira sobre ela mesma ampliada e desfocada, sem
  barras. `focusX` a encosta num lado e libera o outro para o texto.
- `travel` (só `media.ken-burns`): percorre a foto em pé na largura da caixa, de `fromY` a `toY` (0 é o topo, 100 a base). Para
  vê-la toda, use de 0 a 100, `zoomTo: 1` e uma cena longa. Foto pequena fica mole: ela é ampliada até a largura da caixa.

## Texto e composição

| Elemento | Props principais | Comportamento |
|---|---|---|
| `text.title-band` v2 | `text` (até 48, 2 linhas, caixa alta), `y` (230 ≈ 12%), `height` (190), `background` (`#000000`), `opacity` (%), `textColor` (**obrigatória**; a v1 usa `#FFD60A`), `enterFrames` (8; 0 = presente no quadro 0) | Faixa escura no topo; desce e aparece na entrada. A caixa do texto tem 760 px (margens simétricas de 160). |
| `label.speed-badge` v3 | `text` (`2×`), `x` (740), `y` (520), `size` (64), `background` (sem valor, o destaque da superfície), `textColor` (sem valor, branco ou preto pelo contraste), `pop` | Selo com três chevrons que pulsam a cada 18 quadros; entra em mola. |
| `ui.cta-end-card` v3 | `word` (até 16), `prefix` (`Comenta`), `x`, `y` (1150), `size` (72), `background` (como no selo), `textColor` (como no selo) | Card "COMENTA X" com a mãozinha apontando para baixo. **A mão é um SVG próprio**: nenhum emoji, porque a fonte de emoji vem do sistema e muda por máquina. Entra em mola; a mão balança. |
| `label.handle-watermark` | `handle` (com o `@`), `x`, `y` (1500), `align`, `size` (30), `opacity` (65), `color` | Marca d'água fixa, papel `decorative` do lint. |
| `diagram.arrow` | `x1`, `y1` (cauda), `x2`, `y2` (ponta), `color` (`#FF2E2E`), `thickness` (16), `drawFrames` (10) | Seta reta grossa que se desenha da cauda e faz a ponta "pipocar". É a seta reta de anotação; a seta curva da lousa dev é outro elemento (`diagram.curved-arrow`). |

A v1 dos três primeiros nasce em amarelo `#FFD60A` com preto e continua para os documentos que já a usam. Numa peça nova,
essa cor é uma escolha escrita no documento, nunca o que sobra quando ninguém escolhe.

Regras que valem para todos: sem relógio, sem aleatoriedade, sem CSS livre. **Não use
`text-shadow` em texto translúcido nem `opacity` de grupo sobre texto com sombra**:
no headless-shell isso desenhou antialiasing diferente conforme a ordem dos
seeks e quebrou o determinismo. O título do `keyword-pill.scene` escurece
com cores opacas (em direção ao preto) e perde a sombra ao escurecer; a legenda
com sombra translúcida do F4, na mesma página que texto translúcido, também
desenhou diferente (±1 nível) conforme a ordem dos seeks.

## Imagens e vídeo de exemplo

`animation/examples/assets/` traz imagens **PLACEHOLDER** (gradiente com padrão de
teste e o texto PLACEHOLDER, geradas com o FFmpeg por `make-placeholders.mjs`),
dois Lotties escritos à mão e
`assets.json` com os IDs `f5a00000-…-0001` a `…-0006` usados pelos exemplos. Não
é imagem licenciada. O vídeo placeholder não é versionado (`*.mp4` é ignorado):
`node examples/assets/make-placeholders.mjs --video <pasta>` o gera. Para criar ou
refazer uma imagem, dê o nome do arquivo: sem nome, o programa regrava todas, e outra
versão do FFmpeg muda os bytes e os quadros dourados.
O B-roll real vem do acervo do projeto (assets importados com licença).
