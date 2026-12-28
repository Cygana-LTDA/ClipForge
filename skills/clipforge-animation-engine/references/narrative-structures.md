# Estruturas de cena narrativa (`story.*` v1)

`docs/index.html#animacao-catalogo` ("estruturas de cena"). São quatro templates
pequenos, cada um com as props obrigatórias da sua estrutura, mais um B-roll
opcional, legenda opcional e fundo. Código em `animation/src/templates/story/`.

Props comuns a todos:

| Prop | Padrão | Uso |
|---|---|---|
| `broll` | — | Imagem (Ken Burns) ou vídeo atrás de tudo; veja [`elements-media.md`](elements-media.md). Use `dim` 45–55 para o texto manter o contraste. |
| `caption` | `mode: "none"` | `punch`, `pill` ou `none` (com narração, ligue explicitamente). Legenda em y 1380. A v3 de cada um segue a `text.caption` v7. |
| `background` | `bg` | Fundo atrás do B-roll. |

Os textos usam caixas de 680 px (margens simétricas de 200) e a fonte é decidida
pelo comprimento e pela maior palavra; por isso os limites de `maxChars`.

| Template | Estrutura | Props próprias | Duração |
|---|---|---|---|
| `story.hook-reveal` | **Gancho → Revelação**: a frase-gancho dá lugar à revelação com a palavra-chave em `keywordColor` (v2; sem valor, `accentHi`) | `hook` (até 48, 3 linhas), `reveal` (richText até 48, até 2 `[[ ]]`), `revealAt` (60) | `range` 30–1800 |
| `story.countdown` | **Contagem regressiva / Top N**: selo grande (`text.number-badge`) com a posição, título e detalhe. Uma cena por item | `rank` (até 4), `title` (até 48, 2 linhas), `detail` (até 80) | `range` 30–900 |
| `story.myth-truth` | **Mito × Verdade**: afirmação sob o chip "MITO OU VERDADE?" e o carimbo que bate em `stampAt` | `claim` (até 80), `verdict` (`myth` = FALSO vermelho, `truth` = VERDADE verde), `stampText`, `stampAt` (45), `explanation` (até 72, entra 8 quadros depois) | `range` 45–900 |
| `story.rapid-facts` | **Fatos em sequência rápida**: um bloco por fato, chip "FATO i/n", imagem própria com Ken Burns, corte seco | `facts` (2–8: `text` até 72, `image` opcional) | `perItem` sobre `facts`, 120–240 quadros por fato (as referências usam 5–7 s) |

Na v4, `story.hook-reveal` tem `y` (o meio do texto, 760) e, com `story.myth-truth`, desce ou sobe o que for preciso para a
legenda não ser coberta: a explicação do mito para acima dela.

**Nota de fonte, logotipo ou outra peça por cima.** Ponha `layers` na própria cena de template (v2 do documento), sem refazer o
template em camadas: [`document-contract.md`](document-contract.md#camadas-sobre-um-template).

`revealAt` e `stampAt` contam quadros desde o início da cena. Um valor no
último quadro da cena ou depois (o padrão conta: `stampAt` 45 numa cena de 45
quadros) é erro de validação `template.frame_beyond_scene`, porque a revelação
ou o carimbo nunca apareceria: diminua o valor ou alongue a cena.

## Como compor

Uma peça é uma lista de cenas: por exemplo `story.hook-reveal` → três
`story.countdown` (3, 2, 1) → `story.myth-truth` → `story.rapid-facts`. Cada cena é
independente (corte seco). Com narração, escreva uma cena por trecho da fala com
`wordStart`/`wordEnd` e ligue `caption`. Para outras combinações (por exemplo
legenda `punch` com selo de número), use cena de camadas com `text.number-badge`,
`text.caption` e os elementos de [`elements-media.md`](elements-media.md).

## Exemplo

`animation/examples/narrative-demo.json` (v2, **sem narração**, 27 s):
gancho-revelação, dois itens de Top 3, um mito, uma verdade e dois fatos. Golden
`--suite story`. O B-roll é PLACEHOLDER.
