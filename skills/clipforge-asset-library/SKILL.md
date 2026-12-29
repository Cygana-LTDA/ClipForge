---
name: clipforge-asset-library
description: Acha o que já existe para reusar em todos os módulos do ClipForge - personagens, lugares, objetos, peças de animação, materiais 3D, legendas, trilhas, sons, vozes e marcas - pelo terminal ou pela tela Acervo. Use antes de desenhar, compor ou pedir um material novo, e para guardar o que foi aprovado.
metadata:
  version: "1.0.1"
  requests: "o que a gente já tem de X?; tem algum personagem pronto?; mostra o acervo; já existe uma peça de balcão?; que trilhas a gente já tem?; guarda isso para usar de novo"
  creates: "no: mostra o que existe; quem cria é a Skill do módulo"
  why-own-skill: "Não é capítulo de clipforge-animation-engine nem de outra Skill que cria: a lista junta todos os módulos, e todas elas mandam passar por aqui antes de fazer algo novo."
---

# Biblioteca: procurar antes de criar

`library/` junta numa lista só o que cada módulo tem para reusar. Ela só lê: o dono de cada item continua sendo o módulo dele ([`#biblioteca`](../../docs/index.html#biblioteca)).

## Procurar

Na raiz do repositório, com o Python do `.venv`:

```powershell
& .venv\Scripts\python.exe -m library search balcão
& .venv\Scripts\python.exe -m library list --kind track --owner lotus --owner livre
& .venv\Scripts\python.exe -m library sheet folha.html café
```

1. Procure em português, com palavras simples. Acento e plural não importam. Sem resultado, tente outra palavra ou `list --kind <tipo>`.
2. Olhe antes de escolher: `sheet` monta uma página com as imagens que existem, e diz o que ainda não tem imagem. Mostre-a ao usuário quando a escolha for dele.
3. Leia dono e licença na ficha (`--json` traz tudo).
4. Use o item pelo `id`, do jeito que a Skill do módulo ensina.

Filtros: `--module` (`animation`, `scene3d`, `pixelstudio`, `verticalad`, `tracks`, `voices`, `brands`), `--kind` (`character`, `place`, `object`, `action`, `effect`, `material`, `light`, `template`, `element`, `caption`, `track`, `sound`, `voice`, `brand`), `--owner`, `--license` e `--all-versions`.

Pela API, só leitura: `GET /api/library` traz a lista inteira, `GET /api/library/search?text=`, os ids do que a busca acha, e `GET /api/library/picture?id=`, a imagem de um item.

Na tela, **Acervo** (`/library`) mostra a última versão de cada item, com busca, filtros e um botão que copia o id. É só leitura.

## Dono e licença

- `--owner livre` é o que serve a qualquer canal. Item de um canal ou de uma marca só serve a ela, a menos que o usuário diga outra coisa.
- `--owner usuario` é do próprio usuário, como a voz dele: só com o pedido dele.
- Item sem licença não entra em entrega. `python -m library check` aponta ficha errada, id repetido e licença que falta.

## Achar não obriga

A lista evita refazer o que já existe. Ela não é um cardápio: se a ideia pede outra coisa, faça a peça nova. Dá para reusar inteiro, mudar cores e tamanho pelos parâmetros, usar como ponto de partida ou só saber que já existe. Quando houver algo parecido, diga ao usuário e deixe-o escolher.

## Guardar o que foi aprovado

Toda peça de um vídeo **aprovado** fica na biblioteca, com dono e licença, inclusive a que é de uma marca só. Peça de teste não entra, nem dado de cliente.

| O que é | Onde se guarda |
|---|---|
| Personagem, lugar ou objeto em pixel art | `pixelstudio/acervo/`: [elenco e reuso](../clipforge-story-animation/references/elenco-e-reuso.md) |
| Efeito ou música por código | `audio/acervo/`: [criar som](../clipforge-sound-and-music/references/criar-som.md) |
| Faixa pronta | `Clips\_trilhas`, com a nota de licença: [trilha](../clipforge-vertical-ad/references/trilha.md) |
| Peça do motor de animação | o catálogo do motor: [modelo novo](../clipforge-animation-engine/references/new-template.md) |
| Material ou objeto 3D | o catálogo do Cenário 3D: a Skill [`clipforge-scene3d`](../clipforge-scene3d/SKILL.md) |
| Cores, fontes e logotipo de uma marca | os [kits de marca](../clipforge-vertical-ad/brands/README.md) |

O item aparece na lista sozinho. Confira com `search` e `check`. Se um título em inglês não é achado em português, acrescente a palavra em `library/glossary.json`.

## Imagens que faltam

`python -m library previews --dry-run` diz quais faltam e `previews --limit 20` as desenha. O ClipForge já faz isso sozinho ao abrir, menos as do Cenário 3D, que usam a placa de vídeo e só saem quando alguém pede ([`#biblioteca-imagens`](../../docs/index.html#biblioteca-imagens)).

Para ver páginas ou figuras lado a lado sem abrir o navegador, `node scripts/page_to_png.mjs --sheet folha.png <arquivos>` monta uma folha só. Só arquivos e endereços deste computador.

## O que ela não faz

Não busca na internet, não baixa, não edita nem apaga item, e não junta o que está solto na pasta de um projeto. Material do usuário para um vídeo só é importado no módulo daquele vídeo.
