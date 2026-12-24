# Elementos que desenham outra camada

Revelar, mover, dividir, emoldurar ou pulsar: o elemento não tem conteúdo próprio, ele **aponta outra camada da mesma
cena pelo id**, e a camada passa a ser desenhada dentro dele. As camadas
continuam numa lista só. Como o runtime faz isso: `docs/index.html#animacao-runtime`.

| Elemento | Para quê | Exemplo |
|---|---|---|
| `motion.clip-wipe` v1 | uma camada aparece por um círculo que abre ou por uma frente a 45° | `animation/examples/reveal-demo.json` |
| `motion.zoom-pulse` v1 | uma camada cresce um pouco e volta, num golpe | `animation/examples/reveal-demo.json` |
| `motion.move` v1 | uma camada anda, cresce, gira ou muda de opacidade, com pontos e curvas | `animation/examples/move-demo.json`, `rhythm-demo.json` |
| `ui.window-frame` v1 | janela ou navegador em volta de uma camada | `animation/examples/frames-demo.json` |
| `layout.split-screen` v1 | duas camadas separadas por uma linha que pode andar | `animation/examples/frames-demo.json` |

Regras que valem para todos:

- **O id é o `id` da camada**, no mesmo `scenes[].layers[]`. A validação recusa um id fora da cena ou o
  da própria camada (`props.layer_ref.not_found`). Recusa também camadas que se hospedam em
  círculo enquanto estão na tela juntas (`props.layer_ref.cycle`).
- A camada apontada guarda **o tempo dela** (`startFrame` e `endFrame`) e as coordenadas do quadro. Enquanto o
  hospedeiro está na tela ela só aparece dentro dele, na altura (`z`) dele; fora desse trecho, volta a ser uma camada comum.
- Uma camada por área. Para revelar um texto **com** fundo, aponte o fundo e ponha o texto numa camada comum que
  começa quando a revelação termina.
- Tempo pela narração: `cueWord` (ou `cueWords`), com o índice da palavra na transcrição; em `motion.move`, um ponto com `word`.
- Texto apontado continua no lint: ele é medido dentro do recorte.

## `motion.clip-wipe` v1

`content` é a camada revelada; o que está embaixo não muda. `shape: "circle"` abre do foco `x`, `y`;
`shape: "band"` entra pelo canto de cima à esquerda. A borda é sempre nítida, com contorno de `edgeWidth` px na cor
de linha da superfície (`edgeColor` troca). No quadro da palavra já aparece um pedaço.

Cygana: círculo, 16 quadros, contorno de 5 px. AtomX: faixa, 20 quadros. Para trocar a cena inteira use a
transição de entrada `wipe` ([`document-contract.md`](document-contract.md)); este elemento é para antes e depois
**dentro** de uma cena.

## `motion.zoom-pulse` v1

A camada de `content` vai de 1 a `peak` (padrão 1,08) e volta a exatamente 1 em `frames` quadros (padrão 8), a
partir do ponto `x`, `y`. Um pulso por item de `at` ou de `cueWords`, até seis; dois pulsos próximos recomeçam, não
se somam. É o golpe da Shiva Labs no ponto do defeito: um por ideia, nunca de enfeite. Deixe folga até a borda da
área segura: no auge o texto fica 8% maior.

## `motion.move` v1

Muda uma camada inteira no tempo, sem versão nova dela. O que ela já faz sozinha (desenhar-se, contar) continua por dentro.
`x`, `y`, `scale`, `rotation` e `opacity` são **valores animados** (`track`): `{ "value": n }` ou pontos com uma curva
por trecho. Forma, curvas e limites: `docs/index.html#animacao-documento`, «Valor animado».

```json
{ "content": "<id da camada>",
  "x": { "points": [{ "frame": 0, "value": -200, "curve": "speed(0.15,0.55)" }, { "frame": 18, "value": 0 }] },
  "opacity": { "points": [{ "word": 2, "value": 0, "curve": "ease-out" }, { "word": 4, "value": 1 }] } }
```

- `x` e `y` contam do lugar da camada: 0 é onde ela está. Prop ausente não muda nada.
- `frame` conta do início da camada **`motion.move`**, não da cena nem da camada apontada. `word` é o índice na transcrição,
  e a palavra precisa ser dita enquanto o `motion.move` está na tela.
- `pivotX` e `pivotY` são o ponto de onde ela cresce e gira, em px da tela. Sem eles, é o meio da tela: para um ícone fora do
  meio, escreva o centro dele.
- Dê ao `motion.move` o mesmo `startFrame` e `endFrame` da camada. Fora do tempo dele, ela volta a ser desenhada no lugar próprio.
- A camada de fundo é recusada (`props.layer_ref.ground`). Uma camada por `motion.move`.
- O lint mede a camada também nos pontos e nos extremos. Texto pode vir de fora da tela, ou sair para lá, se só passa
  pela borda e para dentro da área segura; parado fora dela, ou devagar demais, é erro. Limites em [`lint.md`](lint.md).

### Ritmo: o que cada curva faz

Ritmo é uma opção para quando o pedido ou o canal quer. Não é o padrão nem regra de estilo: sem `curve`, o
movimento é reto, e uma camada sem `motion.move` fica como sempre foi. Os trechos abaixo são ponto de partida.

| Para | `points` |
|---|---|
| Entrar rápido e frear | `x`: `{ "frame": 0, "value": -900, "curve": "speed(0.1,0.35)" }, { "frame": 30, "value": 0 }` |
| Crescer com calma nas duas pontas | `scale`: `{ "frame": 0, "value": 0.3, "curve": "speed(0.2,0.5)" }, { "frame": 30, "value": 1 }` |
| Sair acelerando | `x`: `{ "frame": 30, "from": "end", "value": 0, "curve": "speed(0.7,1)" }, { "frame": 0, "from": "end", "value": 800 }` |
| Entrar quando a palavra 3 é dita | `x`: `{ "word": 3, "value": -700, "curve": "ease-out" }, { "word": 5, "value": 0 }` |

`speed(a,b)`: acelera até `a` e começa a frear em `b`, em parte do trecho (0 a 1). Quem sai pela borda precisa ir além dela:
800 px não bastam para uma camada larga. O último ponto cai no último quadro da camada, para ela não parar à vista.

Para ver a posição e a velocidade: `npm run curves` ([`package-and-templates.md`](package-and-templates.md)). O antes e
depois está em `animation/examples/rhythm-demo.json`: as mesmas camadas retas e com ritmo.

## `ui.window-frame` v1

Moldura no estilo dos cards da marca, que entra com o gesto. `content` aparece recortada dentro dela, abaixo da
barra (`bar`: `title`, `browser` ou `none`). A camada continua nas coordenadas do quadro: centralize o conteúdo na
janela, não na tela. As tintas dela são as da superfície da cena, não as do card: numa superfície em que as duas
diferem, ponha um fundo próprio na camada. Duas janelas lado a lado levam `index` e `count`, como as partes de um grupo.

## `layout.split-screen` v1

`first` fica à esquerda (ou em cima) e `second` à direita (ou embaixo), cada uma recortada no lado dela e **sem
mudar de lugar**: a mesma tela em dois estados fica alinhada. A divisa vai de `from` a `to` em `frames` quadros e, com
`joinAt`, encolhe até sumir. O texto de cada lado tem de caber no lado dele durante todo o movimento; com duas frases
largas, use `axis: "horizontal"`. Na tela deitada, com a divisa no meio, o assunto da primeira fica em
x < 960 e o da segunda em x ≥ 960.
