# Legenda e título na sequência

Tudo aqui é opção. Pergunte ou leia na ficha do canal: há legenda? Com destaque? De que cor e tamanho? Onde? Sem pedido, não acrescente nenhum destes campos.

Conteúdo: [Legenda com o tempo de cada palavra](#legenda-com-o-tempo-de-cada-palavra) · [Destaque e fonte pesada](#destaque-e-fonte-pesada) · [Corrigir o texto sem mexer no tempo](#corrigir-o-texto-sem-mexer-no-tempo) · [Dois jeitos de pôr título](#dois-jeitos-de-pôr-título) · [Na tela deitada](#na-tela-deitada) · [Avisos](#avisos)

## Legenda com o tempo de cada palavra

O trecho vindo de **Original inteiro** entra sem legenda. Para criar, use `word-captions` (na tela, **Montagem → Legendar por palavra**):

```json
{"op": "word-captions", "segmentId": "…", "transcriptRevisionId": "…", "contentHash": "…", "maxWords": 4}
```

- `maxWords` (1 a 12) é obrigatório porque não há tamanho padrão: pergunte quantas palavras por vez.
- `startWordIndex` e `endWordIndex` limitam a um pedaço da fala. `position` (`x`, `y`) vale só para esse pedaço: use para tirar a legenda de cima de um rosto ou de um letreiro.
- Refazer com outro `maxWords` mantém as correções de texto.
- O tempo vem sempre dos índices da transcrição. Nunca escreva um tempo à mão para a palavra.

[Regras](../../../docs/index.html#legenda-por-palavra)

## Destaque e fonte pesada

Vão em `finish-text`, no mesmo trecho:

- `settings.highlight` com `color` e `scale` (1 a 1,5) acende só a palavra falada. Os dois campos são obrigatórios. Sem `highlight`, a legenda fica parada. O espaço para a palavra crescer já fica reservado: a linha não treme e nada encosta. Em troca, quanto maior a escala, mais afastadas ficam as palavras, e a linha pode quebrar antes. Veja um quadro com a palavra mais longa.
- `captionStyle.weight: "heavy"` pede um peso acima do negrito. Só ofereça se `capabilities.finishing.heavyFonts` listar a família. Nenhuma fonte é baixada.

Depois de aplicar, rode **Legibilidade de legendas**: a medida já conta a palavra ampliada. Veja também um quadro em tamanho de celular.

## Corrigir o texto sem mexer no tempo

Use `put-caption` só com `segmentId`, `cueId` e `text`. O texto novo se encaixa nas palavras que já estavam ali e nenhum tempo muda. Serve para nome próprio, pontuação e gíria que a transcrição errou. A transcrição continua como estava.

## Dois jeitos de pôr título

| Use | Quando |
|---|---|
| `finish-text` com `title` | O título pertence a um trecho: começa, termina, move e apaga junto com ele. |
| `put-title` | O título tem tempo próprio, em quadros da sequência, e atravessa os cortes. |

`put-title` pede `id`, `text`, `startFrame`, `endFrame` e `style`; `lineColors`, `fadeInFrames`, `fadeOutFrames` e `keys` são opcionais. `delete-title` remove. Encurtar a sequência para antes do fim de um título é recusado: ajuste o título no mesmo lote. [Regras](../../../docs/index.html#titulo-tempo-proprio)

### Título que se move

`keys` leva `x`, `y` e `opacity`, com quadros contados do início do título. Sem pedido, o título fica parado. Para entrar de fora da tela, comece com o texto todo fora e termine dentro da área segura:

```json
"keys": { "x": [ { "frame": 0, "value": -500, "curve": "speed(0.1,0.35)" }, { "frame": 18, "value": 482 } ] }
```

O texto cruza a margem em até 24 quadros e para lá dentro por pelo menos 9. A recusa diz o quadro e os pixels: ajuste o ponto de parada ou encurte a passagem. [Regra](../../../docs/index.html#titulo-movimento)

## Na tela deitada

Os mesmos campos valem numa sequência `horizontal`, com o lugar e a largura desta tela. As posições da vertical não servem: escolha de novo, vendo um quadro.

- Escreva `x` e `y` em todo estilo. O meio é `x` 960. Sem `y` o pedido é recusado, e sem `x` o texto fica em 540, fora do centro.
- Sem estilo escolhido, a legenda sai com 56 px e a base em `y` 928, acima da barra do player.
- A linha da legenda quebra em 1248 px e a do título em 1728: cabem mais palavras por bloco do que na vertical. Pergunte `maxWords` de novo.
- Corte salvo com a legenda ligada ainda é recusado: desligue a legenda dele e ponha a legenda na sequência.
- **Legibilidade de legendas** ainda recusa a tela deitada. Confira um quadro de cada estilo e o QC.

[Medidas](../../../docs/index.html#texto-deitado)

## Avisos

A simulação e a aplicação devolvem `warnings`. Conte à pessoa, não esconda:

- `font-missing`: a fonte ou o peso pedido não existe nesta máquina, e outra foi usada.
- `highlight-without-words`: há destaque pedido, mas a legenda não tem tempo por palavra. Gere com `word-captions`.
- `x-of-vertical`: o texto da tela deitada está em `x` 540, o valor de quem não informou `x`. Confirme o lugar com a pessoa.
- `caption-from-vertical-cut`: a legenda veio de um corte feito para a vertical e usa o tamanho e o lugar padrão da deitada. Ofereça escolher em `captionStyle`.
- `caption-contrast`: uma cor da legenda quase some na caixa ou no fundo do vídeo. Mostre o quadro à pessoa e ofereça outra cor, um contorno ou outra altura. Nenhuma cor é padrão, e ela pode manter a que escolheu ([`#legenda-contraste`](../../../docs/index.html#legenda-contraste)).
