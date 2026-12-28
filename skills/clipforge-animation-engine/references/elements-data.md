# Elementos de dados, texto, rótulo e textura (F2)

Conteúdo:

- [Dados vêm de `data[]`](#dados-vêm-de-data)
- [`data.line-chart`](#dataline-chart)
- [`data.number-ticker`](#datanumber-ticker)
- [`data.pagination-dots`](#datapagination-dots)
- [`data.ghost-icon`](#dataghost-icon)
- [`text.pill`](#textpill)
- [`text.number-badge`](#textnumber-badge)
- [`label.source-footnote`](#labelsource-footnote)
- [`texture.grain`](#texturegrain)
- [`texture.particles`](#textureparticles)
- [Corte seco (`Cut`)](#corte-seco-cut)
- [Paleta de dados da marca `pixel`](#paleta-de-dados-da-marca-pixel)

Referência dos elementos P1 que entraram na F2 para o DataSound. Todos estão
no manifesto (`npm run build:manifest`) e aceitam também a tela deitada, menos o
`data.line-chart` v1; os padrões dela estão em `formats.horizontal`.
As props abaixo já mostram o default; prop sem default e não obrigatória fica
ausente. Coordenadas e padrões abaixo em px do quadro 1080 × 1920. Contrato de props e de
validação: `docs/index.html#animacao-manifesto`; regras de determinismo:
`docs/index.html#animacao-pacote`; catálogo: `docs/index.html#animacao-catalogo`.

Código em `animation/src/elements/`. Lógica pura (testada em Node, sem React):
`data/format.ts`, `data/line-chart/math.ts`, `data/line-chart/state.ts`,
`data/pagination-dots/layout.ts`, `texture/grain/noise.ts`. Testes em
`animation/tests/data-elements.test.ts` e `animation/tests/data-sound.test.ts`.

## Dados vêm de `data[]`

Props `dataRef` levam o `id` de uma série de `data[]` do documento (pontos
`[x, y]` com x estritamente crescente e `source` obrigatório com `publisher`,
`url` e `accessedAt`). O `<Composition>` do runtime fornece
`composition.data` e o componente lê a série com `useDataSeries(id)` (ou
`useOptionalDataSeries`) de `src/runtime/data.tsx`. Assim o renderer e o
Player do Studio resolvem a série do mesmo jeito; o host não precisa envolver
nada. Série ausente ou hook fora de uma `<Composition>` falham com
`runtime.render_failed`.

## `data.line-chart`

A v3 tem `showGrid`: com `false`, a segunda série da mesma tela não repete a grade por cima da primeira.

Linha desenhada da esquerda para a direita com **tempo linear em x**: no
progresso p, a cabeça está em `x0 + p·(xN − x0)`, qualquer que seja o
espaçamento dos pontos; o valor é a série avaliada ali. A cabeça é um ponto
branco com brilho (gradiente radial, sem filtro de blur). A linha chega à
borda direita `holdFrames` quadros antes do fim da camada.

Eixo Y (`yScale`):

- `fixed` (padrão): uma escala só para a série inteira, como um gráfico
  comum. O topo é o máximo da série e a base é zero quando todos os valores
  são ≥ 0; dado negativo leva a base ao mínimo da série (com linha pontilhada
  no zero). A linha começa na altura real do primeiro valor (valor baixo perto
  da base), a cabeça sobe e desce com o dado e só toca a linha tracejada do
  topo no pico da série. A escala do canto (o máximo) não muda durante a
  camada, então não há tremor de reescala. Sem folga extra: o brilho da cabeça
  no pico passa um pouco acima da linha do topo, sem corte (o SVG cobre o
  quadro inteiro).
- `rescale`: o visual dos vídeos de referência. O topo é o pico visível
  (máximo corrente). Na curva `linear`, a cabeça fica exatamente no topo
  enquanto bate um pico novo; na curva `step`, o topo antecipa 8 quadros
  (média dos próximos), então o salto de um recorde vira uma rampa curta e a
  linha nunca passa do topo. A base segue a mesma regra do `fixed`. No último
  quadro, o domínio é idêntico ao do `fixed`.

A v2 põe eixo, escala e cabeça na tinta da superfície (`elements-brand.md`); em fundo claro a v1 some. Na tela deitada, que
só a v2 aceita, o padrão ocupa a largura inteira e termina acima da legenda.

A escala (valor do topo) aparece no canto superior esquerdo do gráfico. Marcas do eixo
X a cada 1, 2, 2,5 ou 5 × 10^k (1800–2025 → de 50 em 50); as já passadas pela
cabeça ficam claras.

| Prop | Tipo | Default | Uso |
|---|---|---|---|
| `dataRef` | dataRef | obrigatória | Série. |
| `color` | color | `accent` na v1; na v2, o destaque da superfície | Cor da linha, do brilho e da área. No escuro, use `data.*`. |
| `curve` | enum `series` `linear` `step` | `series` | `series` usa o `curve` da série. `step` = recordes (o valor segura até o próximo ponto). |
| `fill` | boolean | `false` | Área translúcida sob a linha (variante do §8.4). |
| `yScale` | enum `fixed` `rescale` | `fixed` | `fixed`: escala única da série (a linha sobe até o topo só no pico). `rescale`: o topo acompanha o pico visível (visual das referências). |
| `plotLeft` `plotRight` `plotTop` `plotBottom` | integer | 80, 952, 596, 1444 | Caixa do traçado. A direita fica a 128 px da borda para não passar sob os botões da plataforma. |
| `showScale` / `showXAxis` | boolean | `true` | Escala no canto (40 px acima do topo) e anos (44 px abaixo da base). |
| `xFormat` | enum `year` `number` | `year` | Ano inteiro (negativo vira "500 BC"/"500 a.C.") ou número. |
| `notation` | enum `compact` `plain` | `compact` | Notação da escala. |
| `lang` | enum `en` `pt-BR` | `en` | Separadores e sufixos. |
| `holdFrames` | integer 0–60 | 4 | Quadros com a linha completa antes do fim. |

Use como camada quando a cena não for o template DataSound (por exemplo, um
gráfico dentro de um explicativo). Para o formato DataSound, use o template.

## `data.number-ticker`

Número de `from` até `to` ao longo da camada (menos `holdFrames`), com easing
`linear`, `easeOut` (padrão) ou `easeInOut`.

Formatação própria e determinística (`format.ts`), **sem `Intl`/
`toLocaleString`**, que mudam com o ICU de cada máquina:

- `compact`: K/M/B/T em `en`, " mil"/" mi"/" bi"/" tri" em `pt-BR`. Promove
  quando o arredondamento chega a 1000 ("999,96K" sai "1.0M").
- `decimals`: `auto` (0 para zero; 2 abaixo de 1; 1 abaixo de 100; 0 acima,
  medido depois do arredondamento: 99,96 → "100") ou `0`–`3` fixos.
- `prefix` ("$") vem depois do sinal; `unit` vem depois do número com espaço,
  exceto `%` (colado). Valor que arredonda para zero sai sem sinal.
- Exemplos: `157M`, `1.6M km²`, `29.0 YEARS`, `-$12.5B`, `1,6 mi km²`,
  `1.234.567,5`.

Props: `from` (0), `to` (obrigatória), `easing`, `holdFrames` (0),
`notation` (`compact`), `decimals` (`auto`), `prefix`, `unit`, `lang`, `x`
(540), `y` (960), `size` (96, mínimo 24), `color` (`fg`). Dígitos tabulares:
a largura não treme durante a contagem.

## `data.pagination-dots`

Linha de pontos centrada em `x`; o ativo (`active`, começando em 1) vira uma
pílula de 44 px na cor `color` nos primeiros 8 quadros da camada. `active`
maior que `count` não destaca nenhum. Props: `count` e `active` (1–12,
obrigatórias), `color` (`accent`), `inactiveColor` (`#4A4A4A`), `x` (540), `y`
(422, ~22%).

## `data.ghost-icon`

Ícone grande de traço fino atrás do gráfico, do **conjunto próprio** do
ClipForge (`ghost-icon/icons.ts`, grade 48 × 48, só traço; nenhum pacote de
ícones de terceiros). Nomes: `baby`, `book`, `car`, `chart`, `coin`, `drop`,
`factory`, `flame`, `globe`, `heart`, `house`, `lightning`, `people`,
`person`, `phone`, `plane`, `ship`, `skull`, `tree`, `wheat`. A v2 acrescenta `baby-neutral`,
o bebê sem sorriso, para assunto sério.

Props: `icon` (obrigatória), `color` (`muted`), `opacity` (0,22), `size`
(324 = 30% da largura), `strokeWidth` em px do quadro (6; mínimo 3, regra de
traço fino do lint), `x` (540), `y` (998, centro da zona 27–77%). Estático:
troca por corte seco junto com o segmento. Ícone novo muda o enum e exige
versão nova das entradas que o listam.

## `text.pill`

Pílula fixa com uma linha de texto, centralizada; padrão do cabeçalho do
DataSound (branca, texto preto, ~10% da altura, 65% da largura). O ícone
`sound` é um alto-falante em SVG próprio, no lugar do emoji 🔊 (emoji viria de
fonte do sistema, fora do kit da marca). Tamanho do texto pelo comprimento,
sem medir texto. Props: `text` (até 36), `icon` (`none`), `background` (`fg`),
`textColor` (`bg`), `y` (192), `widthPercent` (65), `height` (84).

## `text.number-badge`

Selo redondo ou quadrado com número curto ("#1", "×40"), entrada em mola da
marca a partir de 60% da escala (visível desde o quadro 0). Props: `text` (até
6), `background` (`accent`), `textColor` (`fg`; na v2 as duas saem do fundo), `shape` (`circle`), `size`
(180), `pop` (`true`), `x`, `y`.

## `label.source-footnote`

Nota de fonte em letra miúda: "Source: Publisher — Title" (`en`) ou "Fonte:
…" (`pt-BR`). Com `text`, mostra o texto; senão, com `dataRef`, monta da
`source` da série; sem nenhum dos dois, não desenha. A caixa fica a 130 px de
cada lado (dentro das margens mínimas mesmo centralizada) e corta em 2 linhas
com reticências. Props: `dataRef`, `text` (até 200), `lang`, `color`
(`muted`), `top` (1500 na v2, dentro da área segura; 1746 na v1), `size` (24–40, padrão 24). Na tela deitada fica embaixo à esquerda, com 40 px,
abaixo da faixa da legenda; `label.handle-watermark` fica na mesma altura, à direita.

## `texture.grain`

Grão de filme com semente, em canvas 2D: cinza com distribuição triangular,
`opacity` baixa por cima de tudo. Os pixels do quadro N dependem só de
(`seed`, quadro do documento): renderizar fora de ordem ou duas vezes dá os
mesmos bytes. Segue o quadro do documento, então não reinicia a cada corte.
Desenhado num layout effect, que roda dentro do commit síncrono do seek (não é
estado de animação). Props: `seed` (1), `opacity` (0,06; até 0,5),
`grainSize` em px (2 → canvas 540 × 960), `animated` (`true`; `false` repete o
mesmo ruído).

## `texture.particles`

Até 60 pontos nítidos que saem de um círculo (`x`, `y`, `radius`), andam até `reach` px e encolhem até sumir. O ar já
está cheio no quadro 0. Em `clearAt`, ou na palavra `cueWord`, nenhum ponto novo sai e os outros vão embora em 12
quadros: é a poeira do cooler da Shiva Labs, que some com a higienização. Com `seed` igual, o quadro é igual. Ponha a
camada atrás do texto. Exemplo: `animation/examples/particles-demo.json`.

## Corte seco (`Cut`)

`transition: { "kind": "cut" }` é o padrão (as outras transições estão em
[`document-contract.md`](document-contract.md#transição-de-entrada)): a cena
que sai é desmontada no primeiro quadro da seguinte. Dentro do
`data-sound.sequence`, o corte entre métricas é a remontagem do componente da
métrica (chave = índice); o teste "hard cut" confere que nada da métrica
anterior (texto ou cor) sobra no primeiro quadro da próxima.

## Paleta de dados da marca `pixel`

Tokens `data.cyan` `#00E5FF`, `data.pink` `#FF2E93`, `data.purple` `#A855FF`,
`data.orange` `#FF8A1F`, `data.green` `#2EF07A`, `data.red` `#FF3B3B`. São
cores de dado, não da marca; mudar um valor muda os quadros das revisões que o
usam.
