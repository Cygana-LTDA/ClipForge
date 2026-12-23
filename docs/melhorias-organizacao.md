# Organização do repositório e biblioteca de assets: o que falta

Só o que ainda não foi implementado. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum,
apague o arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número (código ORG).

Pedido do usuário (22/12/2026), literal: «Eu só quero saber se o jeito que está estruturado o repo está seguindo boas práticas,
né? E se facilita a tua vida também.» e «como eu quero fazer uma biblioteca, eu quero saber se a gente está realmente com uma
estrutura que comporta uma biblioteca».

## Medido em 22/12/2026

- Os catálogos não conversam: `scene3d/library/library.json` (87, com licença, tamanho e SHA-256), o manifesto da animação
  (93 ids, versões imutáveis), `pixelstudio/acervo/` (328, montado por `comandos/acervo.py json`, com busca e folha, sem versão, estilo ou aprovação), as salas
  3D (3), as marcas (6) e as trilhas.
- As cores das marcas estão escritas em quatro lugares: `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/`,
  `motion_base.py` e `pixelstudio/estudio.py`. A mesma `Exo2-VF.ttf` está cinco vezes no Git.
- `Clips/_trilhas/catalogo.json`, que a API lê, não existe na máquina onde isto foi medido.

## Regras para todas as fases

- Mover não muda resultado: os desenhos, os documentos salvos e os vídeos aprovados saem iguais. Mudança de comportamento vai
  em outro commit.
- Use `git mv`, para o histórico acompanhar o arquivo.
- Uma pasta por assunto, não por item: 328 pastas de um arquivo pequeno seriam piores do que o que existe.
- O catálogo de cada módulo continua sendo a autoridade. A biblioteca lê todos; ninguém escreve nela à mão.

## Fase C: biblioteca (trabalho novo)

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S11 | Só 16 das 605 fichas da biblioteca têm imagem. | Prévia por item, feita pelo comando de cada módulo (`acervo.py folha`, quadro solto do motor, `scene3d.library inspect`), guardada fora do Git pelo hash do item: só refaz o que mudou. Blender e motor pela fila, em lotes. | módulos, `library/` | nenhuma |
| S12 | Marca repetida em quatro lugares: a pasta de marcas da Skill, `animation/src/brand/`, `motion_base.py` e `pixelstudio/estudio.py`. | `brands/<marca>/` na raiz com cor, fonte e logotipo, lida por anúncio, motor e estúdio; a `Exo2-VF.ttf` uma vez só. Os valores de cada módulo não mudam ao juntar: diferença encontrada vai para as pendências. Estilo, tom e slogan da Lotus ficam no `lotus-brain`. | `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/`, `pixelstudio/`, `motion_base.py`; e quem lê a pasta: `MotionTools.cs`, `VerticalAdContracts.cs`, `frontend/vite.config.ts`, `frontend/src/motion/canvas.mjs`, `scene3d/boards/draw.py`; a pasta dos kits está em `adlib.BRANDS_DIR`, em `verticalad/covers/cover.js` e em `VerticalAds:BrandsRoot` | MOT S19 |
| S13 | A trilha some da lista sem explicação quando o catálogo não está na máquina. A tela do anúncio e a biblioteca já avisam; a da animação, não. | A API da animação diz «catálogo de trilhas não encontrado nesta máquina», com o caminho. Nada em `Clips/` é movido. | API | nenhuma |
| S14 | Ver a biblioteca exige terminal. | Tela no app, só leitura: imagem, busca e filtro por tipo, estilo, dono e licença, com botão para copiar o id. | API, `frontend/` | S11 |
| S15 | A ficha da biblioteca sai incompleta porque o catálogo do módulo não sabe: 115 dos 127 itens do motor sem dono, personagens do pixel art com o id no lugar do nome, salas da Lotus sem marca no Cenário 3D, trilha sem clima. | `owner` no manifesto do motor, `nome` na ficha do pixel art, `brand` no perfil da sala e clima no catálogo de trilhas; o exportador lê. | `animation/`, `pixelstudio/acervo/`, `scene3d/`, `library/exporters/` | nenhuma |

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
