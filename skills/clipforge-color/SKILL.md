---
name: clipforge-color
description: Guia de cor do ClipForge, da correção ao visual. Use quando o pedido for só de cor (corrigir, igualar tomadas, acertar pele, HDR, Log, LUT, estilo, máscara, halo, grão) ou quando alguém for mudar o código da cor. Para montar ou editar o vídeo use clipforge-editorial-editing; para o anúncio inteiro, clipforge-vertical-ad.
metadata:
  version: "1.0.2"
  requests: "corrige a cor desse vídeo; a pele ficou laranja; deixa com cara de filme; iguala a cor dos dois takes; usa essa LUT"
  creates: "no: aponta o caminho; quem escolhe o visual é o usuário ou a ficha do canal"
  why-own-skill: "Não é capítulo de clipforge-editorial-editing: serve à Edição, ao anúncio e a quem muda o código da cor."
---

# Cor no ClipForge

Este arquivo só aponta o caminho. **Ache a sua linha numa das tabelas e abra apenas o que ela pede.** Não leia tudo: cada
assunto está num arquivo só, e a arquitetura se lê por seção.

## O que vale sempre

- **Cor é opção.** Sem pedido, a imagem sai como foi gravada. Quem escolhe o estilo é o usuário ou a [ficha do canal](../../canais/README.md).
- **Converter vem antes de corrigir.** Gravação HDR ou Log ganha primeiro a camada de conversão. HDR o programa sabe; Log é suspeita, e a câmera é resposta do usuário.
- **Medir não aprova.** Uma proposta automática ou um número bom só vira cor final depois que o usuário olhar a pele, o branco e as sombras.
- **A conta mora num lugar só**, no Core em C#. Tela, vídeo e anúncio aplicam a tabela pronta e nunca refazem a conta.

## Usar a cor

| Pedido | Abra |
|---|---|
| Corrigir, igualar, acertar a pele, aplicar ou guardar estilo, pôr halo ou grão, **pela tela** | [Cor na tela](../clipforge-editorial-editing/references/cor-na-tela.md) |
| O mesmo **pela API**, converter HDR ou Log, importar LUT, dar cor à sequência inteira | [Cor pela API](../clipforge-editorial-editing/references/cor-pela-api.md) |
| Mudar só o rosto, a pele, a pessoa, o fundo ou um objeto, pela API | [Máscara de cor](../clipforge-editorial-editing/references/mascara-de-cor.md) |
| Cor num anúncio vertical | [`grade` do `edit.json`](../clipforge-vertical-ad/references/edit-json.md#cor-grade-como-objeto) e [ajuste da Edição no `grade`](../clipforge-vertical-ad/references/edit-json-extras.md#ajuste-de-cor-da-edição-no-grade) |
| Saber se uma função existe e onde ela fica | [`#cor-funcoes`](../../docs/index.html#cor-funcoes) |

## Mudar o código da cor

Leia primeiro [Mudar o código da cor](references/mudar-o-codigo.md): onde cada parte mora, a ordem de trabalho e os testes.
Depois, só a seção da arquitetura do que você vai mexer:

| Vai mexer em | Seção |
|---|---|
| Controles, curvas, ordem da conta, versão da conta | [`#cor`](../../docs/index.html#cor) |
| Estilos, malha de cor, lista de camadas | [`#cor-estilos`](../../docs/index.html#cor-estilos) |
| HDR, Log e LUT importada | [`#cor-entrada`](../../docs/index.html#cor-entrada), [`#cor-luts`](../../docs/index.html#cor-luts) |
| Máscara, pele, pessoa | [`#cor-mascaras`](../../docs/index.html#cor-mascaras) |
| Halo e grão | [`#cor-halo-grao`](../../docs/index.html#cor-halo-grao) |
| Corrigir, igualar e pele no automático | [`#cor-automatico`](../../docs/index.html#cor-automatico), [`#cor-outro-projeto`](../../docs/index.html#cor-outro-projeto) |
| Vídeo final e cor animada | [`#cor-render`](../../docs/index.html#cor-render) |
| Prévia ao vivo e área Cor da tela | [`#cor-previa`](../../docs/index.html#cor-previa), [`#cor-tela`](../../docs/index.html#cor-tela) |
| Mensagem de recusa | [`#cor-recusas`](../../docs/index.html#cor-recusas) |
| Cor da sequência inteira, estilos salvos | [`#cor-sequencia`](../../docs/index.html#cor-sequencia), [`#cor-salvos`](../../docs/index.html#cor-salvos) |
| Cor no anúncio | [`#cor-anuncio`](../../docs/index.html#cor-anuncio) |
| Rotas | [`#api-cor`](../../docs/index.html#api-cor) |
