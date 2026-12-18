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
| `grade` | `lotus-dark` (padrão aprovado) ou `neutral`, ou um objeto com ajustes aplicados depois do preset (seção [Cor](#cor-grade-como-objeto)). |
| `variant` | Opcional. `ad` (padrão: o comportamento aprovado) ou `organic` (tela final curta ou loop; seção [Variante](#variante-orgânica-e-loop)). |
| `destinations` | Opcional. Lista de `reels`, `meta-ads`, `tiktok`, `shorts` (padrão: os quatro). Define as áreas seguras que a prévia desenha e o `review.py` confere ([style.md](style.md#áreas-seguras-por-destino)). Quando o edit **declara** o campo com `meta-ads`, `tiktok` ou `shorts`, o template usa o layout seguro (título em y 305, flash da marca em x 130, tela final compacta; `TIMING.safeLayout`, `END_BTN_Y` = 978). Sem o campo (vídeos aprovados até 02/12/2026), o layout histórico continua igual. Declare-o em todo vídeo novo. |
| `hooks` | Opcional. Aberturas alternativas sobre o mesmo miolo; cada uma vira uma entrega (seção [Ganchos](#ganchos-hooks)). |
| `intro` | `seconds`: duração da abertura antes do primeiro trecho. `videoLead`: quanto do vídeo do primeiro trecho aparece por baixo da transição da abertura. |
| `takes[]` | `id`, `start`/`end` no bruto (arredondados para quadros), `zoom` (punch-in centrado no `frame.face`; a prévia avisa quando ele corta a cabeça estimada e sugere a maior escala que a mantém) e `text` verificado. No `text`, `\|` quebra a legenda e `*` marca a palavra-chave. Opcional: `keywords[]`. Ids repetidos são erro. Em v2: `source` e `frame` (abaixo). |
| `takes[].audio` | Opcional. `voice` (padrão: fala do apresentador, transcrita, legendada e nivelada a −20 LUFS), `ambient` (B-roll com o som do próprio bruto no nível original, como uma palma ou um escorregão na parede) ou `mute` (B-roll em silêncio, como uma tela inserida). Trecho sem fala não passa pelo Whisper nem pela revisão de voz e não tem palavras: âncoras usam o início dele (`B1`, `B1+0.4`), nunca `B1:palavra`. `text` e `keywords` nele são erro. Exemplo: `artifacts/vertical-ad/pixel-mesmo-problema/edit.json` (Pixel, 07/12/2026). |
| `takes[].picture` | Opcional, só na v2. `{"source": "<id em sources>", "start": segundos}`: a IMAGEM do trecho sai de outra fonte, a partir de `start`, pela duração do trecho; o áudio, as palavras e a legenda continuam do próprio trecho. É o contraplano de um diálogo: a fala da cliente sobre o T.I. reagindo. O `frame` do trecho vale para a fonte da imagem. `"freeze": true` congela o quadro de `start` pela duração do trecho: é o que se usa quando a fonte da imagem é a tomada seguinte e não há pré-roll para cobrir a fala (Pixel 07/12: a voz da Elen sobre o Leon parado ao telefone, que descongela quando ele responde). Na revisão, o congelado pareceu estranho. O que foi aprovado é a rampa: `"end": s, "speed": {"from": 0.08}` (`to` padrão 1) estica o trecho `start..end` da fonte pela duração do trecho, começando a 8% e acelerando (ease-in) até a velocidade real no corte. Por isso, o trecho seguinte da mesma fonte deve começar em `end`. O contrário também vale: com `from` maior que `to`, o plano corre acelerado e desacelera até `to` no corte (Cygana 08/12: `"speed": {"from": 2}` faz o gancho da caveira a 2x e chega a 1x na primeira fala). A chegada é em cosseno, sem tranco: fica em `from` e desce até `to` nos últimos segundos, com a duração da descida calculada para a área bater com `start..end`. Cabe de (`from`+`to`)/2 × duração (descida no trecho todo) até pouco menos de `from` × duração. `from` e `to` devem ser diferentes e ficam entre 0 (exclusivo) e 4 quando a rampa passa abaixo de 1x; quando nenhum dos dois fica abaixo de 1x, vão até 30. **Velocidade constante:** `"speed": 8` (um número, também com `end`) acelera o trecho `start..end` por igual; `end` deve ser `start` + velocidade × duração do trecho, com tolerância de um quadro de saída, e o carregamento diz o `end` certo quando não bate. Vai de 0 (exclusivo) a 30; abaixo de 1x é câmera lenta constante, interpolada. Foi o que faltou na Parte 2 do Shiva Switch (09/12): a espera de ~60 s do console ligando cabe num trecho só, `"end": start + 60, "speed": 8` num trecho de 7,5 s, sem o salto de tempo e sem o 4 → 3,5 para passar na validação. Acima de 30x o plano vira sequência de fotos (1 s de fonte por quadro); prefira cortar. Quando a rampa tem trecho abaixo de 1x, a imagem é interpolada (minterpolate, 240 quadros/s); quando nunca fica abaixo de 1x, cada quadro de saída pega o quadro nativo da fonte mais próximo da curva, sem interpolação. Acima de 4x, a placa lê os tempos do trecho numa passada só de decodificação e grava só os quadros escolhidos (no 8x de 60 s, 225 em vez de 3600). Em qualquer caso, cada quadro da placa é exatamente o quadro escolhido: as placas de rampa feitas antes de 09/12, que repetiam um quadro e pulavam outro a cada 6, não são reaproveitadas do cache. `freeze` e `speed` são exclusivos, e o carregamento recusa uma rampa que não cabe na duração. Para um plano contínuo, faça a imagem terminar onde começa o trecho seguinte da mesma fonte (`start` da imagem = `start` do seguinte − duração deste). Exemplo: R3, R5 e R7 de `artifacts/vertical-ad/pixel-mesmo-problema/edit.json`. |
| `endCard.seconds` | Duração da tela final. Obrigatório em `ad`. Em `organic`: padrão 2,0 s, aceito de 1,5 a 2,5 s, ou `"endCard": "none"`. |
| `captions` | `maxWords` (3; vale só para trecho sem `text`: os grupos marcados com `\|`, e o `text` sem `\|`, que vira um grupo por frase, nunca são divididos, e a prévia e o `review.py` avisam o trecho e o grupo que passam do limite, em `captionGroups`) e `problemUntil` (âncora; grupos antes dela usam a pílula da fase do problema). `fitSafe` (opcional, `true`/`false`, padrão `false`): o estágio `overlay` mede cada grupo de legenda na própria página do overlay (`renderer/capfit.js`, com a fonte, a pílula e o pulo de cada palavra) e quebra, na fronteira de palavra, o grupo que entra numa área coberta dos `destinations` (por exemplo a coluna de botões do TikTok, x ≥ 780 a partir de y 840). Escolhe a quebra que deixa menos sobra e, depois, as partes mais equilibradas. Só divide grupos: as quebras `\|`, o `maxWords` e a palavra-chave `*` continuam valendo. Grava só `overlay/captions.js` (o `captions.js` da etapa `words` fica como estava). Uma palavra sozinha que não cabe, ou uma legenda numa faixa de cima ou de baixo, é avisada e não muda. Sem o campo, nada muda no render: a prévia e o `review.py` avisam e sugerem a quebra (`R4: «Tá, mas o que que» (+37 px) -> «Tá, mas o\|que que»`). `dropBackground` (opcional, `true`/`false`, padrão `false`): a etapa `words` tira da legenda gerada (`captions.js`) as palavras de **voz de fundo**, com a mesma medida do `review.py` (palavra ouvida 25 dB ou mais abaixo da mediana das palavras do trecho, no áudio bruto; `scripts/bgvoice.py`) e quando a palavra do `text` coincide com a ouvida e cai no mesmo instante. O `timing.js` continua com todas as palavras (as âncoras não mudam); uma palavra tirada que fechava frase ainda fecha o grupo. Sem o campo, `captions.js` e `timing.js` saem byte a byte iguais. O `review.py` marca a palavra com `droppedFromCaption` e não avisa «voz de fundo na legenda». `style` (opcional, v1 e v2): posição e estilo padrão da legenda em todos os trechos, `{"y", "size", "outline", "shadow", "box"}`, todos opcionais (veja «Posição e estilo da legenda» abaixo). |
| `takes[].caption` | Opcional, v1 e v2, só em trecho com fala. Mesmo objeto de `captions.style`; cada campo presente substitui o padrão neste trecho (um `outline` ou `shadow` objeto substitui o do padrão inteiro). Exemplo: `"caption": {"y": 1205}` põe a legenda abaixo do pescoço só no trecho em que a pessoa está mais alta no quadro. Aceita também `faceChecked` (veja [Legenda × rosto conferida](#legenda--rosto-conferida)) e `hide` (veja [Trecho sem legenda](#trecho-sem-legenda)). |
| `takes[].redact` | Opcional, v1 e v2. Lista de 1 a 8 regiões que escondem parte da imagem do trecho com desfoque ou tarja, com caixas que acompanham o que se move. Veja «Tarja e desfoque (`redact`)» abaixo. |
| `takes[].layers` | Opcional, só na v2. Lista de 1 a 4 imagens compostas sobre a imagem do trecho, com ou sem recorte: a pessoa sem fundo no canto sobre o site em tela cheia. Veja «Camadas (`layers`)» abaixo. |
| `glitch[]` | `{at, before, after}`: janelas de glitch no vídeo e na UI. |
| `music` | Opcional. `file`, `license`, `bpm`, `dropAt` (segundo da virada na faixa) e `dropOn` (âncora onde a virada cai). `file` é um caminho relativo ao `edit.json` ou o **id de uma faixa do catálogo** `Clips/_trilhas/catalogo.json` (sem pasta nem extensão); com id, `bpm`, `dropAt` e `outroAt` ausentes vêm do catálogo (e, se faltarem lá, da nota de licença). Com caminho, `dropAt`/`outroAt` ausentes também vêm do catálogo da pasta ou da nota; `bpm` só do edit (regra antiga do alinhamento ao compasso). `ending` é opcional: `{start, at, gainDb, fadeOutAfter, fadeDur}` (emenda do final real; com `bpm`, `start` é alinhado ao compasso) ou `"outro"` (faixa gerada: seção [Final da trilha](#final-da-trilha)). `outroAt` (opcional): início da cadência final da faixa gerada. Sem `music`, o build gera um `music.wav` silencioso e o `mix.wav` sai só com voz e efeitos. Use isso quando ainda não houver trilha licenciada ou quando a música entrar depois, no app de publicação. |
| `mix` | `lufs` (−14), `truePeak` (−1,5), `musicDb`, `sfxDb` (−3), `duckThreshold` (0,022), `duckRatio` (4,5). `musicDb` padrão **−11** desde 02/12/2026 (trilha ~19–21 dB sob a voz; era −5, 13–15 dB). Edits que escrevem `musicDb` mantêm o valor; para seguir o novo padrão, omita o campo. |
| `sfx[]` | `{type, at, pan, gain, ...}`. Tipos e parâmetros em `scripts/sfx.py`. `typing` usa `until`. |
| `overlay.timeline` | O `timeline.js` do vídeo (`CONTENT` + `scene(t)` + `setup(CONTENT, scene)`). |
| `overlay.html`, `overlay.css` | Opcionais (caminhos relativos ao `edit.json`). Viram `scene.html`/`scene.css` na pasta `overlay/`: o `scene.html` substitui o marcador `<!--SCENE-->` do `template/overlay.html` e o `scene.css` é ligado antes de `</head>`, depois dos estilos do template. Sem esses campos, a página do template fica intacta. |
| `overlay.data` | Opcional (v1 e v2). `{"<nome>": "<arquivo>.json"}`, até 64 arquivos JSON (caminhos relativos ao `edit.json`) que a página do overlay lê em `window.DATA[nome]`. O estágio `overlay` grava `overlay/data.js` e o carrega antes do `engine.js`. A entrada com o nome de uma fonte e um `scroll.json` do `site.cjs` é a página que essa fonte mostra (veja [Overlay preso à página](#overlay-preso-à-página-overlaydata-scenespage-e-pageat)). Nome fora de `^[A-Za-z0-9_-]{1,32}$`, caminho que não termina em `.json`, objeto vazio e `null` são erros. Arquivo ausente ou JSON inválido param o estágio `overlay`. Sem o campo, nada muda. |
| `colors` | Opcional. `{"<chave de colors do brand.json>": "#RRGGBB"}` sobrepõe as cores do kit só neste vídeo (também a variável `--<chave>Rgb` do `brand.css`), por exemplo `{"problem": "#F2A93B"}`. Chave que o kit não define é erro. |
| `logo` | Opcional (v1 e v2). Nome de um logotipo do kit, uma chave de `logos` do `brand.json` (na Shiva Labs: `vertical`, `red`, `color`), para o logotipo do template (lampejo da marca e tela final) neste vídeo. Sem o campo, vale o `logos.onDark` do kit, o logotipo das áreas escuras do template; sem ele, `vertical`. A Shiva Labs declara `"onDark": "red"` desde 09/12 (regra de 07/12: o todo vermelho em fundo escuro); use `"logo": "vertical"` para refazer um vídeo dela de antes com o logotipo claro. Quando o logotipo do template não é o `vertical`, o `brand.css` ganha um halo escuro no lampejo e o brilho vermelho da tela final desce para trás do título, longe do logotipo. Todos os logotipos do kit vão para `overlay/logos/<chave>.svg`, para o `scene.html` usar outro (`<img src="logos/red.svg">`) sem colar o SVG. Logotipo que o kit não tem é erro no estágio de overlay. Kits e edits sem esses campos renderizam como antes. |
| `scenes` | Opcional (v1 e v2). `{"fitSafe": true}` (padrão `false`): o estágio `overlay` grava `overlay/safe.js` (as áreas cobertas dos `destinations`), copia `renderer/fitsafe.js` e carrega os dois antes do `timeline.js`. Cada card da biblioteca de cenas (`Scenes.*`, menos o `chip`) vai para a maior caixa livre na altura dele, a mesma conta que a prévia imprime («em y 860–1240: x 120–780»), e encolhe só quando não cabe. `opts.fitSafe: false` deixa um card onde está. Sem o campo (ou com `false`), a pasta `overlay/` sai byte a byte como antes. Objeto com outro campo, `null` ou `fitSafe` que não seja `true`/`false` é erro. Veja [scenes.md](scenes.md#onde-pôr-na-tela). |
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
| `sources` | Obrigatório. `{"<id>": {"file", "tonemap"?, "kind"?}}`. Ids seguem `^[A-Za-z0-9_-]{1,32}$` e não podem se repetir. `file` é relativo ao `edit.json`. `tonemap` (`auto`/`on`/`off`) é opcional; o padrão é o `tonemap` do topo. `kind` diz o que a fonte mostra: `camera` (o padrão), `screen` (captura de tela, site ou placa feita a partir deles) `site` (uma página que o build grava rolando, sem `file`; veja [Fonte site](#fonte-site-sourceskind-site)) ou `scene3d` (uma sala do Cenário 3D que o build renderiza, sem `file`; veja [Fonte scene3d](#fonte-scene3d-sourceskind-scene3d)). O `review.py` mede a cor dos trechos de `screen`, `site` e `scene3d`, mas os deixa fora da mediana e dos alertas de pretos, brancos, saturação e branco (no resumo, a linha sai como «tela»); vale também para o trecho cuja `picture` vem de uma fonte de tela. `screen` não muda o render. Sem `kind`, a fonte é câmera, mesmo com `tonemap: "off"`: o review só sugere declarar `screen` quando uma fonte sem `kind`, com `tonemap: "off"`, estoura pretos ou brancos. `null` ou valor desconhecido é erro. |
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

## Cor: `grade` como objeto

```json
"grade": {"preset": "lotus-dark", "exposure": 0.2, "temperature": 15, "saturation": 0.95}
```

Os ajustes entram depois do preset, nesta ordem, e só os diferentes do neutro geram filtro (`{"preset": "lotus-dark"}` dá o mesmo filtro que `"lotus-dark"`):

| Campo | Faixa (neutro) | Filtro FFmpeg | Uso |
|---|---|---|---|
| `preset` | `lotus-dark`, `neutral` (`lotus-dark`) | o preset | base do look |
| `exposure` | −2 a 2 EV (0) | `exposure` | trecho escuro ou claro demais: ±0,1–0,4 |
| `temperature` | −100 a 100 (0) | `colortemperature`, 6500 K − 30 K por passo | + aquece, − esfria; ±10–30 |
| `tint` | −100 a 100 (0) | ganho do verde 1 − 0,1 × tint/100 | + magenta, − verde; ±10–30 |
| `contrast` | 0,5 a 2 (1) | `eq=contrast` | 0,9–1,15 |
| `saturation` | 0 a 2 (1) | `eq=saturation` | 0,85–1,15 |
| `vignette` | 0 a 1 (0) | `vignette` extra, ângulo = v × π/3 | 0,75 ≈ a do `lotus-dark` (soma-se a ela) |

Campo desconhecido ou valor fora da faixa é erro (nunca é limitado em silêncio). Confira o efeito com `review.py --summary` (luma, pretos/brancos estourados, saturação e branco R−G/B−G por trecho; aviso quando o branco tem dominante) em vez de FFmpeg avulso.

## Variante orgânica e loop

```json
"variant": "organic", "endCard": "none"
```

- `ad` (padrão): tela final obrigatória (`endCard.seconds`), como o 003.
- `organic`: `endCard` omitido = 2,0 s; `{"seconds": x}` só com 1,5 ≤ x ≤ 2,5; `"none"` = sem tela final, o vídeo termina no último quadro do último trecho (âncoras `end` e `total` passam a ser o mesmo instante). `"none"` em `ad` é erro.
- No loop, escreva a última fala para desaguar no gancho e não ponha glitch em `end` ([style.md](style.md#variante-orgânica-variant-organic)).
- `timing.js` ganha `variant`, `endCardMode` e `hook` só quando diferem do anúncio padrão (o dos vídeos aprovados não muda).

## Ganchos (`hooks`)

Várias aberturas sobre o mesmo miolo, para Trial Reels (comparar trial com trial) e teste de anúncio (corpo e CTA fixos, gancho variando):

```json
"hooks": [
  {"id": "resultado", "title": [["Zero", "*recados"], ["perdidos"]]},
  {"id": "dor", "title": [["Sábado", "sem"], ["*resposta?"]],
   "takes": [{"id": "R1", "start": 12.40, "end": 15.10, "zoom": 1.0,
              "text": "Cliente que manda|mensagem no *sábado|e fica sem resposta"}],
   "intro": {"seconds": 3.0}, "cover": {"at": 1.8, "output": "Clips/IRISAC/capa 004 - dor.png"}}
]
```

| Campo | Significado |
|---|---|
| `id` | Obrigatório, `^[A-Za-z0-9_-]{1,32}$`, único; `main` é reservado (a versão sem gancho). |
| `title` | Linhas do título de abertura, no formato de `CONTENT.hook` (`*` marca a pílula). Substitui `CONTENT.hook` no `#hook` do template (`window.HOOK.title`). Timeline que monta a própria abertura deve usar `HOOK.title \|\| CONTENT.hook` ou ramificar em `HOOK.id`. |
| `takes` | Trechos que substituem os primeiros trechos do edit, **na ordem e com os mesmos ids** (para as âncoras `R1`, `R1@0` continuarem valendo), deixando ao menos um trecho do miolo. Mesmo formato de `takes[]` (em v2, com `source`). |
| `intro` | `{seconds, videoLead}` da abertura desse gancho (o que faltar vem do edit). |
| `cover` | `{at, output}` da capa desse gancho. Sem ele, a capa do edit com o sufixo. |
| `output` | MP4 desse gancho. Sem ele: o `output` do edit com ` - <id>` antes de `.mp4` (`003 - Título - dor.mp4`). |

Um gancho precisa mudar `title`, `takes` ou `intro`; campo desconhecido é erro. Todos os ganchos são validados a cada carga do edit.

- **Âncoras:** `sfx`, `glitch`, `music.dropOn` e `word(...)` do `timeline.js` que apontam para palavras de um trecho trocado precisam existir em todas as versões. Prefira ancorar no início do trecho (`R1`, `R1@0`) ou no miolo.
- **Build:** `build.py EDIT --work DIR` gera a versão principal e cada gancho em `DIR/hooks/<id>/`. `--hook main,dor` escolhe as versões. O gancho reaproveita o trabalho da principal: as palavras do Whisper e as placas de cada trecho ficam no cache compartilhado `artifacts/vertical-ad/_cache/` (chave: conteúdo do bruto, tempos e parâmetros), e o estágio `frames` copia todo quadro de interface cujo DOM renderizado é idêntico a um da principal (`frames-sigs.json`). Um gancho que só troca o título re-renderiza só os quadros da abertura (no IRISAC 003, 6 de 8 quadros amostrados foram copiados, byte a byte iguais a um render completo). Rode a principal primeiro.
- **Prévia e revisão:** `preview.py EDIT --work DIR --hook dor` e `review.py EDIT --work DIR --hook dor` usam `DIR/hooks/dor/`.

## Final da trilha

- **Licenciada:** `ending {start, at, ...}` emenda o final real da faixa, como no 003; sem `ending`, 1 s de fade-out no fim.
- **Gerada sob medida** (`musicgen.py --edit`, duração = total do vídeo, origem `generated` no catálogo ou na nota): sem `ending`, o build **não** faz o fade-out quando a faixa, a partir do início usado, dura o vídeo inteiro (tolerância 0,05 s): ela já termina na cadência.
- **Gerada genérica** (por exemplo 30 s num vídeo de 22 s): `"ending": "outro"`. O trecho da faixa a partir de `outroAt` entra em total − (duração da faixa − `outroAt`), sem alinhamento ao compasso e sem fade (só 20 ms de declique na emenda), para a batida final cair no último quadro. `outroAt` vem de `music.outroAt`, do catálogo ou da nota (`Final:`). Erro se a emenda cair antes da virada.

## Posição e estilo da legenda

`captions.style` (padrão de todos os trechos) e `takes[].caption` (por trecho) valem na v1 e na v2. Sem eles, o overlay sai byte a byte como antes: `#cap` em y 1180 do `template/overlay.html`, ou onde o `scene.css` do vídeo puser.

| Campo | Valor |
|---|---|
| `y` | Pixel de saída do **centro vertical** da linha de legenda (`#capLine` é centrado no topo de `#cap`). Padrão do template: 1180. De 60 a 1860. |
| `size` | Tamanho da fonte em px (template: 64). De 24 a 120. |
| `outline` | `"none"` ou `{"width": px, "color": "#RRGGBB[AA]"}`: contorno por `-webkit-text-stroke`, atrás do preenchimento. `width` maior que 0 e até 12; cor padrão preto a 85%. As pílulas de palavra-chave ficam sem contorno. |
| `shadow` | Preset `"default"` (a sombra do template), `"soft"`, `"strong"` (a sombra aprovada na Cygana v002 para texto branco sobre site) ou `"none"`; ou `{"x", "y": -40 a 40 px, "blur": 0 a 60 px, "color": "#RRGGBB[AA]"}`. |
| `box` | `"none"` ou `{"color": "#RRGGBB", "opacity": maior que 0 até 1, "padding": 0 a 40 px, "radius": 0 a 40 px}`, todos opcionais (padrão preto, 0,55, 8 px, 12 px): caixa escura translúcida atrás de **cada palavra**, para legenda sobre parede clara ou site quando o contorno não bastou (é a sugestão final do `capcontrast.py`). As pílulas de palavra-chave mantêm o próprio fundo. `"none"` em `takes[].caption` desliga a caixa do `captions.style` no trecho. Sem o campo, o render sai byte a byte igual. |

Campo desconhecido, `null` ou valor fora da faixa é erro no carregamento e no app. O estágio `overlay` grava o estilo de cada grupo de legenda em `overlay/captions.js` (`s`); `timing.js` e o `captions.js` da etapa `words` não mudam, então `--stages overlay` basta para aplicar. O `engine.js` aplica os campos inline com prioridade `important`, então eles vencem uma regra `!important` do `scene.css`. O `fitSafe` e a medida da prévia (`renderer/capfit.js`, `rects.json`) já usam a posição e o tamanho pedidos.

```json
"captions": {"maxWords": 3, "style": {"y": 900, "size": 46, "outline": {"width": 1.5}, "shadow": "strong"}},
"takes": [{"id": "caveira", "start": 12.4, "end": 14.4, "text": "...", "caption": {"y": 1205}}]
```

A prévia confere em seguida se a legenda cai sobre o rosto ou o pescoço (veja o passo da prévia no [SKILL.md](../SKILL.md)).

### Legenda × rosto conferida

O `capface.py` estima rosto e pescoço pela cor da pele e pode errar: na Shiva Switch parte 2 (09/12), tomou as mãos pelo rosto e acusou «sobre o rosto» em todo o R1, com a legenda no peito. Depois de olhar os quadros do trecho e confirmar que a legenda está livre, registre quem conferiu e quando:

```json
{"id": "R1", "...": "...", "caption": {"y": 1180, "faceChecked": {"by": "Leon", "at": "2026-12-09", "note": "mãos no peito"}}}
```

| Campo | Valor |
|---|---|
| `by` | Obrigatório. Quem olhou os quadros (1 a 80 caracteres). |
| `at` | Obrigatório. Data da conferência, `AAAA-MM-DD`. |
| `note` | Opcional. O que foi visto (até 300 caracteres). |

- Só em `takes[].caption`, v1 e v2. Em `captions.style` é erro: calaria trechos que ninguém olhou. `true` sozinho também é erro, porque a revisão precisa dizer quem conferiu.
- Não é estilo: o overlay sai igual, sem render novo. Um `caption` só com `faceChecked` não muda a posição da legenda.
- É o que libera o trecho no `review.py --strict-caption-face`, que sai com erro quando a legenda cobre cabeça ou pescoço num trecho sem `faceChecked`.
- A prévia e o `review.py` continuam medindo o trecho, mas o aviso sai da lista de avisos. O `captionFace` do `preview.json` e do `review.json` guarda `faceChecked` no trecho e a linha em `confirmed`. O resumo do `review.py --summary` mostra `conferido: legenda × rosto: R1 conferido por Leon em 2026-12-09 (...)` e, se a estimativa ainda acusa algo, o que ela acusa. Assim, uma legenda movida depois da conferência continua visível.
- Ao mudar o enquadramento ou a posição da legenda do trecho, confira de novo e atualize `at`.

### Trecho sem legenda

Quando a fala já está escrita na tela (a mensagem lida de um balão do painel, um texto de site lido em voz alta), a legenda repete o texto e disputa o olhar. Na IRISAC de 09/12, ela foi escondida à mão no `timeline.js`. Agora é campo do trecho:

```json
{"id": "R1", "...": "...", "text": "Oi, quanto fica|um combo de 22?", "caption": {"hide": true}}
```

- Só em `takes[].caption`, v1 e v2, e só em trecho com fala. `true` ou `false` (`false` é o mesmo que não ter o campo). Com `true`, qualquer outro campo de `caption` (`y`, `faceChecked`...) é erro: não há legenda para posicionar nem conferir. Em `captions.style` também é erro.
- O estágio `overlay` tira os grupos do trecho de `overlay/captions.js`; o `captions.js` da etapa `words` e o `timing.js` não mudam, então `--stages overlay` basta. As palavras continuam valendo para âncoras (`R1:combo`).
- O trecho não conta para áreas seguras nem para legenda × rosto: não há legenda a medir.
- O `text` continua sendo a fala aprovada: o `review.py` ainda compara a voz com ele, e a similaridade abaixo de 0,8 continua sendo problema. As divergências de palavra (`caption` e `elision`) não vão para a fila de escuta, porque não há legenda a corrigir; o trecho sai com `captionHidden: true` em `review.json`. O paper edit anota `legenda escondida (caption.hide)`.

## Tarja e desfoque (`redact`)

`takes[].redact` esconde partes da placa do trecho: tela de terceiros, marca em destaque, dado de cliente num painel, placa de carro. É aplicado na placa, antes do overlay, então card, legenda e tela final ficam por cima. Vale na v1 e na v2, em trecho comum, com `picture`, congelado (`freeze`) e com rampa (`speed`). Esconder é o recurso para manter um trecho que, sem ele, teria de sair inteiro.

```json
"redact": [
  {"mode": "blur", "keys": [{"at": 0.0, "box": [180, 760, 520, 380]}, {"at": 1.2, "box": [240, 820, 460, 330]}]},
  {"mode": "fill", "color": "#0A0A0A", "keys": [{"at": 0.0, "box": [60, 1650, 300, 90]}]}
]
```

| Campo | Valor |
|---|---|
| `mode` | `"blur"`: desfoque forte (três passadas de caixa de raio 40 px, para não dar para ler texto nem ícones de uma tela). `"fill"`: tarja sólida. |
| `color` | Só com `fill`, `"#RRGGBB"`. Padrão: o `bg` do kit da marca (com o `colors.bg` do edit, se houver), ou preto. |
| `keys` | De 1 a 120 chaves `{"at": s, "box": [x, y, w, h]}`. `box` é em pixels do quadro de **saída** 1080×1920, depois de `frame`, `zoom` e corte: meça na prévia ou numa prancha da `base.mp4`, não no bruto. `at` é em segundos da saída contados do início do trecho (0 = primeiro quadro do trecho), sempre crescente. Entre duas chaves, a caixa anda e muda de tamanho em linha reta; antes da primeira e depois da última, fica parada nelas (o pré-roll do `intro.videoLead` usa a primeira). Uma chave só é uma caixa fixa. |

Caixa fora do quadro, largura ou altura zero, chaves fora de ordem ou repetidas, `at` depois do fim do trecho, `color` em `blur` e modo desconhecido são erros no carregamento e no app, nunca ajustados. Para acompanhar uma tela na mão, ponha uma chave a cada mudança de direção (de 0,3 a 0,5 s costuma bastar) e confira na prévia, que desenha as caixas de cada quadro (verde-limão para `blur`, branco para `fill`) e lista em `preview.json` (`redact`). Mudar uma caixa recodifica só a placa daquele trecho (a chave do cache inclui o filtro) e, com `--blocks`, só o bloco dele.

## React de site: `renderer/site.cjs` e `scripts/plate.py`

Para mostrar um site em tela cheia (o react da Cygana de 07/12), a Skill grava a versão de celular quadro a quadro e mede a página para o overlay. As ferramentas vieram de `tools/` do lote, sem caminhos fixos: rode da raiz do repositório, com o mesmo Chrome ou Edge do renderizador.

- **Mapa da página parada:** `node skills/clipforge-vertical-ad/renderer/site.cjs map <url> [--text-rects] [--select ".cta"] [--find "Fale conosco"] [--out map.json]`.
  - **Página parada.** A medida liga `prefers-reduced-motion` e corta animações e transições no estado final (`animation-duration:0s` e `transition:none`, que mantêm o fim de uma entrada com `fill-mode: forwards`, ao contrário de `animation:none`). Antes de medir, a página é rolada inteira, para disparar as revelações ao rolar e as imagens preguiçosas. Cada bloco é medido na tela, onde aparece: na LE METHOD, os blocos fora da tela esperavam 28 px abaixo do lugar. `--live` mede sem parar nada, como o antigo `mobile_map.cjs`.
  - **Saída.** A saída traz `heads` (y de h1–h4 e do rodapé) e `targets` (caixa de cada `--select`/`--find`). Traz também `header.height` e `header.bottom`, a altura do cabeçalho `position: fixed/sticky` preso no topo e da barra presa embaixo, avisada no terminal (`cabeçalho fixo: 80 px CSS (240 px na saída)`), e `fixed` (todos os elementos presos). Com `--text-rects`, inclui `text`, as caixas de cada linha de texto e ícone com 3 px de margem e 14 px nos elementos com animação infinita, e `textFixed`, as caixas dos elementos presos à tela.
  - **Unidades.** Tudo em px CSS da página (viewport 360×640; na saída, ×3). Os elementos presos à tela vêm em px da tela.
- **Rolagem:** `node skills/clipforge-vertical-ad/renderer/site.cjs scroll <spec.json> [<spec.json>...] [--force]` grava `out` (1080×1920, H.264, sem áudio) e, ao lado, `<out sem .mp4>.scroll.json`. O formato da spec está no cabeçalho do `site.cjs`:

  ```json
  {"url": "file:///C:/.../index.html", "out": "0247.mp4", "duration": 7.7, "fps": 30,
   "scroll": [{"t": 0, "y": 0}, {"t": 1.5, "y": "#depoimentos"}, {"t": 4, "text": "Fale conosco"}, {"t": 5, "y": "bottom"}],
   "targets": [{"name": "cta", "selector": ".btn-cta"}, {"name": "preco", "text": "R$ 49"}],
   "padBottom": 0, "settle": 800, "waitImages": false, "still": false, "overwrite": false}
  ```

  - **Chaves de rolagem.** `y` aceita px CSS, `"top"`, `"bottom"` ou um seletor CSS; `{"text": ...}` procura o elemento mais interno com o texto. O topo do elemento fica `offset` px (padrão 70) abaixo do topo da tela. `keys`, o nome antigo, continua aceito.
  - **Opções da frente B.** `padBottom` dá espaço depois do rodapé, na cor dele; `settle` é a espera depois da passada (ms); `waitImages` espera as imagens, inclusive as preguiçosas. `still: true` grava também o vídeo com a página parada. Sem ele, as animações infinitas (neon, emojis) andam no tempo de cada quadro, como antes.
  - **Saída e regras.** `out` relativo parte da pasta da spec, e o campo desconhecido é erro. Várias specs rodam em sequência.
- **`<id>.scroll.json`** (`clipforge.site-scroll` v1) é a fonte de verdade da rolagem. Traz:
  - `scroll`, o `scrollY` real de cada quadro;
  - `keys`, as chaves resolvidas em px;
  - `header`, `fixed`, `heads`, `targets`, `text` e `textFixed`, medidos no estado do quadro 0, com as entradas terminadas e as transições no fim, isto é, o que o vídeo mostra;
  - `specHash` e `files`, o hash de cada arquivo local que a página carregou.

  O overlay lê esse arquivo por `overlay.data` (veja abaixo). Não copie chaves de rolagem nem curvas para o `timeline.js`.
- **Só o que mudou.** Uma spec cujo vídeo e `scroll.json` já existem, com o mesmo `specHash` e os mesmos arquivos locais, é pulada (`inalterada: ...`; no fim, `rolagens: 1 gravada(s), 6 inalterada(s)`). Mudou a spec ou o HTML do mock, a rolagem é refeita, desde que haja `"overwrite": true`; sem ele, a recusa sai com código 2. `--force` refaz todas. Recursos remotos (site `https://`) não entram na conferência: quando o site muda, use `--force`. `site.cjs hash <spec>` mostra o hash.
- **Gravação atômica e espera.** O vídeo é gravado em `<out>.part` e renomeado no fim. O `scroll.json`, gravado depois do vídeo, é o marcador de pronto. Uma `.part` recente de outro processo faz a gravação ser recusada (código 2); uma com mais de 2 min é sobra de execução morta e é apagada. `site.cjs wait <arquivo> [--timeout 600]` espera o arquivo existir sem `.part` ao lado (código 3 no fim do prazo).
- **Placa:** `scripts/plate.py --matte <pasta do recorte> --site <rolagem.mp4> --out <placa.mov> [--scale 0.52 --x -30 --y 922 --feather 220 --alpha-lo 120 --alpha-hi 235] [--wait 600] [--overwrite]`.
  - **Composição.** Monta o site em tela cheia com a pessoa recortada no canto e o áudio do bruto no intervalo do recorte. A pasta do recorte tem `fgr.mp4`, `pha.mp4` e `matte.json` (`source`, `start`, `end`, `frames`). Os padrões são o layout aprovado na Cygana.
  - **Gravação.** Grava em `<placa>.mov.part` e renomeia no fim; em seguida grava `<placa>.json`, que registra o `siteScroll` quando a rolagem tem `scroll.json`. `--wait S` espera até S segundos o site e o recorte ficarem prontos.
  - **Entrada no edit.** A placa entra no edit como fonte com `"tonemap": "off"`.

### Fonte site (`sources.<id>.kind: "site"`)

Em vez de gravar a rolagem à mão e apontar `file` para o vídeo, declare a página como fonte. O build grava o vídeo com o `site.cjs` antes das etapas `overlay` e `base`:

```json
"sources": {
  "IMG_0240": {"file": "../brutos/IMG_0240.MOV"},
  "SITE": {"kind": "site", "url": "https://exemplo.com.br/", "viewport": "mobile",
         "scroll": [{"t": 0, "y": 0}, {"t": 2.5, "y": "#planos"}, {"t": 5, "text": "Fale conosco", "offset": 90}],
         "targets": [{"name": "cta", "selector": ".btn-whats"}]}
},
"takes": [{"id": "R3", "source": "IMG_0240", "start": 12.4, "end": 16.0, "picture": {"source": "SITE", "start": 0}}]
```

- **Campos.** Os mesmos da spec do `site.cjs`: `url` (`http(s)://`, `file://` ou caminho de um `.html` relativo ao `edit.json`), `viewport` (`mobile`, o padrão), `scroll` (1 a 50 chaves `{t, y}` ou `{t, text, offset?}`, com `t` crescente), `targets` (até 50) e `still` (opcional). Campo desconhecido, `file` e `tonemap` são erros numa fonte `site`.
- **Uso.** O site não tem som nem fala, então o trecho fica na fonte de quem fala e mostra o site com `takes[].picture` ou numa camada (`takes[].layers[].source`). Um trecho com `source` num site é erro. A página do overlay (`pageAt`) segue só o site mostrado por `picture`. O vídeo é SDR, com `tonemap` `off` e sai em 1080x1920.
- **Cache.** O vídeo fica no cache de mídia (`<cache>/site/<hash>.mp4`), com o nome pelo hash da spec. A duração cobre o último quadro que os trechos mostram (+0,5 s) e a última chave (+1 s). O `site.cjs` não grava de novo uma rolagem com a mesma spec, a mesma duração e os mesmos arquivos locais. Outro build gravando o mesmo site é aguardado.
- **Overlay.** O `scroll.json` vira a página da fonte no overlay, sem entrada em `overlay.data` (`Scenes.page`, `pageAt` e `Scenes.avoid` com o id da fonte).
- **Revisão.** O site é tela: seus trechos ficam fora da mediana e dos alertas de cor (`color.screenTakes` no `review.json`, linha «tela» no resumo) e entram na conferência de overlay sobre texto do site.

### Overlay preso à página (`overlay.data`, `Scenes.page` e `pageAt`)

O contorno, o selo e a etiqueta que acompanham o site leem a rolagem do `scroll.json` em vez de copiar chaves para o `timeline.js` (frente A: o contorno escorregava sempre que uma spec mudava). Declare o arquivo com o **id da fonte** que mostra o site, seja a placa ou a fonte `site`:

```json
"sources": {"P0247": {"file": "../plates/A/0247.mov", "tonemap": "off"}, "IMG_0240": {"file": "..."}},
"overlay": {"timeline": "timeline.js", "data": {"P0247": "../site/A/0247.scroll.json"}}
```

- **Trechos com página.** Todo trecho cuja imagem vem dessa fonte, a própria ou por `takes[].picture`, passa a ter página. O `data.js` leva também `window.DATA_TAKES`, com o `frame` e o `zoom` efetivos de cada um.
- **Conversão.** `template/scenes/page.js` converte px da página (CSS, viewport 360) em px da saída no quadro em que o trecho está. O quadro da página vem de `srcTime(t)`, inclusive com `picture.start`, rampa e congelado; a conversão aplica o `frame` (`scale`, `cropX`, `cropY`) e o `zoom` do trecho.
- **Funções.** Todas são puras de `t`. Sem `t`, valem para o quadro em renderização.

| Função | Devolve |
|---|---|
| `pageAt(take, x, y[, t])` (= `Scenes.page.at`) | `{x, y, s, on, sy}`: o ponto (x, y) da página na saída; `s` = px da saída por px da página (3 numa placa sem zoom), `on` = o trecho está na tela em `t`, `sy` = o `scrollY`. Com `{pinned: true}` no 5º argumento, o ponto não rola, como num cabeçalho fixo. Fora do trecho, usa o primeiro ou o último quadro dele. |
| `Scenes.page.box(take, alvo, t)` | `{x, y, w, h, on}` de um alvo da spec (`targets[].name`) ou de uma caixa `[x, y, w, h]` da página. |
| `Scenes.page.text(take, t)` | Caixas `[x0, y0, x1, y1]` na saída do texto e dos ícones do site visíveis no quadro. |
| `Scenes.page.header(take)` | y da saída logo abaixo do cabeçalho fixo da página (0 sem cabeçalho): selos e etiquetas ficam abaixo dele (LE METHOD, 80 px CSS). |
| `Scenes.page.scrollY(take, t)`, `Scenes.page.data(take)` | O `scrollY` do quadro e o `scroll.json` inteiro. |

```js
// contorno no CTA que acompanha a rolagem, desenhado na palavra-chave
const b = Scenes.page.box('cta', 'cta', t);
ring.style.left = (b.x - 14) + 'px'; ring.style.top = (b.y - 14) + 'px';
S(ring, b.on && t >= word('cta', 'atenção') ? 1 : 0);
```

Trecho sem página lança erro com a linha de `overlay.data` que falta. Mudou a spec da rolagem: refaça a rolagem (`site.cjs scroll`), o `scroll.json` muda junto e o `--stages overlay,frames,compose` leva a mudança para o overlay, sem tocar no `timeline.js`.

## Camadas (`layers`)

`takes[].layers` compõe outra fonte sobre a imagem do trecho, dentro da placa. Substitui a «placa» feita à mão do react da Cygana (07/12: site + recorte com `alphamerge` + áudio do iPhone num MOV usado como fonte). O áudio, as palavras e a legenda continuam do trecho. A camada entra depois do enquadramento (`frame`) e antes da cor e do zoom do trecho: o `grade`, a vinheta incluída, e o punch-in valem para o quadro composto, como valiam para a placa aprovada.

```json
{"id": "R3", "source": "IMG_0249", "start": 0.6, "end": 12.5, "text": "...",
 "picture": {"source": "site0249", "start": 0.0},
 "layers": [{"source": "IMG_0249", "matte": "auto", "scale": 0.52, "x": -30, "y": 922,
             "feather": {"right": 220}, "alpha": [120, 235]}]}
```

| Campo | Valor |
|---|---|
| `source` | Obrigatório. Id de `sources`. A fonte é normalizada como as outras (fps, largura 1080, tonemap da fonte). Uma fonte `site` também serve: o build grava a rolagem cobrindo o intervalo da camada e compõe o vídeo do cache. |
| `start` | Segundos do arquivo da camada no primeiro quadro do trecho. Padrão: o `start` do trecho quando a camada vem da fonte do próprio trecho (mesmo arquivo do áudio, em sincronia). Para outra fonte é obrigatório; o deslocamento sai do `sync.py`. |
| `matte` | `"auto"`: o build recorta a camada com o `matte.py` (RVM) no intervalo exato dela, com cache compartilhado e aquecimento que não atravessa os cortes de pausa. Ou a pasta de um `matte.py --out` (relativa ao `edit.json`), que precisa cobrir o intervalo da camada e vir da mesma fonte. Sem o campo, a camada é retangular (imagem sobre imagem). |
| `warmup` | Só com `"auto"`. Segundos de aquecimento do RVM antes do trecho (padrão 1, de 0 a 5). |
| `scale` | Escala sobre o quadro normalizado de 1080 px de largura (padrão 1; até 4). A Sabrina do react: 0,52. |
| `x`, `y` | Canto superior esquerdo da camada em pixels inteiros do quadro de saída (padrão 0). Pode sair do quadro (x −30), desde que parte da camada fique dentro. |
| `feather` | Esmaecimento das bordas em pixels do quadro da camada, antes da escala, em curva suave. Um número esmaece as bordas que caem dentro do quadro de saída; um objeto `{left, right, top, bottom}` escolhe as bordas. Resolve a mão que sai do quadro do iPhone e acabaria em linha reta (220 px no react). |
| `alpha` | Só com `matte`. `[lo, hi]`: níveis da máscara, alfa até `lo` some e a partir de `hi` fica opaco. Tira o encosto da cadeira semitransparente e o halo (120, 235 no react). |

Valores desconhecidos, `null`, fora da faixa, `warmup` sem `"auto"`, `alpha` sem `matte` e camada com `picture.speed` (rampa) são erro no carregamento e no app. Com `picture.freeze`, a imagem do trecho congela e a camada continua andando. O `redact` vale para o quadro composto, então cobre também a camada. O primeiro trecho leva a camada no pré-roll do `intro.videoLead`; antes do início do arquivo, o primeiro quadro da camada fica parado. Mudar uma camada recodifica só a placa daquele trecho (e, com `--blocks`, só o bloco dele); o recorte automático é chaveado pelo conteúdo do bruto, pelo intervalo, pelo aquecimento e pelo modelo, então mover ou escalar a camada não recorta de novo. O recorte custa ~0,5 s por quadro na CPU: confira o layout com o `layout_test.py` antes do build inteiro. A conferência de legenda × rosto (`capface.py`, na prévia e no review) usa o alfa das camadas com `matte` como silhueta da pessoa, já com escala, posição e punch-in: a pele fica restrita a ela e o topo da cabeça vem do recorte. Lê só a pasta indicada ou o recorte que o build já deixou no cache; sem recorte pronto, segue pela pele, como antes, e nunca roda o RVM.

## Fonte scene3d (`sources.<id>.kind: "scene3d"`)

Uma sala do Cenário 3D (`scene3d/`, Skill [`clipforge-scene3d`](../../clipforge-scene3d/SKILL.md)) entra como fonte. O build chama `python -m scene3d.render` com o intervalo dos trechos que mostram a sala, antes da primeira etapa de render da execução (`base`, `frames` ou `compose`, na ordem do `--stages`, e antes do render do `--range`), e usa o MP4 que sai dele:

```json
"sources": {
  "CAM": {"file": "brutos/leon-r1.mov"},
  "SALA": {"kind": "scene3d", "document": "cena/scene.json", "profile": "N6"}
},
"takes": [{"id": "R1", "source": "CAM", "start": 1.0, "end": 12.7, "text": "...",
           "frame": {"scale": 1.0, "cropX": 0, "cropY": 0},
           "picture": {"source": "SALA", "start": 0.0},
           "layers": [{"source": "CAM", "matte": "auto"}]}]
```

- **Campos.** Só `kind`, `document` e `profile`. `document` é o caminho de um `clipforge.scene3d-document` (`.json`) relativo ao `edit.json`. `profile` é um dos perfis de intervalo que dão a sala inteira em vídeo: `N2` (animatic), `N6` (rascunho em 540×960, que a normalização da fonte leva a 1080 de largura) ou `N7` (entrega em 1080×1920, que só roda com a aprovação da peça pelo usuário, `scene3d/approval`). Campo desconhecido, `file`, `tonemap`, outro perfil (o N5 é um trecho de até 60 quadros) e `null` são erros, no Core e na Skill. O vídeo é SDR BT.709, com `tonemap` `off`.
- **Uso.** A sala não tem som nem fala: o trecho fica na fonte de quem fala e mostra a sala por `takes[].picture` (erro `scene3d_take_source` no Core). A pessoa entra como `takes[].layers` com `matte`, como na F2. Um trecho que a cena cobre (`timing.takes` do documento) mostra o próprio lugar na cena, em tempo real: `picture.start` é o início dele na cena (o primeiro trecho coberto começa em 0), com no máximo 1 quadro de diferença, e `freeze` e `speed` ali são recusados, porque os eventos da sala seguem as palavras do trecho. Um trecho fora da cena pode mostrar qualquer parte dela. `python -m scene3d.author attach` escreve a fonte, o `picture` e o `frame` cheio (`scale` 1, sem corte).
- **Tempo.** A cena é sempre medida por **este** edit (`--edit`) e pelo `words.json` da versão principal, que vêm da transcrição: a autoridade de tempo. O build valida o documento contra o edit (o validador puro do Cenário 3D) e para com os códigos dele se não bater. O vídeo da fonte começa no quadro 0 da cena e vai até o último quadro que os trechos da versão principal **ou de qualquer gancho** mostram, seja qual for o `--hook`: é um arquivo só para todas as versões.
- **Cache.** O Cenário 3D guarda um pedaço por take (hash do take, perfil e versões): pedir o render de novo a cada build é barato quando nada mudou, e mudar uma sala refaz só o take dela. O vídeo da fonte fica em `<cache de mídia>/scene3d/<hash>.mp4`, nomeado pelo documento, pelo edit e pelo perfil, e só é trocado quando o SHA-256 do render muda (assim a placa e o recibo da `base` ficam iguais). Ao lado ficam `<hash>.render.json` (o manifesto do render) e a pasta do render.
- **Ganchos.** Um gancho troca os trechos de abertura mantendo os ids. Um trecho que a cena cobre segue as palavras do trecho de mesmo id da versão principal; se o gancho mostra a sala nesse trecho, ele precisa cortar o mesmo bruto nos mesmos segundos (`source`, `start` e `end`), senão o build para com erro: a sala mostraria os eventos nas palavras da principal, não nas que se ouvem no gancho. Um gancho pode cortar outros segundos nesse trecho se mostrar outra fonte, e um trecho que a cena não cobre pode mostrar qualquer parte dela.
- **Recorte e sombra.** Um `matte: "auto"` de um trecho coberto é recortado antes do render da sala, porque a sala projeta a sombra da pessoa a partir desse alfa: sem isso, o primeiro build sairia sem a sombra e o segundo com ela.
- **Fila.** O render da sala entra na fila da máquina com os tipos do Blender (`blender-preview` no N2 e no N6, `blender-cycles` no N7). O build pede a sala uma vez por execução, antes da primeira etapa de render, quando ainda não segura vaga nem assento da fila: assim a vez do Blender nunca espera atrás do próprio build. Os ganchos usam o mesmo vídeo. Sem `base` no `--stages` (só `frames` e `compose`, por exemplo), a sala é pedida do mesmo jeito antes da primeira etapa de render: as ferramentas depois do build (`color_preview.py`, `layout_test.py`) leem o vídeo da fonte. Só `words`, `overlay` e `audio` não pedem a sala. Ao cancelar o build com Ctrl+C, ele espera até 30 s o render da sala apagar os parciais e soltar a vez antes de encerrá-lo à força.
- **Saída do processo.** Não é confiável: o manifesto precisa nomear o perfil e o intervalo pedidos, o SHA-256 precisa bater com o arquivo e o ffprobe precisa contar os quadros. Código 2 do render é entrada inválida, 1 é falha de render e 130 é cancelamento (os parciais já foram apagados).
- **Plano.** `build.py --plan` mostra a sala como «confere no build» quando o vídeo existe (só o render do Cenário 3D sabe se o cache dele ainda vale) e faz a `base` depender dela quando falta.
- **Revisão.** Os trechos que mostram a sala ficam fora da mediana de cor, como tela: a luz da sala é uma escolha de visual, e a exposição dela é conferida pelas checagens do próprio Cenário 3D.

## Âncoras de tempo

As âncoras valem em `at`, `until`, `dropOn`, `problemUntil` e nos `glitch` do `edit.json`. No `timeline.js`, use os equivalentes `take()`, `word()` e `wordAt()`.

- `4.2`: segundo absoluto da saída.
- `R1`: início do trecho R1 na saída. `end`: início da tela final. `total`: fim do vídeo.
- `R1:recado`: início da palavra (sem pontuação nem maiúsculas, **com acento**: `R9:máquina`, não `R9:maquina`; o erro sugere a grafia certa). `R1:o#2`: segunda ocorrência.
- `R2@2`: terceira palavra do trecho (índice a partir de 0).
- Sufixo `+0.1` / `-0.3` desloca a âncora.

## Arquivos gerados na pasta de trabalho

- `words.json`, `timing.js` (`window.TIMING`: trechos, palavras e janelas de glitch) e `captions.js` (`window.CAPS`).
- `overlay/`: a pasta `template/` inteira (com subpastas), kit de marca, `brand.css`, `timeline.js` e, se houver, `scene.html`/`scene.css`.
- `base.mp4`, `voice.wav`, `music.wav`, `sfx.wav` e `mix.wav`.
- `ov/o_NNNN.png`: quadros da UI com alfa. Se a sequência misturar PNGs `rgb24` (quadros opacos) e `rgba`, o `compose` monta `ov_rgba/` só com RGBA e compõe a partir dela; `ov/` não é alterada.
- `stems/video.mp4`: o vídeo final sem áudio (x264, BT.709). O MP4 entregue é remux dele com `mix.wav` (AAC 256k, 48 kHz), sem recodificar quadros.
- `stems/stems.json`: manifesto `clipforge.vertical-ad-stems` v1 (`video`, `voice`, `sfx`, `fps`, `frames`, `total`, `mix`, `output`, `createdAt`), com caminhos relativos à pasta de trabalho e `output` absoluto. Depois de um `music.py apply`, `output` é a remixagem e o manifesto ganha `music`, `mixAudio`, `apply`, `trackId` e `remixedAt` ([Trocar a trilha depois](#trocar-a-trilha-depois-musicpy-apply)); sem `music`, a trilha de `output` é `music.wav`. Um build novo reescreve o manifesto inteiro.
- `rects.json` (`clipforge.vertical-ad-rects` v1): caixa visível de cada elemento da interface por quadro (nome, papel, x0/y0/x1/y1, texto), medida pelo `renderer/probe.js` no estágio `frames`. Base das áreas seguras e do ritmo no `review.py`; sem ele (ou se o overlay mudou depois), o `review.py` roda um `frames.js --probe-only` em segundos.
- `frames-sigs.json` (`clipforge.vertical-ad-frame-sigs` v1): assinatura do que cada quadro pinta, para os ganchos (e a versão principal com `--blocks`) reaproveitarem quadros. Guarda também `assets` (CSS, fontes e imagens do overlay), `code` (código da página, sem `timing.js`, `captions.js`, `hook.js` e `timeline.js`) e `browser`; sem `code` e `browser` iguais, nada é reaproveitado.
- `cache/`: cache por pasta dos builds anteriores ao cache compartilhado (`words-<chave>.json`, `pcm-<chave>.wav`, `plate-<chave>.mp4`). Só é lido: uma entrada encontrada ali é promovida ao compartilhado. As entradas novas vão para `artifacts/vertical-ad/_cache/` (`--cache-dir` ou `CLIPFORGE_VA_CACHE_DIR`), comum a todas as pastas de trabalho e chaveado pelo conteúdo do bruto.
- `.build-cache/`: recibos das etapas e `reuse.json`, o relatório de reaproveitamento (por seção `words`, `audio`, `plates` e `rangePlates`: tomada, tipo, `shared`/`legacy`/`processed` e motivo). `times.json` guarda quanto levou a última reconstrução de `base`, `audio`, `frames` e `compose` (segundos, quadros, `blocks`). `plan.json` é a saída do `build.py --plan` (`version` 1): por versão (`main` e ganchos), cada etapa pedida com `action` (`run` para `words` e `overlay`, que não têm recibo; `reuse`, `redo` ou `depends`), `why` ou `dependsOn`, e os detalhes: `words.takes` e `words.whisper`, `base.plates` e `base.blocks`, `audio.pcm`, `frames.frames` e `frames.reuseFrom`, `compose.blocks`, `compose.output` e `compose.error`; `sites.sites` (`source`, `status` `reuse` ou `record`, `why`, `file`) quando há fonte `site`; mais `estimate` (segundos pela última reconstrução, `ifDepends`, `noBasis`, `whisperTakes`). Os status são `shared`, `legacy`, `planned` (feito antes no mesmo build, por outra versão), `whisper`, `encode`, `extract`, `reuse` e `depends`.
- `hooks/<id>/`: pasta de trabalho de cada gancho (mesma estrutura).
- `preview/range-<a>-<b>.mp4`: prévia de um trecho da saída (`build.py --range A:B`, segundos ou âncoras), com placas, interface, legendas e áudio mixado. Uma prévia do mesmo intervalo é substituída; a pasta temporária `preview/.range-*.tmp` é apagada no fim.
- `review/`: pranchas, `review.json` (com `safeZones`, `rhythm`, `style`, `color` e `audio`), `review.log` (com `--summary`) e `rects.json` do probe de todos os quadros (o mesmo para `preview.py` e `review.py`; `safeZones.captionFit` traz as quebras sugeridas).

## Trocar a trilha depois (`music.py apply`)

- `music.py scan [--dir Clips/_trilhas]` cria ou atualiza `catalogo.json` (`clipforge.track-catalog` v1): `id` (nome do arquivo sem extensão), `file`, `title`/`author`/`sourceUrl` lidos da nota `<id> - licença.txt`, `licenseNote` (`null` sem nota), `contentIdFree`, `duration`, `bpm`, `dropAt` e `measuredAt`. O scan só atualiza medições e preenche metadados vazios; nunca apaga entradas, faixas ou notas.
- Campos aditivos do catálogo (continua v1): `origin` (`generated` quando a linha `Origem:` da nota diz "gerada por código"/musicgen, `licensed` para outra nota, `null` sem nota), `platforms` (lista da linha `Plataformas:`, `null` sem ela), `approved` (`false` com `Aprovação: pendente`, `true` com outro texto, `null` sem a linha; o scan nunca desfaz uma aprovação) `outroAt` (só nas geradas: início da cadência final) e `derivedFrom` (só no reajuste `musicgen.py --from-track`: id da faixa de origem, da linha `Derivada de:` da nota; a aprovação herdada vem como `Aprovação: herdada de <id>, mesmos parâmetros, só a duração mudou`, que conta como aprovada). Nas faixas de `musicgen.py`, `bpm`, `dropAt` e `outroAt` são os valores exatos da nota (`BPM:`, `Virada:`, `Final:`).
- `dropOn` (aditivo): a âncora do vídeo em que a virada da faixa foi encaixada, da linha `Âncora da virada: <âncora>` da nota. O `musicgen.py` grava a linha com `--edit` (a âncora usada: `--drop-on`, `music.dropOn` do edit, a da original no reajuste ou o último trecho) ou com `--drop-on`; o `--from-track` herda a âncora da original. O `music.py apply` a usa quando nem `--drop-on` nem o edit dizem onde cai a virada.
- `measureCheck` (aditivo, reescrito a cada scan): `{"bpm", "drop", "lowConfidence", "reasons", "measured": {"bpm", "dropAt"}, "text"}`. Vereditos possíveis: `concorda`, `dobra` e `metade` (só no BPM de faixa gerada: a medição pegou o dobro ou a metade do gerador), `não aplicável` (virada fora da janela de 4 s no início e 6 s no fim, ou sem ataque claro: subida menor que 3 dB ou só 1 dB acima de outra), `não verificado` (faixa curta: menos de 32 tempos depois da virada; a ACF longa usa 32 tempos com 64 ou mais depois da virada e 16 com 32 a 63), `ambíguo` e `DIVERGE`. `lowConfidence: true` (texto `BAIXA CONFIANÇA, decida pela escuta`) só sai quando a medição não decide: confirme a virada e o BPM ouvindo. Nas faixas geradas, `measured` é só a conferência; `bpm` e `dropAt` continuam os do gerador. Sem medição possível (faixa gerada curta demais), `measured` é `null`.
- Faixa gerada num edit: `music.file` = id do catálogo (ou o WAV em `Clips/_trilhas`); `bpm`/`dropAt`/`outroAt` vêm do catálogo. Gerada com `--edit` (duração = total do vídeo, virada na âncora), ela cobre o vídeo inteiro e termina na cadência, sem fade. Gerada genérica (ex.: 30 s) num vídeo mais curto: `"ending": "outro"` ([Final da trilha](#final-da-trilha)).
- `music.py apply EDIT --work DIR --track <id|arquivo> [--drop-on ÂNCORA] [--drop-at SEG] --output OUT.mp4 [--json] [--dir PASTA]`:
  - `dropOn` padrão: `music.dropOn` do edit, senão a âncora da faixa (`dropOn` do catálogo ou a linha `Âncora da virada:` da nota), senão o início do último trecho (CTA). Uma âncora da faixa que não existe neste edit para o `apply` com erro (passe `--drop-on`). O log e o `apply.json` (`dropOnAnchor`, `dropOnFrom`) dizem de onde veio a âncora. `dropAt` padrão: o do catálogo. `ending` do edit só é reaproveitado se a faixa for a mesma.
  - Entradas: com `stems/stems.json`, vídeo, voz e efeitos vêm do manifesto; sem ele, o vídeo vem do `output` do edit (`-map 0:v`) e voz/efeitos de `voice.wav`/`sfx.wav` da pasta de trabalho. Recusa se a duração do vídeo não bater com o edit.
  - Saídas: `music/<trackId>/music.wav`, `mix.wav` e `apply.json` na pasta de trabalho; OUT é remux com `-c:v copy` (pacotes de vídeo conferidos por MD5 antes de publicar o arquivo).
  - Com `stems/stems.json`, depois de publicar OUT o `apply` aponta o manifesto para ele: `output` passa a ser OUT, `mix` os parâmetros desta mixagem, e entram os campos aditivos `music` e `mixAudio` (trilha e mixagem de OUT, relativos à pasta de trabalho), `apply` (o `apply.json`), `trackId` e `remixedAt`. `video`, `voice`, `sfx`, `fps`, `frames`, `total` e `createdAt` não mudam. Assim o `review.py` sem `--video` revisa a remixagem, e não a entrega anterior. Nenhuma entrega é tocada; se o manifesto mudou durante o `apply` (um build no meio), ele fica como está e o log avisa. O `apply.json` registra `stemsUpdated`. Sem `stems.json` (workspaces antigos), nada é criado: revise com `--video`.
  - Recusa OUT existente (exit 2) e faixa sem nota de licença. Imprime `PROGRESS n`; com `--json`, a última linha é `{"output","lufs","truePeak","trackId","dropOn","dropAt"}`. Ctrl+C, SIGTERM e SIGBREAK removem o arquivo parcial (`.<nome>.partial.mp4`); depois de um kill forçado, o próximo `apply` para o mesmo OUT o remove.

## Escrevendo o `timeline.js`

- **Funções puras de `t`:** não use transições CSS, timers ou estado entre quadros. Os quadros são renderizados fora de ordem, por vários processos.
- **Âncoras:** ancore os eventos em palavras (`word('R1','recado')`) e não em segundos fixos.
- **Áreas seguras:** `data-safe="ignore"` tira um elemento decorativo das conferências; `data-safe="decor"` conta para o ritmo mas não para as áreas seguras; `data-safe="ui|cta|endcard|caption"` força o papel.
- **Textos:** vêm de `CONTENT`. As listas (`chatHistory`, `tabs`, `rows`, `toggles`) são montadas por `engine.js`.
- **Helpers de `engine.js`:**
  - `S(el, opacidade, x, y, escala)` posiciona e mostra o elemento;
  - `popWin(t, t0, t1)` faz entrada e saída;
  - `growIn(...)` faz a bolha de chat crescer empurrando o histórico;
  - `dots(t, ids)` anima os pontinhos de "digitando";
  - `P`, `lerp`, `eOut`, `eIO` e `eBack` cuidam de progresso e easing.
