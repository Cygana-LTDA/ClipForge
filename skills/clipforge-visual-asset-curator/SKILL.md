---
name: clipforge-visual-asset-curator
description: Prepara e retoma curadoria de imagens e B-roll por cena no ClipForge. Localiza assets locais autorizados, consulta fontes configuradas sob demanda, registra proveniência e para na seleção humana.
metadata:
  version: "1.1.0"
---

# Curar assets visuais

Leia a [referência da API](references/visual-assets-api.md). Consulte `GET /api/production-projects/{id}/assets` na instância local. Use IDs da produção, revisão de roteiro, cena e asset. Cenas são derivadas por parágrafo do roteiro atual aprovado. Ao retomar, confirme a revisão antes de usar uma seleção anotada anteriormente.

1. Em `dry-run`, leia a biblioteca, cenas, crédito, restrições e estado dos provedores. Proponha termos a partir de `scenes[].keywords` e do contexto visual. Uma busca externa usa a consulta do usuário e preenche o cache. Execute buscas externas somente no escopo autorizado. O modo local funciona com ambos os provedores sem configuração. No erro `asset_provider_quota`, espere `retryAfterSeconds` antes de repetir; sem esse campo, não insista na mesma sessão ([cota dos bancos](../../docs/index.html#bancos-de-midia)).
2. Em `apply`, importe apenas arquivo autorizado e registre autor, fonte, licença ou autorização, data da conferência e restrições. Para Pexels ou Pixabay, consulte a página atual da origem, confira permissão para este uso e solicite download só do resultado específico autorizado. Guarde caminho ou resultado, metadados e `Idempotency-Key` antes da escrita. Inclua `actor.requestId`, `actor.agentRunId`, `actor.skill=clipforge-visual-asset-curator` e `actor.skillVersion=1.1.0`.
3. Releia a biblioteca para confirmar asset, hash, proveniência e recibo. Se perder a resposta, repita os mesmos bytes e metadados locais ou o mesmo ID remoto com a mesma chave. Uma resposta de busca expirou antes do download se a API pedir nova pesquisa. Um download já confirmado continua local mesmo após a expiração.
4. Apresente propostas por cena e sinalize marcas, pessoas identificáveis e conteúdo sensível. Revise licença, restrições, adequação do enquadramento e contexto antes de encaminhar à pessoa. Abra `/production/{id}` para comparar os arquivos locais na área de assets e B-roll. A seleção, substituição ou remoção é confirmada pela pessoa na própria sessão. Pare nesse gate e retome pela seleção atual e seu ID.
5. Consulte `GET /credits` para reunir ativos efetivamente selecionados, autores, fontes, licenças e restrições. Preserve o vínculo com a revisão de roteiro. Uma nova revisão requer conferir quais escolhas continuam adequadas.

O cache de pesquisa dura 24 horas. A busca respeita atribuição do provedor e autor. Limite-se a consultas humanas específicas e transferências individuais autorizadas. [Pexels API](https://www.pexels.com/api/documentation/), [Pexels cache](https://help.pexels.com/hc/en-us/articles/900006470063-What-steps-can-I-take-to-avoid-hitting-the-rate-limit), [Pixabay API](https://pixabay.com/api/docs/).

Ao encerrar, informe os IDs confirmados, seleções ou pendências por cena, créditos e alertas, revisão de roteiro e próximo gate. Se a execução ficar parcial, registre o último efeito confirmado e a chave que permite retomar a solicitação.
