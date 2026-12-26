# `edit.json` — `clipforge.vertical-ad-edit` v1 e v2

Núcleo do contrato: o que um anúncio simples (um bruto, legenda, cenas de interface, trilha) precisa. O resto fica em dois arquivos, lidos só quando a situação pede.

Conteúdo:

- **Neste arquivo (anúncio simples):** [Campos](#campos), [Cor: `grade` como objeto](#cor-grade-como-objeto), [Variante orgânica e loop](#variante-orgânica-e-loop), [Posição e estilo da legenda](#posição-e-estilo-da-legenda) (com [Legenda × rosto conferida](#legenda--rosto-conferida) e [Trecho sem legenda](#trecho-sem-legenda)), [Âncoras de tempo](#âncoras-de-tempo) e [Escrevendo o `timeline.js`](#escrevendo-o-timelinejs).
- **[edit-json-fontes.md](edit-json-fontes.md) (fontes):** [v2: vários brutos e enquadramento por trecho](edit-json-fontes.md#v2-vários-brutos-e-enquadramento-por-trecho), [Imagem de outra fonte (`takes[].picture`)](edit-json-fontes.md#imagem-de-outra-fonte-takespicture), [React de site](edit-json-fontes.md#react-de-site-sitecjs-e-platepy), [Fonte site](edit-json-fontes.md#fonte-site-sourcesidkind-site), [Overlay preso à página](edit-json-fontes.md#overlay-preso-à-página-overlaydata-scenespage-e-pageat), [Camadas (`layers`)](edit-json-fontes.md#camadas-layers) e [Fonte scene3d](edit-json-fontes.md#fonte-scene3d-sourcesidkind-scene3d).
- **[edit-json-extras.md](edit-json-extras.md) (extras):** [Ganchos](edit-json-extras.md#ganchos-hooks), [Final da trilha](edit-json-extras.md#final-da-trilha), [Tarja e desfoque (`redact`)](edit-json-extras.md#tarja-e-desfoque-redact), [Arquivos gerados na pasta de trabalho](edit-json-extras.md#arquivos-gerados-na-pasta-de-trabalho) e [Trocar a trilha depois (`music.py apply`)](edit-json-extras.md#trocar-a-trilha-depois-musicpy-apply).

O exemplo completo (v1) está em `examples/irisac-003/edit.json`; o menor anúncio completo (v2) está em `verticalad/tests/fixtures/ad/`. Para ver um deles montado, gere a gravação e a trilha por código ([build-e-previas.md](build-e-previas.md#exemplo-que-roda-sem-gravação)). Caminhos relativos em `source`/`sources.*.file`, `music.file`, `overlay.*`, `output` e `cover.output` partem da pasta do `edit.json`.

## Campos

A v2 (vários brutos e enquadramento por trecho) está em [edit-json-fontes.md](edit-json-fontes.md#v2-vários-brutos-e-enquadramento-por-trecho). A tabela abaixo vale para as duas versões, salvo onde indicado.

| Campo | Significado |
|---|---|
| `schema`, `version` | Obrigatórios: `"clipforge.vertical-ad-edit"` e `1` ou `2`. O build recusa outros valores. |
| `title`, `brand` | Título livre e nome da pasta em `brands/`. |
| `source` | Só v1. Bruto (MOV/MP4). A rotação é aplicada pelo decoder. Em v2 é proibido: use `sources`. |
| `language`, `hotwords` | Idioma e termos que ajudam o Whisper (marca, termos do roteiro). |
| `fps` | 30. |
| `frame` | `scale` (1.2), `cropX`/`cropY` do recorte 1080×1920 depois da escala, `face` [x, y] no quadro de saída (centro dos zooms). Em v1, `scale` é relativo ao bruto decodificado; em v2, ao quadro normalizado de 1080 px de largura. Opcional em v1 e v2 (campos ausentes usam `adlib.FRAME_DEFAULTS`: scale 1.2, cropX 0, cropY 220, face [648, 690]). Em v2, `adlib.load_edit` recusa chaves desconhecidas em `frame`, `takes[].frame` e `sources.<id>`, e `null` no lugar desses objetos ou de seus campos (não é tipo aceito); em v1 o `frame` global não é validado. |
| `tonemap` | `auto` (detecta HLG/PQ), `on` ou `off`. Em v2 é o padrão das fontes sem `tonemap` próprio. |
| `defaults` | Opcional. `"neutral"`: o que faltar em `grade` vale `neutral`, e em `frame`, escala 1 sem corte. Sem o campo (ou `"historical"`), valem os padrões dos primeiros vídeos, e por isso um `edit.json` antigo não muda. Não preenche mais nada. |
| `review` | Opcional. Os limites dos avisos do `review.py` que o estilo pede: `rhythm` (`{"minGap": s, "maxGap": s}` ou `"off"`), `glitchMax` (número ou `"off"`) e `musicUnderVoiceDb` (6 a 60). Sem o campo: 1,2 s, 4 s, 2 e 18 dB. Só muda o aviso, nunca o vídeo. |
| `grade` | `neutral`, `lotus-dark` (o look da Lotus, que sai quando faltam `grade` e `defaults`: declare um dos dois), `kit:<nome>` (um ponto de partida do kit da marca), ou um objeto com ponto de partida e ajustes ([Cor](#cor-grade-como-objeto)). Ou [o ajuste de cor da Edição](edit-json-extras.md#ajuste-de-cor-da-edição-no-grade). |
| `variant` | Opcional. `ad` (padrão) ou `organic` (tela final curta ou loop; seção [Variante](#variante-orgânica-e-loop)). |
| `destinations` | Opcional. Lista de `reels`, `meta-ads`, `tiktok`, `shorts` (padrão: os quatro). Define as áreas seguras que a prévia desenha e o `review.py` confere ([limites-do-programa.md](limites-do-programa.md#áreas-seguras-por-destino)). Quando o edit **declara** o campo com `meta-ads`, `tiktok` ou `shorts`, o template usa o layout seguro (título em y 305, flash da marca em x 130, tela final compacta; `TIMING.safeLayout`, `END_BTN_Y` = 978). Sem o campo (vídeos aprovados até 02/12/2026), o layout histórico continua igual. Declare-o em todo vídeo novo. |
| `hooks` | Opcional. Aberturas alternativas sobre o mesmo miolo; cada uma vira uma entrega ([Ganchos](edit-json-extras.md#ganchos-hooks)). |
| `intro` | `seconds`: duração da abertura antes do primeiro trecho. `videoLead`: quanto do vídeo do primeiro trecho aparece por baixo da transição da abertura. |
| `takes[]` | `id`, `start`/`end` no bruto (arredondados para quadros), `zoom` (punch-in centrado no `frame.face`, ou seja, no rosto: não aproxima mãos nem objeto; para eles, use o `frame` do trecho, com `scale` e `cropX`/`cropY` em volta do que importa; a prévia avisa quando ele corta a cabeça estimada e sugere a maior escala que a mantém) e `text` verificado. No `text`, `\|` quebra a legenda e `*` marca a palavra-chave. Opcional: `keywords[]`. Ids repetidos são erro. Em v2: `source` e `frame` (abaixo). |
| `takes[].audio` | Opcional. `voice` (padrão: fala do apresentador, transcrita, legendada e nivelada a −20 LUFS), `ambient` (B-roll com o som do próprio bruto no nível original, como uma palma ou um escorregão na parede) ou `mute` (B-roll em silêncio, como uma tela inserida). Trecho sem fala não passa pelo Whisper nem pela revisão de voz e não tem palavras: âncoras usam o início dele (`B1`, `B1+0.4`), nunca `B1:palavra`. `text` e `keywords` nele são erro. Exemplo: `artifacts/vertical-ad/pixel-mesmo-problema/edit.json` (Pixel, 07/12/2026). |
| `takes[].picture` | Opcional, só na v2. `{"source": "<id em sources>", "start": segundos}`: a imagem do trecho sai de outra fonte (contraplano); áudio, palavras e legenda continuam do próprio trecho. Congelado (`freeze`), rampa e velocidade constante (`speed`): [edit-json-fontes.md](edit-json-fontes.md#imagem-de-outra-fonte-takespicture). |
| `endCard.seconds` | Duração da tela final. Em `ad`, diga a duração ou `"endCard": "none"` (sem tela final); não dizer nada é erro. Em `organic`: padrão 2,0 s, qualquer duração acima de 0 até 60 s, ou `"none"`. |
| `captions` | `maxWords` (3; vale só para trecho sem `text`: os grupos marcados com `\|`, e o `text` sem `\|`, que vira um grupo por frase, nunca são divididos, e a prévia e o `review.py` avisam o trecho e o grupo que passam do limite, em `captionGroups`) e `problemUntil` (âncora, como `R1:marca`: as palavras com `*` ditas antes dela saem na pílula da cor `problem` do kit; dali em diante, na `accentDeep`. Serve ao vídeo que abre num problema e vira para a solução; sem o campo, todas saem na `accentDeep`, e com `keyword.color` a cor é uma só). `fitSafe` (opcional, `true`/`false`, padrão `false`): o estágio `overlay` mede cada grupo de legenda na própria página do overlay (`verticalad/renderer/capfit.js`, com a fonte, a pílula e o pulo de cada palavra) e quebra, na fronteira de palavra, o grupo que entra numa área coberta dos `destinations` (por exemplo a coluna de botões do TikTok, x ≥ 780 a partir de y 840). Escolhe a quebra que deixa menos sobra e, depois, as partes mais equilibradas. Só divide grupos: as quebras `\|`, o `maxWords` e a palavra-chave `*` continuam valendo. Grava só `overlay/captions.js` (o `captions.js` da etapa `words` fica como estava). Uma palavra sozinha que não cabe, ou uma legenda numa faixa de cima ou de baixo, é avisada e não muda. Sem o campo, nada muda no render: a prévia e o `review.py` avisam e sugerem a quebra (`R4: «Tá, mas o que que» (+37 px) -> «Tá, mas o\|que que»`). `joinShort` (opcional, `true`/`false`, padrão `false`; **ligue nos vídeos novos** e não mexa nos já aprovados): nos trechos sem `text`, artigo, preposição ou conjunção de uma ou duas letras («e», «de», «no») não fecha um grupo nem fica sozinho; vai para o vizinho, com teto de `maxWords` + 1. Os grupos marcados com `\|` nunca mudam. `dropBackground` (opcional, `true`/`false`, padrão `false`): a etapa `words` tira da legenda gerada (`captions.js`) as palavras de **voz de fundo**, com a mesma medida do `review.py` (palavra ouvida 25 dB ou mais abaixo da mediana das palavras do trecho, no áudio bruto; `verticalad/scripts/montagem/bgvoice.py`) e quando a palavra do `text` coincide com a ouvida e cai no mesmo instante. O `timing.js` continua com todas as palavras (as âncoras não mudam); uma palavra tirada que fechava frase ainda fecha o grupo. Sem o campo, `captions.js` e `timing.js` saem byte a byte iguais. O `review.py` marca a palavra com `droppedFromCaption` e não avisa «voz de fundo na legenda». `style` (opcional, v1 e v2): posição e estilo padrão da legenda em todos os trechos, `{"y", "size", "outline", "shadow", "box"}`, todos opcionais (veja «Posição e estilo da legenda» abaixo). |
| `takes[].caption` | Opcional, v1 e v2, só em trecho com fala. Mesmo objeto de `captions.style`; cada campo presente substitui o padrão neste trecho (um `outline` ou `shadow` objeto substitui o do padrão inteiro). Exemplo: `"caption": {"y": 1205}` põe a legenda abaixo do pescoço só no trecho em que a pessoa está mais alta no quadro. Aceita também `faceChecked` (veja [Legenda × rosto conferida](#legenda--rosto-conferida)) e `hide` (veja [Trecho sem legenda](#trecho-sem-legenda)). |
| `takes[].redact` | Opcional, v1 e v2. Lista de 1 a 8 regiões que escondem parte da imagem do trecho com desfoque ou tarja, com caixas que acompanham o que se move. Veja [Tarja e desfoque](edit-json-extras.md#tarja-e-desfoque-redact). |
| `takes[].layers` | Opcional, só na v2. Lista de 1 a 4 imagens compostas sobre a imagem do trecho, com ou sem recorte: a pessoa sem fundo no canto sobre o site em tela cheia. Veja [Camadas](edit-json-fontes.md#camadas-layers). |
| `glitch[]` | `{at, before, after}`: janelas de glitch no vídeo e na UI. |
| `music` | Opcional. `file`, `license`, `bpm`, `dropAt` (segundo da virada na faixa) e `dropOn` (âncora onde a virada cai). `file` é um caminho relativo ao `edit.json` ou o **id de uma faixa do catálogo** `Clips/_trilhas/catalogo.json` (sem pasta nem extensão); com id, `bpm`, `dropAt` e `outroAt` ausentes vêm do catálogo (e, se faltarem lá, da nota de licença). Com caminho, `dropAt`/`outroAt` ausentes também vêm do catálogo da pasta ou da nota; `bpm` só do edit (regra antiga do alinhamento ao compasso). `ending` é opcional: `{start, at, gainDb, fadeOutAfter, fadeDur}` (emenda do final real; com `bpm`, `start` é alinhado ao compasso) ou `"outro"` (faixa gerada: [Final da trilha](edit-json-extras.md#final-da-trilha)). `outroAt` (opcional): início da cadência final da faixa gerada. Sem `music`, o build gera um `music.wav` silencioso e o `mix.wav` sai só com voz e efeitos. Use isso quando ainda não houver trilha licenciada ou quando a música entrar depois, no app de publicação. |
| `mix` | `lufs` (−14), `truePeak` (−1,5), `musicDb`, `sfxDb` (−3), `duckThreshold` (0,022), `duckRatio` (4,5). `musicDb` padrão **−11** desde 02/12/2026 (trilha ~19–21 dB sob a voz; era −5, 13–15 dB). Edits que escrevem `musicDb` mantêm o valor; para seguir o novo padrão, omita o campo. `voiceSync: true` (só em peça nova) põe a voz no tempo da boca; sem ele, sai 30 ms depois. |
| `sfx[]` | `{type, at, pan, gain, ...}`. Tipos e parâmetros em `verticalad/scripts/montagem/sfx.py`. `typing` usa `until`. `gain` é o pico, de 0 a 1: `0` é mudo e, sem ele, vale o volume do tipo. `"type": "file"` toca uma gravação sua ou um som da biblioteca ([Efeito de arquivo](edit-json-extras.md#efeito-de-arquivo-sfx-com-type-file)). |
| `overlay.timeline` | O `timeline.js` do vídeo (`CONTENT` + `scene(t)` + `setup(CONTENT, scene)`). |
| `overlay.html`, `overlay.css` | Opcionais (caminhos relativos ao `edit.json`). Viram `scene.html`/`scene.css` na pasta `overlay/`: o `scene.html` substitui o marcador `<!--SCENE-->` do `verticalad/template/overlay.html` e o `scene.css` é ligado antes de `</head>`, depois dos estilos do template. Sem esses campos, a página do template fica intacta. |
| `overlay.data` | Opcional (v1 e v2). `{"<nome>": "<arquivo>.json"}`, até 64 arquivos JSON (caminhos relativos ao `edit.json`) que a página do overlay lê em `window.DATA[nome]`. O estágio `overlay` grava `overlay/data.js` e o carrega antes do `engine.js`. A entrada com o nome de uma fonte e um `scroll.json` do `site.cjs` é a página que essa fonte mostra (veja [Overlay preso à página](edit-json-fontes.md#overlay-preso-à-página-overlaydata-scenespage-e-pageat)). Nome fora de `^[A-Za-z0-9_-]{1,32}$`, caminho que não termina em `.json`, objeto vazio e `null` são erros. Arquivo ausente ou JSON inválido param o estágio `overlay`. Sem o campo, nada muda. |
| `overlay.browser` | Opcional (v1 e v2). Como o navegador desenha a interface: `"gpu"` ou `"software"`. Sem o campo vale `"gpu"`, sempre: todo vídeo anterior a ele foi feito assim, então nenhum muda sozinho. `"software"` dá quadros idênticos de um render para outro e é mais rápido, mas muda a borda de todas as letras (veja [Determinismo](build-e-previas.md)). Vale para o build, o `--range` e a prévia; trocar refaz todos os quadros da interface e não reaproveita os do outro modo. O build nunca escreve este campo. Outro valor ou `null` é erro. |
| `overlay.color` | Opcional (v1 e v2). `"bt709"`: a interface sai no MP4 com a cor pedida, qualquer que seja (até 2 níveis de diferença por canal). Sem o campo, o MP4 desvia da cor pedida em até 16 níveis (`#BE1622` aparece como `#CB261E`), como em todo vídeo anterior a ele, então nenhum muda sozinho. Escreva-o na peça nova; os programas que criam um `edit.json` já o escrevem. É opcional: pode tirar, e nada avisa nem recusa a falta. Não o acrescente a peça já aprovada sem pedido, porque a cor dela muda. A imagem da câmera é a mesma nos dois casos. Vale para o build, com ou sem `--blocks`, e o `--range`; trocar recodifica a imagem final, sem refazer os quadros da interface. A prancha da prévia mostra a cor pedida, com ou sem o campo. O build nunca escreve este campo. Outro valor ou `null` é erro. |
| `colors` | Opcional. `{"<chave de colors do brand.json>": "#RRGGBB"}` sobrepõe as cores do kit só neste vídeo (também a variável `--<chave>Rgb` do `brand.css`), por exemplo `{"problem": "#4FD18B"}` (o Verde Online do IRISAC num vídeo em que a fase do problema é só o botão do WhatsApp). Quem escolhe a cor é o canal ou o usuário; confira só se o texto por cima dela dá para ler. Chave que o kit não define é uma cor só deste vídeo: vira `var(--<chave>)` para o `scene.css`, o `timeline.js` e as cores das cenas, e o build a nomeia no log, porque pode ser erro de digitação. O nome tem letras, números, `_` e `-`, começa por letra e não pode ser `font` nem terminar em `Rgb`, que o `brand.css` já usa. |
| `logo` | Opcional (v1 e v2). Nome de um logotipo do kit, uma chave de `logos` do `brand.json` (na Shiva Labs: `vertical`, `red`, `color`), para o logotipo do template (lampejo da marca e tela final) neste vídeo. Sem o campo, vale o `logos.onDark` do kit, o logotipo das áreas escuras do template; sem ele, `vertical`. A Shiva Labs declara `"onDark": "red"` desde 09/12 (regra de 07/12: o todo vermelho em fundo escuro); use `"logo": "vertical"` para refazer um vídeo dela de antes com o logotipo claro. Quando o logotipo do template não é o `vertical`, o `brand.css` ganha um halo escuro no lampejo e o brilho vermelho da tela final desce para trás do título, longe do logotipo. Todos os logotipos do kit vão para `overlay/logos/<chave>.svg`, para o `scene.html` usar outro (`<img src="logos/red.svg">`) sem colar o SVG. Logotipo que o kit não tem é erro no estágio de overlay. Kits e edits sem esses campos renderizam como antes. |
| `scenes` | Opcional (v1 e v2). `{"fitSafe": true}` (padrão `false`): o estágio `overlay` grava `overlay/safe.js` (as áreas cobertas dos `destinations`), copia `verticalad/renderer/fitsafe.js` e carrega os dois antes do `timeline.js`. Cada card da biblioteca de cenas (`Scenes.*`, menos o `chip`) vai para a maior caixa livre na altura dele, a mesma conta que a prévia imprime («em y 860–1240: x 120–780»), e encolhe só quando não cabe. `opts.fitSafe: false` deixa um card onde está. Sem o campo (ou com `false`), a pasta `overlay/` sai byte a byte como antes. Objeto com outro campo, `null` ou `fitSafe` que não seja `true`/`false` é erro. Veja [scenes.md](scenes.md#onde-pôr-na-tela). `shape`: [letra, cantos, linhas e sombra](scenes.md#formas-das-cenas) das cenas. |
| `cover` | `{at, output}`: quadro exportado como capa. `output` segue a regra do MP4, na linha abaixo. |
| `output` | MP4 final. Relativo, parte da pasta do `edit.json`: de `artifacts/vertical-ad/<slug>/`, a pasta de entregas é `../../../Clips/<Projeto>/`. Nunca é sobrescrito sem `--overwrite`. Veja [Arquivo de antes de 24/12/2026](#output-relativo-de-antes). |

`build.py --output OUT.mp4 --cover-output CAPA.png` sobrepõe `output` e `cover.output` sem editar o `edit.json` (caminhos relativos à pasta atual). A recusa de sobrescrever sem `--overwrite` vale também para eles. A regressão usa isso para renderizar em `artifacts/vertical-ad/_regressao/`.

### Output relativo de antes

Até 24/12/2026, `output` e `cover.output` relativos partiam da raiz do repositório. Caminho absoluto não mudou, nem `--output` e `--cover-output`. Num `edit.json` antigo com caminho relativo:

- **O que já foi entregue fica onde está.** Nada é movido, apagado nem sobrescrito. O app, a revisão e o `music.py apply` continuam achando o vídeo no lugar antigo enquanto não existir um no novo.
- **Um build novo grava a partir da pasta do `edit.json`.** Se já houver arquivo no lugar antigo, o build e o `--plan` avisam e dizem os dois caminhos.
- **Para entregar na mesma pasta de antes,** escreva o caminho até ela (`../../../Clips/<Projeto>/004 - Título.mp4`) ou um caminho absoluto, com número novo.

## Cor: `grade` como objeto

```json
"grade": {"preset": "lotus-dark", "exposure": 0.2, "temperature": 15, "saturation": 0.95}
```

Os ajustes entram depois do preset, nesta ordem, e só os diferentes do neutro geram filtro (`{"preset": "lotus-dark"}` dá o mesmo filtro que `"lotus-dark"`):

| Campo | Faixa (neutro) | Filtro FFmpeg | Uso |
|---|---|---|---|
| `preset` | `lotus-dark`, `neutral`, `kit:<nome>` ou um objeto (`lotus-dark`) | o ponto de partida | base do look |
| `exposure` | −2 a 2 EV (0) | `exposure` | trecho escuro ou claro demais: ±0,1–0,4 |
| `temperature` | −100 a 100 (0) | `colortemperature`, 6500 K − 30 K por passo | + aquece, − esfria; ±10–30 |
| `tint` | −100 a 100 (0) | ganho do verde 1 − 0,1 × tint/100 | + magenta, − verde; ±10–30 |
| `contrast` | 0,5 a 2 (1) | `eq=contrast` | 0,9–1,15 |
| `saturation` | 0 a 2 (1) | `eq=saturation` | 0,85–1,15 |
| `vignette` | 0 a 1 (0) | `vignette` extra, ângulo = v × π/3 | 0,75 ≈ a do `lotus-dark` (soma-se a ela) |

Campo desconhecido ou valor fora da faixa é erro (nunca é limitado em silêncio). Confira o efeito com `review.py --summary` (luma, pretos/brancos estourados, saturação e branco R−G/B−G por trecho; aviso quando o branco tem dominante) em vez de FFmpeg avulso.

Outro ponto de partida, no vídeo ou no kit, com brilho, gama, balanço e curva: [edit-json-extras.md](edit-json-extras.md#ponto-de-partida-de-cor-preset-como-objeto).

## Variante orgânica e loop

```json
"variant": "organic", "endCard": "none"
```

- `ad` (padrão): `endCard.seconds`, ou `"none"` para ficar sem tela final. O campo precisa estar no arquivo, para um anúncio não perder a tela por esquecimento.
- `organic`: `endCard` omitido = 2,0 s; `{"seconds": x}` com a duração que o estilo pede (acima de 0, até 60; no perfil da Lotus, de 1,5 a 2,5); `"none"` = sem tela final, o vídeo termina no último quadro do último trecho (âncoras `end` e `total` passam a ser o mesmo instante).
- No loop, o último quadro emenda no primeiro: para o corte não aparecer, termine no mesmo enquadramento e sem efeito em `end`. Sem tela final, tire também do `timeline.js` o que a anima.
- `timing.js` ganha `variant`, `endCardMode` e `hook` só quando diferem do anúncio padrão (o dos vídeos aprovados não muda).

## Posição e estilo da legenda

![Oito legendas do mesmo quadro](legendas.png)

A imagem é um boneco desenhado com o kit da Pixel: use-a só para falar de forma (caixa, tamanho, posição), nunca de cor ou fonte, e avise o usuário. A prévia que vale para escolher é a feita com o kit do cliente. As opções estão em `verticalad/caption-looks.json`. Para mostrar as mesmas opções **no quadro, na fonte e nas cores do vídeo**, com os campos prontos para colar:

```powershell
& .venv\Scripts\python.exe verticalad/scripts/revisao/caption_options.py <edit.json> --work artifacts/vertical-ad/<slug> [--take R1] [--at 4.2]
```

Precisa das etapas `words` e `overlay`; com a `base`, o fundo é a gravação. Grava `review/legendas.png` e `review/legendas.json`. A lista é ponto de partida: mude qualquer campo, ou passe a sua com `--looks`. O jeito de entrar é movimento: mostre num trecho de 3 a 5 s com `build.py --range`.

**Antes de o bruto chegar**, faça a mesma folha com o kit do cliente e uma gravação de exemplo: rode o [`sample_ad.py`](build-e-previas.md#exemplo-que-roda-sem-gravação), troque `brand` no `edit.json` da pasta criada, rode `build.py` com `--stages words,overlay` e depois o comando acima. O fundo sai cinza e as palavras são de exemplo; repita no quadro real quando a gravação chegar, porque o fundo muda a leitura. Sem kit, [monte um](../brands/README.md#novo-cliente) antes.

| O pedido pede | Campos que mais mudam |
|---|---|
| Energia, corte rápido | `maxWords: 1`, `size` 100 a 120, `weight` 900, `case: "upper"` |
| Ler sobre fundo cheio ou claro | `outline` grosso, ou `box` escura |
| Calma, explicação | `maxWords: 5`, `size` 40 a 50, `enter: "group"` |
| Limpo, claro | `color` escura com `box` clara, `enter: "fade"` |
| Editorial | `align: "left"`, `weight` 400, `keyword` com `look: "text"` |
| Marca forte | `keyword` com `look: "pill"`, `color` do kit, `radius` 0 |
| Sem legenda num trecho | `"caption": {"hide": true}` |

A cor vem do pedido, do estilo do canal ou do kit. Escreva `captions.style` em todo vídeo novo, mesmo quando a escolha for a do template: sem ele, todo vídeo sai com a legenda 1 da imagem.

`captions.style` (padrão de todos os trechos) e `takes[].caption` (por trecho) valem na v1 e na v2. Sem eles, o overlay sai byte a byte como antes: `#cap` em y 1180 do `verticalad/template/overlay.html`, ou onde o `scene.css` do vídeo puser.

| Campo | Valor |
|---|---|
| `y` | Pixel de saída do **centro vertical** da linha de legenda (`#capLine` é centrado no topo de `#cap`). Padrão do template: 1180. De 60 a 1860. |
| `size` | Tamanho da fonte em px (template: 64). De 1 a 1920. |
| `outline` | `"none"` ou `{"width": px, "color": "#RRGGBB[AA]"}`: contorno por `-webkit-text-stroke`, atrás do preenchimento. `width` maior que 0 e até 1080; cor padrão preto a 85%. As pílulas de palavra-chave ficam sem contorno. |
| `shadow` | Preset `"default"` (a sombra do template), `"soft"`, `"strong"` (a sombra aprovada na Cygana v002 para texto branco sobre site) ou `"none"`; ou `{"x", "y": -1080 a 1080 px, "blur": 0 a 1080 px, "color": "#RRGGBB[AA]"}`. |
| `box` | `"none"` ou `{"color": "#RRGGBB", "opacity": maior que 0 até 1, "padding": 0 a 1080 px, "radius": 0 a 1080 px}`, todos opcionais (padrão preto, 0,55, 8 px, 12 px): caixa escura translúcida atrás de **cada palavra**, para legenda sobre parede clara ou site quando o contorno não bastou (é a sugestão final do `capcontrast.py`). As pílulas de palavra-chave mantêm o próprio fundo. `"none"` em `takes[].caption` desliga a caixa do `captions.style` no trecho. Sem o campo, o render sai byte a byte igual. |
| `color` | `"#RRGGBB"`: cor das palavras (template: branco). O aviso de contraste mede com ela. |
| `weight` | Peso da fonte, de 100 a 900 (template: 800). A fonte do kit precisa ter o peso. |
| `case` | `"upper"` (tudo em maiúscula), `"lower"` (tudo em minúscula) ou `"none"` (como escrito, o do template). |
| `align`, `x` | `"center"` (template), `"left"` ou `"right"`; `x` é a coluna do centro ou da borda, de 0 a 1080. Sem `x`: 540, 120 e 780, os limites da área comum aos quatro destinos. |
| `enter` | `"pop"` (template: cada palavra salta quando é falada), `"fade"` (aparece suave), `"cut"` (entra seca) ou `"group"` (o grupo inteiro com a primeira palavra). |
| `keyword` | Palavra com `*`. `{"look": "pill", "color", "ink", "radius"}`: cor do fundo, do texto e canto (0 a 1080 px) da pílula; o que faltar segue o kit, e com `color` sem `ink` o texto é branco. `{"look": "text", "color"}`: sem pílula, só muda a cor da palavra. |

**Limites.** Os da tabela são do quadro de 1080 × 1920: letra mais alta que ele, ou contorno, sombra e caixa mais largos, não têm o que mostrar; o peso vai até onde a fonte declara. Leitura é só aviso do build, com os trechos: letra abaixo de 24 px ou acima de 120, contorno acima de 12, sombra a mais de 40 da letra e `padding` acima de 40.

Campo desconhecido, `null` ou valor fora da faixa é erro no carregamento e no app. O estágio `overlay` grava o estilo de cada grupo de legenda em `overlay/captions.js` (`s`); `timing.js` e o `captions.js` da etapa `words` não mudam, então `--stages overlay` basta para aplicar. O `engine.js` aplica os campos inline com prioridade `important`, então eles vencem uma regra `!important` do `scene.css`. O `fitSafe` e a medida da prévia (`verticalad/renderer/capfit.js`, `rects.json`) já usam a posição e o tamanho pedidos.

```json
"captions": {"maxWords": 3, "style": {"y": 900, "size": 46, "outline": {"width": 1.5}, "shadow": "strong"}},
"takes": [{"id": "caveira", "start": 12.4, "end": 14.4, "text": "...", "caption": {"y": 1205}}]
```

A prévia confere em seguida se a legenda cai sobre o rosto ou o pescoço (veja a prévia em [build-e-previas.md](build-e-previas.md)).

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

## Âncoras de tempo

As âncoras valem em `at`, `until`, `dropOn`, `problemUntil` e nos `glitch` do `edit.json`. No `timeline.js`, use os equivalentes `take()`, `word()` e `wordAt()`.

- `4.2`: segundo absoluto da saída.
- `R1`: início do trecho R1 na saída. `end`: início da tela final. `total`: fim do vídeo.
- `R1:recado`: início da palavra (sem pontuação nem maiúsculas, **com acento**: `R9:máquina`, não `R9:maquina`; o erro sugere a grafia certa). `R1:o#2`: segunda ocorrência.
- `R2@2`: terceira palavra do trecho (índice a partir de 0).
- Sufixo `+0.1` / `-0.3` desloca a âncora.

## Escrevendo o `timeline.js`

- **Funções puras de `t`:** não use transições CSS, timers ou estado entre quadros. Os quadros são renderizados fora de ordem, por vários processos.
- **Âncoras:** ancore os eventos em palavras (`word('R1','recado')`) e não em segundos fixos.
- **Áreas seguras:** `data-safe="ignore"` tira um elemento decorativo das conferências; `data-safe="decor"` conta para o ritmo mas não para as áreas seguras; `data-safe="ui|cta|endcard|caption"` força o papel.
- **Textos:** vêm de `CONTENT`. As listas (`chatHistory`, `tabs`, `rows`, `toggles`) são montadas por `engine.js`. As chaves de título, chamada e tela final:

  | Chave | Onde aparece |
  |---|---|
  | `hook` | Título de abertura (`#hook`): lista de linhas, cada uma uma lista de palavras; `*` põe a pílula |
  | `endTitle` | Frase da tela final (`#eT1`) |
  | `endButton` | Texto do botão da tela final (`#eBtn`) |
  | `endSub` | Linha abaixo do botão (`#eSub`), por exemplo o endereço |
  | `ctaTitle`, `ctaSub`, `toggles`, `ctaButton`, `ctaUrl` | Card de chamada (`#cta`), antes da tela final: título, subtítulo, lista de itens, botão e endereço |

  O logo da tela final (`#eLogo`) vem do kit. Aceitam HTML simples (`<br>`, `<span class="hl-accent">`). Preencher o texto não mostra o elemento: quem mostra, anima e esconde é o `timeline.js` (`examples/irisac-003/timeline.js`, «end card»). As outras chaves são os `data-k` de `verticalad/template/overlay.html`.
- **Helpers de `engine.js`:**
  - `S(el, opacidade, x, y, escala)` posiciona e mostra o elemento;
  - `popWin(t, t0, t1)` faz entrada e saída;
  - `growIn(...)` faz a bolha de chat crescer empurrando o histórico;
  - `dots(t, ids)` anima os pontinhos de "digitando";
  - `P`, `lerp`, `eOut`, `eIO` e `eBack` cuidam de progresso e easing.
