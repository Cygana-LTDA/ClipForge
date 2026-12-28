# Template "Palco preto tech" (`tech-stage.scene` v1 a v3) e os elementos tech

Conteúdo:

- [O quadro](#o-quadro)
- [Timing](#timing)
- [Props](#props)
- [Passo a passo](#passo-a-passo)
- [Exemplo sem a API](#exemplo-sem-a-api)
- [Elementos avulsos](#elementos-avulsos)

`tech-stage.scene` v2 (F5) é a v1 com os rótulos `chip` em JetBrains Mono
(`label.chip` v2); props e regra de duração iguais. A v3 é a
v2 com a legenda da `text.caption` v5 (blocos por sentido, `caption.blocks`) e com `table.crownColor` e
`mascotAlertColor` (padrão `fg`) no lugar do amarelo fixo da coroa e da antena. A v4 é a v3
com a legenda da `text.caption` v7. Use a v4 em documentos novos;
as outras continuam para as revisões que já as usam, com os mesmos quadros.

Segunda peça do motor (`docs/index.html#animacao-catalogo`, template 2; referências
speedy_devv). Código em `animation/src/templates/tech-stage/` e nos elementos
`text.selection-box`, `label.chip`, `label.leader-line`, `ui.device-mock`,
`ui.reaction-mascot` e `ui.spec-table`. A legenda está em
[`captions.md`](captions.md).

## O quadro

| Zona | Altura | O que fica |
|---|---|---|
| Legenda | centro em y 370 (~19%) | `progressive`: dito em branco, por dizer em cinza, SelectionBox na palavra-chave |
| Palco | 25–70% | 1 ou 2 mockups lado a lado sobre a mesma base (y 1130), ou a tabela de specs |
| Rótulos | abaixo dos mockups, até y ~1225 | caixa alta espaçada, com linha-guia (`leader`) ou chip (`chip`) |
| Nota de fonte | topo em y 1440 (75%) | cinza (`muted`), até 2 linhas, papel `secondary` |
| Mascote | 1560–1780 (75–100%) | robô no canto, troca de pose por quadro |

Fundo preto (`bg`). Tudo é desenhado em CSS/SVG próprios; nenhuma arte ou
ícone de terceiros. A marca Pixel não tem fonte mono, então chips e rótulos
usam a Exo 2 com tracking largo e algarismos tabulares.

## Timing

O normal é **uma cena por trecho da narração**, com `{ "wordStart", "wordEnd" }`.
A regra de duração é `range` (15–1800 quadros), então uma cena por
`durationFrames` também vale (uma cena final sem fala, ou uma prévia antes
de existir narração, com a legenda vazia). Cuidado com cena por
`durationFrames` entre cenas narradas: se o corte cair no meio de uma palavra,
a validação devolve `scene.narration.does_not_fit`.

## Props

| Prop | Tipo | Padrão | Uso |
|---|---|---|---|
| `caption` | objeto | `{}` | Legenda: `mode` (`progressive` ou `none`), `keywords` (índices), `maxWords`, `y`, `textCase`, `color`, `keywordColor`, `upcomingColor`, `size` (veja [`captions.md`](captions.md)). |
| `stage` | `devices`, `table`, `none` | `devices` | O que vai no palco. |
| `devices` | lista de 1 a 2 objetos | — | `kind` (`phone` ou `laptop`, padrão `phone`), `image` (asset de imagem, cobre a tela), `screenColor` (padrão `accent`, sem imagem), `screenText` (até 20, 2 linhas, sem imagem), `label` (até 16, 1 linha). |
| `labelStyle` | `leader`, `chip` | `leader` | Rótulos dos mockups: linha-guia vertical + texto, ou chip (ponto + texto em pill). |
| `table` | objeto | — | Para `stage: "table"`: `columns` (2–3, até 12), `rows` (1–6: `label` até 14 e `values` até 10 cada), `highlight` (coluna 0–2), `winner` (coroa, padrão `true`), `highlightAt` (quadro, padrão 30). |
| `footnote` | texto até 120, 2 linhas | — | Nota de fonte em cinza. |
| `mascot` | booleano | `true` | Mostra o mascote. |
| `mascotPoses` | lista de `{ from, pose }` | — | Pose a partir do quadro da cena: `idle`, `happy`, `surprised`, `thinking`, `wow`, `sad`. Antes da primeira, `idle`. |
| `mascotCorner` | `bottom-left`, `bottom-right` | `bottom-left` | Canto (o direito fica sob os botões das redes). |
| `background`, `accent` | cor | `bg`, `accent` | Fundo; cor do mascote e da coluna destacada. |

Larguras dos mockups: um celular sozinho 320 px, um notebook 760; dois
celulares 280 cada, dois notebooks 420, celular + notebook 260 + 520. O texto
da tela sem imagem fica branco ou preto, o que tiver mais contraste com
`screenColor`.

Entradas: mockup i entra (sobe 60 px e aparece) 6 quadros depois do i − 1;
o rótulo começa 14 quadros depois do seu mockup (linha em 10 quadros, depois o
texto). Linhas da tabela entram de 4 em 4 quadros; a coluna destacada cresce
em `highlightAt` e a coroa salta 6 quadros depois.

## Passo a passo

1. Tenha a narração pronta: revisão de narração com a transcrição do próprio
   WAV (Skill `clipforge-narration-producer`). Leia as palavras da
   transcrição (índice, texto, início, fim).
2. Divida a fala em batidas de 1–4 s e escreva uma cena por batida com
   `wordStart`/`wordEnd`. Dê a cada cena um nome que diga o que ela mostra.
3. Escolha as palavras-chave de cada batida e ponha os **índices** em
   `caption.keywords`.
4. Monte o palco: mockups com imagem do projeto (asset `image`) ou tela de
   cor com `screenText`; rótulos curtos; tabela quando houver comparação.
5. Valide (`/validate`), salve e confira PNGs de quadro e a folha de contato;
   rode o lint de layout antes da entrega.

## Exemplo sem a API

`animation/examples/tech-stage-demo.json` (v2) usa a narração das fixtures
(`c1000000-…-01`, transcrição `d1000000-…-01`, 19 palavras, 9 s). Ele valida
contra `animation/fixtures/context/default.context.json` com o manifesto real
e é renderizado pelos quadros dourados:

```powershell
Push-Location animation
node tests/golden/run.ts --suite tech-stage --out C:\caminho\pngs   # PNGs para olhar
node tests/golden/run.ts --suite tech-stage                         # determinismo + hashes
Pop-Location
```

Para usar uma narração real, troque o bloco `audio.narration` pelos IDs e pelo
hash da revisão de narração do projeto e reescreva os `wordStart`/`wordEnd` e
os `keywords` com os índices da transcrição dela. O resto do documento não
muda.

## Elementos avulsos

| Elemento | Props principais | Comportamento |
|---|---|---|
| `text.selection-box` | `x`, `y`, `width`, `height` (área), `pad` (12), `color` (`accent`), `handles` (`true`), `tag` (até 24), `enterFrames` (6) | Contorno de 3 px com 4 alças nos cantos, estilo Figma; entra de 112% para 100%. |
| `label.chip` | `text` (até 24), `x`, `y`, `align` (`left`/`center`/`right`), `size` (30), `dotColor`, `background` (`#1C1C1C`), `textColor`, `enterFrames` (6) | Ponto + texto em caixa alta num pill escuro. v1: Exo 2 espaçada; v2 (F5): JetBrains Mono; v3: texto pelo contraste com o fundo do chip. Mesmas props. |
| `label.leader-line` | `text` (até 24), `anchorX`/`anchorY` (ponto rotulado), `labelX`/`labelY` (fim da linha), `size` (28), `color`, `textColor`, `drawFrames` (10) | Ponto, linha de 3 px que se desenha do ponto ao rótulo, texto além da linha (à direita, à esquerda, abaixo ou acima). |
| `ui.device-mock` | `kind`, `x` (centro), `bottom` (base), `width`, `image`, `screenColor`, `screenText`, `frameColor`, `enterFrames` (12) | Moldura de celular ou notebook em CSS. |
| `ui.reaction-mascot` v3 | `poses`, `corner`, `size` (220), `color` (`accent`), `alertColor` (`fg`; antena em `surprised` e `wow`) | Robô que troca de pose por quadro, balança ±6 px e pisca a cada 3,4 s. |
| `ui.spec-table` v2 | `columns`, `rows`, `highlight`, `winner`, `highlightAt`, `top` (560), `accent`, `crownColor` (`fg`) | Tabela de x 130 a 880, linhas em sequência, coluna destacada e coroa (WinnerBadge). |

Os quadros dos elementos são relativos ao início da camada.
