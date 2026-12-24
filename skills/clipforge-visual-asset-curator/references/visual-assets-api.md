# API local de assets visuais

Endereços relativos a `/api/production-projects/{productionProjectId}/assets`. Erros de contrato usam `{code,error}`.

| Método e caminho | Efeito |
| --- | --- |
| `GET /` | Biblioteca, cenas com seleção atual, capacidades, bloqueios e auditoria. |
| `GET /{assetId}/content` | Abre o arquivo local do asset. Vídeos aceitam requisições por intervalo de bytes. |
| `GET /credits` | Lista de créditos e restrições das seleções atuais, agrupados por asset com seus IDs de cena. |
| `POST /imports/local` | Copia uma mídia autorizada enviada em multipart, valida arquivo e proveniência e retorna `{asset,replayed}`. |
| `POST /scenes/{sceneId}/selection` | Registra decisão humana para adicionar, trocar ou retirar um asset. Retorna `{selection,replayed}`. |

As duas mutações exigem `Idempotency-Key`. Após escrita, consulte o estado para confirmar a seleção ou asset pelo ID retornado e a auditoria por `requestId`. Use uma chave nova para outra intenção. A mesma chave permite recuperar o efeito original.

### Biblioteca e proveniência

Em `/imports/local`, use os campos multipart `file` e `metadata` (texto contendo JSON). O arquivo pode ser JPEG, PNG, WebP ou MP4/H.264 e ter até 256 MiB. `metadata` exige `title`, `creator`, `license`, `accessedAt` (data ISO), `authorization` e `authorized:true`. Inclua `sourceUrl` quando existir página de origem, `licenseUrl` quando houver termos públicos, `restrictions`, `reviewFlags` e `actor` conforme o caso. Use autoria conhecida ou responsável pelo acervo. Para mídia própria, informe a autorização de uso em `license` e seu contexto em `authorization`.

`reviewFlags` permite `brand`, `identifiable_person` e `sensitive`. Os alertas dependem de inspeção editorial do material. Guarde a justificativa da seleção de um item com alertas em `reason`. Os arquivos completos são materializados em `data/production/visual-assets/media/` pelo SHA-256 e a API confirma formato e dimensões pelo ffprobe.

### Assets antigos de bancos de imagem

A API não busca nem baixa mídia. `provider` é `local` em todo asset novo; `pexels` e `pixabay` só aparecem em assets gravados quando essa busca existia. Eles abrem, podem ser escolhidos numa cena e saem em `GET /credits` com autor, licença e página de origem.

### Gate e cenários de validação

Quando houver roteiro atual aprovado e suas fontes estiverem vigentes, `scenes` usa o ID do parágrafo como ID de cena e informa palavras-chave do texto. Para a escolha humana, a API recebe `{expectedScriptRevisionId,expectedSelectionId,assetId,confirmed:true,reason?}`. Use `null` explícito em `expectedSelectionId` na primeira escolha e em `assetId` para limpar uma escolha. O ID do evento de limpeza passa a ser a revisão esperada na ação seguinte.

- Em sandbox, importe uma mídia sintética autorizada. Releia biblioteca e conteúdo local após reinício. Verifique hash, dimensões, proveniência e repetição sem duplicidade.
- Em sandbox com roteiro aprovado, confirme a escolha humana, confira os créditos e substitua o arquivo. Uma segunda confirmação usando a seleção anterior deve retornar conflito. Confirmação identificada como agente deve retornar HTTP 403. Marcar alerta e omitir `reason` deve retornar erro.
