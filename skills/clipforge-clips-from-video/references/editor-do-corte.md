# Mudar um corte pronto

Vale para o **corte simples**. Um clipe montado é uma sequência: mude o documento dele ou use a [`clipforge-editorial-editing`](../../clipforge-editorial-editing/SKILL.md).

Na tela, abra o projeto em **Edição** e escolha o corte. Ali estão a prévia, a transcrição, a linha do tempo e o inspetor, com **Desfazer** e **Refazer**. Pela API (`http://127.0.0.1:5187/api`):

| Rota | Efeito |
|---|---|
| `GET /clips/{id}/edit` | O documento que vale agora. Sem nenhuma edição salva, `id` vem `null` e `revisionNumber`, 0. |
| `GET /clips/{id}/edit-revisions` | Todas as versões salvas. |
| `POST /clips/{id}/edit-revisions` | Salva uma versão nova, com `{ expectedCurrentRevisionId, document }`, e **já agenda o render**. |
| `PUT /clips/{id}/edit` | Volta a uma versão salva, com `{ revisionId, expectedCurrentRevisionId }`, e agenda o render. |

1. Leia `GET /edit`. Guarde o `id` (pode ser `null`) e o documento inteiro.
2. Mude só o que foi pedido e mantenha o resto, inclusive os `id` das legendas.
3. Mostre a mudança ao usuário antes de salvar. Não existe simulação: cada `POST` cria uma versão e um render.
4. Envie com o `id` lido em `expectedCurrentRevisionId`. Se alguém salvou no meio, a API recusa: leia de novo e junte as mudanças.
5. Espere o render e confira o MP4. Nada se perde: a versão anterior continua no histórico, mas o arquivo final passa a ser o da versão atual.

## O documento

| Parte | O que muda | Limites do programa |
|---|---|---|
| `startSeconds`, `endSeconds` | As bordas, em segundos do vídeo | Dentro do vídeo |
| `layout` | `scale`, `positionX`, `positionY` e o recorte `cropX`, `cropY`, `cropWidth`, `cropHeight` | Escala de 0,5 a 3; posição de −1 a 1; recorte em fração da imagem, com pelo menos 0,1 em cada lado |
| `audio` | `volume`, `fadeInSeconds`, `fadeOutSeconds` | Volume de 0 a 2; as duas passagens juntas cabem no corte |
| `captions` | `enabled`, `style`, `styleOptions` e os `cues`: `id`, `startSeconds`, `endSeconds`, `text` | Tempo contado do começo do corte e dentro dele; até 500 caracteres; `id` sem repetir |
| `appearance` | Fundo, número, título e barra ([caption-styles.md](caption-styles.md)) | |

`schemaVersion` é 1. Ao mudar o texto de uma legenda, ponha `"wordTimes": true` nela: cada palavra guarda o tempo em que foi falada. Sem isso, a legenda acende inteira.

Mudar as bordas não muda os `cues` sozinho: ajuste os que sobraram para fora. O corte simples não tem mais de um enquadramento, música, cor nem B-roll.
