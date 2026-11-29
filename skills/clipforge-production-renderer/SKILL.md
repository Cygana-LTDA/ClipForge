---
name: clipforge-production-renderer
description: Solicita, verifica ou retoma a prévia e a renderização de uma revisão persistida da timeline narrativa do ClipForge pela API local. Use para acompanhar ou cancelar jobs, conferir o MP4, seus hashes e a paridade entre a prévia e a saída final. Entregue a revisão do vídeo ao operador humano. Use clipforge-timeline-editor para ajustar a composição e clipforge-publication-packager para preparar uma saída aprovada.
metadata:
  version: "1.0.0"
---

# Renderização narrativa local

1. Confirme que a API é local e leia `GET /api/production-projects/{id}/timeline`. Resolva `currentRevisionId` e o hash do documento. Se houver bloqueios de roteiro, narração ou assets vigentes, solicite a ação do operador indicada no estado.
2. Consulte a revisão exata. Use o [contrato de operação](references/render-api.md) para enviar a validação `POST .../timeline/jobs?dryRun=true` com `{ revisionId, mode, actor }`. Em `dry-run`, informe o total de cenas e a duração em frames e encerre.
3. Em `apply` autorizado, registre uma chave de idempotência e o corpo exato antes de agendar via `POST .../timeline/jobs`. Leia novamente a timeline e confirme a entrada de auditoria, o ID do job e sua revisão. Agende `preview` e `final` para a mesma revisão se precisar comparar as saídas.
4. Acompanhe `GET /api/jobs/{jobId}` ou releia `jobs` na timeline. Se houver interrupção, retome por ID. Ao repetir a solicitação, reaproveite `Idempotency-Key` e o mesmo corpo. Registre falha ou cancelamento sem trocar de revisão silenciosamente.
5. Ao concluir, confirme o `outputId`, a revisão, as dimensões, a duração em frames e o SHA-256 no estado persistido. Confira o vídeo pela URL local em `outputs/{outputId}/video`. Se estiver no navegador, use o controle semântico em **Timeline narrativa**.
6. Entregue o vídeo final exato ao operador para aprovar ou rejeitar. Somente o resultado final da revisão vigente pode receber essa decisão. Aprovar a saída concede elegibilidade para empacotamento local.

Informe os IDs da produção, revisão, jobs e saídas, os modos, o número de cenas reaproveitadas, o estado do gate humano e as verificações realizadas. Em resultado parcial, informe o job ou a ação exata que permite retomar.
