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
| S9 | Cada catálogo descreve o item de um jeito. | Ficha comum `clipforge.library-item` v1: `id`, `module`, `kind`, `title`, `summary`, `tags`, `style`, `owner` (canal ou livre), `license`, `version`, `source`, `preview`, `approval`. Cada módulo exporta a sua a partir do catálogo que já tem. Campo que ele não sabe sai vazio, nunca inventado; `approval` só com as palavras literais do usuário. | novo `library/`, exportador em cada módulo, `docs/index.html#contratos` | nenhuma |
| S10 | Não dá para procurar em tudo. | `python -m library list`, `search`, `sheet` (folha com imagens) e `check`. O índice é gerado e fica fora do Git. | `library/` | S9 |
| S11 | Só o pixel art tem imagem de cada item. | Prévia por item, feita pelo comando de cada módulo (`acervo.py folha`, quadro solto do motor, `scene3d.library inspect`), guardada fora do Git pelo hash do item: só refaz o que mudou. Blender e motor pela fila, em lotes. | módulos, `library/` | S10; o quadro solto do motor é da onda 1 |
| S12 | Marca repetida em quatro lugares: a pasta de marcas da Skill, `animation/src/brand/`, `motion_base.py` e `pixelstudio/estudio.py`. | `brands/<marca>/` na raiz com cor, fonte e logotipo, lida por anúncio, motor e estúdio; a `Exo2-VF.ttf` uma vez só. Os valores de cada módulo não mudam ao juntar: diferença encontrada vai para as pendências. Estilo, tom e slogan da Lotus ficam no `lotus-brain`. | `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/`, `pixelstudio/`, `motion_base.py`; e quem lê a pasta: `MotionTools.cs`, `VerticalAdContracts.cs`, `frontend/vite.config.ts`, `frontend/src/motion/canvas.mjs`, `scene3d/boards/draw.py`; a pasta dos kits está em `adlib.BRANDS_DIR`, em `verticalad/covers/cover.js` e em `VerticalAds:BrandsRoot` | MOT S19 |
| S13 | A trilha some da lista sem explicação quando o catálogo não está na máquina. A tela do anúncio já avisa; a da animação e a biblioteca, não. | A biblioteca e a API dizem «catálogo de trilhas não encontrado nesta máquina», com o caminho. Nada em `Clips/` é movido. | API, `library/` | S10 |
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
