---
name: clipforge-motion-composer
description: Cria, edita, revisa e exporta composições verticais no ClipForge com camadas de texto, formas, imagens, vídeo e quadros-chave. Use quando o pedido for produzir motion de interface, apresentações curtas ou cenas gráficas editáveis no compositor local.
metadata:
  version: "1.0.0"
---

# Composições verticais no ClipForge

Use **Composições verticais** em `/motion`. Para editar cortes de mídia com transcrição, use o editor de cortes. Para reprocessar um anúncio com kit de marca, prévia de cor ou cache de estágios, siga a [skill de anúncios verticais](../clipforge-vertical-ad/SKILL.md).

## Montar a composição

1. Confirme texto, materiais e duração pelo briefing. Se o usuário pedir uma demonstração, a cena de exemplo de seis segundos serve para conferir a mecânica. Em uma composição existente, abra o projeto e confira a revisão antes de editar.
2. Trabalhe em 1080 × 1920 a 30 fps. Use as primeiras camadas para o fundo e as últimas para o primeiro plano. Importe PNG, JPEG e MP4 H.264 locais cujo uso o usuário autorizou. Uma camada de vídeo fornece imagem à composição e a exportação sai silenciosa.
3. Escolha a entrada e a saída de cada camada e posicione o cursor no quadro que quer editar. A posição, a escala e a opacidade são interpoladas entre quadros-chave. Um cartão pode entrar com opacidade zero e escalar até o tamanho final em 12 a 20 quadros. Use desaceleração ao chegar ao quadro final quando quiser suavizar a parada.
4. Confira a reprodução e os quadros antes, durante e depois de cada movimento. Verifique recorte do texto, sobreposição, tempo de leitura e se o elemento para onde deveria. Salve a revisão usada para a prévia. Quando o pedido for por um plano, entregue o plano em quadros sem criar um projeto.
5. Para exportar, use **Exportar MP4** na revisão escolhida e acompanhe até o job terminar. Confira o resultado e informe a revisão e o arquivo entregue. A publicação externa exige autorização própria.

## Operar pela API

Use a [referência da API de composição](references/motion-api.md) para montar e aplicar o documento, anexar arquivos e acompanhar o job. Preserve o documento atual ao ajustar uma camada. Conflitos de revisão pedem uma nova leitura e reaplicação apenas das mudanças solicitadas.
