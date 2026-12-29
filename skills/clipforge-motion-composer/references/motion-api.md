# API local de carrossel em vídeo

Conteúdo:

- [Documento mínimo](#documento-mínimo)
- [Documento v2 com cenas e trilha](#documento-v2-com-cenas-e-trilha)
- [Quadro, âncora e texto](#quadro-âncora-e-texto)
- [Cards do carrossel](#cards-do-carrossel)

A base padrão é `http://127.0.0.1:5187/api`. Os caminhos abaixo são relativos a essa base. Quando houver instâncias de teste e de trabalho abertas, confira a porta antes de editar ou criar projetos.

| Operação | Requisição |
| --- | --- |
| Encontrar o projeto | `GET /motion/projects` |
| Abrir projeto, documento, assets e job vigente | `GET /motion/projects/{projectId}` |
| Criar | `POST /motion/projects` com `name` e `document`. Para usar mídia, crie o projeto primeiro. |
| Importar mídia local | `POST /motion/projects/{projectId}/assets` multipart com o campo `file`. Use o `id` da resposta na camada visual ou na trilha. Um SVG de até 5 MB vira PNG transparente no upload, com 2048 px no lado maior, e fica como `kind: "image"`. |
| Salvar nova revisão | `PUT /motion/projects/{projectId}` com `expectedRevisionId` e o documento completo. |
| Enfileirar exportação | `POST /motion/projects/{projectId}/revisions/{revisionId}/render` sem corpo. Um job já ativo ou um MP4 concluído é reaproveitado para a mesma revisão. |
| Acompanhar ou cancelar | `GET /jobs/{jobId}` ou `POST /jobs/{jobId}/cancel` para o job solicitado. |
| Obter MP4 concluído | `GET /motion/renders/{jobId}` devolve o vídeo do carrossel inteiro. |
| Listar os cards do carrossel | `GET /motion/renders/{jobId}/cards`. Cada item traz `index`, `sceneId`, `name`, `durationFrames`, `video` e `poster`. Exports v1 e anteriores aos cards respondem 404. |
| Obter um card | `GET /motion/renders/{jobId}/cards/{index}` para o MP4 e `GET /motion/renders/{jobId}/cards/{index}/poster` para o PNG do último quadro. |
| Ver um quadro sem renderizar | `GET /motion/projects/{projectId}/revisions/{revisionId}/frames/{frame}` devolve o PNG do quadro no tamanho do documento, em poucos segundos. A revisão é imutável e o PNG fica em cache. |
| Fonte da prévia | `GET /motion/fonts/{family}` devolve o arquivo da fonte do kit, por exemplo `Exo%202`. |

Antes de exportar, confira com `frames` o primeiro e o último quadro de cada cena. O MP4 de 24 s leva alguns minutos, e o PNG de um quadro leva poucos segundos.

Use `project.revisionId` da resposta como `expectedRevisionId` e como referência do próximo render. Um HTTP 409 indica que outra revisão foi salva. Preserve a edição local, releia e reconcilie as alterações. Após uma interrupção, a consulta do projeto devolve `renderJobId` para a revisão vigente. Acompanhe o job existente e repita a solicitação apenas se o resultado pedido ainda estiver pendente e o job anterior tiver falhado ou não existir.

## Documento mínimo

O primeiro exemplo cria um cartão que entra suavemente. As posições usam pixels lógicos no quadro do documento, que sem `width` e `height` é de 1080 × 1920. `startFrame` é inclusivo e `endFrame` é exclusivo. Os quadros-chave são relativos à entrada de cada camada, começam em zero e ficam dentro de seu intervalo. A interpolação pertence ao quadro de destino.

```json
{
  "name": "Cartão animado",
  "document": {
    "contract": "clipforge.motion-document",
    "version": 1,
    "durationFrames": 180,
    "color": "bt709",
    "background": "#11182b",
    "layers": [{
      "id": "494c5660-83a0-4fa9-8944-4cc52b724204",
      "name": "Cartão",
      "kind": "shape",
      "startFrame": 24,
      "endFrame": 180,
      "width": 860,
      "height": 460,
      "fill": "#2846e8",
      "radius": 64,
      "fontSize": 88,
      "sourceStartFrame": 0,
      "keys": [
        { "frame": 0, "x": 110, "y": 790, "scale": 0.95, "opacity": 0, "easing": "linear" },
        { "frame": 20, "x": 110, "y": 690, "scale": 1, "opacity": 1, "easing": "ease-out" }
      ]
    }]
  }
}
```

Gere um UUID distinto para cada nova camada. Use `kind: "text"` com `text` e `fontSize`, ou `kind: "image"` ou `"video"` com um `assetId` do mesmo projeto. Em vídeo, `sourceStartFrame` mais a duração da camada precisa caber no arquivo. A API aceita até 900 quadros, 24 camadas e 32 quadros-chave por camada. As curvas aceitas são `linear`, `ease-out` e `ease-in-out`.

Depois do estado `completed`, confira duração e dimensões com `ffprobe` e compare os quadros relevantes com a prévia. Se uma dependência impedir o render, consulte a [documentação das composições verticais](../../../docs/index.html#composicoes-verticais).

## Documento v2 com cenas e trilha

Mantenha os campos do documento base, use `version: 2`, deixe `layers: []` na raiz e envie `scenes` com 1 a 12 itens na ordem de reprodução. Cada cena tem `id` único, `name`, `durationFrames`, `background`, `layers`, `transition` e `transitionFrames`. O total da raiz soma as durações das cenas. Os tempos das camadas são relativos à cena, e os de cada quadro-chave são relativos à camada. O limite de 24 camadas vale por cena e os IDs de camadas são únicos no documento.

Uma transição `cut` usa `transitionFrames: 0`. `fade` e `slide` aceitam de 2 até 30 quadros, com limite adicional da duração da cena. Começam no primeiro quadro da cena que entra e usam como origem o último quadro da anterior. A primeira cena parte do fundo da raiz. O efeito não muda a duração do vídeo.

Envie `audio` somente quando houver trilha, com os campos abaixo. Importe o arquivo autorizado antes de salvar o documento. MP3, WAV PCM e M4A AAC são aceitos como `kind: "audio"`. O MP4 H.264 de uma camada é apenas visual.

```json
{
  "assetId": "15a13854-0cb3-4ab0-84d7-3d60ceeec803",
  "startFrame": 0,
  "endFrame": 180,
  "sourceStartFrame": 9,
  "volume": 0.8,
  "fadeInFrames": 6,
  "fadeOutFrames": 12
}
```

O recorte da trilha deve caber na fonte. `endFrame` é exclusivo, o volume vai de 0 a 1 e a soma dos fades não excede a duração do trecho. Fora do intervalo há silêncio e o AAC é renderizado a 48 kHz até a duração exata definida pelo vídeo. A prévia usa o mesmo plano de recorte e volume. Documentos v1 omitem cenas e áudio. Eles mantêm o formato, os quadros e a saída silenciosa nas chamadas existentes.

## Quadro, âncora e texto

Estes campos são opcionais nos documentos v1 e v2. Sem eles, o render é idêntico ao das revisões anteriores. Um documento sem os campos não os grava ao ser salvo de novo.

| Campo | Onde | Valores | Sem o campo |
| --- | --- | --- | --- |
| `width` e `height` | raiz | `1080 × 1350` (feed 4:5), `1080 × 1080` (1:1) ou `1080 × 1920` (9:16). Envie os dois juntos. | 1080 × 1920 |
| `color` | raiz | `bt709`: o MP4 e os cards guardam a cor que o documento pediu, qualquer que seja | conversão anterior, em que a cor muda ao tocar |
| `anchorX` e `anchorY` | camada | de 0 a 1, em fração da largura e da altura da camada | 0 e 0: canto superior esquerdo |
| `fontFamily` | `text` e `pill` | `Arial`, `Exo 2` ou `Urbanist` | Arial |
| `fontWeight` | `text` e `pill` | de 100 a 900, de 100 em 100 | 700 |
| `align` | `text` e `pill` | `left`, `center` ou `right` | `left` |
| `color` | `pill` | cor do texto em `#rrggbb` ou `#rrggbbaa`. `fill` é o fundo. | `#ffffff` |
| `padding` | `pill` | margem lateral de 0 a 400. A vertical é a metade. | 0,6 × `fontSize` |
| `strokeColor` e `strokeWidth` | `shape` e `pill` | contorno por dentro da caixa: cor em `#rrggbb` ou `#rrggbbaa` e largura de 0 a 40 px. Envie os dois juntos. | sem contorno |
| `letterSpacing` | `text` e `pill` | espaço extra entre as letras, de −20 a 100 px | espaçamento da fonte |

Ponha `color: "bt709"` na raiz de todo documento novo. A tela e os scripts já fazem isso; a API grava o que recebe. O campo continua opcional, e um documento sem ele é válido. Num carrossel que já existe, não o acrescente por conta própria: o MP4 mudaria de cor em relação ao que foi aprovado. A prévia e os PNGs mostram a cor pedida com ou sem o campo; os MP4 ficam a até 3 níveis dela por canal com o campo.

O quadro vale para a prévia, o MP4, os cards e os PNGs de quadro. Desenhe direto nele. Os limites de posição e de tamanho das camadas não mudam com o formato.

A âncora é o ponto fixo da escala. `x` e `y` continuam marcando o canto superior esquerdo da camada sem escala, e mudar a âncora não desloca a camada na escala 1. Com `anchorX: 0.5` e `anchorY: 0.5`, um «pop» usa as mesmas coordenadas em todos os quadros-chave:

```json
"keys": [
  { "frame": 0, "x": 90, "y": 575, "scale": 0.6, "opacity": 0, "easing": "linear" },
  { "frame": 9, "x": 90, "y": 575, "scale": 1.08, "opacity": 1, "easing": "ease-out" },
  { "frame": 15, "x": 90, "y": 575, "scale": 1, "opacity": 1, "easing": "ease-in-out" }
]
```

As fontes Exo 2 e Urbanist são as dos kits em `skills/clipforge-vertical-ad/brands/*/fonts`. A prévia e o export usam os mesmos arquivos. Se faltar uma fonte, o export falha e não troca a fonte pela Arial. No tipo `text`, o alinhamento vale para cada linha dentro de `width`.

Antes do render, a API confere cada caractere das camadas `text` e `pill` em Exo 2 ou Urbanist com o mapa de caracteres do arquivo da fonte. Um caractere ausente bloqueia o export e o PNG de quadro com HTTP 400, sem criar job. A mensagem cita a camada, o caractere com o código Unicode e a fonte, por exemplo: «Render bloqueado: a camada “Selo” usa «№» (U+2116), que não existe na fonte “Urbanist”». Sem o bloqueio, o navegador desenharia só esse caractere com outra fonte. Espaços e quebras de linha não são conferidos. A Arial é fonte do sistema e fica de fora da conferência. Hoje a Urbanist não tem `№` (U+2116), e a Exo 2 não tem `→` (U+2192). Emojis não existem em nenhuma das duas.

A conferência também bloqueia os glifos que existem mas saem como outra letra. Na Urbanist do kit, `º` e `ª` são cópias do `o` e do `a` normais, sem redução nem elevação, e «5º LUGAR» sairia igual a «5o LUGAR»; a mensagem diz «que a fonte “Urbanist” desenha como «o» comum». Em Urbanist, escreva o ordinal por extenso («QUINTO LUGAR»), use só o número («TOP 5») e troque «Nº 1» por «#1» ou «número 1». Na Exo 2, `º`, `ª` e `№` têm o desenho elevado de ordinal.

O tipo `pill` desenha um fundo arredondado ajustado à largura do texto medido na fonte escolhida. Não use tabela de larguras nem forma separada. `width` limita a largura e quebra linhas longas. `align` posiciona a pílula dentro da caixa, e a pílula fica centrada na altura da caixa. `radius` igual ou maior que metade da altura forma uma pílula completa.

```json
{
  "id": "0d4f7a52-5d1e-4d0b-9a35-2f1c6b8e4a10",
  "name": "Pílula",
  "kind": "pill",
  "startFrame": 0,
  "endFrame": 90,
  "width": 900,
  "height": 200,
  "fill": "#be1622",
  "radius": 540,
  "fontSize": 96,
  "text": "PEÇA C",
  "fontFamily": "Exo 2",
  "fontWeight": 800,
  "align": "center",
  "color": "#ffffff",
  "anchorX": 0.5,
  "anchorY": 0.5,
  "sourceStartFrame": 0,
  "keys": [{ "frame": 0, "x": 90, "y": 575, "scale": 1, "opacity": 1, "easing": "linear" }]
}
```

### Cor com transparência, contorno e espaçamento

`fill` de qualquer camada, `color` da pílula e `strokeColor` aceitam `#rrggbbaa`. O último par é a opacidade, de `00` (transparente) a `ff` (opaco), como no CSS: `#ffffff33` é branco a 20 %. Na camada `text`, `fill` é a cor das letras. O `background` da raiz e das cenas continua opaco, em `#rrggbb`. A opacidade dos quadros-chave multiplica a da cor.

O contorno é desenhado por dentro da caixa da `shape` ou do fundo ajustado da `pill`, acompanhando o `radius`. A caixa não cresce e o contorno cobre a borda do preenchimento. Use `strokeWidth: 0` para desligar o contorno sem apagar a cor.

`letterSpacing` soma o valor a cada intervalo entre letras. A pílula mede o texto já espaçado e não conta espaço depois da última letra, por isso o texto continua centrado na pílula e alinhado à direita ou ao centro em `text`. Valores negativos aproximam as letras. Um sobretítulo em caixa alta espaçada usa algo entre 8 e 16 px com `fontSize` de 32 a 40.

Um card translúcido com contorno e sobretítulo espaçado, no lugar de duas formas sólidas:

```json
[
  {
    "id": "4c1f0e1a-7b55-4f0e-8e0e-6f2f1a9d2c01",
    "name": "Card de vidro",
    "kind": "shape",
    "startFrame": 0,
    "endFrame": 90,
    "width": 800,
    "height": 440,
    "fill": "#ffffff33",
    "radius": 40,
    "fontSize": 48,
    "strokeColor": "#ffffffb3",
    "strokeWidth": 6,
    "sourceStartFrame": 0,
    "keys": [{ "frame": 0, "x": 140, "y": 120, "scale": 1, "opacity": 1, "easing": "linear" }]
  },
  {
    "id": "4c1f0e1a-7b55-4f0e-8e0e-6f2f1a9d2c02",
    "name": "Sobretítulo",
    "kind": "text",
    "startFrame": 0,
    "endFrame": 90,
    "width": 800,
    "height": 60,
    "fill": "#ffffffcc",
    "radius": 0,
    "fontSize": 36,
    "text": "MANUAL DO TÉCNICO",
    "fontFamily": "Exo 2",
    "fontWeight": 600,
    "align": "center",
    "letterSpacing": 12,
    "sourceStartFrame": 0,
    "keys": [{ "frame": 0, "x": 140, "y": 170, "scale": 1, "opacity": 1, "easing": "linear" }]
  }
]
```

Os campos novos são opcionais. Uma revisão sem eles valida, grava e pinta exatamente como antes, pixel a pixel.

## Cards do carrossel

Todo export v2 grava um MP4 único com a trilha e mais um card por cena. Cada card é um MP4 H.264 sem áudio, no tamanho do quadro e com a duração exata da cena, acompanhado do PNG do último quadro. O card começa já na cena, sem a transição de entrada. Fora da transição, os quadros são iguais aos do MP4 único. Os cards são gerados na mesma passada do render. Só os quadros de transição são pintados duas vezes.

Os cards saem mudos. Para ter música no carrossel publicado, use a trilha do app ou peça um corte de áudio por card. Um job v2 concluído antes de os cards existirem é refeito na próxima solicitação de render, e o MP4 anterior continua disponível pelo job antigo.
