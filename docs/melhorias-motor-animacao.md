# Melhorias do Motor de animação

Plano de 19/12/2026 para o catálogo sob demanda (fases A a H) e os extras (I a M). Boa parte foi
entregue em 21 e 22/12/2026, junto com o movimento e os ambientes de cada marca. Este documento
guarda o que cada fase entregou, as decisões que explicam o código e o que falta. O contrato e as
regras estão em `docs/index.html#motor-animacao` (e nas `#animacao-*`); os valores por marca, em
`docs/identidade-animacao-lotus.md`; o uso, nas Skills `clipforge-animation-engine` e
`clipforge-animation-composer`; as decisões do usuário, em `docs/pendencias.md`.

## Regras que valem para todas as fases

- Um quadro é função pura de `(composição, quadro)`. Nada de simulação quadro a quadro.
- Sem blur de sombra ou brilho.
- Nada baixado em runtime. Dependência nova entra com versão exata, licença em
  `THIRD_PARTY_NOTICES.md` e SHA-256; instalar é decisão do usuário.
- Cada elemento nasce de uma história real. Qualidade antes de volume.
- Entrada publicada no catálogo não muda: mudança de desenho pede versão nova do elemento.
- Checklist de elemento novo: `skills/clipforge-animation-engine/references/new-template.md`.

## Situação das fases

| Fase | O que é | Entrega |
|---|---|---|
| Marcas | Gesto, fundo e fecho por marca; superfícies; legenda por superfície | `ac270cb`, `026b05c`, `16c6498`, `29c60d1`, `f0d8e39` |
| Personagem antigo | `character.person` e `cast.counter` retirados por ordem do usuário | `003b59d` |
| A | Texto cinético | `bb6cced`, `a10ba75` |
| B | Gráficos de dados | `c2b727a`; faltam `BarChartRace` e `MirroredRankBars` |
| C | Fórmula | `140a5f6` |
| D | Molduras e layouts | `47d9102`; faltam `Letterbox` e `PaperCutout` |
| E | Cortes dentro da cena | `80f7545` |
| F | Fundos e textura | partículas em `a10ba75`; faltam `MeshGradient` e `FilmDamage` |
| G | Legendas `phrase` e `window` | `16c6498`, `c730115` |
| H | Templates de segunda prioridade | não feita |
| I | Lottie | `aef0954`, `0fecdf6` |
| J | Transições entre cenas | `08b667a` |
| K, L, M | `Globe`, `SeamlessLoop`, tipografia 3D | não feitas |
| Lint e contrato | Texto inclinado; borda e traço inclinados; prop `layerRef` e círculo de camadas; hash dos quadros no exemplo | `3b113c9`, `86ae469`, `c2c695e` |

## Fases entregues: decisões, medidas e limites

- **A.** O texto continua em DOM, porque é o que o lint mede; uma biblioteca com relógio próprio
  precisaria de adaptador. O corte é por grafema e o tamanho sai das larguras medidas da fonte.
  `TitlePopScale` virou `text.title-pop`, com teto de 3% no auge da mola.
- **B.** O número vem só de `data[]` e termina no valor exato. `data.progress-ring` conta itens
  conferidos, não porcentagem, para não pedir número sem fonte. A Urbanist não tem algarismo de
  largura fixa, então cada algarismo ocupa uma caixa fixa.
- **C.** KaTeX 0.19.1 no bundle, com a fórmula separada em `terms[]` e uma lista fechada de comandos,
  a mesma em TypeScript e C#. Matrizes, ambientes (`\begin`), `\underbrace` e `\overset` ficam fora
  até uma peça pedir. Vírgula decimal se escreve `3{,}14`.
- **D e E.** A camada continua plana no documento: a moldura aponta para outra camada pelo id
  (`layerRef`), e a validação recusa id que não existe na cena. `ZoomBlurPunch` não entrou: nenhuma
  marca usa, e o teste de `filter: blur()` na GPU foi inconclusivo (até a página sem filtro variou).
- **F.** `texture.particles` é SVG, não canvas: com até 60 pontos não há ganho.
- **G.** A legenda das marcas usa a régua de anúncio (y 1180, x 120 a 780), que cabe também na
  orgânica. A `text.caption` v1 não mudou.
- **I.** `lottie-web` 5.13.0 (SVG, sem expressões), posicionado pelo quadro. O arquivo é validado na
  importação e de novo no render. O lint não mede texto dentro de um Lottie; só avisa que existe.
- **J.** As transições são feitas no DOM, e não num misturador de pixels, para a prévia e o render
  usarem o mesmo código. A cena que entra já corre e a que sai fica parada no último quadro;
  nenhuma duração nem índice de palavra muda. A última cena não tem transição de saída. Na GPU, um
  `fade` pode ter até 20 pixels com diferença de até 8 níveis; o teste aceita isso.
- **Perspectiva não repete bit a bit na GPU.** Com mais de uma cena em perspectiva na mesma página do
  navegador, de 0 a 125 de 300 quadros mudaram entre renders. Não se vê (73,7 dB no pior quadro
  capturado), mas a regra de render duplo falha. Repete com a cena isométrica, com render por software e
  com uma cena em perspectiva por trecho, cada um num navegador novo, que é o que o render faz quando
  o elemento declara `constraints.perspective`. O mecanismo dentro da GPU não foi provado.
  `preserve-3d` também não serve: muda conforme a ordem dos quadros.

## Fases não feitas

Entram só quando uma peça pedir. `docs/identidade-animacao-lotus.md` diz por que nenhuma marca as usa
hoje.

| Item | Desenho escolhido | Esforço |
|---|---|---|
| `BarChartRace` (B) | Posição de cada barra interpolada entre os passos da série, para a ordem não pular. Precisa de série real com fonte. | 1 dia |
| `MirroredRankBars` (B) | Geometria SVG com `interpolate`. | meio dia |
| `Letterbox` (D) | Barras que entram e saem, com a área útil lida pelo lint. | meio dia |
| `PaperCutout` (D) | Recorte com borda branca e sombra dura sobre um PNG com transparência aprovado; o contorno nunca é calculado em runtime. Falta o PNG da Shiva. | meio dia |
| `MeshGradient` (F) | Canvas 2D de baixa resolução com pontos de cor em órbita, ampliado com suavização. | meio dia |
| `FilmDamage` (F) | Sorteio por `random(seed, quadro)` em canvas 2D, com flicker limitado pelo lint de flash. | meio dia |
| Templates (H) | Tipografia cinética, palavras até a sigla, produto com tipografia cinética, demonstração matemática, tela dividida com contador, faixa de manchete, corte anotado e flat. Um por peça aprovada; os elementos de que dependem já existem, menos os do flat. | 1 a 2 dias cada |
| `Globe` (K) | `geoOrthographic` do `d3-geo`, já no pacote. Sem `three.js`. | 1 dia |
| `SeamlessLoop` (L) | `loopPhase(frame, period)` nos elementos de fundo, campo opcional `loop` no documento e aviso do lint quando o começo e o fim não batem. | 1 dia |
| Tipografia 3D (M) | Cópias do texto deslocadas e mais escuras, sem perspectiva. | 1 dia |

## Sobras da implementação de 21 e 22/12/2026

### Dependem de uma resposta do usuário

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S1 | Feita. Mesa da Pixel em perspectiva (`scene.support-desk`), vista antes das outras cinco marcas. | As cenas das outras cinco foram aprovadas em 22/12 («Aprovo todas»). O protótipo isométrico e os objetos chapados não entraram; uma cópia fica em `artifacts/melhorias-2026-12/prototipo-profundidade/fb86489.patch`, só na máquina local. | `animation/src/elements/scene/` |
| S2 | Feita. Ambientes das outras cinco marcas, sobre a base de `elements-perspective.md`. | Shiva Labs, AtomX, Cygana, IRISAC e Lotus aprovadas pelo usuário em 22/12 («Aprovo todas»), sem personagem na cena. | `animation/src/elements/scene/` |
| S3 | Personagens no motor: os personagens principais, a turma de clientes e o olho da Cygana. Hoje só existem pranchas fora do Git. | Depois da forma escolhida: redesenhar em SVG/React com ids estáveis; poses de ofício e expressões de lado; uma versão de cor que não suma na parede da Pixel; fundo mais claro atrás dos escuros na AtomX e no IRISAC; balcão e bancada mais baixos para a personagem de cadeira de rodas; teste da boca com 5 s de narração; o olho em movimento; a duração real das falas. Antes de publicar: unir os nomes dos desenhos aos ids do elenco, regravar as pranchas com a borda escolhida, comparar o tatu com o mascote da Copa de 2014 e buscar marca registrada dos nomes. O pinguim leva na descrição da peça o crédito «Tux, por Larry Ewing e The GIMP». | elemento novo, `docs/identidade-animacao-lotus.md` |
| S4 | Se os objetos chapados ficarem, dois ajustes: legenda sobre objeto que se move e primeiro segundo parado. | Um aviso do lint para objeto que passa sob a legenda, que serve também à versão escolhida na S1. | `animation/src/lint/` |
| S5 | Transição própria de cada marca. | Mais um `kind` na tabela `DRAW`, no validador e no C#. | `animation/src/runtime/transitions.ts`, `validate/document.ts`, Core |
| S6 | Logotipos: vetor da Lotus, versão certa em cada fundo, horizontais vermelhas do site. O fecho da Lotus falha de propósito sem o arquivo. | Comparar os SVG do site com o manual (o SHA-256 do arquivo atual mudou em relação à cópia de 15/12) e gerar de novo `logos.data.ts`. | `animation/src/brand/logos.data.ts`, `animation/scripts/build-brand-logos.ts` |

O que cada ambiente precisa (S2). Os objetos vêm da tabela «Objetos, luz e proibições» de
`docs/identidade-animacao-lotus.md`; entram os que a primeira cena usa, e o resto fica para quando uma peça pedir. O tamanho
está em linhas de código e é estimado pela Pixel, a única medida: umas 25 por objeto, mais umas 150 de cena, manifesto e
testes.

| Ordem | Marca | Objetos da primeira cena | O que falta na base | Tamanho |
|---|---|---|---|---|
| feita | Pixel | HD, plugue, notebook, teclado, mouse, caneca, bloco, caneta | nada | 194 de objetos, 134 de cena (medido) |
| feita | Shiva Labs | cooler com pás que giram, bateria, memória, base do notebook aberta, chave de fenda no suporte, bandeja, manta, etiqueta, calor | nada; o furo com fundo, a sombra de um sólido sobre outro e o tracejado (`relief.ts`, `dashes.ts`) servem às outras | 143 na base, 375 de objetos, 217 de cena (medido) |
| feita | AtomX | rack, patch panel, switch, organizador, plugue, tomada, etiqueta, bobina | nada; a parede, o cabo e o sólido em pé servem às outras | 474 na base, 209 de objetos, 257 de cena (medido) |
| feita | Cygana | janela, celular e folha de rascunho em dois estados (tracejado e pronto), recado, cursor | nada; a luz de borda dura (`spotlight.ts`) serve às outras; o palco sem mesa é o `RoomStage` | 79 na base, 236 de objetos, 249 de cena (medido) |
| feita | IRISAC | balcão em curva com parte baixa, balão, campainha, placa que vira, senha, relógio | nada; a cúpula, o plano inclinado e a sombra por plano servem às outras | 58 na base, 249 de objetos, 359 de cena (medido) |
| feita | Lotus | mesa em losango, quatro abas que dobram, peça facetada, pasta do caso, switch; notebook, telas e cooler vêm das outras cenas | nada; a dobradiça e o objeto em outro tamanho (`hinge.ts`, `carry.ts`) servem às outras | 127 na base, 175 de objetos, 246 de cena (medido) |

A Lotus ficou por último porque pega objetos emprestados das outras. Custo de render da mesa da Pixel: 38 a 47 ms por quadro
no rascunho em GPU (três renders), contra 46 a 54 dos objetos chapados e 85 a 90 do protótipo em perspectiva.

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S7 | O lint confere só a régua orgânica: nada no documento diz que a peça é anúncio. | Campo opcional de destino no documento, com a régua de `zones.py`. | `composition/types.ts`, `validate/document.ts`, `lint/`, Core, fixtures, `#contratos` | nenhuma |
| S8 | Superfície com nome errado só falha no render. | Conferir o nome contra o kit na validação, em TypeScript e C#. | `validate/props.ts`, `AnimationPropValidator.cs` | nenhuma |
| S10 | Overlay com um quadro totalmente opaco é recusado (`render.overlay_not_rgba`): o Chromium grava PNG sem transparência. Uma transição entre duas cenas de tela cheia cai nisso. | Aceitar o PNG sem alfa como opaco e convertê-lo. | `animation/render/lib/render.mjs`, `png.mjs` | nenhuma |
| S12 | Os templates pintam o próprio fundo e não seguem a superfície da marca. | Versão nova do template quando uma peça de marca o usar. | `animation/src/templates/` | uma peça |
| S13 | Branco fixo em `data.line-chart`, `MapCommon`, `ui.reaction-mascot` e na cena de número do `data-sound`. Os que escrevem `fg` sobre `accent` (fecho com CTA, selos e pílulas) também precisam ser conferidos em fundo claro. | Tinta da superfície, em versão nova do elemento. | `animation/src/elements/` | uma peça |
| S14 | Amarelo `#FFD60A` com texto preto é o padrão de `ui.cta-end-card` e fixo em `curiosity.scene`: é a pílula vetada. | Cor da marca como padrão, na v2 dos dois. | `elements/ui/cta-end-card/`, `templates/curiosity/` | nenhuma |
| S15 | Uma cena tem uma superfície só. | Manter; rever se uma peça precisar de dois fundos de marca. | `animation/src/runtime/` | uma peça |
| S16 | Medidas fixas no código: tamanhos (200, 72 e 64) e quadros (6 e 10) do fecho, célula acesa a 6%, grade de 72 px. | Levar ao kit da marca se alguma precisar de outro valor. | `elements/brand/sign-off/`, `texture/brand-ground/` | uma peça |
| S17 | Um `transform` que continua depois da entrada muda pixels conforme a ordem dos quadros. Hoje é disciplina de quem escreve. | Regra no lint de determinismo. | `animation/scripts/` | nenhuma |
| S18 | Não há faixa de efeitos sonoros no documento (só narração, música e `sonify`). | Faixa opcional com assets aprovados. | documento, áudio do render, Core | uma peça |
| S19 | A marca está em três lugares (`brand.json`, `motion_base.py`, `animation/src/brand/`) e já divergiu uma vez. | Um teste que compara os três e só aceita diferença declarada (a Pixel e a Lotus mantêm `accentDeep`, `accentLight` e `problem` antigos porque documentos podem citá-los). | `scripts/tests/` | nenhuma |
| S20 | O validador de Lottie confere a estrutura, não cada número. | Acrescentar o caso quando um arquivo real falhar no runtime. | `validate/lottie.ts`, `AnimationLottie.cs` | um arquivo real |
| S21 | Repetir um render e comparar exige um script descartável. O arquivo de `--hashes` traz dados do ambiente, então compará-lo inteiro sempre acusa diferença. | `render:example --repeat N`, com os quadros que diferem e o PSNR; e um comando que compara só os quadros de dois arquivos de `--hashes`. | `animation/scripts/render-example.ts` | nenhuma |
| S22 | `lint:example` usa um `dist/` velho sem avisar. | Comparar as datas de `dist/` e das fontes. | `animation/scripts/lint-example.ts` | nenhuma |
| S23 | `npm run new` não tem `--help` e cria props de texto mesmo para elemento de mídia. | Aceitar `--help` e um esqueleto por categoria. | `animation/scripts/new-template.ts` | nenhuma |
| S24 | No estouro horizontal, o lint aponta sempre `/props/y`. | Apontar `/props/x` ou a largura. | `animation/src/lint/analyze.ts` | nenhuma |
| S25 | A suíte dourada roda por software, mas espera a trava da GPU. | Dispensar a trava, como o `lint:example`. | `animation/tests/golden/run.ts` | nenhuma |
| S26 | O exemplo de Lottie não abre num projeto: é preciso importar os assets e trocar os ids à mão. | Comando que importa os assets do exemplo e salva a revisão com os ids certos. | `animation/scripts/` | nenhuma |
| S27 | Não há folha de poses de um personagem do motor. | Comando que gera cena, expressões e silhueta. | `animation/scripts/` | S3 |
| S28 | A legenda embutida nos templates ainda enche o bloco por contagem de palavras e pode terminar em artigo ou conjunção. | Versão nova de cada template com a separação da `text.caption` v3 (vista e aceita pelo usuário em 22/12). Os documentos existentes ficam na versão deles. | `animation/src/templates/` | nenhuma |
| S29 | Com uma ou duas palavras por bloco, a `text.caption` v3 ainda separa verbo e complemento em inglês («night so you \| can sleep»). | Mais casos na tabela de palavras em inglês, com teste; a regra não usa gramática. | `animation/src/elements/` | nenhuma |
| S30 | O teste de integração do renderer grava em `artifacts/animation-f1` do checkout principal, mesmo rodando de uma worktree. | Gravar na raiz da árvore em que o teste roda. | `animation/render/` | nenhuma |
| S31 | Para testar só o que foi commitado numa worktree compartilhada é preciso montar uma cópia à mão. | `run_tests.py --commit <ref>`, que monta a cópia, roda e apaga. | `scripts/run_tests.py` | nenhuma |
| S32 | O recorte de polígono por um plano está repetido em três arquivos da base das cenas. | Uma função só, com os goldens das cenas iguais. | `animation/src/elements/scene/perspective/` (`body.ts`, `ahead.ts`, `relief.ts`) | nenhuma |
| S33 | `render:example` não regrava um arquivo que já existe: corrigir um vídeo no mesmo caminho pede mover o antigo à mão. | Opção que guarda o anterior com outro nome e só troca quando o novo termina. | `animation/scripts/render-example.ts` | nenhuma |
| S34 | Não há comando para ver quadros soltos antes do render; cada agente fez o seu script. | Comando que recebe o documento e os quadros e grava uma folha, por software e sem a trava da GPU. | `animation/scripts/` | nenhuma |
| S35 | A legenda pode trocar de tom no meio de uma frase sem que nada avise. | Aviso do lint quando a troca não cai entre duas frases. | `animation/src/lint/` | nenhuma |
| S36 | Nada cobra o crédito do pinguim («Tux, por Larry Ewing e The GIMP») na entrega de uma peça. | Aviso na entrega quando o documento usa `penguin`, com o texto pronto para a descrição. | `animation/src/lint/`, `skills/clipforge-animation-composer/` | nenhuma |
| S37 | Na GPU, cinco quadros do balcão do IRISAC não se repetem de um render para outro: 28 a 30, 131 e 133 de `reception-counter-demo.json`. A diferença fica na área do balão que está entrando e não se vê (perto de 67 dB no quadro). Deu igual em 4 renders com a correção da legenda e em 4 sem ela. O golden, que roda por software, passa. | Achar o que muda no balão que entra e repetir 4 renders com os quadros iguais. | `animation/src/elements/scene/reception-counter/`, `animation/src/elements/scene/objects/reception.ts` | nenhuma |
| S38 | O golden grava o que estiver na tela: um desenho errado na primeira gravação passa a ser o certo. A cena que dá erro já para o comando. | Gravar a folha dos quadros junto com um `--update` de suíte nova, para ser vista antes do commit. | `animation/tests/golden/run.ts` | nenhuma |
| S39 | `render:example` falha com `render.bundle_mismatch` se `dist/` é recompilado enquanto ele espera na fila. | Copiar o `dist/runtime` para a pasta da execução antes de entrar na fila. | `animation/scripts/lib/example-input.ts` | nenhuma |
| S40 | A etiqueta «BACKUP» do HD da `scene.support-desk` v3 sai com 31 px no post e 29 px no anúncio, abaixo dos 32 recomendados. | Letra maior na etiqueta, em versão nova da cena. | `animation/src/elements/scene/support-desk/` | próxima mudança na mesa |
| S41 | As cenas da AtomX e do IRISAC, com personagem, não cabem na área de anúncio (x 120 a 780, y 288 a 1248). Na AtomX, o rosto passa de x 780 em mais de 100 px. No IRISAC, só cabe com o título em 60 e a legenda em 40, que encosta no prego da placa; a placa e o relógio ficam em parte fora. | Lugar de anúncio nas duas cenas, em versão nova, sem mudar o post. AtomX: personagem à esquerda, virado para a direita (`PERSON` x -322); rack em x -165; tomada em (-335, -290), etiqueta em (-335, 12) e cabo subindo em x 157; título 74 e legenda em y 447. IRISAC: prego em (-272, -346), relógio em (92, -286), balões 56 px mais baixos, `PERSON` x 48; título 74 e legenda em y 502, tamanho 46. Exemplo e teste com `assertInAdArea`, que hoje não confere o lado direito do rosto (`facesInAd`). | `animation/src/elements/scene/network-room/`, `animation/src/elements/scene/reception-counter/`, `animation/tests/helpers/person-caption.ts` | aprovação das propostas em quadro parado |

### A conferir com trabalho real

- Nenhum elemento novo foi visto com narração real: as transcrições dos exemplos são sintéticas.
- Um Lottie exportado do After Effects, com a licença conferida antes.
- Prévia do Studio contra o render, pixel a pixel, com Lottie e com transição («Comparar o quadro»).
- O Studio aberto na tela com os elementos novos, o campo `layerRef` e um fade entre dois mapas.
- As superfícies de Cygana, AtomX, IRISAC e Lotus em imagem, e a legenda da marca em duas linhas: só
  os números de contraste e de medida foram conferidos.
- Serrilhado das bordas inclinadas em 1080 × 1920.
- O amarelo e o movimento em peças já salvas em `data/`: ninguém abriu.
- Reconhecimento das marcas por outra pessoa, cansaço do vermelho em vídeo e leitura no celular.

## O que fica de fora

- 60 fps e outros formatos de quadro. `#animacao-principios` fixa 30 fps e 1080 × 1920; a extração de
  vídeo, as palavras em quadros, o lint e os hashes dependem disso.
- Shaders WebGL próprios e `GLTransition`: a suíte dourada roda por software e o render na RX, e o
  hash não é comparável. Só como extra, com critério de aceite próprio.
- `lottie-web` com expressões e Lottie de origem sem licença conferida.
- Simulação de partículas ou física por passos; blur de sombra ou brilho.
- Bibliotecas de animação com relógio próprio (GSAP, anime.js) sem adaptador.
