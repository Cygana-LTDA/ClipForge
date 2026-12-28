---
name: clipforge-editorial-editing
description: Planeja, monta e revisa vídeos curtos na área Edição do ClipForge (interface ou API local): gancho, ritmo, enquadramento, legendas, áudio, B-roll, gráficos e variantes por conta. Para gerar candidatos use clipforge-editorial-selection; para só renderizar intervalos, clipforge-clip-producer.
metadata:
  version: "1.28.0"
---

# Edição editorial no ClipForge

Transforme uma gravação autorizada ou um corte existente em uma edição no estilo escolhido pelo usuário, que preserve o sentido do original e respeite o idioma do público.

**Antes de montar, o estilo.** Abertura, estrutura, ritmo, enquadramento, legenda, trilha e fecho vêm da ficha do canal. Sem estilo aprovado, construa um pelo [passo comum](../../canais/README.md). O teste pequeno aqui é um **Quadro** ou um **Trecho em vídeo** da prévia. Um ajuste pontual não passa por isso: preserva o que já foi aprovado.

## Abra só a referência pertinente

| Pedido | Leia |
|---|---|
| Pensar em aberturas e estruturas, ou achar onde o vídeo perde quem assiste | [Gancho e roteiro](references/gancho-e-roteiro.md) |
| Ajustar zoom, legibilidade, rosto e tela, inserir B-roll ou sobrepor gráficos do motor de animação | [Enquadramento](references/enquadramento.md) |
| Gravação em pé ou 4:3, B-roll e partes lado a lado numa sequência deitada | [A imagem na tela deitada](references/imagem-na-tela-deitada.md) |
| Aproximar ou seguir a pessoa numa sequência deitada | [A pessoa na tela deitada](references/pessoa-na-tela-deitada.md) |
| Criar ou corrigir legenda, acender a palavra falada, pôr título | [Legenda e título](references/legenda-e-titulo.md) |
| Corrigir áudio, sincronismo ou validar uma exportação | [Revisão do áudio](references/revisao-do-audio.md) |
| Limpar a voz gravada: vento, barulho, «s», fala desigual | [Tratamento de voz](references/tratamento-de-voz.md) |
| Corrigir a cor, igualar tomadas, acertar a pele, converter gravação HDR ou Log, usar LUT, pôr cor na sequência inteira, halo ou grão de filme, guardar um estilo, ou fazer tudo isso pela API | [Cor pela API](references/cor-pela-api.md) |
| Pôr música por baixo da fala, com volume, entrada, saída e redução | [Música sob a fala](references/musica-sob-a-fala.md) |
| Corrigir a cor de um trecho, aplicar um estilo de cor, copiar a cor para outros, corrigir, igualar ou acertar a pele no automático | [Cor na tela](references/cor-na-tela.md) |
| Mudar a cor só do rosto, da pele, da pessoa, do fundo ou de um objeto | Na tela: [Cor na tela](references/cor-na-tela.md). Pela API: [Máscara de cor](references/mascara-de-cor.md) |
| Retomar o piloto da picape | [As três versões da picape](references/piloto-da-picape.md) |

Em uma montagem completa, use gancho e roteiro para decidir a estrutura, enquadramento para montar os planos e revisão do áudio no arquivo exportado. Numa revisão pontual, preserve as decisões já aprovadas que o pedido não altera.

**Clipe novo inteiro** (trechos, tela dividida, câmera com jogo, legenda e título de uma vez): escreva um documento só, pela [Skill de clipes](../clipforge-clip-producer/references/composed-clip.md). Esta Skill serve para ajustar o que já está montado e para o que o documento não cobre, como B-roll e gráficos.

## Trabalhe com a revisão certa

No navegador, abra **Edição** e escolha o projeto, ou use a rota local /editing/{id}. Pela API, confirme os mesmos IDs de projeto, transcrição e revisão antes de editar.

- Resolva a fonte e a versão em revisão. Use o objetivo, o idioma do público e as referências já informados. O idioma vem do público do trabalho.
- Cruze a transcrição com os frames e, quando disponível, com o áudio. Ancore decisões ligadas à fala nos índices de palavras da revisão de transcrição do projeto. Tempos relativos de preview servem à revisão. Para candidatos importáveis, siga o contrato e a Skill de seleção editorial.
- Para operar o ClipForge, confira quais operações o documento de edição e a API local aceitam. Preserve original e transcrições. A prévia e o render de uma edição do ClipForge devem consumir a mesma revisão.
- Se a montagem pedir operações além da capacidade atual, explique a lacuna. Quando o pedido autorizar um protótipo independente, use a mídia local em leitura, grave uma saída separada e identifique o arquivo como protótipo. Render ou aprovação editorial não autorizam publicação.
- Ao entregar, indique a edição ou arquivo revisado, as mudanças solicitadas e o que foi de fato verificado. Validação técnica, inspeção visual e escuta são verificações distintas. Declare qualquer uma que tenha ficado pendente.
- O tempo e as intervenções da pessoa saem de `GET /api/editor-activity/report?surface=sequence&projectId=<id>&format=text`; use `surface=clip` para o editor de corte ([regras](../../docs/index.html#atividade-editor)). Nunca envie `X-ClipForge-Client: editor`: ele marca a revisão como feita pela pessoa. Ao operar o navegador da pessoa, desligue antes **Registrar a minha atividade neste editor**, no painel **Tempo de edição**, e religue no fim.

## O que entra na sequência

- **Uma gravação por sequência.** Todos os trechos vêm do original do projeto. Uma gravação nova entra como projeto novo: **Projetos** na tela, ou `POST /api/projects` com `file`, `name`, `authorizationType` e `authorizationConfirmed`. Transcreva antes de editar pela fala.
- **Vertical ou deitada, a primeira versão decide** e as outras mantêm. Sem escolha, é vertical. Escolha em **Formato**, na tela, ou com `format: "horizontal"` na API. Na deitada, [legenda e título](references/legenda-e-titulo.md#na-tela-deitada) têm lugar próprio, e imagem que não é 16:9 pede uma [escolha](references/imagem-na-tela-deitada.md). A exportação vai até [20 minutos](../../docs/index.html#formato-sequencia); acima de 30 s sai [em pedaços](../../docs/index.html#exportacao-em-pedacos) e, se parar no meio, continua de onde estava.
- **Sem enquadramento escolhido, a imagem entra inteira sobre o próprio fundo desfocado.** É o ponto de partida do programa, não uma escolha de estilo: decida com o usuário antes de exportar. [Enquadramento](references/enquadramento.md).
- **«Original inteiro» entra sem legenda.** As **Revisões salvas de cortes** trazem a legenda que tinham. [Como criar](references/legenda-e-titulo.md#legenda-com-o-tempo-de-cada-palavra).
- **B-roll é mudo e começa no quadro 0 do arquivo.** Não há ponto de entrada: para usar o meio de um vídeo, prepare antes um arquivo que comece ali.
- **Música só entra se o usuário quiser**, uma por sequência, de um arquivo local que ele autorizou. [Música sob a fala](references/musica-sob-a-fala.md). Outro som externo, como efeito, não entra: se o pedido incluir, diga isso antes de montar.

## Retome ou monte uma versão da sequência

1. Abra **Edição → Sequência**. Em **Histórico de versões**, escolha o link da versão para inspecioná-la. Use **Definir como atual** quando o pedido exigir alterar o ponteiro. Confirme o marcador **Atual**.
2. Para criar a primeira versão ou reconstruí-la a partir das fontes, escolha **Original inteiro** ou ordene as **Revisões salvas de cortes**. Para editar a atual, use **Montagem** e **Adicionar ao lote**. Escolha manter ou fechar as lacunas ao aparar ou apagar. Para editar pela fala, use **Índices de palavras** e **Consultar palavras** na revisão vinculada.
3. Use **Simular lote** e confira a timeline resultante com **Inspecionar faixa** e **Item da faixa**. **Ver trecho no original** reproduz a fonte. Use **Aplicar lote** para gravar a montagem e confirme a nova versão no histórico. Se precisar reverter, encadeie **Desfazer última montagem**, **Simular lote** e **Aplicar lote**.
4. Pela API, leia o estado e as capacidades em `/api/projects/{id}/sequence` e `/capabilities`. Para montar, envie o mesmo envelope `clipforge.sequence-operations` v1 a `/operations/preview` e, após revisar o diff, a `/operations/apply`. Fixe a revisão atual esperada. Reenvie o mesmo UUID e conteúdo ao repetir o pedido. Se receber 409, consulte o estado e revise a montagem antes de enviar um novo lote. Confirme a revisão gravada por ID, inclusive após reinício. Os exemplos de criação, leitura de palavras e montagem estão na [documentação da API](../../docs/index.html#api-montagem-sequencia).

Quadros de vídeo e legenda usam a grade de 30 fps. Áudio de saída usa amostras de 48 kHz. A janela do original usa PTS e a base de tempo do stream. Para decisões ligadas à fala, use o ID, o hash e os índices inclusivos da revisão de transcrição. A simulação mostra o plano e oferece quadros renderizados para presets de zoom e ajustes de legenda. Para gerar uma prévia contínua ou exportação, aplique o lote autorizado e selecione a revisão gravada.

## Aplique acabamento à sequência

1. Use **Compor e tratar imagem** para encaixe, recorte, fundo, enquadramento, efeitos e transições. Aplique a janela sobreposta em uma faixa de vídeo superior. Confira a borda da janela, a legibilidade do rosto e da tela e os quadros antes, durante e depois da transição. Título e legendas ficam na área segura, no estilo aprovado: [Legenda e título](references/legenda-e-titulo.md). Se a exportação com fades demorar, há a [transparência rápida](references/enquadramento.md#escolha-a-transparência-exata-ou-rápida).
2. Use **Tratar a voz e o áudio do trecho** para ajustar ganho e balanço ao longo da fala. Use **Tratar a voz e mixar faixa de áudio** para o nível, o balanço ou o silêncio da faixa inteira. Nas duas fica o [tratamento de voz](references/tratamento-de-voz.md), que é opcional. Confira o WAV e os picos do QC. Repita a escuta no MP4 para verificar a entrada de fala ou pulsos após aparos e fades.
3. Pela API, consulte `capabilities.finishing` e envie `finish-video`, `finish-audio`, `finish-text` ou `mix-track` no mesmo fluxo de simulação e aplicação. Confira os grupos na revisão v3 e registre o ID e a receita no recibo. Compare o mesmo quadro com a versão anterior e isole a faixa ou o título quando precisar localizar a diferença. Consulte os [limites e unidades](../../docs/index.html#acabamento-sequencia) e os [exemplos de operações](../../docs/index.html#api-acabamento-sequencia).
4. Use **Aplicar preset de zoom** quando o pedido definir uma mudança de enquadramento em um ponto da sequência. Consulte [Enquadramento e zoom](references/enquadramento.md#aplique-um-preset-de-zoom-na-sequência) para escolher a âncora, revisar a prancha do lote e conferir a saída.
5. Use [Reenquadramento assistido](references/enquadramento.md#revise-o-reenquadramento-assistido) para revisar uma pessoa por tomada em 9:16, propor um recorte que a segue ou proteger um detalhe fixo da fonte. Compare a origem com o enquadramento atual e a proposta. Preserve o ajuste manual quando o relatório mostrar uma lacuna.
6. Use [B-roll com fala contínua](references/enquadramento.md#insira-b-roll-com-fala-contínua) quando uma imagem ou vídeo autorizado ajudar a explicar a fala. Confira as bordas, a legibilidade e a escuta na revisão resultante.

## Revise e exporte uma versão

Comece pelo **Pacote compacto de revisão** para verificar um trecho. Consulte o texto literal indexado, os quadros disponíveis, os alertas e o QC. Amplie a janela ou abra detalhes de palavras antes de interpretar uma fala cortada. Consulte **Itens omitidos** para verificar a cobertura e acompanhe a execução pelo mesmo painel. Na API, consulte `/review-context` na revisão. Agende só as evidências necessárias em `/reviews`, use `/reviews/{jobId}/wait` para aguardar localmente e retome com `jobId` no pacote. Registre a revisão, a fonte, a janela e a assinatura das evidências que sustentam a decisão. [Consulta e retomada pela API](../../docs/index.html#api-contexto-revisao-sequencia)

1. Em **Prévia e QC**, selecione **Quadro**, **Trecho em vídeo**, **Prancha** ou **Áudio**. A janela começa no quadro informado e termina antes do fim exclusivo. Confira o início, o último quadro e os dois lados de cada corte relevante. Use **Faixa da prévia** e **Item isolado** para inspecionar a contribuição individual. Em **Comparação lado a lado**, escolha o original ou uma versão do mesmo projeto como referência à direita. A comparação usa a mesma posição na saída.
2. Execute **Controle de qualidade** e consulte as evidências por quadro ou amostra. Confira no player os avisos de pico, preto, sincronismo e leitura. As lacunas sem itens são registradas. Use **Legibilidade de legendas** para medir as caixas no ASS e comparar propostas de ajuste. Verifique com escuta e inspeção visual as decisões editoriais que as medições técnicas não cobrem.
3. Para exportar a sequência autorizada, confirme a versão no histórico, escolha **Exportação MP4** e **Gerar MP4**. Acompanhe em **Execuções desta versão** e baixe o artefato confirmado. O arquivo é local e permanece ligado à revisão exportada. O render por corte continua disponível no editor de corte.
4. Pela API, envie `clipforge.sequence-review` v1 a `/api/projects/{id}/sequence/revisions/{revisionId}/reviews`. Use o mesmo UUID e corpo para recuperar um pedido. Para repetir um job falho ou cancelado, use outro UUID e os mesmos parâmetros. Consulte `/reviews/{jobId}` após iniciar ou reiniciar a API. Cancele em `/api/jobs/{jobId}/cancel`. Quando o status for `completed`, consulte `/artifact`, confirme o SHA-256 e registre a revisão, a assinatura e as janelas verificadas. Os modos, limites e exemplos estão na [documentação da API](../../docs/index.html#api-revisao-sequencia).

Confira o texto e os tempos no MP4 quando a entrega incluir legendas editadas manualmente. O ASS usa os cues da revisão de corte selecionada. Renderize novamente um MP4 já gerado para incorporar as alterações. O destaque por palavra usa os tempos oficiais quando coincidem com a legenda salva. Em outros cues, confira o trecho com seu intervalo completo.

Use [Nível do MP4 e escuta A/B](references/revisao-do-audio.md#nível-do-mp4-e-escuta-ab) para conferir loudness integrado e pico verdadeiro no AAC entregue. Use [Encurte pausas pela fala indexada](references/revisao-do-audio.md#encurte-pausas-pela-fala-indexada) para comparar a emenda antes de carregar o lote.

## Prepare variantes da mesma pauta por conta

1. Defina o público e a chamada de cada conta. Se a abertura, a montagem ou o fechamento precisarem mudar, grave as versões da sequência, faça o QC e exporte cada MP4. Compare a abertura e o fechamento dos arquivos para conferir que as diferenças aparecem na edição.
2. Na revisão escolhida, abra **Prévia e QC → Variantes por conta**. Selecione a exportação ou o MP4 resultante de um ajuste de nível concluído. Reproduza o arquivo e preencha a ficha com conta, público, abertura, título, idioma e descrição ou texto da postagem. Registre chamada, autoria, créditos e o quadro da capa de acordo com a entrega.
3. Marque somente os campos autorizados a acompanhar o MP4. Use **Revisar variante e tags** e confira o arquivo, a revisão, o SHA-256, a ficha e o conteúdo de cada tag. Após aprovação da revisão e do MP4 para a conta, marque a confirmação e use **Exportar variante local**.
4. Abra o registro em **Histórico de variantes desta revisão**. Entregue o MP4, a ficha com manifesto e a capa quando houver. Use `ffprobe -v error -show_entries format_tags -of json video.mp4` para conferir as tags. Para checar os dados comprimidos, compare o aprovado e a nova cópia com `ffmpeg -v error -i video.mp4 -map 0:v -map 0:a -c copy -f streamhash -hash sha256 -`. Com nenhuma tag selecionada, confira a igualdade do SHA-256 do arquivo inteiro. A distribuição continua manual.
5. Pela API, use `clipforge.sequence-account-variant` v1 na [rota de variantes da revisão](../../docs/index.html#api-variantes-conta). Envie o envelope a `/preview`. Confirme o mesmo corpo com `approved: true` e o `previewSha256` recebido. Depois de uma falha de conexão ou interrupção, repita a confirmação com o mesmo UUID. A ficha e o vídeo podem ser recuperados pelo UUID da variante, mesmo quando a revisão deixou de ser atual.

## Confira a legibilidade das legendas para Reels

1. Em **Prévia e QC**, escolha **Legibilidade de legendas** e execute a janela do trecho. A área dos controles é uma estimativa local. Ajuste o perfil para a superfície de exibição escolhida quando necessário. Use janelas menores se houver amostras omitidas.
2. Abra um aviso e compare a caixa em pixels, a velocidade de leitura e o quadro indicado. Leia o cue em voz baixa no idioma da edição para escolher uma quebra por sentido. Confira se há título sobreposto, texto tocando a borda ou entrando na área dos controles. Na prévia, procure choques com gráficos, letreiros e legendas já incorporados ao vídeo-fonte.
3. Edite a quebra ou âncora sugerida, preserve palavras e pontuação e use **Adicionar sugestão ao lote**. Para ajustar manualmente, use **Montagem → Ajustar quebra ou posição da legenda**. Em **Simular lote**, gere a comparação no quadro do aviso e inspecione os outros quadros afetados. Se o cue ainda estiver rápido, registre o aviso e revise o ritmo com a fala indexada. A proposta de layout conserva o intervalo do cue.
4. Quando autorizado, aplique o lote e execute legibilidade novamente na versão gravada, no mesmo perfil. Confira o MP4 nos quadros avaliados. Pela API, envie `mode: "text-legibility"` a `/reviews` e leia `/artifact`. Inclua a operação `layout-caption` proposta no lote, simule e renderize a comparação em `/operations/preview/caption/{operationIndex}`. Registre revisão, janela, perfil, assinatura e avisos restantes. [Medição de legibilidade e prévia pela API](../../docs/index.html#api-legibilidade-sequencia)

## Revise os alertas de percepção

1. Abra a versão pretendida e, em **Prévia e QC**, escolha **Percepção assistida**. Execute uma janela de até 900 quadros. Sobreponha pelo menos um quadro entre janelas ao investigar cortes na fronteira. Se o total exceder o limite de alertas, execute janelas menores.
2. Abra um link em **Alertas priorizados**. Leia o método e a anotação, compare os quadros e expanda **Origem da evidência**. Para silêncio, use **Preparar escuta do intervalo** e gere o WAV. Flashes, transições e lacunas são contextos de revisão. Para editar pela fala, consulte a transcrição vinculada pelos índices de palavras.
3. Quando autorizado a registrar a decisão, escolha **Confirmar alerta**, **Descartar alerta** ou **Marcar como pendente**, inclua a nota necessária e use **Registrar decisão**. Confirme o registro em **Histórico de decisões** e guarde o link do alerta para retomar a mesma revisão.
4. Pela API, agende `mode: "perception"` com `clipforge.sequence-review` v1. Em `completed`, consulte `/alerts` na rota do job, cada `/alerts/{alertId}` e seus `/frames/{frame}`. Compare os hashes com o manifesto. Para decidir, envie `clipforge.sequence-alert-decision` v1 a `/alerts/{alertId}/decisions` com UUID, versão esperada e decisão. Leia o alerta novamente para conferir o histórico. Um 409 pede nova leitura antes de outro registro. A janela, o método, a revisão, a assinatura e as evidências identificam a análise retomada. [Contratos e métodos](../../docs/index.html#api-percepcao-sequencia)

Para ouvir o tratamento de voz que vai para o vídeo, use [Compare antes e depois](references/tratamento-de-voz.md#compare-antes-e-depois). A [redução de ruído A/B](references/revisao-do-audio.md#escuta-ab-na-sequência) é uma experiência à parte, que não entra no vídeo.
