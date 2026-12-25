# API local de roteiro (inglês ou pt-BR)

Prefixo `/api/production-projects/{id}/script` na API local. O servidor retorna `{code,error}` para erros de contrato ou de estado.

| Método e caminho | Efeito |
| --- | --- |
| `GET /` | Estado atual, capacidades, bloqueios, revisões, auditoria e gate. |
| `GET /package` | `clipforge.script-package` (v1 em produções `en`, v2 em produções `pt-BR`) com IDs de origem, briefing, pesquisa aprovada, rascunho de trabalho vinculado, roteiro corrente e modelo de duração. |
| `GET /revisions/{revisionId}` | Revisão imutável, hash SHA-256 do documento serializado e decisão individual. |
| `POST /imports/preview` | Validação e duração do `clipforge.script-import` v2 (ou v1, só `en`) sem escrita. |
| `POST /imports/apply` | Mesmo pacote validado, com `Idempotency-Key`. Retorno `{revision,replayed}`. |
| `POST /revisions/{revisionId}/review` | Decisão humana explícita `{decision:"approved"|"rejected",confirmed:true,reason?}` com `Idempotency-Key`. |

### Pacote de importação

Copie do export `productionProjectId`, `briefRevisionId`, `researchRevisionId` e `expectedRevisionId`. Use `null` explícito em `expectedRevisionId` quando ainda não existe roteiro. O corpo inclui `contract: "clipforge.script-import"`, `version: 2` (a v1 continua aceita para roteiros em inglês), `document` e a identidade da execução em `actor` quando escrito por agente. O servidor revalida os IDs do briefing e da pesquisa atuais aprovados em cada escrita.

`document` exige `title`, `language` (`"en"` ou `"pt-BR"`, igual ao `brief.language` do pacote; outro valor dá `invalid_script_language`, e um idioma diferente do briefing dá `script_language_mismatch`), `sections` e `glossary`, e aceita `structure`. A duração estimada usa 165 palavras por minuto em inglês e 180 em pt-BR; em pt-BR as palavras acentuadas contam uma vez. Criado um perfil de voz no idioma do roteiro, `GET /script` traz também `voiceDuration` (`modelId`, `voice`, `speed`, `measured` e `duration`), a mesma conta pelo ritmo daquela voz e pela velocidade do perfil; `measured: false` diz que a voz não tem medida e a conta usou o ritmo do idioma. Sem perfil, o campo vem vazio. A estimativa gravada na revisão e a da prévia da importação não mudam. As seções exigem `id`, `title`, `kind` e `paragraphs`. Com `structure: "free"`, são de 1 a 80 blocos em qualquer ordem, com `kind` `section` (serve para qualquer bloco), `hook`, `development`, `payoff` ou `conclusion`. Sem o campo, o roteiro começa com um `hook`, segue com um a 77 blocos `development` e termina com um `payoff` e uma `conclusion`; é assim que valem os roteiros gravados antes do campo. Outro valor dá `invalid_script_structure`. UUIDs de seções e parágrafos devem ser distintos. Cada parágrafo tem `id`, `text`, `kind`, `claimIds` e `pauseAfterMilliseconds` de 0 a 10000. O roteiro aceita até 80 blocos e 400 parágrafos: 4 e 20 por minuto do vídeo mais longo da produção, que é deitado e vai a 20 minutos. A importação pela tela ainda para em 40 e 200; acima disso, use a API.

| Tipo de parágrafo | Claims aceitos |
| --- | --- |
| `factual` | Pelo menos um claim `verified` com evidência no dossiê fixado. |
| `hypothesis` | Claims `hypothesis` quando citados. Sinalize a hipótese no texto narrado. |
| `dramatization` | Claims `creative` quando citados. Sinalize a dramatização no texto narrado. |
| `editorial` | Lista vazia para frases de organização ou transição sem afirmação factual. |

`glossary` admite até 100 objetos `{term,pronunciation,note?}`, com termos distintos. Para uma abreviatura, descreva como a voz deve pronunciar suas letras ou sua forma expandida. Propriedades desconhecidas e duplicadas invalidam a entrada. Use as evidências em `approvedResearch.document` para conferir o sentido e cobertura dos vínculos. A API valida estrutura e IDs. A pessoa revisa o idioma, cobertura factual, diferenciação entre fato e hipótese e fluidez.

### Retomada e comparação

Os exemplos [válido em inglês, v1](../fixtures/script.valid.json), [válido em pt-BR, v2](../fixtures/script.valid.pt-BR.json), [estrutura livre com ficção](../fixtures/script.valid.free.pt-BR.json) e [inválido](../fixtures/script.invalid.json) usam IDs de laboratório. Para aplicar ao sandbox, substitua os IDs de produção, briefing, pesquisa e revisão esperada com os dados exportados. Vincule IDs de claims verificados do dossiê escolhido. Evite enviar o fixture a uma produção de trabalho.

- Verifique `capabilities.canImport`, faça preview e confirme que `currentRevisionId` permanece igual. Envie o pacote inválido e verifique HTTP 400 e histórico intacto.
- Aplique o arquivo válido com uma chave única. Releia a revisão pelo ID e confirme `documentSha256` e evento `import_script` na auditoria. Após reiniciar a API, repita com o mesmo corpo e chave. A resposta recupera a mesma revisão e o histórico continua intacto.
- Importe outra revisão baseada no atual `expectedRevisionId` e compare os textos pelo GET de cada ID. Reutilizar uma revisão esperada anterior com nova chave retorna conflito. Uma confirmação de agente retorna HTTP 403. Depois da revisão humana, observe `effectiveApprovedRevisionId`.
- Modificar briefing ou pesquisa invalida o roteiro para encaminhamento à narração e preserva a decisão na revisão histórica. Exporte novo contexto quando as duas novas revisões estiverem aprovadas e faça uma nova revisão de roteiro.
