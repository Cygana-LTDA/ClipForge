# Pesquisa por API local

Base padrão `http://127.0.0.1:5187/api`. As rotas abaixo usam `/production-projects/{productionProjectId}/research`.

| Método | Recurso | Resultado |
| --- | --- | --- |
| GET | base da pesquisa | Revisões atuais e históricas, auditoria, capacidades e bloqueios |
| GET | `/revisions/{revisionId}` | Documento imutável e decisão, inclusive revisões anteriores |
| GET | `/package` | Arquivo `clipforge.research-package` v1 |
| POST | `/imports?dryRun=true` | Validação, contagens e bloqueios, sem gravação |
| POST | `/imports` | Nova revisão e confirmação por leitura do detalhe |
| POST | `/revisions/{revisionId}/review` | Decisão humana para a revisão atual |

O pacote de exportação carrega `briefRevisionId`, `brief`, `expectedResearchRevisionId`, `currentRevision` e `planningSource`. Quando houver pauta vinculada, use `planningSource.revision.document` para recuperar materiais, roteiro e tema da revisão encaminhada. Examine autorização e acesso antes de abrir ou compartilhar materiais.

## Importação

O corpo é `{"package":{…},"actor":{…}}`. O pacote é `clipforge.research-import` v1. Use o ID da produção da rota, `briefRevisionId` do pacote exportado e `expectedResearchRevisionId` corrente. Na primeira importação use `null` explícito para essa última propriedade. O documento guarda a ordem dos arrays `sources`, `claims` e `gaps`. Use IDs UUID estáveis ao revisar itens existentes.

- Até 100 fontes, 200 afirmações e 100 lacunas. Informe ao menos uma entrada. O corpo aceita até 4 MiB.
- Registre fonte com `id`, `title`, `url` HTTP(S) sem credenciais, `accessedAt` em `YYYY-MM-DD` sem data futura, `author` e `note` opcionais. Fonte que não é página da internet leva `origin` no lugar de `url`: `document` (arquivo, livro ou papel) ou `calculation` (conta própria). Nela, `note` é obrigatória e diz qual é o documento e onde está, ou mostra a conta.
- Registre afirmação com `id`, `text`, `classification`, `evidence` e `note` opcional. Use `verified` com pelo menos uma evidência e `conflicting` com duas ou mais. `hypothesis` e `creative` aceitam evidências quando houver. Cada evidência tem `sourceId` e `excerpt`. Limite de dez evidências por afirmação.
- Registre lacuna com `id` e `description`. A decisão de aprovação exige uma revisão sem lacunas abertas e afirmações conflitantes. Depois de resolvê-las, envie um novo documento.

O parser recusa campos desconhecidos, chaves duplicadas, tipo incorreto, versão incompatível e referências a fontes ausentes. O POST em modo de escrita aceita `Idempotency-Key`. Envie a mesma chave e o mesmo conteúdo para retomar uma tentativa sem criar outra revisão. O `audit` conserva o `requestId` do primeiro comando gravado.

Use [pacote válido](../fixtures/research-import.valid.json), [pacote com fonte sem página](../fixtures/research-import.source-without-page.json) e [versão incompatível](../fixtures/research-import.incompatible.json) em um sandbox. Nos três, substitua os IDs de produção e de briefing pelos IDs do sandbox. A [referência ausente](../fixtures/research-import.invalid-evidence.json) mantém versão compatível para testar a validação de evidências.

## Retomada e revisão

1. Em sandbox vazio, crie uma produção e grave a aprovação humana do briefing de teste.
2. Exporte o pacote, preencha os IDs da fixture válida, valide em `dryRun` e confirme que a revisão ainda está ausente. Importe com uma chave nova e confirme o ID da revisão e a auditoria pelo GET do detalhe.
3. Reinicie a API do sandbox, repita o comando com a mesma chave e leia o histórico. As contagens de revisão e auditoria permanecem as mesmas. Os fixtures inválidos retornam 400 sem gravação.
4. Na revisão factual, use os nomes semânticos do navegador em `/production/{id}` para navegar por fontes, evidências e histórico. Mostre bloqueios e peça à pessoa a decisão sobre a revisão vigente. A UI ou o operador registra `decision` como `approved` ou `rejected` com `confirmed: true` e motivo opcional.
5. Compare duas revisões em caso de disputa. Reporte o conteúdo preservado, a decisão vigente e o próximo passo. Uma revisão analisada anteriormente permanece no histórico quando um novo dossiê ou briefing passa a ser corrente.
