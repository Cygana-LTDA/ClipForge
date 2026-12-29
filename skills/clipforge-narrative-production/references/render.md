# Render: prévia e vídeo final

Conteúdo: [Pedir e acompanhar](#pedir-e-acompanhar) · [Rotas](#rotas) · [Paridade e retomada](#paridade-e-retomada)

## Pedir e acompanhar

1. Leia a timeline e resolva `currentRevisionId` e o hash do documento. Com bloqueio de roteiro, narração ou material, peça a ação que o estado indica.
2. Simule com `{ revisionId, mode, actor }`: a resposta diz o total de cenas e a duração em quadros.
3. Agende `preview`, `final` ou os dois para a mesma revisão, confira o job e a revisão na auditoria e acompanhe pelo ID ([operar pela API](operacao.md)). Falha ou cancelamento nunca vira render de outra revisão em silêncio.
4. No fim, confira `outputId`, revisão, dimensões, duração em quadros e SHA-256, e veja o vídeo em `outputs/{outputId}/video` ou em **Timeline narrativa**.
5. Entregue o vídeo final exato para a pessoa aprovar ou rejeitar. Só o final da revisão vigente recebe essa decisão, e aprová-lo libera o pacote local. Prévia nunca conta como final.

No relatório, inclua jobs, saídas, modos e quantas cenas foram reaproveitadas.

## Rotas

`T` é `/production-projects/{id}/timeline`.

| Método e rota | Operação |
| --- | --- |
| GET `T` | Lê revisões, jobs, saídas, bloqueios e auditoria. |
| GET `T/revisions/{revisionId}` | Lê as escolhas e os intervalos derivados de uma revisão imutável. |
| POST `T/jobs?dryRun=true` | Valida revisão e modo, informa total de cenas e frames e encerra sem enfileirar. |
| POST `T/jobs` | Persiste e agenda o job da revisão exata. |
| GET `/jobs/{jobId}` | Lê progresso e resultado. |
| POST `/jobs/{jobId}/cancel` | Solicita cancelamento do job exato. Leia o estado depois. |
| GET `T/outputs/{outputId}/video` | Reproduz o MP4 ou o lê por intervalos. O ETag identifica o SHA-256 da saída. |
| POST `T/outputs/{outputId}/review` | Decisão humana confirmada sobre o vídeo final vigente. O agente para neste ponto. |

```powershell
# $api, $key, $actor e $headers: operacao.md
$timeline = "$api/production-projects/<id da produção>/timeline"
$state = Invoke-RestMethod $timeline
$body = @{
  revisionId = $state.currentRevisionId
  mode = 'preview'
  actor = $actor
} | ConvertTo-Json -Depth 6 -Compress
Invoke-RestMethod "$timeline/jobs?dryRun=true" -Method Post -ContentType 'application/json' -Body $body
```

Com autorização, envie o mesmo corpo para `"$timeline/jobs"` com `-Headers $headers`. Para `final`, preserve o ID da revisão, gere nova chave e atualize o ator e o campo `mode`. Acompanhe `jobs` e `outputs` a partir do ID, inclusive após reiniciar a API.

## Paridade e retomada

- A prévia de 960×540 e o final de 1920×1080 usam as mesmas cenas compostas a 30 fps. O som é o mesmo nas duas: a narração. Só uma revisão antiga que já tinha faixa toca música também ([regra](montagem.md#rotas)).
- A duração da cena vem das amostras medidas do WAV de narração aprovado e da pausa registrada. A quantização preserva a fala completa com até um frame de margem por cena. A legenda aparece durante a fala do parágrafo e sai durante a pausa. A API oferece granularidade por parágrafo.
- O cache de cada cena usa os hashes das entradas, o texto, os frames e as escolhas visuais. Uma alteração em outra cena conserva a composição idêntica. O renderer valida codec, dimensões, número de frames, duração e decodificação do MP4 antes de registrar a saída. Alteração em bytes arquivados deve ser tratada na cópia local antes de repetir o job.
- Em Windows, indexação ou sincronização de arquivos pode reter a pasta temporária por instantes. A publicação tenta novamente a troca atômica por um intervalo curto. Se o bloqueio persistir, libere a pasta e solicite novo job para a mesma revisão. As cenas já publicadas permanecem disponíveis para reuso.
- Reproduza os cenários com FFmpeg instalado usando `python scripts/run_tests.py api -- --filter FullyQualifiedName~NarrativeRendererTests`. Os testes criam a mídia sintética em diretório temporário, exercitam cancelamento, reutilização, comparação de frames, posição e mix de áudio e detecção de hash divergente.
