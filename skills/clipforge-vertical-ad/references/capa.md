# Passo 9: capa

Detalhe do passo 9 do [SKILL.md](../SKILL.md#fluxo): `cover_frames.py`, `verticalad/covers/cover.js` e os campos do `capa.json`.

**Capa.** Escolha o quadro numa prancha (`cover_frames.py`, que já converte HDR com libplacebo bt.2446a) e componha a capa com `verticalad/covers/cover.js` e um `capa.json` na pasta do vídeo. Expressão, plano, título, pílula, fundo e cores vêm do pedido ou do estilo do canal ([aparência](#aparência-à-escolha)); o `cover.js` avisa quando o rosto cai sob o título. Ele desenha o título em 1 ou 2 linhas e reduz a letra até caber na área do texto (800 px sem escolha): um título longo sai pequeno. Um destino que usa um quadro do próprio vídeo não precisa desta capa. **A grade do perfil corta a capa:** o Instagram mostra só o 3:4 do meio (y 240 a 1680 de 1920). Título, rosto e logotipo ficam dentro dele; `--guias` desenha o corte em verde e grava uma cópia só para conferir, e o `cover.js` avisa quando o texto sai dele ou entra na coluna de botões do Reels. Mostre ao usuário a capa inteira e o recorte.
```powershell
& .venv\Scripts\python.exe verticalad/scripts/recorte/cover_frames.py "<bruto>" --out <pasta>/capa/work --from 1.0 --to 3.2 --count 12
& .venv\Scripts\python.exe verticalad/scripts/recorte/cover_frames.py "<bruto>" --out <pasta>/capa/work --pick 2.58
node verticalad/covers/cover.js <pasta>/capa/capa.json --guias
```
**Cor do vídeo na capa.** Se o `grade` do anúncio é o ajuste da Edição (`clipforge.grade`), acrescente `--edit <pasta>/edit.json` aos comandos do bruto: o quadro sai com a conversão e o visual do vídeo, no instante em que ele aparece. A vinheta fica de fora, porque é do quadro 9:16. Com um visual do próprio anúncio, `--edit` não muda nada. O `base.mp4` já tem a cor e vai sem `--edit`.

O `capa.json` aceita `brand`, `image` (o quadro do `--pick`) ou `base` + `at`, `face` [x, y] nos pixels da imagem, `zoom` (1,5), `offset`, `logo`, `logoH`, `kicker`, `lines` (`*palavra*` vira pílula), `out` e `outAbs`. Exemplo: `artifacts/vertical-ad/pixel-mesmo-problema/capa/capa.json`. Nada é sobrescrito.
- **Foto do iPhone (HEIC):** `cover_frames.py <foto.HEIC> --out <pasta>` grava o PNG em tamanho cheio (a grade de blocos não aceita filtro no FFmpeg 9.1); o `cover.js` também aceita o HEIC direto em `image`.
- **Pessoa recortada sobre um fundo** (react de site): `"cutout": true` recorta a foto com `matte.py --still` (ou `{"ratio": 0.18, "levels": [170, 240]}`, os valores da capa da Cygana); `background` é uma imagem ou um vídeo (quadro em `bgAt` s), desenhado com 1080 de largura sob a foto e deslocado por `bgOffset` [x, y].
- **Rosto baixo no quadro:** `"faceFree": true` leva o rosto ao `faceTarget` mesmo que a foto não cubra mais a tela; a parte descoberta mostra o `background` ou o fundo escuro, e a borda da foto esmaece. `"textTop": "auto"` tira o título de cima do rosto (sobe, ou desce se não couber abaixo do logotipo). Sem esses campos, a capa sai igual e o `cover.js` só avisa quando o rosto cai sob o título.

## Aparência à escolha

Todos opcionais, no arquivo inteiro ou numa das `covers` (a capa vence, campo a campo). Sem eles, a capa sai igual à de antes.

| Campo | O que muda | Sem escolha |
|---|---|---|
| `title` | `{color, size, minSize, weight, case, lineHeight, letterSpacing, shadow}`: `size` é o tamanho de partida e `minSize`, até onde ele encolhe para caber; `case` é `"upper"`, `"lower"` ou `"none"` (como escrito); `shadow: "none"` tira a sombra | branco, 124 px, mínimo 80, peso 800, entrelinha 1,12, espaço −1 px, com sombra |
| `pill`, `pillInk` | fundo e texto da pílula | `accentDeep` do kit e branco |
| `hi`, `accent` | texto e traços da linha de cima (`kicker`) | `accentHi` e `accent` do kit |
| `backgroundColor` | cor sob a foto | `#0A0A0A` |
| `shade` | `"none"` ou `{color, top, bottom, edges}`: os degradês de cima, de baixo e das bordas, cada um com força de 0 (desligado) a 1 | força 1, na cor de `backgroundColor` |
| `edge` | `"none"` ou a cor da linha fina em y 1060 | branca |
| `textArea` | `{left, right, align}`: margens em px e alinhamento (`"left"`, `"center"`, `"right"`) | 140, 140, centro |
| `logoAlign` | `"left"`, `"center"` ou `"right"`; fora do centro, usa as margens de `textArea` | centro |

```json
"title": {"color": "#1C1B2E", "size": 150, "weight": 900, "shadow": "none"}, "pillInk": "#1C1B2E",
"backgroundColor": "#F6F1E7", "shade": {"top": 0, "edges": 0}, "textArea": {"left": 70, "right": 70, "align": "left"}
```

Campo desconhecido dentro de um deles, cor fora de `#RRGGBB` e número fora da faixa são erro. Com fundo claro, use um logotipo que apareça nele.
