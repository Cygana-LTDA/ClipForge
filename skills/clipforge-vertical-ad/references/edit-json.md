# `edit.json` — `clipforge.vertical-ad-edit` v1 e v2

O exemplo completo (v1) está em `examples/irisac-003/edit.json`. Caminhos relativos em `source`/`sources.*.file`, `music.file` e `overlay.*` partem da pasta do `edit.json`. Já `output` e `cover.output` partem da raiz do repositório.

A v2 (vários brutos e enquadramento por trecho) está na seção [v2](#v2-vários-brutos-e-enquadramento-por-trecho). A tabela abaixo vale para as duas versões, salvo onde indicado.

| Campo | Significado |
|---|---|
| `schema`, `version` | Obrigatórios: `"clipforge.vertical-ad-edit"` e `1` ou `2`. O build recusa outros valores. |
| `title`, `brand` | Título livre e nome da pasta em `brands/`. |
| `source` | Só v1. Bruto (MOV/MP4). A rotação é aplicada pelo decoder. Em v2 é proibido: use `sources`. |
| `language`, `hotwords` | Idioma e termos que ajudam o Whisper (marca, termos do roteiro). |
| `fps` | 30. |
| `frame` | `scale` (1.2), `cropX`/`cropY` do recorte 1080×1920 depois da escala, `face` [x, y] no quadro de saída (centro dos zooms). Em v1, `scale` é relativo ao bruto decodificado; em v2, ao quadro normalizado de 1080 px de largura. Opcional em v1 e v2 (campos ausentes usam `adlib.FRAME_DEFAULTS`: scale 1.2, cropX 0, cropY 220, face [648, 690]). Em v2, `adlib.load_edit` recusa chaves desconhecidas em `frame`, `takes[].frame` e `sources.<id>`, e `null` no lugar desses objetos ou de seus campos (não é tipo aceito); em v1 o `frame` global não é validado. |
| `tonemap` | `auto` (detecta HLG/PQ), `on` ou `off`. Em v2 é o padrão das fontes sem `tonemap` próprio. |
| `grade` | `lotus-dark` (padrão aprovado) ou `neutral`. |
| `intro` | `seconds`: duração da abertura antes do primeiro trecho. `videoLead`: quanto do vídeo do primeiro trecho aparece por baixo da transição da abertura. |
| `takes[]` | `id`, `start`/`end` no bruto (arredondados para quadros), `zoom` e `text` verificado. No `text`, `\|` quebra a legenda e `*` marca a palavra-chave. Opcional: `keywords[]`. Ids repetidos são erro. Em v2: `source` e `frame` (abaixo). |
| `endCard.seconds` | Duração da tela final. |
| `captions` | `maxWords` (3) e `problemUntil` (âncora; grupos antes dela usam a pílula da fase do problema). |
| `glitch[]` | `{at, before, after}`: janelas de glitch no vídeo e na UI. |
| `music` | Opcional. `file`, `license`, `bpm`, `dropAt` (segundo da virada na faixa) e `dropOn` (âncora onde a virada cai). `ending` é opcional: `{start, at, gainDb, fadeOutAfter, fadeDur}`; com `bpm`, `start` é alinhado ao compasso. Sem `music`, o build gera um `music.wav` silencioso e o `mix.wav` sai só com voz e efeitos. Use isso quando ainda não houver trilha licenciada ou quando a música entrar depois, no app de publicação. |
| `mix` | `lufs`, `truePeak`, `musicDb`, `sfxDb`, `duckThreshold`, `duckRatio`. |
| `sfx[]` | `{type, at, pan, gain, ...}`. Tipos e parâmetros em `scripts/sfx.py`. `typing` usa `until`. |
| `overlay.timeline` | O `timeline.js` do vídeo (`CONTENT` + `scene(t)` + `setup(CONTENT, scene)`). |
| `overlay.html`, `overlay.css` | Opcionais (caminhos relativos ao `edit.json`). Viram `scene.html`/`scene.css` na pasta `overlay/`: o `scene.html` substitui o marcador `<!--SCENE-->` do `template/overlay.html` e o `scene.css` é ligado antes de `</head>`, depois dos estilos do template. Sem esses campos, a página do template fica intacta. |
| `colors` | Opcional. `{"<chave de colors do brand.json>": "#RRGGBB"}` sobrepõe as cores do kit só neste vídeo (também a variável `--<chave>Rgb` do `brand.css`), por exemplo `{"problem": "#F2A93B"}`. Chave que o kit não define é erro. |
| `cover` | `{at, output}`: quadro exportado como capa. |
| `output` | MP4 final. Nunca é sobrescrito sem `--overwrite`. |

`build.py --output OUT.mp4 --cover-output CAPA.png` sobrepõe `output` e `cover.output` sem editar o `edit.json` (caminhos relativos à pasta atual). A recusa de sobrescrever sem `--overwrite` vale também para eles. A regressão usa isso para renderizar em `artifacts/vertical-ad/_regressao/`.

## v2: vários brutos e enquadramento por trecho

```json
{ "schema": "clipforge.vertical-ad-edit", "version": 2,
  "sources": { "IMG_0016": {"file": "../_brutos/pixel/IMG_0016.MOV", "tonemap": "auto"},
               "IMG_0018": {"file": "../_brutos/pixel/IMG_0018.MOV"} },
  "frame": {"scale": 1.1, "cropX": 54, "cropY": 120, "face": [560, 700]},
  "takes": [ {"id": "R1", "source": "IMG_0016", "start": 4.85, "end": 8.05, "zoom": 1.0, "text": "...",
              "frame": {"cropX": 0, "face": [430, 700]}},
             {"id": "R2", "source": "IMG_0018", "start": 37.05, "end": 41.45, "zoom": 1.06, "text": "..."} ] }
```

Os demais campos são iguais aos da v1. Exemplo real: `artifacts/vertical-ad/_regressao/v2-pixel/edit.json` (Pixel 001 com os 4 brutos originais).

| Campo (v2) | Significado |
|---|---|
| `sources` | Obrigatório. `{"<id>": {"file", "tonemap"?}}`. Ids seguem `^[A-Za-z0-9_-]{1,32}$` e não podem se repetir. `file` é relativo ao `edit.json`. `tonemap` (`auto`/`on`/`off`) é opcional; o padrão é o `tonemap` do topo. |
| `takes[].source` | Obrigatório. Id de uma fonte de `sources`. `start`/`end` são segundos **desse** bruto (sem deslocamento de concatenação). |
| `takes[].frame` | Opcional. Sobrepõe campo a campo o `frame` global só neste trecho (`scale`, `cropX`, `cropY`, `face`). O zoom do trecho usa o `face` efetivo dele. |

**Erros (nunca corrigidos em silêncio):** versão diferente de 1 e 2; `source` no topo em v2; `sources` ausente ou vazio; id de fonte inválido ou repetido; fonte sem `file` ou com campo desconhecido; trecho sem `source` ou com fonte não declarada; id de trecho inválido ou repetido; `end <= start`; `frame` com campo desconhecido, `scale <= 0`, `cropX`/`cropY` fracionário ou negativo, ou `face` que não seja `[x, y]`. A existência dos arquivos é conferida pelas etapas que os usam (`base` falha antes de codificar se faltar um bruto ou se o recorte não couber).

**Normalização (só v2).** Antes de `frame.scale`/`crop`, cada fonte passa por: rotação aplicada pelo decoder, `fps=<fps de saída>`, `scale=1080:-2:flags=lanczos` (largura 1080 mantendo a proporção) e, se HDR (`tonemap` efetivo da fonte), o mesmo tonemap da v1. O fps vem primeiro e o tonemap depois da redução para não processar 4K60 em ponto flutuante. Com isso, `frame.scale` vale o mesmo para um bruto 1080×1920@30 e um 2160×3840@60 (o 4K60 da Cygana, `IMG_0034`, exigiria `scale` ≈ 0,65 na v1). Para bruto 1080×1920, a escala é passagem direta e o quadro é o mesmo da v1. `-frames:v` conta quadros de saída, então cada trecho tem exatamente `round((end-start)·fps)` quadros qualquer que seja o fps do bruto.

**Áudio e vídeo de cada trecho** são cortados do mesmo bruto com o mesmo `-ss`, na linha do tempo do próprio arquivo. Brutos de câmera começam vídeo e áudio em 0; o `base` avisa quando uma fonte tem `start_time` diferente entre vídeo e áudio (sinal de arquivo remuxado ou concatenado, como o `pixel-takes.mov`, cujo vídeo começava 0,0433 s depois).

**Migração v1 → v2.** `scripts/migrate_edit.py IN.json OUT.json [--source-width W]` grava um arquivo NOVO (recusa OUT existente, exit 2) e valida o resultado antes de publicá-lo:

- `source` vira `sources: {"main": {"file": ...}}` e cada trecho ganha `"source": "main"`;
- `frame.scale` é multiplicado por largura decodificada / 1080 (lida com ffprobe, rotação aplicada, ou `--source-width`) para manter o mesmo enquadramento; `cropX`, `cropY` e `face` não mudam; bruto de 1080 px mantém a escala;
- caminhos relativos ao `edit.json` (`source`, `music.file`, `overlay.*`) são recalculados se OUT ficar em outra pasta; `output` e `cover.output` (relativos à raiz) são copiados.

**Compatibilidade v1.** A v1 é lida como sempre e gera o mesmo grafo de filtros byte a byte (teste `tests/test_edit_v2.py` contra os 5 `edit.json` v1 aprovados). Em v1, `sources`, `takes[].source` e `takes[].frame` são erro (a v1 os ignoraria). Para quem lê o edit pela API da Skill (`adlib.load_edit`), a v1 aparece como uma fonte única `main`: `Edit.version`, `Edit.sources` (`id → Source(id, file, path, tonemap)`), `Take.source`, `Take.source_path`, `Take.tonemap`, `Take.frame` (efetivo: padrões < `frame` global < `takes[].frame`) e `Take.frame_override`. `ed.data` continua sendo o JSON original (`ed.data["source"]` em v1).

## Âncoras de tempo

As âncoras valem em `at`, `until`, `dropOn`, `problemUntil` e nos `glitch` do `edit.json`. No `timeline.js`, use os equivalentes `take()`, `word()` e `wordAt()`.

- `4.2`: segundo absoluto da saída.
- `R1`: início do trecho R1 na saída. `end`: início da tela final. `total`: fim do vídeo.
- `R1:recado`: início da palavra (sem pontuação nem maiúsculas). `R1:o#2`: segunda ocorrência.
- `R2@2`: terceira palavra do trecho (índice a partir de 0).
- Sufixo `+0.1` / `-0.3` desloca a âncora.

## Arquivos gerados na pasta de trabalho

- `words.json`, `timing.js` (`window.TIMING`: trechos, palavras e janelas de glitch) e `captions.js` (`window.CAPS`).
- `overlay/`: a pasta `template/` inteira (com subpastas), kit de marca, `brand.css`, `timeline.js` e, se houver, `scene.html`/`scene.css`.
- `base.mp4`, `voice.wav`, `music.wav`, `sfx.wav` e `mix.wav`.
- `ov/o_NNNN.png`: quadros da UI com alfa. Se a sequência misturar PNGs `rgb24` (quadros opacos) e `rgba`, o `compose` monta `ov_rgba/` só com RGBA e compõe a partir dela; `ov/` não é alterada.
- `stems/video.mp4`: o vídeo final sem áudio (x264, BT.709). O MP4 entregue é remux dele com `mix.wav` (AAC 256k, 48 kHz), sem recodificar quadros.
- `stems/stems.json`: manifesto `clipforge.vertical-ad-stems` v1 (`video`, `voice`, `sfx`, `fps`, `frames`, `total`, `mix`, `output`, `createdAt`), com caminhos relativos à pasta de trabalho e `output` absoluto.
- `review/`: pranchas e `review.json`.

## Trocar a trilha depois (`music.py apply`)

- `music.py scan [--dir Clips/_trilhas]` cria ou atualiza `catalogo.json` (`clipforge.track-catalog` v1): `id` (nome do arquivo sem extensão), `file`, `title`/`author`/`sourceUrl` lidos da nota `<id> - licença.txt`, `licenseNote` (`null` sem nota), `contentIdFree`, `duration`, `bpm`, `dropAt` e `measuredAt`. O scan só atualiza medições e preenche metadados vazios; nunca apaga entradas, faixas ou notas.
- Campos aditivos do catálogo (continua v1): `origin` (`generated` quando a linha `Origem:` da nota diz "gerada por código"/musicgen, `licensed` para outra nota, `null` sem nota), `platforms` (lista da linha `Plataformas:`, `null` sem ela), `approved` (`false` com `Aprovação: pendente`, `true` com outro texto, `null` sem a linha; o scan nunca desfaz uma aprovação) e `outroAt` (só nas geradas: início da cadência final). Nas faixas de `musicgen.py`, `bpm`, `dropAt` e `outroAt` são os valores exatos da nota (`BPM:`, `Virada:`, `Final:`).
- Faixa gerada num edit: `music.file` aponta para o WAV em `Clips/_trilhas`, `bpm`/`dropAt` vêm do catálogo. Gerada com `--edit` (duração = total do vídeo, virada na âncora), ela cobre o vídeo inteiro e termina na cadência. Gerada genérica (ex.: 30 s) num vídeo mais curto, emende a cadência com `ending.start = outroAt`, `ending.at` = total do vídeo − (duração da faixa − `outroAt`) e `fadeOutAfter` ≥ duração − `outroAt`. Com `bpm`, o build ainda alinha `start` ao compasso; ouça a emenda.
- `music.py apply EDIT --work DIR --track <id|arquivo> [--drop-on ÂNCORA] [--drop-at SEG] --output OUT.mp4 [--json] [--dir PASTA]`:
  - `dropOn` padrão: `music.dropOn` do edit, senão o início do último trecho (CTA). `dropAt` padrão: o do catálogo. `ending` do edit só é reaproveitado se a faixa for a mesma.
  - Entradas: com `stems/stems.json`, vídeo, voz e efeitos vêm do manifesto; sem ele, o vídeo vem do `output` do edit (`-map 0:v`) e voz/efeitos de `voice.wav`/`sfx.wav` da pasta de trabalho. Recusa se a duração do vídeo não bater com o edit.
  - Saídas: `music/<trackId>/music.wav`, `mix.wav` e `apply.json` na pasta de trabalho; OUT é remux com `-c:v copy` (pacotes de vídeo conferidos por MD5 antes de publicar o arquivo).
  - Recusa OUT existente (exit 2) e faixa sem nota de licença. Imprime `PROGRESS n`; com `--json`, a última linha é `{"output","lufs","truePeak","trackId","dropOn","dropAt"}`. Ctrl+C, SIGTERM e SIGBREAK removem o arquivo parcial (`.<nome>.partial.mp4`); depois de um kill forçado, o próximo `apply` para o mesmo OUT o remove.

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
