# Timeline narrativa pela API local

As rotas começam em `http://127.0.0.1:5187/api/production-projects/{id}/timeline`, chamada de `T`. Confirme a instância em uso e mantenha os testes em sandbox.

| Método e rota | Operação |
| --- | --- |
| GET `T` | Lê a revisão vigente, as saídas, as faixas históricas, a auditoria e os bloqueios. |
| GET `T/template` | Deriva um documento inicial a partir da narração e das escolhas visuais vigentes. |
| GET `T/revisions/{id}` | Lê documento e intervalos em frames daquela revisão. |
| GET `T/revisions/{id}/document` | Exporta o contrato `clipforge.timeline-document` versão 1. |
| POST `T/revisions` | Salva `{ expectedRevisionId, document, actor }` com `Idempotency-Key`. Use `null` apenas quando ainda não existe revisão. |
| POST `T/music` | Rota descontinuada. Responde HTTP 410 sem gravar dados. |

O novo documento preserva `narrationRevisionId`, ordem e `paragraphId`, além da seleção humana de asset. Recortes usam `{ x, y, width, height }` normalizados na origem. Para imagem, use `imageMotion` entre `none`, `zoom-in`, `zoom-out`, `pan-left` e `pan-right`. Para vídeo, use `imageMotion: "none"` e ajuste `sourceInMilliseconds`, o ponto do arquivo em que a cena começa; o mesmo asset pode servir a várias cenas. O som do vídeo é ignorado, e um vídeo mais curto que a cena segura o último quadro. Keyframes com `frame`, `x`, `y` e `scale` começam no frame zero, substituem o movimento da imagem e são interpolados. Uma transição `cut` exige zero frames. `dip` reduz a imagem para preto nas bordas da cena e preserva a duração. Execute os testes de contrato do Core para exemplos e limites.

Em novas revisões, envie `music: null`. O render preserva a faixa nas revisões históricas. O renderer deriva a duração real da narração e insere os intervalos de silêncio aprovados. A UI e o renderer ancoram as legendas no intervalo da fala de cada parágrafo.

## Exemplo comentado

```powershell
$timelineApi = 'http://127.0.0.1:5187/api'
$projectId = '<id da produção local>'
$timeline = "$timelineApi/production-projects/$projectId/timeline"
$state = Invoke-RestMethod $timeline
$template = Invoke-RestMethod "$timeline/template"
$document = if ($state.currentRevision -and $state.blockers.Count -eq 0) { $state.currentRevision.document } else { $template.document }
$document.scenes[0].keyframes = @(@{ frame = 0; x = 0.5; y = 0.5; scale = 1.1 })
$key = [guid]::NewGuid().ToString()
$command = @{
  expectedRevisionId = $state.currentRevisionId
  document = $document
  actor = @{ requestId = $key; agentRunId = [guid]::NewGuid().ToString(); skill = 'clipforge-timeline-editor'; skillVersion = '1.1.0' }
} | ConvertTo-Json -Depth 12 -Compress
```

Em `dry-run`, confira o objeto e os bloqueios e encerre. Se houver autorização para gravar, envie o comando a `"$timeline/revisions"` com `Invoke-RestMethod -Method Post -ContentType 'application/json' -Headers @{ 'Idempotency-Key' = $key } -Body $command`. Consulte `$timeline` e confirme `currentRevisionId` e a operação `create_timeline_revision` no histórico antes de avançar.
