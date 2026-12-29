# Mudar um corte pronto

Vale para o **corte simples**. Um clipe montado é uma sequência: mude o documento dele ou use a [`clipforge-editorial-editing`](../../clipforge-editorial-editing/SKILL.md). Lá um trecho não cresce: para trazer de volta uma fala cortada, há [três caminhos](../../clipforge-editorial-editing/references/corte-ou-sequencia.md#trazer-de-volta-uma-fala-cortada). Não sabe qual é, ou não acha o clipe? [Corte ou sequência](../../clipforge-editorial-editing/references/corte-ou-sequencia.md).

Conteúdo: [O documento](#o-documento) · [Mudar o começo ou o fim](#mudar-o-começo-ou-o-fim)

Na tela, abra o projeto em **Edição**, vá a **Cortes** e use **Editar** no corte. Ali estão a prévia, a transcrição, a linha do tempo e o inspetor, com **Desfazer** e **Refazer**. Pela API (`http://127.0.0.1:5187/api`):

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

O texto de cada legenda é livre: dá para escrever a tradução, mantendo o tempo da legenda inteira. Palavra traduzida não tem tempo próprio, e a legenda acende de uma vez.

O corte simples não tem mais de um enquadramento, música, cor nem B-roll.

## Mudar o começo ou o fim

O tempo das legendas conta **do começo do corte**, e nem a tela nem a API as movem quando ele muda: mudar só `startSeconds` atrasa ou adianta todas pela mesma diferença. O render sai assim, sem aviso; a API só recusa quando uma legenda passa do fim do corte.

Do fim, só muda o que ficou para fora ou entrou de novo. Do começo, conserte todas, no mesmo pedido em que muda a borda:

1. Para cada legenda, some a diferença ao começo e ao fim dela: `novo = antigo + (começo antigo − começo novo)`. Começo de 100 s para 97 s: some 3. De 100 s para 102 s: tire 2.
2. Tire a legenda que ficou inteira fora do corte e apare a que atravessa a borda.
3. A fala que passou a entrar **não tem legenda**. Leia as palavras dela na transcrição (`GET /projects/{id}/transcript`), e escreva as legendas novas: `id` sem repetir, até 500 caracteres, e tempo igual ao da palavra no vídeo menos o começo novo. Texto igual à fala, com as bordas nos tempos das palavras, acende palavra por palavra; senão, use `"wordTimes": true`.
4. Confira no MP4 a primeira legenda, uma do meio e a última.

**O outro caminho** é criar um corte novo com o intervalo certo: a legenda já sai pronta. Ele ganha outro número, e os ajustes do antigo (texto corrigido, enquadramento, volume) se refazem. Vale mais quando entra muita fala ou quase nada tinha sido ajustado. Diga ao usuário qual dos dois vai usar.
