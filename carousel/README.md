# Carrossel em vídeo

O que desenha o carrossel: um documento `clipforge.motion-document` vira quadros PNG, um MP4 e um MP4 por card. A prévia da tela e o
vídeo usam o mesmo desenhista. O fluxo de trabalho está na Skill
[`clipforge-motion-composer`](../skills/clipforge-motion-composer/SKILL.md), e o desenho geral, em
[`docs/index.html#composicoes-verticais`](../docs/index.html#composicoes-verticais).

| Arquivo | O que faz | Quem usa |
|---|---|---|
| `canvas.mjs` | O desenhista: cenas, camadas, textos, transições e os tempos da trilha. Só o canvas do navegador, sem dependência. | A tela (`frontend/src/motion`) e o `motion.cjs` |
| `canvas.d.mts` | Os tipos do documento e do desenhista. | A tela |
| `motion.cjs` | Abre o Chrome, pinta cada quadro com o desenhista e manda para o FFmpeg. O uso está no começo do arquivo. | A API (`MotionTools.cs`) |
| `svg.cjs` | Transforma um SVG local em PNG transparente. | A API |

Dos outros módulos, usa só quem acha o navegador (`media/browser.cjs`). A tela, a API (rotas, revisões e fila) e os programas da Skill ficam onde estão, e
`scripts/boundaries.json` diz quem entra aqui e por quais arquivos. Uma segunda cópia do desenhista é reprovada.

Uma vez por máquina, com Chrome ou Edge instalado: `npm ci --prefix carousel`. Instala o `puppeteer-core` 23.11.1 e não baixa navegador.

```powershell
python scripts/run_tests.py carousel
python scripts/run_tests.py api -- --filter "FullyQualifiedName~MotionRendering"   # os quadros iguais aos do desenhista congelado
```
