# F0 do Cenário 3D: medidas do recorte

A seção 7 das medições da F0. Máquina, versões, método e as outras seções estão em
[`benchmarks.md`](benchmarks.md). Medida nova da pessoa recortada (borda, sombra, tempo do recorte)
entra aqui, com a data e a suíte.

## 7. Pessoa recortada com sombra

Suíte `shadow`. **Não há recorte RVM real nesta máquina:** a busca por
`fgr.mp4`, `pha.mp4`, `*.pha.mp4` e `matte.json` em `artifacts/`, em `Clips/`,
no cache de recortes do anúncio vertical, no resto do perfil do usuário e no
worktree antigo não achou nada. O teste usou uma silhueta sintética de
1,80 m, com alfa suavizado (`room._person_image`), no mesmo lugar e no mesmo
quadro de 1080 × 1920. A comparação com um recorte real fica pendente.

| | Camada (plano só de sombra + pessoa por cima em 2D) | Cartão parado (plano visível) |
|---|---|---|
| EEVEE (5.2, Vulkan) | **funciona:** o plano com `visible_camera = False` e só `visible_shadow` projeta sombra e não aparece | funciona (`DITHERED` + `use_transparent_shadow`) |
| Cycles | funciona | funciona |

- **A dúvida da sombra no modo camada está resolvida: o EEVEE 5.2 respeita o
  plano invisível que só projeta sombra.** A sombra de fora da silhueta escurece o
  chão e a mesa em 15 níveis em média, nos dois motores (EEVEE: 283 mil pixels
  com mais de 2 níveis; Cycles: 331 mil). A forma é a mesma, com borda mais
  dura e granulada no EEVEE e mais macia no Cycles
  (`shadow/*/shadow-footprint-eevee-cycles.png`).
- A grade lado a lado está em `shadow/*/shadow-grid.png`, e o recorte em
  `shadow-crop.png`. A camada é composta com `over` em alfa direto, como o
  build do anúncio empilha uma camada RVM.
- Com as luzes de teto desta sala, a sombra cai quase sob os pés. Um preset de
  luz com a principal de lado (como a ficha de gravação pede) mostraria mais
  diferença entre os modos.
- O cartão no EEVEE não mostrou serrilhado nem a sombra retangular da placa.
  Com uma silhueta sintética, porém, isso não vale como prova para cabelo e
  bordas reais.
