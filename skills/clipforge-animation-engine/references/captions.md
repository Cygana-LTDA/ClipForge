# Legendas: `text.caption` e as legendas dos templates

Conteúdo:

- [De onde vem o tempo](#de-onde-vem-o-tempo)
- [Modos](#modos)
- [Props (`text.caption` e o objeto `caption` dos templates)](#props-textcaption-e-o-objeto-caption-dos-templates)
- [Agrupamento (regras puras, testadas)](#agrupamento-regras-puras-testadas)
- [Lint e determinismo](#lint-e-determinismo)
- ["Narração não cabe na cena"](#narração-não-cabe-na-cena)
- [Exemplo](#exemplo)

Um único componente de legenda, sincronizado pelas palavras da transcrição da
narração (`docs/index.html#animacao-legendas`). Ele aparece como elemento
(`text.caption`, numa cena `layers`; **peça nova usa a v7**) e embutido nos templates (o
`tech-stage.scene` usa o modo `progressive`). Código em
`animation/src/elements/text/caption/`.

## De onde vem o tempo

- As palavras são as de `composition.words`: índice, texto, `startFrame` (piso
  do início) e `endFrame` (teto do fim, no mínimo `startFrame + 1`), resolvidas
  pelo validador a partir da revisão de transcrição de `audio.narration`. É a
  autoridade temporal do projeto.
- O documento **nunca** traz segundos nem quadros de palavra. A legenda mostra o que
  o Whisper ouviu no áudio gerado, e `audio.narration.captionFixes` troca o texto de uma
  palavra ou a esconde, pelo índice, sem mexer no tempo
  ([`document-contract.md`](document-contract.md)). Vale em toda legenda do documento.
- `text.caption` tem `durationRule: fromWords`: como camada, exige
  `audio.narration` (sem narração é `duration_rule.violation`). Num template,
  sem narração a legenda simplesmente não aparece.

## Modos

| Modo | Visual | Palavras por troca | Posição padrão (centro do bloco) |
|---|---|---|---|
| `punch` | 1 palavra branca heavy (900) com contorno preto duro e sombra; palavra-chave em `accentHi` (até a v4, amarela); caixa alta; entra com pop | 1 (2 quando as duas são curtas demais) | y 1220 |
| `progressive` | 1–4 palavras bold (800) no topo; as já ditas em branco, as por dizer em cinza (`upcomingColor`, `#707070`); a palavra-chave ganha SelectionBox na cor `accent` quando é dita | até 4 | y 370 |
| `pill` | 2–5 palavras bold brancas; a palavra-chave ganha um pill (`accent`) com pop quando é dita | até 5 | y 1220 |
| `minimal` | 1–2 palavras finas (300), minúsculas, sem caixa e sem sombra; palavra-chave em `accentHi` (até a v4, amarela) | até 2 | y 1250 |

### Da v2 em diante: `phrase`, `window` e a pílula por fase

| Uso | Visual | Palavras por troca |
|---|---|---|
| `mode: "phrase"` | texto na cor `color`, sem caixa e sem destaque | até 4 |
| `mode: "pill"` com `tone: "problem"` ou `"solution"` | o bloco inteiro na pílula da fase | até 3 |
| `mode: "window"` | texto dentro de uma janela de desktop, com as `keywords` na cor de destaque do card | até 5 |

`phrase` e a pílula usam a fonte e o peso de título da marca, até 64 px; o bloco que não cabe em uma linha de 44 px
vai para duas. A posição é a da **régua de anúncio** (x 120 a 780, centro em x 450 e y 1180), que fica livre
em Reels, Meta Ads, TikTok e Shorts ao mesmo tempo. Os outros modos usam a régua orgânica do lint. `x`
(centro, só nestes três) e `y` ajustam; `x: 540` centra no quadro e só serve ao orgânico. As duas réguas:
`docs/index.html#animacao-legendas`.
As cores da pílula vêm da superfície da cena (`caption` em `animation/src/brand/`), então `color`,
`keywordColor` e `keywords` não valem com `tone`. O lint mede o texto contra a pílula; que a pílula se
separe do fundo é conferido nos kits por teste. Os modos da v1 desenham igual na v2.
Troque de tom entre frases, na pausa: a camada que começa no meio de uma frase corta o bloco («chega até a» | «mesa»).

A janela (`window`) tem sempre 660 × 208 px, centro em y 1144, e entra uma vez, com a primeira palavra: depois só as
palavras mudam. Numa pausa ficam as últimas, para ela não aparecer vazia, e ela sai com a última. O texto
vai a 56 px, em até duas linhas. `keywordColor` troca a cor das palavras-chave.
Exemplo: `animation/examples/caption-window-demo.json`.

**Posição.** As referências virais põem `punch`, `pill` e `minimal` em 69–78%
da altura (y 1325–1500). O lint avisa legenda abaixo de y 1460
(`lint.safe_area.conservative`, papel `caption`; era y 1300 até 15/12/2026).
Os padrões continuam em 64–65% (y 1220–1250, sem aviso; mudar o padrão mudaria
os quadros de revisões salvas). Use `y` para ir à altura das referências: sem
aviso enquanto o bloco termina até y 1460, só aviso abaixo disso, e nunca passe
de 1560 (a margem mínima de 1580 bloqueia). O bloco fica entre
recuos de 200 px dos dois lados (margem conservadora direita espelhada).

**Na tela deitada**, todo modo fica no meio da faixa da legenda (x 336–1584, y 728–928; `y` padrão 828), em até duas linhas, com
56 px ou mais. Tamanho padrão: `punch` 124, `minimal` 72, `progressive`, `pill` e `phrase` 68, `window` 64. O agrupamento e o
tempo são os da vertical.

## Props (`text.caption` e o objeto `caption` dos templates)

| Prop | Tipo | Padrão | Uso |
|---|---|---|---|
| `mode` | enum | `punch` (elemento) / `progressive` (tech-stage, que aceita `progressive` ou `none`) | Modo. |
| `keywords` | lista de inteiros (0–99999, até 32) | — | **Índices** das palavras destacadas. |
| `maxWords` | inteiro 1–5 | do modo | Máximo de palavras por troca. |
| `y` | inteiro 160–1560 | do modo | Centro vertical do bloco. |
| `textCase` | `auto`, `upper`, `lower`, `none` | `auto` | `auto`: caixa alta no `punch`, minúsculas no `minimal`, como foi dito nos outros. |
| `color` | cor | `fg` | Texto. |
| `keywordColor` | cor | do modo | `punch`/`minimal`: cor da palavra; `pill`: fundo do pill (com cor clara, escolha também `keywordTextColor`); `progressive`: cor da SelectionBox. |
| `keywordTextColor` | cor | a de `color` | Só na v6, na `pill` sem `tone`: as letras da palavra-chave dentro do destaque. |
| `over` | `light` ou `dark` | — | Só na v7: [o que está atrás da legenda](#sobre-imagem-clara-faixa-e-trecho-próprio-v7). |
| `bandColor` | cor | — | Só na v7: faixa atrás do bloco. |
| `fromWord`, `toWord` | inteiro 0–99999 | — | Só na v7: a primeira e a última palavra que esta legenda mostra. |
| `upcomingColor` | cor | `#707070` | Palavras por dizer no `progressive` (3,9:1 sobre o preto, acima do mínimo de texto grande). |
| `blocks` | lista de `{ from, words }` (até 64; `words` 1–8) | — | Só na v5 e nos templates que a seguem: blocos com exatamente essas palavras. |
| `size` | inteiro 24–160 | do modo | Tamanho da fonte; no `punch` é o máximo (a palavra encolhe para caber, até 56 px). |

### Palavras-chave por índice

Marque a palavra pelo **índice da transcrição**, não pelo texto: o índice
continua valendo com pontuação ou maiúsculas diferentes, e o tempo continua o
da transcrição. Para achar o índice, leia as palavras da revisão de
transcrição (a composição resolvida devolve `words[]` com `index` e `text`).
Índice que não aparece na janela da legenda (ou fora da transcrição) não marca
nada: o validador não compara uma prop com a transcrição, então confira pelo
PNG do quadro.

## Agrupamento (regras puras, testadas)

`animation/src/elements/text/caption/chunks.ts`, testes em
`animation/tests/captions.test.ts`:

1. **Janela.** A legenda mostra as palavras cujo quadro do meio cai na janela
   do contêiner (a cena, no template; a camada, no elemento). Uma palavra que
   cruza um corte aparece numa só cena: a que guarda a maior parte dela.
2. **Quebra.** Um bloco fecha antes de uma palavra quando já tem `maxWords`
   palavras, quando a anterior termina oração (`. , ; : ! ? …`, inclusive
   seguida de aspas ou parêntese), quando há pausa de 6 quadros (0,2 s) ou
   mais, ou quando o bloco passaria de 24 quadros (0,8 s) do início da
   primeira palavra ao fim da última.
3. **Mínimo de 0,3 s.** Um bloco que ficaria menos de 9 quadros na tela se
   junta ao seguinte, se não houver fim de oração entre eles e o total couber
   no limite do modo (no `punch`, até 2 palavras).
4. **Na tela.** O bloco entra no primeiro quadro da primeira palavra (o tempo
   nunca é deslocado) e sai quando o próximo entra, mas no máximo 6 quadros
   depois da última palavra (silêncio limpa a tela). Fica pelo menos 9
   quadros, e um vazio de menos de 4 quadros entre dois blocos é preenchido
   pelo anterior.
5. **Palavra de duração zero.** O Whisper pode devolver início = fim (no E2E
   da F4, "Engineers" 6,04–6,04 s). A palavra ocupa um quadro (fim =
   `max(teto(fim), início + 1)`, a mesma regra dos validadores) e é agrupada
   como as outras. Se dois blocos fossem entrar no mesmo quadro (a palavra
   seguinte começa nesse quadro e a regra 3 não junta por limite ou fim de
   oração), eles se juntam mesmo passando do limite: senão o primeiro bloco
   não teria nenhum quadro na tela e as palavras dele sumiriam. Fixture
   compartilhada: `animation/fixtures/transcripts/narration-zero-length.*`.

### Quebra escolhida por trecho, inglês e cor da marca (v5)

A quebra automática pode passar de `maxWords` para não deixar uma palavra curta solta: pedir 2 ainda dá «ter uma
cópia». Quando um trecho precisa de outro corte, escolha-o em `blocks`:

```json
{ "mode": "pill", "tone": "problem", "maxWords": 2, "blocks": [{ "from": 0, "words": 2 }, { "from": 2, "words": 1 }] }
```

Cada item é um bloco com exatamente `words` palavras a partir do índice `from`, sem limite de tempo nem junção com o
vizinho; o resto da fala segue a quebra automática. De dois itens que se cruzam vale o que começa depois. O bloco curto
demais para ler e o comprido demais para a linha são escolha do autor: olhe o quadro e o `lint:example`.

A v5 também separa o inglês por sujeito, auxiliar e verbo («so you can sleep» em vez de «night so you | can sleep»); o
pt-BR sai como na v3. O destaque sem `keywordColor` é a cor da marca. Sobre B-roll claro ou quente, `accentHi` pode ficar
sem contraste: aumente `broll.dim` ou declare `keywordColor`. Exemplo: `animation/examples/caption-blocks-demo.json`.

### Sobre imagem clara, faixa e trecho próprio (v7)

Tudo opcional: sem estes campos, a v7 desenha como a v6.

- `over: "light"` tira a letra escura, o destaque e o contorno claro da paleta da marca, para ler sobre imagem
  clara; `over: "dark"` faz o contrário. As cores que você escrever continuam valendo. O sistema não olha a imagem:
  a escolha é sua.
- `bandColor` põe uma faixa atrás de cada bloco, para imagem de contraste misturado. A letra é a de `color` ou de
  `over`; a faixa não escolhe letra. Com a faixa na mesma cor do destaque da `pill` (`accent`), o destaque some: troque
  `keywordColor`. Não vale na pílula com `tone` nem em `window`, que já têm fundo.
- `fromWord` e `toWord` limitam as palavras, incluídas as duas pontas, dentro da janela da cena. Servem para a legenda
  do template começar depois do título ou parar antes do fim. Se nenhuma palavra sobrar, a legenda não aparece.

Exemplo: `animation/examples/caption-ground-demo.json` (`node tests/golden/run.ts --suite caption-ground`).

### Alinhada ao título (v4)

A v4 é a v3 com `align`. Com `left`, em `phrase` e na pílula com fase, cada bloco começa na borda esquerda da faixa de
660 px: x 120 sem `x`. É a legenda de anúncio das cenas com personagem (`elements-perspective.md`).

### Blocos que fecham um sentido (v3)

A v3 tem as props e o desenho da v2 e troca só a regra 2 (`sense.ts`): «Ter uma | cópia não | basta» vira
«Ter uma cópia | não basta». Ela corta sempre na pontuação e, dentro da oração, escolhe o conjunto de cortes
mais barato:

- termina em artigo, preposição ou conjunção só quando nenhum outro corte cabe; evita terminar em negação,
  possessivo, sujeito, auxiliar ou número («3 cópias»);
- prefere cortar numa pausa da fala; 0,5 s ou mais corta sempre, a não ser depois de uma palavra de ligação;
- respeita `maxWords`, com uma palavra a mais (duas, se `maxWords` for 1 ou 2) quando ela é de ligação, 40
  caracteres (16 no `punch`) e 1,5 s de fala por bloco;
- evita palavra sozinha e bloco com menos de 0,5 s na tela.

As listas de palavras são uma só para pt-BR e inglês. A v1 e a v2 não mudaram: para usar a regra nova num
documento que já existe, troque a versão do elemento e confira os quadros. A legenda
embutida segue a v7 na versão mais nova de cada template (v4 de `tech-stage.scene`, `dev-board.scene` e `flow.handoff`; v3 e v4 dos outros), a v5 na anterior a ela e a regra 2 na v1.

O resultado é uma troca a cada 0,3–1 s (§7), salvo uma palavra sozinha mais
longa que isso e os blocos da v3, que chegam a 1,5 s. Pontuação de borda (`, . ; : …`) some do texto desenhado;
`?` e `!` ficam.

## Lint e determinismo

- Cada palavra é uma caixa de texto marcada (`data-cf-role="caption"`,
  `data-cf-text` = `/mode` ou `/caption/mode`, `data-cf-place` = `/y`), então o
  contraste é medido em cada cor (branco, cinza por dizer, pill).
- Sombras de texto sem blur e o `minimal` sem sombra: sombra borrada (e
  gradiente) saíam diferentes conforme o quadro desenhado antes no
  chrome-headless-shell, e o render duplo precisa dar o mesmo hash.

## "Narração não cabe na cena"

Regra estática dos dois validadores (`scene.narration.does_not_fit`, erro):
o fim de cada cena, menos a última, não pode cair no meio de uma palavra com
mais de 3 quadros dela de cada lado do corte. Cenas por palavras cabem por
construção; o caso típico é uma cena por `durationFrames` entre cenas
narradas. Correção em [`document-contract.md`](document-contract.md).

## Exemplo

`animation/examples/caption-modes-demo.json` (v2): uma cena por modo, narrada
pela transcrição de teste das fixtures, com os elementos tech como camadas.
Quadros dourados: `node tests/golden/run.ts --suite caption-modes`.
