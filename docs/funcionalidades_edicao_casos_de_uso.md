## Cobertura no ClipForge

**187 funcionalidades com cobertura no ClipForge.** O total soma os itens marcados como **Implementado no ClipForge** ou **Cobertura parcial no ClipForge**.

As entregas de edição para Reels estão na branch `codex/clipforge-briefing-reels`, ainda pendente de integração à `main`. As observações de cobertura parcial descrevem os limites atuais de cada item.

[Sequência e acabamento](index.html#sequencia-edicao) · [Prévia, QC e percepção](index.html#api-revisao-sequencia) · [Escuta A/B de redução de ruído](index.html#api-recuperacao-audio-sequencia) · [Tratamento de voz](index.html#tratamento-voz-sequencia)

# **1. Timeline e manipulação de clipes**

- **Timeline multitrilhas:** organização de vídeos, áudios, imagens, textos e efeitos em camadas independentes.  
  **Cobertura parcial no ClipForge.** Sequência com faixas de vídeo, áudio, títulos e legendas.  
  **Caso de uso:** Montar uma entrevista com fala, música, imagens de apoio e legendas editáveis separadamente.
- **Magnetic Timeline:** reorganização automática dos clipes para evitar espaços vazios e sobreposições indesejadas.  
  **Caso de uso:** Reorganizar uma sequência rapidamente sem criar lacunas acidentais entre cenas.
- **Playhead:** indicador da posição temporal atual do vídeo.  
  **Implementado no ClipForge.** Posição de reprodução visível na timeline do editor de corte.  
  **Caso de uso:** Localizar o instante exato em que se deseja cortar, inserir ou modificar um elemento.
- **Scrubbing:** navegação rápida pelo vídeo arrastando o indicador de reprodução.  
  **Implementado no ClipForge.** Navegação pela régua temporal do editor de corte.  
  **Caso de uso:** Encontrar rapidamente uma reação ou mudança de cena sem assistir a toda a gravação.
- **Selection Tool:** seleção e movimentação de elementos.  
  **Cobertura parcial no ClipForge.** Seleção de item e movimentação de trechos por quadro em Montagem.  
  **Caso de uso:** Selecionar e reposicionar um clipe, título ou efeito durante a montagem.
- **Razor / Blade Tool:** divisão de um clipe em determinado ponto.  
  **Implementado no ClipForge.** Dividir trecho pelo quadro de saída informado em Montagem.  
  **Caso de uso:** Separar uma fala em dois trechos para eliminar uma parte indesejada.
- **Trim:** ajuste dos pontos inicial e final de um clipe.  
  **Implementado no ClipForge.** Aparar por quadros ou pelos índices de palavras da transcrição vinculada.  
  **Caso de uso:** Retirar o início ou final inútil de uma tomada sem modificar o arquivo original.
- **Ripple Edit:** alteração da duração de um clipe, reposicionando automaticamente os elementos posteriores.  
  **Implementado no ClipForge.** Ao fechar a lacuna, o trim desloca os trechos posteriores da sequência. Trechos sobrepostos em outras faixas impedem esse fechamento.  
  **Caso de uso:** Encurtar uma fala mantendo o restante da montagem contínuo.
- **Ripple Delete:** exclusão de um elemento preenchendo automaticamente o espaço deixado.  
  **Implementado no ClipForge.** A exclusão pode fechar a lacuna em Montagem.  
  **Caso de uso:** Eliminar uma tomada descartada sem precisar mover manualmente os clipes seguintes.
- **Rolling Edit:** movimentação do ponto de corte entre dois clipes sem alterar a duração total da sequência.  
  **Caso de uso:** Ajustar o momento da troca de câmera sem modificar a duração do vídeo.
- **Slip Edit:** alteração do trecho utilizado de um vídeo sem alterar sua posição ou duração na timeline.  
  **Caso de uso:** Trocar a parte de uma tomada exibida mantendo o espaço já reservado na montagem.
- **Slide Edit:** movimentação de um clipe ajustando a duração dos clipes adjacentes.  
  **Caso de uso:** Deslocar uma tomada entre suas vizinhas sem alterar a duração total do conjunto.
- **Rate Stretch:** ajuste da velocidade de reprodução pela alteração da duração do clipe.  
  **Caso de uso:** Fazer uma demonstração caber em um intervalo de tempo predeterminado.
- **Insert Edit:** inserção de um clipe deslocando os elementos posteriores.  
  **Implementado no ClipForge.** Inserção de uma revisão salva de corte em uma borda ou lacuna com deslocamento dos trechos posteriores.  
  **Caso de uso:** Acrescentar uma explicação no meio de uma sequência preservando o material posterior.
- **Overwrite Edit:** inserção de um clipe substituindo os elementos existentes naquele intervalo.  
  **Caso de uso:** Substituir um intervalo por uma imagem de apoio sem deslocar os demais cortes.
- **Replace Clip:** substituição de um clipe preservando sua posição e, quando possível, seus atributos.  
  **Caso de uso:** Trocar uma gravação provisória pela definitiva mantendo o posicionamento e os efeitos compatíveis.
- **Lift:** remoção de um trecho preservando o espaço vazio.  
  **Implementado no ClipForge.** A exclusão pode preservar a lacuna.  
  **Caso de uso:** Retirar um clipe deixando espaço para inserir outro posteriormente.
- **Extract:** remoção de um trecho fechando o espaço vazio.  
  **Implementado no ClipForge.** Divida nas bordas desejadas e exclua o trecho com fechamento de lacuna.  
  **Caso de uso:** Excluir um intervalo inteiro e unir imediatamente os trechos restantes.
- **Snapping:** encaixe automático entre clipes, marcadores e pontos de corte.  
  **Caso de uso:** Alinhar cortes, legendas e efeitos sonoros com precisão sem ajustes manuais minuciosos.
- **Track Lock:** bloqueio de trilhas contra alterações.  
  **Caso de uso:** Proteger a música ou as legendas enquanto outras trilhas são editadas.
- **Track Mute:** desativação de uma trilha de áudio.  
  **Implementado no ClipForge.** Silenciamento por faixa em Tratar a voz e mixar faixa de áudio.  
  **Caso de uso:** Comparar a montagem com e sem música de fundo.
- **Track Visibility:** controle da visibilidade de uma trilha de vídeo.  
  **Caso de uso:** Inspecionar o vídeo sem a interferência de sobreposições gráficas.
- **Track Solo:** reprodução isolada de uma trilha.  
  **Cobertura parcial no ClipForge.** A escuta em Prévia e QC pode isolar uma faixa ou um item.  
  **Caso de uso:** Escutar apenas a narração para localizar problemas de gravação.
- **Clip Grouping:** agrupamento de múltiplos elementos.  
  **Caso de uso:** Mover juntos os elementos de uma abertura composta por texto, imagem e áudio.
- **Link / Unlink:** associação ou separação entre áudio e vídeo.  
  **Cobertura parcial no ClipForge.** Roteamento independente de vídeo e áudio do trecho, inclusive para retirar um componente da composição.  
  **Caso de uso:** Editar o áudio de uma entrevista independentemente da imagem.
- **Nesting:** transformação de uma sequência inteira em um único elemento editável.  
  **Caso de uso:** Tratar uma montagem complexa como um clipe dentro de outra sequência.
- **Compound Clips:** combinação de múltiplos clipes em um contêiner.  
  **Caso de uso:** Reunir elementos de um título animado para mover ou reutilizar o conjunto.
- **Adjustment Layers:** camadas que aplicam efeitos simultaneamente aos elementos inferiores.  
  **Caso de uso:** Aplicar uma correção de cor comum a várias tomadas de uma vez.
- **Markers:** marcações temporais para referência.  
  **Caso de uso:** Marcar ganchos, erros ou pontos de revisão para retornar a eles posteriormente.
- **In/Out Points:** definição de pontos de entrada e saída.  
  **Implementado no ClipForge.** Bordas editáveis no corte e no trim da sequência.  
  **Caso de uso:** Selecionar somente o trecho aproveitável de uma gravação para inserir ou exportar.
- **Frame-by-frame Navigation:** navegação quadro a quadro.  
  **Cobertura parcial no ClipForge.** Seleção de um quadro exato em Prévia e QC.  
  **Caso de uso:** Encontrar o quadro ideal para cortar uma ação ou sincronizar um efeito.
- **Timeline Zoom:** alteração da escala temporal de visualização.  
  **Implementado no ClipForge.** Zoom na timeline do editor de corte.  
  **Caso de uso:** Ampliar a timeline para cortes precisos ou reduzi-la para revisar a estrutura geral.
- **Copy/Paste Attributes:** transferência de propriedades entre clipes.  
  **Caso de uso:** Replicar enquadramento, cor ou efeitos de um clipe em outros semelhantes.
- **Match Frame:** localização do quadro correspondente no arquivo original.  
  **Cobertura parcial no ClipForge.** Ver trecho no original e inspecionar o vínculo aos PTS de origem.  
  **Caso de uso:** Recuperar a tomada original para aproveitar mais imagens próximas a um corte.
- **Gap Removal:** identificação e remoção de espaços vazios.  
  **Cobertura parcial no ClipForge.** O QC aponta lacunas. Trim e exclusão oferecem fechamento explícito em Montagem.  
  **Caso de uso:** Identificar e fechar lacunas que causariam telas pretas involuntárias.
- **Multicam Editing:** alternância entre diferentes câmeras sincronizadas.  
  **Caso de uso:** Editar podcasts com várias câmeras sem precisar alinhar cada troca manualmente.
- **Audio Waveform:** representação visual das ondas sonoras na timeline.  
  **Implementado no ClipForge.** Forma de onda na timeline do editor de corte.  
  **Caso de uso:** Localizar falas, pausas e batidas diretamente pela representação sonora.
- **Filmstrip:** visualização de miniaturas dos quadros de um clipe.&#x20;  
  **Cobertura parcial no ClipForge.** A prévia gera uma prancha amostrada de quadros, em uma execução da versão.  
  **Caso de uso:** Identificar visualmente o conteúdo de tomadas sem abrir cada arquivo.

  [image](https://www.google.com/s2/favicons?domain=https://support.apple.com\&sz=32)

  Apple Support+2



# **2. Transformação espacial e enquadramento**

- **Position:** alteração da posição horizontal e vertical.  
  **Implementado no ClipForge.** Posição X/Y por trecho em Compor e tratar imagem.  
  **Caso de uso:** Reposicionar uma pessoa ou título para melhorar a composição.
- **Scale:** ampliação ou redução do elemento.  
  **Implementado no ClipForge.** Escala por trecho e por quadro-chave.  
  **Caso de uso:** Aumentar uma tomada distante ou reduzir uma imagem sobreposta.
- **Uniform Scale:** redimensionamento proporcional.  
  **Implementado no ClipForge.** Aplique o mesmo fator aos dois eixos.  
  **Caso de uso:** Redimensionar um logotipo sem deformar suas proporções.
- **Non-uniform Scale:** redimensionamento independente dos eixos.  
  **Implementado no ClipForge.** Escalas X e Y independentes no acabamento.  
  **Caso de uso:** Ajustar um elemento a um espaço específico quando a deformação for intencional.
- **Rotation:** rotação do elemento.  
  **Implementado no ClipForge.** Rotação por trecho, com opção de quadros-chave.  
  **Caso de uso:** Corrigir uma gravação inclinada ou criar uma composição diagonal.
- **Anchor Point:** definição do ponto de referência para transformações.  
  **Implementado no ClipForge.** Âncora X/Y configurável no vídeo do trecho.  
  **Caso de uso:** Fazer um objeto girar em torno de sua extremidade, em vez de seu centro.
- **Crop:** recorte das extremidades da imagem.  
  **Implementado no ClipForge.** Recorte independente das quatro bordas.  
  **Caso de uso:** Remover bordas indesejadas ou excluir elementos periféricos.
- **Pan:** movimentação horizontal do enquadramento.  
  **Implementado no ClipForge.** Posição X animável para deslocar o enquadramento.  
  **Caso de uso:** Acompanhar horizontalmente uma pessoa que se desloca dentro de um quadro recortado.
- **Tilt:** movimentação vertical do enquadramento.  
  **Implementado no ClipForge.** Posição Y animável para deslocar o enquadramento.  
  **Caso de uso:** Ajustar o enquadramento vertical para incluir o rosto ou as mãos de um apresentador.
- **Zoom In:** aproximação da imagem.  
  **Implementado no ClipForge.** Preset de aproximação com região de interesse, âncora por palavra ou quadro e chaves editáveis.  
  **Caso de uso:** Destacar um detalhe pequeno durante uma demonstração.
- **Zoom Out:** afastamento da imagem.  
  **Implementado no ClipForge.** Preset de afastamento com rampa e retorno opcionais na sequência.  
  **Caso de uso:** Revelar o ambiente ao redor de um personagem ou objeto.
- **Punch In:** aproximação rápida para enfatizar determinado momento.  
  **Implementado no ClipForge.** Preset de aproximação imediata na palavra ou no quadro escolhido, com retorno definido e prévia do antes, durante e depois.  
  **Caso de uso:** Enfatizar uma reação, uma piada ou uma informação importante.
- **Dynamic Zoom:** aproximação ou afastamento progressivo.  
  **Implementado no ClipForge.** Preset de zoom progressivo e escala animável por quadros-chave.  
  **Caso de uso:** Adicionar movimento suave a fotografias ou tomadas estáticas.
- **Flip Horizontal:** espelhamento horizontal.  
  **Caso de uso:** Corrigir uma composição invertida ou direcionar um personagem para o lado desejado.
- **Flip Vertical:** espelhamento vertical.  
  **Caso de uso:** Corrigir uma imagem capturada de cabeça para baixo por espelhamento vertical quando necessário.
- **Skew:** inclinação geométrica da imagem.  
  **Caso de uso:** Inclinar um gráfico para acompanhar a geometria de uma superfície.
- **Perspective Transform:** alteração da perspectiva visual.  
  **Caso de uso:** Fazer uma imagem frontal parecer posicionada em uma parede inclinada.
- **Corner Pin:** manipulação independente dos quatro cantos de uma imagem.  
  **Caso de uso:** Encaixar uma interface nos quatro cantos de uma tela filmada.
- **Opacity:** controle da transparência.  
  **Implementado no ClipForge.** Opacidade estática ou animada da camada.  
  **Caso de uso:** Sobrepor uma marca-d'água discretamente ou fazer um elemento desaparecer.
- **Fit:** ajuste proporcional do conteúdo dentro do quadro.  
  **Implementado no ClipForge.** Encaixe proporcional na composição vertical.  
  **Caso de uso:** Exibir todo o vídeo sem cortar conteúdo, aceitando barras quando necessário.
- **Fill:** preenchimento completo do quadro, podendo recortar extremidades.  
  **Implementado no ClipForge.** Preenchimento com recorte central na composição vertical.  
  **Caso de uso:** Preencher um vídeo vertical sem barras, priorizando a região mais importante.
- **Stretch:** preenchimento do quadro por deformação das proporções.  
  **Caso de uso:** Ocupar toda uma área com um elemento abstrato que admite deformação.
- **Aspect Ratio Conversion:** conversão entre formatos como 16:9, 9:16, 4:5 e 1:1.  
  **Cobertura parcial no ClipForge.** Edição compõe fontes de diferentes proporções para saída vertical 9:16.  
  **Caso de uso:** Adaptar uma gravação horizontal para Reels, Shorts ou outras proporções.
- **Auto Reframe:** reenquadramento automático do conteúdo.  
  **Cobertura parcial no ClipForge.** O reenquadramento assistido em 9:16 propõe posição e escala estáticas por tomada a partir de um rosto ou de uma região indicada. Mostra quadros de evidência e conserva o ajuste manual quando a análise é inconclusiva.  
  **Caso de uso:** Manter o assunto importante visível ao converter um vídeo para outro formato.
- **Subject Centering:** centralização de uma pessoa ou objeto.  
  **Caso de uso:** Posicionar o personagem principal no centro de um corte vertical.
- **Smart Crop:** recorte orientado pelo conteúdo visual.  
  **Caso de uso:** Recortar a imagem preservando rostos, objetos ou textos relevantes.
- **Safe Zones:** delimitação de áreas seguras para textos e elementos.  
  **Cobertura parcial no ClipForge.** Preset de título na área segura da sequência. A prévia de Anúncios verticais verifica áreas por destino.  
  **Caso de uso:** Evitar que legendas sejam cobertas por botões e interfaces das plataformas.
- **Alignment:** alinhamento de elementos.  
  **Caso de uso:** Organizar títulos e imagens em uma composição visual consistente.
- **Distribution:** distribuição uniforme de elementos.  
  **Caso de uso:** Manter espaçamentos regulares entre vários cartões ou ícones.
- **Grid Guides:** utilização de grades como referência visual.  
  **Caso de uso:** Aplicar regras de composição e posicionar elementos com precisão.
- **Split Screen:** divisão da tela entre múltiplos vídeos.  
  **Caso de uso:** Exibir duas perspectivas, como entrevistador e convidado, simultaneamente.
- **Picture-in-Picture (PiP):** inserção de um vídeo menor sobre outro.  
  **Implementado no ClipForge.** Preset de janela sobreposta em uma faixa superior de vídeo.  
  **Caso de uso:** Mostrar a webcam do narrador sobre uma gravação de tela.
- **Blurred Background:** preenchimento do espaço restante com uma versão desfocada do vídeo.  
  **Implementado no ClipForge.** Fundo desfocado configurável no acabamento do trecho.  
  **Caso de uso:** Adaptar conteúdo horizontal para vertical sem deixar áreas pretas nem cortar a imagem principal.

# **3. Animações e Keyframes**

- **Keyframes:** definição de valores de propriedades em momentos específicos.  
  **Implementado no ClipForge.** Quadros-chave para transformação de vídeo, títulos e automação de áudio.  
  **Caso de uso:** Fazer um título entrar, permanecer e sair em momentos definidos.
- **Position Keyframes:** animação de posição.  
  **Implementado no ClipForge.** Posição X/Y animável no vídeo e no título.  
  **Caso de uso:** Mover uma seta até o objeto que está sendo explicado.
- **Scale Keyframes:** animação de tamanho.  
  **Implementado no ClipForge.** Escala X/Y animável no vídeo e escala animável das camadas no Carrossel em vídeo.  
  **Caso de uso:** Criar aproximações graduais ou fazer elementos crescerem ao aparecer.
- **Rotation Keyframes:** animação de rotação.  
  **Implementado no ClipForge.** Rotação animável no vídeo.  
  **Caso de uso:** Animar um logotipo giratório ou uma transição de rotação.
- **Opacity Keyframes:** animação de transparência.  
  **Implementado no ClipForge.** Opacidade animável no vídeo e no título.  
  **Caso de uso:** Fazer títulos e sobreposições surgirem e desaparecerem suavemente.
- **Effect Keyframes:** animação dos parâmetros de efeitos.  
  **Caso de uso:** Aumentar um desfoque ou brilho somente durante um momento específico.
- **Audio Keyframes:** animação de volume e propriedades sonoras.  
  **Implementado no ClipForge.** Quadros-chave de ganho e balanço por trecho.  
  **Caso de uso:** Reduzir a música gradualmente quando uma narração começa.
- **Mask Keyframes:** animação de máscaras.  
  **Caso de uso:** Mover ou alterar o formato de uma máscara conforme o assunto se desloca.
- **Linear Interpolation:** movimentação com velocidade constante.  
  **Implementado no ClipForge.** Curva linear no acabamento da sequência.  
  **Caso de uso:** Criar um deslocamento uniforme, como créditos com velocidade constante.
- **Bezier Interpolation:** movimentação controlada por curvas.  
  **Implementado no ClipForge.** Curva `bezier(x1,y1,x2,y2)` na imagem, no enquadramento e nos títulos da sequência.  
  **Caso de uso:** Controlar a aceleração de uma animação para torná-la mais natural.
- **Hold Interpolation:** manutenção de um valor até o próximo keyframe.  
  **Implementado no ClipForge.** Curva de retenção no acabamento da sequência.  
  **Caso de uso:** Trocar instantaneamente a posição ou a visibilidade de um elemento.
- **Ease In:** começa devagar e acelera até o próximo keyframe, onde chega na velocidade máxima.  
  **Implementado no ClipForge.** Curva ease-in no acabamento da sequência.  
  **Caso de uso:** Fazer um elemento partir suavemente de uma posição de repouso e sair da tela acelerando.
- **Ease Out:** começa na velocidade máxima e freia até parar no próximo keyframe.  
  **Implementado no ClipForge.** Curva ease-out no acabamento da sequência.  
  **Caso de uso:** Fazer um elemento parar suavemente ao atingir sua posição final.
- **Ease In-Out:** suavização da aceleração e desaceleração.  
  **Implementado no ClipForge.** Curva ease-in-out no acabamento da sequência.  
  **Caso de uso:** Criar movimentos que começam e terminam suavemente.
- **Graph Editor:** edição gráfica das curvas de animação.  
  **Caso de uso:** Refinar manualmente o ritmo de entradas, saídas e movimentos complexos.
- **Speed Graph:** controle da velocidade das animações.  
  **Implementado no ClipForge.** Curva `speed(a,b)`: até quando acelera e a partir de quando freia, em números e sem o gráfico.  
  **Caso de uso:** Ajustar quando um título acelera, desacelera ou atinge sua velocidade máxima.
- **Value Graph:** controle da evolução dos valores das propriedades.  
  **Caso de uso:** Controlar a evolução exata de uma propriedade, como escala ou transparência.
- **Motion Path:** definição da trajetória de movimentação.  
  **Caso de uso:** Visualizar e ajustar a trajetória percorrida por um elemento.
- **Path Animation:** movimentação ao longo de um caminho personalizado.  
  **Caso de uso:** Animar um ícone seguindo uma linha curva ou percurso desenhado.
- **Motion Blur:** desfoque associado ao movimento.  
  **Caso de uso:** Evitar que movimentos rápidos de texto pareçam excessivamente rígidos.
- **Overshoot:** ultrapassagem temporária da posição final.  
  **Caso de uso:** Fazer um título ultrapassar ligeiramente seu destino antes de se acomodar.
- **Bounce Animation:** simulação de movimento elástico ou de quique.  
  **Caso de uso:** Dar uma resposta lúdica de quique a ícones ou chamadas.
- **Spring Animation:** movimentação baseada em parâmetros de mola.  
  **Caso de uso:** Criar movimentos elásticos naturais para interfaces e elementos gráficos.
- **Wiggle:** geração de movimentos aleatórios ou semialeatórios.  
  **Caso de uso:** Simular tremores, flutuação ou pequenos movimentos orgânicos.
- **Loop Animation:** repetição contínua de uma animação.  
  **Caso de uso:** Manter um fundo animado ou indicador funcionando continuamente.
- **Ping-Pong Animation:** repetição alternada entre início e fim.  
  **Caso de uso:** Fazer uma seta oscilar repetidamente entre duas posições.
- **Parenting:** vinculação das transformações de um elemento a outro.  
  **Caso de uso:** Mover um conjunto de gráficos junto com seu elemento principal.
- **Null Objects:** objetos invisíveis utilizados como controladores.  
  **Caso de uso:** Controlar vários elementos usando um único ponto de transformação invisível.
- **Expressions:** utilização de expressões matemáticas ou código para controlar propriedades.  
  **Caso de uso:** Vincular uma barra de progresso ao tempo ou automatizar movimentos repetitivos.
- **Animation Presets:** reutilização de configurações de animação.  
  **Caso de uso:** Reutilizar uma entrada animada em todos os títulos de uma série.
- **Procedural Animation:** geração de animações a partir de regras e parâmetros.  
  **Caso de uso:** Gerar padrões de movimento variados sem criar keyframes individualmente.
- **Puppet Animation:** deformação e movimentação de partes específicas de uma imagem.&#x20;  
  **Caso de uso:** Animar braços, pernas ou outras partes de um personagem ilustrado.

  [image](https://www.google.com/s2/favicons?domain=https://helpx.adobe.com\&sz=32)

  Centro de Ajuda Adobe+1



# **4. Manipulação de tempo e velocidade**

- **Speed Control:** alteração da velocidade de reprodução.  
  **Caso de uso:** Ajustar o ritmo de uma cena para caber na duração pretendida.
- **Slow Motion:** reprodução em câmera lenta.  
  **Caso de uso:** Destacar uma ação rápida ou reação que merece observação detalhada.
- **Fast Motion:** reprodução acelerada.  
  **Caso de uso:** Condensar uma tarefa demorada sem precisar eliminar etapas.
- **Reverse Playback:** reprodução invertida.  
  **Caso de uso:** Criar um efeito de retorno ou desfazer visualmente uma ação.
- **Freeze Frame:** congelamento de um quadro.  
  **Caso de uso:** Pausar uma reação para adicionar uma explicação ou efeito cômico.
- **Frame Hold:** manutenção de um quadro por determinado intervalo.  
  **Caso de uso:** Prolongar uma imagem estática enquanto a narração continua.
- **Speed Ramping:** transição gradual entre velocidades diferentes.  
  **Caso de uso:** Alternar entre velocidade normal, lenta e rápida para enfatizar uma ação.
- **Time Remapping:** controle independente da relação entre tempo original e tempo de reprodução.  
  **Caso de uso:** Criar uma sequência com mudanças precisas de velocidade e direção.
- **Time Stretch:** expansão ou compressão da duração do conteúdo.  
  **Caso de uso:** Ajustar a duração de uma gravação ao espaço disponível na montagem.
- **Optical Flow:** geração de quadros intermediários baseada na estimativa de movimento.  
  **Caso de uso:** Suavizar câmera lenta produzida a partir de gravações com poucos quadros.
- **Frame Blending:** combinação de quadros adjacentes para suavizar movimentos.  
  **Caso de uso:** Reduzir a sensação de saltos ao adaptar a velocidade de uma tomada.
- **Frame Sampling:** seleção ou repetição de quadros existentes.  
  **Cobertura parcial no ClipForge.** Pranchas amostram quadros em uma janela da sequência.  
  **Caso de uso:** Adaptar taxas de quadros ou velocidade com baixo custo de processamento.
- **Frame Interpolation:** geração de quadros intermediários.  
  **Caso de uso:** Criar movimento mais fluido ao aumentar a taxa de quadros ou desacelerar uma cena.
- **Time Lapse:** compressão temporal de acontecimentos longos.  
  **Caso de uso:** Mostrar uma construção, pôr do sol ou processo de horas em poucos segundos.
- **Hyperlapse:** compressão temporal combinada com deslocamento de câmera.  
  **Caso de uso:** Condensar um percurso de câmera longo em um movimento rápido.
- **Boomerang:** reprodução normal seguida de reprodução invertida.  
  **Caso de uso:** Criar pequenos clipes cíclicos de ações que vão e voltam.
- **Pitch Preservation:** preservação da tonalidade da voz ao alterar a velocidade do áudio.  
  **Caso de uso:** Acelerar uma explicação sem deixar a voz artificialmente aguda.
- **Loop Playback:** repetição de determinado intervalo.  
  **Caso de uso:** Repetir uma passagem para revisar a sincronização ou criar um efeito cíclico.
- **Temporal Offset:** deslocamento temporal entre camadas.  
  **Caso de uso:** Atrasar uma sobreposição ou duplicata para gerar rastros e relações temporais.
- **Frame Rate Conversion:** conversão entre diferentes taxas de quadros.  
  **Cobertura parcial no ClipForge.** A sequência compõe fontes CFR ou VFR na grade fixa de 30 fps.  
  **Caso de uso:** Uniformizar materiais capturados em taxas diferentes para uma entrega consistente.

# **5. Cortes e mecanismos de montagem**

- **Hard Cut:** corte direto entre duas imagens.  
  **Implementado no ClipForge.** Corte direto entre trechos adjacentes.  
  **Caso de uso:** Alternar entre cenas de maneira direta e sem distrações.
- **Jump Cut:** remoção de intervalos de uma mesma cena, gerando saltos temporais.  
  **Implementado no ClipForge.** Montagem de intervalos não contíguos da mesma fonte.  
  **Caso de uso:** Eliminar hesitações e acelerar o ritmo de uma fala mantendo o mesmo enquadramento.
- **Match Cut:** conexão entre cenas por semelhança visual, sonora ou de movimento.  
  **Caso de uso:** Conectar duas cenas por um elemento semelhante para criar continuidade narrativa.
- **J-Cut:** início do áudio da próxima cena antes da troca de imagem.  
  **Caso de uso:** Introduzir a fala da próxima cena antes de mostrar quem está falando.
- **L-Cut:** continuação do áudio da cena anterior após a troca de imagem.  
  **Caso de uso:** Mostrar imagens de apoio enquanto a fala anterior continua.
- **Cutaway:** inserção temporária de uma imagem complementar.  
  **Caso de uso:** Mostrar o ambiente ou um detalhe para contextualizar a fala e ocultar cortes.
- **Cut-in:** inserção de um enquadramento mais próximo da mesma cena.  
  **Caso de uso:** Destacar um detalhe da ação sem abandonar a cena principal.
- **B-Roll Insertion:** inserção de imagens complementares sobre o conteúdo principal.  
  **Implementado no ClipForge.** A faixa superior aceita imagens autorizadas (JPEG, PNG ou WebP) e vídeos MP4 H.264. Cada inserção tem posição, duração e créditos próprios, com prévia das bordas e preservação do áudio da fala.  
  **Caso de uso:** Ilustrar uma explicação com exemplos visuais em vez de manter apenas o apresentador na tela.
- **Reaction Cut:** alternância para a reação de uma pessoa.  
  **Caso de uso:** Mostrar a resposta emocional de outra pessoa a um acontecimento.
- **Cut on Action:** corte realizado durante um movimento.  
  **Caso de uso:** Trocar de câmera durante um gesto para disfarçar a mudança de tomada.
- **Cross-cutting:** alternância entre acontecimentos diferentes.  
  **Caso de uso:** Criar tensão ao alternar acontecimentos que se desenvolvem em paralelo.
- **Montage Editing:** combinação de múltiplos acontecimentos em uma sequência condensada.  
  **Caso de uso:** Resumir uma evolução, viagem ou processo por meio de momentos representativos.
- **Beat Cutting:** sincronização dos cortes com batidas musicais.  
  **Caso de uso:** Aumentar a sensação de ritmo em trailers e montagens musicais.
- **Dialogue Cutting:** cortes orientados pela alternância entre falantes.  
  **Implementado no ClipForge.** Aparo e inserção por índices de palavras da transcrição vinculada.  
  **Caso de uso:** Mostrar o falante relevante e alternar enquadramentos conforme a conversa.
- **Silence Cutting:** remoção de intervalos sem fala.  
  **Cobertura parcial no ClipForge.** A partir de um alerta de silêncio, o editor pode revisar uma proposta de encurtamento entre duas palavras indexadas, ajustar a margem nas bordas e ouvir o A/B antes de aplicar o corte.  
  **Caso de uso:** Encurtar gravações longas removendo silêncios que não contribuem para a narrativa.
- **Pause Shortening:** redução da duração de pausas sem eliminá-las completamente.  
  **Cobertura parcial no ClipForge.** Inspecione os alertas de silêncio e ajuste as bordas com trim.  
  **Caso de uso:** Manter naturalidade na fala enquanto se reduz o tempo ocioso.
- **Filler Word Removal:** remoção de vícios de linguagem e hesitações.  
  **Caso de uso:** Remover hesitações verbais para deixar uma apresentação mais clara.
- **Scene Detection:** identificação automática de mudanças de cena.  
  **Cobertura parcial no ClipForge.** Percepção assistida sinaliza mudanças de cena por contraste na janela revisada.  
  **Caso de uso:** Dividir automaticamente uma gravação pronta em cenas para facilitar a remontagem.
- **Shot Boundary Detection:** identificação dos limites entre tomadas.  
  **Cobertura parcial no ClipForge.** O alerta mostra o quadro anterior e o inicial da mudança detectada.  
  **Caso de uso:** Identificar cada tomada individual para indexar e selecionar material.
- **Text-Based Editing:** manipulação dos cortes por meio da transcrição.  
  **Cobertura parcial no ClipForge.** Trim e inserção ancorados aos índices inclusivos de palavras.  
  **Caso de uso:** Excluir ou reorganizar falas editando texto em vez de procurar manualmente na timeline.
- **Automatic Highlights:** identificação automática de momentos relevantes.  
  **Caso de uso:** Encontrar rapidamente momentos interessantes em gravações extensas.
- **Multi-camera Switching:** alternância entre diferentes fontes de vídeo.  
  **Caso de uso:** Escolher a melhor perspectiva em uma entrevista ou evento com várias câmeras.
- **Audio-based Cutting:** determinação de cortes com base em eventos sonoros.  
  **Caso de uso:** Cortar a partir de risadas, batidas, início de falas ou outros eventos sonoros.

# **6. Transições**

- **Cross Dissolve:** sobreposição progressiva entre dois clipes.  
  **Implementado no ClipForge.** Dissolução de entrada com duração e curva ajustáveis.  
  **Caso de uso:** Suavizar a passagem entre cenas relacionadas ou sugerir passagem de tempo.
- **Fade In:** aparecimento gradual.  
  **Implementado no ClipForge.** Fade de entrada por quadro para vídeo e áudio.  
  **Caso de uso:** Introduzir um vídeo ou elemento sem aparecimento brusco.
- **Fade Out:** desaparecimento gradual.  
  **Implementado no ClipForge.** Fade de saída por quadro para vídeo e áudio.  
  **Caso de uso:** Encerrar uma cena ou título de maneira gradual.
- **Dip to Black:** transição intermediada por uma tela preta.  
  **Implementado no ClipForge.** Transição de entrada por preto em Compor e tratar imagem.  
  **Caso de uso:** Separar capítulos ou marcar uma pausa narrativa.
- **Dip to White:** transição intermediada por uma tela branca.  
  **Implementado no ClipForge.** Transição de entrada por branco em Compor e tratar imagem.  
  **Caso de uso:** Sugerir um flashback, uma lembrança ou mudança luminosa entre cenas.
- **Slide Transition:** deslocamento de um clipe para revelar outro.  
  **Implementado no ClipForge.** Deslize de entrada à esquerda ou à direita no acabamento da sequência.  
  **Caso de uso:** Apresentar uma nova seção com deslocamento visual claro.
- **Push Transition:** deslocamento de uma imagem empurrando a anterior.  
  **Caso de uso:** Reforçar a ideia de progressão entre cartões, telas ou capítulos.
- **Wipe:** revelação progressiva de uma imagem por determinada direção ou forma.  
  **Caso de uso:** Revelar uma nova cena seguindo uma direção coerente com o movimento.
- **Zoom Transition:** transição por ampliação ou redução.  
  **Caso de uso:** Conectar cenas dinâmicas simulando aproximação ou afastamento.
- **Spin Transition:** transição por rotação.  
  **Caso de uso:** Criar mudanças estilizadas em aberturas ou montagens de alta energia.
- **Whip Pan:** transição simulando movimentação rápida de câmera.  
  **Caso de uso:** Unir tomadas com movimento lateral semelhante para esconder o corte.
- **Motion Blur Transition:** transição com desfoque de movimento.  
  **Caso de uso:** Suavizar mudanças rápidas entre elementos animados.
- **Glitch Transition:** transição simulando falhas digitais.  
  **Caso de uso:** Marcar uma mudança de assunto com estética tecnológica ou experimental.
- **Flash Transition:** transição por clarão luminoso.  
  **Caso de uso:** Simular um disparo de câmera ou acentuar uma batida musical.
- **Blur Transition:** transição por desfoque.  
  **Caso de uso:** Mudar de cena sem um corte abrupto, especialmente em sequências contemplativas.
- **RGB Split Transition:** separação temporária dos canais de cor.  
  **Caso de uso:** Criar uma passagem estilizada em conteúdo digital ou de jogos.
- **Light Leak Transition:** transição simulando vazamento de luz.  
  **Caso de uso:** Evocar uma estética analógica e conectar imagens com luz.
- **Film Burn:** transição simulando queima de película.  
  **Caso de uso:** Simular uma troca de tomada em montagem com aparência de filme.
- **Mask Transition:** transição utilizando máscaras.  
  **Caso de uso:** Usar um objeto em movimento para revelar a próxima cena.
- **Shape Transition:** transição utilizando formas geométricas.  
  **Caso de uso:** Criar passagens alinhadas à identidade visual de uma marca.
- **Luma Transition:** transição baseada na luminosidade dos pixels.  
  **Caso de uso:** Revelar uma cena por meio de regiões claras ou escuras de uma textura.
- **Morph Transition:** transformação gradual entre duas imagens.  
  **Caso de uso:** Conectar tomadas visualmente parecidas ou suavizar pequenas descontinuidades quando apropriado.
- **Seamless Transition:** transição que busca continuidade visual entre cenas.  
  **Caso de uso:** Fazer a montagem parecer um movimento contínuo apesar da mudança de tomada.
- **3D Transition:** transição utilizando transformações tridimensionais.  
  **Caso de uso:** Criar passagens com profundidade em títulos e apresentações.
- **Custom Transition:** criação de transições personalizadas com efeitos, máscaras e keyframes.  
  **Caso de uso:** Construir uma transição própria que combine com o movimento e a linguagem do vídeo.

# **7. Máscaras, recortes e isolamento**

- **Rectangle Mask:** máscara retangular.  
  **Caso de uso:** Isolar uma tela, janela ou região retangular para aplicar um efeito localizado.
- **Ellipse Mask:** máscara elíptica.  
  **Caso de uso:** Desfocar um rosto ou destacar um objeto circular.
- **Polygon Mask:** máscara poligonal.  
  **Caso de uso:** Recortar objetos de contorno angular, como placas ou edifícios.
- **Freehand Mask:** máscara desenhada manualmente.  
  **Caso de uso:** Isolar uma região irregular que não pode ser descrita por formas simples.
- **Bezier Mask:** máscara com curvas ajustáveis.  
  **Caso de uso:** Recortar contornos complexos com bordas curvas e ajustáveis.
- **Linear Gradient Mask:** máscara com transparência gradual linear.  
  **Caso de uso:** Misturar duas imagens suavemente ou escurecer parte de um quadro.
- **Radial Gradient Mask:** máscara com transparência gradual radial.  
  **Caso de uso:** Criar um foco suave em uma região central sem afetar bruscamente as bordas.
- **Mask Feather:** suavização das bordas da máscara.  
  **Caso de uso:** Evitar que o recorte apresente bordas duras e artificiais.
- **Mask Expansion:** expansão ou contração da área mascarada.  
  **Caso de uso:** Incluir uma margem ao redor de um rosto censurado ou corrigir bordas do recorte.
- **Mask Opacity:** controle da intensidade da máscara.  
  **Caso de uso:** Controlar quanto do efeito localizado deve aparecer.
- **Mask Inversion:** inversão da região selecionada.  
  **Caso de uso:** Aplicar uma correção a todo o fundo, preservando o objeto selecionado.
- **Mask Tracking:** movimentação automática da máscara acompanhando um objeto.  
  **Caso de uso:** Manter um desfoque sobre um objeto que se move durante a gravação.
- **Chroma Key:** remoção de uma cor específica do vídeo.  
  **Caso de uso:** Substituir um fundo de cor uniforme por outro cenário.
- **Green Screen:** isolamento de elementos sobre fundo verde.  
  **Caso de uso:** Inserir um apresentador em um cenário virtual gravando sobre fundo verde.
- **Blue Screen:** isolamento de elementos sobre fundo azul.  
  **Caso de uso:** Recortar um personagem quando o fundo azul oferece melhor separação de cores.
- **Luma Key:** isolamento com base na luminosidade.  
  **Caso de uso:** Isolar elementos brilhantes, como fumaça iluminada, sobre fundo escuro.
- **Color Key:** isolamento com base em valores de cor.  
  **Caso de uso:** Remover ou selecionar regiões que compartilham uma cor específica.
- **Difference Key:** isolamento por diferença entre imagens.  
  **Caso de uso:** Separar um objeto móvel de um cenário fixo com uma imagem de referência.
- **Rotoscoping:** isolamento de elementos ao longo dos quadros.  
  **Caso de uso:** Isolar um personagem que passa na frente de gráficos ou efeitos.
- **AI Rotoscoping:** isolamento automatizado de pessoas e objetos.  
  **Caso de uso:** Separar pessoas do fundo com menos trabalho manual quadro a quadro.
- **Background Removal:** remoção automática do fundo.  
  **Caso de uso:** Produzir vídeos de apresentadores sobre fundos transparentes sem chroma key.
- **Background Replacement:** substituição do cenário original.  
  **Caso de uso:** Inserir o apresentador em um ambiente visual diferente do original.
- **Garbage Matte:** remoção de regiões indesejadas ao redor do elemento principal.  
  **Caso de uso:** Excluir suportes, equipamentos ou áreas externas ao recorte principal.
- **Spill Suppression:** remoção de reflexos da cor utilizada no chroma key.  
  **Caso de uso:** Remover reflexos verdes ou azuis na pele e nas roupas após o recorte.
- **Edge Refinement:** refinamento das extremidades do recorte.  
  **Caso de uso:** Melhorar contornos serrilhados ou halos artificiais na composição.
- **Hair Masking:** isolamento detalhado de cabelos e fios.  
  **Caso de uso:** Preservar fios finos de cabelo ao trocar o cenário.
- **Alpha Matte:** utilização da transparência de uma camada como máscara.  
  **Caso de uso:** Usar a silhueta de um texto para revelar um vídeo dentro dele.
- **Luma Matte:** utilização da luminosidade de uma camada como máscara.  
  **Caso de uso:** Revelar uma camada seguindo a luminosidade de uma textura animada.
- **Depth Mask:** isolamento baseado na profundidade estimada da cena.  
  **Caso de uso:** Aplicar desfoque ou correção apenas ao primeiro plano ou fundo.
- **Semantic Segmentation:** separação de elementos por categorias semânticas, como pessoa, céu e vegetação.&#x20;  
  **Caso de uso:** Selecionar categorias como céu ou pessoa para aplicar efeitos independentemente.

  [image](https://www.google.com/s2/favicons?domain=https://www.blackmagicdesign.com\&sz=32)

  Blackmagic Design+2



# **8. Tracking e rastreamento**

- **Point Tracking:** rastreamento de um ponto específico da imagem.  
  **Caso de uso:** Fixar uma seta a um ponto identificável de um objeto em movimento.
- **Two-Point Tracking:** rastreamento de dois pontos para estimar posição, escala e rotação.  
  **Caso de uso:** Acompanhar uma placa que se desloca, gira e muda de tamanho.
- **Multi-Point Tracking:** rastreamento simultâneo de múltiplos pontos.  
  **Caso de uso:** Obter rastreamento mais robusto usando várias referências visuais.
- **Planar Tracking:** rastreamento de superfícies planas em perspectiva.  
  **Caso de uso:** Substituir o conteúdo de uma tela vista em perspectiva.
- **Object Tracking:** acompanhamento de objetos.  
  **Caso de uso:** Manter um rótulo associado a um produto que se move.
- **Face Detection:** identificação de rostos presentes no quadro.  
  **Cobertura parcial no ClipForge.** Localização aproximada de rosto na Skill de Anúncios verticais, com verificação visual.  
  **Caso de uso:** Localizar rostos para orientar cortes, enquadramento ou censura.
- **Face Tracking:** acompanhamento da posição de rostos.  
  **Cobertura parcial no ClipForge.** A Skill de Anúncios verticais relocaliza o rosto periodicamente em bruto longo.  
  **Caso de uso:** Manter um rosto centralizado durante uma conversão para vídeo vertical.
- **Facial Landmark Tracking:** rastreamento de olhos, boca, nariz e outros pontos faciais.  
  **Caso de uso:** Posicionar efeitos próximos aos olhos ou boca de forma consistente.
- **Eye Tracking:** acompanhamento da posição dos olhos.  
  **Caso de uso:** Acompanhar a região ocular para efeitos ou análise de enquadramento.
- **Body Tracking:** acompanhamento da movimentação corporal.  
  **Caso de uso:** Acompanhar uma pessoa inteira para manter gráficos próximos ao corpo.
- **Pose Estimation:** identificação da posição das articulações.  
  **Caso de uso:** Animar um personagem digital com base nos movimentos de uma pessoa.
- **Hand Tracking:** rastreamento das mãos.  
  **Caso de uso:** Destacar gestos ou inserir um gráfico próximo às mãos em um tutorial.
- **Person Tracking:** acompanhamento de uma pessoa ao longo do vídeo.  
  **Caso de uso:** Manter o mesmo personagem como assunto principal ao longo de uma cena.
- **Multi-object Tracking:** rastreamento simultâneo de múltiplos objetos.  
  **Caso de uso:** Acompanhar vários participantes de um evento sem confundir suas trajetórias.
- **Object Re-identification:** recuperação da identidade de um objeto após desaparecer temporariamente.  
  **Caso de uso:** Retomar o acompanhamento do mesmo objeto após uma obstrução ou saída temporária.
- **Camera Tracking:** reconstrução da movimentação da câmera.  
  **Caso de uso:** Fazer elementos inseridos acompanharem os movimentos da filmagem.
- **3D Camera Tracking:** estimativa da movimentação da câmera em espaço tridimensional.  
  **Caso de uso:** Posicionar objetos virtuais no espaço de uma cena real com perspectiva coerente.
- **Surface Tracking:** acompanhamento de superfícies deformáveis.  
  **Caso de uso:** Aplicar gráficos a roupas ou outras superfícies que mudam de forma.
- **Motion Tracking:** acompanhamento da movimentação visual.  
  **Caso de uso:** Sincronizar textos e efeitos com o deslocamento de elementos filmados.
- **Track Smoothing:** suavização da trajetória rastreada.  
  **Caso de uso:** Evitar que o reenquadramento automático trema por pequenas variações da detecção.
- **Motion Prediction:** estimativa da posição futura de um objeto.  
  **Caso de uso:** Antecipar deslocamentos curtos para manter o assunto no quadro com fluidez.
- **Occlusion Handling:** tratamento de situações em que o objeto fica encoberto.  
  **Caso de uso:** Evitar perder o rastreamento quando um objeto passa atrás de outro.
- **Tracking Data Export:** exportação dos dados de rastreamento.  
  **Caso de uso:** Reutilizar trajetórias calculadas em outro software ou etapa de processamento.
- **Tracking Attachment:** vinculação de textos, imagens ou efeitos ao objeto rastreado.  
  **Caso de uso:** Fazer nomes, setas ou desfoques acompanharem um objeto automaticamente.
- **Active Speaker Detection:** identificação da pessoa que está falando.  
  **Caso de uso:** Identificar quem deve receber destaque visual em uma conversa.
- **Speaker-following Camera:** reenquadramento orientado pelo falante ativo.  
  **Caso de uso:** Alternar ou mover o enquadramento para a pessoa que está falando.
- **Automatic Censor Tracking:** acompanhamento automático de elementos que precisam ser censurados.  
  **Caso de uso:** Manter rostos, placas ou informações privadas ocultos durante todo o movimento.

# **9. Estabilização e correção de câmera**

- **Video Stabilization:** redução de movimentações indesejadas.  
  **Caso de uso:** Melhorar tomadas feitas com câmera na mão sem precisar regravá-las.
- **Warp Stabilization:** estabilização por transformação espacial de regiões da imagem.  
  **Caso de uso:** Suavizar tremores complexos que não são corrigidos apenas com deslocamento.
- **Perspective Stabilization:** estabilização utilizando correções de perspectiva.  
  **Caso de uso:** Compensar mudanças indesejadas de perspectiva em uma filmagem.
- **Translation Stabilization:** correção de deslocamentos horizontais e verticais.  
  **Caso de uso:** Corrigir pequenos deslocamentos laterais ou verticais sem deformações complexas.
- **Rotation Stabilization:** correção de rotações.  
  **Caso de uso:** Reduzir oscilações de inclinação em tomadas instáveis.
- **Horizon Leveling:** alinhamento automático do horizonte.  
  **Caso de uso:** Corrigir um horizonte torto em paisagens ou filmagens de ação.
- **Rolling Shutter Correction:** correção de deformações provocadas pela leitura sequencial do sensor.  
  **Caso de uso:** Reduzir inclinações e deformações produzidas por movimentos rápidos do sensor.
- **Lens Distortion Correction:** correção das distorções ópticas da lente.  
  **Caso de uso:** Restaurar linhas retas deformadas pela lente.
- **Fisheye Correction:** correção de distorções de lentes grande-angulares.  
  **Caso de uso:** Reduzir a curvatura exagerada de filmagens feitas com lentes olho de peixe.
- **Lens Profile Correction:** aplicação de correções específicas para determinada lente.  
  **Caso de uso:** Aplicar correções compatíveis com a lente usada na captura.
- **Auto Crop Stabilization:** recorte automático das bordas resultantes da estabilização.  
  **Caso de uso:** Ocultar bordas vazias geradas pela movimentação da imagem estabilizada.
- **Camera Shake:** simulação de tremores de câmera.  
  **Caso de uso:** Adicionar impacto a uma ação ou simular uma gravação instável intencionalmente.
- **Virtual Camera Movement:** simulação de movimentos de câmera sobre conteúdo estático.  
  **Caso de uso:** Dar movimento a uma fotografia, ilustração ou gravação estática.
- **Dolly Zoom:** simulação ou criação de alterações combinadas de perspectiva e distância focal.  
  **Caso de uso:** Criar uma sensação de estranhamento ou tensão pela mudança de perspectiva aparente.
- **Parallax Effect:** simulação de profundidade pela movimentação independente de camadas.  
  **Caso de uso:** Dar profundidade a uma imagem estática separando fundo e primeiro plano.

# **10. Correção de cor — Color Correction**

- **Exposure:** ajuste da exposição.  
  **Implementado no ClipForge.** Ajuste de exposição no fluxo de Anúncios verticais.  
  **Caso de uso:** Corrigir uma tomada subexposta ou excessivamente clara.
- **Brightness:** ajuste do brilho.  
  **Implementado no ClipForge.** Controle de brilho no acabamento da sequência.  
  **Caso de uso:** Melhorar a visibilidade geral de uma imagem escura.
- **Contrast:** ajuste da diferença entre regiões claras e escuras.  
  **Implementado no ClipForge.** Controle de contraste no acabamento da sequência e nos Anúncios verticais.  
  **Caso de uso:** Dar separação visual entre elementos sem deixar a imagem lavada.
- **Highlights:** ajuste das regiões mais iluminadas.  
  **Caso de uso:** Recuperar detalhes de nuvens, janelas ou reflexos quando o material permite.
- **Shadows:** ajuste das regiões escuras.  
  **Caso de uso:** Revelar detalhes em roupas escuras ou regiões pouco iluminadas.
- **Whites:** controle dos tons próximos ao branco.  
  **Caso de uso:** Ajustar o ponto branco para dar brilho sem perder informação desnecessariamente.
- **Blacks:** controle dos tons próximos ao preto.  
  **Caso de uso:** Ajustar o ponto preto para obter profundidade sem esmagar sombras.
- **Temperature:** ajuste entre tonalidades quentes e frias.  
  **Implementado no ClipForge.** Ajuste de temperatura no fluxo de Anúncios verticais.  
  **Caso de uso:** Corrigir a aparência azulada ou amarelada de uma iluminação.
- **Tint:** equilíbrio entre tonalidades verdes e magentas.  
  **Implementado no ClipForge.** Ajuste de matiz no fluxo de Anúncios verticais.  
  **Caso de uso:** Neutralizar uma dominante esverdeada ou magenta causada pela iluminação.
- **White Balance:** neutralização das dominantes de cor.  
  **Caso de uso:** Fazer objetos neutros parecerem neutros e manter cores consistentes.
- **Saturation:** ajuste da intensidade das cores.  
  **Implementado no ClipForge.** Controle de saturação no acabamento da sequência e nos Anúncios verticais.  
  **Caso de uso:** Devolver intensidade a uma imagem apagada ou conter cores exageradas.
- **Vibrance:** ajuste seletivo da saturação.  
  **Caso de uso:** Valorizar cores pouco saturadas preservando melhor as já intensas.
- **Gamma:** ajuste dos tons médios.  
  **Caso de uso:** Clarear rostos e tons médios sem alterar igualmente os extremos.
- **Lift:** controle predominante das regiões escuras.  
  **Caso de uso:** Ajustar a aparência das sombras e dos pretos.
- **Gain:** controle predominante das regiões claras.  
  **Caso de uso:** Controlar a intensidade e a coloração das áreas mais claras.
- **Offset:** alteração global dos níveis de cor.  
  **Caso de uso:** Compensar uma dominante cromática ou mudança global de exposição.
- **RGB Curves:** controle tonal individual dos canais vermelho, verde e azul.  
  **Caso de uso:** Corrigir uma dominante de cor somente em determinadas regiões tonais.
- **Luma Curve:** controle da distribuição de luminosidade.  
  **Caso de uso:** Construir contraste personalizado sem alterar diretamente a tonalidade das cores.
- **Hue vs. Hue:** substituição seletiva de tonalidades.  
  **Caso de uso:** Mudar a cor de um produto ou cenário sem afetar todas as outras cores.
- **Hue vs. Saturation:** ajuste de saturação por tonalidade.  
  **Caso de uso:** Reduzir o verde exagerado de uma vegetação sem dessaturar o restante.
- **Hue vs. Luma:** ajuste de luminosidade por tonalidade.  
  **Caso de uso:** Clarear um objeto azul sem elevar a luminosidade global.
- **Luma vs. Saturation:** ajuste de saturação por luminosidade.  
  **Caso de uso:** Reduzir cores excessivas em sombras ou altas luzes.
- **Saturation vs. Saturation:** ajuste seletivo conforme o nível original de saturação.  
  **Caso de uso:** Controlar cores muito saturadas preservando as regiões mais discretas.
- **Color Wheels:** manipulação das cores por regiões tonais.  
  **Caso de uso:** Criar equilíbrio cromático independente nas sombras, meios-tons e luzes.
- **Color Match:** correspondência de cores entre imagens.  
  **Caso de uso:** Fazer câmeras diferentes parecerem parte da mesma gravação.
- **Auto Color Correction:** correção automática de cor.  
  **Caso de uso:** Obter uma base visual equilibrada rapidamente antes de ajustes manuais.
- **Skin Tone Correction:** ajuste específico dos tons de pele.  
  **Caso de uso:** Corrigir dominantes na pele sem alterar desnecessariamente o cenário.
- **Selective Color Correction:** correção de regiões ou cores específicas.  
  **Caso de uso:** Ajustar apenas o objeto, região ou cor que apresenta problema.
- **Color Qualifier:** seleção de pixels por características cromáticas.  
  **Caso de uso:** Selecionar uma faixa de cor para corrigir pele, céu ou um produto.
- **Color Warper:** manipulação de relações cromáticas por meio de uma malha.  
  **Caso de uso:** Refinar várias relações de cor simultaneamente com controle visual.
- **Gamut Mapping:** adaptação das cores entre espaços cromáticos.  
  **Caso de uso:** Evitar cores fora das capacidades do dispositivo ou padrão de destino.
- **Tone Mapping:** adaptação da faixa dinâmica.  
  **Caso de uso:** Preservar a aparência de altas luzes ao converter HDR para SDR.
- **Color Space Transform:** conversão entre espaços de cor.  
  **Caso de uso:** Converter material Log ou de outra câmera para um espaço de trabalho comum.

# **11. Estilização de cor — Color Grading**

- **LUTs:** aplicação de tabelas de transformação de cores.  
  **Caso de uso:** Aplicar uma transformação cromática padronizada a várias tomadas.
- **Technical LUTs:** conversão técnica entre perfis e espaços de cor.  
  **Caso de uso:** Converter uma gravação Log para um espaço de cor de visualização adequado.
- **Creative LUTs:** aplicação de estilos cromáticos.  
  **Caso de uso:** Aplicar rapidamente uma estética de marca ou referência visual.
- **Cinematic Grading:** construção de estilos visuais cinematográficos.  
  **Caso de uso:** Construir uma atmosfera visual coerente com o gênero e a narrativa.
- **Teal and Orange:** estilização baseada em contraste entre tons azulados e alaranjados.  
  **Caso de uso:** Separar visualmente tons de pele quentes de cenários frios.
- **Film Emulation:** simulação das características cromáticas de películas.  
  **Caso de uso:** Reproduzir a aparência de filmes analógicos em gravações digitais.
- **Bleach Bypass:** simulação de contraste elevado e baixa saturação.  
  **Caso de uso:** Criar uma aparência áspera, dramática ou industrial.
- **Black and White:** conversão para preto e branco.  
  **Caso de uso:** Remover a distração das cores e enfatizar formas, contraste ou nostalgia.
- **Sepia:** aplicação de tonalidades amarronzadas.  
  **Caso de uso:** Evocar fotografias antigas ou lembranças históricas.
- **Duotone:** estilização utilizando duas cores predominantes.  
  **Caso de uso:** Construir peças gráficas com uma paleta reduzida e identidade forte.
- **Color Isolation:** preservação seletiva de determinadas cores.  
  **Caso de uso:** Destacar um objeto colorido em um cenário dessaturado.
- **Split Toning:** aplicação de tonalidades diferentes em sombras e realces.  
  **Caso de uso:** Criar atmosferas contrastantes, como sombras frias e luzes quentes.
- **Vignette:** escurecimento ou clareamento das bordas.  
  **Implementado no ClipForge.** Controle de vinheta no fluxo de Anúncios verticais.  
  **Caso de uso:** Direcionar a atenção do espectador para o centro ou iluminar as bordas.
- **Halation:** simulação de dispersão luminosa nas áreas de alto brilho.  
  **Caso de uso:** Reproduzir halos luminosos característicos de certas películas.
- **Film Grain:** simulação de granulação de película.  
  **Caso de uso:** Adicionar textura orgânica e reduzir a aparência excessivamente digital.
- **Film Fade:** simulação de contraste reduzido e pretos elevados.  
  **Caso de uso:** Criar uma estética suave, nostálgica ou desbotada.
- **HDR Grading:** manipulação de imagens com alta faixa dinâmica.  
  **Caso de uso:** Preservar e estilizar detalhes em luzes intensas e sombras de uma entrega HDR.
- **Power Windows:** aplicação localizada de correções por máscaras.  
  **Caso de uso:** Iluminar um rosto ou escurecer um fundo sem alterar toda a imagem.
- **Node-based Grading:** organização das correções em nós conectados.  
  **Caso de uso:** Separar correções técnicas e criativas em etapas controláveis e reutilizáveis.
- **Layer-based Grading:** organização das correções em camadas.  
  **Caso de uso:** Organizar ajustes em camadas que possam ser modificadas individualmente.
- **Grade Presets:** armazenamento e reutilização de configurações cromáticas.  
  **Implementado no ClipForge.** O fluxo de Anúncios verticais aceita presets com ajustes por cima.  
  **Caso de uso:** Manter a mesma aparência visual em uma série de vídeos.

# **12. Instrumentos de análise de imagem**

- **Histogram:** análise da distribuição de luminosidade e cores.  
  **Caso de uso:** Verificar se a imagem concentra informação nas sombras ou altas luzes.
- **Waveform Monitor:** representação dos níveis de sinal da imagem.  
  **Caso de uso:** Comparar objetivamente os níveis de luminosidade entre tomadas.
- **RGB Parade:** análise independente dos canais de cor.  
  **Caso de uso:** Identificar dominantes de cor comparando os níveis dos três canais.
- **Vectorscope:** análise de tonalidade e saturação.  
  **Caso de uso:** Avaliar saturação e tendências cromáticas sem depender apenas do monitor.
- **Skin Tone Indicator:** referência cromática para tons de pele.  
  **Caso de uso:** Usar uma referência para avaliar dominantes nos tons de pele, respeitando sua variação natural.
- **False Color:** representação da exposição por cores artificiais.  
  **Caso de uso:** Localizar rapidamente regiões subexpostas ou superexpostas.
- **Zebra Pattern:** identificação de regiões que atingem determinados níveis de exposição.  
  **Caso de uso:** Identificar áreas próximas de um limite de exposição definido.
- **Clipping Detection:** identificação de perda de informação nos extremos tonais.  
  **Caso de uso:** Detectar detalhes potencialmente perdidos por pretos esmagados ou brancos estourados.
- **Focus Peaking:** destaque das regiões com maior nitidez aparente.  
  **Caso de uso:** Identificar regiões aparentemente nítidas ao conferir o foco.
- **Pixel Inspector:** inspeção dos valores individuais dos pixels.  
  **Caso de uso:** Verificar valores precisos de cor ou luminosidade de uma região.
- **Split View:** comparação simultânea entre versões.  
  **Cobertura parcial no ClipForge.** Prévia põe a composição e a referência lado a lado no mesmo quadro de saída.  
  **Caso de uso:** Comparar duas correções ou tomadas lado a lado.
- **Reference Frame:** utilização de um quadro como referência visual.  
  **Implementado no ClipForge.** Comparação por quadro com a fonte ou outra revisão do mesmo projeto.  
  **Caso de uso:** Igualar a aparência de outras cenas a um quadro aprovado.
- **Before/After Comparison:** comparação entre conteúdo original e processado.  
  **Implementado no ClipForge.** Comparação por quadro entre revisões e prévia neutra versus tratada nos Anúncios verticais.  
  **Caso de uso:** Verificar se um tratamento realmente melhorou o material original.
- **Gamut Warning:** identificação de cores fora do espaço cromático de destino.&#x20;  
  **Caso de uso:** Detectar cores que podem ser alteradas ou cortadas na conversão para o formato de entrega.

  [image](https://www.google.com/s2/favicons?domain=https://www.blackmagicdesign.com\&sz=32)

  Blackmagic Design+1



# **13. Efeitos visuais — VFX**

- **Gaussian Blur:** desfoque gaussiano.  
  **Implementado no ClipForge.** Desfoque gaussiano estático por trecho.  
  **Caso de uso:** Suavizar fundos, esconder detalhes ou criar áreas de apoio para texto.
- **Directional Blur:** desfoque orientado por direção.  
  **Caso de uso:** Simular movimento rápido em uma direção específica.
- **Radial Blur:** desfoque radial.  
  **Caso de uso:** Criar uma sensação de giro ou movimento radial.
- **Zoom Blur:** desfoque simulando aproximação.  
  **Caso de uso:** Reforçar uma aproximação rápida em uma ação ou transição.
- **Lens Blur:** simulação de desfoque óptico.  
  **Caso de uso:** Simular o desfoque de uma lente para separar assunto e fundo.
- **Depth of Field:** simulação de profundidade de campo.  
  **Caso de uso:** Direcionar a atenção para uma determinada distância na cena.
- **Bokeh:** simulação de pontos luminosos desfocados.  
  **Caso de uso:** Criar um fundo luminoso e suave com pontos de luz desfocados.
- **Mosaic:** pixelização de regiões.  
  **Caso de uso:** Censurar rostos, placas ou informações sensíveis.
- **Sharpen:** aumento de nitidez.  
  **Caso de uso:** Realçar detalhes em uma imagem ligeiramente suave.
- **Unsharp Mask:** aumento de nitidez por contraste localizado.  
  **Caso de uso:** Melhorar a definição de bordas com controle sobre o contraste local.
- **Glow:** geração de brilho ao redor de elementos luminosos.  
  **Caso de uso:** Dar aparência luminosa a textos, neon ou objetos de fantasia.
- **Bloom:** dispersão de luminosidade em regiões brilhantes.  
  **Caso de uso:** Suavizar e espalhar o brilho das altas luzes para criar atmosfera.
- **Lens Flare:** simulação de reflexos internos de lentes.  
  **Caso de uso:** Simular a incidência de uma fonte luminosa forte na câmera.
- **Light Rays:** simulação de raios luminosos.  
  **Caso de uso:** Reforçar visualmente a presença de luz atravessando um ambiente.
- **Drop Shadow:** geração de sombras projetadas.  
  **Caso de uso:** Separar texto ou elementos gráficos do fundo e melhorar a leitura.
- **Inner Shadow:** geração de sombras internas.  
  **Caso de uso:** Dar profundidade interna a botões, formas ou títulos.
- **Outer Glow:** brilho externo.  
  **Caso de uso:** Destacar um objeto ou texto luminoso sobre um fundo escuro.
- **Inner Glow:** brilho interno.  
  **Caso de uso:** Simular iluminação nas bordas internas de formas.
- **Chromatic Aberration:** separação cromática simulando imperfeições ópticas.  
  **Caso de uso:** Criar uma aparência óptica imperfeita ou estilizada.
- **RGB Split:** deslocamento independente dos canais de cor.  
  **Caso de uso:** Simular interferências digitais ou enfatizar um impacto visual.
- **Glitch:** simulação de falhas digitais.  
  **Implementado no ClipForge.** Glitch de marca no fluxo de Anúncios verticais.  
  **Caso de uso:** Representar falhas de transmissão, corrupção ou estética tecnológica.
- **VHS Effect:** simulação de gravações analógicas.  
  **Caso de uso:** Evocar vídeos caseiros ou gravações de décadas passadas.
- **CRT Effect:** simulação de monitores antigos.  
  **Caso de uso:** Reproduzir a aparência de uma televisão ou monitor antigo.
- **Scanlines:** geração de linhas horizontais.  
  **Caso de uso:** Criar textura de tela analógica em gráficos ou cenas.
- **Posterize:** redução da quantidade de níveis tonais.  
  **Caso de uso:** Transformar imagens em uma estética gráfica de poucas tonalidades.
- **Posterize Time:** redução aparente da taxa de quadros.  
  **Caso de uso:** Simular animação em baixa taxa de quadros ou movimento entrecortado.
- **Pixelation:** redução aparente da resolução.  
  **Caso de uso:** Criar aparência de baixa resolução ou ocultar detalhes de forma estilizada.
- **Noise:** adição de ruído visual.  
  **Caso de uso:** Adicionar textura ou integrar elementos com níveis de granulação diferentes.
- **Distortion:** deformação da imagem.  
  **Caso de uso:** Criar deformações expressivas ou efeitos de lente estilizados.
- **Wave Warp:** deformação por ondas.  
  **Caso de uso:** Simular uma bandeira ondulando ou uma imagem em superfície líquida.
- **Displacement Map:** deformação orientada por outra imagem.  
  **Caso de uso:** Fazer uma imagem acompanhar a textura ou relevo de outra.
- **Turbulent Displace:** deformação procedural irregular.  
  **Caso de uso:** Criar distorções orgânicas, como fumaça, energia ou calor.
- **Liquify:** manipulação localizada dos pixels.  
  **Caso de uso:** Ajustar localmente uma forma ou criar deformações cômicas.
- **Mirror:** criação de reflexos simétricos.  
  **Caso de uso:** Criar composições simétricas ou reflexos abstratos.
- **Kaleidoscope:** repetição simétrica de padrões.  
  **Caso de uso:** Produzir padrões geométricos repetitivos para clipes musicais.
- **Echo:** repetição de imagens em diferentes intervalos temporais.  
  **Caso de uso:** Mostrar várias posições anteriores de um objeto em movimento.
- **Ghosting:** sobreposição de rastros temporais.  
  **Caso de uso:** Criar uma sensação de fantasma ou rastro em movimentos rápidos.
- **Double Exposure:** combinação de duas imagens sobrepostas.  
  **Caso de uso:** Combinar um retrato e uma paisagem em uma composição artística.
- **Strobe:** alternância rápida de estados visuais.  
  **Caso de uso:** Criar um efeito rítmico de flashes, com moderação para evitar desconforto e riscos de fotossensibilidade.
- **Flicker:** variação intermitente de luminosidade.  
  **Caso de uso:** Simular uma lâmpada instável ou uma gravação antiga, evitando oscilações intensas.
- **Edge Detection:** identificação e destaque de contornos.  
  **Caso de uso:** Gerar contornos para efeitos gráficos ou inspeção de formas.
- **Emboss:** simulação de relevo.  
  **Caso de uso:** Criar uma aparência de superfície gravada ou em relevo.
- **Oil Paint:** estilização semelhante à pintura.  
  **Caso de uso:** Transformar uma cena em uma composição semelhante a pintura a óleo.
- **Cartoon Effect:** estilização semelhante a desenhos.  
  **Caso de uso:** Criar um visual ilustrado para conteúdo estilizado.
- **Sketch Effect:** simulação de desenhos feitos à mão.  
  **Caso de uso:** Simular um desenho a lápis ou esboço em uma imagem.
- **Halftone:** simulação de impressão por pontos.  
  **Caso de uso:** Reproduzir a estética de quadrinhos ou impressão antiga.
- **Old Film:** simulação de películas antigas.  
  **Caso de uso:** Recriar a aparência de uma gravação histórica.
- **Film Scratches:** simulação de riscos em película.  
  **Caso de uso:** Acrescentar marcas visuais de desgaste a uma estética de película antiga.
- **Water Ripple:** simulação de ondulações aquáticas.  
  **Caso de uso:** Simular reflexos ou movimentos de uma superfície aquática.
- **Heat Distortion:** simulação de distorções provocadas por calor.  
  **Caso de uso:** Representar ar quente acima de uma estrada ou fonte de calor.
- **Screen Reflection:** simulação de reflexos em superfícies.  
  **Caso de uso:** Integrar uma tela virtual ao ambiente adicionando reflexos coerentes.
- **Artificial Relighting:** alteração simulada da iluminação da cena.  
  **Caso de uso:** Ajustar a direção ou aparência da luz para integrar objetos ou melhorar a cena.

# **14. Composição visual — Compositing**

- **Layer Compositing:** combinação de elementos por camadas.  
  **Implementado no ClipForge.** Vídeo, títulos e legendas compostos em camadas na sequência.  
  **Caso de uso:** Combinar vídeo, títulos, máscaras e efeitos em uma imagem final.
- **Node Compositing:** combinação de elementos por nós conectados.  
  **Caso de uso:** Construir efeitos complexos com fluxos de processamento explícitos e ramificações.
- **Blend Modes:** modos matemáticos de combinação entre pixels.  
  **Caso de uso:** Integrar texturas, luzes, sombras e cores de uma camada à outra de forma controlada.
  - Normal.  
    **Caso de uso:** Sobrepor um elemento usando sua transparência e suas cores originais.
  - Multiply.  
    **Caso de uso:** Integrar sombras ou texturas escuras sem sobrepor um fundo branco.
  - Screen.  
    **Caso de uso:** Sobrepor luzes ou partículas brilhantes sobre um fundo escuro.
  - Overlay.  
    **Caso de uso:** Combinar texturas e aumentar o contraste da imagem subjacente.
  - Soft Light.  
    **Caso de uso:** Adicionar textura ou contraste de maneira suave.
  - Hard Light.  
    **Caso de uso:** Aplicar contraste forte e iluminação dramática em uma composição.
  - Add.  
    **Caso de uso:** Somar sinais de luz para criar brilhos intensos e efeitos luminosos.
  - Subtract.  
    **Caso de uso:** Subtrair valores de uma camada para criar efeitos gráficos ou diferenças tonais.
  - Difference.  
    **Caso de uso:** Comparar o alinhamento de imagens ou criar efeitos de inversão cromática.
  - Darken.  
    **Caso de uso:** Preservar as regiões mais escuras entre duas imagens.
  - Lighten.  
    **Caso de uso:** Preservar as regiões mais claras entre duas imagens.
  - Color Dodge.  
    **Caso de uso:** Intensificar áreas iluminadas e criar reflexos fortes.
  - Color Burn.  
    **Caso de uso:** Escurecer e intensificar regiões coloridas para obter contraste dramático.
  - Exclusion.  
    **Caso de uso:** Criar uma comparação ou inversão de contraste mais suave que Difference.
  - Hue.  
    **Caso de uso:** Alterar a tonalidade de um objeto preservando sua luminosidade e saturação de base.
  - Saturation.  
    **Caso de uso:** Transferir a intensidade cromática de uma camada sem trocar sua tonalidade de base.
  - Color.  
    **Caso de uso:** Colorir uma imagem preservando sua estrutura de luminosidade.
  - Luminosity.  
    **Caso de uso:** Transferir luminosidade mantendo as características cromáticas da imagem inferior.
- **Alpha Channel:** armazenamento e manipulação de transparência.  
  **Caso de uso:** Exportar ou combinar elementos com fundos transparentes.
- **Premultiplied Alpha:** interpretação de imagens com transparência pré-multiplicada.  
  **Caso de uso:** Compor imagens cujo RGB já incorpora o alfa, evitando franjas nas bordas com interpretação correta.
- **Straight Alpha:** interpretação de transparência independente dos canais RGB.  
  **Caso de uso:** Compor imagens com cor independente do alfa, evitando halos por interpretação incorreta.
- **Pre-composition:** agrupamento de elementos em uma composição intermediária.  
  **Caso de uso:** Reutilizar uma composição animada ou simplificar a organização de um efeito complexo.
- **Merge:** combinação de múltiplas fontes visuais.  
  **Caso de uso:** Combinar um elemento de primeiro plano com seu cenário de fundo.
- **Clean Plate:** utilização de uma imagem limpa do cenário.  
  **Caso de uso:** Obter uma referência do cenário sem objetos para reconstruir partes ocultas.
- **Object Removal:** remoção de objetos indesejados.  
  **Caso de uso:** Eliminar um objeto que distrai o espectador sem precisar regravar a cena.
- **Content-Aware Fill:** preenchimento de regiões removidas com conteúdo estimado.  
  **Caso de uso:** Preencher o espaço deixado pela remoção de um objeto com uma reconstrução coerente.
- **Inpainting:** reconstrução de regiões ausentes.  
  **Caso de uso:** Reconstruir trechos danificados ou ausentes de uma imagem.
- **Screen Replacement:** substituição do conteúdo de telas.  
  **Caso de uso:** Inserir uma interface, apresentação ou aplicativo em uma tela filmada.
- **Sky Replacement:** substituição do céu.  
  **Caso de uso:** Trocar um céu sem modificar o restante da paisagem.
- **Set Extension:** expansão virtual do cenário.  
  **Caso de uso:** Ampliar um cenário real além dos limites da locação ou da filmagem.
- **Matte Painting:** integração de cenários digitais.  
  **Caso de uso:** Criar ambientes que seriam caros ou inviáveis de filmar fisicamente.
- **Reflection Compositing:** composição de reflexos.  
  **Caso de uso:** Fazer objetos digitais parecerem refletidos em superfícies reais.
- **Shadow Compositing:** integração de sombras.  
  **Caso de uso:** Integrar objetos virtuais ao chão ou ao ambiente com sombras coerentes.
- **Light Wrap:** simulação da interação da iluminação do fundo com as bordas do objeto.  
  **Caso de uso:** Suavizar as bordas de um personagem recortado para que a luz pareça vir do novo fundo.
- **Depth Compositing:** composição baseada em informações de profundidade.  
  **Caso de uso:** Determinar quais elementos ficam à frente ou atrás com base em distância.
- **Multi-pass Compositing:** combinação de diferentes passes de renderização.  
  **Caso de uso:** Ajustar sombras, reflexos e iluminação separadamente após renderizar uma cena 3D.

# **15. Textos e tipografia**

- **Text Layer:** criação de camadas de texto.  
  **Implementado no ClipForge.** Títulos gráficos têm faixa própria na sequência.  
  **Caso de uso:** Inserir títulos, informações explicativas e chamadas editáveis.
- **Font Selection:** seleção de fontes.  
  **Implementado no ClipForge.** Seleção de famílias de fontes locais em Estilizar título e legendas.  
  **Caso de uso:** Selecionar uma tipografia coerente com a marca e a legibilidade.
- **Font Weight:** controle do peso tipográfico.  
  **Implementado no ClipForge.** Peso normal ou negrito em títulos e legendas.  
  **Caso de uso:** Diferenciar informações principais e secundárias pela espessura dos caracteres.
- **Font Size:** controle do tamanho.  
  **Implementado no ClipForge.** Tamanho de fonte configurável.  
  **Caso de uso:** Criar hierarquia e manter textos legíveis no tamanho de tela de destino.
- **Kerning:** ajuste do espaçamento entre pares de caracteres.  
  **Caso de uso:** Corrigir espaços visualmente irregulares entre letras específicas de um título.
- **Tracking:** ajuste geral do espaçamento entre caracteres.  
  **Caso de uso:** Ajustar a densidade de letras de uma palavra ou frase inteira.
- **Leading:** ajuste do espaçamento entre linhas.  
  **Caso de uso:** Evitar que linhas de um texto fiquem apertadas ou excessivamente afastadas.
- **Baseline Shift:** deslocamento vertical dos caracteres.  
  **Caso de uso:** Posicionar sobrescritos, subscritos ou caracteres em alturas específicas.
- **Text Alignment:** alinhamento do texto.  
  **Implementado no ClipForge.** Alinhamento à esquerda, ao centro ou à direita para títulos.  
  **Caso de uso:** Organizar textos em relação aos demais elementos do quadro.
- **Text Justification:** justificação do texto.  
  **Caso de uso:** Criar blocos de texto com margens alinhadas quando apropriado.
- **Text Wrapping:** quebra automática de linhas.  
  **Caso de uso:** Fazer uma frase se adaptar automaticamente à largura disponível.
- **Stroke:** contorno dos caracteres.  
  **Implementado no ClipForge.** Contorno configurável em títulos.  
  **Caso de uso:** Separar letras do fundo para facilitar a leitura sobre imagens complexas.
- **Text Fill:** preenchimento dos caracteres.  
  **Caso de uso:** Definir a cor principal das letras de acordo com a identidade visual.
- **Text Gradient:** aplicação de degradês.  
  **Caso de uso:** Criar uma aparência metálica, luminosa ou colorida em títulos.
- **Text Shadow:** aplicação de sombras.  
  **Implementado no ClipForge.** Sombra configurável em títulos.  
  **Caso de uso:** Melhorar a legibilidade e a separação visual de letras sobre a filmagem.
- **Text Background:** adição de fundo ao texto.  
  **Caso de uso:** Manter textos legíveis mesmo sobre fundos com muito movimento.
- **Text Box:** delimitação de áreas de texto.  
  **Caso de uso:** Limitar um texto a uma região reservada do layout.
- **Auto-resizing Text Box:** dimensionamento automático da caixa de texto.  
  **Caso de uso:** Adaptar automaticamente a área de um título ao comprimento de cada frase.
- **Rich Text:** aplicação de estilos diferentes em uma mesma camada.  
  **Caso de uso:** Destacar palavras usando cor, peso ou tamanho diferente na mesma camada.
- **Text on Path:** posicionamento de texto ao longo de uma trajetória.  
  **Caso de uso:** Posicionar textos ao redor de um círculo ou seguindo um objeto curvo.
- **Text Warp:** deformação do texto.  
  **Caso de uso:** Criar títulos estilizados que acompanham uma superfície deformada.
- **3D Text:** criação de texto tridimensional.  
  **Caso de uso:** Produzir títulos com volume para aberturas ou apresentações.
- **Text Extrusion:** adição de profundidade ao texto.  
  **Caso de uso:** Dar espessura visual a letras para integrar iluminação e perspectiva.
- **Kinetic Typography:** animação tipográfica.  
  **Caso de uso:** Transformar falas ou frases em elementos animados que reforçam o ritmo.
- **Typewriter Effect:** revelação progressiva de caracteres.  
  **Caso de uso:** Simular a digitação de mensagens, códigos ou textos narrativos.
- **Character Animation:** animação individual de caracteres.  
  **Caso de uso:** Revelar ou movimentar letras individualmente em títulos animados.
- **Word Animation:** animação individual de palavras.  
  **Caso de uso:** Enfatizar palavras conforme a narração ou o ritmo da edição.
- **Line Animation:** animação individual de linhas.  
  **Caso de uso:** Apresentar frases em etapas para facilitar a leitura.
- **Text Reveal:** revelação animada do texto.  
  **Caso de uso:** Introduzir um título por máscara, deslocamento ou outra revelação progressiva.
- **Text Counter:** animação de valores numéricos.  
  **Caso de uso:** Animar estatísticas, valores, placares ou indicadores.
- **Rolling Credits:** animação de créditos.  
  **Caso de uso:** Apresentar nomes e créditos de uma produção de maneira organizada.
- **Lower Thirds:** identificação visual de pessoas ou informações na parte inferior da tela.  
  **Caso de uso:** Identificar entrevistados, cargos, locais ou outras informações sem interromper a imagem.
- **Title Templates:** modelos reutilizáveis de títulos.  
  **Implementado no ClipForge.** Presets de título na área segura no acabamento da sequência.  
  **Caso de uso:** Manter títulos consistentes em vários episódios ou peças de uma campanha.

# **16. Legendas e transcrição**

- **Speech-to-Text:** conversão de fala em texto.  
  **Implementado no ClipForge.** Transcrição local com faster-whisper e histórico de revisões.  
  **Caso de uso:** Gerar texto pesquisável de podcasts, entrevistas e narrações.
- **Automatic Captions:** geração automática de legendas.  
  **Implementado no ClipForge.** Cues gerados a partir da transcrição, editáveis no corte ou na sequência.  
  **Caso de uso:** Criar legendas acessíveis sem transcrever manualmente cada fala.
- **Sentence-level Timing:** sincronização por sentenças.  
  **Caso de uso:** Exibir frases completas no momento em que são pronunciadas.
- **Word-level Timing:** sincronização individual de palavras.  
  **Implementado no ClipForge.** Tempos por palavra registrados na revisão da transcrição.  
  **Caso de uso:** Destacar cada palavra falada ou editar cortes com precisão temporal.
- **Character-level Timing:** sincronização individual de caracteres.  
  **Caso de uso:** Sincronizar animações de letras ou sistemas de escrita que exigem granularidade por caractere.
- **Speaker Diarization:** separação da transcrição por falante.  
  **Caso de uso:** Separar falas de participantes de uma entrevista sem exigir seus nomes.
- **Speaker Identification:** associação de falas a identidades conhecidas.  
  **Caso de uso:** Associar falas a participantes previamente conhecidos, quando houver base confiável para isso.
- **Language Detection:** identificação automática do idioma.  
  **Caso de uso:** Selecionar o modelo de transcrição e a configuração de legendas adequados ao idioma.
- **Subtitle Translation:** tradução de legendas.  
  **Caso de uso:** Tornar um vídeo compreensível para espectadores de outros idiomas.
- **Bilingual Captions:** exibição simultânea de legendas em dois idiomas.  
  **Caso de uso:** Atender simultaneamente públicos de duas línguas ou criar conteúdo educacional.
- **Forced Alignment:** alinhamento temporal entre uma transcrição existente e o áudio.  
  **Caso de uso:** Corrigir os timestamps de um roteiro já existente usando a gravação real.
- **Word Highlighting:** destaque da palavra pronunciada.  
  **Implementado no ClipForge.** O estilo de legenda pode usar os tempos das palavras vinculadas ao cue.  
  **Caso de uso:** Orientar o olhar do espectador durante a leitura de legendas rápidas.
- **Karaoke Captions:** preenchimento ou destaque progressivo conforme a fala.  
  **Implementado no ClipForge.** Preset karaoke no editor de corte.  
  **Caso de uso:** Mostrar o progresso de uma letra de música ou frase acompanhando a fala.
- **Dynamic Captions:** legendas com animações sincronizadas.  
  **Caso de uso:** Reforçar ritmo e ênfase em vídeos curtos usando legendas animadas.
- **Word Pop:** ampliação momentânea de palavras.  
  **Caso de uso:** Dar destaque momentâneo a uma palavra impactante ou importante.
- **Keyword Highlighting:** destaque seletivo de palavras importantes.  
  **Caso de uso:** Facilitar a identificação de informações-chave durante uma explicação.
- **Keyword Coloring:** aplicação de cores específicas a palavras-chave.  
  **Caso de uso:** Diferenciar termos importantes ou categorias por cores específicas.
- **Emoji Insertion:** inserção de emojis associados ao conteúdo.  
  **Caso de uso:** Reforçar um significado ou tom de forma visual quando isso beneficia a comunicação.
- **Caption Segmentation:** divisão do texto em blocos legíveis.  
  **Caso de uso:** Evitar blocos de texto longos demais para o tempo disponível de leitura.
- **Automatic Line Breaking:** quebra automática de linhas.  
  **Cobertura parcial no ClipForge.** A revisão de legibilidade propõe quebras editáveis no cue selecionado e mostra uma comparação visual, preservando texto e sincronização.  
  **Caso de uso:** Distribuir frases em linhas legíveis sem separar unidades de sentido desnecessariamente.
- **Punctuation Restoration:** restauração automática da pontuação.  
  **Caso de uso:** Transformar uma transcrição bruta em texto mais compreensível.
- **Profanity Filtering:** filtragem ou censura de palavras.  
  **Caso de uso:** Adequar a versão publicada a regras editoriais ou de audiência, mantendo a coerência com o áudio.
- **Caption Positioning:** controle da posição das legendas.  
  **Implementado no ClipForge.** Posicionamento no acabamento de legenda e ajustes de âncora por cue na revisão de legibilidade.  
  **Caso de uso:** Colocar legendas em uma região legível que não cubra conteúdo importante.
- **Collision Avoidance:** reposicionamento para evitar sobreposição com elementos visuais.  
  **Cobertura parcial no ClipForge.** A análise sugere reposicionamento de legendas em caso de conflito com títulos ou com a área reservada aos controles do Reels. O editor revisa a sugestão antes de aplicar.  
  **Caso de uso:** Evitar que legendas escondam rostos, gráficos ou outros textos relevantes.
- **Caption Styling:** personalização da aparência das legendas.  
  **Implementado no ClipForge.** Estilo de legenda editável no corte e no acabamento da sequência.  
  **Caso de uso:** Alinhar tipografia, contorno e cores à identidade visual do vídeo.
- **Caption Presets:** reutilização de estilos.  
  **Implementado no ClipForge.** Presets de estilo disponíveis no editor de corte.  
  **Caso de uso:** Reutilizar uma aparência consistente de legendas em diversos projetos.
- **Closed Captions:** legendas que podem ser ativadas ou desativadas pelo espectador.  
  **Caso de uso:** Permitir que o público escolha se deseja visualizar as legendas.
- **Open Captions:** legendas incorporadas à imagem.  
  **Caso de uso:** Garantir que o texto permaneça visível mesmo em plataformas sem suporte a legendas selecionáveis.
- **Subtitle Import:** importação de arquivos de legenda.  
  **Caso de uso:** Reaproveitar transcrições ou traduções produzidas em outros sistemas.
- **Subtitle Export:** exportação em formatos como SRT, VTT, ASS e TTML.  
  **Caso de uso:** Entregar legendas editáveis e compatíveis com diferentes plataformas.
- **Subtitle Burn-in:** renderização permanente das legendas no vídeo.  
  **Implementado no ClipForge.** Cues da revisão são gravados na imagem do MP4.  
  **Caso de uso:** Incorporar legendas estilizadas permanentemente à imagem final.
- **Transcript Search:** pesquisa por palavras na transcrição.  
  **Caso de uso:** Encontrar uma frase ou assunto sem assistir a todo o material.
- **Transcript-based Navigation:** navegação pelo vídeo selecionando palavras da transcrição.  
  **Implementado no ClipForge.** Selecione um trecho transcrito para posicionar a reprodução no editor de corte.  
  **Caso de uso:** Ir diretamente ao momento de uma fala clicando na transcrição.
- **Caption Synchronization:** correção de diferenças temporais entre fala e legenda.&#x20;  
  **Implementado no ClipForge.** Os tempos da transcrição e os ajustes de borda dos cues alimentam a prévia e o render.  
  **Caso de uso:** Corrigir legendas que aparecem antes ou depois da fala correspondente.

  [image](https://www.google.com/s2/favicons?domain=https://www.adobe.com\&sz=32)

  Adobe+2



# **17. Edição e manipulação de áudio**

- **Volume Control:** controle do volume.  
  **Implementado no ClipForge.** Controle de volume no corte e de ganho na sequência.  
  **Caso de uso:** Equilibrar fala, música e efeitos para que sejam ouvidos adequadamente.
- **Clip Gain:** ajuste do ganho individual de um clipe.  
  **Implementado no ClipForge.** Ganho estático ou animado no acabamento do trecho.  
  **Caso de uso:** Corrigir uma gravação individual que está mais alta ou baixa que as demais.
- **Track Gain:** ajuste do ganho de uma trilha.  
  **Implementado no ClipForge.** Ganho por faixa em Tratar a voz e mixar faixa de áudio.  
  **Caso de uso:** Ajustar de uma vez o nível de uma trilha inteira, como a música.
- **Audio Mixer:** controle centralizado de múltiplas fontes sonoras.  
  **Cobertura parcial no ClipForge.** Mixagem da sequência com ganho, balanço e silêncio por faixa.  
  **Caso de uso:** Equilibrar todas as fontes sonoras e conferir seus níveis em um único local.
- **Pan:** posicionamento do áudio entre os canais esquerdo e direito.  
  **Implementado no ClipForge.** Balanço estéreo por trecho ou faixa na sequência.  
  **Caso de uso:** Criar localização sonora, como um veículo passando da esquerda para a direita.
- **Stereo Balance:** ajuste do equilíbrio estéreo.  
  **Implementado no ClipForge.** Balanceamento independente da contribuição esquerda e direita.  
  **Caso de uso:** Corrigir uma gravação cuja reprodução está mais forte em um lado.
- **Mono Conversion:** conversão para áudio mono.  
  **Caso de uso:** Centralizar uma fala ou preparar uma faixa compatível com saída mono.
- **Stereo Conversion:** configuração ou conversão para estéreo.  
  **Caso de uso:** Preparar uma faixa de dois canais para o formato de entrega, sem presumir ganho de espacialidade.
- **Channel Mapping:** associação de canais de entrada e saída.  
  **Caso de uso:** Direcionar microfones ou canais específicos para as saídas corretas.
- **Audio Fade In:** aumento gradual do volume.  
  **Implementado no ClipForge.** Fade de entrada em quadros por trecho de áudio.  
  **Caso de uso:** Introduzir música ou ambiência suavemente.
- **Audio Fade Out:** redução gradual do volume.  
  **Implementado no ClipForge.** Fade de saída em quadros por trecho de áudio.  
  **Caso de uso:** Encerrar música ou efeitos sem interrupção abrupta.
- **Audio Crossfade:** transição gradual entre dois áudios.  
  **Caso de uso:** Unir trechos sonoros evitando estalos e mudanças perceptíveis.
- **Audio Keyframes:** alterações automatizadas de parâmetros sonoros.  
  **Implementado no ClipForge.** Tratar a voz e automatizar áudio do trecho permite quadros-chave de ganho e balanço.  
  **Caso de uso:** Reduzir ou aumentar volume e efeitos em pontos específicos da montagem.
- **Audio Automation:** registro e reprodução de alterações de parâmetros ao longo do tempo.  
  **Cobertura parcial no ClipForge.** A automação da sequência cobre ganho e balanço.  
  **Caso de uso:** Registrar ajustes de mixagem que devem variar ao longo da cena.
- **Normalize Audio:** ajuste de níveis para determinado valor de referência.  
  **Caso de uso:** Colocar gravações em níveis de referência mais consistentes.
- **Peak Normalization:** normalização baseada nos picos.  
  **Caso de uso:** Ajustar o pico máximo de um clipe sem necessariamente uniformizar o volume percebido.
- **Loudness Normalization:** normalização baseada na intensidade sonora percebida.  
  **Implementado no ClipForge.** Ajuste de ganho ou normalização do MP4 da sequência pelo loudness integrado e pelo teto de pico verdadeiro. A escuta A/B compara os níveis, e a saída ajustada mantém o vídeo codificado do MP4 de origem.  
  **Caso de uso:** Aproximar o volume percebido de diferentes vídeos ou falas.
- **Automatic Gain Control:** controle automático de ganho.  
  **Caso de uso:** Compensar mudanças de intensidade na voz durante uma gravação.
- **Audio Synchronization:** sincronização entre arquivos de áudio e vídeo.  
  **Caso de uso:** Alinhar o áudio capturado por um microfone externo com a câmera.
- **Waveform Synchronization:** sincronização por comparação das ondas sonoras.  
  **Caso de uso:** Sincronizar gravações simultâneas que compartilham sons identificáveis.
- **Timecode Synchronization:** sincronização por códigos temporais.  
  **Caso de uso:** Alinhar múltiplos equipamentos usando códigos temporais compatíveis.
- **Voice-over Recording:** gravação de narração diretamente na timeline.  
  **Caso de uso:** Gravar uma narração enquanto se observa a montagem.
- **Audio Extraction:** extração da trilha sonora de um vídeo.  
  **Implementado no ClipForge.** Prévia em WAV da mixagem, de uma faixa ou de um item.  
  **Caso de uso:** Obter a fala ou trilha de um vídeo para transcrição ou tratamento separado.
- **Audio Replacement:** substituição do áudio original.  
  **Caso de uso:** Trocar um áudio de baixa qualidade por uma gravação melhor.
- **Audio Looping:** repetição contínua de áudio.  
  **Caso de uso:** Prolongar uma trilha ambiente ou musical de modo contínuo.
- **Audio Time Stretch:** alteração da duração do áudio.  
  **Caso de uso:** Ajustar uma narração ou efeito à duração disponível.
- **Pitch Shift:** alteração da tonalidade sonora.  
  **Caso de uso:** Alterar a altura musical ou estilizar a voz sem necessariamente mudar a duração.
- **Formant Shift:** alteração das características de ressonância da voz.  
  **Caso de uso:** Modificar a ressonância percebida da voz para estilização vocal.
- **Phase Inversion:** inversão da polaridade do sinal.  
  **Caso de uso:** Corrigir cancelamento por polaridade invertida entre sinais compatíveis.
- **Channel Separation:** separação dos canais de áudio.  
  **Caso de uso:** Tratar separadamente microfones gravados nos canais esquerdo e direito.
- **Audio Bussing:** agrupamento de sinais em barramentos.  
  **Caso de uso:** Controlar grupos de trilhas, como diálogos e música, com processamento comum.
- **Submix:** mixagem intermediária de um conjunto de trilhas.  
  **Caso de uso:** Equilibrar um grupo de microfones antes de combiná-lo à mixagem final.
- **Send/Return:** encaminhamento de sinais para processamento compartilhado.  
  **Caso de uso:** Compartilhar um efeito de reverberação entre vários canais sem duplicar o processamento.
- **Sidechain:** utilização de um sinal para controlar o processamento de outro.  
  **Caso de uso:** Fazer a música baixar automaticamente quando a voz ativa um compressor.

# **18. Processamento e tratamento de áudio**

- **Equalizer (EQ):** ajuste de faixas de frequência.  
  **Cobertura parcial no ClipForge.** No tratamento de voz da Edição, corpo e clareza mexem em faixas fixas, com um controle de força cada. Não há escolha de frequência, ganho ou largura.  
  **Caso de uso:** Melhorar a clareza da voz ou reduzir frequências desagradáveis.
- **Parametric EQ:** equalização com frequência, ganho e largura de banda ajustáveis.  
  **Caso de uso:** Remover uma ressonância específica do microfone com precisão.
- **Graphic EQ:** equalização por bandas predefinidas.  
  **Caso de uso:** Ajustar rapidamente graves, médios e agudos por bandas fixas.
- **High-pass Filter:** remoção de frequências abaixo de determinado limite.  
  **Cobertura parcial no ClipForge.** Corte de graves do tratamento de voz: 24 dB por oitava, de 60 a 150 Hz, só na voz da sequência.  
  **Caso de uso:** Remover ruídos graves de manuseio de microfone ou vibrações.
- **Low-pass Filter:** remoção de frequências acima de determinado limite.  
  **Caso de uso:** Atenuar chiados agudos ou simular uma fonte abafada.
- **Band-pass Filter:** preservação de uma faixa específica.  
  **Caso de uso:** Simular som de telefone ou isolar uma região sonora útil.
- **Notch Filter:** remoção de uma faixa estreita de frequência.  
  **Caso de uso:** Eliminar um zumbido localizado em frequência específica.
- **Compressor:** redução da diferença entre sons fortes e fracos.  
  **Cobertura parcial no ClipForge.** No tratamento de voz, razão de até 5:1 com um controle de força. Limiar, ataque e soltura são fixos.  
  **Caso de uso:** Tornar a fala mais uniforme entre momentos baixos e fortes.
- **Multiband Compressor:** compressão independente por faixa de frequência.  
  **Caso de uso:** Controlar graves excessivos ou agudos agressivos sem comprimir todo o espectro igualmente.
- **Limiter:** limitação dos picos do sinal.  
  **Caso de uso:** Evitar picos acima do limite definido para a saída.
- **Expander:** ampliação da faixa dinâmica.  
  **Caso de uso:** Aumentar a separação entre fala e ruído de baixo nível.
- **Noise Gate:** atenuação de sinais abaixo de determinado limite.  
  **Caso de uso:** Atenuar o ruído ambiente entre falas sem eliminar palavras importantes.
- **De-esser:** redução de sibilância.  
  **Implementado no ClipForge.** Controle do «s» do tratamento de voz, por trecho ou por faixa, com um controle de força.  
  **Caso de uso:** Reduzir sons de S e outras sibilâncias que incomodam o ouvinte.
- **De-noise:** redução de ruído de fundo.  
  **Cobertura parcial no ClipForge.** O tratamento de voz reduz até 18 dB do ruído contínuo, medido na gravação, e sai na prévia e no MP4. Ruído que varia e outras vozes saem pouco. Prévia e QC → Redução de ruído (A/B) continua uma experiência à parte, só em WAV.  
  **Caso de uso:** Diminuir ventiladores, ar-condicionado ou ruído constante de gravação.
- **De-hum:** remoção de zumbidos.  
  **Caso de uso:** Remover zumbidos elétricos e seus harmônicos.
- **De-click:** remoção de estalos.  
  **Caso de uso:** Eliminar pequenos cliques digitais ou estalos pontuais.
- **De-crackle:** remoção de crepitações.  
  **Caso de uso:** Limpar crepitações de gravações antigas ou danificadas.
- **De-clip:** reconstrução de sinais com saturação.  
  **Caso de uso:** Recuperar parcialmente uma fala distorcida por gravação acima do limite.
- **De-reverb:** redução da reverberação.  
  **Caso de uso:** Reduzir o eco de salas para deixar a voz mais direta.
- **Wind Noise Removal:** redução de ruídos provocados pelo vento.  
  **Cobertura parcial no ClipForge.** Corte de graves e redução de ruído do tratamento de voz. Rajadas que caem dentro da faixa da voz continuam.  
  **Caso de uso:** Melhorar gravações externas afetadas por rajadas de vento.
- **Breath Reduction:** redução dos sons de respiração.  
  **Caso de uso:** Suavizar respirações excessivamente altas em uma narração.
- **Plosive Removal:** redução de impactos sonoros provocados por consoantes.  
  **Caso de uso:** Reduzir impactos de ar em sons como P e B capturados pelo microfone.
- **Voice Isolation:** isolamento da voz.  
  **Caso de uso:** Destacar a fala em gravações com música ou outros sons concorrentes.
- **Dialogue Enhancement:** melhoria da inteligibilidade das falas.  
  **Cobertura parcial no ClipForge.** Tratamento de voz da Edição, com escuta de antes e depois no mesmo volume. Não separa a voz de outros sons.  
  **Caso de uso:** Tornar diálogos mais compreensíveis em gravações difíceis.
- **Spectral Repair:** correção de regiões específicas do espectro sonoro.  
  **Caso de uso:** Remover um ruído localizado no tempo e na frequência sem afetar toda a faixa.
- **Audio Restoration:** recuperação de gravações degradadas.  
  **Cobertura parcial no ClipForge.** Tratamento de voz (graves, ruído contínuo, tom, «s» e compressão) e escuta A/B de redução de ruído estacionário. Não há de-clip, de-click, de-hum nem redução de eco.  
  **Caso de uso:** Recuperar entrevistas, registros históricos ou áudios com vários defeitos.
- **Dereverberation:** redução da ambiência acústica capturada.  
  **Caso de uso:** Reduzir o som refletido de salas grandes ou ambientes pouco tratados.
- **Automatic Audio Ducking:** redução da música durante as falas.  
  **Implementado no ClipForge.** O fluxo de Anúncios verticais pode abaixar a trilha durante a fala.  
  **Caso de uso:** Manter a música audível sem encobrir o diálogo.
- **Dialogue Leveling:** uniformização do volume das falas.  
  **Caso de uso:** Compensar diferenças de volume entre participantes de um podcast.
- **Source Separation:** separação de fontes sonoras presentes em uma mesma gravação.  
  **Caso de uso:** Obter componentes separados, como voz, música e bateria, para tratamento independente.
- **Vocal Removal:** remoção ou atenuação de vocais.  
  **Caso de uso:** Criar uma versão instrumental estimada ou reduzir a voz de uma música.
- **Instrument Isolation:** isolamento de instrumentos.  
  **Caso de uso:** Isolar um instrumento para análise, edição ou remix autorizado.
- **Reverb:** simulação de reverberação.  
  **Caso de uso:** Simular um espaço acústico e integrar sons gravados separadamente.
- **Delay:** repetição temporal do áudio.  
  **Caso de uso:** Criar repetições rítmicas ou sensação de profundidade.
- **Echo:** geração de ecos.  
  **Caso de uso:** Simular reflexões sonoras distintas, como uma voz em uma caverna.
- **Chorus:** simulação de múltiplas fontes sonoras.  
  **Caso de uso:** Dar sensação de múltiplas vozes ou maior espessura a um instrumento.
- **Flanger:** combinação modulada de sinais com atraso.  
  **Caso de uso:** Criar um efeito metálico e ondulante em sons ou transições.
- **Phaser:** alteração modulada das relações de fase.  
  **Caso de uso:** Produzir movimento espectral para efeitos estilizados.
- **Distortion:** distorção do sinal.  
  **Caso de uso:** Criar sons agressivos, saturados ou deliberadamente degradados.
- **Saturation:** simulação de saturação harmônica.  
  **Caso de uso:** Acrescentar calor ou presença harmônica a uma gravação.
- **Stereo Widening:** ampliação da sensação espacial estéreo.  
  **Caso de uso:** Ampliar a sensação de largura do campo estéreo, verificando compatibilidade mono.
- **Spatial Audio:** posicionamento de fontes em espaço sonoro.  
  **Caso de uso:** Posicionar sons de forma imersiva em relação ao espectador.
- **Surround Sound:** mixagem multicanal.  
  **Caso de uso:** Produzir uma mixagem destinada a cinema ou reprodução multicanal.
- **Voice Changer:** modificação das características de uma voz.&#x20;  
  **Caso de uso:** Criar vozes de personagens ou aplicar uma estilização vocal.

  [image](https://www.google.com/s2/favicons?domain=https://www.blackmagicdesign.com\&sz=32)

  Blackmagic Design+1



# **19. Análise e sincronização sonora**

- **Beat Detection:** identificação automática de batidas musicais.  
  **Caso de uso:** Localizar batidas para posicionar cortes ou mudanças visuais no ritmo da música.
- **BPM Detection:** identificação do andamento musical.  
  **Caso de uso:** Selecionar faixas com andamento adequado ou ajustar a montagem ao tempo musical.
- **Beat Markers:** geração de marcadores nas batidas.  
  **Caso de uso:** Marcar posições precisas na timeline para sincronizar movimentos e cortes.
- **Downbeat Detection:** identificação do início dos compassos.  
  **Caso de uso:** Sincronizar mudanças estruturais com o início dos compassos musicais.
- **Audio Onset Detection:** identificação do início de eventos sonoros.  
  **Caso de uso:** Identificar o instante em que um som começa para sincronizar uma ação visual.
- **Transient Detection:** identificação de mudanças rápidas de amplitude.  
  **Caso de uso:** Encontrar ataques de bateria, impactos ou outros sons curtos e definidos.
- **Audio Peak Detection:** identificação de picos sonoros.  
  **Caso de uso:** Localizar momentos de intensidade máxima para análise ou destaques.
- **Silence Detection:** identificação de regiões silenciosas.  
  **Implementado no ClipForge.** Percepção assistida identifica intervalos silenciosos por amostra na mixagem.  
  **Caso de uso:** Identificar pausas que podem ser encurtadas ou problemas de gravação.
- **Voice Activity Detection (VAD):** identificação de regiões contendo atividade vocal.  
  **Implementado no ClipForge.** Detecção de atividade de voz na etapa de transcrição.  
  **Caso de uso:** Delimitar intervalos de fala para transcrição, cortes ou redução de música.
- **Music Detection:** identificação de trechos contendo música.  
  **Caso de uso:** Separar trechos com trilha musical de regiões dominadas por fala ou ambiente.
- **Sound Event Detection:** identificação de eventos sonoros específicos.  
  **Caso de uso:** Localizar eventos como portas, impactos ou alarmes em uma gravação longa.
- **Laughter Detection:** identificação de risadas.  
  **Caso de uso:** Encontrar reações engraçadas e possíveis momentos de destaque em um podcast.
- **Applause Detection:** identificação de aplausos.  
  **Caso de uso:** Localizar reações do público ou pontos marcantes de uma apresentação.
- **Scream Detection:** identificação de gritos.  
  **Caso de uso:** Encontrar reações intensas em transmissões, jogos ou eventos.
- **Audio Classification:** classificação de diferentes tipos de sons.  
  **Caso de uso:** Distinguir tipos de áudio para orientar decisões de edição automatizadas.
- **Audio Fingerprinting:** identificação de gravações por características acústicas.  
  **Caso de uso:** Reconhecer uma gravação já conhecida ou localizar duplicatas acústicas.
- **Automatic Beat Sync:** sincronização de elementos visuais com batidas.  
  **Caso de uso:** Sincronizar cortes e transições com uma música sem alinhar cada evento manualmente.
- **Audio-reactive Animation:** animações controladas por propriedades do áudio.  
  **Caso de uso:** Fazer um gráfico pulsar de acordo com graves ou batidas.
- **Audio-driven Keyframes:** geração de keyframes a partir de sinais sonoros.  
  **Caso de uso:** Converter a amplitude do áudio em controle de escala, opacidade ou outros parâmetros.
- **Music Remix:** adaptação da duração de uma música preservando sua estrutura.  
  **Caso de uso:** Encurtar ou prolongar uma trilha musical mantendo uma estrutura musical coerente.
- **Music Loop Detection:** identificação de regiões adequadas para repetição.  
  **Caso de uso:** Encontrar pontos adequados para repetir uma música sem transição evidente.
- **Spectrum Analyzer:** visualização da distribuição de frequências.  
  **Caso de uso:** Identificar excesso de graves, agudos ou frequências problemáticas na mixagem.
- **Spectrogram:** representação temporal das frequências.  
  **Caso de uso:** Localizar ruídos específicos observando quando e em quais frequências aparecem.
- **Peak Meter:** monitoramento dos picos de áudio.  
  **Cobertura parcial no ClipForge.** QC informa o pico de amostra da mixagem em dBFS.  
  **Caso de uso:** Conferir se os sinais estão próximos do limite de amplitude.
- **LUFS Meter:** monitoramento da intensidade sonora percebida.  
  **Implementado no ClipForge.** QC de Anúncios verticais e revisão de áudio da sequência medem o LUFS integrado do MP4 de entrega.  
  **Caso de uso:** Verificar se a intensidade percebida atende ao padrão de publicação.
- **True Peak Meter:** estimativa dos picos reais do sinal reconstruído.  
  **Implementado no ClipForge.** QC de Anúncios verticais e revisão de áudio da sequência medem o pico verdadeiro do MP4 de entrega.  
  **Caso de uso:** Identificar picos entre amostras que podem causar distorção após codificação.
- **Phase Meter:** análise das relações de fase entre canais.  
  **Caso de uso:** Detectar possíveis cancelamentos ou incompatibilidade entre os canais estéreo.
- **Clipping Detection:** identificação de saturação sonora.  
  **Implementado no ClipForge.** QC marca clipping a partir do pico de amostra da mixagem float.  
  **Caso de uso:** Encontrar regiões distorcidas porque o áudio ultrapassou o limite de sinal.
- **Dynamic Range Analysis:** análise da faixa dinâmica.  
  **Caso de uso:** Avaliar se a gravação alterna entre níveis confortáveis ou excessivamente variáveis.
- **Audio/Video Drift Detection:** identificação de perda progressiva de sincronização.  
  **Cobertura parcial no ClipForge.** QC confere o mapeamento temporal da fonte e a diferença de início e duração dos streams.  
  **Caso de uso:** Detectar quando áudio e vídeo começam sincronizados, mas se afastam progressivamente.

# **20. Design gráfico e elementos visuais**

- **Shape Layers:** criação de formas vetoriais.  
  **Cobertura parcial no ClipForge.** O Carrossel em vídeo oferece camadas de formas retangulares.  
  **Caso de uso:** Criar gráficos escaláveis para títulos, interfaces e elementos de marca.
- **Rectangle Tool:** criação de retângulos.  
  **Implementado no ClipForge.** Adicione e ajuste uma forma retangular no Carrossel em vídeo.  
  **Caso de uso:** Construir fundos, cartões informativos e caixas de texto.
- **Ellipse Tool:** criação de círculos e elipses.  
  **Caso de uso:** Criar indicadores circulares, marcadores ou elementos decorativos.
- **Polygon Tool:** criação de polígonos.  
  **Caso de uso:** Produzir formas geométricas para identidades visuais e animações.
- **Pen Tool:** criação de formas e trajetórias personalizadas.  
  **Caso de uso:** Desenhar contornos personalizados, ícones ou linhas de movimento.
- **Path Editing:** manipulação de trajetórias vetoriais.  
  **Caso de uso:** Refinar curvas e pontos de uma forma depois de criá-la.
- **Fill:** preenchimento de formas.  
  **Caso de uso:** Definir a aparência interna de um elemento gráfico.
- **Stroke:** contorno de formas.  
  **Caso de uso:** Destacar o limite de uma forma ou construir elementos vazados.
- **Gradient Fill:** preenchimento por degradê.  
  **Caso de uso:** Criar transições suaves de cor em cartões ou fundos.
- **Corner Radius:** arredondamento de cantos.  
  **Caso de uso:** Suavizar a aparência de cartões e caixas de informação.
- **Boolean Operations:** união, interseção e subtração entre formas.  
  **Caso de uso:** Combinar formas simples para construir símbolos mais complexos.
- **Trim Paths:** revelação progressiva de trajetórias.  
  **Caso de uso:** Animar o desenho de linhas, círculos ou logotipos.
- **Path Repeater:** repetição automática de formas.  
  **Caso de uso:** Gerar padrões ou sequências de elementos sem duplicação manual.
- **Icons:** inserção de ícones.  
  **Caso de uso:** Comunicar conceitos rapidamente por símbolos reconhecíveis.
- **Stickers:** inserção de adesivos gráficos.  
  **Caso de uso:** Adicionar reações ou elementos informais que reforcem a mensagem.
- **Overlays:** sobreposição de elementos gráficos.  
  **Caso de uso:** Acrescentar interfaces, texturas ou elementos informativos sobre o vídeo.
- **Callouts:** inserção de destaques informativos.  
  **Caso de uso:** Apontar informações importantes em tutoriais e demonstrações.
- **Arrows:** inserção de setas.  
  **Caso de uso:** Direcionar a atenção do espectador para um botão ou objeto específico.
- **Progress Bars:** criação de barras de progresso.  
  **Caso de uso:** Indicar a evolução de um processo ou a duração restante.
- **Timers:** criação de temporizadores.  
  **Caso de uso:** Exibir tempo transcorrido ou restante em desafios e tutoriais.
- **Countdowns:** criação de contagens regressivas.  
  **Caso de uso:** Criar expectativa para o início de um evento ou revelação.
- **Charts:** inserção de gráficos.  
  **Caso de uso:** Apresentar dados comparativos e indicadores de modo visual.
- **Infographics:** criação de elementos infográficos.  
  **Caso de uso:** Explicar processos e relações complexas por meio de elementos gráficos.
- **Audio Visualizer:** representação visual do áudio.  
  **Caso de uso:** Transformar áudio em movimento visual para podcasts ou músicas.
- **Waveform Visualization:** renderização gráfica da onda sonora.  
  **Caso de uso:** Mostrar visualmente a fala ou intensidade sonora de uma gravação.
- **Spectrum Visualization:** representação animada das frequências.  
  **Caso de uso:** Criar barras animadas que respondem às frequências de uma música.
- **Watermarks:** inserção de marcas-d'água.  
  **Caso de uso:** Identificar autoria ou marca em vídeos distribuídos publicamente.
- **Logo Animation:** animação de logotipos.  
  **Caso de uso:** Criar uma assinatura visual animada para uma marca.
- **Social Media Overlays:** inserção de identificadores e elementos de redes sociais.  
  **Caso de uso:** Mostrar perfis, identificadores e chamadas para ações nas redes sociais.
- **End Screens:** composição de telas finais.  
  **Caso de uso:** Direcionar espectadores para outros vídeos ou ações após o conteúdo.
- **Intro Templates:** criação e reutilização de aberturas.  
  **Caso de uso:** Reutilizar uma abertura de marca em uma série de vídeos.
- **Outro Templates:** criação e reutilização de encerramentos.  
  **Caso de uso:** Padronizar encerramentos e chamadas finais em diferentes publicações.

# **21. Motion Graphics e simulações**

- **Particle Systems:** geração e movimentação de partículas.  
  **Caso de uso:** Criar efeitos com muitos elementos independentes, como neve ou faíscas.
- **Particle Emitters:** definição de pontos emissores.  
  **Caso de uso:** Definir de onde surgem partículas em um efeito de fogo ou fumaça.
- **Particle Lifetime:** controle do tempo de existência das partículas.  
  **Caso de uso:** Controlar quando partículas desaparecem para evitar acúmulo visual.
- **Particle Physics:** aplicação de comportamentos físicos às partículas.  
  **Caso de uso:** Criar partículas com movimentos coerentes com forças e interações físicas.
- **Gravity Simulation:** simulação de gravidade.  
  **Caso de uso:** Simular elementos caindo naturalmente em uma cena.
- **Collision Simulation:** simulação de colisões.  
  **Caso de uso:** Fazer partículas ou objetos reagirem ao contato com superfícies.
- **Wind Simulation:** simulação de vento.  
  **Caso de uso:** Simular folhas, fumaça ou partículas transportadas pelo ar.
- **Turbulence:** movimentação procedural irregular.  
  **Caso de uso:** Adicionar irregularidade natural a movimentos de partículas e fluidos.
- **Fire Simulation:** simulação de fogo.  
  **Caso de uso:** Produzir chamas virtuais quando não há gravação prática disponível.
- **Smoke Simulation:** simulação de fumaça.  
  **Caso de uso:** Adicionar fumaça atmosférica ou efeitos de combustão a uma composição.
- **Rain Simulation:** simulação de chuva.  
  **Caso de uso:** Simular condições climáticas em tomadas originalmente sem chuva.
- **Snow Simulation:** simulação de neve.  
  **Caso de uso:** Adicionar precipitação de neve a uma cena de inverno.
- **Dust Particles:** geração de partículas de poeira.  
  **Caso de uso:** Criar atmosfera em cenas com luz volumétrica ou ambientes empoeirados.
- **Sparks:** geração de faíscas.  
  **Caso de uso:** Simular partículas luminosas provenientes de impactos ou soldagem.
- **Confetti:** geração de confetes.  
  **Caso de uso:** Criar efeitos comemorativos em conquistas, anúncios ou eventos.
- **Fluid Simulation:** simulação do comportamento de fluidos.  
  **Caso de uso:** Simular água, líquidos e interações com superfícies.
- **Shape Morphing:** transformação gradual entre formas.  
  **Caso de uso:** Transformar um ícone em outro sem troca abrupta de formas.
- **Procedural Noise:** geração matemática de padrões.  
  **Caso de uso:** Gerar variações naturais para fundos, texturas e animações.
- **Fractal Noise:** geração de padrões complexos e orgânicos.  
  **Caso de uso:** Criar padrões semelhantes a nuvens, fumaça ou superfícies naturais.
- **Procedural Textures:** geração paramétrica de texturas.  
  **Caso de uso:** Produzir superfícies variadas sem depender de imagens de textura externas.
- **Motion Trails:** geração de rastros de movimento.  
  **Caso de uso:** Evidenciar a trajetória de um objeto ou criar efeitos luminosos de movimento.
- **Repeater:** duplicação procedural de elementos.  
  **Caso de uso:** Criar múltiplos elementos com deslocamentos e propriedades controlados.
- **Randomization:** variação automática de propriedades.  
  **Caso de uso:** Evitar padrões excessivamente repetitivos em partículas e gráficos.
- **Data-driven Animation:** animação controlada por dados externos.  
  **Caso de uso:** Atualizar gráficos ou indicadores animados a partir de estatísticas reais.
- **Rigging:** criação de estruturas de controle para animações.  
  **Caso de uso:** Controlar personagens articulados com uma estrutura reutilizável.
- **Inverse Kinematics:** cálculo da movimentação articulada a partir de posições finais.  
  **Caso de uso:** Posicionar a mão ou o pé de um personagem calculando as articulações necessárias.
- **Forward Kinematics:** movimentação de estruturas a partir de suas articulações.  
  **Caso de uso:** Animar movimentos articulados controlando diretamente cada parte da estrutura.

# **22. Ferramentas tridimensionais**

- **3D Layers:** posicionamento de camadas em espaço tridimensional.  
  **Caso de uso:** Distribuir textos e imagens em diferentes profundidades para criar perspectiva.
- **3D Camera:** criação de câmeras virtuais.  
  **Caso de uso:** Criar movimentos de câmera em uma composição virtual.
- **Camera Position:** controle da posição da câmera.  
  **Caso de uso:** Definir de onde uma cena tridimensional será observada.
- **Camera Rotation:** controle da orientação da câmera.  
  **Caso de uso:** Escolher a direção do olhar da câmera virtual.
- **Focal Length:** controle da distância focal virtual.  
  **Caso de uso:** Simular lentes com perspectivas e aproximações diferentes.
- **Field of View:** controle do campo de visão.  
  **Caso de uso:** Determinar quanto do ambiente virtual fica visível no quadro.
- **Camera Depth of Field:** simulação de profundidade de campo.  
  **Caso de uso:** Simular foco seletivo em objetos situados a diferentes distâncias.
- **3D Object Import:** importação de modelos tridimensionais.  
  **Caso de uso:** Inserir produtos, personagens ou cenários modelados em 3D.
- **3D Text Extrusion:** criação de profundidade em textos.  
  **Caso de uso:** Criar títulos tridimensionais com espessura e iluminação reais na composição.
- **3D Shape Extrusion:** criação de profundidade em formas.  
  **Caso de uso:** Transformar um logotipo vetorial em um objeto com volume.
- **Material Editing:** manipulação das propriedades dos materiais.  
  **Caso de uso:** Definir a aparência de superfícies, como metal, plástico ou vidro.
- **Texture Mapping:** aplicação de texturas.  
  **Caso de uso:** Aplicar imagens, padrões ou detalhes às superfícies dos modelos.
- **Ambient Lighting:** iluminação ambiental.  
  **Caso de uso:** Iluminar a cena de forma geral para evitar regiões totalmente escuras.
- **Point Lights:** fontes luminosas pontuais.  
  **Caso de uso:** Simular lâmpadas que emitem luz a partir de um ponto.
- **Spotlights:** fontes luminosas direcionadas.  
  **Caso de uso:** Direcionar um feixe de luz para destacar um objeto.
- **Directional Lights:** iluminação com direção uniforme.  
  **Caso de uso:** Simular luz distante, como a incidência uniforme de raios solares.
- **Environment Lighting:** iluminação baseada em ambientes.  
  **Caso de uso:** Reproduzir iluminação e reflexos coerentes com um ambiente de referência.
- **Shadow Rendering:** renderização de sombras.  
  **Caso de uso:** Ancorar objetos virtuais visualmente no espaço usando sombras.
- **Reflection Rendering:** renderização de reflexos.  
  **Caso de uso:** Fazer superfícies brilhantes refletirem objetos e luzes do cenário.
- **Ambient Occlusion:** simulação do sombreamento em regiões próximas.  
  **Caso de uso:** Reforçar a percepção de contato e profundidade entre superfícies próximas.
- **Z-Depth:** utilização de informações de distância.  
  **Caso de uso:** Aplicar névoa, desfoque ou composição conforme a distância dos objetos.
- **2.5D Compositing:** distribuição de camadas bidimensionais em espaço tridimensional.  
  **Caso de uso:** Criar profundidade e parallax com fotografias ou ilustrações em camadas.
- **Camera Projection:** projeção de imagens sobre superfícies 3D.  
  **Caso de uso:** Transformar fotografias de cenários em superfícies navegáveis dentro de limites.
- **3D Motion Tracking:** integração de objetos tridimensionais ao movimento de cenas reais.  
  **Caso de uso:** Inserir um objeto virtual em uma filmagem fazendo-o acompanhar a perspectiva e a câmera.

# **23. Restauração e aprimoramento de vídeo**

- **Video Denoising:** redução de ruído visual.  
  **Caso de uso:** Limpar uma gravação escura ou granulada antes de exportar.
- **Temporal Denoising:** redução de ruído pela comparação entre quadros.  
  **Caso de uso:** Reduzir ruído aleatório mantendo detalhes consistentes entre quadros.
- **Spatial Denoising:** redução de ruído dentro de um quadro.  
  **Caso de uso:** Limpar ruído em imagens individuais quando a comparação temporal não é adequada.
- **AI Denoising:** redução de ruído utilizando modelos de inteligência artificial.  
  **Caso de uso:** Tratar ruído complexo usando modelos treinados para preservar detalhes aparentes.
- **Upscaling:** aumento da resolução.  
  **Caso de uso:** Adaptar vídeos de resolução inferior a uma entrega maior.
- **AI Super Resolution:** reconstrução estimada de detalhes durante o aumento de resolução.  
  **Caso de uso:** Gerar detalhes plausíveis durante a ampliação, sem garantir recuperação fiel do original.
- **Downscaling:** redução da resolução.  
  **Caso de uso:** Reduzir a resolução para publicação, proxies ou arquivos menores.
- **Deblocking:** redução de artefatos de compressão em blocos.  
  **Caso de uso:** Melhorar vídeos comprimidos que exibem blocos visíveis.
- **Debanding:** redução de faixas tonais visíveis em degradês.  
  **Caso de uso:** Suavizar faixas artificiais em céus, sombras e degradês.
- **Deinterlacing:** conversão de vídeo entrelaçado em progressivo.  
  **Caso de uso:** Preparar arquivos antigos de televisão para reprodução progressiva atual.
- **Deblur:** redução de desfoque.  
  **Caso de uso:** Melhorar a nitidez aparente de uma gravação ligeiramente desfocada.
- **Motion Deblur:** redução de desfoque associado ao movimento.  
  **Caso de uso:** Atenuar borrões causados pelo movimento da câmera ou do assunto.
- **Face Restoration:** reconstrução estimada de detalhes faciais.  
  **Caso de uso:** Melhorar a aparência de rostos degradados, sabendo que detalhes podem ser estimados.
- **Detail Recovery:** recuperação ou reconstrução de detalhes visuais.  
  **Caso de uso:** Tornar texturas mais visíveis ou reconstruir detalhes plausíveis de uma gravação.
- **Artifact Removal:** redução de artefatos visuais.  
  **Caso de uso:** Limpar defeitos de compressão, captura ou processamento que prejudicam a imagem.
- **Dead Pixel Removal:** correção de pixels defeituosos.  
  **Caso de uso:** Corrigir pontos fixos defeituosos gerados pelo sensor da câmera.
- **Dust Removal:** remoção de marcas de poeira.  
  **Caso de uso:** Remover manchas de poeira em material digitalizado ou filmado.
- **Scratch Removal:** remoção de riscos.  
  **Caso de uso:** Restaurar películas e vídeos com riscos visíveis.
- **Deflicker:** redução de oscilações indesejadas de luminosidade.  
  **Caso de uso:** Uniformizar a exposição em filmagens com luzes instáveis ou timelapses.
- **Colorization:** colorização de conteúdo em preto e branco.  
  **Caso de uso:** Criar uma versão colorizada de material histórico com cores estimadas.
- **Low-light Enhancement:** melhoria de imagens capturadas com pouca iluminação.  
  **Caso de uso:** Melhorar a visibilidade de gravações noturnas ou subexpostas.
- **HDR Conversion:** adaptação de conteúdo para diferentes faixas dinâmicas.  
  **Caso de uso:** Adaptar imagens para uma entrega com faixa dinâmica diferente, sem presumir detalhes novos reais.
- **Frame Reconstruction:** reconstrução estimada de quadros danificados ou ausentes.  
  **Caso de uso:** Preencher lacunas ou substituir quadros danificados com estimativas de movimento e imagem.

# **24. Inteligência artificial e automação de edição**

- **Automatic Editing:** geração automatizada de sequências editadas.  
  **Caso de uso:** Gerar uma montagem inicial a partir de instruções, material e critérios editoriais.
- **Automatic Rough Cut:** geração de uma montagem preliminar.  
  **Caso de uso:** Organizar os melhores trechos em uma primeira versão para posterior revisão.
- **Semantic Video Analysis:** interpretação do conteúdo e contexto visual.  
  **Caso de uso:** Determinar o que está acontecendo no vídeo para orientar decisões contextuais.
- **Semantic Search:** pesquisa de conteúdo por significado.  
  **Caso de uso:** Encontrar cenas relacionadas a um conceito mesmo sem correspondência literal de palavras.
- **Natural Language Video Search:** localização de cenas por descrições textuais.  
  **Caso de uso:** Buscar uma cena como "pessoa mostrando um produto" sem saber seu timestamp.
- **Visual Embeddings:** representação vetorial das características visuais.  
  **Caso de uso:** Comparar imagens por semelhança e construir mecanismos de busca visual.
- **Audio Embeddings:** representação vetorial das características sonoras.  
  **Caso de uso:** Encontrar áudios semelhantes ou agrupar eventos sonoros por características.
- **Transcript Embeddings:** representação vetorial do significado das falas.  
  **Caso de uso:** Localizar falas semanticamente relacionadas a um assunto ou intenção.
- **Scene Classification:** classificação de ambientes e acontecimentos.  
  **Caso de uso:** Distinguir entrevistas, ambientes externos, demonstrações e outros contextos.
- **Shot Classification:** classificação de enquadramentos e tipos de tomada.  
  **Caso de uso:** Identificar planos abertos, closes e outros enquadramentos para escolher cortes.
- **Action Recognition:** identificação de ações.  
  **Caso de uso:** Encontrar momentos em que uma pessoa executa uma ação específica.
- **Object Detection:** identificação e localização de objetos.  
  **Caso de uso:** Localizar produtos, pessoas ou outros objetos relevantes para composição e recorte.
- **Facial Expression Recognition:** classificação estimada de expressões faciais visíveis.  
  **Caso de uso:** Usar expressões observáveis como sinais auxiliares para localizar reações, sem inferir emoções com certeza.
- **Speech Sentiment Analysis:** estimativa do sentimento expresso na fala.  
  **Caso de uso:** Estimar o tom expresso no discurso para auxiliar a seleção de momentos, sujeito a erros.
- **Audio Energy Analysis:** análise da intensidade e das variações sonoras.  
  **Caso de uso:** Encontrar picos de intensidade sonora que possam indicar reações ou mudanças de ritmo.
- **Highlight Detection:** identificação de momentos de destaque.  
  **Caso de uso:** Identificar trechos com acontecimentos ou informações potencialmente interessantes.
- **Highlight Ranking:** classificação dos momentos identificados por relevância.  
  **Cobertura parcial no ClipForge.** Ranking editorial de candidatos de corte com revisão humana.  
  **Caso de uso:** Priorizar os melhores momentos candidatos para revisão e edição.
- **Hook Detection:** identificação de possíveis ganchos narrativos.  
  **Caso de uso:** Encontrar aberturas capazes de introduzir uma história ou despertar curiosidade.
- **Clip Scoring:** atribuição de pontuações a trechos candidatos.  
  **Cobertura parcial no ClipForge.** Os candidatos têm pontuação editorial vinculada à análise.  
  **Caso de uso:** Comparar candidatos considerando clareza, contexto, ritmo e outros critérios editoriais.
- **Narrative Segmentation:** divisão de conteúdo em unidades narrativas.  
  **Caso de uso:** Separar histórias, argumentos ou sequências com começo e desenvolvimento identificáveis.
- **Topic Segmentation:** divisão de conteúdo por assuntos.  
  **Caso de uso:** Dividir podcasts ou aulas por mudanças de assunto para facilitar recortes.
- **Automatic Chapter Generation:** geração automática de capítulos.  
  **Caso de uso:** Organizar vídeos longos em capítulos navegáveis para o espectador.
- **Long-to-Short Conversion:** transformação de vídeos longos em conteúdos curtos.  
  **Cobertura parcial no ClipForge.** O fluxo transcreve mídia longa, revisa candidatos e renderiza cortes verticais aprovados.  
  **Caso de uso:** Transformar entrevistas, lives e podcasts em clipes curtos que façam sentido isoladamente.
- **Automatic B-Roll Selection:** seleção automatizada de imagens complementares.  
  **Caso de uso:** Encontrar imagens de apoio pertinentes a uma fala ou explicação.
- **Automatic B-Roll Placement:** posicionamento de imagens complementares.  
  **Caso de uso:** Inserir imagens complementares nos momentos em que ajudam a explicar ou variar a montagem.
- **Automatic Punch In:** aplicação de aproximações com base em eventos identificados.  
  **Caso de uso:** Destacar reações ou frases importantes com aproximações automáticas.
- **Intelligent Reframing:** adaptação do enquadramento ao conteúdo.  
  **Caso de uso:** Manter elementos relevantes enquadrados ao mudar o formato ou acompanhar movimentos.
- **Automatic Layout Selection:** seleção de layouts conforme os elementos identificados.  
  **Caso de uso:** Escolher entre tela dividida, apresentador em destaque ou outros layouts conforme a cena.
- **Automatic Scene Composition:** composição automatizada de cenas.  
  **Caso de uso:** Organizar vídeos, textos e outros elementos automaticamente segundo regras de composição.
- **Automatic Transition Selection:** seleção contextual de transições.  
  **Caso de uso:** Escolher passagens coerentes com o ritmo e a linguagem das cenas.
- **Automatic Sound Effects Placement:** posicionamento automatizado de efeitos sonoros.  
  **Caso de uso:** Inserir impactos, notificações ou efeitos nos momentos narrativos adequados.
- **Automatic Music Selection:** seleção de músicas com base no contexto.  
  **Caso de uso:** Encontrar trilhas compatíveis com ritmo, atmosfera e restrições de uso do projeto.
- **Automatic Color Matching:** uniformização automática das cores.  
  **Caso de uso:** Reduzir diferenças cromáticas entre tomadas antes da revisão manual.
- **Automatic Subtitle Styling:** aplicação automatizada de estilos de legendas.  
  **Caso de uso:** Selecionar estilos legíveis e coerentes com o formato, marca e conteúdo.
- **Automatic Censorship:** identificação e ocultação de conteúdo definido como indesejado.  
  **Caso de uso:** Ocultar rostos, placas, palavras ou outras informações segundo regras editoriais definidas.
- **Generative Fill:** preenchimento generativo de regiões.  
  **Caso de uso:** Reconstruir áreas removidas ou gerar elementos ausentes em uma região.
- **Generative Extend:** extensão generativa da duração do conteúdo.  
  **Caso de uso:** Prolongar uma tomada curta para cobrir uma transição ou tempo adicional de montagem.
- **Generative Outpainting:** expansão generativa das extremidades da imagem.  
  **Caso de uso:** Preencher regiões externas à imagem para adaptar seu enquadramento.
- **Text-to-Video:** geração de vídeo a partir de instruções textuais.  
  **Caso de uso:** Criar imagens em movimento para ilustrar conceitos ou substituir material inexistente.
- **Image-to-Video:** geração de movimento a partir de uma imagem.  
  **Caso de uso:** Animar fotografias e ilustrações para criar imagens de apoio.
- **Video-to-Video:** transformação generativa de um vídeo existente.  
  **Caso de uso:** Estilizar ou transformar gravações mantendo características relevantes do material de entrada.
- **Text-to-Speech:** geração de fala a partir de texto.  
  **Implementado no ClipForge.** A produção narrativa gera áudio do roteiro com o worker local Kokoro.  
  **Caso de uso:** Gerar narração para vídeos explicativos a partir de um roteiro.
- **Voice Cloning:** reprodução sintética das características de uma voz autorizada.  
  **Caso de uso:** Produzir narração com características de uma voz cujo uso foi autorizado.
- **Automatic Dubbing:** geração automatizada de dublagens.  
  **Caso de uso:** Criar versões em outros idiomas preservando a organização temporal do vídeo.
- **Lip Sync:** sincronização dos movimentos labiais com o áudio.  
  **Caso de uso:** Ajustar movimentos labiais a uma dublagem ou narração autorizada.
- **Eye Contact Correction:** ajuste estimado da direção do olhar.  
  **Caso de uso:** Aproximar a direção aparente do olhar da câmera em uma apresentação.
- **AI Background Generation:** geração de cenários.  
  **Caso de uso:** Criar cenários personalizados para apresentadores ou composições.
- **AI Avatar Generation:** criação de apresentadores virtuais.  
  **Caso de uso:** Produzir apresentações com personagens virtuais sem uma filmagem convencional.
- **Generative Sound Effects:** geração de efeitos sonoros.  
  **Caso de uso:** Criar efeitos sonoros adequados a ações específicas sem precisar gravá-los.
- **Generative Music:** geração de música.  
  **Caso de uso:** Gerar trilhas adequadas à duração e atmosfera de uma montagem, verificando os direitos de uso.
- **OCR:** extração de textos presentes nos quadros.  
  **Caso de uso:** Encontrar informações, legendas embutidas ou elementos textuais presentes no vídeo.
- **Duplicate Scene Detection:** identificação de cenas repetidas.&#x20;  
  **Caso de uso:** Evitar reutilizar acidentalmente a mesma cena ou eliminar repetições desnecessárias.

  [image](https://www.google.com/s2/favicons?domain=https://www.adobe.com\&sz=32)

  Adobe+3



# **25. Organização e gerenciamento de mídias**

- **Media Browser:** navegação pelos arquivos disponíveis.  
  **Caso de uso:** Localizar e selecionar gravações antes de importá-las ou inseri-las no projeto.
- **Media Bin:** organização de arquivos em pastas virtuais.  
  **Caso de uso:** Separar gravações por câmera, data, episódio ou tipo de conteúdo.
- **Smart Bins:** agrupamento automático baseado em regras.  
  **Caso de uso:** Reunir automaticamente mídias que correspondem a critérios como resolução ou etiqueta.
- **Media Pool:** gerenciamento centralizado dos arquivos de mídia.  
  **Caso de uso:** Administrar todos os arquivos utilizados por uma ou mais sequências.
- **Metadata Extraction:** extração de informações técnicas.  
  **Implementado no ClipForge.** Importação lê duração, resolução, FPS e codecs da fonte.  
  **Caso de uso:** Identificar codec, resolução, duração e outros dados necessários ao processamento.
- **Metadata Editing:** edição de metadados.  
  **Caso de uso:** Corrigir nomes, descrições ou informações de organização de uma mídia.
- **Media Tagging:** associação de etiquetas.  
  **Caso de uso:** Categorizar trechos por assunto, personagem, tipo de tomada ou finalidade.
- **Clip Rating:** classificação de clipes.  
  **Caso de uso:** Priorizar as melhores tomadas atribuindo notas durante a seleção.
- **Favorites:** marcação de arquivos favoritos.  
  **Caso de uso:** Guardar rapidamente materiais aprovados para uso posterior.
- **Search and Filtering:** pesquisa e filtragem de mídias.  
  **Caso de uso:** Encontrar mídias específicas em projetos com centenas de arquivos.
- **Thumbnail Generation:** geração de miniaturas.  
  **Caso de uso:** Reconhecer visualmente o conteúdo de cada arquivo sem reproduzi-lo.
- **Contact Sheet:** geração de uma grade de quadros representativos.  
  **Implementado no ClipForge.** Prancha com quadros amostrados na janela da revisão.  
  **Caso de uso:** Examinar uma gravação por uma grade de imagens representativas.
- **Scene Indexing:** indexação das cenas.  
  **Caso de uso:** Localizar rapidamente cenas específicas dentro de gravações longas.
- **Media Relinking:** recuperação de vínculos com arquivos movidos.  
  **Caso de uso:** Restabelecer arquivos de um projeto após mover ou renomear pastas.
- **Offline Media Management:** gerenciamento de referências a arquivos indisponíveis.  
  **Caso de uso:** Manter a edição organizada enquanto arquivos originais estão temporariamente ausentes.
- **Duplicate Media Detection:** identificação de mídias duplicadas.  
  **Caso de uso:** Evitar importações redundantes e desperdício de armazenamento.
- **Media Consolidation:** centralização dos arquivos utilizados.  
  **Caso de uso:** Reunir as mídias necessárias para transferir ou arquivar um projeto.
- **Unused Media Detection:** identificação de mídias não utilizadas.  
  **Caso de uso:** Identificar arquivos que podem ser excluídos do pacote do projeto com segurança.
- **Media Trimming:** armazenamento apenas das regiões necessárias dos arquivos.  
  **Caso de uso:** Reduzir o espaço de armazenamento de arquivos longos mantendo margens necessárias à edição.
- **Media Transcoding:** conversão dos arquivos para outros formatos.  
  **Caso de uso:** Converter gravações incompatíveis ou difíceis de editar em formatos adequados.
- **Proxy Generation:** geração de versões leves dos arquivos.  
  **Caso de uso:** Editar arquivos pesados em computadores com recursos limitados.
- **Proxy Switching:** alternância entre proxies e arquivos originais.  
  **Caso de uso:** Editar com versões leves e voltar às mídias originais para conferir ou exportar.
- **Optimized Media:** criação de versões otimizadas para edição.  
  **Caso de uso:** Preparar arquivos em codecs que facilitam decodificação e edição fluida.
- **Project Archiving:** arquivamento completo de projetos.  
  **Caso de uso:** Preservar um projeto completo para reabertura ou entrega futura.
- **Project Backup:** criação de cópias de segurança.  
  **Caso de uso:** Recuperar a montagem após falha, corrupção ou perda de dados.
- **Autosave:** salvamento automático.  
  **Caso de uso:** Reduzir a perda de alterações em caso de fechamento inesperado.
- **Version History:** histórico de versões.  
  **Implementado no ClipForge.** Histórico de revisões de sequência com links estáveis e seleção da versão atual.  
  **Caso de uso:** Recuperar uma versão anterior ou comparar mudanças importantes.
- **Undo/Redo:** reversão e reaplicação de operações.  
  **Cobertura parcial no ClipForge.** Desfazer última montagem grava uma nova revisão. O histórico permite restaurar versões já salvas.  
  **Caso de uso:** Corrigir uma operação indesejada ou reaplicar uma alteração desfeita.
- **Project Templates:** criação de estruturas reutilizáveis.  
  **Caso de uso:** Iniciar novos episódios ou campanhas a partir de uma estrutura padronizada.
- **Asset Library:** biblioteca de elementos reutilizáveis.  
  **Cobertura parcial no ClipForge.** O catálogo local de B-roll permite reutilizar imagens e vídeos autorizados, com créditos e identificação do arquivo.  
  **Caso de uso:** Reutilizar músicas, gráficos, fontes e elementos de identidade visual.
- **Stock Media Integration:** acesso a bancos de mídias.  
  **Caso de uso:** Encontrar material de apoio licenciado sem sair do ambiente de edição.
- **Media Ingest:** importação estruturada de arquivos.  
  **Implementado no ClipForge.** Importação local e download autorizado vinculam a mídia original ao projeto.  
  **Caso de uso:** Importar arquivos, conferir características e organizá-los de maneira consistente.

# **26. Reprodução, preview e desempenho**

- **Real-time Playback:** reprodução em tempo real.  
  **Caso de uso:** Avaliar o ritmo real da edição sem interrupções causadas por processamento.
- **Preview Resolution:** controle da resolução de pré-visualização.  
  **Caso de uso:** Reduzir o custo do preview durante edições que não exigem máxima nitidez.
- **Dynamic Preview Resolution:** adaptação da resolução conforme o desempenho.  
  **Caso de uso:** Manter a reprodução fluida adaptando a qualidade à carga de trabalho.
- **Render Cache:** armazenamento temporário de regiões processadas.  
  **Implementado no ClipForge.** Cache por assinatura da revisão, das entradas, da janela e da receita, com validação por hash.  
  **Caso de uso:** Reproduzir efeitos complexos sem recalculá-los a cada visualização.
- **Smart Cache:** identificação automática de regiões que precisam de cache.  
  **Caso de uso:** Armazenar automaticamente trechos pesados que prejudicam a reprodução.
- **Background Rendering:** renderização durante a edição.  
  **Implementado no ClipForge.** Jobs de prévia e exportação com espera local, progresso, cancelamento e consulta dos resultados confirmados.  
  **Caso de uso:** Processar partes da montagem enquanto o editor continua trabalhando.
- **Pacote compacto de revisão:** consulta das evidências e do estado de uma janela da sequência.  
  **Implementado no ClipForge.** Reúne fala literal com índices de palavras, quadros disponíveis, alertas, alterações, QC e estado dos jobs e do cache. As referências permitem abrir PNGs e WAVs sob demanda.  
  **Caso de uso:** Retomar uma revisão interrompida ou enviar ao agente o contexto necessário para avaliar um trecho.
- **GPU Acceleration:** aceleração de operações por GPU.  
  **Caso de uso:** Acelerar filtros, composição e outras operações gráficas compatíveis.
- **Hardware Decoding:** decodificação acelerada por hardware.  
  **Caso de uso:** Reproduzir codecs pesados utilizando decodificadores especializados.
- **Hardware Encoding:** codificação acelerada por hardware.  
  **Caso de uso:** Reduzir o tempo de exportação em codecs compatíveis com o hardware.
- **Multi-threaded Processing:** processamento utilizando múltiplas threads.  
  **Caso de uso:** Distribuir tarefas de processamento entre núcleos ou threads disponíveis.
- **Parallel Processing:** execução simultânea de operações.  
  **Caso de uso:** Processar clipes, quadros ou tarefas independentes simultaneamente.
- **Lazy Rendering:** processamento de conteúdo somente quando necessário.  
  **Caso de uso:** Evitar gastar recursos calculando elementos que ainda não precisam ser exibidos.
- **Region of Interest Rendering:** processamento limitado a determinada região.  
  **Caso de uso:** Processar somente a área visível ou relevante para uma operação.
- **Selective Rendering:** renderização de elementos ou intervalos específicos.  
  **Implementado no ClipForge.** Prévia por quadro ou intervalo, com isolamento de faixa e item nos modos compatíveis.  
  **Caso de uso:** Atualizar apenas as partes alteradas de uma composição ou sequência.
- **Pre-rendering:** processamento antecipado de composições complexas.  
  **Caso de uso:** Preparar efeitos pesados para que possam ser reproduzidos sem interrupções.
- **Frame Caching:** armazenamento temporário de quadros.  
  **Implementado no ClipForge.** O cache da revisão reutiliza quadros PNG e pranchas já confirmados.  
  **Caso de uso:** Reutilizar quadros já calculados durante navegação e revisão.
- **Audio Caching:** armazenamento temporário do áudio processado.  
  **Implementado no ClipForge.** O cache da revisão reutiliza WAV confirmados, inclusive a comparação A/B.  
  **Caso de uso:** Evitar recalcular tratamento e efeitos sonoros a cada reprodução.
- **Memory Caching:** utilização da memória RAM para conteúdo intermediário.  
  **Caso de uso:** Acessar rapidamente dados intermediários durante a edição, dentro do limite de RAM.
- **Disk Caching:** armazenamento de conteúdo intermediário em disco.  
  **Implementado no ClipForge.** Resultados de revisão persistem em disco com recibo e hash.  
  **Caso de uso:** Armazenar resultados maiores ou persistentes sem ocupar toda a memória RAM.
- **Dropped Frame Detection:** identificação de quadros perdidos durante a reprodução.  
  **Caso de uso:** Identificar quando o preview não está exibindo todos os quadros no tempo correto.
- **Performance Monitoring:** monitoramento do desempenho.  
  **Caso de uso:** Localizar gargalos de CPU, GPU, memória ou armazenamento.
- **Effect Bypass:** desativação temporária de efeitos.  
  **Caso de uso:** Desativar efeitos pesados para agilizar a montagem e conferir a imagem original.
- **Low-resolution Proxies:** utilização de arquivos de baixa resolução para edição.  
  **Caso de uso:** Permitir navegação fluida em gravações 4K ou de codecs exigentes.
- **Source Monitor:** reprodução independente do arquivo original.  
  **Implementado no ClipForge.** O editor de corte e a sequência permitem reproduzir a fonte original.  
  **Caso de uso:** Selecionar trechos aproveitáveis de uma gravação antes de inseri-los na timeline.
- **Program Monitor:** reprodução do resultado da edição.  
  **Implementado no ClipForge.** Prévia em MP4 da composição a partir da revisão selecionada.  
  **Caso de uso:** Conferir a composição final com os cortes, efeitos e sobreposições aplicados.
- **Loop Preview:** reprodução repetida de um intervalo.  
  **Caso de uso:** Revisar repetidamente um corte, transição ou sincronização específica.
- **Full-screen Preview:** pré-visualização em tela cheia.  
  **Caso de uso:** Avaliar o resultado sem distrações da interface do editor.
- **Multi-view Preview:** visualização simultânea de múltiplas fontes.  
  **Caso de uso:** Comparar câmeras simultaneamente durante a edição multicâmera.
- **External Monitor Output:** envio do preview para monitores externos.  
  **Caso de uso:** Avaliar cor, enquadramento e reprodução em uma tela de referência externa.

# **27. Presets, templates e extensibilidade**

- **Effect Presets:** armazenamento de configurações de efeitos.  
  **Implementado no ClipForge.** Presets de composição e tratamento de imagem em Edição.  
  **Caso de uso:** Reutilizar a mesma configuração de desfoque, nitidez ou outro efeito.
- **Animation Presets:** armazenamento de configurações de animações.  
  **Caso de uso:** Padronizar movimentos de títulos e gráficos sem criar novos keyframes.
- **Transition Presets:** armazenamento de configurações de transições.  
  **Caso de uso:** Aplicar transições recorrentes com duração e comportamento consistentes.
- **Color Presets:** armazenamento de configurações cromáticas.  
  **Caso de uso:** Reproduzir a aparência cromática de uma série ou campanha.
- **Audio Presets:** armazenamento de configurações sonoras.  
  **Implementado no ClipForge.** Presets de mixagem na sequência e pontos de partida do tratamento de voz (Rua, Vento, Multidão). Não há como salvar os próprios.  
  **Caso de uso:** Reutilizar tratamentos de voz ou configurações de mixagem.
- **Caption Templates:** modelos de legendas.  
  **Implementado no ClipForge.** Presets de legenda no editor de corte e no acabamento da sequência.  
  **Caso de uso:** Padronizar legendas de clipes sem configurar tipografia manualmente.
- **Motion Graphics Templates:** modelos editáveis de elementos animados.  
  **Implementado no ClipForge.** O Carrossel em vídeo oferece modelos editáveis de título animado e cartão de destaque.  
  **Caso de uso:** Editar textos e parâmetros de animações prontas sem reconstruir sua estrutura.
- **Layout Templates:** modelos de distribuição visual.  
  **Caso de uso:** Aplicar rapidamente composições recorrentes, como webcam sobre gameplay.
- **Sequence Templates:** modelos de sequências.  
  **Caso de uso:** Começar a edição com trilhas, resolução e estrutura preconfiguradas.
- **Export Presets:** configurações reutilizáveis de exportação.  
  **Caso de uso:** Repetir configurações de saída para plataformas ou clientes específicos.
- **Effect Stacking:** combinação de múltiplos efeitos em sequência.  
  **Caso de uso:** Combinar correção de cor, desfoque e outros processamentos no mesmo elemento.
- **Effect Reordering:** alteração da ordem de processamento dos efeitos.  
  **Caso de uso:** Ajustar o resultado quando a ordem entre efeitos altera a imagem ou o áudio.
- **Effect Enable/Disable:** ativação e desativação individual de efeitos.  
  **Caso de uso:** Comparar resultados e desativar tratamentos sem apagar suas configurações.
- **Global Parameters:** parâmetros compartilhados entre elementos.  
  **Caso de uso:** Alterar a cor ou outro parâmetro de vários elementos a partir de um único controle.
- **Master Properties:** exposição de propriedades de composições internas.  
  **Caso de uso:** Editar propriedades de uma composição interna sem precisar abri-la.
- **Parameterized Templates:** modelos controlados por variáveis.  
  **Caso de uso:** Gerar variações de vídeos a partir de dados como nome, cor, preço e duração.
- **Batch Editing:** aplicação de operações em múltiplos elementos.  
  **Implementado no ClipForge.** Lotes de montagem com simulação, lista de alterações, erros por operação e aplicação atômica em uma revisão. Os presets de zoom entram no mesmo fluxo, com prévia visual e chaves editáveis.  
  **Caso de uso:** Aplicar uma mudança de estilo, posição ou efeito a diversos clipes de uma vez.
- **Batch Processing:** processamento automatizado de múltiplos arquivos.  
  **Caso de uso:** Transcrever, converter ou exportar vários arquivos sem intervenção individual.
- **Macros:** agrupamento de operações repetitivas.  
  **Caso de uso:** Executar uma sequência frequente de ações com um único comando.
- **Scripting:** automação utilizando scripts.  
  **Caso de uso:** Automatizar tarefas como organização, cortes e exportação usando código.
- **Plugin Support:** suporte a extensões externas.  
  **Caso de uso:** Adicionar recursos especializados que não fazem parte do editor original.
- **Custom Effects:** desenvolvimento de efeitos personalizados.  
  **Caso de uso:** Implementar efeitos específicos para necessidades não atendidas pelos efeitos existentes.
- **Custom Expressions:** criação de regras matemáticas para propriedades.  
  **Caso de uso:** Relacionar propriedades a tempo, dados ou outros controles por regras próprias.
- **Custom Shaders:** criação de operações gráficas executadas pela GPU.  
  **Caso de uso:** Implementar filtros, transições e transformações gráficas eficientes na GPU.
- **Keyboard Shortcuts:** execução de operações por atalhos.  
  **Caso de uso:** Reduzir o número de ações com mouse durante operações frequentes.
- **Custom Workspaces:** personalização das áreas de trabalho.  
  **Caso de uso:** Organizar painéis conforme a atividade, como montagem, cor ou áudio.
- **API Integration:** controle e integração por interfaces programáticas.  
  **Implementado no ClipForge.** API local para ler revisões, simular e aplicar operações, revisar e exportar.  
  **Caso de uso:** Permitir que agentes, sistemas e aplicações externas controlem a edição programaticamente.
- **Command-line Rendering:** renderização por linha de comando.  
  **Caso de uso:** Renderizar projetos por scripts, pipelines ou comandos automatizados.
- **Headless Rendering:** renderização sem interface gráfica.  
  **Implementado no ClipForge.** A exportação MP4 da sequência pode ser agendada pela API local.  
  **Caso de uso:** Executar processamento e exportação em servidores ou workers sem abrir o editor.
- **External Tool Integration:** integração com ferramentas externas de processamento.  
  **Caso de uso:** Delegar tarefas específicas a ferramentas especializadas de áudio, vídeo ou IA.

# **28. Renderização e exportação**

- **Render Queue:** fila de renderização.  
  **Implementado no ClipForge.** Fila local de jobs com consulta de estado, progresso e cancelamento.  
  **Caso de uso:** Organizar vários trabalhos de renderização para execução controlada.
- **Batch Export:** exportação de múltiplos vídeos.  
  **Caso de uso:** Exportar diversos clipes ou versões sem repetir cada configuração manualmente.
- **Background Export:** exportação sem bloquear a edição.  
  **Implementado no ClipForge.** Exportação em job da revisão escolhida.  
  **Caso de uso:** Continuar a edição enquanto uma versão do projeto é exportada.
- **Variantes por conta:** preparação e aprovação de uma entrega por perfil de destino.  
  **Implementado no ClipForge.** Cada variante vincula uma revisão e um MP4 aprovados a uma conta. A ficha e o manifesto local guardam público, abertura, chamada, título, descrição ou texto de postagem, idioma, autoria, créditos e quadro de capa conforme preenchidos.  
  **Caso de uso:** Entregar duas versões da mesma pauta com abertura, ritmo e chamada adequados ao público de cada conta.
- **Metadados de exportação:** gravação de campos editoriais no contêiner MP4.  
  **Implementado no ClipForge.** A prévia mostra as tags públicas selecionadas. A exportação grava os valores com cópia dos streams e verifica os hashes de áudio e vídeo.  
  **Caso de uso:** Atualizar título, descrição, idioma, autoria ou créditos de uma entrega aprovada mantendo o áudio e o vídeo codificados.
- **Partial Export:** exportação de intervalos específicos.  
  **Cobertura parcial no ClipForge.** Trechos MP4 e WAV são baixáveis pela prévia. A exportação da sequência usa a revisão inteira.  
  **Caso de uso:** Gerar apenas um trecho para aprovação, teste ou publicação.
- **Multi-format Export:** geração de diferentes formatos do mesmo projeto.  
  **Caso de uso:** Entregar o mesmo vídeo em formatos compatíveis com destinos diferentes.
- **Multi-resolution Export:** geração de diferentes resoluções.  
  **Caso de uso:** Criar versões em 720p, 1080p ou 4K conforme a necessidade.
- **Multi-aspect-ratio Export:** geração de diferentes proporções.  
  **Caso de uso:** Gerar versões horizontais, verticais e quadradas a partir de enquadramentos adequados.
- **Codec Selection:** seleção do codec de compressão.  
  **Caso de uso:** Equilibrar qualidade, tamanho, velocidade de processamento e compatibilidade de reprodução.
  - H.264.  
    **Caso de uso:** Gerar vídeos com ampla compatibilidade em redes sociais, navegadores e dispositivos.
  - H.265/HEVC.  
    **Caso de uso:** Obter arquivos menores que H.264 em condições comparáveis quando há suporte a HEVC.
  - AV1.  
    **Caso de uso:** Distribuir vídeos com compressão eficiente em plataformas e dispositivos compatíveis.
  - VP9.  
    **Caso de uso:** Codificar vídeos para distribuição web em ecossistemas compatíveis com VP9.
  - ProRes.  
    **Caso de uso:** Criar arquivos intermediários ou masters de alta qualidade para pós-produção.
  - DNxHD/DNxHR.  
    **Caso de uso:** Trocar arquivos de edição com codecs intermediários adequados a fluxos profissionais.
- **Container Selection:** seleção do contêiner.  
  **Caso de uso:** Escolher a embalagem de vídeo, áudio, legendas e metadados de acordo com o destino.
  - MP4.  
    **Caso de uso:** Entregar um arquivo amplamente aceito em plataformas de publicação e dispositivos.
  - MOV.  
    **Caso de uso:** Entregar material para pós-produção ou exportações com codecs e recursos compatíveis com MOV.
  - MKV.  
    **Caso de uso:** Armazenar múltiplas trilhas de áudio ou legendas em um contêiner flexível.
  - WebM.  
    **Caso de uso:** Distribuir vídeos voltados à reprodução web com codecs compatíveis.
  - MXF.  
    **Caso de uso:** Entregar material para fluxos profissionais de televisão e produção audiovisual.
- **Resolution Control:** definição da resolução final.  
  **Caso de uso:** Atender à resolução exigida pela plataforma ou pelo cliente.
- **Frame Rate Control:** definição da taxa de quadros.  
  **Caso de uso:** Definir a fluidez da reprodução e adequar o vídeo ao padrão de entrega.
- **Constant Frame Rate:** exportação com taxa de quadros constante.  
  **Implementado no ClipForge.** A exportação MP4 da sequência gera 30 fps constantes.  
  **Caso de uso:** Produzir arquivos com temporização previsível para edição e publicação.
- **Variable Frame Rate:** exportação com taxa de quadros variável, quando suportado.  
  **Caso de uso:** Representar variações de taxa de quadros quando o destino aceita esse comportamento.
- **Constant Bitrate:** codificação com taxa de bits constante.  
  **Caso de uso:** Manter uma taxa de dados previsível para transmissões ou entregas com limites específicos.
- **Variable Bitrate:** codificação com taxa de bits variável.  
  **Caso de uso:** Distribuir mais dados a cenas complexas e menos a cenas simples.
- **Constant Quality Encoding:** codificação orientada por um nível de qualidade.  
  **Caso de uso:** Manter uma qualidade visual aproximadamente consistente sem impor tamanho fixo ao arquivo.
- **Two-pass Encoding:** codificação em duas passagens.  
  **Caso de uso:** Melhorar a distribuição de bits quando é necessário atingir tamanho ou bitrate médio planejado.
- **Keyframe Interval:** configuração do intervalo entre quadros-chave de compressão.  
  **Caso de uso:** Adequar busca, segmentação e compressão aos requisitos do destino.
- **Chroma Subsampling:** configuração da resolução das informações cromáticas.  
  **Caso de uso:** Equilibrar fidelidade de cor e compatibilidade, especialmente em material com chroma key ou gráficos.
- **Bit Depth Selection:** configuração da profundidade de bits.  
  **Caso de uso:** Preservar gradações tonais e reduzir banding em fluxos compatíveis com maior profundidade.
- **Color Space Selection:** definição do espaço de cor.  
  **Caso de uso:** Garantir que a reprodução interprete as cores conforme o padrão de entrega.
- **HDR Metadata:** configuração de metadados HDR.  
  **Caso de uso:** Informar aos dispositivos compatíveis as características da apresentação HDR.
- **Audio Codec Selection:** seleção do codec de áudio.  
  **Caso de uso:** Escolher compressão sonora adequada à plataforma e ao fluxo de produção.
- **Audio Bitrate:** configuração da taxa de bits do áudio.  
  **Caso de uso:** Equilibrar qualidade sonora e tamanho do arquivo.
- **Audio Sample Rate:** configuração da taxa de amostragem.  
  **Caso de uso:** Adequar o áudio à frequência de amostragem exigida pelo destino.
- **Audio Channel Configuration:** configuração dos canais de áudio.  
  **Caso de uso:** Entregar áudio mono, estéreo ou multicanal conforme o sistema de reprodução.
- **Alpha Channel Export:** exportação com transparência.  
  **Caso de uso:** Exportar títulos, sobreposições e efeitos que devem ser compostos sobre outras imagens.
- **Image Sequence Export:** exportação como sequência de imagens.  
  **Caso de uso:** Renderizar quadros individuais para VFX, animação ou recuperação de renderizações interrompidas.
- **GIF Export:** exportação como GIF animado.  
  **Caso de uso:** Criar animações curtas para ambientes que aceitam GIF, respeitando suas limitações.
- **Audio-only Export:** exportação somente do áudio.  
  **Implementado no ClipForge.** Download da janela de escuta em WAV estéreo a 48 kHz.  
  **Caso de uso:** Entregar podcasts, narrações ou trilhas para tratamento separado.
- **Subtitle-only Export:** exportação somente das legendas.  
  **Caso de uso:** Fornecer legendas externas para publicação, tradução ou revisão.
- **Frame Export:** exportação de um quadro como imagem.  
  **Implementado no ClipForge.** Quadro isolado baixável em PNG.  
  **Caso de uso:** Extrair uma imagem específica para referência, aprovação ou material gráfico.
- **Thumbnail Export:** exportação de miniaturas.  
  **Implementado no ClipForge.** A variante por conta pode incluir uma capa PNG extraída do quadro escolhido no MP4 aprovado.  
  **Caso de uso:** Gerar a imagem de capa que será usada na apresentação do vídeo.
- **Loudness Target:** definição de um nível sonoro de referência.  
  **Implementado no ClipForge.** A revisão de áudio da sequência aceita alvo de LUFS, tolerância e teto de pico verdadeiro no perfil de entrega.  
  **Caso de uso:** Adequar o volume percebido ao padrão escolhido de publicação ou transmissão.
- **Estimated File Size:** estimativa do tamanho do arquivo final.  
  **Caso de uso:** Verificar antecipadamente se a saída atende a limites de armazenamento ou upload.
- **Maximum Render Quality:** utilização de algoritmos de processamento de maior qualidade.  
  **Caso de uso:** Priorizar a qualidade de reamostragem e processamento quando o tempo de renderização permite.
- **Smart Rendering:** reaproveitamento de segmentos compatíveis sem recodificação desnecessária.  
  **Caso de uso:** Evitar recomprimir trechos compatíveis que não precisam de alterações.
- **Project Interchange:** transferência de informações de edição entre softwares.  
  **Caso de uso:** Transferir a estrutura da edição para outro software sem reconstruir manualmente cada corte, dentro dos limites de compatibilidade.
  - XML.  
    **Caso de uso:** Transferir timelines e referências de mídia entre editores que aceitam o mesmo esquema XML.
  - FCPXML.  
    **Caso de uso:** Transferir projetos e sequências entre Final Cut Pro e ferramentas compatíveis.
  - AAF.  
    **Caso de uso:** Enviar uma montagem para tratamento profissional de áudio ou pós-produção em outro software.
  - EDL.  
    **Caso de uso:** Transferir uma lista simples de decisões de corte em fluxos compatíveis.
  - OpenTimelineIO.  
    **Caso de uso:** Representar e transportar estruturas de timelines entre ferramentas e pipelines compatíveis.
- **Platform-specific Export:** exportação com configurações específicas para plataformas.  
  **Caso de uso:** Gerar arquivos com proporção, codec e demais parâmetros adequados ao destino de publicação.
- **Direct Publishing:** publicação direta em serviços integrados.  
  **Caso de uso:** Enviar o vídeo final ao serviço de distribuição integrado sem upload manual separado.

# **29. Controle de qualidade — Quality Control**

- **Black Frame Detection:** identificação de quadros completamente pretos.  
  **Implementado no ClipForge.** QC detecta intervalos de quadros com predominância de preto.  
  **Caso de uso:** Encontrar telas pretas acidentais antes da publicação.
- **Frozen Frame Detection:** identificação de quadros congelados involuntariamente.  
  **Caso de uso:** Identificar pausas involuntárias da imagem causadas por falhas na edição ou renderização.
- **Duplicate Frame Detection:** identificação de quadros repetidos.  
  **Caso de uso:** Detectar repetições anormais que podem indicar problemas de conversão ou captura.
- **Missing Frame Detection:** identificação de quadros ausentes.  
  **Caso de uso:** Verificar descontinuidades inesperadas na sequência temporal dos quadros.
- **Corrupted Frame Detection:** identificação de quadros corrompidos.  
  **Caso de uso:** Localizar quadros com defeitos de decodificação ou corrupção de dados.
- **Blank Gap Detection:** identificação de espaços vazios na timeline.  
  **Implementado no ClipForge.** QC e Percepção assistida alertam sobre lacunas de vídeo e áudio.  
  **Caso de uso:** Encontrar intervalos vazios que provocariam interrupções involuntárias da montagem.
- **Audio Clipping Detection:** identificação de saturação sonora.  
  **Implementado no ClipForge.** QC mede clipping no pico de amostra da mixagem antes do AAC.  
  **Caso de uso:** Identificar trechos com distorção causada por amplitude sonora excessiva.
- **Audio Silence Detection:** identificação de ausência de áudio.  
  **Implementado no ClipForge.** Percepção assistida exibe intervalos de silêncio e associa lacunas quando aplicável.  
  **Caso de uso:** Encontrar falhas de áudio ou pausas não planejadas para revisão.
- **Audio Sync Validation:** verificação da sincronização audiovisual.  
  **Cobertura parcial no ClipForge.** QC verifica mapeamento da fonte, inícios e durações dos streams com tolerância de um quadro.  
  **Caso de uso:** Verificar se movimentos labiais, impactos e outras ações correspondem ao áudio.
- **Subtitle Sync Validation:** verificação da sincronização das legendas.  
  **Cobertura parcial no ClipForge.** Os cues têm tempos inspecionáveis e a mesma revisão alimenta a prévia e o render.  
  **Caso de uso:** Conferir se as legendas aparecem no momento correto das falas.
- **Subtitle Overflow Detection:** identificação de legendas que ultrapassam seus limites.  
  **Implementado no ClipForge.** A revisão de legibilidade mede a área ocupada pelo texto renderizado e aponta excesso de largura ou altura e velocidade de leitura.  
  **Caso de uso:** Impedir que textos longos sejam cortados ou saiam da região reservada.
- **Text Safe Area Validation:** verificação do posicionamento de textos.  
  **Implementado no ClipForge.** A prévia de Anúncios verticais e a revisão de legibilidade da sequência assinalam texto em áreas cobertas pelos controles, conforme o perfil usado.  
  **Caso de uso:** Evitar que textos sejam ocultados pelas bordas ou interfaces da plataforma.
- **Visual Collision Detection:** identificação de sobreposições indesejadas.  
  **Cobertura parcial no ClipForge.** O QC marca sobreposição temporal de cues, e a revisão de legibilidade identifica interseções entre caixas renderizadas de legendas e títulos.  
  **Caso de uso:** Encontrar conflitos entre legendas, gráficos, rostos e outros elementos.
- **Aspect Ratio Validation:** verificação da proporção final.  
  **Implementado no ClipForge.** QC e validação do render conferem o quadro vertical esperado.  
  **Caso de uso:** Confirmar que a saída respeita o formato de tela solicitado.
- **Resolution Validation:** verificação da resolução final.  
  **Implementado no ClipForge.** Validação do MP4 confere a resolução planejada.  
  **Caso de uso:** Conferir se as dimensões do arquivo final atendem à especificação.
- **Frame Rate Validation:** verificação da taxa de quadros.  
  **Implementado no ClipForge.** A validação da sequência confere duração, contagem de quadros e cadência planejada.  
  **Caso de uso:** Verificar se a taxa de quadros corresponde ao padrão planejado.
- **Bitrate Validation:** verificação da taxa de bits.  
  **Caso de uso:** Confirmar que a taxa de bits atende aos limites técnicos da entrega.
- **Loudness Compliance:** verificação da conformidade dos níveis sonoros.  
  **Implementado no ClipForge.** QC de Anúncios verticais e revisão de áudio da sequência comparam LUFS integrado e pico verdadeiro com o perfil de entrega.  
  **Caso de uso:** Conferir se o volume percebido e, quando exigido, os picos respeitam o padrão estabelecido.
- **Color Gamut Validation:** identificação de cores fora do espaço cromático permitido.  
  **Caso de uso:** Detectar cores que ultrapassam os limites da especificação de entrega.
- **Flicker Detection:** identificação de oscilações visuais.  
  **Caso de uso:** Localizar variações indesejadas de brilho entre quadros.
- **Compression Artifact Detection:** identificação de defeitos de compressão.  
  **Caso de uso:** Identificar blocos, borrões ou outros defeitos introduzidos pela compressão.
- **Blur Detection:** identificação de quadros excessivamente desfocados.  
  **Caso de uso:** Sinalizar tomadas cuja nitidez insuficiente pode prejudicar a compreensão.
- **Subject Visibility Validation:** verificação da presença do elemento principal no enquadramento.  
  **Caso de uso:** Conferir se a pessoa ou objeto importante permanece visível após o reenquadramento.
- **Face Crop Detection:** identificação de rostos cortados inadequadamente.  
  **Caso de uso:** Identificar momentos em que o recorte elimina partes relevantes do rosto involuntariamente.
- **Render Integrity Check:** verificação da integridade do arquivo renderizado.  
  **Implementado no ClipForge.** A validação confere streams e duração; os artefatos da sequência têm hash de integridade.  
  **Caso de uso:** Verificar se o arquivo abre, decodifica e possui as características esperadas.
- **VMAF:** avaliação computacional da qualidade perceptual de vídeo.  
  **Caso de uso:** Comparar a qualidade perceptual estimada de versões comprimidas com uma referência adequada.
- **SSIM:** avaliação da similaridade estrutural entre imagens.  
  **Caso de uso:** Comparar a preservação de estruturas visuais entre a saída e uma imagem de referência.
- **PSNR:** avaliação da diferença entre o conteúdo original e o processado.  
  **Caso de uso:** Medir a diferença de sinal entre quadros originais e processados, como apoio à avaliação técnica.
