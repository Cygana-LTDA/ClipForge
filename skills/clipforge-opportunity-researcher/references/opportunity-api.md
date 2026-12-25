# API local de oportunidades

Base padrão `http://127.0.0.1:5187/api/opportunities`. Erros de contrato retornam `{code,error}`. Use corpo JSON UTF-8.

| Método e caminho | Uso |
| --- | --- |
| `GET /` | Lista paginada `{items,total,limit,offset}`. Filtros opcionais `search`, `source`, `status`, `region`, `language`, `limit` (1–100), `offset`. |
| `GET /{id}` | Ficha `{opportunity,observations,decision,audit}`, com IDs estáveis e observações mais recentes pelo horário informado pela fonte. |
| `POST /` | Registra tema manual com `{term,region?,language?,sourceUrl?,observedAt?,actor?}` e `Idempotency-Key`. Retorna a ficha. O mesmo tema recupera a ficha já existente e, com uma fonte nova, ganha outra observação. |
| `POST /{id}/review` | Pessoa registra `{expectedObservationId,decision,confirmed:true,reason}` e `Idempotency-Key`. A decisão é `approved` ou `rejected`. A API bloqueia um agente identificado e também uma decisão sobre uma observação que deixou de ser atual. |
| `GET /trends/status` | Conjunto de países configurados, intervalo e estado de habilitação do agendamento. |
| `POST /trends/collect` | Coleta imediata para `{region:"BR"}` no RSS público. A origem fica restrita ao endpoint oficial. |

### Fonte do tema manual

`sourceUrl` é a página consultada: HTTP(S), sem credenciais, até 1000 caracteres. `observedAt` é o momento da consulta, em ISO 8601 com fuso explícito (`2026-12-24T10:30:00-03:00`), sem data futura; omitido, vale a hora da API. `observedAt` sem `sourceUrl` é recusado. A mesma página no mesmo instante não se repete. O link aparece em `sourceReference`.

```powershell
$opportunityApi = "http://127.0.0.1:5187/api/opportunities"
$tema = @{ term = "plâncton costeiro"; region = "BR"; language = "pt-BR"
  sourceUrl = "https://trends.google.com/trends/explore?geo=BR&q=pl%C3%A2ncton"; observedAt = "2026-12-24T10:30:00-03:00" } | ConvertTo-Json
Invoke-RestMethod $opportunityApi -Method Post -Body ([Text.Encoding]::UTF8.GetBytes($tema)) -ContentType "application/json" -Headers @{"Idempotency-Key"=[Guid]::NewGuid().ToString("N")}
```

### Identidade, filtros e prioridades

`source` aceita `manual`, `google_trends` e, para achar registros antigos, `vidiq`. `status` aceita `pending_review`, `approved` ou `rejected`. Região e idioma são filtros exatos após normalização. Se a fonte omitir idioma ou outro campo, o registro conserva o valor ausente. A deduplicação de oportunidade usa fonte, termo com normalização Unicode e de espaço, região e idioma. Uma mudança de valores ou de horário pode registrar uma nova observação.

O ranking usa pontos aditivos. O Google Trends pontua o limite inferior do bucket de tráfego de 0 a 100 com `min(log10(1 + volume) / 6, 1)`. Registros antigos do vidIQ mantêm a conta deles: volume de 0 a 60 e competição inversa de 0 a 40. O resultado de cada sinal arredonda ao inteiro mais próximo com empate para cima. A ficha manual fica sem sinais.

### Pacote vidIQ encerrado

`POST /imports/preview` e `/imports/apply` respondem 410 `opportunity_import_removed`. Oportunidades, custos e payloads gravados antes continuam em `GET /` e `GET /{id}` e aceitam decisão.

### Cenários reproduzíveis no sandbox

- Abra **Oportunidades**, use **Novo tema**, preencha **Link da fonte** e **Data da consulta** e confirme em **Cadastrar tema**. Reabra a ficha por URL após reiniciar. Envie o mesmo tema com mudança de capitalização e confira que recupera o ID existente. A pessoa pode usar **Aprovar oportunidade** ou **Rejeitar oportunidade**, preencher **Motivo** e confirmar no diálogo. Um agente deve parar antes da decisão e retomar pela API.
- Para o Google Trends, use **Coletar RSS agora** e compare a lista, ou rode o teste de feed gravado sem depender da rede.
