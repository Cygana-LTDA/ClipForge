# Biblioteca de cenas (`verticalad/template/scenes/`)

Conteúdo:

- [Como funciona](#como-funciona)
- [`root` e camadas](#root-e-camadas)
- [Opções e marcos comuns](#opções-e-marcos-comuns)
- [Cores das cenas](#cores-das-cenas)
- [Formas das cenas](#formas-das-cenas)
- [Tempo do bruto: `srcTime(t)`](#tempo-do-bruto-srctimet)
- [Site em tela cheia: `Scenes.page` e `Scenes.avoid`](#site-em-tela-cheia-scenespage-e-scenesavoid)
- [Catálogo](#catálogo)
- [Exemplo](#exemplo)
- [Onde pôr na tela](#onde-pôr-na-tela)
- [Tela final](#tela-final)

Cenas de interface reutilizáveis, extraídas dos vídeos do lote 30/11 (AtomX, Cygana, Pixel e Shiva Labs), para o `timeline.js` não precisar escrever DOM à mão. O exemplo completo está em `examples/scenes-demo/`, que refaz a Cygana 001 com a biblioteca.

## Como funciona

- **Carregamento:** `overlay.html` carrega `scenes/scenes.css` e `scenes/*.js` depois do `engine.js` e antes do `timeline.js`. O build copia a pasta `verticalad/template/` inteira, então nada muda no `edit.json`.
- **Sob demanda:** os scripts só definem funções. Uma cena só cria DOM quando o `timeline.js` chama a fábrica dela. Vídeos que não usam a biblioteca renderizam exatamente como antes.
- **Uma fábrica por cena:** `const x = Scenes.<cena>(root, dados, opts)` devolve `{el, render(t, marcos)}`. Chame a fábrica uma vez, no topo do `timeline.js`, antes de `setup(CONTENT, scene)`. Chame `x.render(t, {...})` dentro de `scene(t)` em todo quadro.
- **Puro em t:** `render` escreve tudo o que anima em cada quadro visível. Não há transição CSS, timer nem estado entre quadros.
- **Ritmo:** `chat` (mensagens e pontinhos de digitação), `checklist` (`checks`), `pending` (`items` e `lock`) e `service` (`steps`) gravam em `data-beat` quantos marcos internos já passaram (`Scenes.beat(el, t, tempos)`). O `verticalad/renderer/probe.js` soma esse número ao hash do texto do card, e o ritmo do `review.py` conta como evento visual a mensagem que entra, os pontinhos ou o item marcado, não só a entrada do card. Num card escrito à mão, ponha `data-beat` no elemento para o mesmo efeito. Não muda nenhum pixel.
- **Textos:** vêm dos dados (o `CONTENT` do vídeo) e entram como HTML, como os campos `data-k` do template. Por isso `<b>` e `<span class="hl-accent">` funcionam. A biblioteca não guarda texto de cliente.
- **Cores:** só as variáveis do `brand.css`: `--accent`, `--accentDeep`, `--accentHi`, `--accentLight`, `--problem` e as versões `...Rgb`. Para trocar a cor do problema num vídeo, use `colors` no `edit.json`.
- **Isolamento:** a biblioteca exporta só o global `Scenes` (cada arquivo é uma IIFE), e todas as classes começam com `scn-`. Ela não colide com o DOM escrito à mão nos timelines antigos.

## `root` e camadas

- **Sem `root` (`null`):** a cena entra numa camada `#scnLayer`, criada no primeiro uso logo antes do card de CTA. CTA, tela final, cursor, legenda e glitch ficam por cima.
- **Com `root`:** use o id de um contêiner do `scene.html` do vídeo (`edit.json` → `overlay.html`), por exemplo `<div id="demoScenes" class="full"></div>`. O build injeta esse arquivo no marcador `SCENE` do `overlay.html`, que fica no mesmo ponto da pilha.
- **Template:** os elementos do template que o vídeo não usa (`phone`, `panel`, `cta`...) continuam existindo. Esconda-os com `S($(id), 0)` em todo quadro, como nos timelines do lote.

## Opções e marcos comuns

Todas as cenas de card aceitam estas `opts`:

| Opção | Padrão | Uso |
|---|---|---|
| `x`, `y`, `scale` | coluna esquerda (`x` 40–44, `y` 280–300) | Posição do canto superior esquerdo do card, em pixels do quadro. |
| `width` | depende da cena | Largura do card. |
| `intro` | — | `{x, y, scale, push}`: posição grande na abertura (capa). Com o marco `dock`, o card encolhe até `x/y/scale`. `push` é o zoom lento até o `dock` (0,04 no IRISAC). |
| `exit` | `'left'` | Saída no marco `out`: `'left'`, `'right'`, `'fade'` ou `'none'`. |
| `marks` | — | Marcos padrão; os passados para `render` têm prioridade. |
| `colors` | — | Cores só desta cena, por exemplo `{problemInk: '#FFFFFF'}` ([Cores das cenas](#cores-das-cenas)). |
| `shape` | — | Formas só desta cena, por exemplo `{corners: 0}` ([Formas das cenas](#formas-das-cenas)). |
| `slot` | — | Nome do lugar que a cena divide com outras (veja «Cenas que se revezam»). |
| `fitSafe` | `true` | Só vale com `"scenes": {"fitSafe": true}` no `edit.json`: `false` deixa este card onde o `timeline.js` pôs. |

E estes marcos (segundos de saída; use `word('R1','x')`, `take('R2')`, `TIMING.endCard`):

| Marco | Efeito |
|---|---|
| `in` | Entrada com pop (0,3 s). Sem `in`, a cena aparece desde o quadro 0, que é o caso da capa. |
| `dock` | Da posição `intro` para a coluna (0,45 s). |
| `out` | Saída (0,35 s). Depois disso a cena some. |
| `alpha` | Multiplicador de opacidade, por exemplo para escurecer o card sob o logo do glitch. |
| `shake` | Tremida horizontal de 0,35 s. |

Marcos ausentes deixam a parte correspondente parada ou escondida, sem erro.

**Cenas que se revezam (`slot`).** Sem `slot`, cada cena sai no próprio `out` sem saber da seguinte, e num corte as duas aparecem juntas por até 0,35 s. Dê o mesmo `slot` às cenas que ocupam o mesmo lugar (`slot: 'coluna'`) e a saída da anterior termina quando a seguinte entra: ela encurta, começa antes se o `out` vier tarde (no mínimo 0,12 s de animação) e acontece mesmo sem `out`. Para sobrepor de propósito, use nomes diferentes ou nenhum. O `in` e o `out` dessas cenas vão em `opts.marks`, na criação, porque a cena anterior precisa conhecê-los em qualquer quadro; passá-los diferentes em `render` é erro. Vale também para o `chip`.

```js
const heat = Scenes.thermometer(null, CONTENT.heat, { slot: 'coluna', marks: { in: word('R2', 'esquenta'), out: take('R3') } });
const air = Scenes.airflow(null, CONTENT.air, { slot: 'coluna', marks: { in: take('R3') + 0.1, out: take('D') } });
```

## Cores das cenas

As cores das cenas se trocam no `timeline.js`. Sem escolha, cada peça sai com a cor de sempre. Ficam fixas só as fendas de ar do `airflow` e os pontos antigos da planta.

- **Numa cena:** `opts.colors` na criação, `Scenes.flowchart(null, CONTENT.fluxo, { colors: { problemInk: '#FFFFFF' } })`.
- **No vídeo inteiro:** `Scenes.colors({ ink: '#1C1B2E', card: '#F6F1E7' })` no topo do arquivo. O que a cena pede em `opts.colors` vence.

| Nome | O que pinta | Sem escolha |
|---|---|---|
| `accent`, `accentDeep`, `accentHi`, `accentLight`, `problem`, `bg` | a cor da marca, só ali | a do kit, ou de `colors` do `edit.json` |
| `problemInk` | texto e sinal sobre a cor do problema | `#1B1200` na exceção do fluxograma e no sinal da esteira, `#111` no triângulo de alerta, branco no X da planta; nas outras, o do kit |
| `ink` | texto, linhas e tons claros sobre o card | branco |
| `card` | fundo do card e do chip `brand`, com a transparência de hoje | `#101012` |
| `surface` | caixas dentro do card: nós, itens, balão recebido, mesas, corpo do aparelho | os cinzas escuros de cada peça |
| `accentInk` | texto e sinal sobre a cor da marca: botão, item marcado, pino | branco ou o `ink` |
| `ok` | concluído e aprovado, no fluxograma | `#7BE0A0` |
| `light`, `lightInk` | chip e etiqueta claros, e o texto deles | `#FFFFFF` e `#111` |
| `avatarInk` | iniciais do avatar e letra do ícone de arquivo | branco ou o `ink` |
| `glitch` | as faixas claras do glitch, só em `Scenes.colors` | `#78E6FF` |

O valor é `#RRGGBB`. Nome desconhecido ou outro formato é erro, com a lista dos nomes. Trocou o fundo, confira num quadro do `preview.py` se o texto ainda se lê; com `card` claro, escolha também `ink` e `surface`. O símbolo da marca no cabeçalho é a imagem do kit e não muda de cor. Num card claro, `logo: "<chave>"` usa outro logotipo do kit, como a [versão escura](../brands/README.md), e `logo: false` o esconde.

**Elementos do template** (celular, painel, chips, chamada, tela final) não são cenas. As cores e os tamanhos deles mudam em `overlay.css`, com `!important` quando o valor está escrito no próprio elemento: `#chipNext{background:#222 !important;color:#fff !important}`.

## Formas das cenas

O mesmo conjunto pequeno vale para todas as cenas. No vídeo inteiro, em `edit.json`; numa cena só, em `opts.shape`, que vence:

```json
"scenes": {"shape": {"text": 1.15, "corners": 0, "discs": "square"}}
```

| Campo | Faixa (sem escolha) | O que muda |
|---|---|---|
| `text` | 0,1 a 10 (1) | multiplica o tamanho de toda letra das cenas |
| `corners` | 0 a 10 (1) | multiplica o raio dos cantos: 0 é canto reto |
| `lines` | 0 a 10 (1) | multiplica a espessura das bordas e divisórias: 0 as tira |
| `shadow` | 0 a 10 (1) | multiplica a sombra e o brilho em volta das peças: 0 os tira |
| `discs` | `round` ou `square` (`round`) | avatar, número, pino e pontinhos: círculo, ou quadrado com o canto de `corners` |

- **Onde a letra não empurra a caixa:** a esteira, o fluxograma, a planta e o termômetro têm caixas de tamanho fixo. Fora de 0,8 a 1,25 o build avisa: confira num quadro do `preview.py`.
- **Desenhos em SVG** (ícones, aparelho do `airflow`, móveis da planta) mantêm o traço e o canto; os textos deles seguem `text`.
- **Outra forma** que esses campos não dão vai em `overlay.css`.

## Tempo do bruto: `srcTime(t)`

Cronômetro, contador ou etiqueta de etapa sobre um plano acelerado precisa do tempo do **bruto**, não do tempo de saída. O build grava no `TIMING` a curva da imagem de cada trecho, e o `engine.js` faz a conta:

- `TIMING.lead`: segundos da introdução mostrados pela primeira placa (`intro.videoLead` arredondado ao quadro).
- `TIMING.takes[i].picture`: de onde sai a imagem do trecho, como a placa corta. `{source, start}` em todo trecho (a fonte e o início do próprio trecho quando ele não tem `picture`), mais `freeze: true` ou `end` e `speed: {from, to}` (velocidade constante: `from` = `to`).
- `srcTime(t)` devolve `{take, source, time, frame}` do quadro na tela no segundo de saída `t`: `time` é o segundo do arquivo `source` (id de `sources`) que a placa pediu nesse quadro, e `frame` é o quadro dentro do trecho (negativo na introdução mostrada pela primeira placa). Segue a placa exatamente: rampa curva, velocidade constante, congelado e a introdução da primeira placa. Placas de quadros nativos (rampa que nunca fica abaixo de 1x) mostram o quadro da fonte mais próximo de `time`, a no máximo meio quadro da fonte. Devolve `null` na tela preta da introdução, na tela final e com um `timing.js` gerado antes de 09/12 (rode a etapa `words` de novo).
- O teste `verticalad/tests/comum/test_src_time.py` confere `srcTime` contra `adlib.ramp_times` quadro a quadro, no Node.

Exemplo: o cronômetro do console ligando, da Parte 2 do Shiva Switch, sem a tabela `SEG` feita à mão (que interpolava reto sobre a rampa curva):

```js
const HAND = 10.55;                 // segundo do bruto b0326 em que o Bidu entrega o console
const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
function scene(t) {
  const st = srcTime(t);            // {take, source, time, frame} ou null
  const running = st && st.source === 'b0326' && st.time >= HAND && t < take('H');
  if (running) {
    const k = TIMING.takes.find(x => x.id === st.take), sp = k.picture.speed;
    $('p2TimerTxt').innerHTML = mmss(st.time - HAND) + (sp ? ` <span class="fast">· ${sp.from}x</span>` : '');
  }
  S($('p2Timer'), running ? 1 : 0);
}
```

## Site em tela cheia: `Scenes.page` e `Scenes.avoid`

Num react de site, o overlay acompanha a página que rola na placa pelo `scroll.json` do `verticalad/renderer/site.cjs`, entregue com `overlay.data` ([edit-json.md](edit-json-fontes.md#overlay-preso-à-página-overlaydata-scenespage-e-pageat)). `pageAt(take, x, y)` e `Scenes.page.box(take, alvo)` dão a posição na saída de um ponto ou de um alvo da página no quadro atual, e `Scenes.page.text(take)` dá as caixas do texto do site na tela.

`Scenes.avoid(el, take, opts)` resolve o selo que não pode cobrir texto do site (`SITE FICTÍCIO`, Cygana 08/12). Devolve `{o, dx, dy, hit}`:

- `o` é 0 enquanto a caixa do elemento (`opts.box` [x, y, w, h] na saída, mais `margin` 8 px) cruza texto ou ícone do site, a faixa do cabeçalho fixo (`header: false` desliga) ou uma caixa de `opts.rects`. Volta a 1 em `fade` s (0,15) em volta e fica em 0 em janelas livres menores que `minOn` s.
- `dx`, `dy` vêm de `opts.moves` (`[[0, 0], [0, -160], [0, 160]]`): a posição com mais quadros livres no trecho, escolhida uma vez por trecho, sem pular de lugar.
- O resultado se aplica com `S()`:

```js
const a = Scenes.avoid(seal, 'R3', { box: [580, 300, 300, 60], minOn: 0.8, moves: [[0, 0], [0, 120], [0, 240]] });
S(seal, base * a.o, a.dx, a.dy);
```

O `review.py` acusa `overlay sobre texto do site: <elemento> a-b s (trecho R3)` quando um elemento de interface (papéis `ui` e `cta`) cobre texto do site por 0,2 s ou mais num trecho com página (`pageText` no `review.json`). Contornos desenhados em volta do texto de propósito levam `data-safe="decor"` e ficam fora da conferência; a legenda também fica fora.

## Catálogo

### `Scenes.floorplan`: planta de escritório (AtomX)

As mesas mudam de lugar e os pontos antigos ficam onde estavam (o problema). As mesas sem ponto ganham um X. Depois entram pinos, pontos da sala e dos equipamentos e os cabos novos.

- **Dados:** `title`, `note {before, after}` (selo no cabeçalho), `size [w,h]` (padrão 460×520, em unidades do SVG), `rack {x, y, label}`, `desks [{at:[x,y], to:[x,y], lost}]`, `room {x, y, w, h, points}`, `equipment [{at:[x,y], icon:'printer'|'tv'|'wifi'|'camera', label}]`, `logo` (`false` esconde o símbolo; uma chave de `logos` do kit usa aquele logotipo), `footnote`.
- **Marcos:** `move`, `lost`, `clear` (apaga cabos, pontos antigos e X), `desks`, `room`, `equipment`, `cables` e `oldCables` (início dos cabos antigos; padrão `in` ou 0).
- **Padrão:** `{x:44, y:280, width:500}`.

### `Scenes.lane`: esteira de pedidos (Cygana)

Itens correm do início até o nó final e são contados. Um item de exceção para antes do fim, treme, e a linha quebra (tracejado na cor do problema e "!").

- **Dados:** `title`, `tag`, `startLabel`, `endLabel`, `count` (contagem inicial), `items [{label, sub, exception}]`, `mark` (o sinal da quebra, padrão `!`), `footnote`.
- **Marcos:**
  - `pass: [[item, t0, t1], ...]`: o item corre de `t0` a `t1` e entra na contagem em `t1`;
  - `stuck: [[item, at, stop, leave?], ...]`: o item corre até a quebra em `stop` e sai em `leave`.
- **Padrão:** card de 640×400 com `{x:40, y:280, scale:.72}`. Na Cygana, a abertura usa `intro {x:92, y:560, scale:1.4}`.

### `Scenes.flowchart`: fluxograma de aprovação (Cygana)

O pedido comum segue direto pelo "sim". A exceção desce pelo "não" até o card de quem aprova, é aprovada (clique) e chega ao destino.

- **Dados:** `title`, `start`, `question`, `yes`, `no`, `target`, `targetDone`, `approver {initials, color, name, role}`, `approve`, `reject`, `approved`, `tags []`, `badge`, `tokens {pass, exception, approved}`, `footnote`.
- **Marcos:** `pass {at, down, right}`, `done` (padrão `pass.right + 0.2`), `no` (desenha o ramo), `exception {at, down, no}`, `approver`, `approve`, `decision` (anel no losango), `tags [t...]` e `badge`.
- **Padrão:** card de 460×745 em `{x:40, y:280}`. No clique em `approve`, o cursor do template vai de (560, 1080) até (165, 790).

### `Scenes.thermometer`: termômetro (Shiva Labs)

O medidor enche enquanto o número sobe. Acima de `hot`, o número fica na cor do problema. Há uma linha opcional de ruído com barras animadas.

- **Dados:** `title`, `from`, `to`, `unit` (padrão `' °C'`), `hot` (fração, padrão 0,8), `sub`, `noiseLabel`, `footnote`.
- **Marcos:** `rise: [t0, t1]` (ou um número), que só sobe de `from` a `to`; ou `track: [[t, valor], ...]`, que passa por cada valor no seu tempo, para cima e para baixo, com suavização entre os pontos; e `noise`. Com `track`, `from` e `to` são os extremos do medidor, e a cor do problema vale em qualquer ponto acima de `hot`. Tempos fora de ordem são erro.
- **Padrão:** `{x:44, y:290, width:500}`.

### `Scenes.airflow`: entrada e saída de ar de um aparelho

Esquema de lado: o ar entra por duas aberturas embaixo e sai pela lateral. No marco `block`, uma entrada tampa, as setas dela param, sai menos ar e o corpo esquenta até a cor do problema; no `clear`, tudo volta. Quando o plano pede o aparelho de verdade, use uma fonte `scene3d` ([edit-json-fontes.md](edit-json-fontes.md)).

- **Dados:** `title`, `device` (`'laptop'`, padrão, ou `'box'`, para console, gabinete ou roteador), `blocked` (`'left'`, padrão, `'right'` ou `'both'`), `inLabel`, `outLabel`, `note {free, blocked}` (etiqueta do cabeçalho), `footnote`.
- **Marcos:** `flow` (as setas começam; sem ele, desde a entrada), `block` e `clear`.
- **Padrão:** `{x:44, y:290, width:500}`.

### `Scenes.explorer`: explorador de arquivos com arquivo que some (Pixel)

A linha do arquivo perdido pisca, se desfaz em pixels e some com desfoque. Um aviso de erro aparece abaixo da janela.

- **Dados:** `title`, `files [{name, meta, type:'folder'|'xls'|'doc'|'pdf'|'file', color, letter, lost}]` (`color` e `letter` trocam a cor e a letra do ícone daquele arquivo), `toast`, `footnote`.
- **Marcos:** `lost` (a linha pisca 0,45 s antes), `toast` e `toastOut` (padrão `out`).
- **Opções:** `toastX` e `toastY` fixam o aviso. Sem elas, o aviso fica centrado 40 px abaixo da janela, em coordenadas do quadro.
- **Padrão:** `{x:90, y:540, width:900}`. É grande, para a abertura; na coluna, use `scale` ~0,5.

### `Scenes.chat`: conversa genérica

Card com balões na cor da marca, diferente do celular WhatsApp do template. As mensagens entram nos marcos e empurram o histórico para cima. Mensagens `in` mostram os pontinhos de digitação antes.

- **Dados:** `title`, `sub`, `status`, `avatar {initials, color}` ou `logo` (`true`, ou uma chave de `logos` do kit), `messages [{from:'in'|'out'|'day', text, time, label, typing}]`, `height` (área das mensagens, padrão 300), `footnote`.
- **Marcos:** `msgs [t por mensagem]`. Uma mensagem sem tempo, ou com tempo ≤ `in`, é histórico e aparece desde o início.
- **Opções:** `typing` (padrão 0,4 s).
- **Padrão:** `{x:44, y:290, width:470}`.

### `Scenes.checklist`: checklist (Shiva Labs)

- **Dados:** `title`, `items []`, `badge` (chip branco sob o card), `footnote`.
- **Marcos:** `checks [t por item]` e `badge`.
- **Opções:** `tone: 'accent'` (padrão) ou `'problem'`, a cor dos itens marcados.
- **Padrão:** `{x:44, y:690, width:500}`.

### `Scenes.service`: card de serviço (AtomX, etapas)

Logo, título, subtítulo e etapas numeradas que viram ✓ nos marcos, com botão opcional que pulsa. Serve para "como fazemos" ou "o que está incluído". O card de CTA do template, com toggles, continua sendo a oferta do trecho D. No `scenes-demo`, o card de serviço o substitui.

- **Dados:** `title`, `sub`, `logo` (`false` esconde o símbolo; uma chave de `logos` do kit usa aquele logotipo), `steps []`, `mark` (o sinal da etapa feita, padrão `✓`), `button`, `footnote`.
- **Marcos:** `steps [t...]` e `button`.
- **Padrão:** `{x:44, y:860, width:500}`.

### `Scenes.pending`: card de pendências (Cygana)

As linhas entram nos marcos com uma idade que continua contando ("parado há 52 h"). No marco `lock`, o cadeado fecha e o card treme.

- **Dados:** `title`, `items [{title, sub, hours}]`, `label` (com `{n}`, padrão `'{n} h'`), `rate` (horas por segundo de vídeo, padrão 6), `lock` (`false` esconde o cadeado), `footnote`.
- **Marcos:** `items [t...]` e `lock`.
- **Padrão:** `{x:40, y:300, width:460}`.

### `Scenes.chip`: chip avulso

- **Dados:** uma string ou `{text, icon, tone}`. `icon` aceita `'check'`, `'alert'`, `'clock'`, `'error'`, `'thermo'`, `'x'` ou HTML. `tone` aceita `'problem'` (padrão), `'brand'`, `'light'` ou `'solid'`.
- **Marcos:** `in` (obrigatório para aparecer), `out` e `alpha`.
- **Padrão:** `{x:44, y:1010}`.

## Exemplo

```js
const plan = Scenes.floorplan(null, CONTENT.plan, { x: 44, y: 280, intro: { x: 110, y: 560, scale: 1.25 } });
const noPoint = Scenes.chip(null, { text: CONTENT.chipNoPoint, tone: 'problem' }, { x: 60, y: 1010 });

function scene(t) {
  plan.render(t, {
    dock: INTRO_OUT, out: T_D - 0.1,
    move: word('H', 'mudar'), lost: word('H', 'chegar'), clear: T_M1,
    desks: word('M1', 'mesas'), room: word('M1', 'reunião'), equipment: word('M1', 'equipamentos'), cables: word('M1', 'cabo'),
  });
  noPoint.render(t, { in: word('H', 'chegar') + 0.35, out: T_M1 - 0.45 });
  // ... fundo, hook, logo, cursor e tela final como no exemplo irisac-003
}
setup(CONTENT, scene);
```

## Onde pôr na tela

As áreas do Reels estão em [style.md](style.md).

- **Topo:** comece os cards em y ≥ 250. O topo de 220 px fica coberto. Na abertura, a cena grande vai abaixo do título (`intro.y` ~560).
- **Base:** termine os cards antes de y 1110, para não encostar na legenda (centrada em y 1180). Nada que precise ser lido fica abaixo de y 1248 (anúncios da Meta e Shorts), nem à direita de x 780 a partir de y 840 (botões do TikTok).
- **Lateral:** use a coluna esquerda (x 40–590; x 120–590 quando os destinos incluem anúncio da Meta ou TikTok, que cobrem as laterais: passe `x: 120` explicitamente, os padrões das cenas continuam em x 40–44), longe do rosto e da coluna de botões (x ≥ 940, y 1000–1500). Se o apresentador estiver à esquerda, ponha a cena à direita com `x` ~560 e `exit: 'right'`.
- **Altura:** cards altos, como o fluxograma (745 px) e o explorador (~470 px em escala 1), ocupam a coluna inteira. Não empilhe outro card embaixo; use um chip.
- **Capa:** o quadro 0 é a capa. Para a cena aparecer nele, não passe `in` e use `intro`.
- **Encaixe automático:** com `"scenes": {"fitSafe": true}` no `edit.json`, o estágio de overlay carrega `verticalad/renderer/fitsafe.js`, e cada card posicionado pela biblioteca (todas as cenas, menos o `chip`) vai para a maior caixa livre na altura dele, nos destinos do edit: desce para baixo da faixa de cima, sobe para cima da faixa de baixo e entra no intervalo livre entre as margens laterais e as colunas de botões, encolhendo só quando não cabe. Vale para a posição de coluna e para a de `intro`; a entrada e a saída animam em volta da posição encaixada. A conta usa a caixa do próprio card (`offsetWidth` × `offsetHeight`); o que sai dele (um balão, um toque) não conta. Sem o campo, nada muda. A prévia mostra a mesma conta para quem não usa o encaixe: «maior caixa permitida em y 860–1240: x 120–780».

## Tela final

O `#eBtn` tem largura automática: mínimo de 500 px, 24 px de respiro nas laterais e texto sem quebra. O `engine.js` o recentraliza em x 540 a cada quadro. Rótulos que cabem nos 500 px saem idênticos aos dos vídeos aprovados. Rótulos longos, como "Solicite um diagnóstico" ou "Conte onde a exceção trava", alargam o botão em vez de quebrar a linha. Timelines antigos que fixam `left`/`width` (AtomX, Shiva Labs) continuam iguais.
