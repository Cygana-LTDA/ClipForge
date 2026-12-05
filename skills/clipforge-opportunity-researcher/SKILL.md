---
name: clipforge-opportunity-researcher
description: Localiza, cadastra e compara oportunidades narrativas no ClipForge pela API local, consulta Google Trends RSS e importa observações vidIQ autorizadas. Use para preparar revisão humana de temas e retomar pesquisas por ID.
metadata:
  version: "1.0.0"
---

# Pesquisar oportunidades no ClipForge

Leia as operações e os cenários em [Referência da API](references/opportunity-api.md). Consulte `/api/health` na instância local escolhida. Use o ID da oportunidade para retomar uma ficha em `/production/opportunities/{id}` ou na API. Uma busca pode retornar o mesmo termo em fontes ou regiões diferentes.

## Operação

1. Em `dry-run`, busque pelo termo, fonte, região e idioma. Para um arquivo vidIQ, envie seus próprios bytes a `POST /api/opportunities/imports/preview` e confira contratos, custos observados e efeitos de cada item. Para um tema manual, apresente a proposta e os registros encontrados. Uma coleta RSS manual escreve observações. Para prévia da coleta, consulte apenas seu status e os dados já persistidos.
2. Em `apply`, execute apenas a operação autorizada. Para cadastro manual, envie `actor`. Para importação por agente, inclua `producer` no arquivo antes da prévia. Use `requestId`, `agentRunId`, `skill=clipforge-opportunity-researcher` e `skillVersion=1.0.0`. Registre o corpo e o `Idempotency-Key` para repetir uma intenção após interrupção.
3. Depois de gravar, consulte as fichas pelos IDs retornados. Confira o ID da observação, origem, contagens, custos e efeito. Se a resposta se perder, repita o comando exato e a chave. Para RSS, a coleta repetida deduplica os sinais que continuam iguais. Uma resposta pode trazer observações novas se o feed já mudou.
4. Compare os sinais de ranking e o momento de cada observação. Pontos servem para priorizar pesquisa. Campos de custos nulos significam que a origem não informou o valor. Registre zero somente se for um valor efetivamente observado. Preserve as diferenças de período e origem das métricas.
5. Quando `opportunity.canReview` for verdadeiro, entregue o ID da oportunidade, o ID de `latestObservation`, os sinais, custos conhecidos e o link da ficha. Pare para revisão humana. A pessoa registra a decisão e o motivo em sua sessão. Ao retomar, confirme a decisão e a observação efetivamente revisada. Se a evidência mudou, informe quais dados são novos.

O vidIQ é opcional. Trabalhe a partir de dados observados e fornecidos por fonte autorizada. Se a tarefa exigir uma consulta paga, obtenha a autorização para o custo conhecido antes de chamá-la. A API local recebe o pacote e conserva sua proveniência. Consulte as fontes oficiais para regras vigentes. [Google Trends](https://support.google.com/trends/answer/3076011), [vidIQ Keywords Research](https://support.vidiq.com/en/articles/9421214-keywords-research), [vidIQ MCP](https://support.vidiq.com/en/articles/15082430-vidiq-mcp).

Use a API para ler dados e conferir escritas. No navegador, localize as operações pelos nomes acessíveis na referência. Use **Comparar observações** para escolher uma métrica e conferir datas e sinais. O Google Trends mostra o mínimo da faixa publicada; lacunas são exibidas como **Sem dado**. O link **Planejar este tema** leva à pauta com a oportunidade preenchida. A aprovação de tema da pauta ocorre na revisão dessa pauta.

Ao encerrar, informe IDs confirmados, modo executado, efeitos, sinais, custos conhecidos, bloqueios e próximo gate. Se a execução ficar parcial, registre o último efeito confirmado e o comando necessário para retomar.
