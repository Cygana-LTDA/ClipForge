# Cenas em perspectiva

Uma mesa com objetos sólidos vista por uma câmera, para os ambientes das marcas
([`docs/planos/identidade-animacao-lotus.md`](../../../docs/planos/identidade-animacao-lotus.md#ambientes)). O código está em
`animation/src/elements/scene/`: `perspective/` é a base, `objects/` os objetos por ofício e cada cena tem a sua pasta.

**Só no vertical.** Nenhuma cena deste arquivo aceita o formato horizontal: num documento 1920 × 1080, o validador recusa a camada.
Na peça deitada, use o que o manifesto mostra com `formats.horizontal`.

Conteúdo: uma seção por cena pronta, [Salas fechadas](#salas-fechadas), [Montar outra cena](#montar-outra-cena),
[Personagem na cena](#personagem-na-cena) e as regras no fim.

## `scene.support-desk` (Pixel)

HD de backup, notebook, teclado e papéis. O HD pousa, o cabo encaixa, os arquivos aparecem, um é testado e abre. Exemplo:
`animation/examples/support-desk-demo.json`.

| Prop | O que faz |
|---|---|
| `label` | Etiqueta do HD, até 8 letras. |
| `cameraFrom`, `cameraTo` | `wide`, `left`, `right` ou `screen`. A câmera vai de uma à outra durante a camada; iguais, fica parada. |
| `plugAt`, `filesAt`, `testAt`, `doneAt` | Quadro de cada passo, nesta ordem. |
| `plugAtWord`, `filesAtWord`, `testAtWord`, `doneAtWord` | O mesmo passo, na palavra da narração. Vale no lugar do quadro. |

- Ela cobre o quadro inteiro. Ponha um `texture.brand-ground` da mesma superfície por baixo, para o título e a legenda
  acharem as cores certas.
- O chão da cena é a cor da superfície: `accent` é a mesa vermelha.
- Título de até duas linhas no topo; a legenda passa entre o notebook e o teclado, sem texto por baixo.
- Na v3, `person` recebe a camada de um personagem (`character.client`), que fica de pé na mesa, abaixo do HD. A mão leva o
  cabo até o HD e depois mostra a tela, dos arquivos até abrir. O teclado e o mouse saem, o bloco de notas desce para dar
  lugar à legenda e a câmera gira menos. Exemplo: `animation/examples/support-desk-person-demo.json`. A v2 tem o bloco mais
  alto e serve só a peças antigas.
- **Use a v4 em peça nova.** A etiqueta ocupa o tampo do HD de lado a lado: «BACKUP» sai com 47 px no post, contra 31
  na v3. Em `area: ad` a câmera fica mais longe, e o HD, o notebook e o rosto de qualquer cliente cabem na área livre de
  anúncio; a etiqueta fica no limite dos 32 px do lint: use um nome curto. Exemplo: `animation/examples/support-desk-ad-demo.json`.

## `scene.repair-bench` (Shiva Labs)

Notebook aberto visto do alto e em diagonal. O cooler já sai no quadro 0, a etiqueta com o nome cai, ele volta ao lugar, a
chave aperta os três parafusos, a bateria é ligada, as pás giram e, 14 quadros depois, o calor sai pelas aletas. Exemplo:
`animation/examples/repair-bench-demo.json`; com personagem, `animation/examples/repair-bench-person-demo.json`.

| Prop | O que faz |
|---|---|
| `label` | Nome na etiqueta vermelha, até 10 letras. |
| `cameraFrom`, `cameraTo` | `wide`, `low`, `top` ou `close`; `low` → `top` é o padrão. |
| `nameAt`, `seatAt`, `screwAt`, `plugAt`, `spinAt` | Quadro de cada passo, nesta ordem. |
| `nameAtWord`, `seatAtWord`, `screwAtWord`, `plugAtWord`, `spinAtWord` | O mesmo passo, na palavra da narração. |

- Ponha por baixo um `texture.brand-ground` com `surface: light` e `pattern: none`.
- A chave chega ao primeiro parafuso na palavra e leva 34 quadros nos três; dê uns 45 até o passo seguinte.
- Título de até duas linhas, com tamanho 94 ou menor: abaixo de y 476 já é cena.
- Na v2, `person` recebe a camada de um personagem, que fica à esquerda, na frente do notebook. A mão vai à etiqueta quando
  ela cai e aponta a bateria na palavra dela (aponta de longe, sem encostar).
- Com `person`, a etiqueta cai ao lado da mão, a manta e as peças descem para dar lugar à legenda (`x` 676, `y` 1400,
  `size` 46) e a câmera gira menos.
- A v3 tem `area`: com `ad` a câmera fica mais longe, o notebook aparece inteiro na área livre do anúncio e a chave de fenda
  não encosta na legenda. Exemplo: `animation/examples/repair-bench-ad-demo.json`.

## `scene.network-room` (AtomX)

Sala técnica vista de frente, um pouco de lado. O cabo já sobe da lateral do rack no quadro 0, dobra a 45° e encaixa na
tomada; o switch acende, o sinal corre pelo cabo e chega no ponto, que ganha a etiqueta. Exemplo:
`animation/examples/network-room-demo.json`; com personagem, `animation/examples/network-room-person-demo.json`.

| Prop | O que faz |
|---|---|
| `label` | Nome do ponto na etiqueta, até 9 letras. |
| `cameraFrom`, `cameraTo` | `wide`, `side`, `outlet` ou `rack`; `side` → `outlet` é o padrão. |
| `plugAt`, `linkAt`, `signalAt`, `doneAt`, `tagAt` | Quadro de cada passo, nesta ordem. |
| `plugAtWord`, `linkAtWord`, `signalAtWord`, `doneAtWord`, `tagAtWord` | O mesmo passo, na palavra da narração. |
| `person` | Camada `character.client` da mesma cena. Fica à direita, aponta a tomada quando o ponto liga e pede `faces: left`. A bobina sai, o cabo sobe de trás do rack e a câmera gira menos. |

- Ponha por baixo um `texture.brand-ground` com `surface: gray` e `pattern: none`.
- Com `person`, não sobra lugar ao lado da cintura: a legenda fica na parede, entre a etiqueta e o rack (`x` 330, `y` 1145,
  `size` 46), sem tocar no corpo, no cabo nem no rack.
- O sinal anda do quadro `signalAt` ao `doneAt`: dê de 25 a 50 quadros. A etiqueta começa a sair 10 quadros antes da palavra.
- Sem personagem, o cabo contorna a legenda pela direita (x acima de 780). Só ele é vermelho; o cabo curto do rack acende em branco.

## `scene.light-studio` (Cygana)

Palco escuro, sem mesa, com uma janela e um celular em pé e uma folha de rascunho no chão. O círculo de luz atravessa a
janela vazia desde o quadro 0 e mostra a tela pronta dentro dele. O rascunho se desenha em tracejado, com o cursor puxando a
moldura da imagem, a luz abre, chega ao celular e ao chão, o cursor aperta o botão e o recado cola. Exemplo: `animation/examples/light-studio-demo.json`;
com personagem, `animation/examples/light-studio-person-demo.json`.

| Prop | O que faz |
|---|---|
| `label` | Texto do recado, até 10 letras. |
| `cameraFrom`, `cameraTo` | `wide`, `near`, `left` ou `right`; `left` → `near` é o padrão. |
| `drawAt`, `readyAt`, `phoneAt`, `clickAt`, `noteAt` | Quadro de cada passo, nesta ordem. |
| `drawAtWord`, `readyAtWord`, `phoneAtWord`, `clickAtWord`, `noteAtWord` | O mesmo passo, na palavra da narração. |
| `person` (v2) | Camada `character.client` da mesma cena. O personagem fica na frente da janela, pega o recado num bloco no chão e cola. |

- Ponha por baixo um `texture.brand-ground` com `surface: dark` e `pattern: none`.
- O rascunho leva 35 quadros para se desenhar: dê isso entre `draw` e `ready`.
- A janela fica toda pronta até 12 quadros depois de `ready`, e o celular até 12 depois de `phone`.
- Com 70 quadros ou mais entre `click` e `note`, o cursor procura o que falta na imagem antes do recado.
- Com `person`, a legenda vai embaixo do personagem, em `x` 475, `y` 1400, `size` 46, e a folha desce para depois dela.
- Com `person`, a mão sai para o bloco 26 quadros antes de `note`: não ponha outro gesto da mão direita ali.
- Use a v3: o bloco de recados fica mais perto do personagem, e o texto dele nunca passa da margem dos botões dos aplicativos.

## `scene.reception-counter` (IRISAC)

Balcão em curva visto um pouco de cima, com a parte da esquerda mais baixa. Os canais chegam em balões, um de cada lado,
e descem juntos para a campainha; a senha sai do tampo, a placa vira e o cliente é respondido. Exemplo:
`animation/examples/reception-counter-demo.json`; com personagem, `animation/examples/reception-counter-person-demo.json`.

| Prop | O que faz |
|---|---|
| `channels` | De 1 a 4 conversas: `text` (até 10 letras) e `atWord` ou `at`, quando o texto aparece. Antes disso há três pontos. |
| `signBefore`, `signAfter` | Os dois lados da placa, até 9 letras. |
| `hello`, `answer` | Fala do cliente e da equipe no fim, até 8 letras. |
| `cameraFrom`, `cameraTo` | `wide`, `front`, `side` ou `high`; `side` → `front` é o padrão. |
| `gatherAt`, `ticketAt`, `openAt`, `replyAt` | Quadro de cada passo, nesta ordem. |
| `gatherAtWord`, `ticketAtWord`, `openAtWord`, `replyAtWord` | O mesmo passo, na palavra da narração. |
| `person` | Camada `character.client` da mesma cena, atrás da parte baixa e com a mão na campainha. Os balões vão para a esquerda. |

- Ponha por baixo um `texture.brand-ground` com `surface: dark` e `pattern: none`. O rosa fica no balcão, nunca também na parede.
- Título de até duas linhas, com tamanho 108 ou menor: abaixo de y 480 já é cena.
- A primeira conversa chega à campainha em `gatherAt`; as outras, a cada 6 quadros. Dê uns 20 quadros até a senha.
- Com `person`, o personagem pede `faces: left` e a legenda fica no tampo, à direita da campainha (`x` 671, `y` 1420, `size` 46).
  O bloco tem até 416 px: «E a equipe responde» não cabe, e no exemplo uma camada nova começa em «responde». Confira a
  mão com `assertHandOffCaption` ao mudar a legenda.

## `scene.meeting-table` (Lotus Squad)

Mesa em losango vista do alto, fechada por quatro abas. Cada aba se abre na sua palavra, na cor do braço, e o objeto dele chega
da borda: notebook (Pixel), switch com cabo (AtomX), telas (Cygana) e cooler que gira (Shiva Labs). Eles se juntam, a pasta do
caso pousa no centro, a peça vermelha pousa nela, a borda da mesa acende e a folha mostra quatro itens marcados. Exemplo:
`animation/examples/meeting-table-demo.json`; com personagem, `animation/examples/meeting-table-person-demo.json`.

| Prop | O que faz |
|---|---|
| `label`, `doneLabel` | Nome na pasta e o que entra no lugar dele quando o último item é marcado, até 14 letras cada. |
| `cameraFrom`, `cameraTo` | `wide`, `left`, `right` ou `near`; `left` → `right` é o padrão. |
| `openAt`, `openEvery` | Quadro em que a primeira aba está aberta e o intervalo até a seguinte. |
| `openAtWords` | As quatro palavras em que as abas se abrem, na ordem Pixel, AtomX, Cygana e Shiva Labs. |
| `gatherAt`, `caseAt`, `ownerAt`, `startAt`, `endAt` | Quadro de cada passo, nesta ordem. |
| `gatherAtWord`, `caseAtWord`, `ownerAtWord`, `startAtWord`, `endAtWord` | O mesmo passo, na palavra da narração. |
| `person` (v2) | Camada `character.client` da mesma cena, no chão, à esquerda e na frente da mesa. A mão vai à pasta e acompanha os itens. |

- Ponha por baixo um `texture.brand-ground` com `surface: folds` e `pattern: none`: a legenda cruza várias cores e ganha
  contorno branco.
- Dê 18 quadros ou mais entre uma aba e outra, e entre `case` e `owner`. Os quatro itens são marcados de `start` a `end`.
- O IRISAC não tem aba: citado, entra pelo nome.
- Com `person`, a mesa sobe e a legenda vai em `x` 661, `y` 1400, `size` 46, sem cobrir as abas.

## Salas fechadas

Cinco salas com quatro paredes, filmadas na altura dos olhos e de vários lados. Um personagem (`character.client`)
entra pela porta, vai até o lugar dele, mostra um objeto cujas quatro partes ficam prontas e fala com a câmera.

| Cena | Marca | Aonde vai e o que mostra | Exemplo (`animation/examples/`) |
|---|---|---|---|
| `scene.team-room` v2 | Lotus Squad | à mesa, a pasta do caso | `team-room-demo.json` |
| `scene.support-room` v2 | Pixel | à mesa, o HD de backup ligado ao notebook | `support-room-demo.json` |
| `scene.server-room` v4 | AtomX | aos racks, o switch e o cabo do ponto | `server-room-demo.json` |
| `scene.lab-room` v2 | Shiva Labs | à bancada, o notebook aberto e a peça que falta | `lab-room-demo.json` |
| `scene.reception-room` v3 | IRISAC | ao balcão, a campainha e a agenda | `reception-room-demo.json` |

As props são as mesmas nas cinco:

| Prop | O que faz |
|---|---|
| `person` | Camada `character.client` da mesma cena. A sala decide o caminho, o lugar, o lado, o tamanho e a sombra. |
| `label`, `doneLabel` | Nome no objeto e o que entra no lugar dele no fim, até 14 letras cada. |
| `showLabel` | `false` deixa o objeto sem nome. |
| `shots` | De 1 a 8 tomadas, cada uma com `shot` e quando começa: `atWord` ou `at`, o quadro da cena. |
| | Sem narração, use `at`. Uma tomada depois da primeira que não diz nem um nem outro é recusada na validação (`props.shots.start_missing`). A primeira vale desde o quadro 0. |
| `arriveAt`, `showAt`, `startAt`, `endAt` | Quadro em que ele chega, mostra o objeto, a primeira parte fica pronta e a última. |
| `arriveAtWord`, `showAtWord`, `startAtWord`, `endAtWord` | O mesmo, na palavra da narração. Vale no lugar do quadro. |

| `shot` | O que se vê |
|---|---|
| `door` | A sala com a porta: a entrada. |
| `walk` | De lado, a caminho. |
| `half` | Meio corpo, com o objeto. |
| `opposite` | Do outro lado da sala. |
| `detail` | O objeto de perto, sem o personagem. |

- `scene.server-room` v3: em `detail` as portas dos racks começam abaixo de um título de até y 474. Na v2 elas passam por trás dele.
- `at` e `showLabel` vieram na v2 de `team-room`, `support-room` e `lab-room`, na v4 de `server-room` e na v3 de `reception-room`.
  Nessas versões, na `team-room` o nome só aparece em `detail`: de longe ele fica pequeno demais para ler. Exemplo:
  `rooms-by-frame-demo.json`.
- As tomadas são livres: qualquer ordem, repetidas ou só uma. O exemplo mostra uma de cada para servir de prova.
- O ritmo sai do caminho e do tempo até `arriveAt`: mais tempo até a chegada dá uma entrada mais calma (o padrão é 96
  quadros). Quem entra desliza pelo caminho, como a `pixel-person` na cadeira; não há passada de pernas.
- O personagem está sempre de frente para a câmera. Escolha em `faces` o lado em que está o objeto na maioria das tomadas:
  na `support-room` é `left`.
- A legenda dos exemplos fica embaixo (`y` 1540) e passa pelas pernas nas tomadas de corpo inteiro.
- O personagem não senta, não se apoia nem carrega objeto.
- O código comum está em `rooms/visit.ts` (tomadas e gestos) e `perspective/walk.ts` (o caminho); cada sala é um arquivo em
  `rooms/`. Uma sala nova usa as mesmas peças e móveis de `objects/furniture.ts` e `objects/devices.ts`.

## Montar outra cena

O mundo é uma mesa vista de cima, em px: X para a direita, Y para quem olha, Z para cima a partir do tampo.

```tsx
<Stage camera={camera} table={{ box: { x: -760, y: -640, w: 1620, d: 1840 }, r: 34, h: 46, module: 216 }} solids={solids} />
```

| Peça | Para quê |
|---|---|
| `Camera` | `target` (ponto da mesa) cai em `screen` (ponto do quadro) no tamanho `focal / distance`. `pitch` 0 olha reto para baixo; `yaw` gira em volta do ponto. |
| `between(a, b, t)` | Câmera entre duas. O `t` já vem com a curva; use uma senoide para o movimento lento. |
| `slab`, `cylinder` | Prisma de cantos redondos e cilindro. Um objeto (`Solid`) é uma lista deles, com posição, altura `z` e giro. |
| `Tones` | Cor de cima, lado claro, médio e escuro do material, e o filete de luz `edge`. A luz vem do fundo, à esquerda. |
| `top`, `front`, `right` | Desenho numa face, em px da face: `rect`, `disc`, `line`, `{ kind: 'text' }` e `{ kind: 'raised' }` (teclas, portas). |
| `well` (`relief.ts`) | Furo no tampo de um sólido, com fundo em um ou mais níveis: pás do cooler, bandeja. O fundo se desloca com a câmera. |
| `dashed` (`dashes.ts`) | Contorno tracejado numa face, um traço por linha: o lugar de uma peça que saiu. |
| `withShadows` (`relief.ts`) | Sombra de um sólido em cima de outro. Sem ela, o que paira sobre um objeto só faz sombra na mesa. |
| `project`, `scaleAt` | Onde um ponto cai no quadro e com que tamanho. |

O palco faz sozinho o chão, a mesa, as emendas, a sombra dura e a ordem de quem cobre quem.

Para uma sala vista de frente, com parede e objetos em pé, use o palco de sala, com a mesma câmera (`pitch` de 78 a 86):

| Peça | Para quê |
|---|---|
| `RoomStage` | Lugares planos (parede, piso) com as suas sombras, corpos e pessoas. A luz é um vetor da cena. |
| `facing`, `lying` (`body.ts`) | Plano de frente, como parede, e deitado, como piso. `moved` anda e gira nele; `swung` gira na vertical. |
| `box`, `prism`, `disk` | Sólido que sai de um plano: a face principal para a frente e a espessura atrás. `cut` corta o canto a 45°. |
| `Material` | Cor por direção da face: frente, cima, esquerda, direita, baixo. |
| `join` | Junta peças num corpo, pintadas na ordem da lista. A ordem entre corpos é calculada. |
| `shadowMarks` | Sombra de corpos em qualquer plano, como desenho dele: a do cabo curto no rack, por exemplo. |
| `cable`, `strip` (`cable.ts`) | Cabo grosso com cotovelos, aceso até um ponto do caminho. |
| `leaned`, `dome`, `bend` (`round.ts`) | Plano inclinado para trás, que mostra a espessura de baixo; cúpula; curva entre dois pontos. |
| `casts` de um `Place` | Quais corpos fazem sombra nele. O que flutua longe da parede não faz. |
| `hinged`, `leaf` (`hinge.ts`) | Aba que gira de 0 a 180° numa dobradiça, com uma cor em cada face. |
| `stone` (`hinge.ts`) | Pedra convexa de faces planas, cada face num tom só. |
| `carried`, `sized` (`carry.ts`) | Objeto do palco de mesa (`Solid`) no palco de sala, em outro tamanho; e um plano com px menores, para um objeto que já é `Body`. |
| `between` (`carry.ts`) | Plano no caminho entre dois outros, para um papel que alguém leva de um lugar a outro. |
| `pool` (`spotlight.ts`) | Contorno da luz de um refletor em qualquer plano, com borda dura. |
| `inTwoStates` (`spotlight.ts`) | Face com dois desenhos: o do escuro e, recortado pela luz, o pronto. Só corta áreas: faça as linhas como áreas finas. |

### Personagem na cena

Uma camada plana, sempre de frente para a câmera, de pé no tampo e entre os objetos:

```tsx
<Stage camera={camera} table={table} solids={solids} people={[{ layer: props.person, x: -190, y: 915, height: 760, reach }]} />
```

| Campo | O que é |
|---|---|
| `layer` | Id da camada, de uma prop `layerRef`. O componente também a devolve em `hosts`. |
| `x`, `y`, `z` | Ponto entre os pés, no mundo. `z` é o que está sob eles, de 0 (tampo) para cima. |
| `height` | Altura do lugar do personagem, em px do mundo. |
| `room` | O máximo dos pés ao topo da cabeça, em px do mundo. O personagem mais alto que isso diminui, em vez de cobrir o objeto acima dele. |
| `reach` | `{ at, amount }`: ponto do mundo aonde a mão da frente vai e quanto do caminho já andou (0 a 1). Longe demais, ela aponta. |

- **Ordem:** ele conta como um prisma fino, virado para a câmera, com 0,56 da altura de largura. O que está mais perto passa na
  frente. Um objeto dentro dele faz o quadro falhar.
- **Sombra:** a silhueta deitada no tampo, na luz da cena. Ela segue o braço e gira com a mesa.
- **Câmera:** o que está perto anda mais na tela. Com personagem, gire até uns 6° para cada lado e aproxime dele o `target`.
- Uma coisa por vez na mão: ela volta antes de ir ao próximo objeto.

**Legenda com personagem, em post**

- `text.caption` v3 ao lado da cintura: `y` 1400 e `size` 46 (`CAPTION_AT_WAIST`), com cada pílula entre x 70 e 880.
- O `x` é o centro. Meça a pílula mais longa do trecho: ela começa a 24 px do corpo e termina em x 880. Frase curta pode ir
  mais para a direita, longe da mão que gesticula.
- Nada da cena passa por baixo da pílula: desça o objeto que estiver ali. Na mesa da Pixel use `y` 1380; em 1400 ela encosta
  na espiral do bloco no começo da cena. O exemplo usa `size` 44, para a frase mais longa não tocar no braço.
- A mão fica a 36 px ou mais da pílula em todo quadro. Teste com `captioned` e `assertHandOffCaption`
  (`animation/tests/helpers/person-caption.ts`), como no teste da mesa da Pixel.
- O corpo e o braço também não tocam a pílula: `bodiesOffCaption` devolve os personagens com quem a legenda serve. Se
  faltar o seu, afaste a legenda e confira com `npm run sheet`. A medida pega o momento mais largo de cada estado.
- Nenhum objeto fica sob a legenda: `assertThingsOffCaption`, com `thingsOfSolids` ou `thingsOfBodies`.
- **Não serve para anúncio**, que tem outro formato:

**Legenda com personagem, em anúncio**

O que nenhum aplicativo cobre em anúncio vai de x 120 a 780 e de y 288 a 1248 (`AD_FREE_AREA`). O lint não confere essa área.

- Título `text.scene-title` v2 com `area: ad`, `top` 288 e `size` em torno de 74.
- Legenda `text.caption` v4 logo abaixo dele, com `align: left`, sem `x`: as duas começam em x 120. Na mesa da Pixel, `y` 564 e
  `size` 48; na bancada da Shiva Labs, título 64 e legenda em `y` 516 e `size` 44, com a v3 e `area: ad`.
- O rosto precisa acabar acima de y 1248. Na mesa da Pixel, use a v4 com `area: ad` ou a v3 com
  `cameraTo: screen`.
- Pernas e mesa ficam fora, e na v3 da mesa da Pixel também parte do notebook: nada que a peça precise dizer pode estar só ali.
- Teste com `assertInAdArea` e `facesInAd` (`animation/tests/helpers/person-caption.ts`). Exemplos:
  `animation/examples/support-desk-ad-demo.json` e `animation/examples/repair-bench-ad-demo.json`.

**Regras**

- **Um objeto não atravessa outro.** Se atravessar, o quadro falha com o nome dos dois. O que encosta pode; um plugue some
  dentro da porta porque a parte de dentro deixa de existir.
- **Texto numa face** é texto de verdade, uma linha, na letra de título da marca, e entra no lint. Meça com `fitSize` e
  deixe 24 px na tela no quadro mais distante. Menor que isso, desenhe barras.
- **Traço** nunca fica com menos de 3 px na tela: a base garante.
- **Cor do material** é do objeto (plástico, metal, papel). Cor da marca vem de `useColor` e `useSurface`.
- **Nada de 3D do navegador** (`matrix3d`, `rotateX`, `preserve-3d`). Tudo é projetado no código e desenhado como vetor
  plano; por isso o quadro se repete e o elemento não declara `constraints.perspective`.
- **Todo quadro é função pura do quadro.** Monte a lista de objetos numa função e teste nela: nada se atravessa, nada sai
  da mesa, a etiqueta tem tamanho e o assunto não entra na legenda (`animation/tests/perspective-scene.test.ts`).
- Confira o quadro 0, cada passo e o último, nas câmeras que a cena oferece.
