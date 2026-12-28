# A imagem na tela deitada

Uma gravação 16:9 enche a tela. Uma em pé ou em 4:3 pede uma decisão, que é da pessoa: mostre um quadro de cada opção antes de criar a sequência.

| Opção | O que acontece | `original` |
|---|---|---|
| Preencher | Enche a tela e corta em cima e embaixo. Num vídeo em pé sobra só um terço da altura: cabem cabeça e ombros. | `{ "fit": "fill" }` |
| Inteira, com fundo | Nada é cortado. Dos lados aparece a própria imagem desfocada ou preto. | `{ "fit": "fit", "background": "blur" }` ou `"black"` |
| Aproximar num ponto | A janela mostra o que importa, parada ou andando. Vale por trecho. | `finish-video` com `framing` |

- `original` vai no pedido que cria a sequência e vale para todo trecho sem outro acabamento. Um B-roll de outra forma pede o mesmo em `picture`.
- Antes de criar, `capabilities.formats.original.recording` diz o tamanho da gravação e, em `asks`, se ela precisa da escolha. `null`: não deu para ler, e quem diz é a recusa.
- Na tela, a pergunta aparece ao criar a primeira versão, quando a gravação precisa dela, e em **B-roll com fala contínua**. Nada vem marcado. Em **Compor e tratar imagem**, «O da sequência» mantém a escolha.
- As opções se misturam: a pessoa inteira na abertura e aproximada na frase que importa, por exemplo. Confira que a cabeça não ficou cortada pela janela.
- Duas coisas do mesmo instante ficam **lado a lado**, não empilhadas: `split` e `camera-game` [na montagem](../../../docs/index.html#montagem-deitada).
- A recusa diz os tamanhos e o campo que falta. Leve a pergunta à pessoa, sem preencher por ela. [Regras](../../../docs/index.html#original-deitado)
- A pessoa que se mexe, ou que precisa ficar perto, tem [passos próprios](pessoa-na-tela-deitada.md).
