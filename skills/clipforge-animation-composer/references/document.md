# Do template ao documento

Conteúdo:

- [Escolher o template](#escolher-o-template)
- [Versões que dão mais escolha](#versões-que-dão-mais-escolha)
- [Montar o documento](#montar-o-documento)
- [Tropeços já vistos](#tropeços-já-vistos)
- [Documento a partir de código](#documento-a-partir-de-código)
- [Dados de séries (resumo)](#dados-de-séries-resumo)

O contrato completo, as props de cada template e os códigos de erro estão na
Skill do motor ([`document-contract.md`](../../clipforge-animation-engine/references/document-contract.md),
[`package-and-templates.md`](../../clipforge-animation-engine/references/package-and-templates.md)
e as referências `template-*.md`/`elements-*.md`). Esta página diz **como decidir**
e lista os tropeços reais das peças já feitas.

## Escolher o template

1. Leia `GET /manifest` (templates e elementos com `durationRule`, schema das
   props e limites de `maxChars`/`maxLines`) e o `templates[]` do guia da marca
   (“quando usar”). **Só existe o que está no manifesto**: template, versão ou
   prop fora dele é erro.
2. Prefira o template que **já faz** o que a cena pede (gancho → revelação,
   mito × verdade, contador, comparação de mapas, tabela de specs…). Para
   combinar de outro jeito, use uma cena de camadas (`kind: "layers"`) com os
   elementos do catálogo.
3. Nada serve? **Não force** e não invente prop. Duas saídas, nesta ordem:
   reaproveitar uma cena de camadas; se ainda faltar, o guia
   [`new-template.md`](../../clipforge-animation-engine/references/new-template.md)
   (scaffold `npm run new`, manifesto, determinismo, lint, quadros dourados,
   revisão no Git). Isso é mudança de código no repositório, feita por quem
   tem acesso a ele, e entra na narrativa que o usuário aprova. Criar template
   só quando a história pede; qualidade acima de volume.
4. Cores e fontes só por **token** da marca do documento (`accent`, `problem`,
   `data.cyan`…), nunca hex solto quando um token serve. O guia explica o papel
   de cada um (por exemplo, qual cor não serve em texto pequeno).

## Versões que dão mais escolha

Um template ou elemento pode ter várias versões; todas continuam válidas, e a peça
usa a que serve ao estilo do canal. Documento salvo fica na versão dele. O que as
novas acrescentam, para você escolher:

| Entrada | O que dá para escolher |
|---|---|
| `text.caption` v5 e v6 | `blocks` diz onde a legenda quebra e `keywordColor`, a cor do destaque; sem ela, vale a cor da marca. Valem também na legenda dos templates abaixo. |
| `text.caption` v7 | Sobre imagem clara, `over: "light"` usa as cores da marca que se leem nela; `bandColor` põe uma faixa atrás; `fromWord` e `toWord` limitam as palavras. Também na versão mais nova de cada template. |
| `story.*` v2, `keyword-pill.scene` v2, `curiosity.scene` v2, `dev-board.scene` v2 e v3, `flow.handoff` v2 e v3, `tech-stage.scene` v3 | O destaque segue a cor da marca. O amarelo com preto da versão anterior continua possível, por prop. |
| `text.title-band` v2 | A faixa segue a marca, então `textColor` é obrigatória. |
| `scene.support-desk` v4 | `area: "ad"` afasta a câmera e deixa o HD e o notebook na área que nenhum anúncio cobre. |
| `scene.light-studio` v3 | O bloco de recados inteiro dentro da margem conservadora. |

Peça que também roda como anúncio: `"destination": "ad"` no documento faz o lint
avisar texto e legenda fora da área livre dos anúncios. Não muda o desenho.

## Montar o documento

- `clipforge.animation-document` **v2**, 1080 × 1920 ou 1920 × 1080 a 30 fps, `brand` do
  guia que você leu.
- `audio.narration`: o bloco `work/audio-narration.json` (`narrationRevisionId`,
  `transcriptRevisionId`, `transcriptContentHash`). Copie os três sem mudar; `captionFixes`
  você pode [completar ou apagar](narration.md#corrigir-o-que-a-legenda-escreve).
- Uma cena por cena da narrativa, **com o mesmo `name`** (UUID novo e único em
  `id`).
- `timing`: `wordStart`/`wordEnd` do `composer.py align` conferidos contra
  `words`, com `tailFrames` se a imagem deve ficar durante a pausa; a última cena, `durationFrames` (veja
  [`narration.md`](narration.md#escolher-wordstart-e-wordend-por-cena)). Cena
  por `durationFrames` entre cenas narradas precisa terminar fora de uma
  palavra (`scene.narration.does_not_fit`).
- Quadros de evento (`stampAt`, `revealAt`, `at`, `from`) contam **desde o início
  da cena** e precisam ficar antes do último quadro dela
  (`template.frame_beyond_scene`). Posicione-os no quadro de início da palavra
  que os motiva.
- Legenda: `caption.mode` (`punch`, `pill`, `progressive`, `minimal`), `y` e
  `keywords` (índices **absolutos** da transcrição), se o estilo destacar palavras.
  Referência: [`captions.md`](../../clipforge-animation-engine/references/captions.md).
  Para saber em que quadro cai cada frase e gesto e que área está livre para a
  legenda: `npm run moments -- <doc>.json --areas`, em `animation/`.
- **Números** na tela vêm de uma série em `data[]` (templates de dados e de
  mapas) com `source` (publicador, URL, `accessedAt`; ou, sem página na internet,
  [`origin` e `note`](narrative-method.md#fonte-que-não-é-página-da-internet)), ou, em templates de
  texto, de um fato da narrativa com fonte citada na própria cena. A série nunca
  é “ajustada”: fora de ordem ou repetida é rejeitada.
- Texto: UTF-8, sem `null` (omita a prop para usar o default), sem propriedade
  desconhecida. O documento é gravado **como foi escrito**: não o reformate entre
  a validação e a gravação.
- A duração é do estilo; a validação avisa acima de 90 s e recusa acima de
  180 s. Na horizontal não há aviso, e o limite é 20 min.

## Tropeços já vistos

| Sintoma | Causa e saída |
|---|---|
| `lint.safe_area.minimum` num carimbo (`VERDADE`) em `/scenes/N/props/stampAt` | Não precisa mais mover o `stampAt`: o lint ignora a amostra de entrada que encolhe (texto que entra maior e assenta em até 15 quadros, amostra a até 12 quadros do primeiro quadro visível). O texto assentado ainda é medido: se o erro persistir, o carimbo assentado está fora da área e o problema é o texto (encurte). Veja `lint.md` (entrada que encolhe). |
| Legenda `punch` encostando na explicação ou no texto da cena | A legenda fica em `y` ~1490 (`punch`; o limite conservador é y 1460) e o texto do template termina perto de y 1420. Encurte a explicação (uma ou duas linhas) e olhe a prévia da cena. |
| Palavra solta numa linha (“km” sozinho) | Os templates de história quebram o texto pela largura; um `\n` na prop **não** garante a quebra. Reescreva o texto mais curto ou mude a palavra. |
| `scene.narration.does_not_fit` | O fim da cena por `durationFrames` cai dentro de uma palavra. Use `wordStart`/`wordEnd` ou mova o corte para uma pausa. |
| `scene.timing.starts_after_first_word` | As cenas anteriores terminam depois do início da primeira palavra desta: encurte-as até o quadro de `expected`. |
| `audio.narration.trailing_cut` (aviso) | O áudio passa do fim: estenda a última cena (`durationFrames`). |
| `audio.narration.transcript_hash_mismatch` | O hash do bloco não é o da transcrição; use o do `audio-narration.json` (ou o `expected` do erro). |
| `lint.static_segment` | Mais de 3 s sem mudança visual: encurte a cena ou faça algo entrar, crescer ou trocar. |
| `lint.safe_area.conservative` na legenda | A área conservadora é a zona orgânica: texto `critical` até y 1380 e legenda até y 1460 (base 460). Uma legenda em y ~1490 ainda avisa: suba-a até y 1460 sem pisar no conteúdo, ou mantenha e explique o aviso no relatório. A mínima (y ≤ 1580) nunca pode ser violada. |
| Nome de cena repetido | `schema.duplicate`: os nomes são únicos, pois são a chave dos ajustes. |
| Whisper escreve o número com dígitos | Aceito, ou troque em [`captionFixes`](narration.md#corrigir-o-que-a-legenda-escreve). |

## Documento a partir de código

Numa peça com muitas cenas (ou que será ajustada várias vezes), escreva o
documento como **código**, não à mão: um script `build_document.py` que lê o
que já existe e escreve `document.json`. Foi o que a peça Lotus Squad 01 fez
(5 revisões, nenhuma edição manual do JSON).

- **Entradas**: `transcript.json` (`composer.load_transcript`), `align.json`
  (`composer.py align`: `wordStart`/`wordEnd` por cena, `tailFrames`, ou `durationFrames` na cena sem fala), `audio-narration.json`
  e o `composer-state.json` (os `assetId` de `composer.py asset`).
- **Índices por texto**: uma função `w(cena, "palavra", n=0)` devolve o índice
  absoluto da palavra dentro da faixa da cena (comparação sem acento nem
  maiúscula) e falha com a lista de palavras se não achar. Nunca digite um
  índice: se a narração mudar, o script acompanha.
- **Cenas como tabela**: uma linha por cena (nome, fase ou template, props,
  palavras-chave da legenda). Ajustar uma cena é mudar uma linha; combine com
  `save --only-scene "<nome>"` e `diff` para provar que só ela mudou. Confira
  `align[i]["name"] == nome` para o script falhar se a narrativa mudar.
- **Tempo**: `wordStart`/`wordEnd` em toda cena menos a última; a última usa
  `durationFrames` (fim do áudio + cartão final − fim da cena anterior), com as
  regras de quadro de `composer.py` (`word_end_frame`, `FPS`).
- **Props só do que aparece**: o `text.reading_speed` conta todo texto das
  props, mostrado ou não (o que repete igual da cena anterior não conta de novo); num template de palco persistente passe a cada cena
  só as props da fase (e das anteriores, para a continuidade no corte).
- UUIDs de cena fixos e derivados do índice, para a revisão seguinte manter
  os mesmos ids.

Exemplo completo, versionado: `examples/build_document_lotus01.py` (a peça
Lotus Squad 01 da F6, template `flow.handoff`). Copie-o para a pasta `work/`
da peça nova (dentro do repositório) e troque `SCENES` e as props; ele acha o
`scripts/composer.py` desta Skill sozinho. Rodado na pasta `work/` da peça
Lotus, ele regera o documento aprovado byte a byte. Uso: `python build_document_lotus01.py <pasta-work> [--music TRACK_ID]`.

## Dados de séries (resumo)

Para gráficos, contadores e mapas, escreva `data[]` e aponte as props `dataRef`
para o `id` da série. Cada série: `id` (slug), `label`, `unit`, `curve`, `points`
(`[x, y]`, `x` estritamente crescente) e `source` obrigatório com URL aberta por
você e data de acesso. Não use números de memória: abra a fonte, copie o
valor com a unidade e a data. Se a fonte não abre, a cena não tem número.
Detalhes: [`elements-data.md`](../../clipforge-animation-engine/references/elements-data.md),
[`template-maps.md`](../../clipforge-animation-engine/references/template-maps.md).
