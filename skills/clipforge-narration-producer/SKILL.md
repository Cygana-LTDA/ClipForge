---
name: clipforge-narration-producer
description: Gera e retoma jobs locais de narração em inglês no ClipForge. Use para criar perfis de voz, sintetizar um roteiro aprovado, regenerar parágrafos e preparar a audição humana de trechos e do áudio completo.
metadata:
  version: "1.0.0"
---

# Produzir narração no ClipForge

Use a [referência da API e do navegador](references/narration-api.md). Fixe a instância local e o ID da produção. Consulte estado, roteiro efetivamente aprovado, catálogo, perfis, revisões e jobs. A revisão histórica de roteiro e uma aprovação factual ou editorial antiga não liberam síntese.

1. Se a síntese precisar de perfil, mostre modelo, versão, voz, idioma e velocidade. Reaproveite o perfil compatível ou crie o perfil autorizado. Use o catálogo local. Sem modelo instalado, informe a dependência e pare antes de enviar o job.
2. Em `dry-run` consulte a prévia do job. Confira IDs de roteiro, perfil e narração-base, parágrafos pedidos e contagens estimadas de renderização e reuso. Para regenerar, relacione IDs de parágrafo do roteiro aos trechos da revisão atual. Fixe o mesmo roteiro e perfil e selecione apenas os parágrafos pedidos.
3. Em `apply` guarde rota, payload, chave e `requestId` antes de chamar a API. Use `actor.requestId` igual à `Idempotency-Key` e inclua `actor.agentRunId`, `actor.skill=clipforge-narration-producer` e `actor.skillVersion=1.0.0`. Leia o estado para conferir auditoria e ID de perfil ou job.
4. Acompanhe o job persistido. Após interrupção, procure seu ID no estado e no histórico. Se a resposta se perdeu, reenvie a mesma intenção com a mesma chave. Para um job finalizado com erro ou cancelamento, confira a causa e estado corrente antes de iniciar uma nova tentativa autorizada com outra chave.
5. Leia a revisão materializada após conclusão. Compare IDs de parágrafo e hashes do áudio anterior e atual. Abra **Narração** em `/production/{id}` e entregue ao operador os trechos que precisam de audição, o WAV combinado e os desvios conhecidos. Pare antes de registrar decisão. Após o operador agir, consulte a API. Uma revisão final efetiva depende da aprovação humana dos trechos e da narração completa.

Relate produção, roteiro, perfil, job e revisão, trechos regenerados e reutilizados, duração, loudness, pico e gate seguinte. Se a execução ficar parcial, indique o estado observado e o ID exato para retomada.
