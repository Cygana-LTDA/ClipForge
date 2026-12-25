# Números, listas e etapas

Elementos que mostram um valor com fonte ou o andamento de uma lista, com as cores da superfície e o gesto da marca.
Exemplo de todos: `animation/examples/metrics-demo.json`. Gráfico de linha e número solto: [`elements-data.md`](elements-data.md).

| Elemento | Para quê |
|---|---|
| `data.counter-metric` v1 | um número que conta e para junto com a linha embaixo dele |
| `data.stat-card` v1 | de um a três cards iguais, cada um com número e rótulo |
| `data.bar-reveal` v1 | barras horizontais que crescem do zero |
| `data.progress-ring` v1 | anel que avança um passo por item conferido |
| `data.timeline-scroll` v1 | etapas numa linha vertical; a câmera para em cada uma |

## Regras comuns

- **Número só de `data[]`.** `dataRef` aponta a série, com fonte e licença; `point` escolhe o ponto (sem valor, o
  último). Não existe prop para digitar um número. Ponha a fonte na tela com `label.source-footnote`; em exemplo
  inventado, escreva «Situação ilustrativa».
- `unit` sai da série quando a prop falta. `decimals: "auto"` usa as casas do próprio dado: 32 não vira 32,0.
- O número termina exatamente no valor do dado, e as casas não mudam durante a contagem.
- Tempo: `cueWord` ou `cueWords` (índice da palavra na transcrição) no lugar de `startAt` e do intervalo da marca.
- `emphasis` põe um item só na cor da marca. Sem ele, nenhum se destaca.

## Quando usar cada um

- **Contador**: uma ideia, um número. `frames` até a palavra que o diz terminar.
- **Cards**: valores que se comparam ou se somam. Um card por palavra da narração, com `cueWords`.
- **Barras**: a mesma medida em 2 a 6 casos. A escala começa em zero; não há prop para mudar isso.
  A maior barra enche a trilha inteira: com porcentagem, 70% parece 100%. Use contagens.
  `labels` tem um rótulo por ponto da série.
- **Anel**: checagem («conferimos cinco pontos»), com a contagem no meio. Não é porcentagem: para uma parte do todo
  use barras. `shape: "arcs"` separa um arco por item.
- **Linha do tempo**: processo ou marcos em ordem. `hold` é o tempo parado em cada etapa; deixe o texto dela caber
  nele. `current: "text"` só pinta o título, para lista longa.

## Na tela deitada

Exemplo: `animation/examples/horizontal-data-demo.json`.

- **Barras**: o rótulo fica ao lado da barra. Com 5 ou 6 barras não sobra lugar para título em cima.
- **Cards**: lado a lado. Com três, número e unidade longos encolhem muito: use `notation: "compact"` ou ponha a unidade no
  rótulo.
- **Anel**: a lista inteira aparece desde o começo, do lado com mais espaço; `x` escolhe o lado. Se o próximo item é
  surpresa, use outro elemento.
- **Linha do tempo**: até três cards por vez, com texto de até 3 linhas. `y` é o meio do conjunto. Todos os títulos têm o
  mesmo tamanho, então um comprido diminui os outros. Com `scroll` acima de 24 quadros, o texto passa pela borda devagar
  demais e o lint recusa ([`lint.md`](lint.md)).
