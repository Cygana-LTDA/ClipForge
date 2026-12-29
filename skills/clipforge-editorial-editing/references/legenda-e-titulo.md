# Legenda e título na sequência

Tudo aqui é opção. Pergunte ou leia na ficha do canal: há legenda? Com destaque? De que cor e tamanho? Onde? Sem pedido, não acrescente nenhum destes campos.

Conteúdo: [Legenda com o tempo de cada palavra](#legenda-com-o-tempo-de-cada-palavra) · [Destaque e fonte pesada](#destaque-e-fonte-pesada) · [Corrigir o texto sem mexer no tempo](#corrigir-o-texto-sem-mexer-no-tempo) · [Legenda em outro idioma](#legenda-em-outro-idioma) · [Dois jeitos de pôr título](#dois-jeitos-de-pôr-título) · [Na tela deitada](#na-tela-deitada) · [Avisos](#avisos)

## Legenda com o tempo de cada palavra

O trecho vindo de **A gravação inteira** entra sem legenda. Para criar, use `word-captions` (na tela, **Legenda → Legendar pela fala**):

```json
{"op": "word-captions", "segmentId": "…", "transcriptRevisionId": "…", "contentHash": "…", "maxWords": 4}
```

- `maxWords` (1 a 12) é obrigatório porque não há tamanho padrão: pergunte quantas palavras por vez.
- `startWordIndex` e `endWordIndex` limitam a um pedaço da fala. `position` (`x`, `y`) vale só para esse pedaço: use para tirar a legenda de cima de um rosto ou de um letreiro.
- Refazer com outro `maxWords` mantém as correções de texto.
- O tempo vem sempre dos índices da transcrição. Nunca escreva um tempo à mão para a palavra.

[Regras](../../../docs/index.html#legenda-por-palavra)

## Destaque e fonte pesada

Vão em `finish-text` (na tela, **Letra da legenda**, **Destacar a palavra** e **Título do trecho**), no mesmo trecho.

**`settings` troca o grupo inteiro.** Leia antes o que o trecho já tem (título, `titleStyle`, `captionStyle`, `keys`, `highlight`) e mande tudo de novo com a mudança: o que ficar de fora some. Vale também para `finish-video`, `finish-audio` e `mix-track`.

Os controles na tela:

| Campo | Controle |
|---|---|
| `highlight` | **Destacar a palavra que está sendo falada**, com **Cor da palavra falada** e **Tamanho da palavra falada (%)** |
| `highlight.box` | **Pôr uma caixa em volta da palavra falada**; pede **Escolher a letra das legendas deste trecho** ligado e **Fundo atrás do texto** desligado |
| `box.border` | **Só o contorno da caixa** |
| `box.enterScale` | **Palavra sozinha na tela entra menor** |
| `captionStyle.weight` | **Bem grossa** |

- `settings.highlight` com `color` e `scale` (1 a 1,5) acende só a palavra falada. Os dois campos são obrigatórios. Sem `highlight`, a legenda fica parada. O espaço para a palavra crescer já fica reservado: a linha não treme e nada encosta. Em troca, quanto maior a escala, mais afastadas ficam as palavras, e a linha pode quebrar antes. Veja um quadro com a palavra mais longa.
- `highlight.box` põe uma caixa atrás da palavra falada. Pede `color`, `radius` (0 a 80), `paddingX` e `paddingY` (0 a 60), `moveFrames` (0 a 15) e `overshoot` (0 a 0,3); `border` e `enterScale` são opcionais. Só funciona com `captionStyle.box: false`. Cores e medidas são escolha: veja um quadro. [Regras](../../../docs/index.html#legenda-caixa)
- Para escolher a cor sobre o próprio vídeo, `GET …/revisions/{revisionId}/segments/{segmentId}/caption-background` devolve até três quadros do trecho sem a legenda.
- `captionStyle.weight: "heavy"` pede um peso acima do negrito. Só ofereça se `capabilities.finishing.heavyFonts` listar a família. Nenhuma fonte é baixada.

Depois de aplicar, rode **Dá para ler?**: a medida já conta a palavra ampliada. Veja também um quadro em tamanho de celular.

## Corrigir o texto sem mexer no tempo

Use `put-caption` só com `segmentId`, `cueId` e `text` (na tela, **Legenda → Escrever ou corrigir**). O texto novo se encaixa nas palavras que já estavam ali e nenhum tempo muda. Serve para nome próprio, pontuação e gíria que a transcrição errou. A transcrição continua como estava.

## Legenda em outro idioma

O sistema não traduz. Quem traduz é você, com o usuário conferindo, e o texto entra no lugar da palavra falada, com o tempo dela. Use `texts` no `word-captions`:

```json
{"op": "word-captions", "segmentId": "…", "transcriptRevisionId": "…", "contentHash": "…", "maxWords": 6,
 "texts": [ {"wordIndex": 812, "text": "I fixed"}, {"wordIndex": 813, "text": ""}, {"wordIndex": 814, "text": "the truck"} ]}
```

Como traduzir bem dentro disso:

1. Leia a fala inteira e traduza por frase, não palavra por palavra. Idioma, tom e gíria são do público.
2. Reparta a frase traduzida pelas palavras faladas daquele pedaço, na ordem em que se lê. Vários termos podem ficar no tempo de uma palavra só; texto vazio esconde a palavra, e a anterior continua na tela.
3. Dê `texts` a **todas** as palavras do pedaço. A que ficar de fora sai no idioma original.
4. Simule, veja os quadros e leia em voz alta junto com o vídeo. Texto traduzido costuma ser mais longo: rode **Dá para ler?**.

Limites:

- cada `text` tem até 100 caracteres, sem quebra de linha, e a palavra precisa estar dentro do trecho legendado;
- os tempos nunca mudam, e `maxWords` conta as palavras escritas; pausa de mais de 0,75 s fecha o bloco;
- o destaque segue a palavra **falada**. Quando a ordem das palavras muda entre os idiomas, a palavra acesa não é a tradução da que se ouve: ofereça a legenda sem destaque;
- há uma legenda por vez no trecho. Dois idiomas juntos na tela não existem; para ter os dois, faça duas versões da sequência;
- não sai arquivo SRT de uma sequência: a legenda vai desenhada no vídeo;
- as trocas ficam guardadas ao refazer com outro `maxWords`. A transcrição continua no idioma falado.

Num clipe escrito de uma vez, o mesmo vai em [`captions.replace`](../../clipforge-clips-from-video/references/composed-clip.md). Trocar a voz para outro idioma é outra coisa: a [narração](../../clipforge-narration-producer/SKILL.md) lê um roteiro, não dubla uma gravação.

## Dois jeitos de pôr título

| Use | Quando |
|---|---|
| `finish-text` com `title` (**Título do trecho**) | O título pertence a um trecho: começa, termina, move e apaga junto com ele. |
| `put-title` (**Título na tela**) | O título tem tempo próprio, em quadros da sequência, e atravessa os cortes. |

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
- **Dá para ler?** mede com o perfil desta tela: a legenda desce até `y` 944, onde começa a barra do player.

[Medidas](../../../docs/index.html#texto-deitado)

## Avisos

A simulação e a aplicação devolvem `warnings`. Conte à pessoa, não esconda:

- `font-missing`: a fonte ou o peso pedido não existe nesta máquina, e outra foi usada.
- `highlight-without-words`: há destaque pedido, mas a legenda não tem tempo por palavra. Gere com `word-captions`.
- `x-of-vertical`: o texto da tela deitada está em `x` 540, o valor de quem não informou `x`. Confirme o lugar com a pessoa.
- `caption-from-vertical-cut`: a legenda veio de um corte feito para a vertical e usa o tamanho e o lugar padrão da deitada. Ofereça escolher em `captionStyle`.
- `caption-contrast`: uma cor da legenda quase some na caixa ou no fundo do vídeo. Mostre o quadro à pessoa e ofereça outra cor, um contorno ou outra altura. Nenhuma cor é padrão, e ela pode manter a que escolheu ([`#legenda-contraste`](../../../docs/index.html#legenda-contraste)).
