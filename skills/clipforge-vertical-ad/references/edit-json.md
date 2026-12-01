# `edit.json` — `clipforge.vertical-ad-edit` v1

O exemplo completo está em `examples/irisac-003/edit.json`. Caminhos relativos em `source`, `music.file` e `overlay.timeline` partem da pasta do `edit.json`. Já `output` e `cover.output` partem da raiz do repositório.

| Campo | Significado |
|---|---|
| `schema`, `version` | Obrigatórios: `"clipforge.vertical-ad-edit"` e `1`. O build recusa outros valores. |
| `title`, `brand` | Título livre e nome da pasta em `brands/`. |
| `source` | Bruto (MOV/MP4). A rotação é aplicada pelo decoder. |
| `language`, `hotwords` | Idioma e termos que ajudam o Whisper (marca, termos do roteiro). |
| `fps` | 30. |
| `frame` | `scale` (1.2), `cropX`/`cropY` do recorte 1080×1920 depois da escala, `face` [x, y] no quadro de saída (centro dos zooms). |
| `tonemap` | `auto` (detecta HLG/PQ), `on` ou `off`. |
| `grade` | `lotus-dark` (padrão aprovado) ou `neutral`. |
| `intro` | `seconds`: duração da abertura antes do primeiro trecho. `videoLead`: quanto do vídeo do primeiro trecho aparece por baixo da transição da abertura. |
| `takes[]` | `id`, `start`/`end` no bruto (arredondados para quadros), `zoom` e `text` verificado. No `text`, `\|` quebra a legenda e `*` marca a palavra-chave. Opcional: `keywords[]`. |
| `endCard.seconds` | Duração da tela final. |
| `captions` | `maxWords` (3) e `problemUntil` (âncora; grupos antes dela usam a pílula da fase do problema). |
| `glitch[]` | `{at, before, after}`: janelas de glitch no vídeo e na UI. |
| `music` | Opcional. `file`, `license`, `bpm`, `dropAt` (segundo da virada na faixa) e `dropOn` (âncora onde a virada cai). `ending` é opcional: `{start, at, gainDb, fadeOutAfter, fadeDur}`; com `bpm`, `start` é alinhado ao compasso. Sem `music`, o build gera um `music.wav` silencioso e o `mix.wav` sai só com voz e efeitos. Use isso quando ainda não houver trilha licenciada ou quando a música entrar depois, no app de publicação. |
| `mix` | `lufs`, `truePeak`, `musicDb`, `sfxDb`, `duckThreshold`, `duckRatio`. |
| `sfx[]` | `{type, at, pan, gain, ...}`. Tipos e parâmetros em `scripts/sfx.py`. `typing` usa `until`. |
| `overlay.timeline` | O `timeline.js` do vídeo (`CONTENT` + `scene(t)` + `setup(CONTENT, scene)`). |
| `cover` | `{at, output}`: quadro exportado como capa. |
| `output` | MP4 final. Nunca é sobrescrito sem `--overwrite`. |

## Âncoras de tempo

As âncoras valem em `at`, `until`, `dropOn`, `problemUntil` e nos `glitch` do `edit.json`. No `timeline.js`, use os equivalentes `take()`, `word()` e `wordAt()`.

- `4.2`: segundo absoluto da saída.
- `R1`: início do trecho R1 na saída. `end`: início da tela final. `total`: fim do vídeo.
- `R1:recado`: início da palavra (sem pontuação nem maiúsculas). `R1:o#2`: segunda ocorrência.
- `R2@2`: terceira palavra do trecho (índice a partir de 0).
- Sufixo `+0.1` / `-0.3` desloca a âncora.

## Arquivos gerados na pasta de trabalho

- `words.json`, `timing.js` (`window.TIMING`: trechos, palavras e janelas de glitch) e `captions.js` (`window.CAPS`).
- `overlay/`: template, kit de marca, `brand.css` e `timeline.js`.
- `base.mp4`, `voice.wav`, `music.wav`, `sfx.wav` e `mix.wav`.
- `ov/o_NNNN.png`: quadros da UI com alfa.
- `review/`: pranchas e `review.json`.

## Escrevendo o `timeline.js`

- **Funções puras de `t`:** não use transições CSS, timers ou estado entre quadros. Os quadros são renderizados fora de ordem, por vários processos.
- **Âncoras:** ancore os eventos em palavras (`word('R1','recado')`) e não em segundos fixos.
- **Textos:** vêm de `CONTENT`. As listas (`chatHistory`, `tabs`, `rows`, `toggles`) são montadas por `engine.js`.
- **Helpers de `engine.js`:**
  - `S(el, opacidade, x, y, escala)` posiciona e mostra o elemento;
  - `popWin(t, t0, t1)` faz entrada e saída;
  - `growIn(...)` faz a bolha de chat crescer empurrando o histórico;
  - `dots(t, ids)` anima os pontinhos de "digitando";
  - `P`, `lerp`, `eOut`, `eIO` e `eBack` cuidam de progresso e easing.
