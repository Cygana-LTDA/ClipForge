---
name: clipforge-motion-composer
description: Cria, edita, revisa e exporta carrosséis em vídeo no ClipForge. Use para montar cards do feed (4:5 ou 1:1) ou verticais (9:16), títulos e pílulas animados com as fontes dos kits, transições e trilhas locais em um MP4 único e em um MP4 por card, com revisões imutáveis.
metadata:
  version: "1.11.2"
  requests: "faz um carrossel animado; transforma esses textos em cards; quero os cards do feed em vídeo; troca o texto do card 3"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-animation-engine: o carrossel é outro módulo, com documento, tela e saída por card próprios."
---

# Carrossel em vídeo no ClipForge

Use **Carrossel em vídeo** em `/motion`. Para editar cortes de mídia com transcrição, use **Edição** em `/editing`. Para reprocessar um anúncio com kit de marca, prévia de cor ou cache de estágios, siga a [skill de anúncios verticais](../clipforge-vertical-ad/SKILL.md).

Para reaproveitar a dissolução, o deslize de entrada ou a tipografia de título em material montado na sequência de Edição, use os parâmetros da [Skill de edição editorial](../clipforge-editorial-editing/SKILL.md#aplique-acabamento-à-sequência) sobre a revisão da sequência.

## Você escolhe

Número de cards, estrutura, abertura, ritmo, tipografia, ilustração, movimento, trilha e fecho vêm da ficha do canal. Sem estilo aprovado, construa um com o usuário pelo [passo comum](../../canais/README.md). O teste pequeno aqui é o PNG de um quadro de um ou dois cards, pela API.

Exemplos, só para abrir ideias: cinco cards parados com uma foto em cada; uma frase que se completa de card em card; uma comparação lado a
lado; um desenho que atravessa todos. Nenhuma entrada, transição ou modelo é obrigatório. Antes de desenhar, procure na [biblioteca](../clipforge-asset-library/SKILL.md).

## O programa exige

Combine antes de escrever:

| Limite | Valor | O que fazer |
| --- | --- | --- |
| Duração | 30 s (900 quadros a 30 fps) no total | Corte cards ou faça dois carrosséis |
| Cards e camadas | 12 cenas, 24 camadas por cena | Junte itens ou divida |
| Fonte | Exo 2, Urbanist e Arial | Canal sem kit usa Arial, só pela API (`fontFamily`), ou ganha um kit antes |
| Imagem | Preenche a camada e perde o que sobra nas bordas, a partir do centro | Dê à camada a proporção da imagem, ou recorte antes |
| Som | A trilha vale para o MP4 único; os MP4 por card saem mudos | Escolha a música na rede ao publicar o carrossel do feed |

Vale para todo canal:

- **Tempo de leitura:** conte 1,0 s + caracteres ÷ 15 por card; para criança ou texto difícil, dê mais. O script para num card abaixo dessa conta ou de 3 s; `--aceitar-curto` libera, se o estilo pede cards rápidos e o texto ainda se lê. A tela e a API não têm esse freio.
- **Área segura:** no 4:5, texto e logotipo entre x 80 e 1.000 e entre y 80 e 1.270. No 9:16, entre x 120 e 960 e y 288 e 840, e até x 780 dali até y 1.248, por causa dos botões da rede.

## O sistema sabe fazer

Cards em 4:5, 1:1 e 9:16; imagem, SVG, vídeo, forma, texto e pílula em camadas; posição, tamanho e opacidade por quadros-chave; corte, deslize
e fusão entre cards; trilha com recorte e fades; um MP4 único e um por card. O formato do documento e a ordem do trabalho pela API estão [nesta referência](references/motion-api.md).
Não gira camada, não faz partícula nem gráfico: para isso, faça o trecho no [motor de animação](../clipforge-animation-engine/SKILL.md) e use o MP4 como camada.

### Montar o carrossel

1. Confirme texto, materiais, duração, destino e estilo. Escolha o formato do quadro na criação: **Feed 4:5** (1080 × 1350) para o carrossel do Instagram e do Facebook, **Quadrado 1:1** ou **Vertical 9:16** para Reels. Desenhe direto no quadro, sem faixa nem recorte. Crie o carrossel ou comece com as duas cenas de exemplo. Para editar um carrossel existente, confira a revisão antes de escrever.
2. Em **Cenas**, escolha a ordem, a duração e a transição de entrada de cada card. **Título animado** e **Cartão de destaque** são modelos prontos, com as camadas editáveis; pode também montar do zero. Revise a leitura de cada card antes de reduzir sua duração.
3. Organize as camadas de trás para frente. PNG, JPEG, SVG e MP4 H.264 locais podem servir de material visual. O SVG vira PNG no upload, o que vale para os logotipos dos kits em `skills/clipforge-vertical-ad/brands/`. Cada cena usa quadros-chave de posição, escala e opacidade. A entrada pode ser seca, curta ou lenta, conforme o estilo. Para um «pop» ou uma aproximação centrada, ponha a âncora da camada no centro. As mesmas coordenadas servem para todos os quadros-chave.
4. Use a fonte do kit da marca e escolha peso e alinhamento. Os kits de hoje trazem Exo 2 e Urbanist; canal com outra fonte precisa de um kit antes. Para um destaque em fundo colorido, use **Pílula**, que ajusta o fundo ao texto. Para um card translúcido, use uma só forma com cor `#rrggbbaa` e contorno (`strokeColor` e `strokeWidth`), em vez de empilhar formas sólidas. Para um sobretítulo em caixa alta espaçada, use `letterSpacing` no texto ou na pílula. Esses campos são definidos pela API, e o editor os mantém. Um caractere que a fonte do kit não tem bloqueia o render com o nome da camada. Na Urbanist, `º` e `ª` saem como `o` e `a` normais: escreva o ordinal por extenso ou use só o número. O quadro 0 vira a capa em muitos destinos: se a abertura começa vazia, avise o usuário ou escolha outra capa ao publicar.
5. Se o estilo tiver trilha, em **Trilha de áudio** use um MP3, WAV PCM ou M4A AAC autorizado. Confira a entrada, a saída, o recorte na fonte, o nível e os fades. Faça a escuta junto com a prévia. Revisões v1 conservam o render silencioso. A ação **Organizar em cenas e adicionar áudio** prepara uma nova revisão v2 quando for preciso.
6. Confira a prévia antes, durante e depois de cada transição e verifique a trilha junto com os movimentos. Pela API, confira os quadros-chave com o PNG de quadro antes de exportar. Use **Exportar MP4**, aguarde a conclusão do job e confira o arquivo. Num documento com cenas, o export também gera um MP4 sem áudio por card, que começa sem a transição e tem a duração exata da cena. Os links aparecem ao lado de **Salvar MP4**. Registre a revisão exata. A publicação externa exige autorização própria.

### Operar pela API

Use a [referência da API de composição](references/motion-api.md) para montar e aplicar o documento, anexar arquivos, tirar o PNG de um quadro, acompanhar o job e baixar os cards. Preserve o documento atual ao ajustar uma camada. Conflitos de revisão pedem uma nova leitura e reaplicação apenas das mudanças solicitadas.

### Montar por script

O módulo `scripts/motion_base.py` cuida da API, das camadas, dos componentes, da tabela de tempos, do render e da pasta de entrega; `scripts/verificar.py` confere o resultado. O perfil da Lotus está em `TEMA_ECOSSISTEMA`. Outro canal passa os dele, sem herdar cor nem fonte, com [`Canal` e `Tema`](references/scripts.md#outro-canal): pasta, cores, fonte, rótulo, entrada, fundo, ilustração e trilha.

## Pedido da Lotus ou de um braço dela

Leia o [perfil da Lotus](references/padrao-lotus.md), ofereça-o como ponto de partida e siga o que o usuário escolher. Para outro canal, não o use.
