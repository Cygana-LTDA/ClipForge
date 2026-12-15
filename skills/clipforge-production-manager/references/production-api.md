# API local de produção narrativa

Base padrão `http://127.0.0.1:5187/api`. Nas rotas a seguir, `P` representa `/production-projects`.

| Método e rota relativa | Efeito |
| --- | --- |
| GET `/health` | Disponibilidade da instância. |
| GET `P` | Lista de projeções de estado. |
| GET `P/{id}` | Projeção, revisões, artefatos referenciados e auditoria. |
| GET `P/{id}/state` | Projeção de estado e capacidades da produção. |
| POST `P` | Cria produção com revisão 1 pendente. Corpo `{brief, actor?}`. |
| POST `P/{id}/revisions` | Cria revisão pendente. Corpo `{brief, expectedRevisionId, actor?}`. |
| POST `P/{id}/revisions/{revisionId}/review` | Registra decisão humana sobre a revisão atual pendente. Corpo `{decision, confirmed, reason?, actor?}`. |
| POST `P/{id}/cancel` | Encerra o projeto, preservando histórico. Corpo `{confirmed, reason?, actor?}`. |

As leituras retornam `clipforge.production-state` v1. A projeção contém `id`, `status`, `stage`, `stageStatus`, `currentRevisionId`, `approvedRevisionId`, `brief`, `capabilities` e `pendingHumanGate`. No Marco 1 a etapa é `brief`. O projeto fica `active` ou `cancelled`. Uma revisão pode estar `pending_review`, `approved`, `rejected` ou, apenas no histórico, `superseded`. Uma nova revisão pendente preserva o ponteiro para a última aprovada. Cada revisão referencia um artefato local `clipforge.production-brief`, por caminho relativo e SHA-256: v1 para briefings em `en` (os mesmos bytes de antes) e v2 para `pt-BR`.

Cada mutação usa um `Idempotency-Key` de 1–128 caracteres no conjunto `A-Za-z0-9._:-`, com escopo global na instância. Use o mesmo corpo, ID e chave para repetir a mesma intenção. A primeira criação de produção ou revisão tem HTTP 201. Replay, decisão e cancelamento bem-sucedidos têm HTTP 200 e retornam o detalhe atual da produção. Erros estruturados trazem `code` e `error`. Em 400, corrija a entrada antes de emitir uma nova intenção. Em 403, faça handoff humano. Em 404, confira a instância e os IDs. Em 409, releia os dados e resolva o conflito de estado ou de chave. Para timeout, erro de transporte ou resposta 5xx, confirme o estado antes de repetir com a mesma chave.

O briefing recebe título até 160 caracteres, audiência até 400, idioma `en` ou `pt-BR` (o idioma do roteiro e da narração segue o do briefing), formato `16:9` e duração inteira de 1 a 86400 segundos. Revisão humana aceita `approved` ou `rejected` e exige `confirmed: true`. Cancelamento exige a mesma confirmação. Os dois comandos aceitam motivo opcional até 1000 caracteres. A auditoria relaciona `create_project`, `create_revision`, `approve_revision`, `reject_revision` e `cancel_project` aos seus IDs e confirmações.

## Exemplos em PowerShell

Execute a partir da raiz do repositório. Use a instância de destino deliberadamente. Em `dry-run`, execute somente as leituras.

```powershell
$productionApi = 'http://127.0.0.1:5187/api'
$productions = "$productionApi/production-projects"
Invoke-RestMethod "$productionApi/health"
Invoke-RestMethod $productions
```

Criação autorizada e readback. Preserve `$requestKey`, `$payload` e a identificação da instância no ledger antes de enviar. Use um briefing fornecido ou validado pelo usuário no fluxo real.

```powershell
$requestKey = [guid]::NewGuid().ToString()
$runId = [guid]::NewGuid().ToString()
$payload = Get-Content -Raw './skills/clipforge-production-manager/fixtures/create-compatible.json' | ConvertFrom-Json -AsHashtable
$payload.actor = @{
    requestId = $requestKey
    agentRunId = $runId
    skill = 'clipforge-production-manager'
    skillVersion = '1.1.0'
}
$json = $payload | ConvertTo-Json -Depth 8 -Compress
$response = Invoke-RestMethod $productions -Method Post -ContentType 'application/json' -Body $json -Headers @{'Idempotency-Key' = $requestKey}
$readback = Invoke-RestMethod "$productions/$($response.id)"
$readback.audit | Where-Object requestId -eq $requestKey
$readback.pendingHumanGate
```

Para revisar o briefing a pedido do usuário, parta do detalhe atual, envie o novo `brief` e o `currentRevisionId` observado como `expectedRevisionId`. A nova revisão pode ser entregue para decisão em `/production/{id}`. A pessoa encontra os botões **Aprovar revisão** e **Rejeitar revisão** em **Próximas ações**. Para um cancelamento confirmado, use o botão **Cancelar produção** e seu diálogo ou envie `{confirmed: true, reason?, actor}` à API com a chave e os metadados novos.
