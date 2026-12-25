# Templates "Mapas" (`maps.compare` v1 e `maps.timeline` v1)

Template 6 da prioridade 1 (`docs/index.html#animacao-catalogo`). Código em
`animation/src/templates/maps/`; os elementos e as regras de país, projeção e
bandeira estão em [`elements-map.md`](elements-map.md).

## Regra de dados: número só com fonte

Os templates de mapa **não aceitam números digitados**. No `maps.compare`, o
multiplicador N de "A = B × N" é calculado das duas séries de `data[]`
(`aData` e `bData`, último ponto de cada), e a linha de fonte é montada do
`source` dessas séries. No `maps.timeline`, cada keyframe é um fato (ano +
países) e a prop `source` é obrigatória. Dado não conferido numa fonte pública
leva `PLACEHOLDER` no `label` e no `source`, como em `data-sound-demo.json`.
Não escreva o N no `subtitle`: ele muda se a série mudar.

Fontes boas para área: World Bank, indicador `AG.SRF.TOTL.K2` ("Surface area
(sq. km)", `https://data.worldbank.org/indicator/AG.SRF.TOTL.K2`); a API
`https://api.worldbank.org/v2/country/BRA;PRT/indicator/AG.SRF.TOTL.K2?format=json`
devolve os valores por ano. Use a mesma fonte e o mesmo ano para A e B.

## `maps.compare` — "A = B × N"

| Zona | Altura | O que fica |
|---|---|---|
| Equação | centro em y 186 (~10%) | bandeira A, "=", bandeira B, "× N" (o × na cor de destaque, o número em branco) |
| Subtítulo | topo em y 272 | uma linha, caixa alta (até 30 caracteres) |
| Mapa | 400–1380 | território de A (azimutal de área igual) cheio de cópias de B |
| Fonte | topo em y 1440 (75%) | "Fonte: World Bank — Surface area (sq. km), 2023" |

As referências põem a equação a ~8% (y 154), mas aí as caixas dos glifos de
88 px cruzam a margem mínima de 120 px (erro de lint). Em y 186 ela fica
acima da margem conservadora de topo (200 desde 15/12/2026; era 290) e o lint
só **avisa** (`lint.safe_area.conservative`), de propósito.

**Timing:** `perItem` sobre `comparisons`, 90–150 quadros (3–5 s) por
comparação; a duração da cena é dividida igualmente. Em cada comparação: a
equação entra em passos de 4 quadros, o território aparece em 12, o enxame
começa no quadro 14 e fica cheio 24 quadros antes do fim; o "× N" conta junto
com o enxame e termina exatamente no N das séries. Corte seco entre
comparações.

| Prop | Padrão | Uso |
|---|---|---|
| `comparisons` | — (1–8) | `{ a, b, aData, bData, icon, subtitle, seed }`. `a` é o maior; `b` a unidade. `icon`: `flag` (bandeiras de B) ou `shape` (silhuetas de B em escala real). |
| `lang` | `pt-BR` | Separador decimal e "Fonte"/"Source". |
| `accent` | `accent` | Contorno de A, o "×" e as silhuetas. |
| `regionColor`, `background` | `#2E2E2E`, `bg` | Território de A e fundo. |
| `footnote` | `true` | Linha de fonte tirada das séries. |

N escrito: com uma casa abaixo de 10 ("2,5"; "2,0" vira "2") e inteiro de 10
em diante ("92"). O enxame desenha `round(N)` cópias (no mínimo 1, no máximo
2000). Com `icon: "flag"`, a bandeira de B precisa estar no bundle (veja as
14 excluídas em [`elements-map.md`](elements-map.md)).

## `maps.timeline` — linha do tempo de território

| Zona | Altura | O que fica |
|---|---|---|
| Ano | centro em y 430 (terço superior) | 210 px, itálico, peso 900; conta do ano anterior ao novo durante a transição e dá um pop de 6% |
| Legenda do ano | topo em y 556 | opcional, caixa alta, `labelColor` |
| Mapa | 650–1410 | terra, território na cor de destaque com contorno branco, fronteiras por cima |
| Fonte | topo em y 1440 | `source` (obrigatória, até 140 caracteres, 2 linhas) |

**Timing:** `perItem` sobre `keyframes`, 45–90 quadros (1,5–3 s) por
keyframe; a cena é dividida igualmente e cada troca faz cross-fade em
`transitionFrames` (12).

| Prop | Padrão | Uso |
|---|---|---|
| `keyframes` | — (2–24) | `{ year, label?, codes }`: ano (inteiro), legenda opcional (até 28) e os países do território naquele ano. |
| `source` | — | Obrigatória. |
| `projection`, `focus` | `azimuthal-equal-area`, todos os países dos keyframes | Enquadramento fixo para a cena toda. |
| `color`, `outlineColor`, `labelColor` | `accent`, `fg`, `fg` | `labelColor` precisa de contraste 4,5:1 sobre o preto: o vermelho `accent` da Pixel dá ~3:1 (erro de lint); use `fg` ou `accentHi`. |
| `landColor`, `borderColor`, `transitionFrames`, `background` | `#2E2E2E`, `#000000`, 12, `bg` | |

Territórios são uniões de **países atuais** do atlas 110m. Funciona para
adesões e blocos (UE, OTAN, Mercosul) e para expansões que seguem fronteiras
de hoje; não desenha fronteiras históricas que cortam países atuais.

## Na tela deitada

Os dois põem o texto à esquerda, o mapa à direita e a fonte abaixo da faixa da legenda. Cada comparação dura de 3 a 10 s
(90 a 300 quadros), e cada ano, de 1,5 a 10 s (45 a 300). Exemplo: `animation/examples/horizontal-map-demo.json`.

## Exemplos e quadros dourados

- `animation/examples/maps-compare-demo.json`: "Brasil = Portugal × 92"
  (bandeiras) e "Brasil = Alemanha × 24" (silhuetas em escala real), com as
  séries do World Bank `AG.SRF.TOTL.K2` 2019–2023 (lidas na API em
  14/12/2026); depois uma cena de camadas com `data.scale-compare`
  (Portugal, Brasil, Rússia), `map.reveal` (modo `draw`) e `map.flag-fill`.
- `animation/examples/maps-timeline-demo.json`: adesões dos 27 membros atuais
  da UE por ano (1958, 1973, 1981, 1986, 1995, 2004, 2007, 2013), da página
  "EU countries" de european-union.europa.eu (14/12/2026); Malta não existe no
  atlas 110m e está dita na fonte. Depois uma cena com `map.territory-morph`.
- Suítes: `node tests/golden/run.ts --suite maps-compare` e
  `--suite maps-timeline` (dentro de `animation/`).
