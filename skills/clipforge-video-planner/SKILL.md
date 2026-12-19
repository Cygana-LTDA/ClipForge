---
name: clipforge-video-planner
description: Localiza, cria, organiza e retoma pautas de vídeo no Planejamento do ClipForge. Use para editar roteiros de trabalho, notas, materiais e checklist, exportar contexto ou acompanhar o encaminhamento de uma pauta à produção.
metadata:
  version: "1.0.1"
---

# Planejar vídeos no ClipForge

Leia o [escopo e os critérios de aceite do Planejamento](references/scope-and-gate.md) e a [referência da API e do navegador](references/video-planning.md). Fixe a instância local e o ID da pauta antes de escrever. Se a busca retornar mais de um resultado plausível, apresente título, tema, série, estado e link para resolver a identidade. Uma pauta pode começar por título e tema, sem vínculo com oportunidade. Em **Planejamento → Sugestões de pauta**, use uma oportunidade ou uma ideia do Radar para preencher o formulário. Confira a origem e confirme **Criar pauta** para gravar.

## Planejar e aplicar

1. Consulte o detalhe. Registre `currentRevisionId`, pendências, vínculo e capacidades. Para retomar uma produção encaminhada, consulte `GET /api/production-projects/{id}/video-plan` e use a revisão presa ao vínculo. A pauta atual pode ter evoluído desde o encaminhamento.
2. Em `dry-run`, exporte o contexto ou monte o documento proposto a partir da revisão lida. Use `?dryRun=true` para criar/revisar ou `/package/preview` para validar um pacote. Relate campos alterados, referências que precisam de conferência, conflitos e gate humano. O token da prévia serve para aplicar apenas aquele conteúdo àquela revisão.
3. Em `apply`, prepare a alteração autorizada mantendo os demais campos e IDs de materiais e pendências. Antes do envio, guarde no registro da execução a instância, rota, corpo, revisão esperada, chave e ID do pedido. Use `actor.requestId` igual à `Idempotency-Key` e inclua `actor.agentRunId`, `actor.skill=clipforge-video-planner` e `actor.skillVersion=1.0.1`.
4. Após o POST, releia o detalhe pelo ID. Confira no `audit` a ação e o `requestId`, e verifique o conteúdo da revisão que o evento referencia. Uma leitura pode mostrar uma revisão atual posterior. Nesse caso, relate ambas. Se perder a resposta, consulte a auditoria e, se necessário, reenvie o mesmo corpo e a mesma chave. Quando a criação não revelar ID, repita a intenção original com a mesma chave.
5. Em conflito de revisão, conserve o documento proposto. Compare a revisão de base com a atual e distribua as mudanças por campo. Prepare novo comando somente após resolver a divergência e use nova chave. Em conflito de chave, reveja o registro do pedido antes de reenviar. Se um token de prévia expirar antes da escrita confirmada, faça nova prévia do documento atual e confira seus efeitos.

## Decisões humanas

- Para a decisão sobre tema e o encaminhamento, mostre o ID, o link `/production/planning/{id}`, o tema, a revisão atual, os bloqueios e a ação esperada. Pare antes dos comandos humanos e leia o estado de novo depois do retorno da pessoa. Preserve os metadados de agente em toda escrita de agente.
- Trate o roteiro de trabalho como rascunho. A aprovação editorial em inglês, a aprovação factual e os fluxos de TTS pertencem à produção vinculada (pesquisa e roteiro). Use o roteiro, notas e materiais nas revisões que a pessoa autorizou.
- Registre referências de arquivos locais por caminho e conserve a proveniência informada. Destaque materiais com origem ausente ou sem licença e autorização registradas. Exportar um contexto ao disco local e compartilhar esse arquivo com um serviço externo são ações distintas.

Encerre com ID e link da pauta, revisão atual, operações vistas na auditoria, estado do tema, pendências e próxima ação permitida. Se houver vínculo, inclua o ID da produção e a revisão encaminhada. Uma execução parcial precisa guardar o comando e a chave quando a confirmação estiver pendente.
