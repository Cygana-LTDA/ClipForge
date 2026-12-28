# Template "Pill na palavra-chave" (`keyword-pill.scene` v2)

Quarta peça do catálogo (`docs/index.html#animacao-catalogo`, template 4; referência
charles.zhengg). Código em `animation/src/templates/keyword-pill/`.

Documento novo usa a v4, em que a pontuação encostada na palavra-chave fica junto da pílula e o espaço que não quebra é respeitado. A v3 traz a legenda da `text.caption` v7; a v2 tem a da v5 (`caption.blocks`); a v1 continua para as revisões que já a usam.

## O quadro

| Zona | Altura | O que fica |
|---|---|---|
| B-roll | tela cheia | imagem com Ken Burns ou vídeo (quadros extraídos), escurecido por `broll.dim` |
| Título-gancho | centro em y 420 (~22%) | texto branco pesado; a **palavra-chave** ganha um pill colorido |
| Legenda `pill` | centro em y 1380 (~72%) | 2–5 palavras; pill colorido na palavra-chave |
| @handle | y 1500 | marca d'água fixa, opcional |

O título fica em destaque por `hook.showFrames` (75 quadros = 2,5 s; 2–3 s nas
referências) e depois escurece em `dimFrames` (12) até `dimTo` % de brilho (40): as cores
vão em direção ao preto (opacas, nunca translúcidas) e o título continua sobre o B-roll. O pill da palavra-chave "pipoca" 6 quadros depois
do início da cena (o título já está legível no quadro 0).

## Props

| Prop | Tipo | Padrão | Uso |
|---|---|---|---|
| `hook` | objeto, opcional | — | Sem ele a cena é só B-roll com legenda (as cenas depois do gancho). |
| `hook.text` | richText, até 54, 3 linhas, **1** palavra-chave | — | `"E se o [[oceano]] tivesse som?"`. A palavra-chave pode ter várias palavras. |
| `hook.y`, `hook.size` | inteiros | 420; pelo comprimento | Posição (200–800) e fonte (48–140). |
| `hook.pillColor`, `hook.keywordColor`, `hook.textColor` | cores | `accent`, `fg`, `fg` | Fundo do pill, texto no pill, resto do texto. Com pill claro use `keywordColor` escuro. |
| `hook.showFrames`, `hook.dimFrames`, `hook.dimTo` | inteiros | 75, 12, 40 | Tempo em destaque, duração e brilho final (%). |
| `broll` | objeto, opcional | — | `asset` (imagem ou vídeo), `motion` (`ken-burns`/`static`), `zoomFrom`/`zoomTo`, `fromX`…`toY`, `easing`, `startSeconds`, `loop`, `focusX`/`focusY`, `dim` (25). Veja [`elements-media.md`](elements-media.md). |
| `caption` | objeto | `{}` | `mode` (`pill`, `punch` ou `none`), `keywords` (índices de palavras da transcrição), `y` (1380), e os campos de [`captions.md`](captions.md). |
| `handle` | texto até 30 | — | Marca d'água. |
| `background` | cor | `bg` | Fundo atrás do B-roll. |

Timing: `{ wordStart, wordEnd }` ou `durationFrames` (30–1800).

## Dicas e armadilhas

- A legenda em 1380 (centro) fica dentro da margem conservadora de legenda
  (y ≤ 1460 desde 15/12/2026; antes avisava). Se o bloco crescer e passar de
  y 1460, o lint dá **aviso** `lint.safe_area.conservative`, nunca erro.
- Texto branco sobre B-roll claro dá `lint.contrast.low` (erro). Suba `broll.dim`
  (o exemplo de vídeo usa 55) em vez de trocar a cor.
- Vídeo: veja "Assets" em [`elements-media.md`](elements-media.md).

## Exemplo

`animation/examples/keyword-pill-demo.json` (v2), narrado pela transcrição das
fixtures (19 palavras, 9 s). Cena 1: gancho com pill em "oceano" sobre imagem com
Ken Burns; cena 2: B-roll em vídeo (quadros extraídos) com legenda; cena 3: imagem
e `@handle`; cena 4: fecho. Golden `--suite keyword-pill`.

```powershell
Push-Location animation
node tests/golden/run.ts --suite keyword-pill --out C:\caminho\pngs   # PNGs para olhar
node tests/golden/run.ts --suite keyword-pill                         # determinismo + hashes
Pop-Location
```

O exemplo usa os assets PLACEHOLDER `f5a00000-…` (veja `elements-media.md`); num
projeto real troque `broll.asset` pelos IDs dos assets do projeto e o bloco
`audio.narration` pela revisão de narração real, reescrevendo `wordStart`,
`wordEnd` e `keywords` com os índices da transcrição dela.
