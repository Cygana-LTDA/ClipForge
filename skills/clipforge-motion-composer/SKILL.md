---
name: clipforge-motion-composer
description: Cria, edita, revisa e exporta carrosséis em vídeo no ClipForge. Use para montar cards do feed (4:5 ou 1:1) ou verticais (9:16), títulos e pílulas animados com as fontes dos kits, transições e trilhas locais em um MP4 único e em um MP4 por card, com revisões imutáveis.
metadata:
  version: "1.4.0"
---

# Carrossel em vídeo no ClipForge

Use **Carrossel em vídeo** em `/motion`. Para editar cortes de mídia com transcrição, use **Edição** em `/editing`. Para reprocessar um anúncio com kit de marca, prévia de cor ou cache de estágios, siga a [skill de anúncios verticais](../clipforge-vertical-ad/SKILL.md).

Para reaproveitar a dissolução, o deslize de entrada ou a tipografia de título em material montado na sequência de Edição, use os parâmetros da [Skill de edição editorial](../clipforge-editorial-editing/SKILL.md#aplique-acabamento-à-sequência) sobre a revisão da sequência.

## Montar o carrossel

1. Confirme texto, materiais, duração e destino pelo briefing. Escolha o formato do quadro na criação: **Feed 4:5** (1080 × 1350) para o carrossel do Instagram e do Facebook, **Quadrado 1:1** ou **Vertical 9:16** para Reels. Desenhe direto no quadro, sem faixa nem recorte. Crie o carrossel ou comece com as duas cenas de exemplo. Para editar um carrossel existente, confira a revisão antes de escrever.
2. Em **Cenas**, escolha a ordem, a duração e a transição de entrada de cada card. Use **Título animado** ou **Cartão de destaque** como ponto de partida. Cada modelo mantém suas camadas editáveis. Revise a leitura de cada card antes de reduzir sua duração.
3. Organize as camadas de trás para frente. PNG, JPEG, SVG e MP4 H.264 locais podem servir de material visual. O SVG vira PNG no upload, o que vale para os logotipos dos kits em `skills/clipforge-vertical-ad/brands/`. Cada cena usa quadros-chave de posição, escala e opacidade. Para uma entrada curta, comece com opacidade zero e chegue à posição final em 12 a 20 quadros com desaceleração. Para um «pop» ou uma aproximação centrada, ponha a âncora da camada no centro. As mesmas coordenadas servem para todos os quadros-chave.
4. Use a fonte do kit da marca: Exo 2 para Pixel, Cygana, AtomX e Shiva Labs, e Urbanist para o IRISAC. Escolha peso e alinhamento. Para um destaque em fundo colorido, use **Pílula**, que ajusta o fundo ao texto. Para um card translúcido, use uma só forma com cor `#rrggbbaa` e contorno (`strokeColor` e `strokeWidth`), em vez de empilhar formas sólidas. Para um sobretítulo em caixa alta espaçada, use `letterSpacing` no texto ou na pílula. Esses campos são definidos pela API, e o editor os mantém. Um caractere que a fonte do kit não tem bloqueia o render com o nome da camada. Na Urbanist, `º` e `ª` saem como `o` e `a` normais: escreva o ordinal por extenso ou use só o número. Na capa, mostre o gancho completo já no quadro 0 e anime só os elementos secundários.
5. Em **Trilha de áudio**, use um MP3, WAV PCM ou M4A AAC autorizado. Confira a entrada, a saída, o recorte na fonte, o nível e os fades. Faça a escuta junto com a prévia. Revisões v1 conservam o render silencioso. A ação **Organizar em cenas e adicionar áudio** prepara uma nova revisão v2 quando for preciso.
6. Confira a prévia antes, durante e depois de cada transição e verifique a trilha junto com os movimentos. Pela API, confira os quadros-chave com o PNG de quadro antes de exportar. Use **Exportar MP4**, aguarde a conclusão do job e confira o arquivo. Num documento com cenas, o export também gera um MP4 sem áudio por card, que começa sem a transição e tem a duração exata da cena. Os links aparecem ao lado de **Salvar MP4**. Registre a revisão exata. A publicação externa exige autorização própria.

## Operar pela API

Use a [referência da API de composição](references/motion-api.md) para montar e aplicar o documento, anexar arquivos, tirar o PNG de um quadro, acompanhar o job e baixar os cards. Preserve o documento atual ao ajustar uma camada. Conflitos de revisão pedem uma nova leitura e reaplicação apenas das mudanças solicitadas.

## Padrão dos carrosséis da Lotus (desde 14/12/2026)

O Leon pediu em 14/12/2026 que todo carrossel novo já saia assim, sem ele precisar pedir:

1. **Ilustração em todo card.** «Só texto fica paia.» Capa, itens, virada e fecho levam um desenho do assunto, e não só do tema principal. O desenho é feito em HTML/SVG com `scripts/ilustracao.py`, sai em PNG pelo Chrome headless e fica num card translúcido do manual. Nos itens, o número vai para a linha do sobretítulo (`cabecalho_item`) e a ilustração ocupa a zona de conteúdo.
2. **Prévia antes do render.** Mande ao Leon a prancha das ilustrações (`ilustracao.prancha`) e a prancha de quadros do `create`. Só renderize depois da aprovação.
3. **Manual da marca do braço.** Leia o PDF em `Downloads\Manual\` e aplique tudo o que o motor faz:
   - logotipo na versão preferencial para fundo escuro;
   - sobretítulo com traço e caixa alta espaçada;
   - títulos em SemiBold;
   - pílula de ação no vermelho do kit;
   - pílula secundária com contorno branco a 25 %;
   - card translúcido;
   - fundo com grade e brilho.

   Só o degradê de título fica de fora.
4. **Trilha com energia, do Banco de Músicas.** Nada de «música de elevador». Com `scripts/trilha_banco.py`, mande ao Leon 3 a 5 prévias já cortadas, com o drop no corte da virada e o volume final, e espere ele escolher. Depois ajuste a virada para o fecho cair na batida (`quadros_virada`).

O modelo completo é `scripts/modelo_checklist.py` com `scripts/modelo_ilustracoes.py`: o carrossel da AtomX «Ninguém acha o cabo?», aprovado pelo Leon.

## Montar por script

Para um carrossel do padrão de motion da Lotus, que tem 9:16 com trilha e feed 4:5 mudo, comece pelo `scripts/modelo_checklist.py` (cards ilustrados, padrão de 14/12/2026). O `scripts/exemplo_carrossel.py` é o modelo só tipográfico de 10/12. O módulo comum `scripts/motion_base.py` cuida da API, das camadas, dos componentes de marca, da tabela de tempos, do render e da pasta de entrega em `Clips\Prontos`. Depois do render, confira o resultado com `scripts/verificar.py`. O fluxo, as regras de tempo e a organização da pasta estão na [referência dos scripts](references/scripts.md).
