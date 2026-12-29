# Produção e briefing

Nas rotas a seguir, `P` representa `/production-projects`. O que vale em toda gravação está em [operar pela API](operacao.md).

| Método e rota relativa | Efeito |
| --- | --- |
| GET `/health` | Disponibilidade da instância. |
| GET `P` | Lista de projeções de estado. |
| GET `P/{id}` | Projeção, revisões, artefatos referenciados e auditoria. |
| GET `P/{id}/state` | Projeção de estado e capacidades da produção. |
| POST `/production-projects` | Cria produção com revisão 1 pendente. Corpo `{brief, actor?}`. |
| POST `P/{id}/revisions` | Cria revisão pendente. Corpo `{brief, expectedRevisionId, actor?}`. |
| POST `P/{id}/revisions/{revisionId}/review` | Registra decisão humana sobre a revisão atual pendente. Corpo `{decision, confirmed, reason?, actor?}`. |
| POST `P/{id}/cancel` | Encerra o projeto, preservando histórico. Corpo `{confirmed, reason?, actor?}`. |

As leituras retornam `clipforge.production-state` v1. A projeção contém `id`, `status`, `stage`, `stageStatus`, `currentRevisionId`, `approvedRevisionId`, `brief`, `capabilities` e `pendingHumanGate`. Nesta projeção a etapa é `brief`. O projeto fica `active` ou `cancelled`. Uma revisão pode estar `pending_review`, `approved`, `rejected` ou, apenas no histórico, `superseded`. Uma nova revisão pendente preserva o ponteiro para a última aprovada. Cada revisão referencia um artefato local `clipforge.production-brief`, por caminho relativo e SHA-256: v1 para briefings em `en` (os mesmos bytes de antes) e v2 para `pt-BR`.

O briefing recebe título até 160 caracteres, audiência até 400, idioma `en` ou `pt-BR` (o idioma do roteiro e da narração segue o do briefing), formato `16:9` e duração inteira de 1 a 86400 segundos. Revisão humana aceita `approved` ou `rejected` e exige `confirmed: true`. Cancelamento exige a mesma confirmação. Os dois comandos aceitam motivo opcional até 1000 caracteres. A auditoria relaciona `create_project`, `create_revision`, `approve_revision`, `reject_revision` e `cancel_project` aos seus IDs e confirmações.

## Criar, revisar e cancelar

A produção começa com o briefing pendente e pode existir sem mídia. Não há prévia no servidor: em `dry-run`, leia o estado e mostre o plano. Com `$api`, `$key`, `$actor` e `$headers` de [operar pela API](operacao.md#identidade-do-agente):

```powershell
$productions = "$api/production-projects"
Invoke-RestMethod $productions
$payload = @{ brief = @{ title = '<título>'; language = 'pt-BR'; audience = '<público>'; format = '16:9'; targetDurationSeconds = 480 }; actor = $actor }
$json = $payload | ConvertTo-Json -Depth 8 -Compress
$response = Invoke-RestMethod $productions -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) -Headers $headers
$readback = Invoke-RestMethod "$productions/$($response.id)"
$readback.audit | Where-Object requestId -eq $key
$readback.pendingHumanGate
```

- **Revisar:** parta do detalhe atual e envie o novo `brief` com o `currentRevisionId` lido em `expectedRevisionId`. Dá para corrigir o briefing com a revisão atual ainda pendente, se `capabilities` oferecer `createRevision`. A última aprovada continua guardada.
- **Decisão:** com `pendingHumanGate.kind` igual a `brief_review`, entregue o briefing e o link `/production/{id}`. A pessoa usa **Aprovar revisão** ou **Rejeitar revisão** em **Próximas ações**.
- **Cancelar:** só com a confirmação explícita do usuário sobre esta produção, pelo botão **Cancelar produção** ou com `{confirmed: true, reason?, actor}`. A produção cancelada continua visível para leitura.
- No navegador, `/production` tem a lista e o formulário, e `/production/{id}` o detalhe.

Os arquivos de briefing são do servidor. Aprovar o briefing libera a pesquisa, e nada fora do ClipForge.
