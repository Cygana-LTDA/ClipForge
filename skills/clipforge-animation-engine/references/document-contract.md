# Contrato do documento de animação

Conteúdo:

- [Princípios](#princípios)
- [Documento mínimo](#documento-mínimo)
- [Campos](#campos)
- [Tempo: quadros ou palavras](#tempo-quadros-ou-palavras)
- [Transição de entrada](#transição-de-entrada)
- [Props](#props)
- [Séries de dados](#séries-de-dados)
- [Como ler o resultado](#como-ler-o-resultado)
- [Códigos e como corrigir](#códigos-e-como-corrigir)

Como escrever um `clipforge.animation-document` v2 (ou v1) que passe na validação e como
corrigir cada erro. A especificação normativa está em `docs/index.html#animacao-documento` e
`docs/index.html#animacao-validacao`. O validador
em C# (`ClipForge.Core.Animation.AnimationDocumentValidator`) e o validador em
TypeScript (pacote `animation/`) dão o mesmo resultado para o mesmo documento.

## Princípios

- O documento é um objeto JSON **fechado**: propriedade desconhecida em qualquer
  nível é erro.
- `null` nunca equivale a ausência. Para usar o default de uma prop, **omita** a
  prop.
- Nada é corrigido. Valor inválido é rejeitado mesmo quando existe default.
- O documento não tem ID, revisão nem data. A API atribui `revisionId` e a data
  de criação e grava os bytes como foram enviados.
- Todo tempo é dado em **quadros** (30 por segundo) ou em **índices de palavras**
  da transcrição. Segundos só existem na revisão de transcrição.
- Texto UTF-8, até 2 MiB, sem chave repetida. Um BOM inicial é ignorado.
- Inteiros valem pelo valor: `90.0` é aceito como 90. `1e400` é erro
  (`number.not_finite`).

## Documento mínimo

```json
{
  "contract": "clipforge.animation-document",
  "version": 2,
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "brand": "pixel",
  "scenes": [
    {
      "id": "a0000000-0000-4000-8000-000000000001",
      "name": "Abertura",
      "kind": "template",
      "template": { "id": "basic.title-card", "version": 1 },
      "timing": { "durationFrames": 90 },
      "props": { "title": "Se o oceano tivesse som" }
    }
  ]
}
```

## Campos

| Campo | Regra |
|---|---|
| `contract`, `version` | `"clipforge.animation-document"` e `1`. Valor diferente encerra a validação com um único erro. |
| `width`, `height`, `fps` | `1080`, `1920` e `30`, a vertical, que é o padrão. Na v2, também `1920`, `1080` e `30`: veja [Horizontal](#horizontal). O rascunho menor é escala do render, não do documento. |
| `brand` | Slug (`^[a-z0-9]+(-[a-z0-9]+)*$`, até 64) de uma marca do manifesto. As fontes da marca precisam existir no disco com o hash do manifesto; não há fonte substituta. |
| `destination` | Opcional, só na v2: `organic` (post) ou `ad` (anúncio). Não muda o desenho nem a duração; em `ad`, o lint confere texto e legenda contra a área que nenhuma interface de anúncio cobre ([`lint.md`](lint.md)). Sem o campo, vale a régua do post. |
| `audio` | Opcional. Na v1 só aceita `narration`, obrigatória quando `audio` existe. Na v2 aceita `narration`, `music` e `sonify`, todos opcionais e independentes. |
| `audio.music`, `audio.sonify` | Só na v2. Música do catálogo de trilhas e tom que segue a linha DataSound; campos, padrões e escolha da faixa em [`audio.md`](audio.md). |
| `audio.narration` | `narrationRevisionId` e `transcriptRevisionId` (UUID) e `transcriptContentHash` (SHA-256 em hexadecimal minúsculo). A transcrição precisa ser a da narração, com o hash registrado e palavras com tempo. A narração começa no quadro 0. |
| `audio.narration.captionFixes` | Opcional, só na v2, até 6000: `{ "word": índice, "text": "…" }` ou `{ "word": índice, "hide": true }`. Muda o que as legendas escrevem, nunca o tempo nem a transcrição. `text` tem 1 a 80 caracteres, numa linha. Palavra repetida, fora da transcrição (`audio.narration.caption_fix_out_of_range`) ou item sem escolha clara (`audio.narration.caption_fix_ambiguous`) é erro. |
| `data[]` | Opcional, até 32 séries. Veja "Séries de dados". |
| `scenes[]` | 1 a 120 cenas (800 na horizontal), contíguas na ordem do array. |

UUID: formato `8-4-4-4-12` em hexadecimal, maiúsculas ou minúsculas, diferente
do UUID nulo. UUIDs são comparados sem diferenciar maiúsculas. Tamanhos de
string contam **code points** Unicode (um emoji vale 1).

### Cena

| Campo | Regra |
|---|---|
| `id` | UUID único entre as cenas. |
| `name` | 1 a 80 caracteres, não só espaços, único no documento (comparação exata). Agentes pedem ajustes pelo nome. |
| `kind` | `template` ou `layers`. |
| `template` + `props` | Só em `kind: "template"`, ambos obrigatórios. `template` é `{ "id", "version" }` e precisa existir no manifesto com o tamanho do documento em `constraints.sizes`. `props` é objeto (pode ser `{}`). |
| `layers` | 1 a 32 camadas. Obrigatório em `kind: "layers"`; na v2, opcional em `kind: "template"` ([Camadas sobre um template](#camadas-sobre-um-template)). |
| `timing` | Obrigatório: `{ "durationFrames": n }` **ou** `{ "wordStart": i, "wordEnd": j }`, este com `tailFrames` opcional na v2. |
| `transition` | Opcional; sem ela, corte seco. Na v1 só `{ "kind": "cut" }`; na v2, veja [Transição de entrada](#transição-de-entrada). |

### Camada

Todos os campos são obrigatórios: `id` (UUID único entre todas as camadas do
documento), `element` (`{ "id", "version" }`), `startFrame` (≥ 0), `endFrame`
(> `startFrame`), `z` (inteiro de −100 a 100) e `props`. Os quadros são
relativos ao início da cena e `endFrame` é exclusivo: uma camada de um quadro vai
de `n` a `n + 1`, e `endFrame` vai no máximo até a duração da cena. As camadas
são desenhadas em `z` crescente; empate segue a ordem do array.

### Camadas sobre um template

Na v2, uma cena de template aceita `layers`: nota de fonte, logotipo, legenda ou outro texto por cima, sem refazer a cena em
camadas. O template fica sempre embaixo; `z` só ordena as camadas entre si. O resto (tempo, ids, limites, erros) é igual ao de
uma cena `layers`. Exemplo: `animation/examples/template-layers-demo.json`.

## Horizontal

Só quando o pedido diz horizontal: `version` 2, `width` 1920, `height` 1080.

- Até 36 000 quadros (20 min), no total ou numa cena, e até 800 cenas. O aviso
  de 90 s do Reels não existe.
- Texto em x 96–1824 e y 56–1024; legenda em x 336–1584 e y 728–928
  (`docs/index.html#formato-video`).
- Só servem templates e elementos com 1920 × 1080 em `constraints.sizes`; o
  padrão e a faixa de cada prop são os de `formats.horizontal`, quando a entrada
  o tem (em `basic.text`, `x` 0–1920 e `y` 0–1080, com o meio da tela como
  padrão; `align` só alinha as linhas dentro do bloco. `x` é o meio do bloco, e no
  `basic.text` v2, com `anchor: "left"` ou `"right"`, passa a ser essa borda; o bloco então quebra antes da margem
  oposta). Os outros dão `constraint.size_unsupported`: ainda não têm arranjo para essa
  tela, e nenhum é esticado, cortado ou posto no meio com barras.
  Para listar os que servem: `$manifest.elements | Where-Object { $_.constraints.sizes.width -contains 1920 } | Select-Object id, version`
  (o mesmo com `templates`). O arranjo deitado de cada família está na reference dela.
- Sem `destination: "ad"` e sem overlay: os dois são da vertical.

## Tempo: quadros ou palavras

**Por quadros.** `durationFrames` de 1 a 5400 (36 000 na horizontal). A primeira cena começa no quadro 0
e cada cena começa onde a anterior termina.

**Por palavras.** `wordStart` e `wordEnd` são índices (a partir de 0) das
palavras da revisão de transcrição de `audio.narration`; `wordEnd` é inclusivo.
Exige `audio.narration`.

- Fim da cena: `max(teto(fim da palavra wordEnd), piso(início da palavra wordStart) + 1)`.
- `tailFrames` (v2, opcional, inteiro ≥ 0) soma quadros a esse fim: a imagem fica
  na tela durante a pausa da voz. A folga nunca é encurtada: se passar da primeira
  palavra da cena seguinte, o erro é o do item abaixo.
- O início da cena é o fim da anterior e **não pode passar** de
  `piso(início da palavra wordStart)`. Se passar, as cenas anteriores invadem a
  fala desta (`scene.timing.starts_after_first_word`, com o quadro máximo em
  `expected`).
- Intervalos de cenas sucessivas por palavras crescem sem sobreposição:
  `wordStart` precisa ser maior que o `wordEnd` da cena por palavras anterior.
- Palavras fora de qualquer intervalo continuam audíveis sob a cena em que caem.
  Cenas por quadros podem ficar entre cenas por palavras.

Conversão de segundos para quadros, igual em C# e JavaScript:
`µs = arredondar(segundos × 1.000.000)` (meio para cima), depois
`piso` ou `teto` de `µs × 30 / 1.000.000` em aritmética inteira. Exemplos da
transcrição de teste: a palavra que termina em 3,35 s fecha no quadro 101
(100,5 → 101); 5,00 s é exatamente o quadro 150; 8,31 s é o quadro 250.

**Duração total.** Soma das cenas de até 5400 quadros (180 s, limite do Shorts); na horizontal, 36 000.
Acima de 2700 (90 s, limite do Reels do Facebook) a validação só avisa. Com
narração, nenhuma palavra pode terminar depois do fim do documento; se só o
silêncio final do áudio passa do fim, o render corta o áudio e a validação avisa.

**Narração que cabe na cena.** Com narração, o fim de cada cena (menos a
última, que é `audio.narration.words_after_end`) não pode cair no meio de uma
palavra com mais de 3 quadros dela de cada lado
(`scene.narration.does_not_fit`, erro). Uma palavra que só raspa o corte é
aceita e aparece na legenda da cena que guarda a maior parte dela. Cenas por
palavras cabem por construção; o risco está nas cenas por `durationFrames`
entre cenas narradas.

Para escolher os índices, leia as palavras da revisão de transcrição (índice,
texto, início e fim) e converta com as fórmulas acima. A composição resolvida
devolve `words[]` com `startFrame` e `endFrame` de cada palavra.

## Transição de entrada

Só na v2, e nunca na primeira cena:

```json
"transition": { "kind": "push", "durationFrames": 12, "curve": "ease-out", "direction": "up" }
```

| Campo | Regra |
|---|---|
| `kind` | `cut` (só ele, sem mais campos), `fade`, `wipe` (descobre a cena nova), `slide` (cobre a anterior), `push` (empurra as duas) ou `zoom` (dissolve com a anterior crescendo). |
| `durationFrames` | 4 a 45, obrigatório e menor que a cena. De 8 a 14 lê bem. |
| `curve` | `linear`, `ease-in`, `ease-out` ou `ease-in-out` (padrão). |
| `direction` | Só em `wipe`, `slide` e `push`: para onde o movimento vai, `left` (padrão), `right`, `up` ou `down`. |

A transição usa os primeiros quadros da cena que entra, que já está correndo; a
anterior fica parada no último quadro, sem legenda. Tempos, palavras e áudio são
os do corte seco. Por isso, deixe o texto que importa e o evento marcado por
palavra para depois dela: o lint avisa quando não ficam
([`lint.md`](lint.md)). A última cena não tem saída.

O corte seco é a regra. Use transição quando ela conta algo (mudou o lugar, o
tempo ou o assunto), e não em toda troca.

## Props

O manifesto declara as props de cada template e elemento. Prop fora do
manifesto é `props.unknown`; obrigatória ausente é `props.required`; tipo JSON
errado (inclusive `null`) é `props.type`.

| Tipo | Valor aceito |
|---|---|
| `text` | String com `minChars` (padrão 1) a `maxChars` code points e até `maxLines` linhas (`\n` + 1). Só `\n` é aceito entre os caracteres de controle. |
| `richText` | Como `text`, com palavras-chave entre `[[` e `]]`: sem aninhar, sem `[[]]` vazio, sem `\n` dentro e sem marcador solto. Os limites contam só o texto visível (sem os marcadores). `maxKeywords` opcional. Colchete simples é texto comum; `[[ ]]` (só espaço) é aceito. |
| `number` | Número finito em `[min, max]` (intervalo fechado). |
| `integer` | Número de valor inteiro em `[min, max]`. `2.5` é `props.integer.not_integer`. |
| `boolean` | `true` ou `false` (a string `"true"` é erro). |
| `enum` | Uma das strings de `values`, exatamente. |
| `color` | `#RRGGBB` (seis dígitos) ou um token de cor da marca do documento, como `accent` ou `data.cyan`. O token passa intacto e o runtime o resolve. |
| `asset` | UUID de um asset do projeto com um dos `kinds` aceitos (`image`, `video`, `audio`, `lottie`). |
| `dataRef` | `id` de uma série de `data[]`. |
| `layerRef` | `id` de outra camada da mesma cena ([`elements-frames.md`](elements-frames.md)). |
| `track` | Valor animado: `{ "value": n }` (fixo) ou `{ "points": [{ "frame", "value", "curve" }, …] }`, em `[min, max]` em todo o caminho (`docs/index.html#animacao-documento`). Um ponto também pode dizer quando com `word`, o índice de uma palavra da narração. `repeat` repete os pontos e `wobble` faz tremer, só quando pedido. `{ "link": … }` segue o tempo ou outra camada (`docs/index.html#animacao-vinculo`). Quem usa: `motion.move` ([`elements-frames.md`](elements-frames.md)). |
| `path` | Caminho desenhado por 2 a 32 nós, em px do documento: `{ "nodes": [{ "x", "y", "in"?, "out"?, "corner"?, "id"? }, …], "closed"? }`. Forma e regras: `docs/index.html#animacao-caminho`. O `track` que o percorre aceita `"node": "<id>"` no lugar de `value`. |
| `pattern` | Regra que repete uma camada: `{ "count", "seed", "place", "time", "vary"?, "except"? }`. Quem usa: `motion.pattern` ([`elements-frames.md`](elements-frames.md)); regras: `docs/index.html#animacao-padrao`. |
| `list` | Array com `min` a `max` itens; cada item validado pelo schema `of`. Erro num item aponta o item, como `/scenes/0/props/metrics/1/title`. |
| `object` | Objeto fechado, validado como as props de primeiro nível. |

**Defaults.** Um default só preenche uma prop opcional **ausente**, e só na
composição resolvida; a revisão gravada fica como foi escrita. A aplicação é
recursiva: um objeto (presente ou default) recebe os defaults dos seus campos, e
cada item de lista também. Prop opcional sem default continua ausente. Default
de cor é sempre hex ou token base (`bg`, `fg`, `accent`, `muted`), por isso vale
em qualquer marca. Default de `track` é sempre fixo.

## Séries de dados

```json
{
  "id": "ocean-heat",
  "label": "Calor do oceano (0–2000 m)",
  "unit": "ZJ",
  "curve": "linear",
  "points": [[1960, -40.5], [1990, -10.2], [2020, 230.0]],
  "source": {
    "publisher": "NOAA National Centers for Environmental Information",
    "title": "Global Ocean Heat Content",
    "url": "https://www.ncei.noaa.gov/access/global-ocean-heat-content/",
    "accessedAt": "2026-12-10"
  }
}
```

- `id`: slug único, até 64. Se repetir, a primeira ocorrência é a que `dataRef`
  usa, e a segunda é erro.
- `label`: 1 a 80. `unit`: opcional, até 24. `curve`: `linear` (padrão) ou `step`.
- `points`: 2 a 2000 pares `[x, y]` de números finitos, com `x` estritamente
  crescente. Cada violação de `x` é um erro em `/data/i/points/k/0`, comparado ao
  ponto bem formado anterior; ponto malformado fica fora da comparação. Com fonte
  sem página (abaixo), um ponto basta.
- `source`: obrigatório. `publisher` (1 a 120), `url` (`http` ou `https`
  absoluta, até 2048, sem espaços), `accessedAt` (`AAAA-MM-DD`, data que existe
  no calendário) e `title` opcional (até 200).
- Fonte que não é página da internet (v2): no lugar de `url`, `origin` e `note` (1 a
  500). `origin: "document"` é um arquivo ou papel, e a nota diz qual e onde está;
  `origin: "calculation"` é uma conta própria, e a nota mostra a conta.
- Série sem nenhum `dataRef` gera o aviso `data.unused`.

O dado nunca é ajustado: ponto fora de ordem, repetido ou infinito é rejeitado.

## Como ler o resultado

A validação devolve `{ valid, issues[], composition }`. `valid` é falso quando há
pelo menos uma issue `error`; avisos não bloqueiam. Cada issue traz:

- `severity`: `error` ou `warning`;
- `code`: estável, listado abaixo;
- `path`: JSON Pointer (RFC 6901) no documento como foi escrito. `""` é a raiz.
  Para campo ausente, é onde ele deveria estar. `/` e `~` numa chave viram `~1`
  e `~0`;
- `message` em português e, quando ajudam, `expected`, `actual` e `hint`.

A validação junta todos os erros independentes e **suprime os dependentes**.
Corrija os erros que aparecem; novos erros podem surgir depois, quando um nó
passa a ser verificável:

- `json.*`, `contract` e `version` inválidos encerram a validação com um único erro.
- Nó com tipo errado ou ausente não recebe as checagens que dependem dele.
- Template ou elemento desconhecido suprime a validação das props e da regra de
  duração daquele nó. Tamanho não aceito não suprime nada.
- Marca desconhecida suprime a checagem de tokens de cor; hex continua conferido.
- Narração com erro torna as cenas por palavras irresolvíveis, sem erros nelas.
- Cena com erro de timing fica sem duração. Sem duração ficam de fora: camadas
  contra o fim da cena, regra de duração, início das cenas seguintes por
  palavras, duração total e fim da narração.
- Avisos só são calculados quando não há erro.

## Códigos e como corrigir

### JSON e esquema

| Código | Causa e correção |
|---|---|
| `json.invalid` | Texto não é JSON UTF-8 válido, tem surrogate isolado ou passa de 2 MiB. Envie um único objeto JSON completo, sem comentários nem vírgula sobrando. |
| `json.duplicate_key` | Chave repetida no mesmo objeto (o `path` é a chave). Deixe uma ocorrência. |
| `schema.type` | Tipo JSON errado, `null`, ou número não inteiro em campo inteiro. Veja `expected`. |
| `schema.required` | Campo obrigatório ausente. Acrescente-o no `path`. |
| `schema.unknown_property` | Campo fora do contrato, como `revisionId`, `createdAt` ou `duration` na cena. Remova-o; `expected` lista os campos aceitos. |
| `schema.string_length` | String fora do tamanho (em code points). Veja `expected`. |
| `schema.range` | Número fora do intervalo (`durationFrames`, `z`, quadros, índices). |
| `schema.format` | UUID, slug, URL, data ou SHA-256 mal formado, ou nome de cena só com espaços. |
| `schema.enum` | Valor fora do conjunto (`kind`, `curve`, `transition.kind`, `transition.curve`, `transition.direction`). |
| `schema.array_length` | Lista fora dos limites: cenas (1–120), camadas (1–32), séries (até 32), pontos (2–2000), par `[x, y]`. |
| `schema.duplicate` | ID de cena, camada ou série, ou nome de cena, repetido. O `path` é a segunda ocorrência. |
| `number.not_finite` | Número que não cabe num double finito, como `1e400`. |

### Documento e marca

| Código | Causa e correção |
|---|---|
| `document.contract_unsupported` | `contract` diferente de `clipforge.animation-document`. |
| `document.version_unsupported` | `version` diferente de 1 e 2. Escreva 2 em documentos novos; a v1 continua aceita. |
| `document.format_unsupported` | `width`, `height` ou `fps` fora de 1080, 1920 e 30 ou, na v2, 1920, 1080 e 30. |
| `document.duration_exceeded` | Total acima de 5400 quadros (36 000 na horizontal). Encurte ou remova cenas. |
| `document.duration_over_reels` (aviso) | Total acima de 2700 quadros. Só afeta o Reels do Facebook. |
| `brand.not_found` | Marca fora do manifesto; `expected` lista as marcas. |
| `brand.font_missing` | Fonte da marca ausente ou com outro hash (`actual` traz o arquivo). Restaure o kit ou troque de marca. |

### Cenas, tempo e camadas

| Código | Causa e correção |
|---|---|
| `scene.kind_field_mismatch` | `layers` numa cena de template da v1, ou `template`/`props` numa cena de camadas. Remova o campo ou troque `kind`. |
| `scene.timing.missing` | `timing` ausente ou vazio. |
| `scene.timing.ambiguous` | `durationFrames` junto com `wordStart`/`wordEnd`. Escolha um formato. |
| `scene.timing.incomplete` | Só um dos índices de palavra (o `path` aponta o que falta). |
| `scene.timing.requires_narration` | Palavras sem `audio.narration`. Declare a narração ou use `durationFrames`. |
| `scene.timing.word_out_of_range` | Índice além da última palavra (`expected` traz o intervalo). |
| `scene.timing.word_range_inverted` | `wordEnd` menor que `wordStart`. |
| `scene.timing.words_out_of_order` | `wordStart` não passa do `wordEnd` da cena por palavras anterior. |
| `scene.timing.starts_after_first_word` | As cenas anteriores terminam depois do início da primeira palavra desta. Encurte-as até o quadro de `expected`. |
| `scene.narration.does_not_fit` | "Narração não cabe na cena": o fim desta cena cai no meio de uma palavra (mais de 3 quadros dela de cada lado do corte). `expected` traz a palavra e os quadros dela; `actual`, o quadro do corte. Termine a cena antes da palavra ou depois dela (ajuste `durationFrames`), inclua a palavra no intervalo (`wordEnd`) ou passe a cena para timing por palavras. |
| `duration_rule.violation` | Duração fora da `durationRule` do template ou elemento. Veja `expected`. |
| `template.frame_beyond_scene` | Uma prop de quadro contado do início da cena (`revealAt`, `stampAt`, os `at` da Curiosidade, o `from` dos passos da Lousa dev) cai no último quadro da cena ou depois, com o padrão aplicado: aquilo nunca apareceria. `expected.max` é o último quadro aceito. Diminua o valor ou alongue a cena. |
| `props.tex.invalid` | TeX fora da lista aceita numa fórmula. A mensagem traz a posição do trecho recusado; a lista e as trocas comuns estão em [`elements-formula.md`](elements-formula.md). |
| `template.not_found`, `element.not_found` | `id` fora do manifesto; `expected` lista os ids. |
| `template.version_not_found`, `element.version_not_found` | O `id` existe, a versão não; `expected` lista as versões. |
| `constraint.size_unsupported` | Template ou elemento sem o tamanho do documento, ou `destination: "ad"` na horizontal. Escolha um que declare o tamanho, ou faça a peça no outro formato. |
| `layer.frames_inverted` | `endFrame` ≤ `startFrame`. |
| `layer.outside_scene` | `endFrame` além da duração da cena (`expected.max`). |

**Regras de duração** (`durationRule` do manifesto):

| `kind` | Exigência |
|---|---|
| `fixed` | `durationFrames` igual a `frames`; palavras não são aceitas. |
| `range` | Duração resolvida entre `minFrames` e `maxFrames`. |
| `perItem` | Com `n` itens na lista `itemsProp`, duração entre `n × minFramesPerItem` e `n × maxFramesPerItem`. |
| `fromWords` | Cena com timing por palavras. Num elemento, exige `audio.narration`. |

Numa camada, a regra vale para `endFrame − startFrame`, é conferida mesmo quando
a duração da cena é desconhecida e o erro aponta `…/layers/j/endFrame`; só
`fromWords` sem narração aponta a camada (`…/layers/j`). Numa cena, o erro aponta
`timing/durationFrames` (cena por quadros) ou `timing` (cena por palavras, inclusive
`fixed` com palavras).

### Props

| Código | Causa e correção |
|---|---|
| `props.unknown` | Prop ou campo de `object` fora do manifesto; `expected` lista as aceitas. |
| `props.required` | Prop obrigatória ausente. |
| `props.type` | Tipo JSON incompatível, inclusive `null`. Para usar o default, omita a prop. |
| `props.text.too_long`, `props.text.too_short` | Caracteres visíveis fora de `minChars`…`maxChars`. |
| `props.text.too_many_lines` | Mais linhas que `maxLines`. |
| `props.text.invalid_char` | Caractere de controle diferente de `\n` (tabulação, `\r`). |
| `props.rich_text.markup` | Marcação `[[ ]]` inválida: aninhada, vazia, com `\n` ou sem par. |
| `props.rich_text.too_many_keywords` | Mais palavras-chave que `maxKeywords`. |
| `props.number.out_of_range` | `number` ou `integer` fora de `min`…`max`. |
| `props.integer.not_integer` | Valor com parte fracionária numa prop inteira. |
| `props.enum.invalid` | Valor fora de `values`. |
| `props.color.invalid` | Nem `#RRGGBB` nem token bem formado (`#FFF` é inválido). |
| `props.color.unknown_token` | Token fora das cores da marca; `expected` lista os tokens. |
| `props.asset.not_found` | Asset fora do projeto. Importe-o e use o UUID devolvido. |
| `props.asset.kind_not_allowed` | Asset de tipo não aceito pela prop, ou asset `lottie` num documento v1 (use `version: 2`). |
| `props.data_ref.not_found` | Série inexistente em `data[]`. |
| `props.shots.start_missing` | Tomada de uma sala, depois da primeira, sem `at` nem `atWord`. Escreva um dos dois. |
| `props.layer_ref.not_found` | O id não é o de outra camada da cena (não existe, é de outra cena ou é o da própria camada). |
| `props.layer_ref.cycle` | Camadas que se hospedam em círculo e estão na tela juntas; nenhuma apareceria. Aponte outra camada ou separe os trechos no tempo. |
| `props.squash.unsupported` | `squash` fora do caso dele: ícone que cai com `bounce` em `y`, sem repetição, com `pivotY` na base. |
| `props.layer_ref.ground` | `motion.move`, `motion.path` ou `map.route` apontando a camada de fundo. Mova as outras camadas e deixe o fundo como camada comum. |
| `props.layer_ref.interval` | Camada de um grupo (`motion.move` v3) fora do tempo dele. Encurte a camada ou alongue o grupo. |
| `props.layer_ref.owner` | Camada de um grupo que está duas vezes na lista ou que outro elemento também leva. Deixe um dono só; para dois movimentos, ponha um grupo dentro do outro. |
| `track.link` | Vínculo com campo errado, com `of` que não é outra camada da cena, com `prop` que ela não tem animada (a mensagem lista as que existem) ou que pede o lugar de uma camada dentro de quem não diz onde a desenha. Siga o elemento de fora. |
| `track.link_circle` | O valor depende dele mesmo, às vezes por quem leva a camada. Siga outra coisa, ou tire a camada do grupo que a segue. |
| `pattern.*` | Regra de `motion.pattern` errada; a mensagem diz o campo. `pattern.content`: a camada não pode ser repetida. `pattern.time`: o atraso ou a volta não cabem na duração da camada. `pattern.count`: mais de 120 cópias na cena. |
| `props.list.length` | Quantidade de itens fora de `min`…`max`. |

### Dados e narração

| Código | Causa e correção |
|---|---|
| `data.x_not_increasing` | `x` menor ou igual ao do ponto válido anterior. Ordene e remova repetidos. |
| `data.unused` (aviso) | Série sem nenhum `dataRef`. |
| `audio.narration.not_found` | Narração fora do projeto. |
| `audio.narration.transcript_missing` | A narração existe, mas o áudio dela ainda não foi transcrito (sem `expected`). Transcreva o WAV da narração ou use `durationFrames`. |
| `audio.narration.transcript_mismatch` | A transcrição não é a vinculada à narração; `expected` traz a correta. |
| `audio.narration.transcript_not_found` | Revisão de transcrição indisponível. Transcreva o áudio da narração. |
| `audio.narration.transcript_hash_mismatch` | Hash diferente do registrado; `expected` traz o hash. Releia a transcrição e confira os índices. |
| `audio.narration.transcript_incompatible` | Transcrição sem palavras com tempo. |
| `audio.narration.words_after_end` | Alguma palavra termina depois do fim; `expected` é o total mínimo de quadros. |
| `audio.narration.trailing_cut` (aviso) | Só o silêncio final do áudio passa do fim e será cortado. |
| `transition.first_scene` | A primeira cena não tem de onde vir: tire `transition` dela. |
| `transition.too_long` | A transição dura a cena inteira ou mais. Encurte-a ou alongue a cena: ela precisa de pelo menos um quadro sozinha. |
| `text.reading_speed` (aviso) | Mais de 10 palavras por segundo de texto **novo** nos `text` e `richText` (com defaults, separados por espaço) de uma cena de template (`…/props`) ou de uma camada (`…/layers/j/props`). Um valor idêntico a um da cena anterior (suas props ou qualquer camada dela) não conta de novo, e um valor repetido nas mesmas props conta uma vez; compara o valor inteiro, sem distinguir nada (maiúsculas e espaços importam), e só a cena imediatamente anterior desconta. |

As checagens da narração param na primeira falha, nesta ordem: `not_found`,
`transcript_missing`, `transcript_mismatch`, `transcript_not_found`,
`transcript_hash_mismatch`, `transcript_incompatible`. Corrija uma e valide de
novo para ver a seguinte.

### Música e Sonify (v2)

| Código | Causa e correção |
|---|---|
| `schema.unknown_property` em `/audio/music` ou `/audio/sonify` | O documento é v1. Mude `version` para 2. |
| `audio.music.track_not_found` | `trackId` fora do catálogo; `expected` lista as faixas aplicáveis. |
| `audio.music.track_unavailable` | Faixa sem arquivo ou sem nota de licença. Escolha outra ou registre a licença no catálogo. |
| `audio.music.start_after_end` | `startSeconds` igual ou depois do fim da faixa. Diminua. |
| `audio.music.ends_early` (aviso) | A faixa acaba antes do documento e o fim fica sem música. Use faixa mais longa ou `startSeconds` menor. |
| `audio.sonify.frequency_range_inverted` | `maxHz` menor ou igual a `minHz` (com os padrões 220 e 880 aplicados). |
| `audio.sonify.scene_invalid` | Item de `audio.sonify.scenes` que não é o id de uma cena `data-sound.*`, ou cena repetida. |
| `audio.sonify.no_data_scenes` (aviso) | Sonify ligado sem cena DataSound: não haverá som. |
| `schema.range`, `schema.enum`, `schema.type`, `schema.required` em `/audio/music/…` ou `/audio/sonify/…` | Campo fora dos limites de [`audio.md`](audio.md). Erro de campo em `music` suprime as checagens do catálogo. |

As checagens da música contra o catálogo param na primeira falha, nesta ordem:
`track_not_found`, `track_unavailable`, `start_after_end`. Erro em `music` ou
`sonify` não invalida a narração. Na v2, `audio` sem `narration` é válido, mas
cena por palavras continua exigindo narração
(`scene.timing.requires_narration`).

Os códigos `manifest.*` descrevem defeitos do manifesto gerado pelo pacote, não
do documento, e os códigos `lint.*` vêm do lint de layout que roda no navegador.
