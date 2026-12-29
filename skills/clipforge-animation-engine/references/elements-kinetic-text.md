# Texto cinético

Cinco elementos de texto que se movem por palavra ou por letra. Fonte, peso, curva, percurso e cor de
destaque vêm da marca do documento ([`elements-brand.md`](elements-brand.md)). Exemplo com os cinco:
`animation/examples/kinetic-text-demo.json` (suíte dourada `kinetic-text`).

| Elemento | Para quê | O que se move |
|---|---|---|
| `text.word-rotate` v1 | uma frase que serve a várias palavras («A gente cuida do seu ___») | só a palavra; a frase fica |
| `text.kinetic-word-stack` v2 | gancho de duas a cinco palavras empilhadas | cada palavra entra com o gesto |
| `text.char-scramble` v1 | dúvida que vira resposta («Chega de adivinhações») | letras trocam até assentar, na ordem de leitura |
| `text.per-letter-scatter` v1 | peças soltas que se montam («Você sabe o nome dessa peça?») | letras vêm de fora do lugar |
| `text.marker-highlight` v2 | um trecho de uma frase já inteira na tela | uma faixa cheia cresce atrás do trecho |

`text.scene-title` v1 é o título parado da cena, legível no quadro 0, com **uma** palavra-chave entre
`[[ ]]`. A forma dela vem da superfície: tecla (Pixel), corte inclinado (Shiva Labs), etiqueta de cabo
(AtomX), pílula (IRISAC no rosa) ou só a cor. `keywordAt` ou `cueWord` faz a palavra entrar depois, com o
gesto, dentro do lugar guardado. Exemplo: `animation/examples/scene-title-demo.json`. A v2 tem `area`: com `ad`, a coluna vai
de x 120 a 780, livre em anúncio (use `top` 288 ou maior); sem ela, o desenho é o da v1. A v3 tem `keywordColor` e
`keywordTextColor`: a cor da palavra-chave (ou da forma atrás dela) e a da letra sobre essa forma.

`text.acronym-reveal` v1 abre uma sigla (AtomX, CFTV): ela está inteira no quadro 0, em `openAt` as letras descem para
uma linha cada e um traço liga cada uma à palavra (`items`, com `letter` e `word`). `cueWords` diz quando cada palavra
entra. A ordem das palavras tem de se ler de cima para baixo. Exemplo: `animation/examples/acronym-demo.json`.

`text.title-pop` v1 é uma fala curta que surge inteira, de `from` (0,9) ao tamanho dela com a mola da marca, num balão
que cresce do rabicho (`tail`: lado de quem fala) ou solta (`shape: "none"`). É o primeiro «oi» da IRISAC; não serve
de entrada para todo título. Exemplo: `animation/examples/title-pop-demo.json`.

Regras que valem para os cinco:

- **O tamanho pedido é o máximo.** O elemento mede as letras numa tabela gerada da fonte do kit e
  diminui até a linha mais longa caber na área segura. Letra fora da tabela falha o quadro.
  `node scripts/build-glyph-advances.ts` mede as letras de novo: rode quando a fonte ou o peso do título de uma marca mudar.
- **Tempo pela narração.** `cueWords` (ou `cueWord`) recebe índices da transcrição, um por parte. Índice
  que não existe ou lista de outro tamanho falha: tempo adivinhado se afasta da fala sem ninguém notar.
- **Destaque é um por frase**, e a cor dele sai da superfície da cena.
- `align: "left"` usa a largura toda (810 px a partir de 70); `center` fica no meio do quadro com 680 px.

Uso de cada um:

- `word-rotate`: ponha a palavra mais importante primeiro (ela está inteira no quadro 0) e a que resume
  por último. `hold` não desce de 15 quadros.
- `kinetic-word-stack`: `exit` faz a pilha sair com o gesto no fim da camada; sem ele, corte seco.
- `char-scramble`: `settleAt` é quanto a dúvida dura. Frase ilegível no quadro 0 não serve de gancho:
  use depois de um texto lido, ou com `settleAt: 0`.
- `per-letter-scatter`: também começa ilegível. As letras não saem da coluna de texto.
- `marker-highlight` v2: respeita a quebra de linha e o espaço que não quebra (U+00A0) escritos em `text`; a v1 os ignora.
- `kinetic-word-stack` v2: `x` diz onde a pilha se apoia, e a palavra que entra de lado não passa da margem conservadora.
- `marker-highlight`: marque o trecho com `[[ ]]`. Cada palavra passa para a tinta do bloco quando a
  faixa cobre a metade dela, e assim lê também em fundo claro.

**Na tela deitada**, o texto solto usa a coluna de x 140 a 1720 (à esquerda) ou de 200 a 1720 (ao centro), acima da legenda, e
os títulos quebram em até duas linhas de largura parecida. `text.kinetic-word-stack` põe as palavras lado a lado;
`text.word-rotate` põe frase e palavra na mesma linha enquanto a letra tiver 88 px ou mais; `text.acronym-reveal` abre em duas
colunas a partir de quatro letras. Exemplo: `animation/examples/horizontal-text-demo.json`.
