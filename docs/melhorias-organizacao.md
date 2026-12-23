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
| S20 | Sobras da biblioteca: `raio_ceu`, `tremor` e `texture.particles` mostram pouco na prévia; `wooden_display_shelves_01` sai de lado; as salas 3D não têm nome com acento; clima e canal faltam no catálogo de trilhas. | Vista «lado» no `scene3d.library inspect`, campo `title` na sala-base e os dois campos na trilha. | `library/previews/`, `scene3d/library/inspection.py` | catálogo de trilhas à mão |
| S12 | Marca repetida em quatro lugares: a pasta de marcas da Skill, `animation/src/brand/`, `motion_base.py` e `pixelstudio/estudio.py`. Desde 23/12 um teste acusa diferença não declarada (`library/tests/test_brands.py`), então o ganho que resta é uma fonte de 300 KB sem quatro cópias, e o caminho aparece em 88 arquivos. | `brands/<marca>/` na raiz com cor, fonte e logotipo, lida por anúncio, motor e estúdio; a `Exo2-VF.ttf` uma vez só. Os valores de cada módulo não mudam ao juntar: diferença encontrada vai para as pendências. Estilo, tom e slogan da Lotus ficam no `lotus-brain`. | resposta do usuário (pendência 91) |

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
