# Motor de animação: o que falta

Só o que ainda não foi implementado. O que está pronto está descrito em `docs/index.html#motor-animacao` (e nas
`#animacao-*`) e nas Skills `clipforge-animation-engine` e `clipforge-animation-composer`; os valores por marca, em
`docs/identidade-animacao-lotus.md`; como criar um elemento, em
`skills/clipforge-animation-engine/references/new-template.md`; as decisões do usuário, em `docs/pendencias.md`.
Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum, apague o
arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número: um número que falta já foi
feito ou descartado.

## Elementos e templates que entram quando uma peça pedir

`docs/identidade-animacao-lotus.md` diz por que nenhuma marca usa estes itens hoje.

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

## Itens em aberto

### Dependem de uma resposta do usuário

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S3 | Personagens: falta o teste da boca com 5 s de narração real, com a duração real das falas, e a busca de marca registrada dos nomes. | O teste da boca pode ser feito já; a busca, quando ele der os nomes. | `animation/src/elements/character/` |
| S42 | Personagens em pixel art. Os estilos 1 (bonequinho) e 2 (corpo inteiro) foram aprovados e vivem no estúdio `pixelstudio/`, com giro, andar, fala e as cinco salas, fora do motor. | Só se um vídeo do motor precisar deles: levar ao motor com giro, andar, fala e as roupas (polo, maçom, químico e equipe), e as salas no mesmo tamanho de pixel. | `animation/src/elements/character/`, `animation/src/elements/scene/` |
| S5 | Transição própria de cada marca. | Mais um `kind` na tabela `DRAW`, no validador e no C#. | `animation/src/runtime/transitions.ts`, `validate/document.ts`, Core |
| S6 | Logotipos: vetor da Lotus, versão certa em cada fundo, horizontais vermelhas do site. O fecho da Lotus falha de propósito sem o arquivo. | Comparar os SVG do site com o manual (o SHA-256 do arquivo atual mudou em relação à cópia de 15/12) e gerar de novo `logos.data.ts`. | `animation/src/brand/logos.data.ts`, `animation/scripts/build-brand-logos.ts` |
| S41 | As cenas da AtomX e do IRISAC, com personagem, não cabem na área de anúncio (x 120 a 780, y 288 a 1248). Na AtomX, o rosto passa de x 780 em mais de 100 px. No IRISAC, só cabe com o título em 60 e a legenda em 40, que encosta no prego da placa; a placa e o relógio ficam em parte fora. | Aprovadas as propostas em quadro parado: lugar de anúncio nas duas cenas, em versão nova, sem mudar o post. AtomX: personagem à esquerda, virado para a direita (`PERSON` x -322); rack em x -165; tomada em (-335, -290), etiqueta em (-335, 12) e cabo subindo em x 157; título 74 e legenda em y 447. IRISAC: prego em (-272, -346), relógio em (92, -286), balões 56 px mais baixos, `PERSON` x 48; título 74 e legenda em y 502, tamanho 46. Exemplo e teste com `assertInAdArea`, que hoje não confere o lado direito do rosto (`facesInAd`). | `animation/src/elements/scene/network-room/`, `animation/src/elements/scene/reception-counter/`, `animation/tests/helpers/person-caption.ts` |
| S62 | Gestos das seis marcas, as cinco transições e os exemplos de Lottie e fórmula: prontos, à espera da resposta. Os gestos continuam propostos no documento de identidade. | Marcar como decisão o que ele aprovar e refazer, em versão nova, o que ele recusar. | `docs/identidade-animacao-lotus.md`, `animation/src/brand/gesture.ts`, `runtime/transitions.ts` |
| S63 | Regras que o documento de identidade assume sem resposta: logotipo com corte seco, Rosa Destaque como cor do problema na Lotus, título com peso 600 no motor e 800 no anúncio, texto cinético até 200 px, sem título em degradê e o andamento da trilha de cada braço. | Confirmar uma a uma e ajustar o documento e os kits só no que mudar. | `docs/identidade-animacao-lotus.md`, `animation/src/brand/` |
| S64 | Trajetória da Lotus (2020, 2022, 2024, 2026) e séries reais para o DataSound e os gráficos. | Com as datas confirmadas e cada série com fonte, fazer uma peça de cada para aprovação. | documentos novos |
| S65 | A mesa da Lotus tem quatro abas, sem o IRISAC. | Se ele quiser o IRISAC, quinta aba em versão nova da cena. | `animation/src/elements/scene/meeting-table/` |
| S66 | Os manuais 2027 não estão guardados num lugar só. | Pasta única fora do Git com os seis PDFs, com o SHA-256 citado pelos kits. | `animation/src/brand/`, `docs/identidade-animacao-lotus.md` |
| S67 | Personagens principais em pixel art sem nome, mania, frase e voz; roupas à espera (polo da Lotus, segunda roupa de maçom, macacão ou jaleco na Shiva Labs). | Com as respostas, uma ficha por personagem no canal e a roupa escolhida como padrão. | `skills/clipforge-story-animation/channels/lotus.md`, `pixelstudio/acervo/personagens/` |
| S68 | A Cygana não tem sala nem personagem principal em pixel art. | Se ele quiser: desenho aprovado em quadro parado, depois a sala, no padrão das outras cinco. | `pixelstudio/` |
| S69 | Os cinco vídeos de história não têm voz: são três por vídeo, com mulheres e uma criança, e a voz clonada é uma só. | Com as vozes definidas, gravar ou gerar, ajustar o tempo dos planos (o limite é 50 s) e mixar. Depende da S60. | `pixelstudio/comandos/voz.py`, `artifacts/melhorias-2026-12/historias/` |
| S70 | Peças do Palco preto tech com a voz pt-BR v3: a pasta `artifacts/animation-f4-v3` não foi encontrada. | Se ele ainda quiser, gerar de novo, já com a voz escolhida. | documentos do Palco preto tech |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S7 | O lint confere só a régua orgânica: nada no documento diz que a peça é anúncio. | Campo opcional de destino no documento, com a régua de `zones.py`. | `composition/types.ts`, `validate/document.ts`, `lint/`, Core, fixtures, `#contratos` | nenhuma |
| S8 | O nome da superfície é conferido contra a lista de todas as marcas. A superfície de outra marca passa na validação e só falha no render. | Conferir o nome contra o kit da marca do documento, em TypeScript e C#. | `validate/props.ts`, `AnimationPropValidator.cs` | nenhuma |
| S10 | Overlay com um quadro totalmente opaco é recusado (`render.overlay_not_rgba`): o Chromium grava PNG sem transparência. Uma transição entre duas cenas de tela cheia cai nisso. | Aceitar o PNG sem alfa como opaco e convertê-lo. | `animation/render/lib/render.mjs`, `png.mjs` | nenhuma |
| S12 | Os templates pintam o próprio fundo e não seguem a superfície da marca. | Versão nova do template quando uma peça de marca o usar. | `animation/src/templates/` | uma peça |
| S13 | Branco fixo em `data.line-chart`, `ui.reaction-mascot` e na cena de número do `data-sound`. Os que escrevem `fg` sobre `accent` (fecho com CTA, selos e pílulas) também precisam ser conferidos em fundo claro. | Tinta da superfície, em versão nova do elemento. | `animation/src/elements/` | uma peça |
| S14 | Amarelo `#FFD60A` com texto preto é o padrão de `ui.cta-end-card` e de `label.speed-badge`, e fixo em `curiosity.scene`: é a pílula vetada. O mesmo amarelo é padrão em `text.title-band`, `text.caption` (`punch` e `minimal`), `ui.spec-table` e `ui.reaction-mascot`. | Cor da marca como padrão, na versão nova dos três primeiros; nos outros, a cor vira escolha declarada. | `elements/ui/`, `elements/label/speed-badge/`, `elements/text/`, `templates/curiosity/` | nenhuma |
| S17 | Um `transform` que continua depois da entrada muda pixels conforme a ordem dos quadros. Hoje é disciplina de quem escreve. | Regra no lint de determinismo. | `animation/scripts/` | nenhuma |
| S18 | Não há faixa de efeitos sonoros no documento (só narração, música e `sonify`). | Faixa opcional com assets aprovados. | documento, áudio do render, Core | uma peça |
| S19 | A marca está em quatro lugares (`brand.json`, `motion_base.py`, `animation/src/brand/`, `pixelstudio/estudio.py`) e já divergiu uma vez. | Antes da ORG S12, um teste que compara os quatro e só aceita diferença declarada (a Pixel e a Lotus mantêm `accentDeep`, `accentLight` e `problem` antigos porque documentos podem citá-los). | `scripts/tests/` | nenhuma |
| S21 | Repetir um render e comparar exige um script descartável. O arquivo de `--hashes` traz dados do ambiente, então compará-lo inteiro sempre acusa diferença. | `render:example --repeat N`, com os quadros que diferem e o PSNR; e um comando que compara só os quadros de dois arquivos de `--hashes`. | `animation/scripts/render-example.ts` | nenhuma |
| S22 | `lint:example` usa um `dist/` velho sem avisar. | Comparar as datas de `dist/` e das fontes. | `animation/scripts/lint-example.ts` | nenhuma |
| S23 | `npm run new` não tem `--help` e cria props de texto mesmo para elemento de mídia. | Aceitar `--help` e um esqueleto por categoria. | `animation/scripts/new-template.ts` | nenhuma |
| S24 | No estouro horizontal, o lint aponta sempre `/props/y`. | Apontar `/props/x` ou a largura. | `animation/src/lint/analyze.ts` | nenhuma |
| S25 | A suíte dourada roda por software, mas espera a trava da GPU. | Dispensar a trava, como o `lint:example`. | `animation/tests/golden/run.ts` | nenhuma |
| S26 | O exemplo de Lottie não abre num projeto: é preciso importar os assets e trocar os ids à mão. | Comando que importa os assets do exemplo e salva a revisão com os ids certos. | `animation/scripts/` | nenhuma |
| S27 | Não há folha de poses de um personagem do motor. | Comando que gera cena, expressões e silhueta. | `animation/scripts/` | S3 |
| S28 | A legenda embutida nos templates ainda enche o bloco por contagem de palavras e pode terminar em artigo ou conjunção. | Versão nova de cada template com a separação da `text.caption` v3 (vista e aceita pelo usuário em 22/12). Os documentos existentes ficam na versão deles. | `animation/src/templates/` | nenhuma |
| S29 | Com uma ou duas palavras por bloco, a `text.caption` v3 ainda separa verbo e complemento em inglês («night so you \| can sleep»). | Mais casos na tabela de palavras em inglês, com teste; a regra não usa gramática. | `animation/src/elements/` | nenhuma |
| S30 | O `run_tests.py` já manda o teste de integração do renderer gravar na worktree; rodado direto, o padrão do `run.mjs` ainda é o checkout principal. | Gravar na raiz da árvore em que o teste roda. | `animation/render/` | nenhuma |
| S31 | (Mesmo trabalho da SKI S15.) Para testar só o que foi commitado numa worktree compartilhada é preciso montar uma cópia à mão. | `run_tests.py --commit <ref>`, que monta a cópia, roda e apaga. | `scripts/run_tests.py` | nenhuma |
| S32 | O recorte de polígono por um plano está repetido em dois arquivos da base das cenas. | Uma função só, com os goldens das cenas iguais. | `animation/src/elements/scene/perspective/` (`body.ts`, `relief.ts`) | nenhuma |
| S33 | `render:example` não regrava um arquivo que já existe: corrigir um vídeo no mesmo caminho pede mover o antigo à mão. | Opção que guarda o anterior com outro nome e só troca quando o novo termina. | `animation/scripts/render-example.ts` | nenhuma |
| S34 | Ver quadros soltos antes do render ainda pede um script. O comando dos quadros dourados (`run.ts --doc --frames --out`) grava os quadros, mas exige uma suíte, espera a trava da GPU e não monta a folha. | Comando que recebe o documento e os quadros e grava uma folha, por software e sem a trava. | `animation/scripts/` | nenhuma |
| S35 | A legenda pode trocar de tom no meio de uma frase sem que nada avise. | Aviso do lint quando a troca não cai entre duas frases. | `animation/src/lint/` | nenhuma |
| S36 | Nada cobra o crédito do pinguim («Tux, por Larry Ewing e The GIMP») na entrega de uma peça. | Aviso na entrega quando o documento usa `penguin`, com o texto pronto para a descrição. | `animation/src/lint/`, `skills/clipforge-animation-composer/` | nenhuma |
| S37 | Na GPU, cinco quadros do balcão do IRISAC não se repetem de um render para outro: 28 a 30, 131 e 133 de `reception-counter-demo.json`. A diferença fica na área do balão que está entrando e não se vê (perto de 67 dB no quadro). Deu igual em 4 renders com a correção da legenda e em 4 sem ela. O golden, que roda por software, passa. | Achar o que muda no balão que entra e repetir 4 renders com os quadros iguais. | `animation/src/elements/scene/reception-counter/`, `animation/src/elements/scene/objects/reception.ts` | nenhuma |
| S38 | O golden grava o que estiver na tela: um desenho errado na primeira gravação passa a ser o certo. A cena que dá erro já para o comando. | Gravar a folha dos quadros junto com um `--update` de suíte nova, para ser vista antes do commit. | `animation/tests/golden/run.ts` | nenhuma |
| S39 | `render:example` falha com `render.bundle_mismatch` se `dist/` é recompilado enquanto ele espera na fila. | Copiar o `dist/runtime` para a pasta da execução antes de entrar na fila. | `animation/scripts/lib/example-input.ts` | nenhuma |
| S40 | A etiqueta «BACKUP» do HD da `scene.support-desk` v3 sai com 31 px no post e 29 px no anúncio, abaixo dos 32 recomendados. | Letra maior na etiqueta, em versão nova da cena. | `animation/src/elements/scene/support-desk/` | próxima mudança na mesa |
| S4 | Nada avisa quando um objeto que se move passa por baixo da legenda, nem quando a legenda cobre um objeto que importa. | Aviso do lint com a caixa da legenda e a dos objetos marcados. | `animation/src/lint/` | nenhuma |
| S53 | A base das salas em pixel art (`pixelstudio/motor/motor.py`) apaga linhas de 1 pixel pintadas com cor fixa, mancha superfícies grandes e claras e recorta o personagem pela cor do fundo. As peças boas de cada sala (cabo, rack, poltrona, notebook, janela redonda, porta à direita) ficaram nos arquivos das cenas. | Ao levar ao motor: juntar as peças numa biblioteca só, incluir a cor fixa na chave do filtro e entregar o personagem com máscara. | `animation/src/elements/scene/` | S42 |
| S54 | No estúdio em pixel art, a legenda não desvia sozinha de rosto e mão, e a conferência não vê corpo que desliza nem efeito próprio do vídeo sobre um rosto. | Posição da legenda escolhida pelas caixas de cabeça e mão; os dois avisos no `confere`. | `pixelstudio/estudio.py` | nenhuma |
| S56 | Letra de placa se desfaz de longe, o texto que entra caindo passa por cima dos rostos e a poeira forte vira fila de bolas. | Aviso de tamanho mínimo em toda placa; entrada que não atravessa rosto; mais bolas em vez de bolas maiores. | `pixelstudio/` | nenhuma |
| S57 | Faltam mão no close, vista de cima, deitado, abraço em objeto, objeto pequeno legível e bigode que não pareça sorriso; a troca `puxar` para `levantar_objeto` desce o braço, `t0` vale para o ator inteiro, `cor` tem dois sentidos e o close aceita 12 expressões contra 8 do corpo. | Desenhos novos conforme um roteiro pedir; tempo inicial por ação; tinta de luz com nome próprio; as mesmas expressões nos dois. Aproveitar as mãos grandes, as poses de criança e a luz por personagem feitas nos vídeos (seção 6 de cada relatório). | `pixelstudio/` | nenhuma |
| S58 | Cores copiadas à mão entre corpo e close; lustre em pedaços no fundo do close; objeto solto que some com a câmera inclinada. | Uma tabela de cores só; esconder lustre no close; rever a comparação de profundidade. Os vídeos aprovados têm de sair iguais (`pixelstudio/tests/`). | `pixelstudio/` | nenhuma |
| S59 | O roteiro em texto não gera o esqueleto do vídeo, e ninguém viu os vídeos tocando antes da entrega. | Gerar os planos do `video.py` a partir da tabela do roteiro; prévia vista em movimento e num celular. | `pixelstudio/comandos/novo.py`, Skill `clipforge-story-animation` | nenhuma |
| S60 | No estúdio em pixel art, erro de nome só aparece ao desenhar, a ordem dos argumentos dos móveis varia, o acervo tem itens sem imagem e a mistura não iguala vozes. | `planos` recusa efeito, parâmetro e `estado` desconhecidos; `exemplo` em todos os móveis do acervo; cela só com o objeto da mão; ajuste de volume por fala na lista de mixagem, sem achatar sussurro. | `pixelstudio/` | primeiro vídeo com voz |
| S61 | O `final` do estúdio em pixel art usa uma trava própria e não pede vez ao agendador da máquina: pode rodar ao lado de um render pesado. | Medir com `scheduler.py --measure` e pedir a vez com uma linha própria em `job-resources.json`. | `pixelstudio/motor/render_.py`, `scheduler/` | máquina livre |
| S43 | As cenas da Lotus e da Cygana, com personagem, só foram feitas para post. | Quadros parados em formato de anúncio, com o rosto e o que importa em x 120 a 780 e y 288 a 1248, para o usuário ver antes de mudar a cena. | `animation/src/elements/scene/meeting-table/`, `light-studio/` | uma peça de anúncio |
| S44 | Na `scene.light-studio` com o olho, o «AJUSTE» passa 53 px da margem mais rígida por alguns quadros. | Rever a posição em versão nova da cena. | `animation/src/elements/scene/light-studio/` | próxima mudança na cena |
| S45 | Na mesa da Pixel em anúncio, parte do notebook fica fora da área livre. Rosto, título, legenda e HD ficam dentro. | Notebook menor ou mais ao centro, em versão nova da cena. | `animation/src/elements/scene/support-desk/` | junto da S40 |
| S46 | Salas vetoriais e personagem visto de todos os lados: prontos no projeto, com testes das cinco salas (`rooms.test.ts`). Faltam os quadros dourados, a documentação e a versão da Skill; falta ver em vídeo o passo mais curto (`STRIDE`, em `perspective/walk.ts`), que mudou o andar nas cinco salas; e o personagem ainda não senta, não se apoia nem pega objetos. | Ver o andar, fechar quadros dourados e documentação e guardar as salas como peças para uso futuro. | `animation/src/elements/scene/rooms/`, `animation/tests/` | nenhuma |
| S47 | Nem toda superfície de marca tem quadro dourado. | Uma peça curta por superfície. | `animation/tests/golden/` | nenhuma |
| S48 | Não há comando para ver os oito clientes numa mesma cena. | Folha com um quadro por cliente, junto do comando da S34. | `animation/scripts/` | S34 |
| S49 | O teste da legenda confere mão e corpo só nos principais; nos clientes, só a mão; e em nenhum confere os objetos. | Estender o teste aos clientes e aos objetos marcados. | `animation/tests/helpers/person-caption.ts` | nenhuma |
| S50 | A legenda não aceita um bloco mais curto: pedir duas palavras ainda junta três. | Quebra escolhida por trecho, em versão nova do elemento. | `animation/src/elements/text/caption/` | nenhuma |
| S51 | Um exemplo novo pode quebrar um teste que lê todos os exemplos, e o teste da própria cena não mostra. | Dizer na reference `new-template.md` quais testes rodar ao criar um exemplo. | `skills/clipforge-animation-engine/references/` | nenhuma |
| S52 | A posição do personagem, da legenda e dos objetos ainda sai por tentativa; mudar o desenho de um personagem obriga a regravar os quadros dourados de todas as cenas que o usam; e não há comando que diga em que quadro começa cada frase, estado e gesto. | Comando que lista os quadros de cada gesto e as áreas ocupadas; poucos quadros dourados por cena com personagem. | `animation/scripts/`, `animation/tests/golden/` | nenhuma |
| S71 | Lousa dev, Pill na palavra-chave, Curiosidade pt-BR e Mapas só têm exemplo com material de demonstração. | Uma peça de cada, com história real, para aprovação. | documentos novos | uma pauta |
| S72 | O tom do Sonify foi inferido pelo nome do formato, sem ouvir as referências. | Ouvir as referências com o usuário e ajustar `minHz`, `maxHz`, `scale` e a forma de onda padrão; documento salvo não muda. | `animation/src/composition/types.ts`, `animation/src/audio/sonify.ts` | escuta do usuário |

### A conferir com trabalho real

- Margens do lint: são uma proposta tirada de números de terceiros. Rever com prévias no celular.
- Desenhos do cooler, da placa e do rack, por alguém da bancada.
- Nenhum elemento novo foi visto com narração real: as transcrições dos exemplos são sintéticas.
- Um Lottie exportado do After Effects, com a licença conferida antes.
- Prévia do Studio contra o render, pixel a pixel, com Lottie e com transição («Comparar o quadro»).
- O Studio aberto na tela com os elementos novos, o campo `layerRef` e um fade entre dois mapas.
- Personagens principais em formato de anúncio (os exemplos são de post) e dois renders deles na GPU, comparados.
- A `text.caption` v3 fora do modo pílula.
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
