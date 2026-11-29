# API local de oportunidades

Base padrão `http://127.0.0.1:5187/api/opportunities`. Erros de contrato retornam `{code,error}`. Use corpo JSON UTF-8. Preserve os bytes do arquivo entre prévia, apply e recuperação de uma resposta perdida.

| Método e caminho | Uso |
| --- | --- |
| `GET /` | Lista paginada `{items,total,limit,offset}`. Filtros opcionais `search`, `source`, `status`, `region`, `language`, `limit` (1–100), `offset`. |
| `GET /{id}` | Ficha `{opportunity,observations,decision,audit}`, com IDs estáveis e observações mais recentes pelo horário informado pela fonte. |
| `POST /` | Registra tema manual com `{term,region?,language?,actor?}` e `Idempotency-Key`. Retorna a ficha. A mesma identidade manual recupera a ficha já existente. |
| `POST /{id}/review` | Pessoa registra `{expectedObservationId,decision,confirmed:true,reason}` e `Idempotency-Key`. A decisão é `approved` ou `rejected`. A API bloqueia um agente identificado e também uma decisão sobre uma observação que deixou de ser atual. |
| `GET /trends/status` | Conjunto de países configurados, intervalo e estado de habilitação do agendamento. |
| `POST /trends/collect` | Coleta imediata para `{region:"BR"}` no RSS público. A origem fica restrita ao endpoint oficial. |
| `POST /imports/preview` | Valida `clipforge.opportunity-import` v1, sem persistência. |
| `POST /imports/apply` | Importa o mesmo arquivo validado no preview, com `Idempotency-Key`. |

### Identidade, filtros e prioridades

`source` aceita `manual`, `google_trends` ou `vidiq`. `status` aceita `pending_review`, `approved` ou `rejected`. Região e idioma são filtros exatos após normalização. Se a fonte omitir idioma ou outro campo, o registro conserva o valor ausente. A deduplicação de oportunidade usa fonte, termo com normalização Unicode e de espaço, região e idioma. Uma mudança de valores ou de horário pode registrar uma nova observação.

O ranking usa pontos aditivos. O Google Trends pontua o limite inferior do bucket de tráfego de 0 a 100 com `min(log10(1 + volume) / 6, 1)`. O vidIQ usa o volume com a mesma curva de 0 a 60 e, quando informada, a competição inversa em escala linear de 0 a 40. A pontuação geral da fonte é usada somente quando volume e competição estiverem ausentes. O resultado de cada sinal arredonda ao inteiro mais próximo com empate para cima. A ficha manual fica sem sinais. Créditos e custo monetário são evidências separadas e jamais entram na pontuação.

### Pacote vidIQ

O envelope exige `contract: "clipforge.opportunity-import"`, `schemaVersion: 1`, `source: "vidiq"` e de 1 a 100 observações. `producer` contém a identidade de execução quando o pacote for produzido por um agente. Cada linha exige `term`, `observedAt` ISO 8601 com fuso explícito, `sourceReference` identificando a consulta observada e pelo menos uma métrica numérica observada entre `searchVolume`, `competitionScore` e `providerOverallScore`. O custo em dinheiro requer `observedCost` e `currency` com três letras maiúsculas. O pacote aceita `observedCredits` reais, incluindo zero observado, e `region` e `language` quando conhecidos. Propriedades extras ou duplicadas invalidam o lote.

Os fixtures [válido](../fixtures/vidiq.valid.json) e [inválido](../fixtures/vidiq.invalid.json) são sintéticos e destinados ao sandbox. Em uma importação real, use números observados no vidIQ e sua referência original. Corpos aceitos que geram observações ficam em `data/production/opportunity-payloads/`, com extensão `.json` ou `.xml` e caminho identificado por SHA-256.

### Cenários reproduzíveis no sandbox

```powershell
$opportunityApi = "http://127.0.0.1:5187/api/opportunities"
$fixture = "skills/clipforge-opportunity-researcher/fixtures/vidiq.valid.json"
$requestKey = "opportunity-sandbox-" + [Guid]::NewGuid().ToString("N")
Invoke-RestMethod "$opportunityApi/imports/preview" -Method Post -InFile $fixture -ContentType "application/json"
$written = Invoke-RestMethod "$opportunityApi/imports/apply" -Method Post -InFile $fixture -ContentType "application/json" -Headers @{"Idempotency-Key"=$requestKey}
$accepted = $written.items | Select-Object -First 1
Invoke-RestMethod "$opportunityApi/$($accepted.opportunityId)"
Invoke-RestMethod "$opportunityApi/imports/apply" -Method Post -InFile $fixture -ContentType "application/json" -Headers @{"Idempotency-Key"=$requestKey}
```

- Em sandbox vazio, verifique que a prévia informa uma criação e a lista continua vazia. Depois do apply, confirme uma única observação pelo ID devolvido. O replay com a mesma chave devolve o mesmo recibo. Nova chave com o mesmo arquivo devolve o efeito `duplicate`.
- Use o arquivo inválido no preview e no apply. Confira HTTP 400, nenhuma nova observação e nenhum payload criado.
- Abra **Oportunidades**, use **Novo tema** e **Cadastrar tema**. Reabra a ficha por URL após reiniciar. Envie o mesmo tema com mudança de capitalização e confira que recupera o ID existente. A pessoa pode usar **Aprovar oportunidade** ou **Rejeitar oportunidade**, preencher **Motivo** e confirmar no diálogo. Um agente deve parar antes da decisão e retomar pela API.
- Expanda **Importar vidIQ**, selecione o JSON e use **Validar pacote**. Confira as contagens e os custos antes de **Aplicar importação**. Para Trends, use **Coletar RSS agora** e compare a lista, ou rode o teste de feed gravado sem depender da rede.
