---
name: clipforge-opportunity-researcher
description: Pesquisa temas no navegador (Google Trends, YouTube, Google Analytics do canal), cadastra cada um no ClipForge com link e data, coleta o RSS do Google Trends e compara as oportunidades. Use para preparar revisão humana de temas e retomar pesquisas por ID.
metadata:
  version: "1.1.0"
---

# Pesquisar oportunidades no ClipForge

Leia as operações e os cenários em [Referência da API](references/opportunity-api.md). Consulte `/api/health` na instância local escolhida. Use o ID da oportunidade para retomar uma ficha em `/production/opportunities/{id}` ou na API. Uma busca pode retornar o mesmo termo em fontes ou regiões diferentes.

## Pesquisar no navegador

- **Onde olhar.** Google Trends (interesse por país e período), YouTube (busca, vídeos recentes e visualizações) e, quando o vídeo é para um canal do usuário, o Google Analytics ou o YouTube Studio dele. Outra fonte pública serve, se tiver link.
- **Conta do usuário.** O login é dele: peça para abrir a página já conectada e só leia. Não digite senha, não mude nada na conta e não crie integração.
- **O que registrar.** Um tema por ideia, com o link exato da página em `sourceUrl` e o momento da consulta em `observedAt`. Outra página ou outro dia do mesmo tema vira nova observação na mesma ficha.
- **Números.** O cadastro manual não guarda métrica nem ganha pontos. Diga no relatório o que viu, com link, período e país, e deixe claro o que é estimativa. Nunca preencha um número que não leu.

## Operação

1. Em `dry-run`, busque pelo termo, fonte, região e idioma. Para um tema manual, apresente a proposta e os registros encontrados. Uma coleta RSS manual escreve observações. Para prévia da coleta, consulte apenas seu status e os dados já persistidos.
2. Em `apply`, execute apenas a operação autorizada. Para cadastro manual, envie `actor`. Use `requestId`, `agentRunId`, `skill=clipforge-opportunity-researcher` e `skillVersion=1.0.0`. Registre o corpo e o `Idempotency-Key` para repetir uma intenção após interrupção.
3. Depois de gravar, consulte as fichas pelos IDs retornados. Confira o ID da observação, origem, link, data e efeito. Se a resposta se perder, repita o comando exato e a chave. Para RSS, a coleta repetida deduplica os sinais que continuam iguais. Uma resposta pode trazer observações novas se o feed já mudou.
4. Compare os sinais de ranking e o momento de cada observação. Pontos servem para priorizar pesquisa. Campo nulo significa que a origem não informou o valor. Preserve as diferenças de período e origem das métricas.
5. Quando `opportunity.canReview` for verdadeiro, entregue o ID da oportunidade, o ID de `latestObservation`, os sinais, os links de origem e o link da ficha. Pare para revisão humana. A pessoa registra a decisão e o motivo em sua sessão. Ao retomar, confirme a decisão e a observação efetivamente revisada. Se a evidência mudou, informe quais dados são novos.

Não use serviço pago nem ferramenta que o usuário não pediu. O vidIQ não é mais usado: a importação responde 410, e o que já estava gravado dele continua abrindo. Regra vigente do Google Trends: [ajuda oficial](https://support.google.com/trends/answer/3076011).

Use a API para ler dados e conferir escritas. No navegador, localize as operações pelos nomes acessíveis na referência. Use **Comparar observações** para escolher uma métrica e conferir datas e sinais. O Google Trends mostra o mínimo da faixa publicada; lacunas são exibidas como **Sem dado**. O link **Planejar este tema** leva à pauta com a oportunidade preenchida. A aprovação de tema da pauta ocorre na revisão dessa pauta.

Ao encerrar, informe IDs confirmados, modo executado, efeitos, sinais, links consultados, bloqueios e próximo gate. Se a execução ficar parcial, registre o último efeito confirmado e o comando necessário para retomar.
