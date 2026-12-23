---
name: clipforge-production-end-to-end
description: Produção narrativa (vídeo narrado) de ponta a ponta no ClipForge, a partir do briefing ou de uma pauta, retomando pelo primeiro gate pendente. Use para fluxos que atravessam pesquisa, roteiro, narração, curadoria, timeline e pacote editorial; os cortes de vídeo são da clipforge-end-to-end.
metadata:
  version: "1.1.0"
---

# Orquestrar a produção narrativa

Identifique instância, produção ou pauta, e o limite de trabalho autorizado. Abra o [mapa de decisões](references/workflow.md). Consulte a API antes de continuar uma execução anterior. Se houver recibo pendente, recupere seu resultado com a mesma chave e confirme a leitura da revisão correspondente.

Antes do roteiro, tenha o estilo do canal: ficha aprovada ou o [passo comum](../../canais/README.md) com o usuário. Avance por uma etapa de cada vez. Use a Skill especializada da etapa. No primeiro gate humano pendente, entregue ao operador o link da produção, o ID da revisão, a decisão necessária e os artefatos para conferência. Retome após readback. Uma produção ativa pode ter aprovações antigas no histórico. Use apenas a aprovação efetivamente vigente para a etapa seguinte.

Enquanto aguarda decisões, faça trabalho autorizado que não precise delas, como preparar propostas editoriais a partir do roteiro aprovado. Guarde o último passo confirmado e a chave das operações ainda incertas. Pare no pacote local verificado para upload manual. O fluxo não agenda ou publica.
