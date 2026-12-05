---
name: clipforge-motion-composer
description: Cria, edita, revisa e exporta carrosséis em vídeo no ClipForge. Use para montar cards verticais, títulos animados, transições e trilhas locais em um MP4 com revisões imutáveis.
metadata:
  version: "1.1.0"
---

# Carrossel em vídeo no ClipForge

Use **Carrossel em vídeo** em `/motion`. Para editar cortes de mídia com transcrição, use **Edição** em `/editing`. Para reprocessar um anúncio com kit de marca, prévia de cor ou cache de estágios, siga a [skill de anúncios verticais](../clipforge-vertical-ad/SKILL.md).

Para reaproveitar a dissolução, o deslize de entrada ou a tipografia de título em material montado na sequência de Edição, use os parâmetros da [Skill de edição editorial](../clipforge-editorial-editing/SKILL.md#aplique-acabamento-à-sequência) sobre a revisão da sequência.

## Montar o carrossel

1. Confirme texto, materiais e duração pelo briefing. Crie o carrossel ou comece com as duas cenas de exemplo. Para editar um carrossel existente, confira a revisão antes de escrever.
2. Em **Cenas**, escolha a ordem, a duração e a transição de entrada de cada card. Use **Título animado** ou **Cartão de destaque** como ponto de partida. Cada modelo mantém suas camadas editáveis. Revise a leitura de cada card antes de reduzir sua duração.
3. Organize as camadas de trás para frente. PNG, JPEG e MP4 H.264 locais podem servir de material visual. Cada cena usa quadros-chave de posição, escala e opacidade. Para uma entrada curta, comece com opacidade zero e chegue à posição final em 12 a 20 quadros com desaceleração.
4. Em **Trilha de áudio**, use um MP3, WAV PCM ou M4A AAC autorizado. Confira a entrada, a saída, o recorte na fonte, o nível e os fades. Faça a escuta junto com a prévia. Revisões v1 conservam o render silencioso. A ação **Organizar em cenas e adicionar áudio** prepara uma nova revisão v2 quando for preciso.
5. Confira a prévia antes, durante e depois de cada transição e verifique a trilha junto com os movimentos. Use **Exportar MP4**, aguarde a conclusão do job e confira o arquivo. Registre a revisão exata. A publicação externa exige autorização própria.

## Operar pela API

Use a [referência da API de composição](references/motion-api.md) para montar e aplicar o documento, anexar arquivos e acompanhar o job. Preserve o documento atual ao ajustar uma camada. Conflitos de revisão pedem uma nova leitura e reaplicação apenas das mudanças solicitadas.
