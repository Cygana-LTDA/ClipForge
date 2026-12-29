# Corte ou sequência: qual está aberto

A área **Edição** guarda duas coisas com o mesmo nome de «edição», e cada uma tem documento, rotas e recursos próprios. Confira qual é antes de mudar qualquer coisa: um pedido como «muda a legenda» cai em lugares diferentes.

| | Corte | Sequência |
|---|---|---|
| O que é | um intervalo do original, com número e MP4 próprios | a montagem do projeto, com vários trechos e versões; o clipe montado também é uma |
| Na tela, em `/editing/{id}` | parte **Cortes**, botão **Editar**: abre o editor com o **Inspetor** | parte **Sequência**, com **Histórico de versões** e **Montagem** |
| Pela API | `/clips/{id}/edit` | `/projects/{id}/sequence` |
| Como mudar | [mudar um corte pronto](../../clipforge-clips-from-video/references/editor-do-corte.md) | esta Skill |
| Não tem | mais de um enquadramento, música, cor, B-roll, título com tempo próprio | número, barra e título animado do corte simples |

**Como saber.** Pergunte pelo arquivo ou pela tela que a pessoa vê. Pela API, `GET /projects/{id}/clips` lista os cortes, e `GET /projects/{id}/sequence` traz `currentRevisionId`, vazio quando não há sequência. Se há os dois e o pedido não diz, pergunte.

Um corte vira trecho de uma sequência por **Revisões salvas de cortes**. Dali em diante são separados: mudar um não muda o outro.

## Caixa na palavra falada

A caixa que anda atrás da palavra que está sendo dita só existe em parte do sistema:

| Onde | Existe? |
|---|---|
| Sequência e clipe montado | sim: [`highlight.box`](legenda-e-titulo.md#destaque-e-fonte-pesada) |
| Corte simples | não: a palavra muda de cor. O estilo `tiktok` tem um fundo escuro parado |
| Anúncio vertical | não a que anda: há caixa atrás de cada palavra (`captions.style.box`) e pílula nas palavras marcadas com `*` ([legenda do anúncio](../../clipforge-vertical-ad/references/legenda.md)) |
| Animação do motor | só nas palavras escolhidas em `keywords`, quando são ditas ([documento](../../clipforge-animation-composer/references/document.md)) |
| Produção narrativa | não: a legenda é por parágrafo |

Pediram a caixa num corte simples? Refaça-o como clipe montado, e diga que ele perde o número, a barra e o título animado.
