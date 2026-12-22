# `edit.json`: fontes, imagem e camadas

Parte do contrato `clipforge.vertical-ad-edit` sobre de onde vem a imagem. O núcleo (campos, legenda, âncoras) está em [edit-json.md](edit-json.md).

Conteúdo:

- [v2: vários brutos e enquadramento por trecho](#v2-vários-brutos-e-enquadramento-por-trecho): `sources`, normalização, migração e compatibilidade v1;
- [Imagem de outra fonte (`takes[].picture`)](#imagem-de-outra-fonte-takespicture): contraplano, congelado, rampa e velocidade constante;
- [React de site](#react-de-site-renderersitecjs-e-scriptsplatepy), [Fonte site](#fonte-site-sourcesidkind-site) e [Overlay preso à página](#overlay-preso-à-página-overlaydata-scenespage-e-pageat);
- [Camadas (`layers`)](#camadas-layers): pessoa recortada sobre a imagem;
- [Fonte scene3d](#fonte-scene3d-sourcesidkind-scene3d): sala do Cenário 3D como fonte.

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
| `sources` | Obrigatório. `{"<id>": {"file", "tonemap"?, "kind"?}}`. Ids seguem `^[A-Za-z0-9_-]{1,32}$` e não podem se repetir. `file` é relativo ao `edit.json`. `tonemap` (`auto`/`on`/`off`) é opcional; o padrão é o `tonemap` do topo. `kind` diz o que a fonte mostra: `camera` (o padrão), `screen` (captura de tela, site ou placa feita a partir deles) `site` (uma página que o build grava rolando, sem `file`; veja [Fonte site](#fonte-site-sourcesidkind-site)) ou `scene3d` (uma sala do Cenário 3D que o build renderiza, sem `file`; veja [Fonte scene3d](#fonte-scene3d-sourcesidkind-scene3d)). O `review.py` mede a cor dos trechos de `screen`, `site` e `scene3d`, mas os deixa fora da mediana e dos alertas de pretos, brancos, saturação e branco (no resumo, a linha sai como «tela»); vale também para o trecho cuja `picture` vem de uma fonte de tela. `screen` não muda o render. Sem `kind`, a fonte é câmera, mesmo com `tonemap: "off"`: o review só sugere declarar `screen` quando uma fonte sem `kind`, com `tonemap: "off"`, estoura pretos ou brancos. `null` ou valor desconhecido é erro. |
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

## Imagem de outra fonte (`takes[].picture`)

Opcional, só na v2. `{"source": "<id em sources>", "start": segundos}`: a IMAGEM do trecho sai de outra fonte, a partir de `start`, pela duração do trecho; o áudio, as palavras e a legenda continuam do próprio trecho. É o contraplano de um diálogo: a fala da cliente sobre o T.I. reagindo. O `frame` do trecho vale para a fonte da imagem. `"freeze": true` congela o quadro de `start` pela duração do trecho: é o que se usa quando a fonte da imagem é a tomada seguinte e não há pré-roll para cobrir a fala (Pixel 07/12: a voz da Elen sobre o Leon parado ao telefone, que descongela quando ele responde). Na revisão, o congelado pareceu estranho. O que foi aprovado é a rampa: `"end": s, "speed": {"from": 0.08}` (`to` padrão 1) estica o trecho `start..end` da fonte pela duração do trecho, começando a 8% e acelerando (ease-in) até a velocidade real no corte. Por isso, o trecho seguinte da mesma fonte deve começar em `end`. O contrário também vale: com `from` maior que `to`, o plano corre acelerado e desacelera até `to` no corte (Cygana 08/12: `"speed": {"from": 2}` faz o gancho da caveira a 2x e chega a 1x na primeira fala). A chegada é em cosseno, sem tranco: fica em `from` e desce até `to` nos últimos segundos, com a duração da descida calculada para a área bater com `start..end`. Cabe de (`from`+`to`)/2 × duração (descida no trecho todo) até pouco menos de `from` × duração. `from` e `to` devem ser diferentes e ficam entre 0 (exclusivo) e 4 quando a rampa passa abaixo de 1x; quando nenhum dos dois fica abaixo de 1x, vão até 30. **Velocidade constante:** `"speed": 8` (um número, também com `end`) acelera o trecho `start..end` por igual; `end` deve ser `start` + velocidade × duração do trecho, com tolerância de um quadro de saída, e o carregamento diz o `end` certo quando não bate. Vai de 0 (exclusivo) a 30; abaixo de 1x é câmera lenta constante, interpolada. Foi o que faltou na Parte 2 do Shiva Switch (09/12): a espera de ~60 s do console ligando cabe num trecho só, `"end": start + 60, "speed": 8` num trecho de 7,5 s, sem o salto de tempo e sem o 4 → 3,5 para passar na validação. Acima de 30x o plano vira sequência de fotos (1 s de fonte por quadro); prefira cortar. Quando a rampa tem trecho abaixo de 1x, a imagem é interpolada (minterpolate, 240 quadros/s); quando nunca fica abaixo de 1x, cada quadro de saída pega o quadro nativo da fonte mais próximo da curva, sem interpolação. Acima de 4x, a placa lê os tempos do trecho numa passada só de decodificação e grava só os quadros escolhidos (no 8x de 60 s, 225 em vez de 3600). Em qualquer caso, cada quadro da placa é exatamente o quadro escolhido: as placas de rampa feitas antes de 09/12, que repetiam um quadro e pulavam outro a cada 6, não são reaproveitadas do cache. `freeze` e `speed` são exclusivos, e o carregamento recusa uma rampa que não cabe na duração. Para um plano contínuo, faça a imagem terminar onde começa o trecho seguinte da mesma fonte (`start` da imagem = `start` do seguinte − duração deste). Exemplo: R3, R5 e R7 de `artifacts/vertical-ad/pixel-mesmo-problema/edit.json`.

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

Valores desconhecidos, `null`, fora da faixa, `warmup` sem `"auto"`, `alpha` sem `matte` e camada com `picture.speed` (rampa) são erro no carregamento e no app. Com `picture.freeze`, a imagem do trecho congela e a camada continua andando. O `redact` vale para o quadro composto, então cobre também a camada. O primeiro trecho leva a camada no pré-roll do `intro.videoLead`; antes do início do arquivo, o primeiro quadro da camada fica parado. Mudar uma camada recodifica só a placa daquele trecho (e, com `--blocks`, só o bloco dele); o recorte automático é chaveado pelo conteúdo do bruto, pelo intervalo, pelo aquecimento e pelo modelo, então mover ou escalar a camada não recorta de novo. O recorte custa de 0,2 s (máquina parada) a 0,5 s por quadro na CPU: confira o layout com o `layout_test.py` antes do build inteiro. A conferência de legenda × rosto (`capface.py`, na prévia e no review) usa o alfa das camadas com `matte` como silhueta da pessoa, já com escala, posição e punch-in: a pele fica restrita a ela e o topo da cabeça vem do recorte. Lê só a pasta indicada ou o recorte que o build já deixou no cache; sem recorte pronto, segue pela pele, como antes, e nunca roda o RVM.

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
- **Sombra de contato.** Com `cast[].contactShadow` no documento de cena, a etapa `base` desenha sob os pés, quadro a quadro e a partir do recorte, a sombra curta que encosta nas solas (`contact_shadow.py`). `true` usa o padrão (`strength` 0.6, `direction` [0, 0.35]); `direction` [x, y], de −1 a 1, é para onde a sombra se estende na imagem: o lado contrário ao da luz. Com o campo ligado, a sombra da sala também segue os pés: ligar ou desligar refaz a sala e a placa; mudar `strength` ou `direction` refaz só a placa. Pés fora do quadro não ganham sombra.
- **Luz da sala na pessoa.** Com `cast[].relight` no documento de cena, a etapa `base` multiplica a camada com `matte`, quadro a quadro, pelo ganho RGB do manifesto do render (`scene_light.py`): ela escurece com a sala e some no apagão. O `edit.json` não tem campo novo. Se falta a medida, o build para e pede para refazer a sala. [Regras](../../../docs/index.html#cenario-3d-luz-pessoa).
- **Móvel na frente da pessoa.** Com `props[].front` no documento de cena, o manifesto do render traz uma máscara por take e a etapa `base` repõe os pixels da sala por cima da última camada com `matte` (`scene_mask.py`). O `edit.json` não tem campo novo. A máscara é conferida pelo SHA-256 e entra na chave da placa; se falta, o build para e pede para refazer a sala. No `N2` não há máscara: a pessoa sai na frente. [Regras](../../../docs/index.html#cenario-3d-frente).
- **Aproximação da câmera.** Com `rig: push-in` no documento de cena, a etapa `base` amplia a camada com `matte` e a sombra de contato em volta do centro do quadro, no passo da câmera (`scene_move.py`). O `x`, o `y` e o `scale` da camada são os do começo do movimento, e o `edit.json` não tem campo novo. A legenda não se move. [Regras](../../../docs/index.html#cenario-3d-aproximacao).
- **Fila.** O render da sala entra na fila da máquina com os tipos do Blender (`blender-preview` no N2 e no N6, `blender-cycles` no N7). O build pede a sala uma vez por execução, antes da primeira etapa de render, quando ainda não segura vaga nem assento da fila: assim a vez do Blender nunca espera atrás do próprio build. Os ganchos usam o mesmo vídeo. Sem `base` no `--stages` (só `frames` e `compose`, por exemplo), a sala é pedida do mesmo jeito antes da primeira etapa de render: as ferramentas depois do build (`color_preview.py`, `layout_test.py`) leem o vídeo da fonte. Só `words`, `overlay` e `audio` não pedem a sala. Ao cancelar o build com Ctrl+C, ele espera até 30 s o render da sala apagar os parciais e soltar a vez antes de encerrá-lo à força.
- **Saída do processo.** Não é confiável: o manifesto precisa nomear o perfil e o intervalo pedidos, o SHA-256 precisa bater com o arquivo e o ffprobe precisa contar os quadros. Código 2 do render é entrada inválida, 1 é falha de render e 130 é cancelamento (os parciais já foram apagados).
- **Crédito CC BY.** Quando a sala usa asset CC BY (decisão do usuário de 19/12: o crédito vai na descrição do post), o build tira os créditos da cena que ele mesmo validou e grava `<entrega>.creditos.txt` ao lado de cada MP4 entregue, com o aviso «! crédito pendente» (na entrega N7, «entrega N7»). O texto está pronto para colar; publicar continua sendo do usuário. Sala só de CC0 não gera arquivo. O `edit.json` não muda.
- **Plano.** `build.py --plan` mostra a sala como «confere no build» quando o vídeo existe (só o render do Cenário 3D sabe se o cache dele ainda vale) e faz a `base` depender dela quando falta.
- **Revisão.** Os trechos que mostram a sala ficam fora da mediana de cor, como tela: a luz da sala é uma escolha de visual, e a exposição dela é conferida pelas checagens do próprio Cenário 3D.
