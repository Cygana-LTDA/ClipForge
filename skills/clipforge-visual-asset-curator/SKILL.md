---
name: clipforge-visual-asset-curator
description: Prepara e retoma curadoria de imagens e B-roll por cena no ClipForge. Usa material feito por nós ou arquivo autorizado pelo usuário, registra proveniência e para na seleção humana.
metadata:
  version: "1.1.0"
---

# Curar assets visuais

Leia a [referência da API](references/visual-assets-api.md). Consulte `GET /api/production-projects/{id}/assets` na instância local. Use IDs da produção, revisão de roteiro, cena e asset. Cenas são derivadas por parágrafo do roteiro atual aprovado. Ao retomar, confirme a revisão antes de usar uma seleção anotada anteriormente.

1. Em `dry-run`, leia a biblioteca, cenas, crédito e restrições. Para cada cena sem material, proponha o que fazer a partir do texto e de `scenes[].keywords`: usar algo do acervo, criar com os módulos do ClipForge (motor de animação, Cenário 3D, estúdio pixel) ou pedir ao usuário um arquivo dele. O programa não busca em bancos de imagem; não procure nem baixe mídia de terceiros por conta própria.
2. Em `apply`, importe apenas arquivo autorizado e registre autor, fonte, licença ou autorização, data da conferência e restrições. Material feito por nós também entra assim, com o módulo e a revisão de origem em `authorization`. Guarde caminho, metadados e `Idempotency-Key` antes da escrita. Inclua `actor.requestId`, `actor.agentRunId`, `actor.skill=clipforge-visual-asset-curator` e `actor.skillVersion=1.1.0`.
3. Releia a biblioteca para confirmar asset, hash, proveniência e recibo. Se perder a resposta, repita os mesmos bytes e metadados com a mesma chave.
4. Apresente propostas por cena e sinalize marcas, pessoas identificáveis e conteúdo sensível. Revise licença, restrições, adequação do enquadramento e contexto antes de encaminhar à pessoa. Abra `/production/{id}` para comparar os arquivos locais na área de assets e B-roll. A seleção, substituição ou remoção é confirmada pela pessoa na própria sessão. Pare nesse gate e retome pela seleção atual e seu ID.
5. Consulte `GET /credits` para reunir ativos efetivamente selecionados, autores, fontes, licenças e restrições. Preserve o vínculo com a revisão de roteiro. Uma nova revisão requer conferir quais escolhas continuam adequadas.

Assets antigos com origem `pexels` ou `pixabay` continuam válidos: mantenha o crédito deles ([acervo visual](../../docs/index.html#acervo-visual)).

Ao encerrar, informe os IDs confirmados, seleções ou pendências por cena, créditos e alertas, revisão de roteiro e próximo gate. Se a execução ficar parcial, registre o último efeito confirmado e a chave que permite retomar a solicitação.
