# Organização do repositório e biblioteca de assets: o que falta

Só o que ainda não foi implementado. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum,
apague o arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número (código ORG).

Pedido do usuário (22/12/2026), literal: «Eu só quero saber se o jeito que está estruturado o repo está seguindo boas práticas,
né? E se facilita a tua vida também.» e «como eu quero fazer uma biblioteca, eu quero saber se a gente está realmente com uma
estrutura que comporta uma biblioteca».

## Medido em 22/12/2026

- `pixelstudio/` tem 42 scripts soltos na raiz. O acervo tem 328 itens: 232 moram nesses scripts e 96 em `pecas/`. Só
  `moveis.py` guarda 66 objetos, então dois agentes que criam móveis editam o mesmo arquivo.
- `skills/clipforge-vertical-ad` tem 26 mil linhas de código. A API, o `scene3d`, o `worker` e o `scripts/run_tests.py` usam
  arquivos dela, inclusive o agendador da máquina; 43 arquivos de fora citam a pasta `scripts/`.
- Os catálogos não conversam: `scene3d/library/library.json` (87, com licença, tamanho e SHA-256), o manifesto da animação
  (93 ids, versões imutáveis), `pixelstudio/acervo.json` (328, com busca e folha, sem versão, estilo ou aprovação), as salas
  3D (3), as marcas (6) e as trilhas.
- As cores das marcas estão escritas em três lugares: `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/` e
  `pixelstudio/estudio.py`. A mesma `Exo2-VF.ttf` está cinco vezes no Git.
- `Clips/_trilhas/catalogo.json`, que a API lê, não existe na máquina onde isto foi medido.

## Regras para todas as fases

- Mover não muda resultado: os desenhos, os documentos salvos e os vídeos aprovados saem iguais. Mudança de comportamento vai
  em outro commit.
- Use `git mv`, para o histórico acompanhar o arquivo.
- Uma pasta por assunto, não por item: 328 pastas de um arquivo pequeno seriam piores do que o que existe.
- O catálogo de cada módulo continua sendo a autoridade. A biblioteca lê todos; ninguém escreve nela à mão.

## Fase A: Pixel Studio (tranquila, um agente)

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Ferramenta, desenho e sala de marca estão misturados na raiz. | Pastas `motor/` (câmera, tela, efeitos de base, render), `gente/` (corpo e rosto), `comandos/` (acervo, folha, novo, voz), `modelos/` e `acervo/`. `estudio.py` continua na raiz como a única porta de entrada: `from estudio import *` tem de continuar valendo no `video.py` das histórias. | `pixelstudio/` | antes dos outros itens de pixel art (MOT S54 a S61) |
| S2 | O acervo mora em arquivos grandes, junto com o código que desenha. | `acervo/personagens`, `lugares`, `objetos`, `acoes` e `efeitos`, com um arquivo por assunto (`objetos/cozinha.py`), e a ficha dos itens ao lado do desenho. O `acervo.json` passa a ser montado das fichas, e um teste confere que nada sumiu. | `pixelstudio/` | S1 |
| S3 | O cache e o `acervo.py` acham o código listando a raiz e pelo nome do arquivo (`FERRAMENTAS` em `render_.py`). Movido sem cuidado, o cache serviria desenho velho. | Cobrir as pastas novas no hash do código e testar: mudar um desenho em cada pasta invalida o cache; mudar um comando, não. | `pixelstudio/render_.py`, `tests/` | junto da S1 |

Pronto quando: a suíte `pixelstudio` passa com os hashes de `tests/desenhos.json` **sem regravar**, `demo.py` e uma pasta criada
por `novo.py` funcionam, e as Skills citam os caminhos novos. Os cinco vídeos aprovados usam uma cópia do estúdio em
`artifacts/`, que não é tocada.

## Fase B: programa fora das Skills (delicada, um agente, sem outra frente nesses arquivos)

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S4 | O agendador, usado por todos os módulos, mora numa Skill. | Módulo `scheduler/` na raiz, com `scheduler.py`, `jobqueue.py`, `machine_usage.py`, `render_lock.py`, `whisper_lock.py`, `job-resources.json` e o `measure_lock.py` das medições. As travas e filas em `%USERPROFILE%\.cache\clipforge\` e o protocolo não mudam: outra cópia do repositório, no caminho antigo, tem de continuar dividindo a mesma fila. Troca com a fila vazia. | `skills/clipforge-vertical-ad/scripts/`, `skills/clipforge-animation-benchmarks/`, `scripts/run_tests.py`, `scene3d/render/queue.py`, API (`Scheduling`, `.csproj`) | fila vazia |
| S5 | O programa dos anúncios também mora na Skill. | Módulo `verticalad/` na raiz, com `scripts/`, `renderer/`, `template/` e os testes, separados por assunto: montagem, legenda, trilha, recorte e revisão. A Skill fica com `SKILL.md` e references. | `skills/clipforge-vertical-ad/`, `scene3d/person/adlink.py`, API, `worker/`, `scripts/` | S4 |
| S6 | Comandos com o caminho antigo estão em documentos, em outras cópias do repositório e em pastas de vídeo já montadas. | No caminho antigo, um arquivo curto que chama o novo, só para os comandos citados na documentação. Condição de saída escrita nele: quando as três máquinas estiverem na versão nova. | `skills/clipforge-vertical-ad/scripts/` | S4, S5 |
| S7 | Nada impede que isso volte. | Regra no `skills/README.md`: script de Skill só serve a ela; o que outro módulo importa mora num módulo. O `check_skills.py` recusa código de fora que aponte para `skills/*/scripts`. `motion-composer`, `animation-composer` e `clip-producer` podem ficar como estão, porque ninguém de fora importa os scripts deles. | `skills/README.md`, `scripts/check_skills.py` | S5 |
| S8 | A suíte `vertical-ad` leva de 12 a 15 min e roda inteira por qualquer arquivo da pasta. | Com os assuntos separados, o `CHANGE_RULES` roda só o assunto que mudou e quem depende dele. Nenhum teste sai por isso; o `--full` continua com todos. | `scripts/run_tests.py` | S5 |

Pronto quando: `scripts`, `vertical-ad`, `scene3d`, `worker`, `core` e `api` passam; um pedido feito pelo caminho antigo e um pelo
novo entram na mesma fila; e um anúncio de exemplo sai igual antes e depois.

## Fase C: biblioteca (trabalho novo)

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S9 | Cada catálogo descreve o item de um jeito. | Ficha comum `clipforge.library-item` v1: `id`, `module`, `kind`, `title`, `summary`, `tags`, `style`, `owner` (canal ou livre), `license`, `version`, `source`, `preview`, `approval`. Cada módulo exporta a sua a partir do catálogo que já tem. Campo que ele não sabe sai vazio, nunca inventado; `approval` só com as palavras literais do usuário. | novo `library/`, exportador em cada módulo, `docs/index.html#contratos` | S2 |
| S10 | Não dá para procurar em tudo. | `python -m library list`, `search`, `sheet` (folha com imagens) e `check`. O índice é gerado e fica fora do Git. | `library/` | S9 |
| S11 | Só o pixel art tem imagem de cada item. | Prévia por item, feita pelo comando de cada módulo (`acervo.py folha`, quadro solto do motor, `scene3d.library inspect`), guardada fora do Git pelo hash do item: só refaz o que mudou. Blender e motor pela fila, em lotes. | módulos, `library/` | S10; o quadro solto do motor é da onda 1 |
| S12 | Marca repetida em três lugares. | `brands/<marca>/` na raiz com cor, fonte e logotipo, lida por anúncio, motor e estúdio; a `Exo2-VF.ttf` uma vez só. Os valores de cada módulo não mudam ao juntar: diferença encontrada vai para as pendências. Estilo, tom e slogan da Lotus ficam no `lotus-brain`. | `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/`, `pixelstudio/` | S5 |
| S13 | A trilha some da lista sem explicação quando o catálogo não está na máquina. | A biblioteca e a API dizem «catálogo de trilhas não encontrado nesta máquina», com o caminho. Nada em `Clips/` é movido. | API, `library/` | S10 |
| S14 | Ver a biblioteca exige terminal. | Tela no app, só leitura: imagem, busca e filtro por tipo, estilo, dono e licença, com botão para copiar o id. | API, `frontend/` | S11 |

Pronto quando: um item novo de qualquer módulo aparece na busca sem editar a biblioteca, e `check` acusa ficha sem licença,
imagem velha e id repetido.

## O que espera o usuário

- Em qual máquina está a pasta `Clips/_trilhas` com as músicas. A S13 funciona sem isso.
- Onde guardar os arquivos que geram os cinco vídeos aprovados. Hoje estão em `artifacts/melhorias-2026-12/historias/`, fora do
  Git, e o repositório é público.

## O que fica de fora

- Trocar o banco, publicar ou vender a biblioteca, e baixar assets novos.
- Separar o ClipForge em vários repositórios.
- Mover `data/`, `Clips/`, `videos/`, `pacotes/` ou `voices/`.
