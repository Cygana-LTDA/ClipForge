# Cenas em perspectiva

Uma mesa com objetos sólidos vista por uma câmera, para os ambientes das marcas
([`docs/identidade-animacao-lotus.md`](../../../docs/identidade-animacao-lotus.md#ambientes)). O código está em
`animation/src/elements/scene/`: `perspective/` é a base, `objects/` os objetos por ofício e cada cena tem a sua pasta.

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
| `project`, `scaleAt` | Onde um ponto cai no quadro e com que tamanho. |

O palco faz sozinho o chão, a mesa, as emendas, a sombra dura e a ordem de quem cobre quem.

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
