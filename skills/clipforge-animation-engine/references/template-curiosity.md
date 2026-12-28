# Template "Curiosidade pt-BR" (`curiosity.scene` v4)

Quinta peça (`docs/index.html#animacao-catalogo`, template 5; referências
desmontandoomundo e explicando3d). Código em `animation/src/templates/curiosity/`.
Personagens 3D estão fora do escopo: o visual é a imagem com Ken Burns (ou o
vídeo) mais anotações.

Documento novo usa a v4, que é a v3 com `size` em cada item de `labels`. A v3 é a v2 com a legenda da `text.caption` v7 (`over`, `bandColor`, `fromWord`, `toWord`). A v2 tem título, selo, chips e CTA nas cores da marca (`accent` e `titleBand.textColor`) e legenda da
`text.caption` v5. A v1, em amarelo com preto, continua para as revisões que já a usam.

## O quadro

| Camada | Posição | Elemento |
|---|---|---|
| B-roll | tela cheia | imagem com Ken Burns ou vídeo, `broll.dim` (25) |
| Setas vermelhas | onde você apontar | `diagram.arrow` |
| Rótulos | onde você apontar | `chip` (ponto + texto em pill) ou `leader` (ponto, linha-guia, texto) |
| Selo de acelerado | (740, 520) | `label.speed-badge` |
| Faixa de título | centro em y 230 (~12%) | `text.title-band` |
| Legenda `punch` | centro em y 1380 (~72%) | `text.caption` v5, palavra-chave em `accentHi` |
| CTA "comenta X" | y 1150 | `ui.cta-end-card` |
| @handle | y 1500 | `label.handle-watermark` |

## Props

| Prop | Tipo | Padrão | Uso |
|---|---|---|---|
| `broll` | objeto | — | Igual ao do `keyword-pill.scene`. |
| `caption` | objeto | `{}` | `mode` (`punch`, `pill`, `none`), `keywords`, `y` (1380)… Veja [`captions.md`](captions.md). |
| `titleBand` | objeto | — | `text` (até 48, 2 linhas), `at` (0), `y` (230). Com `at > 0` a faixa desce na entrada. |
| `labels` | lista 0–4 | — | `kind` (`chip`/`leader`), `text` (até 24), `at`, `x`, `y` (centro do chip ou ponto rotulado), `toX`/`toY` (fim da linha do `leader`; sem valor, x+200 e y−140), `size` (v4: a letra, em px). Para mover um rótulo ou pôr outro texto, use `layers` na própria cena. |
| `arrows` | lista 0–4 | — | `x1`, `y1` (cauda), `x2`, `y2` (ponta), `at`, `color` (`#FF2E2E`). |
| `speedBadge` | objeto | — | `text` (`2×`), `at`, `x`, `y`. |
| `cta` | objeto | — | `word` (até 16), `prefix` (`Comenta`), `at` (sem valor: nos últimos 75 quadros da cena), `y`. |
| `handle` | texto até 30 | — | Marca d'água. |
| `background` | cor | `bg` | — |

Todo `at` conta quadros **desde o início da cena**; a anotação só existe depois
dele, então a cena se constrói no tempo. Timing: palavras ou `durationFrames`
(30–1800). Um `at` no último quadro da cena ou depois é erro de validação
(`template.frame_beyond_scene`): a anotação nunca apareceria. Os chips usam a
JetBrains Mono (mesma face do `label.chip` v2).

## Dicas

- Coordenadas: o frame é 1080 × 1920. Aponte as setas e os rótulos para o que a
  imagem mostra de verdade; o exemplo usa imagens placeholder, então as posições
  dele não significam nada.
- Rótulos e selo ficam abaixo de y 1240 e à esquerda de x 880 para não gerar aviso.
- Faixa de título e legenda nas posições das referências dão avisos de área
  conservadora (topo 290 / base 1300), nunca erro.

## Exemplo

`animation/examples/curiosity-demo.json` (v2), narrado pela transcrição das
fixtures: faixa, chip, seta e selo na cena 1; rótulo com linha-guia e seta na cena
2; palavra final com @handle na 3; CTA "COMENTA OCEANO" na cena 4. Golden
`--suite curiosity`.
