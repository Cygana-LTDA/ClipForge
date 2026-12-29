# `edit.json`: ganchos, tarja, trilha e arquivos gerados

Parte situacional do contrato `clipforge.vertical-ad-edit`. O núcleo está em [edit-json.md](edit-json.md).

Conteúdo:

- [Ganchos (`hooks`)](#ganchos-hooks): aberturas alternativas sobre o mesmo miolo;
- [Final da trilha](#final-da-trilha): licenciada, gerada sob medida e `"ending": "outro"`;
- [Efeito de arquivo](#efeito-de-arquivo-sfx-com-type-file): uma gravação ou um som da biblioteca no `sfx`;
- [Ponto de partida de cor](#ponto-de-partida-de-cor-preset-como-objeto): o do vídeo ou do kit, em `grade.preset`;
- [Ajuste de cor da Edição](#ajuste-de-cor-da-edição-no-grade): camadas, quadros-chave, LUT, HDR e Log em `grade`;
- [Cor de um trecho só](#cor-de-um-trecho-só-takesgrade): a tomada que destoa, em `takes[].grade`;
- [Tarja e desfoque (`redact`)](#tarja-e-desfoque-redact);
- [Arquivos gerados na pasta de trabalho](#arquivos-gerados-na-pasta-de-trabalho);
- [Trocar a trilha depois (`music.py apply`)](#trocar-a-trilha-depois-musicpy-apply): catálogo, `measureCheck` e `apply`.

## Ganchos (`hooks`)

Várias aberturas sobre o mesmo miolo, para Trial Reels (comparar trial com trial) e teste de anúncio (corpo e CTA fixos, gancho variando):

```json
"hooks": [
  {"id": "resultado", "title": [["Zero", "*recados"], ["perdidos"]]},
  {"id": "dor", "title": [["Sábado", "sem"], ["*resposta?"]],
   "takes": [{"id": "R1", "start": 12.40, "end": 15.10, "zoom": 1.0,
              "text": "Cliente que manda|mensagem no *sábado|e fica sem resposta"}],
   "intro": {"seconds": 3.0}, "cover": {"at": 1.8, "output": "../../../Clips/IRISAC/capa 004 - dor.png"}}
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
- **Build:** `build.py EDIT --work DIR` gera a versão principal e cada gancho em `DIR/hooks/<id>/`. `--hook main,dor` escolhe as versões. O gancho reaproveita o trabalho da principal: as palavras do Whisper e as placas de cada trecho ficam no cache compartilhado `%USERPROFILE%\.cache\clipforge\vertical-ad\` (chave: conteúdo do bruto, tempos e parâmetros), e o estágio `frames` copia todo quadro de interface cujo DOM renderizado é idêntico a um da principal (`frames-sigs.json`). Um gancho que só troca o título re-renderiza só os quadros da abertura (no IRISAC 003, 6 de 8 quadros amostrados foram copiados, byte a byte iguais a um render completo). Rode a principal primeiro.
- **Prévia e revisão:** `preview.py EDIT --work DIR --hook dor` e `review.py EDIT --work DIR --hook dor` usam `DIR/hooks/dor/`.

## Final da trilha

- **Licenciada:** `ending {start, at, ...}` emenda o final real da faixa; sem `ending`, 1 s de fade-out no fim.
- **Gerada sob medida** (`generate_track.py --edit`, duração = total do vídeo, origem `generated` no catálogo ou na nota): sem `ending`, o build **não** faz o fade-out quando a faixa, a partir do início usado, dura o vídeo inteiro (tolerância 0,05 s): ela já termina na cadência.
- **Gerada genérica** (por exemplo 30 s num vídeo de 22 s): `"ending": "outro"`. O trecho da faixa a partir de `outroAt` entra em total − (duração da faixa − `outroAt`), sem alinhamento ao compasso e sem fade (só 20 ms de declique na emenda), para a batida final cair no último quadro. `outroAt` vem de `music.outroAt`, do catálogo ou da nota (`Final:`). Erro se a emenda cair antes da virada.

## Efeito de arquivo (`sfx` com `"type": "file"`)

```json
{ "type": "file", "file": "sons/porta.wav", "owner": "livre", "license": "gravação própria, sem restrição", "at": "R1:porta", "gain": 0.6 }
{ "type": "file", "library": "pixelstudio/sound/trovao", "at": "R2-0.3" }
```

- **`file`:** WAV, MP3, M4A, AAC, OGG, OGA, OPUS ou FLAC dentro da pasta do `edit.json`. Caminho absoluto, `..`, endereço da internet e atalho que leva para fora são recusados. Pede `owner` (de quem é) e `license` (com que direito entra). O arquivo só é lido, nunca alterado, e nada é baixado.
- **`library`:** o id de um som da biblioteca (`python -m library list --kind sound`), com a variante depois de dois-pontos quando ele tem várias (`pixelstudio/sound/patinho:triste`). Dono e licença vêm da ficha; sem eles, o som não entra.
- **Opcionais:** `gain` (pico de 0 a 1; sem ele, o volume gravado), `pan` (−1 a 1), `start` e `dur` (segundos do arquivo) e `until` (âncora em que o som para). Um arquivo estéreo mantém os dois lados. O limite é de 10 minutos por arquivo.
- O build diz no log o som, o momento, o dono e a licença.

## Ponto de partida de cor: `preset` como objeto

Em `grade.preset`, um objeto no lugar do nome começa da imagem gravada, sem look nenhum, e aplica só o que você escreveu:

```json
"grade": {"preset": {"contrast": 1.05, "gamma": 0.95, "shadows": [-0.02, 0, 0.04], "curve": [[0, 0.03], [0.5, 0.52], [1, 0.98]]}, "exposure": 0.1}
```

- **Campos:** os seis ajustes [da tabela](edit-json.md#cor-grade-como-objeto), mais `brightness` (−0,5 a 0,5, a faixa da Edição), `gamma` (0,1 a 10, neutro 1), `shadows`, `midtones` e `highlights` (`[vermelho, verde, azul]`, de −1 a 1 cada) e `curve` (2 a 16 pontos `[entrada, saída]`, de 0 a 1, com a entrada crescendo). Todos opcionais; `{}` é a imagem como foi gravada.
- **Ordem:** `exposure`, `temperature`, `tint`, contraste com saturação, gama e brilho, balanço por tom, curva e vinheta. Os ajustes ao lado do `preset` entram depois.
- **Do kit:** `"grade": "kit:estudio"`, ou `{"preset": "kit:estudio", "exposure": 0.1}`, usa o objeto `grades.estudio` do `brand.json` ([brands/README.md](../brands/README.md)). Nome que o kit não tem é erro, com a lista dos que ele tem.
- **`lotus-dark` por extenso**, para partir dele e mudar um pedaço: `{"contrast": 1.12, "saturation": 1.12, "gamma": 0.92, "brightness": -0.02, "shadows": [-0.04, 0, 0.05], "midtones": [0.03, -0.01, -0.03], "highlights": [0.04, 0, -0.03], "curve": [[0, 0], [0.25, 0.2], [0.6, 0.6], [1, 0.97]], "vignette": 0.714}`.

## Ajuste de cor da Edição no `grade`

`grade` aceita um `clipforge.grade` inteiro, o mesmo da área Edição, com a mesma cor nos dois lugares:

```json
"grade": {"version": 1, "mathVersion": 1, "layers": [
  {"id": "hdr", "type": "hdr", "options": {"transfer": "hlg"}},
  {"id": "luz", "type": "adjust", "values": {"exposure": 0.3, "saturation": 1.1}}
], "vignette": 0.5}
```

- **É opção.** Os pontos de partida do anúncio seguem iguais, e um vídeo pronto não muda. Trocar um pelo outro muda a cor: compare antes com `color_preview.py`.
- **Camadas e faixas:** a lista completa sai de `ClipForge.Color capabilities`; a regra está em `docs/index.html#cor`.
- **Sem misturar.** Dos campos do anúncio, só `vignette` (0 a 1) fica ao lado das camadas. `preset`, `exposure` e os outros são erro, com o controle de `adjust` que os substitui.
- **Sem halo, sem grão e sem máscara.** O anúncio ainda não desenha `halation`, `grain` nem a `mask` de uma camada: ligados, o ajuste é recusado. Num ajuste copiado da Edição, tire o campo ou use `"enabled": false` (na máscara, na camada dela).
- **HDR e Log.** Sem camada de conversão, o HDR do iPhone é convertido como sempre. Com `hdr`, `log` ou LUT técnica, a conversão nova toma o lugar da antiga na fonte daquele tipo. O build para quando uma fonte ficaria sem conversão, seria convertida duas vezes ou é de outro tipo. `log` vale para toda fonte `camera` com `tonemap` diferente de `off`: marque `"tonemap": "off"` na que não é Log. O build avisa quando uma gravação parece Log e nada a converte; é só aviso, e quem sabe o perfil é quem gravou: pergunte, não escolha. A saída depende do `grade`: com `preset` ou campos do anúncio, troque o `grade` inteiro por um `clipforge.grade` que comece pela camada `log`; com `clipforge.grade`, ponha-a antes das outras; com conversão de HDR, só cabe uma, e a gravação é convertida antes, fora daqui. Se não é Log, nada precisa mudar.
- **Quadros-chave:** `keys` conta os quadros do anúncio, com 0 no primeiro.
- **LUT:** ponha o `.cube` em `luts/`, ao lado do `edit.json`, e escreva o SHA-256 do arquivo em `options.table`.
- **Pessoa recortada:** com `"matte": "auto"` ela sai na cor da tomada. Uma pasta feita antes da conversão nova é recusada; refaça com `matte.py <bruto> --edit <edit.json> --out <pasta>`. O `sheet.py --edit <edit.json>` mostra o bruto já com essa conversão.
- **Primeira vez:** o build compila o programa de cor em segundos, sem baixar nada. Precisa do SDK do .NET 10, o mesmo do ClipForge. A revisão não o compila: para ela sugerir ajustes num anúncio sem `clipforge.grade`, rode antes `python verticalad/scripts/comum/adcolor.py`.

## Cor de um trecho só (`takes[].grade`)

```json
{"id": "R4", "source": "B", "start": 3.2, "end": 6.0, "text": "...",
 "grade": {"version": 1, "mathVersion": 2, "layers": [{"id": "igualar", "type": "adjust", "values": {"exposure": 0.25, "temperature": -8}}]}}
```

- **É opção, só na v2.** Vale também nos trechos de `hooks`. Sem o campo, nada muda; com ele, só a imagem daquele trecho é refeita.
- **Ordem:** a conversão da gravação (HDR ou Log), o ajuste do trecho e, por cima, o `grade` do vídeo, seja um ponto de partida do anúncio ou um `clipforge.grade`. Num trecho com `picture` ou `layers`, vale para a imagem inteira dele.
- **O que aceita:** um `clipforge.grade` parado, com camadas de ajuste, estilos e LUT criativa. São recusados o nome de um ponto de partida, `vignette`, `keys`, halo, grão, máscara e a conversão da gravação, que são do `grade` do vídeo ou não existem no anúncio.
- **De onde tirar os números:** o `review.py` compara o trecho que destoa e escreve os controles que o aproximariam. Ele mede o vídeo pronto, e o ajuste entra antes do `grade`: trate como ponto de partida, veja com `color_preview.py` e rode a revisão de novo.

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

## Arquivos gerados na pasta de trabalho

- `words.json`, `timing.js` (`window.TIMING`: trechos, palavras e janelas de glitch) e `captions.js` (`window.CAPS`). `words.json` é `{trecho: [[palavra, início, fim], ...]}`; com `"synthetic": true`, as palavras foram espaçadas pelo texto, sem fala: serve só para rascunho. O `compose` recusa sem `--allow-synthetic-words`, e uma sala em N7 é recusada sempre.
- `captions.json` (`clipforge.vertical-ad-captions` v1): os mesmos grupos do `captions.js` da etapa `words`, com `take`, `start`, `end` e, por palavra, `index` (lugar no trecho, o mesmo do `words.json`), `text`, `start` e `keyword`; `hidden` nos trechos com `caption.hide`. É só para leitura de pranchas e checagens (`capgroups.read`); com `captions.fitSafe`, o overlay ainda pode dividir um grupo.
- `overlay/`: a pasta `verticalad/template/` inteira (com subpastas), kit de marca, `brand.css`, `timeline.js` e, se houver, `scene.html`/`scene.css`.
- `base.mp4`, `voice.wav`, `music.wav`, `sfx.wav` e `mix.wav`.
- `ov/o_NNNN.png`: quadros da UI com alfa. Se a sequência misturar PNGs `rgb24` (quadros opacos) e `rgba`, o `compose` monta `ov_rgba/` só com RGBA e compõe a partir dela; `ov/` não é alterada.
- `stems/video.mp4`: o vídeo final sem áudio (x264, BT.709). O MP4 entregue é remux dele com `mix.wav` (AAC 256k, 48 kHz), sem recodificar quadros.
- `stems/stems.json`: manifesto `clipforge.vertical-ad-stems` v1 (`video`, `voice`, `sfx`, `fps`, `frames`, `total`, `mix`, `output`, `createdAt`), com caminhos relativos à pasta de trabalho e `output` absoluto. Depois de um `music.py apply`, `output` é a remixagem e o manifesto ganha `music`, `mixAudio`, `apply`, `trackId` e `remixedAt` ([Trocar a trilha depois](#trocar-a-trilha-depois-musicpy-apply)); sem `music`, a trilha de `output` é `music.wav`. Um build novo reescreve o manifesto inteiro.
- `rects.json` (`clipforge.vertical-ad-rects` v1): caixa visível de cada elemento da interface por quadro (nome, papel, x0/y0/x1/y1, texto), medida pelo `verticalad/renderer/probe.js` no estágio `frames`. Base das áreas seguras e do ritmo no `review.py`; sem ele (ou se o overlay mudou depois), o `review.py` roda um `frames.js --probe-only` em segundos.
- `frames-sigs.json` (`clipforge.vertical-ad-frame-sigs` v1): assinatura do que cada quadro pinta, para os ganchos (e a versão principal com `--blocks`) reaproveitarem quadros. Guarda também `assets` (CSS, fontes e imagens do overlay), `code` (código da página, sem `timing.js`, `captions.js`, `hook.js` e `timeline.js`) e `browser`; sem `code` e `browser` iguais, nada é reaproveitado.
- `cache/`: cache por pasta dos builds anteriores ao cache compartilhado (`words-<chave>.json`, `pcm-<chave>.wav`, `plate-<chave>.mp4`). Só é lido: uma entrada encontrada ali é promovida ao compartilhado. As entradas novas vão para `%USERPROFILE%\.cache\clipforge\vertical-ad\` (`--cache-dir` ou `CLIPFORGE_VA_CACHE_DIR`), comum a todas as pastas de trabalho e chaveado pelo conteúdo do bruto.
- `.build-cache/`: recibos das etapas e `reuse.json`, o relatório de reaproveitamento (por seção `words`, `audio`, `plates` e `rangePlates`: tomada, tipo, `shared`/`legacy`/`processed` e motivo). `times.json` guarda quanto levou a última reconstrução de `base`, `audio`, `frames` e `compose` (segundos, quadros, `blocks`). `plan.json` é a saída do `build.py --plan` (`version` 1): por versão (`main` e ganchos), cada etapa pedida com `action` (`run` para `words` e `overlay`, que não têm recibo; `reuse`, `redo` ou `depends`), `why` ou `dependsOn`, e os detalhes: `words.takes` e `words.whisper`, `base.plates` e `base.blocks`, `audio.pcm`, `frames.frames` e `frames.reuseFrom`, `compose.blocks`, `compose.output` e `compose.error`; `sites.sites` (`source`, `status` `reuse` ou `record`, `why`, `file`) quando há fonte `site`; mais `estimate` (segundos pela última reconstrução, `ifDepends`, `noBasis`, `whisperTakes`). Os status são `shared`, `legacy`, `planned` (feito antes no mesmo build, por outra versão), `whisper`, `encode`, `extract`, `reuse` e `depends`.
- `hooks/<id>/`: pasta de trabalho de cada gancho (mesma estrutura).
- `preview/range-<a>-<b>.mp4`: prévia de um trecho da saída (`build.py --range A:B`, segundos ou âncoras), com placas, interface, legendas e áudio mixado. Uma prévia do mesmo intervalo é substituída; a pasta temporária `preview/.range-*.tmp` é apagada no fim.
- `review/`: pranchas, `review.json` (com `safeZones`, `rhythm`, `style`, `color` e `audio`), `review.log` (com `--summary`) e `rects.json` do probe de todos os quadros (o mesmo para `preview.py` e `review.py`; `safeZones.captionFit` traz as quebras sugeridas).

## Trocar a trilha depois (`music.py apply`)

- `music.py scan [--dir Clips/_trilhas]` cria ou atualiza `catalogo.json` (`clipforge.track-catalog` v1): `id` (nome do arquivo sem extensão), `file`, `title`/`author`/`sourceUrl` lidos da nota `<id> - licença.txt`, `licenseNote` (`null` sem nota), `contentIdFree`, `duration`, `bpm`, `dropAt` e `measuredAt`. O scan só atualiza medições e preenche metadados vazios; nunca apaga entradas, faixas ou notas.
- Campos aditivos do catálogo (continua v1): `origin` (`generated` quando a linha `Origem:` da nota diz "gerada por código"/musicgen, `licensed` para outra nota, `null` sem nota), `platforms` (lista da linha `Plataformas:`, `null` sem ela), `approved` (`false` com `Aprovação: pendente`, `true` com outro texto, `null` sem a linha; o scan nunca desfaz uma aprovação) `outroAt` (só nas geradas: início da cadência final) e `derivedFrom` (só no reajuste `--from-track`: id da faixa de origem, da linha `Derivada de:` da nota; a aprovação herdada vem como `Aprovação: herdada de <id>, mesmos parâmetros, só a duração mudou`, que conta como aprovada). Nas faixas geradas, `bpm`, `dropAt` e `outroAt` são os valores exatos da nota (`BPM:`, `Virada:`, `Final:`).
- `dropOn` (aditivo): a âncora do vídeo em que a virada da faixa foi encaixada, da linha `Âncora da virada: <âncora>` da nota. O `generate_track.py --edit` grava a linha (a âncora usada: `--drop-on`, `music.dropOn` do edit, a da original no reajuste ou o último trecho), e o `python -m audio clima`, com `--drop-on`; o `--from-track` herda a âncora da original. O `music.py apply` a usa quando nem `--drop-on` nem o edit dizem onde cai a virada.
- `measureCheck` (aditivo, reescrito a cada scan): `{"bpm", "drop", "lowConfidence", "reasons", "measured": {"bpm", "dropAt"}, "text"}`. Vereditos possíveis: `concorda`, `dobra` e `metade` (só no BPM de faixa gerada: a medição pegou o dobro ou a metade do gerador), `não aplicável` (virada fora da janela de 4 s no início e 6 s no fim, ou sem ataque claro: subida menor que 3 dB ou só 1 dB acima de outra), `não verificado` (faixa curta: menos de 32 tempos depois da virada; a ACF longa usa 32 tempos com 64 ou mais depois da virada e 16 com 32 a 63), `ambíguo` e `DIVERGE`. `lowConfidence: true` (texto `BAIXA CONFIANÇA, decida pela escuta`) só sai quando a medição não decide: confirme a virada e o BPM ouvindo. Nas faixas geradas, `measured` é só a conferência; `bpm` e `dropAt` continuam os do gerador. Sem medição possível (faixa gerada curta demais), `measured` é `null`.
- Faixa gerada num edit: `music.file` = id do catálogo (ou o WAV em `Clips/_trilhas`); `bpm`/`dropAt`/`outroAt` vêm do catálogo. Gerada com `--edit` (duração = total do vídeo, virada na âncora), ela cobre o vídeo inteiro e termina na cadência, sem fade. Gerada genérica (ex.: 30 s) num vídeo mais curto: `"ending": "outro"` ([Final da trilha](#final-da-trilha)).
- `music.py apply EDIT --work DIR --track <id|arquivo> [--drop-on ÂNCORA] [--drop-at SEG] --output OUT.mp4 [--json] [--dir PASTA]`:
  - `dropOn` padrão: `music.dropOn` do edit, senão a âncora da faixa (`dropOn` do catálogo ou a linha `Âncora da virada:` da nota), senão o início do último trecho (CTA). Uma âncora da faixa que não existe neste edit para o `apply` com erro (passe `--drop-on`). O log e o `apply.json` (`dropOnAnchor`, `dropOnFrom`) dizem de onde veio a âncora. `dropAt` padrão: o do catálogo. `ending` do edit só é reaproveitado se a faixa for a mesma.
  - Entradas: com `stems/stems.json`, vídeo, voz e efeitos vêm do manifesto; sem ele, o vídeo vem do `output` do edit (`-map 0:v`) e voz/efeitos de `voice.wav`/`sfx.wav` da pasta de trabalho. Recusa se a duração do vídeo não bater com o edit.
  - Saídas: `music/<trackId>/music.wav`, `mix.wav` e `apply.json` na pasta de trabalho; OUT é remux com `-c:v copy` (pacotes de vídeo conferidos por MD5 antes de publicar o arquivo).
  - Com `stems/stems.json`, depois de publicar OUT o `apply` aponta o manifesto para ele: `output` passa a ser OUT, `mix` os parâmetros desta mixagem, e entram os campos aditivos `music` e `mixAudio` (trilha e mixagem de OUT, relativos à pasta de trabalho), `apply` (o `apply.json`), `trackId` e `remixedAt`. `video`, `voice`, `sfx`, `fps`, `frames`, `total` e `createdAt` não mudam. Assim o `review.py` sem `--video` revisa a remixagem, e não a entrega anterior. Nenhuma entrega é tocada; se o manifesto mudou durante o `apply` (um build no meio), ele fica como está e o log avisa. O `apply.json` registra `stemsUpdated`. Sem `stems.json` (workspaces antigos), nada é criado: revise com `--video`.
  - Recusa OUT existente (exit 2) e faixa sem nota de licença. Imprime `PROGRESS n`; com `--json`, a última linha é `{"output","lufs","truePeak","trackId","dropOn","dropAt"}`. Ctrl+C, SIGTERM e SIGBREAK removem o arquivo parcial (`.<nome>.partial.mp4`); depois de um kill forçado, o próximo `apply` para o mesmo OUT o remove.
