# Marca em movimento: gesto, fundo e assinatura

Cada marca tem um jeito de se mover. A identidade (de onde vêm os números, o que cada manual manda)
está em [`docs/planos/identidade-animacao-lotus.md`](../../../docs/planos/identidade-animacao-lotus.md); aqui fica como
usar no documento.

Conteúdo:

- [Gesto da marca](#gesto-da-marca)
- [Superfícies](#superfícies)
- [`basic.block` v2](#basicblock-v2)
- [`texture.brand-ground` v1](#texturebrand-ground-v1)
- [`brand.sign-off` v1](#brandsign-off-v1)
- [Ver um gesto em vídeo](#ver-um-gesto-em-vídeo)

## Gesto da marca

O elemento novo lê a marca do documento (`"brand"`) e se move sozinho. **Nenhuma prop pede curva,
percurso ou mola**: trocar a marca do documento troca o movimento da peça inteira.

| Marca | Trajetória (`gesture.path`) | Ordem das partes |
|---|---|---|
| `lotus` | `radial`: de cada lado para o centro | de fora para dentro |
| `pixel` | `cell`: uma célula de 72 px, reta | de leitura |
| `cygana` | `mask`: a parte não anda, uma máscara redonda abre | do foco para fora |
| `atomx` | `elbow`: por uma linha com cotovelo de 45° | de leitura |
| `shiva-labs` | `drop`: curta, de cima para baixo | meio, esquerda, direita |
| `irisac` | `arc`: em curva, de lados alternados | de leitura |

- Uma parte aparece por corte no começo do movimento dela e já está inteira; nada entra por
  transparência. Na saída, algumas marcas somem em fade.
- Os números (tempo, curva, percurso, intervalo, saída) e a aparência (textura do fundo, canto dos
  cards, forma da pílula, peso do título, cores de cada superfície) ficam em
  `animation/src/brand/<marca>.ts`, em `motion`, `gesture`, `look` e `surfaces`. Mudar ali muda todos os
  elementos.
- Os elementos publicados antes do gesto (`basic.title-card`, `text.number-badge`,
  `label.speed-badge`, `ui.cta-end-card`, `flow.handoff`) usam a constante congelada `MOTION_V1`.

## Superfícies

Uma superfície é um fundo do kit com as cores que se leem nele: tinta, tinta secundária, destaque,
contorno, trilho, card e as tintas dele, segundo tom (`plane`), sombra dura (`shadow`), bloco cheio, forma da
palavra-chave (`keyword`), pílula da legenda por fase, textura, brilho e versão do logotipo. A cena tem uma: a
da camada `texture.brand-ground` que está por cima (`surface`). Sem fundo da marca, vale `dark`.

- `dark` existe em toda marca; pedir uma que o kit não traz
  é recusada na validação (`props.enum.invalid`) com a lista das que existem.
| Marca | Além de `dark` |
|---|---|
| `pixel` | `accent` (mesa vermelha), `mat` (tapete preto), `light` (prancheta branca) |
| `cygana` | `light` (dentro da luz) |
| `atomx` | `gray` (parede da sala técnica), `light` (planta) |
| `shiva-labs` | `light` (bancada), `blanket` (manta preta) |
| `irisac` | `accent` (sala rosa, tinta preta), `light` (sala branca) |
| `lotus` | `folds` (mesa com as quatro abas; a pílula tem anel branco) |

- Dentro de um card, use `card.ink`, `card.inkSoft` e `card.accent`: na mesa vermelha a tinta é branca e o
  card também.
- Peça que desenhava branco ou cinza fixo segue o fundo na versão nova. Em documento novo, use estas e não declare a cor:
  `data.line-chart` v2, `label.chip` v3, `label.speed-badge` v3, `text.number-badge` v2, `text.selection-box` v2,
  `ui.cta-end-card` v3, `ui.menu-cursor` v2, `ui.reaction-mascot` v3, `ui.terminal` v2 e, com a prop `surface`,
  `data-sound.metric` e `data-sound.sequence` v3. No escuro desenham o mesmo que antes. Exemplos:
  `animation/examples/surface-ink-demo.json` e `animation/examples/data-sound-surface-demo.json`.
- Sem cor declarada, a forma cheia usa o destaque que aparece no fundo (a tinta, quando o fundo já é a cor da marca) e o
  texto dela é branco ou preto, o que contrastar mais. Janela de terminal e menu continuam escuros em todo fundo.
- Par proibido não entra no kit: `animation/tests/surfaces.test.ts` mede cada tinta no fundo, no segundo
  tom e no card. Vermelho direto no cinza da AtomX (1,43) só com contorno branco.
- Os tokens `bg`, `fg`, `lightGray`, `muted`, `gray600`, `graphite` e `accentHi` seguem a superfície:
  `"color": "fg"` é branco no escuro e escuro no claro. `accent`, `facet`, `data.*` e `#RRGGBB` são a
  mesma cor em qualquer uma.
- A superfície vale para cenas de camadas. Template pinta o próprio fundo e continua no escuro.
- Elemento novo lê `useSurface()` (papéis já em `#RRGGBB`) ou os tokens acima, nunca branco, rosa ou
  `rgba(255,…)` fixos.
- O lint de layout mede o contraste nos pixels atrás do texto, então vale para qualquer superfície.

## `basic.block` v2

Retângulo cheio com o gesto. É o bloco vermelho do passo atual da Pixel e o retângulo cinza do teste de
aceite dos gestos.

```json
{ "element": { "id": "basic.block", "version": 2 },
  "props": { "x": 290, "y": 400, "width": 500, "height": 220, "color": "accent", "index": 0, "count": 3 } }
```

`index` e `count` dizem qual parte do grupo este bloco é: a marca decide a ordem e o intervalo. `exit`
faz o bloco sair com o gesto no fim da camada; sem ele, fica até o corte.

A v2 acrescenta `still` (parado do primeiro ao último quadro) e `corners` (`all`, `top`, `bottom`, `left`, `right`, `none`:
quais cantos são redondos), para emendar dois blocos numa barra só. Nela, o bloco da Lotus Squad vem do lado em que está no
grupo (as camadas `basic.block` da cena com o mesmo `count`), não do lado que o `index` daria.

## `texture.brand-ground` v1

Fundo de cena da marca, no lugar do PNG de fundo. Pinta o quadro inteiro: ponha em `z: 0`.

| Prop | Padrão | Uso |
|---|---|---|
| `surface` | `dark` | superfície da cena inteira (acima) |
| `pattern` | `brand` | `grid` (72 px), `paths` (trajetos com 45°), `curves` (curvas que se aproximam), `desk` (módulos de mesa), `bench` (bancada em diagonal) ou `none`; `brand` segue a superfície |
| `glowCorner` | `brand` | canto do brilho; escolha o mais longe do texto. `none` apaga |
| `glowRadius`, `glowAlpha`, `glowColor` | da marca | `glowAlpha` até 0,3 |
| `drift` | 60 | quanto o brilho anda para o centro ao longo da camada, em px |
| `cells` | — | células da grade que acendem (`column` 0 a 14, `row` 0 a 26, `at` em quadros; na tela deitada, 0 a 25 e 0 a 14, com a coluna 0 em x 24) onde o próximo item entra |

## `brand.sign-off` v1

O fecho. O logotipo aprovado do kit entra por corte seco, inteiro, e fica parado; `slogan` entra 6
quadros depois e `site` 10 quadros depois, com o gesto. Não há prop de cor, opacidade, giro ou efeito.

```json
{ "element": { "id": "brand.sign-off", "version": 1 },
  "props": { "slogan": "Pequenos detalhes, grandes soluções", "site": "lotussquad.com/pixel" } }
```

- A versão do logotipo é a da superfície da cena.
- `logo: "symbol"` usa o símbolo isolado. O desenho vem de `animation/src/brand/logos.data.ts`, gerado
  dos SVG do kit por `node scripts/build-brand-logos.ts`.
- Marca sem logotipo em vetor no repositório (a `lotus`) falha com `runtime.render_failed`: o nome
  escrito com a fonte não substitui o logotipo.
- Dura de 45 a 75 quadros no orgânico. A peça pode terminar no auge, sem fecho.
- Na tela deitada, o logotipo fica à esquerda e a frase e o site à direita, com o conjunto centrado (`y` 480), por até 600
  quadros.

## Ver um gesto em vídeo

`npm run render:example -- examples/gesture-demo.json --out <arquivo.mp4> --brand <marca>` (em
`animation/`) renderiza os três retângulos cinza na marca pedida, pela fila da máquina, em rascunho.
Qualquer exemplo serve no lugar de `gesture-demo.json`. `--hashes <arquivo.json>` guarda o hash de cada quadro: dois
renders iguais provam que o elemento se repete na GPU.
