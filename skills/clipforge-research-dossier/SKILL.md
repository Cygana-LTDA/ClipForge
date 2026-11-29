---
name: clipforge-research-dossier
description: Exporta o contexto de uma produção narrativa do ClipForge e prepara dossiês rastreáveis com fontes, afirmações, evidências e lacunas para aprovação factual.
metadata:
  version: "1.0.0"
---

# Pesquisa narrativa no ClipForge

Use a [referência do fluxo e da API](references/research-api.md) para pesquisar, revisar um dossiê ou retomar uma escrita. Comece pelo ID da produção e fixe a instância da API local. O pacote exportado inclui o briefing e, quando houver encaminhamento, a revisão histórica da pauta. Para usar o roteiro de trabalho, comece por essa revisão.

## Preparar um dossiê

1. Leia o estado da pesquisa e exporte `clipforge.research-package` v1. Registre a revisão de briefing, a revisão corrente do dossiê, as decisões gravadas e os bloqueios apresentados pela API. Importe somente após aprovação humana do briefing atual.
2. Registre fontes consultadas, data de acesso, autoria conhecida e trechos que permitam rastrear cada afirmação. Aponte cada evidência para a fonte da mesma revisão. Classifique as afirmações em verificadas, conflitantes, hipóteses ou conteúdo criativo. Documente divergências e lacunas. A API faz validação estrutural e a decisão factual continua humana.
3. Prepare um arquivo `clipforge.research-import` v1. Em `dry-run` envie a prévia à API, confira contagens, revisões e bloqueios e encerre sem efeito persistente. Em `apply` use o pacote revisado e a chave de idempotência. Inclua `actor.requestId`, `actor.agentRunId`, `actor.skill=clipforge-research-dossier` e `actor.skillVersion=1.0.0`.
4. Releia o detalhe. Confira `import_research` e o `requestId` na auditoria e busque a revisão referenciada por esse evento. Se perder a resposta, procure a auditoria e só então repita o mesmo comando com a mesma chave. Se a revisão mudou, conserve sua proposta, compare com a corrente e prepare outro comando com nova chave após resolver o conflito.
5. Entregue para decisão humana o link `/production/{id}`, a revisão e os problemas abertos. Use a seção **Pesquisa e roteiro** para reconstruir as relações entre fonte, evidência e afirmação. A Skill termina antes da aprovação ou rejeição. Uma nova pesquisa torna a decisão anterior histórica para o fluxo de roteiro.

Relate ID da produção, revisão do briefing e do dossiê, efeito confirmado, fontes relevantes, lacunas, conflitos e o próximo gate. Em execução parcial, guarde rota, corpo, chave e `requestId` da escrita pendente. Use `clipforge-english-scriptwriter` quando a revisão factual atual estiver aprovada.
