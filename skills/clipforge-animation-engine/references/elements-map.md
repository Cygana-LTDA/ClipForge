# Elementos de mapa (`map.*`, `data.sprite-swarm`, `data.scale-compare`)

Conteúdo:

- [Países: código ISO alpha-2](#países-código-iso-alpha-2)
- [Projeção fixa](#projeção-fixa)
- [Elementos](#elementos)
- [Bandeiras](#bandeiras)
- [Determinismo](#determinismo)
- [Dados de terceiros](#dados-de-terceiros)

Elementos P2 de dados da F5 (`docs/index.html#animacao-catalogo`: MapReveal,
FlagFill, TerritoryMorph, SpriteSwarm e ScaleCompare). Código em
`animation/src/elements/map/`. Os templates que os usam estão em
[`template-maps.md`](template-maps.md).

## Países: código ISO alpha-2

Todo país é um código **ISO 3166-1 alpha-2** em maiúsculas (`"BR"`, `"PT"`,
`"DE"`), o mesmo das bandeiras. A prop é um `text` de exatamente 2 letras: os
dois validadores (TS e C#) só conferem o tamanho, porque o manifesto não tem
tipo "país" e um `enum` vai até 64 valores. **O runtime recusa um código que
não existe no atlas** (`runtime.render_failed: país "MT" ausente do atlas
110m`) em vez de desenhar um mapa vazio. Confira o código antes de renderizar:
a lista está em `animation/src/elements/map/geo/countries.ts` (174 países).

- O atlas é o Natural Earth **1:110m** (`world-atlas` `countries-110m`).
  Países muito pequenos não existem nessa escala: Malta, Singapura, Andorra,
  Mônaco, Liechtenstein, Bahrein, ilhas do Caribe e do Pacífico menores. Se o
  roteiro precisar deles, diga isso na nota de fonte ou escolha outro recorte.
- Kosovo, Chipre do Norte e Somalilândia aparecem como terra, mas não têm
  código ISO no atlas e não podem ser destacados.
- O território de um país inclui as partes ultramarinas (a França inclui a
  Guiana Francesa). O **enquadramento** usa só o maior polígono de cada país
  (o "continente"); o resto é desenhado e cortado pela borda.

## Projeção fixa

Cada elemento tem `projection`, fixa durante todo o elemento (nunca muda por
quadro; o que anima é cor, opacidade, recorte e câmera):

| Valor | Uso |
|---|---|
| `equal-earth` | Mapa-múndi ou regional com área real (padrão de `map.reveal`, `map.route` e `map.territory-morph`). |
| `natural-earth` | Visual de mapa-múndi das referências; não preserva área exatamente. |
| `mercator` | Mapa familiar da web. **Infla os polos**: não use para comparar tamanhos. |
| `azimuthal-equal-area` | Centrado no foco, área real. Padrão de silhuetas de um país (`map.flag-fill`, `data.sprite-swarm`, `maps.*`). |

`focus` (lista de códigos) enquadra o mapa no continente desses países; vazio
ou ausente = mundo inteiro. A caixa (`left`, `top`, `right`, `bottom`, em px
de 1080 × 1920) tem padrão 60, 480, 1020, 1380 (palco de 25–72%). Nos mapas
com terra de fundo (`map.reveal`, `map.route`, `map.territory-morph`, `maps.timeline`), a
terra vai até as bordas laterais do quadro e some num degradê de 56 px no topo
e na base da caixa; com `focus`, os países enquadrados ficam fora desse
degradê.

**Na tela deitada** as seis entradas desta página mudam só a caixa e o enquadramento:

- `map.reveal`, `map.route` e `map.territory-morph`: caixa 0–1920 × 0–728. A terra chega à borda da tela e some em 56 px no lado
  da caixa que não encosta nela. Para pôr texto ao lado, mude `left` ou `right`; sem legenda, `bottom: 1080` usa a tela toda.
- `map.flag-fill`, `data.sprite-swarm` e `data.scale-compare`: caixa 96–1824 × 56–704.
- O enquadramento inclui as ilhas a até 3° do território principal. O mundo sai sem a Antártida, a menos que ela seja
  destacada.
- `data.sprite-swarm` v2: sem `region`, enche a caixa em linhas iguais, sem buraco; `iconSize` fixa o tamanho do ícone em px,
  qualquer que seja a caixa.
- `data.scale-compare`: todo país tem rótulo, e a fila abre espaço para ele; a escala é a mesma para todos. Um nome de uma
  palavra só não quebra: com cinco países, os de 12 letras já encostam, e o lint avisa (`lint.text.touching`).

## Elementos

### `map.reveal` v2 — mapa com regiões destacadas

| Prop | Padrão | Uso |
|---|---|---|
| `highlights` | — (1–64) | `{ code, color }`; cor padrão `accent`. Entram em sequência. |
| `mode` | `fill` | `fill` = a cor aparece; `draw` = o contorno é desenhado (`stroke-dashoffset`) e depois preenchido. |
| `startFrame`, `revealFrames`, `stagger` | 6, 18, 8 | Início do primeiro, duração de cada entrada, intervalo entre destaques. |
| `projection`, `focus`, caixa | `equal-earth`, mundo, palco | Veja acima. |
| `centerLongitude` | — | Só na v2. Longitude do meio do mapa (180 mostra o Pacífico inteiro), como no `map.route`. |
| `landColor`, `borderColor`, `borderWidth` | `#2E2E2E`, `#000000`, 3 | Fronteiras com no mínimo 3 px (o lint bloqueia traços mais finos). As fronteiras ficam por cima dos destaques, então vizinhos da mesma cor continuam separados. |

### `map.route` v1 — rota entre lugares

Linha entre 2 a 8 paradas, que pode se desenhar e levar camadas da cena (um avião, um pino). Exemplos:
`animation/examples/route-demo.json` e `route-wide-demo.json`.

```json
{ "stops": [{ "lat": -23.55, "lon": -46.63, "label": "São Paulo", "labelSide": "below" }, { "lat": 38.72, "lon": -9.14, "label": "Lisboa" }],
  "shape": "great-circle", "focus": ["BR", "PT"],
  "progress": { "points": [{ "frame": 6, "value": 0, "curve": "ease-in-out" }, { "frame": 60, "value": 1 }] },
  "layers": [{ "content": "<id do avião>", "anchorX": 540, "anchorY": 960 }], "direction": "rotate", "line": "stay" }
```

- `shape` é obrigatória. `great-circle` é o caminho mais curto no globo: use quando a peça fala do trajeto. `arc` é um
  desenho, com a altura em `bulge` (parte da distância; negativo desce, 0 é reto): use quando importa só ligar os lugares.
  Nenhuma das duas é a rota real de um voo ou navio; não diga que é.
- Confira `lat` e `lon` numa fonte. Sul e oeste são negativos.
- `progressIn: "stops"` conta em paradas (0 a primeira, 1 a segunda): serve para parar em cada uma. `length` conta pelo
  comprimento inteiro: 0 a 1.
- Fila, direção e linha são as do [`motion.path`](elements-frames.md), e valem as mesmas regras de escolha. `layers` vazio
  deixa só a linha.
- `stopSize` marca as paradas; 0 não marca. `stopsShow: "reached"` mostra a marca e o nome só quando a rota chega.
- O nome fica ao lado da parada, e perto da borda pode sair da área segura (o lint aponta `labelSide`): mude o lado ou
  diminua a caixa.
- Quem anda também não encosta no nome: com `anchorX` e `anchorY` na **ponta** do desenho, ele para na cidade sem passar dela
  (`route-demo.json`).
- `highlights` pinta países, sem entrada. Para a entrada, ponha um `map.reveal` por baixo com o mesmo `focus`,
  `projection` e caixa, e `land: false` na rota.
- **A rota cruza a borda do mapa** (Nova York a Tóquio): a mensagem traz a `centerLongitude` que gira o mapa. Um
  `map.reveal` v2 por baixo gira com a mesma `centerLongitude`. A validação já recusa esse cruzamento
  (`props.route.crosses_border`) no mundo inteiro ou com `centerLongitude`; com `focus` sem ela, e para parada fora do
  mapa, só o lint e o render avisam.
- Olhe o trajeto antes do vídeo: `npm run path -- <doc>.json --layer <cena/camada> --out <trajeto>.png`.

### `map.flag-fill` v1 — país preenchido com a bandeira

`code` (obrigatório), `reveal` (`wipe` da esquerda para a direita, `fade` ou
`none`), `startFrame`, `revealFrames` (20), `silhouetteColor` (silhueta antes
da bandeira), `outlineColor` (`fg`) e `outlineWidth` (4; 0 = sem contorno,
senão no mínimo 3). A bandeira cobre o retângulo do país (`slice`), então as
faixas mantêm a proporção.

### `map.territory-morph` v1 — território que muda

`keyframes` (2–24, cada um `{ codes: [...] }`, a união de países atuais). Os
keyframes dividem a duração da camada em partes iguais (deixe cada um com
1,5–3 s). Na troca, os países que entram aparecem e os que saem somem durante
`transitionFrames` (12), e o contorno do território inteiro (fronteiras
internas fundidas, `topojson.merge`) faz cross-fade. **Não é um morph de
forma**: fronteiras históricas que cortam países atuais não podem ser
desenhadas (precisariam de um tipo de dado GeoJSON no contrato do documento).
O validador conta cada código uma vez (os repetidos entre keyframes, `focus` e
a cena anterior não contam de novo); muitos países distintos numa camada curta
ainda podem avisar `text.reading_speed`; é só aviso.

### `data.sprite-swarm` v1 — N cópias enchendo uma área

| Prop | Padrão | Uso |
|---|---|---|
| `count` | — (1–2000) | Quantas cópias. |
| `icon` | `flag` | `flag` (bandeira de `iconCode`), `shape` (silhueta de `iconCode`), `dot`, `square`. `flag` e `shape` exigem `iconCode` (o runtime recusa sem ele). |
| `region` | — | País a encher, projetado como o `map.flag-fill` (mesma caixa e projeção = alinhados). Sem `region`, enche a caixa. |
| `order` | `sweep` | `sweep` enche de baixo para cima; `random` em ordem por semente. |
| `seed`, `jitter`, `iconScale` | `swarm`, 0,12, 0,82 | Semente das posições, desalinhamento (fração do espaçamento) e tamanho do ícone na célula. |
| `startFrame`, `fillFrames` | 0, 60 | O enxame cresce de 0 a `count` com ease-out; cada cópia entra com um pop. |
| `showRegion`, `regionColor`, `color` | `true`, `#2E2E2E`, `accent` | Território por baixo; cor de `shape`/`dot`/`square`. |

Posições: grade hexagonal com o **maior espaçamento que ainda põe `count`
centros dentro da região**, desalinhamento por `random(seed)` e descarte das
células sobrando por semente. Mesmo documento, mesmas posições; o quadro
mostra um prefixo da lista, então não depende dos quadros anteriores.

`icon: "shape"` com `region` usa a **escala real**: as silhuetas têm a mesma
escala do território (24 Alemanhas dentro do Brasil têm o tamanho real da
Alemanha; `iconScale` é ignorado). Bandeiras, pontos e quadrados são símbolos
do tamanho da célula.

### `data.scale-compare` v1 — comparação de tamanho com câmera

`items` (2–5 `{ code, label, color }`). Cada país é projetado na mesma escala
(azimutal de área igual centrada nele), lado a lado do menor para o maior. A
câmera começa no menor (`startFraction` da caixa, 0,55), espera
`holdFrames` (20) e se afasta em `pullFrames` (60) até caber tudo, com zoom
geométrico. Os rótulos (até 18 caracteres, caixa alta) aparecem só quando o
país tem pelo menos 60 px na tela e está inteiro dentro da caixa. **Nenhum
número aqui**: se o rótulo citar área, o número precisa vir de uma série com
fonte (use o `maps.compare`).

## Bandeiras

Bandeiras do `flag-icons` 7.8.0 (MIT), 4:3, embutidas no bundle por
`scripts/build-map-data.ts` (`src/elements/map/flags/flag-data.ts`, gerado e
versionado). Entram as bandeiras dos países do atlas com até 24 KB de SVG e,
por decisão do usuário de 15/12/2026, **Espanha (ES, ~79 KB) e México (MX,
~84 KB)**, listadas em `HEAVY_FLAG_ALLOW` no script (+~168 KB no runtime, que
passou a ~1,09 MB). **Ficam de fora 12 bandeiras pesadas** (brasões): BO, BT,
BZ, DO, EC, FK, GT, HR, ME, RS, SV, TM. Uma delas num documento falha com
`runtime.render_failed: a bandeira de "BO" … ficou fora do bundle`. Para incluir
outra (sob demanda, quando uma história real pedir), acrescente o código em
`HEAVY_FLAG_ALLOW`, rode `npm run build:map-data` e informe o aumento do
bundle.

As bandeiras são desenhadas por `<symbol>`/`<use>` (uma definição, várias
cópias). Traços finos dentro da arte de uma bandeira (detalhes de brasão) não
são medidos pelo lint de layout, que ignora geometria dentro de `<symbol>`.

## Determinismo

- d3-geo e topojson-client são matemática pura (sem relógio, timers ou
  aleatoriedade). O d3-array, dependência do d3-geo, deixa no bundle a
  referência `shuffler(Math.random)` no topo do módulo; ela nunca é chamada
  pelo código do motor.
- Geometria memoizada só a partir das props (projeção, caixa, códigos).
- `FullFrameSvg` acrescenta um `<rect>` invisível com `key` = quadro absoluto,
  o que força o Chromium a rasterizar o quadro inteiro a cada quadro. Sem isso,
  quando só parte do mapa mudava (uma cópia entrando, o contador), o raster
  parcial antialiasava diferente as bordas estáticas cortadas pelo retângulo
  sujo, e o mesmo quadro saía com hash diferente conforme a ordem dos seeks.
  Todo desenho novo de mapa deve ficar dentro de `FullFrameSvg`.

## Dados de terceiros

| Pacote | Versão | Licença | Uso |
|---|---|---|---|
| `d3-geo` | 3.1.2 | ISC | Projeções e caminhos SVG |
| `d3-array` (dependência) | 3.2.5 | ISC | Somas do d3-geo |
| `internmap` (dependência) | 2.0.3 | ISC | Dependência do d3-array |
| `topojson-client` | 3.1.0 | ISC | TopoJSON → GeoJSON, merge e mesh |
| `commander` (dependência, só CLI) | 2.20.3 | MIT | Não entra no bundle |
| `world-atlas` | 2.0.2 | ISC (pacote); dados Natural Earth em domínio público | `countries-110m.json` |
| `flag-icons` | 7.8.0 | MIT | Bandeiras 4x3 |

Avisos completos em `animation/THIRD_PARTY_NOTICES.md`. Nada é baixado
durante o render: atlas e bandeiras estão dentro do `runtime.js`.
