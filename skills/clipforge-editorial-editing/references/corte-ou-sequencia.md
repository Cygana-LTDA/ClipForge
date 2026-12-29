# Corte ou sequência: qual está aberto

A área **Edição** guarda duas coisas com o mesmo nome de «edição», e cada uma tem documento, rotas e recursos próprios. Confira qual é antes de mudar qualquer coisa: um pedido como «muda a legenda» cai em lugares diferentes.

| | Corte | Sequência |
|---|---|---|
| O que é | um intervalo do original, com número e MP4 próprios | a montagem do projeto, com vários trechos e versões; o clipe montado também é uma |
| Na tela, em `/editing/{id}` | área **Cortes**, botão **Editar** no cartão: abre o editor com o **Inspetor** | área **Editar**, com a linha do tempo e **Versões gravadas** |
| Pela API | `/clips/{id}/edit` | `/projects/{id}/sequence` |
| Como mudar | [mudar um corte pronto](../../clipforge-clips-from-video/references/editor-do-corte.md) | esta Skill |
| Não tem | mais de um enquadramento, música, cor, B-roll, título com tempo próprio | número, barra e título animado do corte simples |

**Como saber.** Pergunte pelo arquivo ou pela tela que a pessoa vê. Pela API, `GET /projects/{id}/clips` lista os cortes, e `GET /projects/{id}/sequence` traz `currentRevisionId`, vazio quando não há sequência. Se há os dois e o pedido não diz, pergunte.

Um corte vira trecho de uma sequência por **Cortes que você já fez**, ao começar uma montagem, ou por **Inserir**, com **De um corte pronto**. Dali em diante são separados: mudar um não muda o outro.

## Trazer de volta uma fala cortada

Num corte simples, mude as [bordas](../../clipforge-clips-from-video/references/editor-do-corte.md#mudar-o-começo-ou-o-fim). Numa sequência, um trecho **não cresce**: `trim` só tira. O original continua inteiro, e há três caminhos:

1. **Acabou de cortar.** **Desfazer** (`undo`), quantas vezes precisar, ou **Voltar a esta** numa versão anterior. O que foi feito depois dela sai junto. **Refazer** (`redo`) traz de volta o que foi desfeito, até a próxima edição ([regra](../../../docs/index.html#desfazer-refazer)).
2. **É um clipe montado e você tem o JSON.** Mude `startSeconds` ou `endSeconds` do trecho e aplique o documento de novo, com a versão atual em `expectedCurrentRevisionId`. Ele substitui a sequência: ajustes feitos na Edição depois da montagem não vêm. É também o caminho da tela dividida, que são dois trechos ao mesmo tempo.
3. **Pela sequência**, nas mesmas mudanças que esperam:
   - `insert` (**Trechos → Inserir**, **Da gravação original**, **Pelas palavras da fala**), com `atFrame` no começo do trecho antigo e `placement: "ripple"`. Em `words`, vá da primeira palavra que falta até a última do trecho antigo; o trecho novo acaba junto com ela. Inserir só a palavra que falta come a pausa entre ela e a seguinte.
   - `delete` no trecho antigo, com `gap: "close"`.
   - O trecho novo entra sem legenda, enquadramento, cor nem volume. Copie do antigo os grupos de `finish-*`, somando às chaves os quadros que entraram antes, e refaça `word-captions`.

   B-roll, gráfico, título com tempo próprio e música ficam no quadro em que estavam: confira cada um depois.

## O JSON do clipe montado se perdeu

A API não guarda o JSON que você mandou, só a versão que saiu dele. `GET /projects/{id}/sequence/revisions/{revisionId}` devolve essa versão em `document`: os trechos com os segundos do original e, em `assembly`, o acabamento de cada um, os títulos e a música.

- Mudança pequena: ajuste a sequência direto, com esta Skill.
- Mudança grande: reescreva o JSON a partir daí. Um trecho de tela dividida ou de câmera com jogo aparece como dois, um deles na faixa `video-2`. Antes de aplicar, simule em `/montage/preview` e compare um quadro com o do clipe pronto.

Desta vez, guarde o JSON ao lado do MP4.

## Achar «o clipe de ontem»

Não há uma lista única dos clipes montados.

1. `GET /projects` traz os projetos, do importado por último ao mais antigo, com nome, arquivo e data. Cada um já lista os cortes simples dele em `clips`, com título e `createdAt`.
2. Para os montados, leia `GET /projects/{id}/sequence` de cada projeto: `history` traz `number`, `name` e `createdAt` de cada versão. A data do projeto é a da importação, e o clipe de ontem pode estar num projeto antigo: não pare no primeiro.
3. As datas estão em UTC. O que foi feito ontem à noite no Brasil pode aparecer com a data de hoje.
4. Mostre o nome, a data e um quadro do que achou, e confirme com o usuário antes de mudar.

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
