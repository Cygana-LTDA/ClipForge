# Passo 9: capa

Detalhe do passo 9 do [SKILL.md](../SKILL.md#fluxo): `cover_frames.py`, `verticalad/covers/cover.js` e os campos do `capa.json`.

**Capa.** Escolha o quadro numa prancha (`cover_frames.py`, que já converte HDR com libplacebo bt.2446a) e componha a capa com `verticalad/covers/cover.js` e um `capa.json` na pasta do vídeo. Expressão, plano, título, pílula e fundo vêm do estilo aprovado; o rosto não fica sob o título e as cores são só as do kit. O `cover.js` desenha o título em 1 ou 2 linhas e reduz a letra até caber em 800 px: um título longo sai pequeno. Um destino que usa um quadro do próprio vídeo não precisa desta capa. **A grade do perfil corta a capa:** o Instagram mostra só o 3:4 do meio (y 240 a 1680 de 1920). Título, rosto e logotipo ficam dentro dele; `--guias` desenha o corte em verde e grava uma cópia só para conferir, e o `cover.js` avisa quando o texto sai. Mostre ao usuário a capa inteira e o recorte.
```powershell
& .venv\Scripts\python.exe verticalad/scripts/recorte/cover_frames.py "<bruto>" --out <pasta>/capa/work --from 1.0 --to 3.2 --count 12
& .venv\Scripts\python.exe verticalad/scripts/recorte/cover_frames.py "<bruto>" --out <pasta>/capa/work --pick 2.58
node verticalad/covers/cover.js <pasta>/capa/capa.json --guias
```
O `capa.json` aceita `brand`, `image` (o quadro do `--pick`) ou `base` + `at`, `face` [x, y] nos pixels da imagem, `zoom` (1,5), `offset`, `logo`, `logoH`, `kicker`, `lines` (`*palavra*` vira pílula), `out` e `outAbs`. Exemplo: `artifacts/vertical-ad/pixel-mesmo-problema/capa/capa.json`. Nada é sobrescrito.
- **Foto do iPhone (HEIC):** `cover_frames.py <foto.HEIC> --out <pasta>` grava o PNG em tamanho cheio (a grade de blocos não aceita filtro no FFmpeg 9.1); o `cover.js` também aceita o HEIC direto em `image`.
- **Pessoa recortada sobre um fundo** (react de site): `"cutout": true` recorta a foto com `matte.py --still` (ou `{"ratio": 0.18, "levels": [170, 240]}`, os valores da capa da Cygana); `background` é uma imagem ou um vídeo (quadro em `bgAt` s), desenhado com 1080 de largura sob a foto e deslocado por `bgOffset` [x, y].
- **Rosto baixo no quadro:** `"faceFree": true` leva o rosto ao `faceTarget` mesmo que a foto não cubra mais a tela; a parte descoberta mostra o `background` ou o fundo escuro, e a borda da foto esmaece. `"textTop": "auto"` tira o título de cima do rosto (sobe, ou desce se não couber abaixo do logotipo). Sem esses campos, a capa sai igual e o `cover.js` só avisa quando o rosto cai sob o título.
