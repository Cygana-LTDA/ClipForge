# Fórmula em TeX: `text.formula-block` v2

O elemento desenha uma fórmula com o KaTeX, como texto do DOM (o lint mede cada
termo), por partes: cada item de `terms[]` entra depois do anterior e pode
ganhar a cor de destaque. Vale como camada de uma cena `layers`, sobre qualquer
fundo ou em `overlay`. As props, com padrões e limites, estão no manifesto.

## Dividir em termos

- Um termo é um TeX completo. Uma fração, raiz ou par `\left…\right` não se
  divide entre termos; `x =` e `= 1` podem ficar sozinhos.
- O espaço entre termos é o que o TeX daria à fórmula inteira: não escreva
  `\,` para compensar a divisão.
- Sem `at`, o termo entra `staggerFrames` depois do anterior. O termo que ainda
  não entrou guarda o lugar, então nada se move na tela.
- `emphasisAt` leva o termo à `emphasisColor` em 8 quadros; `emphasisEnd` volta.
- `newLine: true` começa outra linha. O elemento não quebra linha sozinho.
- Na v2, a linha que não cabe em `maxWidth` (sem valor, o que sobra até as margens) encolhe até caber, nunca abaixo de 40 px.
  Se ainda assim o lint acusar área segura, divida em linhas. A v1 não encolhe.

```json
{ "terms": [
  { "tex": "a^2 + b^2" },
  { "tex": "=" },
  { "tex": "c^2", "emphasisAt": 60 }
] }
```

## TeX aceito

A lista fechada de comandos está em `docs/index.html#animacao-validacao`
(`props.tex.invalid`). Trocas comuns:

| Recusado | Escreva |
|---|---|
| `\frac12`, `\sqrt x` | `\frac{1}{2}`, `\sqrt{x}` |
| `x^\frac{a}{b}` | `x^{\frac{a}{b}}` |
| `50%` | `50\%` |
| `$x$` | `x` |
| `são` | `\text{são}` |
| `\color{red} x` | outro termo, com a prop `color` |

Vírgula decimal: `3{,}14`; sem as chaves o TeX a trata como separador e abre um
espaço. Matrizes, sistemas e `\underbrace` não são aceitos.

## Fontes do KaTeX

O usuário autorizou `katex@0.19.1` em 21/12/2026. As fontes são os arquivos
`dist/fonts/*.woff2` do pacote, sem alteração, em `animation/fonts/katex/`, sob
a SIL OFL 1.1 (`OFL.txt`, com o aviso de copyright lido dos próprios arquivos).
Toda marca as declara com `MATH_FONTS` (`animation/src/brand/math-fonts.ts`),
no fim de `fonts`, e `MATH_FONT_USES` no guia.

| Token | Arquivo | SHA-256 |
|---|---|---|
| `math.main` | `KaTeX_Main-Regular.woff2` | `c2342cd8b869e01752a9321dc17213fc40d4d04c79688c1d43f2cf316abd7866` |
| `math.bold` | `KaTeX_Main-Bold.woff2` | `0f60d1b897938ec918c8ce073092411baf9438f6739465693ff18b0f9d20b021` |
| `math.italic` | `KaTeX_Math-Italic.woff2` | `7af58c5ec8f132a2ddde9027c6d7814decce4d3b822a11192a42a20e2e973264` |
| `math.ams` | `KaTeX_AMS-Regular.woff2` | `0cdd387c9590a1a9f9794560022dbb59654a7d86f187aa0c81495ad42d3a7308` |
| `math.caligraphic` | `KaTeX_Caligraphic-Regular.woff2` | `5d53e70ad607c2352162dec9e0923fb54ecdafaccbf604cd8dcf7d00facb989b` |
| `math.size1` | `KaTeX_Size1-Regular.woff2` | `6b47c40166b6dbe21a5dfca7718413f2147fd2399be1ba605d8ad39cedf25dfe` |
| `math.size2` | `KaTeX_Size2-Regular.woff2` | `d04c54219f9eaec6d4d4fd42dfb28785975a4794d6b2fc71e566b9cd6db842dd` |
| `math.size3` | `KaTeX_Size3-Regular.woff2` | `73d591271b1604960cb10bb90fee021670af7297017e0e98480b332d11f51995` |
| `math.size4` | `KaTeX_Size4-Regular.woff2` | `a4af7d414440a1c1790825cfb700cf9cf43b0f2c4b04f0ebc523011ad9853ec0` |

## Mudar a gramática ou a versão do KaTeX

- Comando novo: `animation/src/validate/tex.ts`, o gêmeo
  `backend/src/ClipForge.Core/Animation/AnimationTex.cs`,
  `animation/fixtures/tex/cases.json` e a linha de `#animacao-validacao`. O
  `tests/tex.test.ts` falha se o KaTeX não desenhar o que a gramática aceita.
- Tirar um comando invalidaria documentos salvos: não tire.
- KaTeX novo: `npm run build:katex-css`, hashes das fontes, a suíte dourada
  `text-formula-block`. Se um quadro mudar, é versão 2 do elemento.
