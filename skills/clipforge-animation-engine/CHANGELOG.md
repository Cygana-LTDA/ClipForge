# Changelog

## 0.57.3 (2027-01-01)

- **O manual das rotas saiu (2027-01-01).** `references/api.md` guarda só o que a rota não diz: perfis do render, ponteiro da revisão, catálogo velho, limites dos quadros, pastas. Para que serve cada rota se procura em [`rotas-da-api.md`](../rotas-da-api.md).

## 0.57.2 (2026-12-29)

- `references/overlay.md`: nenhum template entra no overlay, só elementos com alpha; o texto dizia as duas coisas. O efeito sonoro num gráfico aponta para o lugar certo (o link «história» abria a Skill de som).

## 0.57.1 (2026-12-29)

- `references/overlay.md` dizia que narração e efeito se fazem na sequência. A sequência só tem o som da gravação e uma música: o texto diz isso e onde o efeito existe.

## 0.57.0 (2026-12-29)

- Manda procurar na biblioteca antes de criar template. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **O que atrapalhou quem produziu os vídeos (2026-12-28).** Opções e versões novas; documento salvo dá os mesmos quadros.
  - Uma cena de template aceita `layers` por cima (v2 do documento): fonte, logotipo ou legenda sem refazer o template.
  - Templates v4: `curiosity.scene`, `keyword-pill.scene`, `story.hook-reveal`, `story.myth-truth`, `data-sound.metric` e `data-sound.sequence`.
  - Texto que cabe e respeita a quebra: `text.marker-highlight`, `text.kinetic-word-stack`, `text.formula-block` e `label.source-footnote` v2; `text.scene-title` e `basic.text` v3.
  - Peças: `media.image` e `media.ken-burns` v2 (PNG recortado, deslize sem zoom), `basic.block` v2 (`still`, `corners`), `diagram.curved-arrow` v2, `diagram.tree` v2 (`cueWords`), `data.timeline-scroll` v2 (`startIndex`), `data.line-chart` v3 (`showGrid`), `data.sprite-swarm` v2 e `data.ghost-icon` v2 (`baby-neutral`).
  - Salas sem narração: `at` em cada tomada e `showLabel` (`references/elements-perspective.md`).
  - Sonify: `scale: "range"`, som próprio por cena em `scenes` e o tom em CSV (`references/audio.md`).
  - Avisos novos: `lint.transition.texts_mixed`, `lint.gradient.banding` e `environment.build_stale`. O brilho padrão da marca e a legenda da cena que sai não geram aviso.
  - Erro novo na validação: `props.shots.start_missing`, para a tomada de sala que só falhava no render.
  - O Studio mostra, conta e edita as camadas por cima de um template (`references/studio.md`).
- **Legenda corrigida, sobre imagem clara, com faixa e trecho próprio (2026-12-28).** Tudo opcional; documento salvo dá os mesmos quadros.
  - `audio.narration.captionFixes` (v2 do documento) troca ou esconde uma palavra da legenda pelo índice.
  - `text.caption` v7: `over`, `bandColor`, `fromWord` e `toWord`, também na versão nova de cada template com legenda.
- **Folga na cena por palavras e fonte sem página (2026-12-28).** Campos opcionais da v2; documento salvo não muda.
  - `timing.tailFrames` segura a cena por palavras durante a pausa que vem depois dela.
  - `data[].source` aceita `origin` (`document` ou `calculation`) com `note` no lugar de `url`, e a série pode ter um ponto só.
  - A leitura do render traz mesmo `output.audio`, como `references/audio.md` já dizia, e `waitReason` enquanto o trabalho espera na fila.
- **Endereço da identidade das marcas (2026-12-27).** O documento foi para `docs/planos/`; os links das references acompanham.
- **0.56.0 (2026-12-25).** Reúne as entradas sem versão logo abaixo, até a versão anterior.

- **Lint em até quatro navegadores (2026-12-25).** Cerca de quatro vezes mais rápido, com as mesmas regras e os mesmos achados (`docs/index.html#animacao-lint-fila`).

- **Curva na tela (2026-12-25).** O motor e o documento não mudam.
  - O Studio edita a curva de cada trecho arrastando, pelo teclado ou digitando, e ganha desfazer e refazer (`references/studio.md`).
  - Os pontos de um valor também se arrastam, criam e apagam na tela, e um valor fixo começa a se mover por ali. No celular, a imagem fica presa no alto enquanto se mexe.
  - O caminho se arrasta sobre a imagem da prévia, na vertical e na horizontal.

- **0.55.0 (2026-12-25, padrões).** Opção nova; nenhum desenho publicado muda e nada disso é padrão.
  - `motion.pattern` v1: uma camada repetida em linha, grade, círculo, espalhada ou por um caminho, com atraso ou fase por cópia, variação por semente e exceções. Guia em `references/elements-frames.md`; exemplos `animation/examples/pattern-demo.json` e `pattern-wide-demo.json`.
  - Tipo de prop `pattern` e erros `pattern.*` (`docs/index.html#animacao-padrao`).
  - `npm run sheet -- <doc>.json --seeds 1,2,3,4,5,6`: folha de variações, uma linha por semente.
  - O lint mede cada cópia; avisos `lint.pattern.text_covered` e `lint.pattern.copy_off_screen`.

- **Pendências 138, 139, 141 e 154 (2026-12-25).** Opções em versões novas; documento salvo sai igual.
  - `diagram.icon-draw` v2 (base do `laptop`), `data.bar-reveal` v2 (`max`), `basic.text` v2 (`anchor`), `text.caption` v6 (`keywordTextColor`) e `map.reveal` v2 (`centerLongitude`).
  - Erro `props.route.crosses_border` na validação e avisos `lint.caption.keyword_contrast` e, por vínculo, `lint.text.wobble`.
  - `dev-board.scene` v3 e `flow.handoff` v3: o mesmo `laptop` de base fechada.
  - Guias de marca indicam essas v3; os exemplos passam à versão nova onde ela desenha igual.

- **Três ajustes pequenos (2026-12-24).** Nenhum desenho muda.
  - Quadro ou trecho visto sozinho depois do fim do vídeo da camada sai como na peça inteira, sem `render.video_start_after_end` (`references/elements-media.md`).
  - O modelo vertical que o `npm run new` cria já passa no `lint:determinism`.
  - A lista do que o `squash` amassa tem a mesma prova em TypeScript e em C# (`animation/fixtures/layer-hosting/cases.json`).

- **Avisos da prova deitada (2026-12-24).** `x` do `basic.text`, cor da palavra-chave no `pill` e a maior barra do `data.bar-reveal`. Só texto.

- **0.54.0 (2026-12-24, conjunto).** Opções novas; nenhum desenho publicado muda e nada disso é padrão.
  - `motion.move` v3 leva várias camadas como um desenho só, e um grupo pode levar outro. Guia em `references/elements-frames.md`; exemplos `animation/examples/group-demo.json` e `group-wide-demo.json`.
  - Valor animado com `link`: segue o tempo da camada, da cena ou do vídeo, o valor de outra camada ou o lugar dela na tela (`docs/index.html#animacao-vinculo`).
  - `ui.progress-bar` v1 (`references/elements-metrics.md`) e `diagram.follow-arrow` v1 (`references/elements-diagram.md`); exemplos `link-demo.json` e `link-wide-demo.json`.
  - `npm run curves` desenha também o que segue outra camada.

- **0.53.0 (2026-12-24, caminho).** Opções novas; nenhum desenho publicado muda e nada disso é padrão.
  - Tipo de prop `path` e ponto de andamento por `node` (`docs/index.html#animacao-caminho`).
  - `motion.path` v1: de 1 a 8 camadas andam por uma linha, com fila, direção e linha à vista opcionais. Guia em `references/elements-frames.md`; exemplos `animation/examples/path-demo.json` e `path-wide-demo.json`.
  - `map.route` v1: rota entre 2 a 8 lugares do mapa, pelo caminho mais curto no globo ou num arco, que leva camadas. Guia em `references/elements-map.md`; exemplos `route-demo.json` e `route-wide-demo.json`.
  - `npm run path` desenha o trajeto sobre a peça, para aprovar antes do vídeo.
  - `npm run path:nodes` escreve os nós de uma forma pronta ou da linha de um SVG, do qual só lê o `d`.

- **0.52.0 (2026-12-24, movimento vivo).** Opções novas; nenhum desenho publicado muda e nada disso é padrão.
  - Curvas `elastic(n,força)` e `bounce(n,altura)`, com batidas e picos em quadros inteiros.
  - Valor animado com `repeat` (recomeçar, vai e volta, somar) e `wobble` (tremor com semente).
  - `motion.move` v2: `squash` amassa um ícone nas batidas do quique. Guia em `references/elements-frames.md`; exemplo `animation/examples/live-demo.json`.
  - Avisos do lint: `lint.flash.red`, `lint.flash.sustained`, `lint.flash.stripes` e `lint.text.wobble`.
  - `npm run curves` desenha também o que se repete e o que treme.

- **As famílias na tela deitada (2026-12-24).** Nenhum desenho vertical muda, salvo o primeiro quadro de `diagram.icon-draw` com `drawFrames: 1`, que já mostra o ícone.
  - Mapas, diagramas, dados, fundos, mídia, textos, legenda, assinatura e `data-sound.*` v3 aceitam 1920 × 1080. O arranjo de cada um está na reference da família.
  - `fit: whole` e `fit: travel` para foto em pé, só na horizontal (`references/elements-media.md`).
  - Marca `data-cf-moves`: o lint aceita o texto que o próprio elemento traz de fora da tela (`references/lint.md`).
  - Formato do projeto fixo depois da primeira revisão (`animation.format_fixed`), render que continua dos trechos prontos e `environment.disk_space` (`references/api.md`).

- **Overlay na tela deitada (2026-12-24).** O overlay sai no formato do documento e entra numa sequência do mesmo formato. `overlay.size_unsupported` deixou de existir; a sequência recusa tamanho diferente com `sequence.graphics.size_mismatch` (`references/overlay.md`).

- **Lint na fila da máquina (2026-12-24).** O lint deixa de rodar dentro do pedido.
  - `POST …/lint` responde 202 com um job quando não há resultado em cache; terminado, peça de novo (`references/api.md`).
  - A entrega sem lint conhecido o roda como primeira etapa do job e, com erro, falha com `animation.lint_blocking` e as mesmas issues. Com lint conhecido, o 422 continua.
  - `lint:example` espera a vez em vez de parar a fila inteira com a trava de medição.

- **Template novo já no formato certo (2026-12-24).** `npm run new` recebe `--format vertical|horizontal|both`. Sem ele, pergunta a quem está no
  terminal, ou para com as três opções quando não há ninguém. O que sai para a vertical não muda (`references/new-template.md`, seção 2).

- **Dois avisos na tela deitada (2026-12-24).** Nenhum bloqueia a entrega (`references/lint.md`).
  - `lint.picture.cropped`: foto ou vídeo em pé com `cover` que mostra menos da metade da altura.
  - `lint.text.touching`: nomes vizinhos colados em `data.scale-compare`.

- **Quadros dourados e imagens de exemplo (2026-12-24).** Nenhum desenho muda.
  - `--suite a,b,c` em `tests/golden/run.ts`; argumento que ele não conhece é erro.
  - `make-placeholders.mjs <arquivo>` gera só aquela imagem.
  - Suíte `media`, com `media-demo.json`: foto, zoom e vídeo na vertical, que ainda não tinham quadro de referência.

- **0.51.0 (2026-12-24, a tela chega aos elementos).** Nenhum desenho vertical muda.
  - `basic.text`, `basic.solid` e `motion.move` aceitam 1920 × 1080, com arranjo próprio.
  - Manifesto v2: `formats.horizontal` diz o que muda na duração e nas medidas das props. A v1 continua lida.
  - `useScreen()` dá o tamanho e as áreas da tela ao componente. Como fazer a horizontal de uma entrada: `references/new-template.md`, seção 9.
  - A guarda do quadro e `StrokeLayer` cobrem as duas telas, com a prova da camada em movimento também na horizontal.

- **0.50.0 (2026-12-24, documento horizontal).** Nenhum desenho vertical muda.
  - O documento v2 aceita 1920 × 1080, até 20 minutos e 800 cenas (`references/document-contract.md`, «Horizontal»). A vertical continua o padrão e com os limites de sempre.
  - Validador, renderer e lint usam a tela do documento; as áreas da horizontal vêm de `formats/`.
  - `constraint.size_unsupported` diz o que fazer, e também recusa `destination: "ad"` na horizontal. Erro novo no overlay: `overlay.size_unsupported`.

- **0.49.0 (2026-12-24, texto que vem de fora da tela).** Nenhum desenho muda.
  - O lint de área segura aceita o texto que um `motion.move` traz de fora da tela, ou leva para lá, quando ele só passa pela borda e para dentro da área (`references/lint.md`).
  - `npm run curves`: desenha a posição e a velocidade de uma camada no tempo, com os pontos em segundos, quadros e palavras.
  - `render:example --full` faz o MP4 em 1080 × 1920. Exemplo de antes e depois: `animation/examples/rhythm-demo.json`.

- **0.48.0 (2026-12-24, mover camada).** Elemento novo; nenhum desenho publicado muda.
  - `motion.move` v1: outra camada da cena anda, cresce, gira ou muda de opacidade, com valores animados (`references/elements-frames.md`). Exemplo: `animation/examples/move-demo.json`.
  - Ponto por palavra (`word`) em todo valor animado, pelo tempo da transcrição.
  - Erro `props.layer_ref.ground`: `motion.move` apontando a camada de fundo.
  - O lint de layout mede também os pontos e os extremos de cada valor animado (`references/lint.md`).

- **0.47.0 (2026-12-24, valor animado no contrato).** Nenhum desenho muda e nenhum item publicado usa ainda.
  - Tipo de prop `track`: um número fixo ou com pontos no tempo e curva por trecho, conferido igual em TypeScript e C# (`docs/index.html#animacao-documento`).
  - Erros `curve.*` e `track.*`, e os avisos `track.segment_short` e `track.ramp_short` (`docs/index.html#animacao-validacao`).

- **0.46.2 (2026-12-23).** **Os testes citados passam pelo `scripts/run_tests.py` (23/12/2026).** Só texto.

- **0.46.1 (2026-12-23, trilhas que a máquina tem).** Nenhum desenho muda.
  - `GET /tracks` lista as trilhas e, sem o catálogo na máquina, diz os caminhos procurados (`references/api.md`).

- **0.46.0 (2026-12-23, aviso de legenda sobre objeto).** `lint.caption.object_overlap` passa a ver o mascote, o logotipo do fecho, o bloco, o aparelho, o cursor e a mídia numa caixa (`references/lint.md`). Nenhum pixel muda e nenhum exemplo do repositório ganhou aviso.

- **0.45.1 (2026-12-23, uma imagem por item).** Nenhum desenho muda.
  - `npm run preview` desenha uma imagem de cada item do catálogo, para a biblioteca. Item novo precisa aparecer num exemplo; peça solta entra em `animation/examples/parts-demo.json` (`references/package-and-templates.md`).

- **0.45.0 (2026-12-23, peças na tinta do fundo).** Versões novas de onze peças que desenhavam branco ou cinza fixo e sumiam em fundo claro ou na cor da marca. No escuro, os mesmos pixels (`references/elements-brand.md`).
  - `data-sound.metric` e `data-sound.sequence` v3 ganham `surface` (`references/template-data-sound.md`). O Sonify soa igual.

- **0.44.0 (2026-12-23, bancada em anúncio e racks abaixo do título).** Versões novas; as antigas desenham o mesmo.
  - `scene.repair-bench` v3: `area: ad` afasta a câmera e tira a chave de fenda de baixo da legenda. Exemplo: `animation/examples/repair-bench-ad-demo.json`.
  - `scene.server-room` v3: em `detail` as portas dos racks começam abaixo do título (`references/elements-perspective.md`).

- **0.43.0 (2026-12-23, só personagem em pixel art).** O usuário mandou apagar os personagens do motor que não são pixel art. Fica a `pixel-person`, com o mesmo desenho.
  - Saem `character.team`, `character.eye` e, de `character.client`, `gecko`, `pen-sketch`, `armadillo`, `multimeter`, `fuzzy`, `anteater` e `penguin`, com o aviso `lint.credit.required` e a opção `--clients` de `sheet`. Documento que cite um deles é recusado com uma mensagem que diz o que usar (`references/elements-characters.md`).
  - As salas fechadas e o `scene.light-studio` recebem `character.client`. No balcão da `scene.reception-room`, quem entra dá a volta por trás.

- **0.42.0 (2026-12-23, boca em inglês, avisos de legenda, cenas e tinta).** Documento existente fica na versão dele, com os mesmos pixels.
  - `character.client` v3: `lang` diz o idioma da fala, e a boca abre uma vez em *fine* ou *make* (`references/elements-characters.md`). Exemplo: `animation/examples/english-speech-demo.json`.

- **0.41.0 (2026-12-23, destino da peça e comandos de conferência).** Nenhum desenho muda.
  - `destination` opcional no documento v2 (`organic` ou `ad`): em anúncio o lint usa a área livre do anúncio e avisa com `lint.safe_area.ad` (`references/lint.md`). Sem o campo, nada muda.
  - Studio: escolha do destino, guia da área do anúncio e só as superfícies da marca do documento (`references/studio.md`).
  - Comandos `moments` (quadro de cada frase, estado e gesto; `--areas` mede as caixas), `import:example` (salva um exemplo pela API, com os `assetId` certos) e `poses` (estados de um personagem numa folha) em `references/package-and-templates.md`.
  - O overlay aceita o quadro totalmente opaco, que antes parava com `render.overlay_not_rgba` (`references/renderer-cli.md`).

- **0.40.0 (2026-12-23, legendas, cor da marca, cenas e comandos).** Documento existente fica na versão dele, com os mesmos pixels.
  - `text.caption` v5: `blocks` escolhe onde a legenda quebra, a separação por sentido vale em inglês e o destaque usa a cor da marca, trocável em `keywordColor` (`references/captions.md`).
  - Versão nova dos templates com legenda (`story.*`, `keyword-pill.scene`, `curiosity.scene`, `tech-stage.scene`, `dev-board.scene`, `flow.handoff`) e de `ui.cta-end-card`, `label.speed-badge`, `text.title-band`, `ui.spec-table` e `ui.reaction-mascot`: o amarelo com preto deixa de ser padrão e continua disponível por prop.
  - `scene.support-desk` v4: etiqueta maior no HD e `area: ad`. `scene.light-studio` v3: o recado fica dentro da margem conservadora. As cinco salas fechadas estão documentadas (`references/elements-perspective.md`).
  - A superfície de outra marca é recusada na validação. `scene.reception-room` e `scene.server-room` v2: placa e etiqueta na área segura.
  - Comandos `sheet` e `compare:hashes`; `render:example` com `--repeat` e `--replace`; `new` com `--help` e três pontos de partida; o golden grava uma folha no `--update` e não pega mais a trava da GPU.
  - Três avisos no lint: `lint.caption.object_overlap`, `lint.caption.tone_mid_sentence` e `lint.credit.required`. O estouro para o lado aponta o `x`. Regra `no-resting-transform` no lint de determinismo. O erro do render traz a causa.

- **0.39.5 (2026-12-23, o estilo fica com o canal).** Regra de cor da Lotus só no guia do kit dela; energia da trilha, abertura e entrada de template novo são escolhas. `studio.md` diz onde medir fluidez. O motor não muda.

- **0.39.4 (2026-12-22, personagem principal na mesa da Lotus Squad).** Exemplo de `scene.meeting-table` com o principal da Lotus Squad, que aponta a pasta do caso e acompanha os itens. Exemplo: `animation/examples/meeting-table-team-demo.json`.

- **0.39.3 (2026-12-22, personagem principal no balcão do IRISAC).** Exemplo de `scene.reception-counter` com o principal do IRISAC de pé atrás do balcão: ele ouve cada conversa e toca a campainha. Exemplo: `animation/examples/reception-counter-team-demo.json`.

- **0.39.2 (2026-12-22, personagem principal na sala da AtomX).** Exemplo de `scene.network-room` com o principal da AtomX, que aponta a tomada quando o ponto liga; a legenda fica na parede, acima do dedo. Exemplo: `animation/examples/network-room-team-demo.json`.

- **0.39.1 (2026-12-22, mãos na fala).** Em `character.team`, cada frase da fala troca os braços: gesto aberto, braço solto, mão à frente e mão no bolso ou na cintura (`references/elements-characters.md`). As props não mudaram.

- **0.39.0 (2026-12-22, tatu redesenhado).** `character.client` v2: o tatu tem casco grafite redondo nas costas, pele cinza, orelhas pequenas e focinho fino, com as mesmas poses e a bola. A v1 deixa de aceitar `armadillo`, porque o desenho lembrava o Fuleco; os outros sete não mudaram. A Skill diz onde usar `rim` (`references/elements-characters.md`).

- **0.38.1 (2026-12-22, personagem principal na bancada).** Em `character.team`, a ponta do indicador toca o ponto (antes era a mão fechada) e o sorriso do IRISAC levanta a mão do lado de cá, sem cobrir o que está na frente dele (`references/elements-characters.md`). O teste da legenda confere também o corpo. Exemplo: `animation/examples/repair-bench-team-demo.json`.

- **0.38.0 (2026-12-22, olho da Cygana).** `character.eye`: o olho do símbolo só em linhas, com dois braços, poses e falas nas palavras (`references/elements-characters.md`). `scene.light-studio` v2 o recebe em `person`: ele pega o recado num bloco no chão e cola na janela (`references/elements-perspective.md`).

- **0.37.0 (2026-12-22, personagem na mesa da Lotus).** `scene.meeting-table` v2: um cliente da turma no chão, na frente da mesa, com a legenda ao lado; a mão vai à pasta e acompanha os itens (`references/elements-perspective.md`).

- **0.36.1 (2026-12-22, sala da AtomX rearrumada para o personagem).** Em `scene.network-room` com `person`, o personagem fica à direita do rack, a bobina sai, o cabo sobe de trás do rack e a legenda vai para a parede, sem nada por baixo (`references/elements-perspective.md`). O exemplo passa ao `pen-sketch`. Em `scene.reception-counter`, passos no mesmo quadro não fazem mais um balão atravessar outro. Sem personagem, a sala não muda.

- **0.36.0 (2026-12-22, personagens principais).** `character.team`: o personagem principal de cada marca, com seis estados e a fala, no mesmo lugar de cena que um cliente (`references/elements-characters.md`). A figura gira de verdade, então vira para os dois lados sem espelhar. Exemplos: `animation/examples/team-demo.json` e `animation/examples/support-desk-team-demo.json`.

- **0.35.0 (2026-12-22, cena com personagem em anúncio).** `text.scene-title` v2 ganha `area` (a coluna livre em anúncio) e `text.caption` v4 ganha `align`, para a legenda começar na mesma linha do título. O formato e os personagens que cabem estão em `references/elements-perspective.md`, «Legenda com personagem, em anúncio». As versões anteriores não mudaram. Exemplos: `animation/examples/support-desk-person-ad-demo.json` e `animation/examples/repair-bench-person-ad-demo.json`.

- **0.34.2 (2026-12-22, personagem na sala da AtomX).** Exemplo de `scene.network-room` com o multímetro, que aponta a tomada quando o ponto liga. O personagem fica maior e, se for alto, encolhe para não cobrir o cabo: o palco de sala passa a respeitar `room` (`references/elements-perspective.md`). Sem personagem, nada muda. Exemplo: `animation/examples/network-room-person-demo.json`.

- **0.34.1 (2026-12-22, personagem no balcão do IRISAC).** Exemplo de `scene.reception-counter` com a pessoa em cadeira de rodas atrás da parte baixa: ela reage a cada conversa e toca a campainha, com a legenda no tampo, longe da mão (`references/elements-perspective.md`). O lugar do personagem subiu 26 px para isso; sem personagem, nada muda. Exemplo: `animation/examples/reception-counter-person-demo.json`.

- **0.34.0 (2026-12-22, personagem na bancada).** `scene.repair-bench` v2 recebe um personagem de pé na frente do notebook: a mão vai à etiqueta e aponta a bateria, com a legenda ao lado da cintura (`references/elements-perspective.md`). A v1 não mudou. Exemplo: `animation/examples/repair-bench-person-demo.json`.

- **0.33.0 (2026-12-22, legenda com personagem).** `scene.support-desk` v3: a legenda fica ao lado da cintura do personagem, com o bloco de notas mais baixo (`references/elements-perspective.md`, «Personagem na cena»). O lugar na cena ganha `room`, o limite de altura do personagem, e os testes ganham a conferência da mão contra a legenda.

- **0.32.0 (2026-12-22, mesa de encontro da Lotus).** `scene.meeting-table`: quatro abas se abrem em volta de um losango preto, um objeto de cada braço chega e todos se juntam na pasta do caso (`references/elements-perspective.md`). A base ganha a dobradiça (`hinged`, `leaf`), a pedra facetada (`stone`) e o objeto de uma cena em outra (`carried`, `sized`). A caixa arredondada que muda pixels conforme a ordem dos quadros entra na tabela de `references/new-template.md`. Exemplo: `animation/examples/meeting-table-demo.json`.

- **0.31.0 (2026-12-22, balcão do IRISAC).** `scene.reception-counter`: conversas dos dois lados convergem para a campainha de um balcão em curva, com uma parte mais baixa. A base ganha formas redondas e planos inclinados (`references/elements-perspective.md`), e a legenda, a regra de trocar de tom entre frases (`references/captions.md`). Exemplo: `animation/examples/reception-counter-demo.json`.

- **0.30.1 (2026-12-22, começo do estúdio de luz).** Em `scene.light-studio` o círculo atravessa a janela desde o quadro 0 e o rascunho se desenha à vista, com o cursor puxando a moldura da imagem. Passo novo: `drawAt` / `drawAtWord` (`references/elements-perspective.md`). A v1 mudou de desenho antes de qualquer peça usá-la.

- **0.30.0 (2026-12-22, estúdio de luz da Cygana).** `scene.light-studio`: janela, celular e folha tracejados no escuro e prontos dentro de um círculo de luz; o cursor aperta o botão e um recado cola (`references/elements-perspective.md`). A base ganha a luz de borda dura (`pool`, `inTwoStates`). Exemplo: `animation/examples/light-studio-demo.json`.

- **0.29.0 (2026-12-22, sala técnica da AtomX).** `scene.network-room`: o cabo sobe do rack com cotovelos de 45°, encaixa na tomada e acende até o ponto. A base ganha o palco de sala, com parede, piso e sólidos em qualquer direção (`references/elements-perspective.md`). Exemplo: `animation/examples/network-room-demo.json`.

- **0.28.0 (2026-12-22, bancada da Shiva Labs).** Nova cena em perspectiva, `scene.repair-bench`: o cooler de um notebook aberto sai, recebe o nome, volta, é parafusado, gira e solta o calor (`references/elements-perspective.md`). A base ganha o furo com fundo (`well`), a sombra de um sólido sobre outro (`withShadows`) e o tracejado (`dashed`). Exemplo: `animation/examples/repair-bench-demo.json`.

- **0.27.0 (2026-12-22, personagem na mesa).** `character.client`: a turma de oito clientes, com boca, mão e estado seguindo as palavras da narração (`references/elements-characters.md`). `scene.support-desk` v2 recebe um personagem de pé na mesa, e a base das cenas em perspectiva ganha o lugar dele: ordem com os objetos, sombra da silhueta e mão que alcança (`references/elements-perspective.md`). Toda peça com o pinguim leva o crédito do autor. O exemplo da mesa passa para `text.caption` v3.

- **0.26.0 (2026-12-22, render de cenas em perspectiva).** Peça com mais de uma cena que declara `constraints.perspective` é cortada em um trecho por cena, cada um num navegador novo, para o render duplo repetir na GPU (`plan.cuts`, `references/renderer-cli.md`). Sem o campo, plano e entrada do renderer não mudam.

- **0.25.0 (2026-12-22, legenda por sentido).** `text.caption` v3: os blocos fecham um sentido em vez de encher por contagem, em pt-BR e inglês, sem terminar em artigo, preposição ou conjunção quando há outro corte (`references/captions.md`). Props e desenho da v2; v1 e v2 não mudaram. O aviso de legenda coberta por transição passa a usar os blocos que cada modo desenha de verdade.

- **0.24.0 (2026-12-22, traço inclinado e camadas em círculo).** O lint mede a espessura de borda e de traço SVG de um elemento inclinado pelos cantos reais dele (`references/lint.md`): um traço que passava pode ser acusado, e o contrário. A validação recusa camadas que se hospedam em círculo enquanto estão na tela juntas (`props.layer_ref.cycle`); antes só o render falhava.

- **0.23.0 (2026-12-22, cenas em perspectiva).** Base para montar cenas em perspectiva (câmera, mesa, sólidos, sombra, desenho e texto nas faces) e a primeira cena, `scene.support-desk`, a mesa do suporte da Pixel (`references/elements-perspective.md`). Exemplo: `animation/examples/support-desk-demo.json`, com transcrição própria em `animation/examples/transcripts/`.

- **0.22.1 (2026-12-22, perspectiva na GPU).** Registrado que um elemento com `matrix3d` em perspectiva não repete os quadros bit a bit na GPU, e o que usar no lugar (`references/new-template.md`, seção 4).

- **0.22.0 (2026-12-22, referência de camada).** Tipo de prop `layerRef`, usado por `motion.clip-wipe`, `motion.zoom-pulse`, `ui.window-frame` e `layout.split-screen`. Um id que não é de outra camada da cena vira erro da validação (`props.layer_ref.not_found`), em vez de falhar só no render, e o id deixa de contar palavras em `text.reading_speed`. O valor no documento não muda.

- **0.21.0 (2026-12-22, lint de texto inclinado).** O lint mede contraste, tamanho e contorno de texto girado ou em perspectiva pelos cantos reais da linha, e não pela caixa reta em volta (`references/lint.md`). Um texto que passava pode agora ser acusado de pequeno: a caixa reta aumentava o tamanho dele.

- **0.20.0 (2026-12-21, hash dos quadros do exemplo).** `npm run render:example` aceita `--hashes <arquivo.json>` e diz o tempo de render sem a espera da fila.

- **0.19.0 (2026-12-21, sigla, fala e partículas).** Novos `text.acronym-reveal`, `text.title-pop` (`references/elements-kinetic-text.md`) e `texture.particles` (`references/elements-data.md`). Exemplos: `acronym-demo.json`, `title-pop-demo.json` e `particles-demo.json`.

- **0.18.0 (2026-12-21, legenda em janela).** `text.caption` v2 ganha o modo `window`: as palavras trocam dentro de uma janela de tamanho fixo, na régua de anúncio (`references/captions.md`). Os outros modos desenham igual. Exemplo: `animation/examples/caption-window-demo.json`.

- **0.17.0 (2026-12-21, números, listas e etapas).** Novos `data.counter-metric`, `data.stat-card`, `data.bar-reveal`, `data.progress-ring` e `data.timeline-scroll` (`references/elements-metrics.md`). Exemplo: `animation/examples/metrics-demo.json`.

- **0.16.0 (2026-12-21, janela e tela dividida).** Novos `ui.window-frame` e `layout.split-screen`, que apontam outra camada da cena por id (`references/elements-frames.md`). Exemplo: `animation/examples/frames-demo.json`.

- **0.15.0 (2026-12-21, revelação e pulso sobre outra camada).** Novos `motion.clip-wipe` e `motion.zoom-pulse`, que apontam outra camada da cena por id (`references/elements-frames.md`). Exemplo: `animation/examples/reveal-demo.json`.

- **0.14.0 (2026-12-21, transições entre cenas).** Num documento v2, `transition` da cena aceita `fade`, `wipe`, `slide`, `push` e `zoom`, com `durationFrames`, `curve` e `direction` (`references/document-contract.md`, «Transição de entrada»). O corte seco continua o padrão, e a v1 não muda.
  - A transição ocupa o começo da cena que entra e a anterior fica parada: nenhum início de cena, palavra ou áudio muda.
  - Códigos novos: `transition.first_scene` e `transition.too_long` (erros da validação); `lint.transition.reading_time` e `lint.transition.event_covered` (avisos do lint, `references/lint.md`).
  - `npm run test:transitions` compara, em pixels, a transição com o corte seco. Exemplo: `animation/examples/transitions-demo.json`.

- **0.13.0 (2026-12-21, superfícies das seis marcas e título de cena).** Os kits ganham as superfícies dos ambientes (mesa vermelha, tapete, prancheta, parede cinza, bancada clara, manta, sala rosa, abas da Lotus), com sombra dura, segundo tom, tintas próprias do card e forma da palavra-chave. `texture.brand-ground` desenha a mesa em módulos e a bancada em diagonal. Novo `text.scene-title`. No `text.marker-highlight`, cada letra troca de tinta quando a faixa passa por ela, para ler também em fundo claro. `dark` não muda de cor (`references/elements-brand.md`).

- **0.12.0 (2026-12-21, legenda da marca na régua de anúncio).** A pílula por fase e a `phrase` da `text.caption` v2 nascem em x 120 a 780, centro em y 1180, a área livre ao mesmo tempo em Reels, Meta Ads, TikTok e Shorts. A prop `x` ajusta o centro. A v1 continua onde estava (`references/captions.md`).

- **0.11.0 (2026-12-21, superfície com nome livre, legenda por fase e traço grosso).** O kit pode ter superfícies com qualquer nome, e cada uma traz a pílula da legenda no problema e na solução (`caption`).
  - `text.caption` v2: modo `phrase` e a prop `tone` no modo `pill` (`references/captions.md`). A v1 não muda.
  - `diagram.line-draw` v2: até 60 px e contorno (`references/elements-diagram.md`). A v1 não muda.

- **0.10.0 (2026-12-21, texto cinético).** Elementos novos `text.word-rotate`, `text.kinetic-word-stack`, `text.char-scramble`, `text.per-letter-scatter` e `text.marker-highlight`, todos v1 (`references/elements-kinetic-text.md`). O tamanho sai de uma tabela de larguras medida na fonte de cada kit (`node scripts/build-glyph-advances.ts`).

- **0.9.1 (2026-12-21, texto em Lottie).** Aviso novo do lint `lint.lottie.text_unmeasured`: o Lottie tem camada de texto, que o lint não mede (`references/lint.md`).

- **0.9.0 (2026-12-21, superfícies).** O kit da marca passa a ter superfícies nomeadas (`surfaces`): um fundo com as tintas que se leem nele. `texture.brand-ground` ganha `surface` (`dark` por padrão), e as outras camadas da cena seguem a cor dela por `useSurface()` e pelos tokens neutros. Todo kit tem `dark`, igual ao de antes: nenhum quadro muda (`references/elements-brand.md`, «Superfícies»).
  - Um elemento pode desenhar outra camada da cena dentro dele (`HostedLayer` e a estática `hosts`), sem mudar o contrato do documento.

- **0.8.1 (2026-12-21, personagens retirados).** Por ordem do usuário, saem o elemento `character.person` v1, o template `cast.counter` v1, os exemplos, os testes, as suítes douradas `character-person` e `cast-counter` e `references/elements-character.md`.
  - Documento salvo que os cite não renderiza mais: a validação responde `element.not_found` ou `template.not_found` no caminho da entrada e confere o resto (fixture `retired-character-entries`). Os ids não voltam com outro desenho.

- **0.8.0 (2026-12-21, Lottie).** Asset novo do tipo `lottie` e elemento `media.lottie` v1: uma animação Lottie do projeto numa caixa sem fundo, desenhada pelo `lottie-web` 5.13.0 (player SVG sem expressões, no bundle), com velocidade, início e repetição. Referência nova `elements-lottie.md`.
  - Só em documento v2; num documento v1 o asset dá `props.asset.kind_not_allowed`.
  - A importação aceita `.json` até 2 MiB e recusa expressão, efeito, imagem externa e fonte não embutida, com `issues` (código e caminho dentro do arquivo). O renderer confere de novo: `render.lottie_invalid` (saída 2) e `render.validator_unavailable` (saída 3).
  - `POST …/player-assets` devolve `data` nos Lotties.

- **0.7.0 (2026-12-21, movimento por marca).** Marcas novas `cygana`, `atomx`, `shiva-labs` e `irisac`, cada uma com guia. O kit passa a ter `gesture` e `look`, e os elementos novos se movem conforme a marca do documento (`references/elements-brand.md`).
  - Elementos novos `basic.block`, `texture.brand-ground` e `brand.sign-off`, todos v1.
  - `pixel.motion` muda para o gesto da Pixel. As entradas já publicadas que o liam usam os valores antigos, congelados em `MOTION_V1`: nenhum quadro publicado muda. Tokens novos `facet` e `problemInk` em `pixel` e `lotus`; os antigos ficam.
  - `npm run render:example` renderiza um exemplo em MP4 pela fila da máquina, com `--brand` para trocar o kit. O esqueleto de `npm run new` usa o movimento da marca.

- **0.6.0 (2026-12-21, fórmulas).** Elemento novo `text.formula-block` v1: TeX desenhado pelo KaTeX 0.19.1 (no bundle, sem rede), dividido em `terms[]` que entram em sequência e podem ser destacados (`references/elements-formula.md`).
  - Os dois validadores recusam TeX fora de uma gramática fechada: código novo `props.tex.invalid`, com o caminho do termo. O contrato do documento e o do manifesto não mudam.
  - As marcas ganham nove fontes locais `math.*` no fim da lista; nenhum elemento existente as usa e os quadros dourados não mudam.

- **0.5.2 (2026-12-18, reestruturação das Skills).** Só Markdown. O título deixa de dizer «(F1)»; a seção «Limites da F1», que dizia que o lint de layout ainda não existia, que os assets não tinham rota e que a transcrição da narração chegaria na F4, vira «Limites atuais», de acordo com `references/lint.md`, a rota de assets e a transcrição automática. `description` mais curta (481 → ~330 caracteres) e o `docs/index.html` citado por âncora em `document-contract.md` e `package-and-templates.md`.
  - Sumário («Conteúdo:») no topo das references com mais de 100 linhas.

- **0.5.1 (2026-12-18, first round of pending items after F6).** Patch on 0.5.0: Studio exchange and brand-guide tabs, a reading-speed rule, the video frame-0 fix, a golden harness fix and the dev-server font fix. No contract, manifest or composition change; saved revisions stay valid.
  - Studio (`references/studio.md`): two new tabs in the editor. *Exchange* exports the package of the current revision (`POST …/package`) and imports the answer in two steps (`…/imports/preview`, then `…/imports/apply` after an explicit confirmation, with the same bytes as read; 409 `animation.import_stale` asks for a new package, 422 lists the issues, the same file again shows "already applied"). *Brand guide* reads `GET /brands/{brand}/guide` (tone, do and don't, rhythm, colors, fonts drawn in the kit's own font, motion, templates). Pure logic in `frontend/src/animation/animationExchange.ts`. `frontend/vite.config.ts` now lets the dev server serve `animation/fonts` (`server.fs.allow`): since F5 the Studio Player did not load Caveat and JetBrains Mono under `vite dev` (the production build was not affected).
  - `text.reading_speed` counts only text the viewer reads for the first time (user, 17/12/2026). A text value identical to one of the previous scene (its props or any of its layers) does not count again, and a value repeated in the same props counts once; whole values, exact comparison, and only the immediately previous scene discounts. Persistent stages (`flow.handoff` node labels, `cast.counter` suppliers) and map country codes no longer warn falsely: the examples went from 5 warnings to 1 (`flow-handoff-demo`, scene 0, which carries props of later phases). Both validators (`validate/props.ts`, `validate/document.ts`, `AnimationPropValidator`, `AnimationDocumentValidation.Resolve`), shared fixture `documents/valid/reading-speed-persistent-text`, test `tests/reading-speed.test.ts`. It stays a warning (`references/document-contract.md`).
  - Video frames: the `frame` and `overlay` profiles now also extract the video frame shown at frame 0, which the runtime mounts and settles in `ready`. A frame request that skipped frame 0 (e.g. 10,40,70), or an overlay starting after it, failed with `runtime.asset_load_failed … f-000000.jpg` whenever frame 0 showed a video. The window rule moved to `AnimationVideoFrames.ProfileWindows` (Core), twin of `profileWindows`, and both are tested by the shared fixtures (`request` cases). Runtime, contracts and golden hashes unchanged.
  - Golden harness: the review page now decodes every image asset before the first seek, like step 2 of the runtime's `ready`. A JPEG drawn below half its natural size (the `flow.handoff` logo at 0.1×) was drawn either from the full-size decode or from a scaled JPEG decode, depending on whether the live compositor rastered it before the seek's `decode()`; the renderer always has the full-size decode, so the `flow-handoff` frames 800 and 834 were re-recorded to its pixels (up to 4 levels on the logo; renderer and runtime unchanged). New golden check "decode order": every frame is captured again in two fresh browser contexts, raster-first and decode-first, and must match (`FALHA decodificação`; `references/new-template.md`).

- **0.5.0 (2026-12-15, F6 of `docs/motor-animacao.md`).** GPT/Claude exchange, brand and motion guide, template authoring guide, the composer Skill and the F6 closing decisions. The F6 entries below are part of this version; the closing decisions (user, 15/12/2026):
  - Layout lint safe areas (`references/lint.md`): the blocking minimum area is unchanged (top 120, bottom 340, left 48, right 130); the conservative warning is now the organic Reels/TikTok/Shorts zone, top 200 and bottom 540 (y ≤ 1380), captions down to y 1460 (bottom 460), left 70 and right 200 unchanged (was the ad zone: top 290, y ≤ 1240, captions y ≤ 1300). The Studio guides import the same constants. Only lint verdicts change, never pixels; the API lint cache recomputes by itself.
  - New lint warning `lint.text.small`: `critical` text or caption drawn at 24 to under 32 px (24 px stays the blocking `lint.text.too_small`; secondary and decorative text are exempt). Accepted by the Core `AnimationLint.Codes`. Supporting labels that draw at 26–30 px are marked `secondary` (lint mark only, no pixel changes): `ui.terminal` lines, `diagram.flowchart` node and edge labels, `diagram.bit-boxes` bits, `ui.spec-table` cells and headers, and chips (`label.chip`, the `curiosity.scene` and `tech-stage.scene` labels). A story that needs these larger gets a new element version on demand.
  - Entrance overshoot: a text that slams in larger than it settles (the `story.myth-truth` stamp at 2.4×) is no longer a false `lint.safe_area.minimum` when a sample lands right after `stampAt`. Only a sample within 12 frames of the text's first visible sample, followed within 15 frames by a sample of the same text more than 2% smaller, is skipped by the safe-area rules; settled, held, growing, exiting or moving text is judged at every sample. Moving `stampAt` to dodge the lint is no longer needed.
  - `template.dev_board.pen_over_text` no longer warns for annotation steps (`circle`, `underline`, `scribble`): they mark a text on purpose. `dev-board-demo.json` has no such warning now (`references/template-dev-board.md`).
  - `data-sound.metric` v2 and `data-sound.sequence` v2: the same templates with `layout` defaulting to `safe` (`reference` still available, blocking the delivery); v1 keeps `reference` as default and its frames. Sonify plays both versions. The examples moved to v2; golden suite `data-sound` re-recorded and new suite `data-sound-v1` keeps the F2 hashes (`references/template-data-sound.md`).
  - Map flags: Spain (ES) and Mexico (MX) are bundled (`HEAVY_FLAG_ALLOW` in `scripts/build-map-data.ts`, +~168 KB, runtime ~1.09 MB); the other 12 heavy flags stay out on demand (`references/elements-map.md`).
  - Overlay without audio is a decided rule, not an open question: revisions with narration, music or Sonify stay refused (`overlay.audio_not_allowed`); the sound of an overlaid piece is made in the sequence (`references/overlay.md`).
  - `references/new-template.md` points to the kit's brand guide (`animation/src/brand/<kit>.guide.ts`, `GET /api/animation/brands/{brand}/guide`).
- **F6 characters (2026-12-15).** Part of 0.5.0. `character.person` v1 (2.5D vector rig with joints computed on the curve points, no SVG `transform`; 15 actions, 7 expressions, mouth flapping on transcript words, brand rim light, flat shadow and floor shadow) and `cast.counter` v1 (the shop counter set built in centimetres and projected by a pinhole camera: named shots with real parallax and depth of field; owner, growing queue and 2–3 parties passing the blame), golden suites `character-person` and `cast-counter`, examples at 0 lint errors, `references/elements-character.md`. The style was approved by the user as the base for stories acted by characters; the script format lives in the composer Skill (`references/character-script.md`). A real 3D route (WebGL) stays for F7.
- **F6 `flow.handoff` and the `lotus` kit (2026-12-15).** Part of 0.5.0.
  - New template `flow.handoff` v1 (`references/template-flow-handoff.md`): the "empurra-empurra" stage, one persistent stage with seven phases (bounce, fault, trace, mismatch, fix, merge, close), continuity across the cut tested per phase, new icons (register, router, printer) next to the board icons, `textMark` with no alpha, golden suite `flow-handoff` (27 frames, both seek orders) and `flow-handoff-demo.json` at 0 errors and 0 warnings in the lint.
  - New brand kit `lotus` (Lotus Squad): `animation/src/brand/lotus.ts` reuses the Pixel token values (no copied numbers) and `animation/src/brand/lotus.guide.ts` is its pt-BR guide (Exo 2; red on black only for large titles; problem pill `gray600`, solution pill `accent`; never an orange or amber pill with dark text). Small overtitles are drawn in `fg` over the red glow: the pink measured 5.5:1 but reads badly (same hue as the glow), white measures 14.9:1.
  - Scaffold (`npm run new`): the generated safe area now reads `CONSERVATIVE_MARGINS` from the layout lint instead of a fixed, stale set of numbers (`tests/new-template.test.ts` covers it).
- **F6 GPT/Claude exchange and brand guide (2026-12-15, `docs/motor-animacao.md` §10 F6).** Part of 0.5.0.
  - `references/api.md`: `POST /projects/{id}/package` exports `clipforge.animation-package` v1 (basis, instructions in pt-BR or English, brief, format and limits, brand with its guide, the manifest catalog, project assets, music tracks, transcript words by index, current document); `POST /projects/{id}/imports/preview` and `…/imports/apply` take `clipforge.animation-import` v1 (the package `basis` copied unchanged plus one `clipforge.animation-document`, v2 or v1, whose `data[]` carries the sourced series), validated like `POST /revisions` before anything is written and idempotent by the file's SHA-256; codes `animation.import_stale` (409), `animation.import_invalid` and `animation.package_*` (422), issues `import.*` with document paths prefixed by `/document`.
  - Brand and motion guide per kit (`clipforge.animation-brand-guide` v1, `GET /brands/{brand}/guide`): `animation/src/brand/pixel.guide.ts` names tokens and templates only and the build resolves the values from `pixel.ts`, so the guide cannot drift; the API refuses a guide that does not match the manifest (`environment.brand_guides_invalid`/`_missing`). Read it before animating.
- **F6 composer Skill (2026-12-15).** Part of 0.5.0. `skills/clipforge-animation-composer/` 0.1.0 conducts a narrated piece from topic to MP4 over this engine's API; see its CHANGELOG.
- **F6 template authoring guide (`docs/motor-animacao.md` §10, "Guia para o Claude Code criar templates novos").** Part of 0.5.0.
  - New `references/new-template.md`: when to create versus reuse (on-demand rule), the scaffold step by step, manifest fields and prop conventions, duration rules, brand tokens, the determinism rules and the known workarounds (full-frame guard rect in SVG, no translucent text-shadow over moving B-roll, caption on its own layer, opaque dimming instead of alpha), `textMark` and the layout lint, `alpha` for overlay, versioning (a published version is immutable), golden frames (record, regenerate, never regenerate to hide a regression), the example and its lint, review in Git and a quality checklist.
  - New `npm run new -- template|element <group>.<name>` (`animation/scripts/new-template.ts`): generates the manifest, component, pure-logic helpers, test, example document and golden suite stub, and registers the entry above the `scaffold:*` marker lines of `src/catalog/entries.ts`, `src/catalog/components.ts` and `tests/golden/run.ts` (and the template id list of `tests/manifest.test.ts`). It validates the id, refuses an existing id, file or component name and writes nothing when a check fails; its tests (`tests/new-template.test.ts`) run on a temporary copy. The test `no scaffold placeholder survives in the package` stays red until the `[scaffold]` placeholders are replaced.
  - New `npm run lint:example -- examples/<file>.json` (`animation/scripts/lint-example.ts`): the layout lint of an example through the real renderer (`lint` profile, GPU and the shared heavy lock; `--software` skips both), without the API. Its frame sample mirrors `AnimationLint.SampleFrames`.
  - `references/package-and-templates.md` points to the guide and drops the duplicated steps; `SKILL.md` links the guide.

- **0.4.0 (2026-12-14, F5 of `docs/motor-animacao.md`).** Library templates ("Lousa dev", "Pill na palavra-chave", "Curiosidade pt-BR", "Mapas" and the narrative structures), overlay mode, project assets and video frames. The F5 entries below are part of this version; the closing fixes:
  - Chips in JetBrains Mono (approved by the user on 14/12/2026): `label.chip` v2 and `tech-stage.scene` v2 use the brand `mono` token (tracking 0.04 em); v1 of both stays in the catalog with the same frames. `curiosity.scene`, `story.myth-truth` and `story.rapid-facts` (new in F5) draw their chips in mono. `tech-stage-demo.json` moved to v2; golden hashes of `tech-stage`, `curiosity` and `story` regenerated.
  - New validation error `template.frame_beyond_scene` in both validators (shared fixtures with context `templates.context.json`): an intra-scene frame prop (`revealAt`, `stampAt`, the `at` of `curiosity.scene`, `steps[].from` of `dev-board.scene`) at or after the last frame of its scene, defaults included (`references/document-contract.md`, `narrative-structures.md`, `template-curiosity.md`).
  - New static warning `template.dev_board.pen_over_text`: the dev-board pencil touches the area of another visible text step; computed from the props before any render, shown in the Studio and written to the lint result (`references/template-dev-board.md`, `lint.md`).
  - `constraints.alpha: true` on every element that draws only its own shapes (`diagram.*`, `text.caption`, `text.selection-box`, `text.title-band`, `text.typewriter`, `label.source-footnote`, `label.speed-badge`, `label.handle-watermark`, `data.*`, `ui.*`); templates, `basic.*`, `texture.grain` and `media.*` stay `false` (`references/overlay.md`).

- **F5 project assets and video frames (2026-12-14).** Part of 0.4.0.
  - `references/api.md`: the project asset store (`POST /projects/{id}/assets?fileName=` with the raw file, idempotent per SHA-256; list, metadata and content routes; `/validate?projectId=`), `POST /projects/{id}/player-assets` and the frame route for the Studio Player, and the codes `animation.asset_too_large`, `animation.asset_unsupported`, `animation.asset_invalid`, `animation.video_frames_limit`, `animation.video_start_after_end` and `animation.video_frames_failed`.
  - `references/elements-media.md`: videos are no longer cut at 30 s; only the frames the composition shows are extracted (absolute source indexes, exact frame count when the video ends inside a range, loop wrap and hold), at most 10 800 per render (`render.video_frames_limit`), `render.video_start_after_end`, and the same frames in the Studio Player.

- **F5 overlay mode (2026-12-14, `docs/motor-animacao.md` §8).** Part of 0.4.0.
  - New `references/overlay.md`: render profile `overlay` (`clipforge.animation-render-input` v3) for a frame range of a saved revision, captured on a transparent background and packed as a PNG MOV without re-encoding (measured against ProRes 4444: 26× faster, half the size, alpha bit-exact), no audio; admission codes `overlay.range_invalid`, `overlay.fps_mismatch`, `overlay.audio_not_allowed` and `overlay.alpha_unsupported`; the sequence side (`put-graphics`/`delete-graphics`, `clipforge.sequence-document` v5, `sequence.graphics.*`).
  - `constraints.alpha: true` on `text.pill`, `text.number-badge`, `label.chip` and `label.leader-line` (they draw only their own box).
  - `SKILL.md`: links the new reference.
- **F5 "Lousa dev" (2026-12-14, `docs/motor-animacao.md` §8.2 and §8.3 item 3).** Part of 0.4.0.
  - New `references/template-dev-board.md`: `dev-board.scene` v1 (Caveat board, orange label ~14%, title typed word by word at 17–23% with a dashed underline, a 25–80% canvas built from a list of timed `steps`, optional `text.caption`): steps by `from` or `wordStart` (`frames`/`wordEnd` stretch the step, `until`/`untilWord` remove it), canvas-relative coordinates, errors that fail the render with the step index, the optional `pen`, `dev-board-demo.json` (narrated by the fixture transcript) and golden suite `--suite dev-board`.
  - New `references/elements-diagram.md`: `diagram.line-draw`, `diagram.icon-draw` (extra, for the board), `diagram.curved-arrow`, `diagram.tree`, `diagram.flowchart`, `diagram.table-draw`, `diagram.bit-boxes`, `diagram.hand-annotation`, `diagram.pen-cursor`, `text.typewriter`, `ui.terminal` and `ui.menu-cursor` v1; drawing progress is polyline truncation (pure function of the frame, dashes included), no SVG transform, every SVG ends with a frame-keyed invisible rect (full raster per frame, same finding as the map elements).
  - Local fonts authorized on 14/12/2026: Caveat 2.000 (`google/fonts` `ofl/caveat`) and JetBrains Mono 2.304 (official release), as `animation/fonts/<family>/` with `OFL.txt`; pixel brand tokens `hand` and `mono` after `display`/`body`; source, version and SHA-256 recorded in `references/elements-diagram.md`. The Studio bundles `animation/fonts/*/*` too. `label.chip` v1 stays on Exo 2; the closing fixes add v2 in JetBrains Mono.
  - `SKILL.md`: links the two new references. The golden harness loads every brand font (`boot.fonts`), not only `display`.
  - Rule learned: a solid pencil over a text lowers the contrast the lint measures behind it (`lint.contrast.low` blocks a delivery), so the pencil is line art and opt-in.
- **F5 "Mapas" (2026-12-14, `docs/motor-animacao.md` §8.2 and §8.3 item 6).** Part of 0.4.0.
  - New `references/elements-map.md`: `map.reveal`, `map.flag-fill`, `map.territory-morph`, `data.sprite-swarm` and `data.scale-compare` v1; countries as ISO 3166-1 alpha-2 (two-letter text, refused at render when absent from the Natural Earth 110m atlas), fixed projections (`equal-earth`, `natural-earth`, `mercator`, `azimuthal-equal-area`), the 14 heavy flags left out of the bundle, the full-frame repaint needed for double-render determinism, and the third-party packages with versions and licenses.
  - New `references/template-maps.md`: `maps.compare` v1 ("A = B × N", N computed from two sourced `data[]` series, 3–5 s per comparison) and `maps.timeline` v1 (big italic year, territory per keyframe every 1.5–3 s, required source); examples `maps-compare-demo.json` (World Bank `AG.SRF.TOTL.K2`) and `maps-timeline-demo.json` (EU accessions), golden suites `--suite maps-compare|maps-timeline`.
  - `SKILL.md`: links the two new references.

- **F5 "Pill na palavra-chave", "Curiosidade pt-BR" and the narrative scene structures (2026-12-14, `docs/motor-animacao.md` §8.3 items 4 and 5).** Part of 0.4.0.
  - New `references/elements-media.md`: project assets (`asset` props are IDs validated in both validators), `media.image`, `media.ken-burns`, `media.video` (frames pre-extracted by FFmpeg, never an HTML video), `text.title-band`, `label.speed-badge`, `ui.cta-end-card` (own SVG hand, no emoji font), `label.handle-watermark`, `diagram.arrow`, and the PLACEHOLDER B-roll of the examples.
  - New `references/template-keyword-pill.md`: `keyword-pill.scene` v1 (hook with a colored pill on the keyword at ~22%, dimmed after 2.5 s, `pill` caption at ~72%, image/video B-roll).
  - New `references/template-curiosity.md`: `curiosity.scene` v1 (`punch` caption, TitleBand, chip/leader labels, red arrows, SpeedBadge, CTA, @handle, all with an `at` frame).
  - New `references/narrative-structures.md`: `story.hook-reveal`, `story.countdown`, `story.myth-truth` and `story.rapid-facts` v1.
  - `SKILL.md`: links the four new references. Examples `keyword-pill-demo.json`, `curiosity-demo.json` (narrated by the fixture transcript) and `narrative-demo.json`; golden suites `--suite keyword-pill|curiosity|story`.
  - Rule learned: no `text-shadow` on translucent text and no group `opacity` over text with a shadow, and no translucent text next to a caption with a translucent shadow (breaks the double-render determinism in headless-shell).

- **0.3.0 (2026-12-11, F4 captions of `docs/motor-animacao.md`).** Captions, tech elements and the "Palco preto tech" template.
  - New `references/captions.md`: `text.caption` v1 (`fromWords`) synced to `composition.words` with the modes `punch`, `progressive`, `pill` and `minimal`; keywords as transcript word indexes; the chunking rules (anchor frame, breaks on `maxWords`/punctuation/0.2 s pause/0.8 s span, 0.3 s minimum, 0.2 s hold); default positions kept above y 1300 (caption conservative area) with `y` to reach the 69–78% of the references.
  - New `references/template-tech-stage.md`: `tech-stage.scene` v1 (progressive caption with SelectionBox, 1–2 device mockups with leader-line or chip labels, spec table with highlighted column and crown, gray footnote, reacting mascot), word-timed scenes, the `tech-stage-demo.json` example narrated by the fixture transcript and how to plug a real narration; the elements `text.selection-box`, `label.chip`, `label.leader-line`, `ui.device-mock`, `ui.reaction-mascot` and `ui.spec-table`.
  - `references/document-contract.md` and `references/lint.md`: new blocking validation code `scene.narration.does_not_fit` ("narração não cabe na cena": an interior cut inside a word by more than 3 frames on each side); the reserved `lint.narration.does_not_fit` is not used.
  - `references/package-and-templates.md`: `useNarrationWords()` and the new folders; `references/template-data-sound.md`: golden suites (`--suite data-sound|tech-stage|caption-modes`).
  - `SKILL.md`: links the two new references.
  - `references/captions.md`: zero-length words (Whisper start = end) keep one frame and are always drawn; chunks that would enter on the same frame are merged past the mode limit (rule 5). Shared fixtures `transcripts/narration-zero-length.*` and `documents/*/narration-zero-length-word*`.
  - `references/lint.md`: the drawn scale ignores the ≤ 0.5 px rounding of `offsetHeight`; a 3 px border on a fractional-height box (the caption SelectionBox) no longer reads 2.99 px (false `lint.stroke.too_thin`).

- **0.2.1 (2026-12-11, F2 user feedback on the DataSound chart).** Fixed Y scale by default.
  - `references/elements-data.md` and `references/template-data-sound.md`: new prop `yScale` (`fixed` default, `rescale`) in `data.line-chart` v1, `data-sound.metric` v1 and `data-sound.sequence` v1. `fixed` uses one domain for the whole series (top = series max, base 0 for non-negative data, otherwise the series min): the line starts at its real height and reaches the top only at the peak, and the scale label never changes. `rescale` keeps the previous reference-video look (top follows the visible peak). Documents without `yScale` now draw the fixed chart.
  - `references/audio.md`: Sonify `scale: "series"` is exactly the head height of the fixed chart (`series` ≡ `fixed`); `screen` is the head height of the `rescale` chart. Levels and `animation/fixtures/sonify/score.json` are unchanged.

- **0.2.0 (2026-12-11, F2 audio of `docs/motor-animacao.md`).** Document v2 with music and Sonify.
  - New `references/audio.md`: `audio.music` (track from `clipforge.track-catalog`, volume, ducking under the transcript words, `startSeconds`), `audio.sonify` (mode `pitch`, scale `series`/`screen`, waveform, frequency range, volume), the API mix (−14 LUFS / −1 dBTP, 48 kHz stereo, AAC 128 kbps draft / 320 kbps delivery), how to pick a track and the `audio.*` job failures.
  - `references/document-contract.md`: `clipforge.animation-document` v2 (v1 still accepted), the `audio.music.*` and `audio.sonify.*` codes and their check order.
  - `references/template-data-sound.md`: the Sonify option and the `data-sound-demo-sonify.json` example.
  - `SKILL.md`: links every reference (`elements-data.md`, `template-data-sound.md`, `audio.md`, `studio.md`, `lint.md`), starts new documents on version 2 and lists the audio failures.
  - New `references/lint.md` (F2 layout lint): `POST …/revisions/{rev}/lint`, the `lint.*` codes and thresholds, delivery blocked by lint errors (422 `animation.lint_blocking`), draft never; `references/api.md` and `references/renderer-cli.md` gain the route and the renderer `lint` profile.
  - DataSound: axis labels the line has not reached yet are `#858585` (was `#5C5C5C`, 2.93:1, `lint.contrast.low`).
  - `references/studio.md`: the Studio lists lint issues of a blocked delivery and has a "Rodar lint" button.

- **0.1.0 (2026-12-10, F1 of `docs/motor-animacao.md`).** First version.
  - `SKILL.md`: end-to-end flow for an agent without UI: check the machine (`GET /api/animation/environment`), read the manifest, write a `clipforge.animation-document` v1, validate without saving, save immutable revisions with `expectedCurrentRevisionId`, self-check with frame PNGs and the contact sheet, render `draft`/`delivery`, wait, download and act on each failure code.
  - `references/api.md`: routes, bodies, responses, error format (`code`, `error`, `hint`, `issues`) and PowerShell examples of the `/api/animation` endpoints.
  - Sibling references written with the package and the renderer: `references/document-contract.md`, `references/package-and-templates.md`, `references/renderer-cli.md`.
  - Validation error `audio.narration.transcript_missing` (narration whose audio has no transcript yet) and the fixed order of the narration checks in `references/document-contract.md`; renderer exit code `render.bundle_mismatch` (bundle changed after the render input was written) in `references/renderer-cli.md`.
