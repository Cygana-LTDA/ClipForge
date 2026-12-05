# API local de carrossel em vídeo

A base padrão é `http://127.0.0.1:5187/api`. Os caminhos abaixo são relativos a essa base. Quando houver instâncias de teste e de trabalho abertas, confira a porta antes de editar ou criar projetos.

| Operação | Requisição |
| --- | --- |
| Encontrar o projeto | `GET /motion/projects` |
| Abrir projeto, documento, assets e job vigente | `GET /motion/projects/{projectId}` |
| Criar | `POST /motion/projects` com `name` e `document`. Para usar mídia, crie o projeto primeiro. |
| Importar mídia local | `POST /motion/projects/{projectId}/assets` multipart com o campo `file`. Use o `id` da resposta na camada visual ou na trilha. |
| Salvar nova revisão | `PUT /motion/projects/{projectId}` com `expectedRevisionId` e o documento completo. |
| Enfileirar exportação | `POST /motion/projects/{projectId}/revisions/{revisionId}/render` sem corpo. Um job já ativo ou um MP4 concluído é reaproveitado para a mesma revisão. |
| Acompanhar ou cancelar | `GET /jobs/{jobId}` ou `POST /jobs/{jobId}/cancel` para o job solicitado. |
| Obter MP4 concluído | `GET /motion/renders/{jobId}`. |

Use `project.revisionId` da resposta como `expectedRevisionId` e como referência do próximo render. Um HTTP 409 indica que outra revisão foi salva. Preserve a edição local, releia e reconcilie as alterações. Após uma interrupção, a consulta do projeto devolve `renderJobId` para a revisão vigente. Acompanhe o job existente e repita a solicitação apenas se o resultado pedido ainda estiver pendente e o job anterior tiver falhado ou não existir.

## Documento mínimo

O primeiro exemplo cria um cartão que entra suavemente. As posições usam pixels lógicos no canvas de 1080 × 1920. `startFrame` é inclusivo e `endFrame` é exclusivo. Os quadros-chave são relativos à entrada de cada camada, começam em zero e ficam dentro de seu intervalo. A interpolação pertence ao quadro de destino.

```json
{
  "name": "Cartão animado",
  "document": {
    "contract": "clipforge.motion-document",
    "version": 1,
    "durationFrames": 180,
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
