# Changelog

## 1.22.1 (2026-12-29)

- `estimate`, que confere a escala e o peso de um modelo novo, entra em `references/documento.md`.

## 1.22.0 (2026-12-29)

- O que o programa exige, o que o sistema sabe fazer e o que se escolhe ficam em seções separadas, e a Skill manda procurar antes na biblioteca. Duração, número de takes e estrutura deixam de vir escritos no roteiro: são do estilo, pelo passo comum de `canais/README.md`. Entram os comandos `validate plan` e `render-input`. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- O volume da voz da prévia N2 é escrito por `audio/` (28/12/2026). O filtro é o mesmo, e nenhum MP4 muda.

## 1.21.0 (2026-12-23)

- `library inspect` mostra também o lado do modelo.
- Sala-base com `title` (opcional): o nome com acento que a biblioteca mostra. Não muda documento nem hash.
- `benchmarks.md`: a memória do N3 medida em três salas perto do limite. A declaração ao agendador não muda.
- `scene3d.person.pilot`: o `edit.json` novo nasce com `overlay.color` (a interface sai com a cor pedida). O que já existe
  na pasta mantém a sua escolha, e `author attach`, `author layer` e `--edit` não acrescentam o campo.

## 1.20.0 (2026-12-23)

- `cast[].recordedWidth` (opcional): o `person fit` grava a largura da gravação original, e o aviso `person.enlarged`
  a usa. Sem o campo, a conta supõe 1080 px, como antes.

## 1.19.1 (2026-12-23)

- O `exclude` do catálogo tira também os filhos do nó excluído: o balcão `modern_reception_desk_marble_wood_metal_tri`
  volta a servir. Construtor 0.6.1; só modelo com `exclude` pode mudar, e o cache é refeito uma vez.

## 1.19.0 (2026-12-23)

- `library sheet`: o catálogo ao lado de uma pessoa de 1,75 m. `library inspect` aceita material e `--pixels`.
- Catálogo: `rescales` (tamanho corrigido em entrada nova) e `vintage_microwave_65`; a assinatura no quadro
  `hanging_picture_frame_02` está em `text`.
- Sala `sala-servidor`: quadro elétrico e saco de lixo afastados da estante, só em sala nova. As três salas-base têm
  `about`.
- As medidas da pessoa recortada saíram de `benchmarks.md` para `benchmarks-recorte.md`.

## 1.18.0 (2026-12-22)

- Prancha do N3 em diante com a cor do anúncio, e `boards/cor-<nível>.png` com os quadros sem e com ela
  (`docs/index.html#cenario-3d-prancha-cor`). N1 e N2 não mudam.
- Avisos novos: `person.enlarged` (a pessoa aparece mais de 10% maior que a gravação) e `asset.credit_required`
  (a cena usa asset CC BY). Nenhum recusa a cena.
- A tela viva conta no orçamento de textura da sala.

## 1.17.2 (2026-12-22)

- O `build.py` do anúncio está em `verticalad/scripts/montagem/` e a fila da máquina em `scheduler/`. Nenhum resultado muda.

## 1.17.1 (2026-12-22)

- Cena nova usa só CC0 ou objeto próprio: asset pago ou CC BY vira referência. O validador não mudou, para as cenas
  antigas continuarem valendo.
- Aprovados pelo usuário: a sala `bancada-tecnica`, a pessoa atrás do balcão, os móveis por código, a tela com vídeo, a
  órbita, a aproximação e o brilho da pessoa com pouca luz. A sombra nos pés continua desligada por padrão.

## 1.17.0 (2026-12-22)

- `push-in` aberto: a pessoa em camada, a sombra de contato e a sombra dela na sala acompanham a aproximação
  (`docs/index.html#cenario-3d-aproximacao`). Não combina com móvel `front`. Cena com outro rig não muda.

## 1.16.1 (2026-12-22)

- N0: aviso `cast.feet_slide` na órbita, quando os pés aparecem e o chão corre mais de 12 px sob eles.
- O build do anúncio recusa a prancha limpa (`--clean-plate`) como fonte.
- E2E: a lista tem todos os arquivos (faltavam a tela viva e o cancelamento) e roda pelo `run_tests.py`.

## 1.16.0 (2026-12-22)

- `cast[].relight: true` faz a pessoa em camada acompanhar os eventos de luz: escura e visível com pouca luz,
  some no apagão (`docs/index.html#cenario-3d-luz-pessoa`). O `author new` já grava o campo; cena antiga não
  muda de hash nem de pixel.

## 1.15.0 (2026-12-22)

- `author kits` mostra a tabela das salas-base: para que cena serve, o que cabe e o que aparece ao fundo.
- Sala nova `bancada-tecnica` (Shiva Labs), com `--variant bancada=fundo` ou `bancada=lado`. Espera a aprovação do usuário.
- Sala-base com regras de posição (`position`) e `seed` (`docs/index.html#cenario-3d-regras-posicao`). O documento
  ganha o `rooms[].seed` opcional; sem ele, hash e pixels não mudam.
- Quatro objetos por código e a luz `luz-de-lupa`. Construtor 0.6.0; nenhuma sala de antes muda de pixel.

## 1.14.0 (2026-12-22)

- `props[].front: true` põe um móvel fechado do chão (`balcao`, `caixa`) na frente da pessoa em camada: o render
  grava uma máscara por take, do N3 em diante, e o anúncio, as pranchas e o vídeo limpo repõem a sala por cima
  dela (`docs/index.html#cenario-3d-frente`). Só para cenas novas: sem o campo, hash e pixels não mudam.
- N0: avisos `person.top_strip` (faixa do tampo) e `prop.front_hides_head`. A ficha pede a mesa coberta na gravação.
- Construtor 0.5.0 (a máscara; nenhuma sala muda de pixel).

## 1.13.1 (2026-12-22)

- Aviso novo quando a sombra da sala passa a seguir uma sola mais alta que um sapato: confira se o recorte
  perdeu o sapato (`docs/index.html#cenario-3d-sombra-contato`). Nenhum pixel muda.

## 1.13.0 (2026-12-21)

- `orbit` aberto depois da prova com pessoa e tela viva: o eixo fica na marca da pessoa. `push-in` segue
  fechado, porque a pessoa em camada não acompanha a escala da sala (`docs/index.html#cenario-3d-movimentos`).

## 1.12.0 (2026-12-21)

- Com `cast[].contactShadow`, a sombra da sala segue as solas medidas no recorte, com um valor suave por quadro,
  em vez de ficar na marca (`docs/index.html#cenario-3d-sombra-contato`). A pessoa não se move. Sem sola
  confiável, segura o último valor bom ou fica na marca, e avisa. Construtor 0.4.1; sem o campo, nada muda.
- A checagem «pés × sombra» mede a partir de onde a sombra começa de verdade.

## 1.11.0 (2026-12-21)

- A previsão de tempo do render usa o que a máquina já mediu para salas parecidas
  (`docs/index.html#cenario-3d-tempos`); a tabela da F0 vale só na primeira vez.
- Fixture `e2e/sala-orcamento.json`, perto do limite do orçamento, com teste E2E próprio.

## 1.10.0 (2026-12-21)

- O documento aceita `dims` e `surface` (`balcao`, `bancada`, `caixa`; `prop add --dims --surface`) e
  `screen` (tela viva). O N0 usa a medida pedida nas caixas, projeta a aproximação e a órbita quadro a
  quadro e mede o flash do vídeo das telas (`docs/index.html#cenario-3d-lint-camera`).

## 1.9.0 (2026-12-21)

- `cast[].contactShadow` no documento (opcional; o `new` não liga): validação igual à do anúncio, sombra
  nas pranchas e checagem «pés × sombra» (`docs/index.html#cenario-3d-sombra-contato`).
- O piloto sem narração marca as palavras com `synthetic: true` e monta o anúncio com
  `--allow-synthetic-words`.

## 1.8.0 (2026-12-21)

- Salas-base com variantes (`scene3d/rooms`, `clipforge.scene3d-room` v1): `author rooms`,
  `new --room id:@sala:TAKE --variant --hero`; a origem fica ao lado das revisões
  (`docs/index.html#cenario-3d-salas-base`). As duas salas iniciais viraram salas-base, com o mesmo
  documento gerado.

## 1.7.0 (2026-12-21)

- Móveis por código na medida pedida: `balcao`, `bancada` e `caixa`, com `props[].dims` e
  `props[].surface` (`docs/index.html#cenario-3d-parametricos`).

## 1.6.0 (2026-12-21)

- Aproximação lenta e órbita curta (`push-in`, `orbit`), com a posição de cada quadro calculada em Python
  e conferida pelo N0 (`docs/index.html#cenario-3d-movimentos`).
- Tela viva: `props[].screen` toca um MP4 com dados fictícios no monitor do carrinho
  (`docs/index.html#cenario-3d-tela`).

## 1.5.0 (2026-12-21)

- As pranchas e o N0 escolhem também o gesto mais aberto, a cabeça mais alta e, com o `captions.json` do
  build (`--captions` ou ao lado do `--words`), as palavras em destaque e as trocas de legenda
  (`docs/index.html#cenario-3d-quadros-pessoa`).
- E2E do N5 com câmera e pessoa: confere o recorte e a sombra.

## 1.4.0 (2026-12-21)

- `scene3d.person fit`: mede o recorte e põe a pessoa na marca do chão, com a altura do `cast[]`; o N0
  avisa quando os pés ficam longe dela (`person.feet_off_mark`, `docs/index.html#cenario-3d-encaixe`).
- `scene3d.person.pilot --recording`: a gravação real na sala, sobre o piloto ou sobre o edit do usuário
  (`docs/index.html#cenario-3d-gravacao`).
- `--words synthetic` e `scene3d.person words`: tempos espaçados pelo texto, recusados pela aprovação e
  pela entrega (`docs/index.html#cenario-3d-palavras-sinteticas`).
- Legenda × cabeça limitada pela altura da pessoa: barba e braço levantado não dão mais alarme falso;
  caixa estimada sai tracejada. O recorte cortado embaixo avisa quando os pés deveriam aparecer.
- `--video` das pranchas grava também o vídeo limpo com a pessoa (composição aproximada).

## 1.3.0 (2026-12-21)

- Texto impresso dos modelos por lado (`text.facing` no catálogo): girar o objeto passa a contar para
  `prop.brand_legible` e `prop.text_legible`. Um documento antigo pode ganhar ou perder o aviso
  (`docs/index.html#cenario-3d-catalogo`).
- Aviso `prop.out_of_frame`: objeto que não aparece em nenhum quadro do take
  (`docs/index.html#cenario-3d-caixas`).
- `scene3d.boards text-chart`: o cartaz que mede o limite de texto legível
  (`docs/index.html#cenario-3d-calibracao-texto`).

## 1.2.1 (2026-12-21)

- `scene3d.library inspect`: frente, fundo, vista de cima, alturas das superfícies e peças de um
  modelo do catálogo (`references/documento.md`); `estimate --ruler` confere a escala por duas medidas.
- Corrigir a escala, o tamanho ou o `tile` de um asset refaz as salas que o mostram
  (`docs/index.html#cenario-3d-catalogo`).

## 1.2.0 (2026-12-21)

- O validador e o N0 avisam quando a caixa de um objeto atravessa a sala, cruza outra, ocupa o
  lugar da pessoa ou esconde a cabeça dela (`docs/index.html#cenario-3d-caixas`,
  `references/escada.md`). São avisos, nunca erros: documentos antigos continuam válidos.

## 1.1.1 (2026-12-21)

- `scene3d.render --clean-plate`: a sala sem a sombra da pessoa, com nome próprio e
  `cleanPlate` no manifesto; nunca para entrega nem aprovação (`references/escada.md`).
- `scene3d.approval record --render <manifesto>` confere o render que o usuário viu.
- N1 e N2 saem sem o painel cinza no lugar da pessoa (construtor 0.4.0).

## 1.1.0 (2026-12-21)

- `scene3d.author` edita a sala pelo id: `ls`, `prop` e `light` (`add`, `move`, `remove` com
  `--cascade`, `rename`), `event remove`, `apply` (lote numa revisão só, com `test`) e `layer`
  (a camada da pessoa no `edit.json`). `--help` completo em todos os comandos
  (`references/documento.md`).

## 1.0.5 (2026-12-19)

- O Workbench e o EEVEE declaram ao agendador a RAM e a VRAM da sala que renderizam
  (`registry.SCHEDULER_MODEL`, medido em três salas com margem), não o teto da linha
  `blender-preview`; a sala no limite do orçamento continua pedindo o teto. O Cycles não muda.

## 1.0.4 (2026-12-19)

- 12 balcões no catálogo (11 CC BY do Sketchfab e 1 CC0 da Poly Haven), com o tampo, a
  profundidade e o lado fechado na `notes` (`references/documento.md`, «Balcões»).
- Arquivos do Sketchfab postos à mão: o `fetch` nunca os baixa, diz onde pô-los e confere
  o SHA-256.

## 1.0.3 (2026-12-19)

- CC BY entra na cena com o crédito na descrição do post (decisão do usuário de 19/12):
  `attribution` no catálogo, `python -m scene3d.library credits`, `<saída>.creditos.txt`
  do render e `<entrega>.creditos.txt` do build do anúncio, com o aviso «crédito
  pendente» na entrega. CC BY-SA continua fora.

## 1.0.2 (2026-12-18)
  - Sumário («Conteúdo:») no topo das references com mais de 100 linhas.

- Reestruturação das Skills para reduzir o contexto: `description` mais curta (de 749
  para ~330 caracteres); o `docs/index.html` passa a ser citado pelas âncoras
  (`#cenario-3d-regras`, `#cenario-3d-documento`, ...), nunca inteiro.
- Nova seção «Para quem muda o módulo», com as regras do código que saíram do
  `AGENTS.md` (`BUILDER_VERSION`, `PILLAR_*`, sessões, flash, pessoa, checagens, flags do
  Blender) e os testes E2E.

## 1.0.1 (2026-12-18)

- `references/integracao.md`: o build do anúncio pede a sala antes da primeira etapa
  de render da execução (também sem `base`), o vídeo da sala vai até o último quadro
  que qualquer gancho mostra, e um gancho que mostra a sala num take coberto precisa
  cortar os mesmos segundos do bruto que a versão principal (Skill
  `clipforge-vertical-ad` 1.7.1).
- `scene3d.person.pilot --prepare-only` não grava mais a cópia do `scene.json` do
  piloto, que ninguém usava: o documento da peça é o `cena/scene.json` da Skill.
- Cancelar o render (Ctrl+C, Ctrl+Break, ou o `CTRL_BREAK_EVENT` de quem o iniciou
  num grupo de processos próprio) mata o Blender, apaga os parciais e solta a vez da
  fila; os pedaços prontos ficam no cache (`scene3d/tests/test_e2e_cancel.py`).

## 1.0.0 (2026-12-17)

- Primeira versão (`docs/modulo-cenario-3d.md` §10 F5, «Integração e Skill»).
  - Fluxo: roteiro aprovado → documento → validação e N0 → ficha de gravação →
    rascunho por sala → ajuste por sala → peça montada no anúncio (N6) e aprovação
    com a frase literal do usuário → entrega (N7) → `edit.json`.
  - `references/`: documento pelos comandos `scene3d.author` e limites de memória e
    licença (`documento.md`), escada de prévias N0–N7 com os dois portões e a
    aprovação (`escada.md`), a sala no anúncio pela fonte `scene3d`, a entrega e a
    narração pelo clone da voz do usuário quando não há gravação e a troca posterior
    do cenário ou da voz sem refazer a peça (`integracao.md`);
    `benchmarks.md` é o da F0.
  - Comandos novos no módulo: `python -m scene3d.author` (`new`, `event`, `set`,
    `diff`, `revisions`, `attach`), com validação antes de gravar, revisões
    numeradas em `revisoes/` e diferença por id de sala; salas iniciais em
    `scene3d/author/starters.py`.
  - Fonte `sources.<id>.kind: "scene3d"` no `edit.json` do anúncio (Skill
    `clipforge-vertical-ad` 1.7.0): o build renderiza a sala e reaproveita o cache
    por take do Cenário 3D.
  - Provado de ponta a ponta no desktop com o piloto da Pixel e a voz clonada, até
    o N6 montado no anúncio pela fonte `scene3d`, sem edição manual do documento.
