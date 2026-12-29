---
name: clipforge-content-radar
description: Executa ou retoma pesquisas de tendência no Radar de Conteúdo do ClipForge, nos modos Lotus, Clipes e Canal Dark. Use quando o usuário pedir uma rodada de pesquisa, comparar sinais e concorrentes, priorizar ideias ou registrar um relatório do Radar.
metadata:
  version: "1.4.0"
  requests: "o que está em alta?; me dá ideias de vídeo; pesquisa os concorrentes; roda o radar"
  creates: "no: pesquisa e registra; o que é boa pauta vem da ficha do canal"
  why-own-skill: "Não é capítulo de clipforge-narrative-production: a pauta serve a qualquer tipo de vídeo, e o registro é um banco próprio."
---

# Radar de Conteúdo

Execute a pesquisa no navegador e registre o resultado no Radar local, que é a tela `/radar`. Use esta rotina para descobrir e revisar pautas. A edição de cortes, a produção e a publicação seguem os fluxos próprios do ClipForge.

## Passo a passo

1. **Definir a rodada.** Identifique o modo, tema ou recorte e a região e o idioma desejados. Se o modo estiver claro pelo pedido, use-o; senão, veja [Modo e gravação](#modo-e-gravação). Use a data da nova coleta. Ao retomar uma rodada existente, mantenha o ID e os bytes do pacote já preparado.
2. **Carregar a configuração.** Localize o checkout do ClipForge que contém `radar/AGENTS.md`. Quando houver worktrees, use a branch ou instância indicada pelo usuário. Leia o `AGENTS.md` do Radar e somente o JSON do modo em `radar/config/`. Combine os parâmetros com o pedido e com a ficha do canal, quando houver ([onde fica](../../canais/README.md#a-ficha)): o que é uma boa pauta vem de lá. Registre as configurações iniciais usadas e as lacunas de personalização que afetem as ideias.
3. **Consultar o histórico.** Verifique a instância local com `GET /api/radar`. Confira fichas do mesmo modo, ângulos anteriores, chaves e status. Leve essa lista para a triagem e reabra pesquisas anteriores quando precisarem de comparação. Na implantação padrão, o painel fica em `http://127.0.0.1:5173/radar` e a API em `http://127.0.0.1:5187/api/radar`. Se a instância estiver indisponível, prossiga com a coleta e preserve o pacote para importar quando ela voltar.
4. **Pesquisar no navegador.** Abra as fontes pertinentes do modo e use as janelas de 24 horas, 7 dias e 30 dias onde a plataforma as oferece. Confirme que cada filtro atualizou os resultados e registre a janela efetiva, inclusive para transmissões ao vivo e listas com datas misturadas. Anote por consulta a URL, o termo, a região, o horário com fuso e o que a página exibiu. Registre CAPTCHA, login, indisponibilidade ou lacuna da fonte e siga com as demais fontes públicas autorizadas.
5. **Identificar sinais e concorrentes.** Examine consultas relacionadas e em ascensão, resultados com data recente, criadores, títulos, ganchos, formatos e referências relevantes ao modo. Compare a oferta da amostra com o ângulo proposto. Em Clipes, indique o capítulo ou intervalo conferido, ou marque a decupagem como pendente. Em Lotus, vincule a ideia ao público e ao serviço. Título, abertura e thumbnail são sugestões no jeito do canal, não fórmula do que está em alta; em Canal Dark, proponha a thumbnail junto ao título, quando o ângulo estiver definido.
6. **Preservar a evidência.** Baixe exportações oficiais disponíveis e preserve seus bytes. Quando o navegador não devolver o arquivo, registre a falha e preserve o trecho visível. Vincule cada trecho ou exportação à consulta. Conserve unidade, texto arredondado e faixa como exibidos. Identifique índices do Trends, contagens de visualizações e espectadores simultâneos pelo que cada métrica realmente mede.
7. **Cruzar e evitar repetições.** Compare os sinais por tema e janela. Registre evidências que convergem, divergem ou vêm de uma única fonte. Reuse a chave quando houver evolução da mesma oportunidade. Use chave nova para outro ângulo. Distinga observações, estimativas e interpretações. Descreva lacunas de concorrência como hipóteses quando o recorte for pequeno.
8. **Pontuar e preparar o pacote.** Aplique a rubrica do `radar/AGENTS.md` e ordene por nota editorial. Monte o relatório e as fichas pelo `radar/pacote-modelo.json`, com ações, dados observados, justificativa e rascunhos de roteiro quando úteis. Registre uma rodada com zero ideias se a coleta não sustentar uma recomendação. Em Clipes, se o material não estiver autorizado, mantenha o candidato como referência e indique a condição para produzir.
9. **Validar e registrar.** Na seção **Importar pesquisa**, escolha **Validar pacote** ou envie o JSON a `POST /api/radar/imports/preview`. Confira modo e efeitos por chave. Para uma rodada solicitada no Radar, aplique os mesmos bytes em **Adicionar ao Radar** ou `POST /api/radar/imports/apply`. Se a resposta se perder, consulte o histórico pelo ID antes de repetir. O mesmo pacote pode ser reenviado sem criar outra rodada. Quando o usuário pedir prévia, entregue o resultado da validação e o pacote preparado.
10. **Conferir e entregar.** Leia novamente `GET /api/radar`. Confirme o ID, as fichas, as consultas e as capturas e abra o relatório pelo dashboard ou por `GET /api/radar/runs/{id}/report`. Entregue o link do painel e do relatório, as oportunidades prioritárias e um resumo dos dez passos com o resultado de cada um. Indique as etapas parciais ou inaplicáveis, os motivos e o ponto exato de retomada. Se o registro estiver pendente, entregue o pacote e informe o último efeito confirmado.

## Modo e gravação

**O usuário não disse o modo.** Os modos são três, e a rodada gravada precisa de um: `lotus` (ideias para as marcas da Lotus), `clipes` (o que cortar de vídeos longos e lives) e `canal-dark` (tema para canal sem rosto). Faça uma pergunta só, com os três e o que você entendeu. Não escolha por ele, nem pelo modo da última rodada. Se o canal dele não cabe em nenhum, ou não há a quem perguntar, pesquise e responda sem gravar.

**Pedido solto não autoriza gravar.** «O que está em alta?» é uma pergunta: pesquise nas fontes públicas, só lendo, e responda na conversa, com link, data, região e o que não deu para ver. Não envie nada a `imports/apply`. No fim, ofereça registrar no Radar.

| O que ele pediu | O que gravar |
|---|---|
| «roda o radar», «registra essa pesquisa» | a rodada, com `imports/apply` |
| «avalia», «mostra antes» | nada: pacote pronto e `imports/preview` |
| Uma pergunta | nada, nem pacote |

## Preparar e baixar referências em vídeo

Durante a coleta, registre cada URL direta de vídeo relevante como uma evidência própria. Use o campo URL da consulta para o endereço exato do vídeo e descreva no texto observado por que ele importa. Preserve as páginas de busca e filtros em evidências separadas. Em Clipes, informe o intervalo que de fato conferiu ou marque a decupagem como pendente.

Depois de aplicar a rodada, abra **Histórico → Referências em vídeo** ou consulte `GET /api/radar/runs/{id}/references`. Selecione os vídeos observados e escolha o formato por item. Execute o download só depois que o usuário confirmar a autorização de cada mídia ou indicar a licença aplicável. Registre a base da autorização e, quando houver, o link da licença. Use o UUID da seleção para retomar uma requisição já feita. Confira o briefing, o manifesto e os estados dos itens. A pasta de referências fica separada da biblioteca de edição. Não converta uma consulta, canal, perfil ou link indisponível em um download.

Pela API, tudo fica sob `/api/radar/runs/{id}/references`: `POST` pede o lote autorizado, `/{batchId}/items/{index}/retry` repete só o item que falhou, `/{batchId}/briefing` e `/{batchId}/manifest` baixam o resumo e a lista do lote, e `/{batchId}/items/{index}/media` abre o vídeo ou o áudio já baixado. Uma captura da rodada abre em `/api/radar/runs/{id}/captures/{nome}` ([rotas](../../docs/index.html#api)).

## Depois da rodada

- **Baixar o que foi gravado:** `GET /api/radar/runs/{id}/package` devolve o pacote com os mesmos bytes, e `GET /api/radar/runs/{id}/scripts/{key}`, o rascunho de roteiro de uma ideia.
- **Marcar o que aconteceu com uma ideia:** `PUT /api/radar/ideas/{mode}/{key}/status` com `{"expectedStatus": "…", "status": "…"}`, ou pelo painel. `expectedStatus` é o que você leu; se mudou, leia de novo. O status é decisão do usuário.
- **Levar o banco de ideias para outro lugar:** `GET /api/radar/ideas/export` devolve todas, num JSON `clipforge.radar-idea-bank` v1.

As notas expressam prioridade editorial. Preserve as evidências originais e os limites da coleta. A rodada pesquisa e grava dados localmente. Publicações, mensagens, alterações de conta, mídia de terceiros e consultas pagas exigem autorização no fluxo correspondente.
