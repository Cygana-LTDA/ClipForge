# API local de composições verticais

A base padrão é `http://127.0.0.1:5187/api`. Os caminhos abaixo são relativos a essa base. Quando houver instâncias de teste e de trabalho abertas, confira a porta antes de editar ou criar projetos.

| Operação | Requisição |
| --- | --- |
| Encontrar o projeto | `GET /motion/projects` |
| Abrir projeto, documento, assets e job vigente | `GET /motion/projects/{projectId}` |
| Criar | `POST /motion/projects` com `name` e `document`. Para usar mídia, crie o projeto primeiro. |
| Importar arquivo visual | `POST /motion/projects/{projectId}/assets` multipart com o campo `file`. Use o `id` da resposta na camada. |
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
