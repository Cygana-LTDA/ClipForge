---
name: clipforge-english-scriptwriter
description: Prepara, valida e importa revisões de roteiro narrativo em inglês ou pt-BR para o ClipForge usando o dossiê aprovado e o rascunho vinculado, quando disponível. Use para escrever, comparar e retomar roteiros pela API local.
metadata:
  version: "1.4.0"
---

# Preparar roteiro narrativo (inglês ou pt-BR)

Leia a [referência do contrato](references/script-api.md) e consulte `GET /api/production-projects/{id}/script` na instância ClipForge indicada. Use o ID estável da produção e da revisão para retomar. Se o estado bloquear a importação, exponha o briefing ou dossiê que aguarda revisão humana e pare nesse ponto.

O jeito de contar (abertura, estrutura, tom, tamanho das frases) vem da ficha do canal ou é construído antes com o usuário, pelo [passo comum](../../canais/README.md); o teste pequeno aqui é um parágrafo para ler em voz alta. A estrutura é livre: com `document.structure: "free"`, o roteiro tem de 1 a 40 blocos `section`, na ordem que a história pedir. Quem quiser gancho, desenvolvimento, desfecho e conclusão deixa `structure` de fora e usa `hook`, `development`, `payoff` e `conclusion` nessa ordem.

Antes de escrever, abra [escrever para a voz e classificar](references/writing.md) se houver conta, medida ou símbolo no texto, ou se a peça for ficção.

1. Exporte `clipforge.script-package`: v1 numa produção em inglês, v2 numa produção pt-BR (`brief.language`). Use `workingDraft.revision.document` como ponto de partida editorial quando o projeto veio de Planejamento. As notas, materiais e rascunho de trabalho podem estar no idioma do editor. Use o briefing para orientar duração e público e o dossiê aprovado para as afirmações.
2. Monte `clipforge.script-import` v2 com `document.language` igual ao idioma do briefing (`en` ou `pt-BR`; a v1 ainda é aceita, só para `en`), nos blocos da estrutura escolhida. Escreva texto narrável natural no idioma do briefing. Números, datas, dinheiro e siglas vão como se escrevem, porque a narração os passa para extenso; sinal de conta vai em palavras. Divida trechos que misturam afirmações factuais, hipótese e dramatização. Inclua os IDs dos claims em cada parágrafo factual e marque hipótese e trecho dramatizado também nas palavras que o público vai ouvir. Fato inventado nunca é `factual`: numa história de ficção, ele é `dramatization`. Reserve o tipo editorial para transições sem afirmações. Use o glossário para casos de pronúncia que precisem de orientação e preserve IDs de blocos e parágrafos que continuam representando o mesmo conteúdo narrativo.
3. Em `dry-run`, envie o pacote a `POST /imports/preview`. Confira as revisões de origem, a revisão esperada, o hash e a duração estimada. Compare a duração com o briefing e indique diferenças relevantes. A calibração de referência usa Kokoro `am_michael` a 165 palavras por minuto em inglês e a voz `voxcpm2:clone-user` a 180 palavras por minuto em pt-BR, mais as pausas explícitas. Se a produção já tem um perfil de voz no idioma do roteiro, `GET /script` traz também `voiceDuration`, a conta pelo ritmo daquela voz; é ela que se compara com o briefing. Prévia e estimativa não materializam áudio.
4. Em `apply`, guarde o corpo exato e o `Idempotency-Key` antes de chamar `POST /imports/apply`. Inclua `actor.requestId`, `actor.agentRunId`, `actor.skill=clipforge-english-scriptwriter` e `actor.skillVersion=1.4.0`. Após a escrita, releia a revisão e o estado. Confira hash, IDs de origem e `audit.requestId`. Em caso de resposta perdida, reenvie a mesma intenção com a chave original. Para um conflito de revisão, releia o contexto e faça outra prévia.
5. Entregue o link da produção, ID e número da revisão e as fontes correspondentes. Pare em `pendingHumanGate.kind=script_review`. A pessoa compara fatos e evidências, lê o roteiro no idioma do briefing, confere a abertura e o uso editorial do glossário e registra sua decisão em sua própria sessão. Retome pelo campo `effectiveApprovedRevisionId` e pela auditoria. A aprovação histórica fica visível ainda que uma substituição reabra o gate.

Para arquivos de texto legíveis, use **Importar roteiro de texto**. Escolha a estrutura (livre, com um título `#` por bloco, ou os quatro blocos), classifique os parágrafos, vincule as afirmações do dossiê e valide a prévia antes de salvar a revisão para análise.

No navegador, abra `/production/{id}` e a área de roteiro para comparar com o dossiê de origem e consultar revisões. Use controles pelos seus nomes semânticos. A Skill usa a API pública para confirmar todos os efeitos persistidos.

Informe modo, IDs de produção, briefing, pesquisa e roteiro, versão da Skill, efeito confirmado e próximo gate humano. Ao parar com trabalho parcial, indique o estado observado e os dados necessários para retomada.
