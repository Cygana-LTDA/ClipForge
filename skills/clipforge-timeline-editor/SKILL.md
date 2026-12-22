---
name: clipforge-timeline-editor
description: Inspeciona, edita ou recupera uma revisão da timeline narrativa do ClipForge. Use para revisar a ordem editorial, as cenas, o reenquadramento, os keyframes e os cortes entre cenas pelo editor ou pela API local. Use clipforge-production-renderer para agendar vídeos e entregue ao operador humano as aprovações de roteiro, narração, assets e vídeo final.
metadata:
  version: "1.1.0"
---

# Editor de timeline narrativa

1. Confirme a API local, resolva o ID da produção e consulte a timeline. Use **Atualizar timeline** no navegador após uma alteração em narração ou assets. Se houver bloqueios, entregue ao operador as aprovações de narração e de seleção visual vigentes para cada parágrafo.
2. Abra **Preparar timeline** ou **Carregar seleções atuais**. Compare a revisão anterior e a vigente pelo seletor **Revisão da timeline**. Leia o documento e as durações reais de cena. A voz aprovada define o texto, a ordem, a duração e as pausas. As escolhas visuais preservam o vínculo com a seleção humana de assets.
3. Em `dry-run`, descreva os ajustes de enquadramento, recorte, movimento, entrada do vídeo e transições e registre a revisão de origem. Na UI, escolha **Roteiro e cenas** ou **Trilhas e tempo** e use o inspetor. Use o controle **Posição do cursor**, os botões de navegação ou as teclas esquerda, direita, Home e End na janela de trilhas. A edição usa formulários e não depende de arrastar.
4. Ao criar uma revisão, deixe a faixa musical vazia. Uma revisão anterior com faixa mantém áudio e créditos. Confira a edição usando o [contrato e os comandos de exemplo](references/timeline-api.md).
5. Em `apply` autorizado, use o documento íntegro, `expectedRevisionId`, uma chave de idempotência e sua identidade de agente. Leia o estado da API e confira a revisão, o hash e o `requestId` na auditoria. Se houver conflito, preserve o rascunho, releia a revisão vigente e reconcilie as alterações com o operador.
6. Para conferir o vídeo com a nova composição, gere uma prévia dessa revisão com a Skill `clipforge-production-renderer`. Somente o operador pode aprovar o vídeo final específico. Uma prévia não muda a decisão pendente.

O tempo e as intervenções da pessoa saem de `GET /api/editor-activity/report?surface=timeline&projectId=<id>&format=text` ([regras](../../docs/index.html#atividade-editor)). Envie sempre `actor.agentRunId`; sem ele, a revisão conta como feita pela pessoa. Ao operar o navegador da pessoa, desligue antes **Registrar a minha atividade neste editor**, no painel **Tempo de edição**, e religue no fim.

Informe IDs da produção, revisão e documento, as alterações efetuadas, os bloqueios, a checagem de fontes e o próximo ponto retomável. Em caso de interrupção, preserve a chave e o corpo exato da operação para consultar o estado e repetir com os mesmos parâmetros.
