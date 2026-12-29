# Materiais: imagem e B-roll por cena

Conteúdo: [Curar por cena](#curar-por-cena) · [Rotas](#rotas) · [Biblioteca e proveniência](#biblioteca-e-proveniência) · [Peça deitada do ClipForge](#peça-deitada-do-clipforge) · [Assets antigos de bancos de imagem](#assets-antigos-de-bancos-de-imagem) · [Gate e cenários de validação](#gate-e-cenários-de-validação)

## Curar por cena

As cenas saem dos parágrafos do roteiro atual aprovado. Ao retomar, confirme a revisão antes de usar uma seleção anotada.

1. Leia a biblioteca da produção, as cenas, os créditos e as restrições. Para cada cena sem material, proponha a partir do texto e de `scenes[].keywords`: algo que já existe ([a biblioteca de tudo](../../clipforge-asset-library/SKILL.md)), uma peça feita por nós (animação, Cenário 3D, pixel art) ou um arquivo do usuário. O programa não busca em banco de imagem; não procure nem baixe mídia de terceiros por conta própria.
2. Importe só arquivo autorizado, com autor, fonte, licença ou autorização, data da conferência e restrições. Material feito por nós também entra assim, com o módulo e a revisão de origem em `authorization`. Para repetir depois de uma queda, envie os mesmos bytes e metadados com a mesma chave ([operar pela API](operacao.md)).
3. Antes de mostrar, confira licença, restrições, enquadramento e contexto, e sinalize marca, pessoa identificável e conteúdo sensível.
4. A pessoa compara, escolhe, troca ou retira em `/production/{id}`, na área de assets e B-roll. Pare aí e retome pela seleção atual e seu ID.
5. `GET /credits` reúne o que foi escolhido, com autores, fontes, licenças e restrições. Uma revisão nova do roteiro pede conferir quais escolhas ainda servem.

## Rotas

Prefixo `/production-projects/{productionProjectId}/assets`.

| Método e caminho | Efeito |
| --- | --- |
| `GET /production-projects/{productionProjectId}/assets` | Biblioteca, cenas com seleção atual, capacidades, bloqueios e auditoria. |
| `GET /{assetId}/content` | Abre o arquivo local do asset. Vídeos aceitam requisições por intervalo de bytes. |
| `GET /credits` | Lista de créditos e restrições das seleções atuais, agrupados por asset com seus IDs de cena. |
| `POST /imports/local` | Copia uma mídia autorizada enviada em multipart, valida arquivo e proveniência e retorna `{asset,replayed}`. |
| `POST /scenes/{sceneId}/selection` | Registra decisão humana para adicionar, trocar ou retirar um asset. Retorna `{selection,replayed}`. |

## Biblioteca e proveniência

Em `/imports/local`, use os campos multipart `file` e `metadata` (texto contendo JSON). O arquivo pode ser JPEG, PNG, WebP ou MP4/H.264 e ter até 256 MiB. `metadata` exige `title`, `creator`, `license`, `accessedAt` (só a data, `2026-12-24`, sem hora). `invalid_asset_metadata` diz o campo recusado e o que ele espera, ou a linha e a posição do erro de JSON; corrija só o que a mensagem aponta. A conta vale também para trilha e B-roll da Edição, que leem o mesmo `metadata`, `authorization` e `authorized:true`. Inclua `sourceUrl` quando existir página de origem, `licenseUrl` quando houver termos públicos, `restrictions`, `reviewFlags` e `actor` conforme o caso. Use autoria conhecida ou responsável pelo acervo. Para mídia própria, informe a autorização de uso em `license` e seu contexto em `authorization`.

`reviewFlags` permite `brand`, `identifiable_person` e `sensitive`. Os alertas dependem de inspeção editorial do material. Guarde a justificativa da seleção de um item com alertas em `reason`. Os arquivos completos são materializados em `data/production/visual-assets/media/` pelo SHA-256 e a API confirma formato e dimensões pelo ffprobe.

## Peça deitada do ClipForge

O MP4 de 1920 × 1080 do motor de animação ou do estúdio em pixel art aparece inteiro na cena, sem corte nem barra (`docs/index.html#acervo-peca-deitada`). Antes de importar:

- Faça a peça sem legenda própria e deixe o pé livre, de y 780 para baixo: a produção põe a legenda dela ali. Com três linhas, ela começa perto de y 800.
- O som da peça é ignorado. Não ponha nela efeito ou música de que a cena dependa.
- Dê à peça pelo menos a duração da cena; se for mais curta, o último quadro fica parado até o fim.
- Uma peça longa pode servir a várias cenas: cada uma começa no seu `sourceInMilliseconds`, na timeline.
- Confira o tamanho: o limite é 256 MiB por arquivo, e o teste de 10 min em `delivery` deu 492 MiB. Naquela medida cabem uns 5 min; imagem com muito movimento pesa mais.

**Passou do limite?** O perfil `draft` não resolve: a taxa de vídeo pedida é a mesma. Há duas saídas, e nas duas cada parte vira um asset, com a escolha da pessoa por cena:

- fazer peças menores, uma por bloco do roteiro;
- partir o MP4 pronto com o FFmpeg, que não refaz a imagem. Escolha segundos em que uma cena da produção acaba, porque a que atravessar o corte segura o último quadro da parte:

  ```powershell
  ffmpeg -i peca.mp4 -map 0:v:0 -c copy -f segment -segment_times 183,366 -reset_timestamps 1 peca-parte-%d.mp4
  ```

  O corte cai no quadro-chave seguinte, até 1 s depois do pedido. Meça a duração de cada parte com `ffprobe`: `sourceInMilliseconds` conta do começo da parte, não da peça.

## Assets antigos de bancos de imagem

A API não busca nem baixa mídia. `provider` é `local` em todo asset novo; `pexels` e `pixabay` só aparecem em assets gravados quando essa busca existia. Eles abrem, podem ser escolhidos numa cena e saem em `GET /credits` com autor, licença e página de origem: mantenha o crédito ([`#acervo-visual`](../../../docs/index.html#acervo-visual)).

## Gate e cenários de validação

Quando houver roteiro atual aprovado e suas fontes estiverem vigentes, `scenes` usa o ID do parágrafo como ID de cena e informa palavras-chave do texto. Para a escolha humana, a API recebe `{expectedScriptRevisionId,expectedSelectionId,assetId,confirmed:true,reason?}`. Use `null` explícito em `expectedSelectionId` na primeira escolha e em `assetId` para limpar uma escolha. O ID do evento de limpeza passa a ser a revisão esperada na ação seguinte.

- Em sandbox, importe uma mídia sintética autorizada. Releia biblioteca e conteúdo local após reinício. Verifique hash, dimensões, proveniência e repetição sem duplicidade.
- Em sandbox com roteiro aprovado, confirme a escolha humana, confira os créditos e substitua o arquivo. Uma segunda confirmação usando a seleção anterior deve retornar conflito. Confirmação identificada como agente deve retornar HTTP 403. Marcar alerta e omitir `reason` deve retornar erro.
