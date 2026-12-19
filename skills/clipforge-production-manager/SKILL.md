---
name: clipforge-production-manager
description: Cria, inspeciona, revisa o briefing, cancela ou retoma projetos de produção narrativa pela API local do ClipForge. Use para o Marco 1 e para identificar o gate humano pendente de um projeto narrativo. Fluxos de cortes verticais, pesquisa, roteiro, narração, render e publicação pertencem a outros fluxos.
metadata:
  version: "1.1.0"
---

# Gerenciar produções narrativas no ClipForge

Leia `AGENTS.md`, o [escopo e os critérios de aceite do Marco 1](references/scope-and-gate.md) e a [referência do fluxo](references/production-api.md). A arquitetura do modo narrativo está em `docs/index.html` (seção `producao-narrativa`). Antes de operar, resolva qual instância local e qual projeto o usuário indicou. Use o ID da produção para retomar, pois títulos podem se repetir. Um projeto começa com um briefing pendente e pode existir sem mídia.

## Modos e autoridade

- Em `dry-run`, consulte a API, confirme o contrato `clipforge.production-state` v1, identifique o projeto e mostre o plano com a próxima operação, revisão, bloqueios e gate humano. Use apenas GET. O Marco 1 aceita validação do comando pelo servidor no momento do apply.
- Em `apply`, crie ou revise o briefing quando isso fizer parte da tarefa autorizada. Crie revisões imutáveis e envie o ID atual em `expectedRevisionId`. Cancele somente mediante confirmação explícita do usuário sobre a produção identificada.
- Quando `pendingHumanGate.kind` for `brief_review`, entregue o ID do projeto, o ID da revisão, o briefing e o link `/production/{id}`. Pare nesse gate até que a pessoa registre a aprovação ou rejeição na sua própria sessão. Nunca faça POST de revisão em nome da pessoa ou omita os campos de agente para simular a confirmação.
- Use somente a API pública. Preserve o SQLite, os artefatos, as mídias originais e as revisões de todos os projetos. Arquivos de briefing são mantidos pelo servidor e referenciados por caminho relativo e SHA-256.
- O Marco 1 cobre briefing e seu histórico. Uma aprovação nessa etapa não concede autorização para operações externas.

## Execução e retomada

1. Consulte `GET /api/health` e, se necessário para resolver a identidade, `GET /api/production-projects`. Consulte `GET /api/production-projects/{id}` para ler revisões e auditoria ou `GET /api/production-projects/{id}/state` para consultar a projeção atual. Valide `contract` e `version` em cada item ou resposta antes de prosseguir. Pare diante de uma versão desconhecida.
2. Use os campos `capabilities` e `pendingHumanGate` para planejar. Um gate de revisão sinaliza uma decisão humana. Se a tarefa for uma correção explícita do briefing, uma nova revisão pode ser criada enquanto a atual está pendente, desde que a API ofereça `createRevision`. Uma produção cancelada continua visível para leitura.
3. Antes do POST de agente, registre no ledger da execução a instância, operação, payload, ID do projeto/revisão quando conhecido, `Idempotency-Key` e `actor.requestId`. Inclua `actor.agentRunId`, `actor.skill` igual a `clipforge-production-manager` e `actor.skillVersion` igual a `1.1.0`. Use uma chave nova para cada intenção nova.
4. Após o POST, releia o detalhe pelo ID retornado. Confira o efeito no estado e no histórico, o evento correspondente ao `requestId` original e o gate resultante. Em caso de uma alteração concorrente posterior, relate o evento confirmado e a revisão atual observada.
5. Se a resposta se perder, consulte primeiro o estado e a auditoria. Quando não houver confirmação conclusiva, reenvie o mesmo comando com o mesmo corpo e a mesma chave, inclusive quando a primeira resposta de criação não revelou o ID do projeto. Um replay devolve o estado atual, por isso use o evento de auditoria para comprovar a operação original. Ao receber um conflito de chave, investigue a divergência antes de propor qualquer novo comando.
6. Para retomar após handoff, leia novamente a projeção e confirme a decisão na revisão entregue à pessoa. Se a revisão atual mudou, use o gate atual. Nunca deduza aprovação de um título, mensagem, ordem da lista ou estado de uma revisão antiga.

No navegador, use a rota `/production` para a lista e o formulário, ou `/production/{id}` para o detalhe. Identifique campos e ações pelos seus nomes acessíveis. A referência inclui os comandos equivalentes e os [cenários reproduzíveis](references/validation-scenarios.md), incluindo interrupção antes da resposta, reaplicação sem duplicidade e recusa de uma confirmação de agente.

Ao encerrar, informe o modo aplicado, ID e link da produção, estado, revisão atual e última aprovada, operações confirmadas com seus `requestId`, bloqueios e a próxima ação permitida. Se o resultado estiver parcial, registre o efeito confirmado, o ponto em que parou e a chave necessária para retomada. Evite apresentar uma tentativa sem readback como trabalho concluído.
