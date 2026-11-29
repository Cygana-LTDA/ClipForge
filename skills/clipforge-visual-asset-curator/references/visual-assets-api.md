# API local de assets visuais

Endereços relativos a `/api/production-projects/{productionProjectId}/assets`. Erros de contrato usam `{code,error}`.

| Método e caminho | Efeito |
| --- | --- |
| `GET /` | Biblioteca, cenas com seleção atual, capacidades, bloqueios, disponibilidade dos provedores e auditoria. |
| `GET /{assetId}/content` | Abre o arquivo local do asset. Vídeos aceitam requisições por intervalo de bytes. |
| `GET /credits` | Lista de créditos e restrições das seleções atuais, agrupados por asset com seus IDs de cena. |
| `GET /search` | Busca opcional em `pexels` ou `pixabay` com filtros de orientação, dimensões e duração. |
| `POST /imports/local` | Copia uma mídia autorizada enviada em multipart, valida arquivo e proveniência e retorna `{asset,replayed}`. |
| `POST /downloads` | Transfere um resultado específico autorizado e verifica o arquivo antes de confirmar `{asset,replayed}`. |
| `POST /scenes/{sceneId}/selection` | Registra decisão humana para adicionar, trocar ou retirar um asset. Retorna `{selection,replayed}`. |

As três mutações exigem `Idempotency-Key`. Após escrita, consulte o estado para confirmar a seleção ou asset pelo ID retornado e a auditoria por `requestId`. Use uma chave nova para outra intenção. A mesma chave permite recuperar o efeito original.

### Biblioteca e proveniência

Em `/imports/local`, use os campos multipart `file` e `metadata` (texto contendo JSON). O arquivo pode ser JPEG, PNG, WebP ou MP4/H.264 e ter até 256 MiB. `metadata` exige `title`, `creator`, `license`, `accessedAt` (data ISO), `authorization` e `authorized:true`. Inclua `sourceUrl` quando existir página de origem, `licenseUrl` quando houver termos públicos, `restrictions`, `reviewFlags` e `actor` conforme o caso. Use autoria conhecida ou responsável pelo acervo. Para mídia própria, informe a autorização de uso em `license` e seu contexto em `authorization`.

`reviewFlags` permite `brand`, `identifiable_person` e `sensitive`. Os alertas dependem de inspeção editorial do material. Guarde a justificativa da seleção de um item com alertas em `reason`. Os arquivos completos são materializados em `data/production/visual-assets/media/` pelo SHA-256 e a API confirma formato e dimensões pelo ffprobe.

### Provedores opcionais

Configure `VisualAssetProviders__PexelsApiKey` ou `VisualAssetProviders__PixabayApiKey` no processo local quando o operador tiver acesso. Sem credencial, o provedor aparece como indisponível e as operações locais continuam. A interface indica crédito da fonte e colaborador. Trate chaves como segredos e acesse as consultas apenas na instância local.

Busca exige `provider`, `kind=image|video` e `q`. Aceita `orientation=landscape|portrait|square`, `minWidth`, `minHeight` e, para vídeo, `minDurationSeconds` e `maxDurationSeconds`. A API guarda o primeiro conjunto de até 30 resultados do provedor em cache eletrônico por 24 horas por provedor, tipo e consulta normalizada. Filtros de orientação, resolução e duração refinam esse conjunto local. A resolução efetivamente salva é a lida do arquivo adquirido. A prévia remota é um link de consulta opcional.

Em `/downloads`, envie `{provider,resultId,authorized:true,authorization,reviewFlags?,restrictions?,actor?}`. O `resultId` veio da pesquisa e precisa estar válido no cache. Mantenha a mesma chave para uma repetição após timeout e confira o acervo antes de solicitar qualquer alternativa. O ClipForge adquire um único arquivo em cada solicitação e não vincula a seleção a uma URL remota.

### Gate e cenários de validação

Quando houver roteiro atual aprovado e suas fontes estiverem vigentes, `scenes` usa o ID do parágrafo como ID de cena e informa palavras candidatas de busca. Para a escolha humana, a API recebe `{expectedScriptRevisionId,expectedSelectionId,assetId,confirmed:true,reason?}`. Use `null` explícito em `expectedSelectionId` na primeira escolha e em `assetId` para limpar uma escolha. O ID do evento de limpeza passa a ser a revisão esperada na ação seguinte.

- Em sandbox sem credenciais, importe uma mídia sintética autorizada. Releia biblioteca e conteúdo local após reinício. Verifique hash, dimensões, proveniência e repetição sem duplicidade.
- Em sandbox com roteiro aprovado, confirme a escolha humana, confira os créditos e substitua o arquivo. Uma segunda confirmação usando a seleção anterior deve retornar conflito. Confirmação identificada como agente deve retornar HTTP 403. Marcar alerta e omitir `reason` deve retornar erro.
- Com fixture de provedor, repita uma consulta dentro de 24 horas e confira que o transporte externo foi chamado apenas uma vez. Recuse uma primeira transferência sem autorização explícita. Após salvar, desative o transporte externo e confira que o arquivo e o crédito continuam legíveis.
