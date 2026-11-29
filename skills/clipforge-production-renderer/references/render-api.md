# API de renderização narrativa

Use `http://127.0.0.1:5187/api` por padrão e confira a origem da instância. As rotas abaixo começam em `/production-projects/{id}/timeline`, chamada de `T` neste documento.

| Método e rota | Operação |
| --- | --- |
| GET `T` | Lê revisões, jobs, saídas, bloqueios e auditoria. |
| GET `T/revisions/{revisionId}` | Lê as escolhas e os intervalos derivados de uma revisão imutável. |
| POST `T/jobs?dryRun=true` | Valida revisão e modo, informa total de cenas e frames e encerra sem enfileirar. |
| POST `T/jobs` | Persiste e agenda o job da revisão exata. |
| GET `/jobs/{jobId}` | Lê progresso e resultado. |
| POST `/jobs/{jobId}/cancel` | Solicita cancelamento do job exato. Leia o estado depois. |
| GET `T/outputs/{outputId}/video` | Reproduz o MP4 ou o lê por intervalos. O ETag identifica o SHA-256 da saída. |
| POST `T/outputs/{outputId}/review` | Decisão humana confirmada sobre o vídeo final vigente. A Skill entrega o controle neste ponto. |

```powershell
$narrativeApi = 'http://127.0.0.1:5187/api'
$projectId = '<id da produção>'
$timeline = "$narrativeApi/production-projects/$projectId/timeline"
$state = Invoke-RestMethod $timeline
$key = [guid]::NewGuid().ToString()
$body = @{
  revisionId = $state.currentRevisionId
  mode = 'preview'
  actor = @{ requestId = $key; agentRunId = [guid]::NewGuid().ToString(); skill = 'clipforge-production-renderer'; skillVersion = '1.0.0' }
} | ConvertTo-Json -Depth 6 -Compress
Invoke-RestMethod "$timeline/jobs?dryRun=true" -Method Post -ContentType 'application/json' -Body $body
```

Se a execução foi autorizada, preserve `$key` e `$body`. Envie o mesmo corpo para `"$timeline/jobs"` com `-Headers @{ 'Idempotency-Key' = $key }`, consulte o estado e confirme o `requestId` e o ID do job na auditoria. Para `final`, preserve o ID da revisão, gere nova chave e atualize o ator e o campo `mode`. Acompanhe `jobs` e `outputs` a partir do ID, inclusive após reiniciar a API.

## Paridade e retomada

- A prévia de 960×540 e o final de 1920×1080 usam as mesmas cenas compostas a 30 fps. A trilha de voz e música usa o mesmo mix nas duas entregas.
- A duração da cena vem das amostras medidas do WAV de narração aprovado e da pausa registrada. A quantização preserva a fala completa com até um frame de margem por cena. A legenda aparece durante a fala do parágrafo e sai durante a pausa. A API oferece granularidade por parágrafo.
- O cache de cada cena usa os hashes das entradas, o texto, os frames e as escolhas visuais. Uma alteração em outra cena conserva a composição idêntica. O renderer valida codec, dimensões, número de frames, duração e decodificação do MP4 antes de registrar a saída. Alteração em bytes arquivados deve ser tratada na cópia local antes de repetir o job.
- Em Windows, indexação ou sincronização de arquivos pode reter a pasta temporária por instantes. A publicação tenta novamente a troca atômica por um intervalo curto. Se o bloqueio persistir, libere a pasta e solicite novo job para a mesma revisão. As cenas já publicadas permanecem disponíveis para reuso.
- Reproduza os cenários com FFmpeg instalado usando `dotnet test backend/tests/ClipForge.Api.Tests/ClipForge.Api.Tests.csproj --filter FullyQualifiedName~NarrativeRendererTests`. Os testes criam a mídia sintética em diretório temporário, exercitam cancelamento, reutilização, comparação de frames, posição e mix de áudio e detecção de hash divergente.
