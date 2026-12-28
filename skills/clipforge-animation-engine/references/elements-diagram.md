# Elementos de diagrama, máquina de escrever, terminal e menu (F5, "Lousa dev")

Conteúdo:

- [Na tela deitada](#na-tela-deitada)
- [Fontes locais: Caveat e JetBrains Mono](#fontes-locais-caveat-e-jetbrains-mono)
- [Como o traço é desenhado (vale para todos os `diagram.*`)](#como-o-traço-é-desenhado-vale-para-todos-os-diagram)
- [`diagram.line-draw` v1](#diagramline-draw-v1)
- [`diagram.icon-draw` v2](#diagramicon-draw-v2)
- [`diagram.curved-arrow` v2](#diagramcurved-arrow-v2)
- [`diagram.tree` v2](#diagramtree-v2)
- [`diagram.flowchart` v1](#diagramflowchart-v1)
- [`diagram.table-draw` v1](#diagramtable-draw-v1)
- [`diagram.bit-boxes` v1](#diagrambit-boxes-v1)
- [`diagram.hand-annotation` v1](#diagramhand-annotation-v1)
- [`diagram.pen-cursor` v1](#diagrampen-cursor-v1)
- [`diagram.follow-arrow` v1](#diagramfollow-arrow-v1)
- [`text.typewriter` v1](#texttypewriter-v1)
- [`ui.terminal`](#uiterminal)
- [`ui.menu-cursor`](#uimenu-cursor)
- [Testes e quadros dourados](#testes-e-quadros-dourados)

Os elementos que montam o template [`dev-board.scene`](template-dev-board.md)
(`docs/index.html#animacao-catalogo`, template 3). Todos valem também como
camadas de uma cena `layers` (cada um é `range` de 1 a 5400 quadros) e ficam
em `animation/src/elements/diagram/`, `elements/text/typewriter/`,
`elements/ui/terminal/` e `elements/ui/menu-cursor/`. Coordenadas e tamanhos em
px de 1080 × 1920 quando o elemento é usado sozinho; dentro do template, os
passos usam coordenadas do canvas (veja o template).

## Na tela deitada

Todos os `diagram.*` aceitam 1920 × 1080. Os que têm padrão ocupam de x 96 a 1824 e deixam livre a faixa da legenda; os de
pontos aceitam a tela inteira. Exemplo: `animation/examples/horizontal-diagram-demo.json`.

- `flowchart`: da esquerda para a direita. `col` é a faixa (0 em cima, 1 no meio, 2 embaixo) e `rowPitch` (190), a distância
  entre faixas. Nós seguidos na lista, em faixas diferentes e sem ligação entre si dividem o mesmo passo: ponha os ramos de
  uma decisão um depois do outro e escreva as `edges`. Cabem 5 passos em 1728 px; com mais, o fluxo continua embaixo. Seta que
  volta contorna por baixo ou por cima. Rótulo do nó até 22 caracteres, em até duas linhas.
- `tree`: em pé enquanto cada folha tiver 230 px (7 em 1728 px) e até 4 níveis; senão deita, com os níveis da esquerda para a
  direita. Deitada, com os padrões, entra na faixa da legenda acima de 9 folhas. Níveis demais para a largura falham o render.
- `table-draw`: até 6 colunas, com largura pelo texto mais longo de cada uma. Seis linhas e o cabeçalho ficam acima da legenda.
- `bit-boxes`: 16 quadrados de 92 px por fileira.

## Fontes locais: Caveat e JetBrains Mono

O usuário autorizou o download em 14/12/2026, só destes arquivos e das fontes
oficiais abaixo. Nada é baixado em execução: os arquivos estão no repositório,
com a licença ao lado, e a marca Pixel os declara como tokens extras
(`hand` e `mono`), depois de `display` e `body` (a API usa a primeira fonte da
marca nos rótulos da folha de contato; ela tem de continuar sendo a Exo 2).

| Token | Fonte | Versão | Arquivo no repositório | SHA-256 do arquivo |
|---|---|---|---|---|
| `hand` | Caveat (manuscrita), eixo de peso 400–700 | 2.000 | `animation/fonts/caveat/Caveat-VF.ttf` | `0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988` |
| `mono` | JetBrains Mono, eixo de peso 100–800 | 2.304 | `animation/fonts/jetbrains-mono/JetBrainsMono-VF.ttf` | `662a196d58f1183bf2d77428b6d5283fe3f45161ab021bea4036bc98e5cac016` |

- **Caveat**: `google/fonts`, pasta `ofl/caveat/`, arquivo `Caveat[wght].ttf`
  (<https://raw.githubusercontent.com/google/fonts/main/ofl/caveat/Caveat%5Bwght%5D.ttf>)
  e `OFL.txt` (SHA-256 `1f9d81d094273d82f3898a1ee8b598a717d050ecbf5ff7bede105b704880157b`).
  O blob Git do TTF (`f84acf2c…`) conferiu com o da API do GitHub. Copyright
  2014 The Caveat Project Authors. Salvo como `Caveat-VF.ttf` (sem colchetes,
  que atrapalham globs e URLs).
- **JetBrains Mono**: release oficial `JetBrains/JetBrainsMono` v2.304
  (<https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip>,
  SHA-256 do zip `6f6376c6ed2960ea8a963cd7387ec9d76e3f629125bc33d1fdcd7eb7012f7bbf`).
  Do zip só entraram `fonts/variable/JetBrainsMono[wght].ttf` (salvo como
  `JetBrainsMono-VF.ttf`) e `OFL.txt` (SHA-256
  `30f0c136e3c88e422d0791acd97238870f9054a9729bc34cf2ff0d4ed8cac4ad`).
  Copyright 2020 The JetBrains Mono Project Authors.
- Licença das duas: SIL Open Font License 1.1 (`OFL.txt` ao lado do arquivo).
- Os dois arquivos foram conferidos como TrueType variável de verdade (tabelas
  `name` e `fvar` lidas) antes de entrar. `npm run build:manifest` confere o
  SHA-256 de cada fonte da marca; o Studio empacota `animation/fonts/*/*`
  (além de `skills/*/brands/*/fonts`) e o renderer carrega os quatro tokens
  pelo `FontFace`, sem família de reserva.
- Chips em JetBrains Mono (aprovado pelo usuário em 14/12/2026): `label.chip`
  v2 e `tech-stage.scene` v2 usam o token `mono` (espaçamento 0,04 em); as v1
  continuam com a Exo 2 espaçada (0,16 em) e os mesmos quadros. Os templates da
  F5 (`curiosity.scene`, `story.myth-truth`, `story.rapid-facts`) já nascem com
  o chip mono.

Nos elementos, `font` aceita `hand`, `mono`, `display` e `body`.

## Como o traço é desenhado (vale para todos os `diagram.*`)

Todo traço é uma **polilinha**: curvas, elipses e cantos arredondados são
amostrados em pontos uma vez, e o progresso do desenho é um corte da polilinha
num comprimento (`diagram/path.ts`, `draw.ts`). Por isso:

- o progresso é uma função pura do quadro, em qualquer ordem de seek, e a
  ponta do lápis (`head`) sai da mesma conta;
- tracejado e pontilhado funcionam com o desenho em andamento (os traços do
  padrão ficam onde estavam); `stroke-dashoffset` não conseguiria;
- nada usa `transform` em SVG (o Chromium rasterizava um SVG transformado de
  forma diferente conforme o quadro anterior). O lápis e o cursor são
  polígonos já rotacionados e escalados por trigonometria;
- todo SVG de camada termina com um retângulo invisível chaveado pelo quadro
  absoluto (`StrokeLayer`/`FullFrameGuard`): o Chromium refaz o raster do
  quadro inteiro, e o pixel do quadro N não depende do quadro desenhado antes
  dele. O template põe um `FullFrameGuard` próprio para quadros que só mudam
  HTML.
- espessuras valem 3 px ou mais (`lint.stroke.too_thin` bloqueia abaixo); as
  props `strokeWidth` têm `min: 3`.

Props compartilhadas: `strokeWidth` (padrão 4–6), `drawFrames` (0 mostra o
traço pronto), `hand` (tremido de mão levantada, igual para a mesma `seed`),
`style` (`solid`, `dashed`, `dotted`), `arrow` (`none`, `end`, `both`; a ponta
de seta anda com a ponta do traço). A cor de destaque padrão é o laranja
`#FF8A1F` (o mesmo de `data.orange`); texto e traços brancos são `fg`.

Erros que um schema de props não consegue dizer (índice de pai fora da lista,
destaque fora dos bits, `selected` fora do menu) **falham o render** com
`runtime.render_failed: <elemento>: <o quê>`, nunca desenham outra coisa. O
validador do documento não os pega; o quadro de conferência (PNG) sim.

## `diagram.line-draw` v1

Polilinha que se desenha do primeiro ao último ponto. Props: `points`
(2–12 `{ x, y }`, obrigatória), `color`, `strokeWidth` (5), `style`, `arrow`,
`hand`, `seed`, `drawFrames` (24). Não existe equivalente: `label.leader-line`
é uma linha-guia reta de rótulo e `data.line-chart` é um gráfico.

**v2:** `strokeWidth` vai de 3 a 60 (padrão 26) e ganha contorno: `outlineWidth` (0 a 20 px de cada lado,
0 é sem contorno) e `outlineColor` (`fg`). É o traço de cabo e de fita: o contorno separa um traço de cor
parecida com a do fundo. Vale também para tracejado e seta. A lousa continua com os campos da v1.

## `diagram.icon-draw` v2

Ícone de traço do próprio motor, desenhado linha a linha (não estava na lista
P2: a lousa precisa de "ícones por traço", e `data.ghost-icon` é um fundo
fraco e sem desenho). `name` (obrigatório): `bug`, `browser`, `cloud`, `code`,
`cpu`, `database`, `file`, `folder`, `gear`, `globe`, `key`, `laptop`, `lock`,
`server`, `user`. `x`, `y` (canto superior esquerdo), `size` (80–700, padrão
240), `label` (até 16, manuscrito, centrado sob o ícone, aparece nos últimos
25% do desenho), `labelSize` (44), `font` (`hand`), `color`, `strokeWidth` (6),
`drawFrames` (36; 0 ou 1 mostra o ícone pronto desde o primeiro quadro). Os ícones são formas originais numa grade 100 × 100; mudar
uma forma muda os quadros de revisões que a usam (versão nova do elemento). A v2 fecha a base do `laptop`, que na v1
saía na diagonal; o resto é igual. Na lousa (`dev-board.scene`) e no `flow.handoff`, quem fecha a base é a v3 de cada um.

## `diagram.curved-arrow` v2

Seta curva (Bezier quadrática). `x1`, `y1`, `x2`, `y2` (obrigatórios),
`bend` (140): o ponto de controle fica `bend` px à **direita de quem segue a
seta** (seta para leste: positivo curva para baixo, negativo para cima; a curva
se afasta da corda `bend / 2`); 0 é reta. `counter` (até 4 caracteres): selo
com número ou sigla no meio da seta (a ordem de uma sequência), em JetBrains
Mono, aparece depois que a ponta passa do meio; `counterColor` (laranja, texto
escuro). Mais `color`, `strokeWidth` (5), `style`, `arrow` (`end`), `hand`,
`seed`, `drawFrames` (30). A v2 acrescenta `easing` (`ease-out`, `linear`, `ease-in-out`), para o traço seguir outro
movimento, e `counterSize` (28 a 120 px); o selo sem `counterColor` sai no destaque da marca.

## `diagram.tree` v2

Árvore de nós (caixa arredondada com rótulo manuscrito), cada nó ligado ao pai
por um conector em cotovelo. `nodes` (2–15 de `{ label, parent? }`): `parent` é
o **índice de um nó anterior** da lista; sem `parent`, é raiz. `x`, `y`,
`treeWidth` (70, 560, 880), `nodeHeight` (76), `levelGap` (90), `maxNodeWidth`
(220), `size` (36), `font`, `color` (conectores e texto), `nodeColor` (laranja),
`strokeWidth` (4), tempos `stagger` (10, quadros entre um nó e o próximo),
`edgeFrames` (8), `nodeFrames` (12). Layout: folhas em fatias iguais da
esquerda para a direita, pai centrado sobre o primeiro e o último filho, uma
linha por profundidade. Ordem: conector, caixa, rótulo (o rótulo só entra
depois da metade da caixa). A v2 acrescenta `cueWords`, uma palavra da narração por nó, na ordem de `nodes`: o nó abre quando
ela é dita, e um filho nunca abre antes do pai. A caixa sem `nodeColor` sai no destaque da marca. Exemplo: `tree-by-words-demo.json`.

## `diagram.flowchart` v1

Fluxograma vertical. `nodes` (2–10 de `{ label, shape, col }`): `shape` é
`start` ou `end` (pílula), `process` (caixa, padrão) ou `decision` (losango);
`col` 0, 1 ou 2 (esquerda, centro, direita; padrão 1) põe o ramo de uma decisão
ao lado. `edges` (1–14 de `{ from, to, label? }`; `label` até 6, em JetBrains
Mono): sem a lista, cada nó liga ao seguinte. Roteamento: ligação para o nó
seguinte desce reta (ou em cotovelo, se a coluna muda); uma decisão sai pelo
**vértice lateral** quando o destino está noutra coluna; ligação que volta ou
pula nós contorna por uma raia à **direita** de todos os nós do trecho e entra
pelo lado direito do destino (deixe espaço: a raia fica 56 px depois do nó mais
à direita, e o canvas acaba em x 950). Props: `x`, `y`, `flowWidth` (70, 540,
880), `rowPitch` (150), `nodeHeight` (84), `size` (34), `nodeColor` (laranja),
`labelColor` (laranja), tempos `nodeFrames` (12) e `edgeFrames` (10). Cada nó
começa `nodeFrames + edgeFrames` depois do anterior, com a seta que chega nele
desenhada logo antes; ligação de raia espera os dois nós existirem.

## `diagram.table-draw` v1

Tabela cujo grid é desenhado por traço (caixa externa, régua do cabeçalho,
réguas das linhas, réguas das colunas, uma depois da outra) e cujas células
entram depois, uma a uma, cabeçalho primeiro. `columns` (1–4, até 12 caracteres),
`rows` (1–8 de `{ cells }`, cada célula até 14; célula que falta fica em
branco e célula a mais não aparece), `x`, `y`, `tableWidth` (70, 600, 880),
`rowHeight` (84), `size` (38), `headerColor` (laranja), `drawFrames` (30),
`cellFrames` (5).

## `diagram.bit-boxes` v1

Fileira de quadrados com um caractere cada (`bits`, até 32: `01001000`, hexa,
letras). `groupSize` (0 não agrupa; 4 separa nibbles, 8 bytes), `boxSize` (84),
`gap` (12), `groupGap` (30), `revealFrames` (3), `font` (`mono`), `labelFont`
(`hand`). As fileiras quebram na largura `areaWidth` (880) e são centradas.
`highlights` (até 6 de `{ from, to, color, label? }`): contorno desenhado em
volta de uma faixa de quadrados (um por fileira que a faixa atravessa), depois
do último quadrado, um depois do outro; o rótulo (até 14) é manuscrito,
`secondary` para o lint (anotação, costuma cair abaixo de y 1240). Faixa fora
dos bits falha o render.

## `diagram.hand-annotation` v1

Círculo, sublinhado ou rabisco à mão em volta de uma caixa-alvo. `kind`
(`circle`, `underline`, `scribble`), `x`, `y`, `width`, `height` (a caixa do
alvo), `padding` (14), `color` (laranja), `strokeWidth` (6), `seed`,
`drawFrames` (22). As imperfeições vêm de `random(seed)`: mesma semente, mesmo
desenho em todo quadro e todo render; o círculo dá 1,1 volta (passa do ponto de
partida), o sublinhado são dois traços, o rabisco é um zigue-zague.

## `diagram.pen-cursor` v1

Lápis (arte de linha: contornos de 3 px, só a grafite é cheia) cuja ponta segue
a ponta de um traço que se desenha ao longo de `points`. `drawFrames` (30),
`size` (120), `angle` (-58: aponta da ponta para a borracha, para cima e para
a direita), `holdFrames` (10, parado depois do traço), `fadeFrames` (8),
`trail` (desenha também o traço; `color`, `strokeWidth`). Para acompanhar outro
elemento, dê os mesmos pontos e o mesmo `drawFrames`. O lápis é **vazado de
propósito**: um lápis cheio sobre um texto derruba o contraste que o lint mede
atrás dele; os contornos finos ficam abaixo da tolerância (10% dos pixels de
fundo). Mesmo assim, um lápis que cruza um texto curto (um número de dois
dígitos) pode acusar `lint.contrast.low`: afaste os passos ou desligue o lápis.

## `text.typewriter` v1

Texto palavra por palavra, sem timers: a quantidade de palavras visíveis é uma
função do quadro (`typewriter.ts`). `text` (até 160, 4 linhas, `\n` quebra),
`x` (âncora do alinhamento), `y` (centro vertical do bloco), `align`
(`left`/`center`/`right`), `maxWidth` (880), `size` (64), `font` (`hand`),
`weight` (600), `color`, `framesPerWord` (6; a primeira palavra aparece no
quadro 0), `caret` (cursor piscando a 2 Hz, âncora de largura zero: nunca
empurra as palavras que faltam), `underline` (sublinhado tracejado desenhado
da esquerda para a direita quando a última palavra aparece; `underlineColor`,
`underlineFrames` 18). O texto inteiro já está diagramado (palavras que faltam
ficam `visibility: hidden`): as linhas não se reorganizam enquanto digita e o
lint mede o texto final.

## `ui.terminal`

Use a v2: na v1 o texto some em fundo claro, e a marca sem `data.green` e `data.red` (Cygana) falha.

Janela de terminal com o semáforo macOS (vermelho, amarelo, verde), título e
linhas digitadas em JetBrains Mono. `lines` (1–12 de `{ text, kind }`, texto
até 44 caracteres): `command` (padrão) é digitado caractere a caractere depois
do prompt verde; `output` e `error` (vermelho) aparecem inteiras. A JetBrains
Mono ocupa 0,6 do tamanho por caractere: em 880 px, 44 caracteres cabem até o
tamanho 30. `title` (até 28), `prompt` (`$`), `fontSize` (30), `charFrames` (1),
`lineGap` (14, pausa antes de um novo comando; output espera 4), `cursor`
(bloco, sólido enquanto digita e piscando parado), `enterFrames` (10). `x`, `y`,
`termWidth` (70, 600, 880). A janela tem o tamanho final desde o primeiro
quadro (não cresce).

## `ui.menu-cursor`

Use a v2: na v1 o texto do menu some em fundo claro.

Menu que entra, com um cursor que anda até um item, passa o mouse nas linhas
que cruza e clica (anel que se abre e some, cursor que afunda), deixando o item
destacado com um visto desenhado. `items` (2–8, até 22), `selected` (1; fora da
lista falha o render), `font` (`body`), `fontSize` (32), `highlight`
(`accent`), `moveStart` (14), `moveFrames` (36), `clickFrames` (12). `x`, `y`,
`menuWidth` (200, 700, 520). O cursor percorre um arco em forma fechada, e o
clique acontece 2 quadros depois da chegada.

## `diagram.follow-arrow` v1

Seta reta grossa que aponta um lugar que se move e, se pedido, vai e volta para chamar a atenção.

```json
{ "x": { "link": "other.x", "of": "<id>", "at": [475, 1010], "from": [-3840, 3840], "to": [-3840, 3840] },
  "y": { "link": "other.y", "of": "<id>", "at": [475, 1010], "from": [-3840, 3840], "to": [-3840, 3840] },
  "side": { "value": 90 }, "gap": 24,
  "away": { "points": [{ "frame": 0, "value": 24, "curve": "speed(0.3,0.7)" }, { "frame": 13, "value": 0 }],
            "repeat": { "mode": "ping-pong", "passes": 5 } } }
```

- `x` e `y` são o lugar apontado. `at` é a **borda** da camada do lado em que a seta fica, não o meio dela.
- `side`, em graus: 0 à direita, 90 embaixo, 180 à esquerda, −90 em cima. A seta aponta sempre para o lugar.
- `gap` é a folga até a ponta, no mínimo 12 px. `away` soma nela e nunca a diminui: a seta não encosta.
- **O vai e volta usa `passes`** (5 ou 6) e para; ímpar, partindo de longe, termina perto do lugar. De 12 a 15 quadros por
  passada. Laço sem fim cansa, e `fit` muda o ritmo com a duração.
- Se o lugar gira com um grupo, ligue `side` ao giro: `{ "link": "other.value", "of": "<grupo>", "prop": "rotation", "from": [-90, 90], "to": [0, 180] }`.
- Está inteira desde o primeiro quadro. A que se desenha é `diagram.arrow` ([`elements-media.md`](elements-media.md)).
- Exemplos: `animation/examples/link-demo.json` e `link-wide-demo.json`.

## Testes e quadros dourados

- Lógica pura: `node --test tests/dev-board.test.ts` (geometria, layouts,
  roteamento, timelines, planejamento de passos, fontes, renders estáticos do
  exemplo em ambas as ordens de seek).
- Pixels: `node tests/golden/run.ts --suite dev-board` (determinismo nas duas
  ordens de seek e hashes de `tests/golden/dev-board.hashes.json`); veja
  [`template-dev-board.md`](template-dev-board.md#exemplo-e-quadros-dourados).
