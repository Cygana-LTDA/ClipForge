# Template "Lousa dev" (`dev-board.scene` v3)

Conteúdo:

- [O quadro](#o-quadro)
- [Props](#props)
- [Passos](#passos)
- [Lápis](#lápis)
- [Passo a passo](#passo-a-passo)
- [Exemplo e quadros dourados](#exemplo-e-quadros-dourados)

Terceira peça do motor (`docs/index.html#animacao-catalogo`, template 3; referências
kodekloud). Uma lousa preta manuscrita em que um diagrama se constrói por
traço, numa tomada longa (2 a 3 minutos, sem cortes), a partir de uma lista de
passos com tempo. Código em `animation/src/templates/dev-board/`; os elementos
estão em [`elements-diagram.md`](elements-diagram.md) (fontes Caveat e
JetBrains Mono incluídas). A v2 é a v1 com a legenda da `text.caption` v5; a v3
é a v2 com a base do ícone `laptop` fechada (`diagram.icon-draw` v2); a v4 é a v3 com a legenda da `text.caption` v7.

## O quadro

| Zona | Posição | O que fica |
|---|---|---|
| Rótulo | centro em y 269 (14%) | texto laranja pequeno em Caveat, papel `secondary` no lint (fica fora do aviso de área conservadora; a margem de topo é 200 desde 15/12/2026) |
| Título | centro em y 384 (20%; faixa de 17 a 23%) | Caveat, digitado palavra por palavra, com sublinhado tracejado laranja |
| Canvas | y 480 a 1536 (25–80%), x 70 a 950 | os passos; 880 × 1056 px |
| Legenda | altura padrão do modo (~64%) | opcional, sobre o canvas |

Fundo `bg`. Margens: o canvas respeita a margem mínima direita (130 px) e a
esquerda (48); texto crítico abaixo de y 1380 recebe o aviso da área
conservadora (não é erro). Texto abaixo de 24 px o lint bloqueia, e texto
crítico abaixo de 32 px avisa (`lint.text.small`): os padrões são 34–44.

## Props

| Prop | Tipo | Padrão | Uso |
|---|---|---|---|
| `label` | texto até 32 | — | Rótulo laranja do topo. |
| `labelSize`, `labelColor` | inteiro 24–72, cor | 38, `#FF8A1F` | |
| `title` | texto até 90, 2 linhas | — | Título digitado. Prefira uma linha (o bloco de 17–23% comporta uma). |
| `titleSize`, `titleColor` | inteiro 40–120, cor | 84, `fg` | |
| `titleFrom` | inteiro | 0 | Quadro da primeira palavra. Mantenha 0: o quadro 0 precisa mostrar o rótulo e a primeira palavra (aviso `lint.hook.empty_first_frame`). |
| `titleFramesPerWord` | inteiro 1–60 | 7 | |
| `titleUnderline` | booleano | `true` | Sublinhado tracejado, desenhado quando a última palavra aparece. |
| `steps` | lista de 1 a 40 | — | Os passos do canvas, em ordem de aparição. |
| `pen` | booleano | `false` | Lápis em arte de linha na ponta do traço em desenho (decorativo; veja "Lápis"). |
| `caption` | objeto | `{}` | `mode` (`none` padrão, `punch`, `pill`, `minimal`) e os campos de [`captions.md`](captions.md). `progressive` não entra: ele fica no topo, em cima do título. |
| `background` | cor | `bg` | |

## Passos

Cada passo tem `kind` (o que desenhar), um tempo e a prop de mesmo nome:

| `kind` | Lê a prop | O que desenha | Elemento |
|---|---|---|---|
| `icon` | `icon` | ícone por traço com rótulo | `diagram.icon-draw` |
| `line` | `line` | polilinha, com seta | `diagram.line-draw` |
| `arrow` | `arrow` | seta curva com selo contador | `diagram.curved-arrow` |
| `table` | `table` | tabela por traço, células aparecendo | `diagram.table-draw` |
| `tree` | `tree` | árvore | `diagram.tree` |
| `flowchart` | `flowchart` | fluxograma | `diagram.flowchart` |
| `bits` | `bits` | quadrados de bits com destaques | `diagram.bit-boxes` |
| `terminal` | `terminal` | janela de terminal | `ui.terminal` |
| `menu` | `menu` | menu com cursor clicando | `ui.menu-cursor` |
| `text` | `text` | texto digitado | `text.typewriter` |
| `circle`, `underline`, `scribble` | `annotation` (opcional) | anotação à mão na caixa `x`, `y`, `width`, `height` | `diagram.hand-annotation` |

As props de cada payload são as do elemento, **menos o posicionamento**:
o passo põe `x`, `y`, `width`, `height` no próprio nível.

### Coordenadas

`x` e `y` (padrão 0) são relativas ao **canvas**: (0, 0) é o canto superior
esquerdo, 880 × 1056. Assim um passo não começa fora da área segura. `width`
vale para `table`, `tree`, `flowchart`, `bits`, `terminal`, `menu` e `text`
(padrão: do `x` até a borda direita do canvas; o menu tem 520) e, junto com
`height`, é obrigatória em `circle`, `underline` e `scribble` (a caixa do
alvo). Em `icon` o canto superior esquerdo é (`x`, `y`) e o tamanho é
`icon.size`. Em `line`, `arrow` (`points`, `x1`…`y2`) as coordenadas também são
do canvas, sem `x`/`y` do passo.

### Tempo

- **Por quadro**: `from` (quadro da cena em que o passo começa).
- **Por palavra da narração**: `wordStart` (índice da palavra: o passo começa
  quando ela começa). O tempo vem das palavras da composição (a transcrição é a
  autoridade temporal): nunca escreva segundos.
- Use `from` **ou** `wordStart`.
- A animação do passo corre na sua velocidade natural (um ícone leva
  `drawFrames`, um terminal leva o tempo de digitar, uma tabela, o grid mais as
  células…). Para esticar ou comprimir: `frames` (duração em quadros) ou
  `wordEnd` (com `wordStart`: o passo termina quando essa palavra termina). Não
  combine `wordEnd` com `frames`.
- **Sair**: `until` (quadro) ou `untilWord` (índice de palavra: some quando ela
  começa). O passo desaparece em 8 quadros. É assim que uma tomada longa libera
  o canvas: o diagrama vai se construindo, e quando está cheio, o que já foi
  explicado some e o próximo bloco começa.

Contradições (nem `from` nem `wordStart`, os dois, `wordEnd` sem `wordStart`,
`until` antes do início, palavra inexistente, passo sem o payload do seu `kind`,
`circle` sem `width`/`height`) **falham o render** com
`runtime.render_failed: dev-board: passo N ("kind"): …` (o schema de props não
compara campos). Sem narração na composição, um passo por palavra não tem como
resolver e falha do mesmo jeito: para prévia sem narração, use `from`.

### Exemplo de passos

```json
{ "kind": "icon", "from": 20, "until": 420, "x": 10, "y": 0,
  "icon": { "name": "user", "size": 190, "label": "Navegador" } },
{ "kind": "arrow", "from": 50, "until": 420,
  "arrow": { "x1": 235, "y1": 80, "x2": 585, "y2": 80, "bend": -110, "counter": "1" } },
{ "kind": "icon", "wordStart": 7, "wordEnd": 9, "until": 420, "x": 600, "y": 0,
  "icon": { "name": "server", "size": 190, "label": "Servidor" } },
{ "kind": "table", "wordStart": 10, "until": 420, "x": 0, "y": 300,
  "table": { "columns": ["Método", "Rota", "Status"], "rowHeight": 70,
             "rows": [{ "cells": ["GET", "/users", "200"] }] } },
{ "kind": "circle", "from": 340, "until": 420, "x": 455, "y": 700, "width": 324, "height": 72,
  "annotation": { "padding": 6 } }
```

## Lápis

`pen: true` desenha um lápis (arte de linha) na ponta do traço do passo que
começou por último, parado 6 quadros e some em 6. Terminal, menu e texto não
têm traço e não pegam o lápis. O lint mede o contraste **atrás** de cada texto
no quadro renderizado, e um lápis que cruza um texto curto (um número de dois
dígitos, um selo) pode gerar `lint.contrast.low`, que bloqueia a entrega. O
lápis é vazado para ficar abaixo da tolerância do lint (10% dos pixels de
fundo), mas **confira**: se acusar, afaste os passos, mude a semente de uma
anotação ou deixe `pen: false`.

Antes de renderizar, a checagem estática `template.dev_board.pen_over_text`
(aviso) refaz o plano dos passos e a posição do lápis quadro a quadro e avisa
quando o lápis toca a área de **outro** passo com texto (`text`, `terminal`,
`menu`, `table` ou `bits`) que já está na tela. O `path` aponta o passo cujo
traço leva o lápis; a mensagem diz o passo de texto e o quadro da cena. Ela sai
no Studio (junto da validação) e no lint (`POST …/lint`, mesmo `lint.json`),
nunca bloqueia, e a área de um texto digitado é estimada pelo número de
caracteres. Anotações (`circle`, `underline`, `scribble`, de
`diagram.hand-annotation`) **não** avisam: elas existem para marcar um texto,
então o lápis sobre ele é o objetivo (decisão do usuário de 15/12/2026). O aviso
fica para o lápis escrevendo ou desenhando outro passo (`line`, `arrow`, `icon`,
`table`, `tree`…) por cima de um texto. O exemplo `dev-board-demo.json` (círculos
na tabela e nos bits) dá 0 avisos `pen_over_text`. O contraste continua medido
no lint renderizado: confira se a anotação não derruba o contraste do texto.

## Passo a passo

1. Narração pronta (Skill `clipforge-narration-producer`), com a transcrição do
   próprio WAV. Leia as palavras da transcrição (índice, texto, início, fim).
2. Escreva uma cena `dev-board.scene` por tomada, com `durationFrames` (ou
   `wordStart`/`wordEnd` da cena), `label`, `title` e os `steps`. A regra de
   duração é `range` de 30 a 5400 quadros (3 minutos).
3. Ordene os passos pela fala: `wordStart` onde o passo ilustra uma frase,
   `from` onde é só ritmo. Dê `until`/`untilWord` ao que precisa sair.
4. Confira o canvas em PNGs de quadro (folha de contato, ou os quadros dourados
   se for o exemplo); olhe se os elementos se sobrepõem e se o fluxograma tem
   espaço para a raia da direita.
5. Valide, salve, rode o lint de layout e só então renderize a entrega.

Os avisos que costumam aparecer e estão certos: `lint.static_segment` quando
nenhum passo se mexe por mais de 3 s numa tomada longa (encurte os `until` ou
acrescente um passo), e `lint.safe_area.conservative` para texto crítico
abaixo de y 1380.

## Exemplo e quadros dourados

`animation/examples/dev-board-demo.json` (v2, 1000 quadros) usa a narração das
fixtures (19 palavras, 9 s: dois passos por palavra, o resto por quadro): ícones
e setas numeradas, tabela com bits e um círculo, árvore, fluxograma com decisão
e raia, terminal e menu. Valida contra `animation/fixtures/context/default.context.json`
com o manifesto real, sem avisos de validação.

```powershell
Push-Location animation
node tests/golden/run.ts --suite dev-board --out C:\caminho\pngs   # PNGs para olhar
node tests/golden/run.ts --suite dev-board                         # determinismo + hashes
node tests/golden/run.ts --suite dev-board --update                # regrava os hashes deste ambiente
node --test tests/dev-board.test.ts                                # lógica pura e renders estáticos
Pop-Location
```

Para usar uma narração real, troque `audio.narration` pelos IDs e pelo hash da
revisão do projeto e reescreva `wordStart`/`wordEnd`/`untilWord` e os
`keywords` com os índices da transcrição dela. O resto não muda.
