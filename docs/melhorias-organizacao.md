# Organização do repositório e biblioteca de assets: o que falta

Só o que ainda não foi implementado. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum,
apague o arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número (código ORG).

Pedido do usuário (22/12/2026), literal: «Eu só quero saber se o jeito que está estruturado o repo está seguindo boas práticas,
né? E se facilita a tua vida também.» e «como eu quero fazer uma biblioteca, eu quero saber se a gente está realmente com uma
estrutura que comporta uma biblioteca».

## Situação

- A biblioteca já junta os catálogos de todos os módulos numa busca só (`docs/index.html#biblioteca`): 771 itens em
  24/12/2026. Faltam as trilhas de `Clips/_trilhas`, que não estão nesta máquina, e o que segue na Fase C.
- As cores das marcas estão escritas em quatro lugares: `skills/clipforge-vertical-ad/brands/`, `animation/src/brand/`,
  `motion_base.py` e `pixelstudio/estudio.py`. A mesma `Exo2-VF.ttf` está cinco vezes no Git.

## Regras para todas as fases

- Mover não muda resultado: os desenhos, os documentos salvos e os vídeos aprovados saem iguais. Mudança de comportamento vai
  em outro commit.
- Use `git mv`, para o histórico acompanhar o arquivo.
- Uma pasta por assunto, não por item: centenas de pastas de um arquivo pequeno seriam piores do que o que existe.
- O catálogo de cada módulo continua sendo a autoridade. A biblioteca lê todos; ninguém escreve nela à mão.

## Fase C: biblioteca (trabalho novo)

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S20 | Clima e canal faltam no catálogo de trilhas, e a biblioteca não consegue filtrar por eles. | Os dois campos em cada trilha do `catalogo.json`. | `Clips/_trilhas/catalogo.json` | catálogo de trilhas à mão |

Pronto quando: um item novo de qualquer módulo aparece na busca sem editar a biblioteca, e `check` acusa ficha sem licença,
imagem velha e id repetido.

## Decidido, falta fazer

- Os arquivos que geram os vídeos aprovados vêm de `artifacts/` para este repositório (usuário, 24/12).

## O que espera o usuário

- Em qual máquina está a pasta `Clips/_trilhas` com as músicas. A S13 funciona sem isso.

## O que fica de fora

- Pasta única das marcas: cor e fonte ficam nos quatro lugares, e `library/tests/test_brands.py` avisa quando um deles muda
  sozinho (usuário, 24/12).
- Trocar o banco, publicar ou vender a biblioteca, e baixar assets novos.
- Separar o ClipForge em vários repositórios.
- Mover `data/`, `Clips/`, `videos/`, `pacotes/` ou `voices/`.
