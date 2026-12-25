## O que está nesta lista

**Só o que o ClipForge ainda não tem, ou tem em parte.** O que já está pronto saiu da lista em 24/12/2026, a pedido do usuário; ao terminar uma
funcionalidade, tire o item daqui. São 290 itens com **Cobertura parcial no ClipForge**, com o que já existe descrito em cada um, e 531 sem cobertura. «Vale incluir» traz o que outros programas acrescentam à mesma função.

O que já existe está descrito em: [Sequência e acabamento](index.html#sequencia-edicao) · [Prévia, QC e percepção](index.html#api-revisao-sequencia) · [Escuta A/B de redução de ruído](index.html#api-recuperacao-audio-sequencia) · [Tratamento de voz](index.html#tratamento-voz-sequencia) · [Legenda por palavra](index.html#legenda-por-palavra) · [Motor de animação](index.html#motor-animacao) · [Estúdio de pixel art](index.html#estudio-pixel) · [Cenário 3D](index.html#cenario-3d) · [Anúncios verticais](index.html#composicoes-verticais) · [Produção narrativa](index.html#producao-narrativa) · [Biblioteca](index.html#biblioteca)

# **1. Timeline e manipulação de clipes**

- **Timeline multitrilhas:** organização de vídeos, áudios, imagens, textos e efeitos em camadas independentes.  
  **Cobertura parcial no ClipForge.** Sequência com faixas de vídeo, áudio, títulos e legendas.  
  **Caso de uso:** Montar uma entrevista com fala, música, imagens de apoio e legendas editáveis separadamente.
- **Magnetic Timeline:** reorganização automática dos clipes para evitar espaços vazios e sobreposições indesejadas.  
  **Cobertura parcial no ClipForge.** Aparar e apagar fecham o vazio, e inserir empurra os seguintes, quando a pessoa pede. Mover um trecho ainda deixa lacuna.  
  **Caso de uso:** Reorganizar uma sequência rapidamente sem criar lacunas acidentais entre cenas.
- **Selection Tool:** seleção e movimentação de elementos.  
  **Cobertura parcial no ClipForge.** Seleção de item e movimentação de trechos por quadro em Montagem.  
  **Caso de uso:** Selecionar e reposicionar um clipe, título ou efeito durante a montagem.
- **Rolling Edit:** movimentação do ponto de corte entre dois clipes sem alterar a duração total da sequência.  
  **Caso de uso:** Ajustar o momento da troca de câmera sem modificar a duração do vídeo.
- **Slip Edit:** alteração do trecho utilizado de um vídeo sem alterar sua posição ou duração na timeline.  
  **Caso de uso:** Trocar a parte de uma tomada exibida mantendo o espaço já reservado na montagem.
- **Slide Edit:** movimentação de um clipe ajustando a duração dos clipes adjacentes.  
  **Caso de uso:** Deslocar uma tomada entre suas vizinhas sem alterar a duração total do conjunto.
- **Rate Stretch:** ajuste da velocidade de reprodução pela alteração da duração do clipe.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Anúncio: o trecho inteiro cabe na duração pedida, com velocidade constante.  
  **Caso de uso:** Fazer uma demonstração caber em um intervalo de tempo predeterminado.
- **Replace Clip:** substituição de um clipe preservando sua posição e, quando possível, seus atributos.  
  **Cobertura parcial no ClipForge.** B-roll e música podem ser trocados no mesmo lugar. O trecho de vídeo principal ainda não.  
  **Caso de uso:** Trocar uma gravação provisória pela definitiva mantendo o posicionamento e os efeitos compatíveis.
- **Snapping:** encaixe automático entre clipes, marcadores e pontos de corte.  
  **Caso de uso:** Alinhar cortes, legendas e efeitos sonoros com precisão sem ajustes manuais minuciosos.
- **Track Lock:** bloqueio de trilhas contra alterações.  
  **Caso de uso:** Proteger a música ou as legendas enquanto outras trilhas são editadas.
- **Track Visibility:** controle da visibilidade de uma trilha de vídeo.  
  **Cobertura parcial no ClipForge.** A prévia pode mostrar uma faixa só. Não há botão para esconder uma faixa na montagem.  
  **Caso de uso:** Inspecionar o vídeo sem a interferência de sobreposições gráficas.
- **Track Solo:** reprodução isolada de uma trilha.  
  **Cobertura parcial no ClipForge.** A escuta em Prévia e QC pode isolar uma faixa ou um item.  
  **Caso de uso:** Escutar apenas a narração para localizar problemas de gravação.
- **Clip Grouping:** agrupamento de múltiplos elementos.  
  **Cobertura parcial no ClipForge.** Mover um trecho leva junto vídeo, som e legendas dele. Não dá para agrupar elementos escolhidos.  
  **Caso de uso:** Mover juntos os elementos de uma abertura composta por texto, imagem e áudio.
- **Link / Unlink:** associação ou separação entre áudio e vídeo.  
  **Cobertura parcial no ClipForge.** Roteamento independente de vídeo e áudio do trecho, inclusive para retirar um componente da composição.  
  **Caso de uso:** Editar o áudio de uma entrevista independentemente da imagem.
- **Nesting:** transformação de uma sequência inteira em um único elemento editável.  
  **Cobertura parcial no ClipForge.** Uma peça do motor de animação entra na sequência como um item só. Uma sequência dentro de outra ainda não.  
  **Caso de uso:** Tratar uma montagem complexa como um clipe dentro de outra sequência.
- **Compound Clips:** combinação de múltiplos clipes em um contêiner.  
  **Cobertura parcial no ClipForge.** Uma peça animada inteira entra na sequência como um item só, que se move e se repete. Não dá para juntar itens já postos nela.  
  **Caso de uso:** Reunir elementos de um título animado para mover ou reutilizar o conjunto.
- **Adjustment Layers:** camadas que aplicam efeitos simultaneamente aos elementos inferiores.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, um ajuste de cor vale para o vídeo inteiro. Não há camada de ajuste na Edição.  
  **Caso de uso:** Aplicar uma correção de cor comum a várias tomadas de uma vez.
- **Markers:** marcações temporais para referência.  
  **Caso de uso:** Marcar ganchos, erros ou pontos de revisão para retornar a eles posteriormente.
- **Frame-by-frame Navigation:** navegação quadro a quadro.  
  **Cobertura parcial no ClipForge.** A prévia da animação anda um quadro por vez. Em Prévia e QC, a pessoa digita o quadro exato.  
  **Caso de uso:** Encontrar o quadro ideal para cortar uma ação ou sincronizar um efeito.
- **Copy/Paste Attributes:** transferência de propriedades entre clipes.  
  **Caso de uso:** Replicar enquadramento, cor ou efeitos de um clipe em outros semelhantes.
- **Match Frame:** localização do quadro correspondente no arquivo original.  
  **Cobertura parcial no ClipForge.** Ver trecho no original e inspecionar o vínculo aos PTS de origem.  
  **Caso de uso:** Recuperar a tomada original para aproveitar mais imagens próximas a um corte.
- **Gap Removal:** identificação e remoção de espaços vazios.  
  **Cobertura parcial no ClipForge.** O QC aponta lacunas. Trim e exclusão oferecem fechamento explícito em Montagem.  
  **Caso de uso:** Identificar e fechar lacunas que causariam telas pretas involuntárias.
- **Multicam Editing:** alternância entre diferentes câmeras sincronizadas.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, as câmeras são alinhadas pelo som e a imagem de cada trecho sai da câmera escolhida. Falta a troca ao vivo, vendo todas.  
  **Caso de uso:** Editar podcasts com várias câmeras sem precisar alinhar cada troca manualmente.
- **Filmstrip:** visualização de miniaturas dos quadros de um clipe.&#x20;  
  **Cobertura parcial no ClipForge.** A prévia gera uma prancha amostrada de quadros, em uma execução da versão.  
  **Caso de uso:** Identificar visualmente o conteúdo de tomadas sem abrir cada arquivo.

  [image](https://www.google.com/s2/favicons?domain=https://support.apple.com\&sz=32)

  Apple Support+2



# **2. Transformação espacial e enquadramento**

- **Flip Horizontal:** espelhamento horizontal.  
  **Caso de uso:** Corrigir uma composição invertida ou direcionar um personagem para o lado desejado.
- **Flip Vertical:** espelhamento vertical.  
  **Caso de uso:** Corrigir uma imagem capturada de cabeça para baixo por espelhamento vertical quando necessário.
- **Skew:** inclinação geométrica da imagem.  
  **Caso de uso:** Inclinar um gráfico para acompanhar a geometria de uma superfície.
- **Perspective Transform:** alteração da perspectiva visual.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, um vídeo aparece em perspectiva na tela de um aparelho da sala. Não vale para imagem solta na Edição.  
  **Caso de uso:** Fazer uma imagem frontal parecer posicionada em uma parede inclinada.
- **Corner Pin:** manipulação independente dos quatro cantos de uma imagem.  
  **Caso de uso:** Encaixar uma interface nos quatro cantos de uma tela filmada.
- **Stretch:** preenchimento do quadro por deformação das proporções.  
  **Cobertura parcial no ClipForge.** A Edição estica largura e altura em separado, até 2 vezes. Não há opção de preencher o quadro de uma vez.  
  **Caso de uso:** Ocupar toda uma área com um elemento abstrato que admite deformação.
- **Aspect Ratio Conversion:** conversão entre formatos como 16:9, 9:16, 4:5 e 1:1.  
  **Cobertura parcial no ClipForge.** Edição compõe fontes de diferentes proporções para saída vertical 9:16.  
  **Caso de uso:** Adaptar uma gravação horizontal para Reels, Shorts ou outras proporções.
- **Auto Reframe:** reenquadramento automático do conteúdo.  
  **Cobertura parcial no ClipForge.** Na Edição, o recorte vertical acha um rosto ou acompanha uma pessoa. Só vale para 9:16 e não segue objetos.  
  **Caso de uso:** Manter o assunto importante visível ao converter um vídeo para outro formato.
- **Smart Crop:** recorte orientado pelo conteúdo visual.  
  **Cobertura parcial no ClipForge.** O recorte assistido preserva um rosto ou a região marcada pela pessoa. Não reconhece textos nem objetos sozinho.  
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

# **3. Animações e Keyframes**

- **Effect Keyframes:** animação dos parâmetros de efeitos.  
  **Cobertura parcial no ClipForge.** Brilho, contraste e saturação mudam ao longo do trecho. O desfoque é parado.  
  **Caso de uso:** Aumentar um desfoque ou brilho somente durante um momento específico.
- **Mask Keyframes:** animação de máscaras.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a caixa de desfoque ou tarja anda e muda de tamanho por pontos marcados à mão. Só há caixa retangular.  
  **Caso de uso:** Mover ou alterar o formato de uma máscara conforme o assunto se desloca.
- **Graph Editor:** edição gráfica das curvas de animação.  
  **Cobertura parcial no ClipForge.** As curvas da Edição são ajustadas por números. Não há desenho da curva para arrastar.  
  **Caso de uso:** Refinar manualmente o ritmo de entradas, saídas e movimentos complexos.
- **Motion Path:** definição da trajetória de movimentação.  
  **Vale incluir:** a linha desenhada por onde o objeto passa, para conferir antes do render (Blender, Maya, Cascadeur).  
  **Caso de uso:** Visualizar e ajustar a trajetória percorrida por um elemento.
- **Path Animation:** movimentação ao longo de um caminho personalizado.  
  **Cobertura parcial no ClipForge.** Na animação, só o lápis segue um caminho desenhado. Outros elementos andam em linha reta.  
  **Caso de uso:** Animar um ícone seguindo uma linha curva ou percurso desenhado.
- **Motion Blur:** desfoque associado ao movimento.  
  **Vale incluir:** o borrão real calculado pelo Blender no 3D, que custa tempo de render.  
  **Caso de uso:** Evitar que movimentos rápidos de texto pareçam excessivamente rígidos.
- **Bounce Animation:** simulação de movimento elástico ou de quique.  
  **Caso de uso:** Dar uma resposta lúdica de quique a ícones ou chamadas.
- **Spring Animation:** movimentação baseada em parâmetros de mola.  
  **Cobertura parcial no ClipForge.** Na animação, títulos e cartões entram com a mola definida pela marca. A pessoa ainda não ajusta a mola em qualquer elemento.  
  **Caso de uso:** Criar movimentos elásticos naturais para interfaces e elementos gráficos.
- **Wiggle:** geração de movimentos aleatórios ou semialeatórios.  
  **Cobertura parcial no ClipForge.** O estúdio de pixel art treme a tela, e o card do anúncio dá uma tremida curta. A Edição e o motor ainda não têm.  
  **Vale incluir:** o tremor no 3D como regra sobre o movimento, sem marcar quadros (Blender).  
  **Caso de uso:** Simular tremores, flutuação ou pequenos movimentos orgânicos.
- **Loop Animation:** repetição contínua de uma animação.  
  **Cobertura parcial no ClipForge.** Na animação, qualquer valor animado e uma animação Lottie podem repetir. Na Edição, só a imagem do trecho.  
  **Vale incluir:** o laço de um clipe gerado por IA, com o primeiro e o último quadro iguais; e, no 3D, o fundo que renderiza um ciclo só e repete.  
  **Caso de uso:** Manter um fundo animado ou indicador funcionando continuamente.
- **Ping-Pong Animation:** repetição alternada entre início e fim.  
  **Cobertura parcial no ClipForge.** Existe em qualquer valor animado da animação e, na Edição, só na imagem do trecho.  
  **Caso de uso:** Fazer uma seta oscilar repetidamente entre duas posições.
- **Parenting:** vinculação das transformações de um elemento a outro.  
  **Cobertura parcial no ClipForge.** Na animação, várias camadas andam, crescem e giram como uma só, e no Cenário 3D um objeto fica preso a outro. A Edição não tem vínculo.  
  **Vale incluir:** o objeto 3D que leva outros junto, como a base que carrega as peças (Blender).  
  **Caso de uso:** Mover um conjunto de gráficos junto com seu elemento principal.
- **Null Objects:** objetos invisíveis utilizados como controladores.  
  **Cobertura parcial no ClipForge.** Na animação, outras camadas podem seguir o valor ou o lugar de um grupo. A Edição não tem.  
  **Caso de uso:** Controlar vários elementos usando um único ponto de transformação invisível.
- **Expressions:** utilização de expressões matemáticas ou código para controlar propriedades.  
  **Cobertura parcial no ClipForge.** Na animação, um valor segue o tempo ou outra camada por ligações prontas, sem fórmula. No anúncio vertical, a interface é movida por código em função do tempo. A Edição recusa fórmulas.  
  **Vale incluir:** o mecanismo ligado, em que girar uma engrenagem move as outras na proporção certa (Blender).  
  **Caso de uso:** Vincular uma barra de progresso ao tempo ou automatizar movimentos repetitivos.
- **Puppet Animation:** deformação e movimentação de partes específicas de uma imagem.&#x20;  
  **Cobertura parcial no ClipForge.** O estúdio de pixel art move braços e pernas dos personagens dele. Não deforma uma ilustração qualquer.  
  **Caso de uso:** Animar braços, pernas ou outras partes de um personagem ilustrado.

  [image](https://www.google.com/s2/favicons?domain=https://helpx.adobe.com\&sz=32)

  Centro de Ajuda Adobe+1



# **4. Manipulação de tempo e velocidade**

- **Speed Control:** alteração da velocidade de reprodução.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem do trecho pode ficar mais lenta ou mais rápida. O som não muda de velocidade, e a Edição não tem o controle.  
  **Caso de uso:** Ajustar o ritmo de uma cena para caber na duração pretendida.
- **Slow Motion:** reprodução em câmera lenta.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Câmera lenta constante, com quadros interpolados, no anúncio.  
  **Caso de uso:** Destacar uma ação rápida ou reação que merece observação detalhada.
- **Fast Motion:** reprodução acelerada.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Imagem acelerada até 30 vezes no anúncio.  
  **Caso de uso:** Condensar uma tarefa demorada sem precisar eliminar etapas.
- **Reverse Playback:** reprodução invertida.  
  **Caso de uso:** Criar um efeito de retorno ou desfazer visualmente uma ação.
- **Freeze Frame:** congelamento de um quadro.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Quadro congelado no anúncio, com a fala por cima.  
  **Caso de uso:** Pausar uma reação para adicionar uma explicação ou efeito cômico.
- **Frame Hold:** manutenção de um quadro por determinado intervalo.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Quadro parado no anúncio e imagem parada sob a narração.  
  **Caso de uso:** Prolongar uma imagem estática enquanto a narração continua.
- **Speed Ramping:** transição gradual entre velocidades diferentes.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem acelera ou desacelera numa rampa por trecho. Não há várias mudanças no mesmo trecho nem na Edição.  
  **Caso de uso:** Alternar entre velocidade normal, lenta e rápida para enfatizar uma ação.
- **Time Remapping:** controle independente da relação entre tempo original e tempo de reprodução.  
  **Caso de uso:** Criar uma sequência com mudanças precisas de velocidade e direção.
- **Time Stretch:** expansão ou compressão da duração do conteúdo.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem de um trecho é ajustada à duração. O som não estica nem encolhe.  
  **Caso de uso:** Ajustar a duração de uma gravação ao espaço disponível na montagem.
- **Optical Flow:** geração de quadros intermediários baseada na estimativa de movimento.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Quadros intermediários por movimento na câmera lenta do anúncio.  
  **Caso de uso:** Suavizar câmera lenta produzida a partir de gravações com poucos quadros.
- **Frame Blending:** combinação de quadros adjacentes para suavizar movimentos.  
  **Caso de uso:** Reduzir a sensação de saltos ao adaptar a velocidade de uma tomada.
- **Frame Sampling:** seleção ou repetição de quadros existentes.  
  **Cobertura parcial no ClipForge.** A Edição repete ou descarta quadros para chegar a 30 por segundo. Mudar velocidade assim só existe no anúncio vertical.  
  **Caso de uso:** Adaptar taxas de quadros ou velocidade com baixo custo de processamento.
- **Frame Interpolation:** geração de quadros intermediários.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Quadros intermediários na câmera lenta do anúncio.  
  **Caso de uso:** Criar movimento mais fluido ao aumentar a taxa de quadros ou desacelerar uma cena.
- **Time Lapse:** compressão temporal de acontecimentos longos.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, um trecho pode correr até 30 vezes mais rápido. Horas em poucos segundos pedem mais que isso.  
  **Caso de uso:** Mostrar uma construção, pôr do sol ou processo de horas em poucos segundos.
- **Hyperlapse:** compressão temporal combinada com deslocamento de câmera.  
  **Caso de uso:** Condensar um percurso de câmera longo em um movimento rápido.
- **Boomerang:** reprodução normal seguida de reprodução invertida.  
  **Vale incluir:** o vai e volta só no tempo de um elemento (Cavalry, Apple Motion).  
  **Caso de uso:** Criar pequenos clipes cíclicos de ações que vão e voltam.
- **Pitch Preservation:** preservação da tonalidade da voz ao alterar a velocidade do áudio.  
  **Caso de uso:** Acelerar uma explicação sem deixar a voz artificialmente aguda.
- **Loop Playback:** repetição de determinado intervalo.  
  **Cobertura parcial no ClipForge.** A prévia da animação repete a peça inteira. Não dá para repetir só um intervalo.  
  **Vale incluir:** a repetição só no tempo de um elemento, enquanto o resto da cena segue (Cavalry, Apple Motion).  
  **Caso de uso:** Repetir uma passagem para revisar a sincronização ou criar um efeito cíclico.
- **Temporal Offset:** deslocamento temporal entre camadas.  
  **Cobertura parcial no ClipForge.** Na animação, cada camada começa no quadro que a pessoa quiser. Não há efeito que crie as cópias atrasadas.  
  **Vale incluir:** a entrada em onda, com um só ajuste para o atraso entre dezenas de elementos (Cavalry, After Effects, Figma).  
  **Caso de uso:** Atrasar uma sobreposição ou duplicata para gerar rastros e relações temporais.
- **Frame Rate Conversion:** conversão entre diferentes taxas de quadros.  
  **Cobertura parcial no ClipForge.** A sequência compõe fontes CFR ou VFR na grade fixa de 30 fps.  
  **Caso de uso:** Uniformizar materiais capturados em taxas diferentes para uma entrega consistente.

# **5. Cortes e mecanismos de montagem**

- **Match Cut:** conexão entre cenas por semelhança visual, sonora ou de movimento.  
  **Caso de uso:** Conectar duas cenas por um elemento semelhante para criar continuidade narrativa.
- **J-Cut:** início do áudio da próxima cena antes da troca de imagem.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a fala de um trecho pode tocar sobre a imagem de outra fonte. Na Edição não há esse corte pronto.  
  **Caso de uso:** Introduzir a fala da próxima cena antes de mostrar quem está falando.
- **L-Cut:** continuação do áudio da cena anterior após a troca de imagem.  
  **Cobertura parcial no ClipForge.** A imagem de apoio cobre a emenda com a fala contínua. Falta escolher quanto o som continua depois do corte.  
  **Caso de uso:** Mostrar imagens de apoio enquanto a fala anterior continua.
- **Reaction Cut:** alternância para a reação de uma pessoa.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Contraplano de quem reage, com a fala do outro.  
  **Caso de uso:** Mostrar a resposta emocional de outra pessoa a um acontecimento.
- **Cut on Action:** corte realizado durante um movimento.  
  **Caso de uso:** Trocar de câmera durante um gesto para disfarçar a mudança de tomada.
- **Beat Cutting:** sincronização dos cortes com batidas musicais.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a virada da música cai na palavra escolhida. Os cortes não se alinham às batidas.  
  **Caso de uso:** Aumentar a sensação de ritmo em trailers e montagens musicais.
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
- **Multi-camera Switching:** alternância entre diferentes fontes de vídeo.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, cada trecho escolhe de qual câmera sai a imagem. A Edição usa um original só.  
  **Caso de uso:** Escolher a melhor perspectiva em uma entrevista ou evento com várias câmeras.
- **Audio-based Cutting:** determinação de cortes com base em eventos sonoros.  
  **Cobertura parcial no ClipForge.** Os cortes podem partir de palavras e de alertas de silêncio. Risadas, batidas e outros sons não são reconhecidos.  
  **Caso de uso:** Cortar a partir de risadas, batidas, início de falas ou outros eventos sonoros.

# **6. Transições**

- **Spin Transition:** transição por rotação.  
  **Caso de uso:** Criar mudanças estilizadas em aberturas ou montagens de alta energia.
- **Whip Pan:** transição simulando movimentação rápida de câmera.  
  **Cobertura parcial no ClipForge.** Existe no estúdio de pixel art. Não junta tomadas filmadas.  
  **Caso de uso:** Unir tomadas com movimento lateral semelhante para esconder o corte.
- **Motion Blur Transition:** transição com desfoque de movimento.  
  **Caso de uso:** Suavizar mudanças rápidas entre elementos animados.
- **Glitch Transition:** transição simulando falhas digitais.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Janelas de glitch no anúncio, na imagem e na interface.  
  **Caso de uso:** Marcar uma mudança de assunto com estética tecnológica ou experimental.
- **Blur Transition:** transição por desfoque.  
  **Caso de uso:** Mudar de cena sem um corte abrupto, especialmente em sequências contemplativas.
- **RGB Split Transition:** separação temporária dos canais de cor.  
  **Cobertura parcial no ClipForge.** O glitch do anúncio vertical separa os canais de cor por um instante. Não é uma transição escolhida à parte.  
  **Caso de uso:** Criar uma passagem estilizada em conteúdo digital ou de jogos.
- **Light Leak Transition:** transição simulando vazamento de luz.  
  **Caso de uso:** Evocar uma estética analógica e conectar imagens com luz.
- **Film Burn:** transição simulando queima de película.  
  **Caso de uso:** Simular uma troca de tomada em montagem com aparência de filme.
- **Mask Transition:** transição utilizando máscaras.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, uma pilastra esconde a troca de sala. Não há máscara feita com um objeto filmado.  
  **Caso de uso:** Usar um objeto em movimento para revelar a próxima cena.
- **Luma Transition:** transição baseada na luminosidade dos pixels.  
  **Caso de uso:** Revelar uma cena por meio de regiões claras ou escuras de uma textura.
- **Morph Transition:** transformação gradual entre duas imagens.  
  **Caso de uso:** Conectar tomadas visualmente parecidas ou suavizar pequenas descontinuidades quando apropriado.
- **Seamless Transition:** transição que busca continuidade visual entre cenas.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, a câmera desliza de uma sala a outra com o corte escondido. Não vale para tomadas filmadas.  
  **Caso de uso:** Fazer a montagem parecer um movimento contínuo apesar da mudança de tomada.
- **3D Transition:** transição utilizando transformações tridimensionais.  
  **Caso de uso:** Criar passagens com profundidade em títulos e apresentações.
- **Custom Transition:** criação de transições personalizadas com efeitos, máscaras e keyframes.  
  **Cobertura parcial no ClipForge.** A Edição deixa escolher tipo, duração e curva da transição. Não dá para criar uma nova com máscaras e pontos-chave.  
  **Caso de uso:** Construir uma transição própria que combine com o movimento e a linguagem do vídeo.

# **7. Máscaras, recortes e isolamento**

- **Rectangle Mask:** máscara retangular.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, uma região retangular recebe desfoque ou tarja. Outros efeitos não ficam presos à região.  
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
  **Cobertura parcial no ClipForge.** No anúncio vertical, a borda de uma camada pode sumir aos poucos de um lado. Não há máscara em degradê livre.  
  **Caso de uso:** Misturar duas imagens suavemente ou escurecer parte de um quadro.
- **Radial Gradient Mask:** máscara com transparência gradual radial.  
  **Cobertura parcial no ClipForge.** A vinheta do anúncio vertical escurece as bordas com suavidade. O centro e o tamanho não são ajustáveis.  
  **Caso de uso:** Criar um foco suave em uma região central sem afetar bruscamente as bordas.
- **Mask Feather:** suavização das bordas da máscara.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Borda suave nas camadas do anúncio.  
  **Caso de uso:** Evitar que o recorte apresente bordas duras e artificiais.
- **Mask Expansion:** expansão ou contração da área mascarada.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, dá para apertar a borda do recorte da pessoa. Não há margem para outras áreas.  
  **Caso de uso:** Incluir uma margem ao redor de um rosto censurado ou corrigir bordas do recorte.
- **Mask Opacity:** controle da intensidade da máscara.  
  **Caso de uso:** Controlar quanto do efeito localizado deve aparecer.
- **Mask Inversion:** inversão da região selecionada.  
  **Caso de uso:** Aplicar uma correção a todo o fundo, preservando o objeto selecionado.
- **Mask Tracking:** movimentação automática da máscara acompanhando um objeto.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, o desfoque anda por pontos postos à mão. Ele não segue o objeto sozinho.  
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
  **Cobertura parcial no ClipForge.** O anúncio vertical recorta pessoas automaticamente e as põe sobre outra imagem. Não há recorte manual nem de objetos.  
  **Caso de uso:** Isolar um personagem que passa na frente de gráficos ou efeitos.
- **AI Rotoscoping:** isolamento automatizado de pessoas e objetos.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Recorte automático de pessoa com RVM.  
  **Caso de uso:** Separar pessoas do fundo com menos trabalho manual quadro a quadro.
- **Background Removal:** remoção automática do fundo.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Recorte sem fundo, sem chroma key.  
  **Caso de uso:** Produzir vídeos de apresentadores sobre fundos transparentes sem chroma key.
- **Background Replacement:** substituição do cenário original.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Pessoa sobre site, imagem ou sala 3D.  
  **Caso de uso:** Inserir o apresentador em um ambiente visual diferente do original.
- **Garbage Matte:** remoção de regiões indesejadas ao redor do elemento principal.  
  **Caso de uso:** Excluir suportes, equipamentos ou áreas externas ao recorte principal.
- **Spill Suppression:** remoção de reflexos da cor utilizada no chroma key.  
  **Caso de uso:** Remover reflexos verdes ou azuis na pele e nas roupas após o recorte.
- **Edge Refinement:** refinamento das extremidades do recorte.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Níveis da borda que tiram o halo do recorte.  
  **Caso de uso:** Melhorar contornos serrilhados ou halos artificiais na composição.
- **Hair Masking:** isolamento detalhado de cabelos e fios.  
  **Cobertura parcial no ClipForge.** O recorte de pessoa do anúncio vertical tem borda semitransparente. Não há ajuste próprio para fios de cabelo.  
  **Caso de uso:** Preservar fios finos de cabelo ao trocar o cenário.
- **Alpha Matte:** utilização da transparência de uma camada como máscara.  
  **Caso de uso:** Usar a silhueta de um texto para revelar um vídeo dentro dele.
- **Luma Matte:** utilização da luminosidade de uma camada como máscara.  
  **Caso de uso:** Revelar uma camada seguindo a luminosidade de uma textura animada.
- **Depth Mask:** isolamento baseado na profundidade estimada da cena.  
  **Caso de uso:** Aplicar desfoque ou correção apenas ao primeiro plano ou fundo.
- **Semantic Segmentation:** separação de elementos por categorias semânticas, como pessoa, céu e vegetação.&#x20;  
  **Cobertura parcial no ClipForge.** O programa separa pessoa e fundo. Céu, vegetação e outras categorias não.  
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
  **Cobertura parcial no ClipForge.** O rosto achado orienta o recorte vertical na Edição e no anúncio, com conferência da pessoa. A censura precisa ser marcada à mão.  
  **Caso de uso:** Localizar rostos para orientar cortes, enquadramento ou censura.
- **Face Tracking:** acompanhamento da posição de rostos.  
  **Cobertura parcial no ClipForge.** A Skill de Anúncios verticais relocaliza o rosto periodicamente em bruto longo.  
  **Caso de uso:** Manter um rosto centralizado durante uma conversão para vídeo vertical.
- **Facial Landmark Tracking:** rastreamento de olhos, boca, nariz e outros pontos faciais.  
  **Caso de uso:** Posicionar efeitos próximos aos olhos ou boca de forma consistente.
- **Eye Tracking:** acompanhamento da posição dos olhos.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a direção do olhar é medida para escolher tomadas. Nenhum efeito acompanha os olhos.  
  **Caso de uso:** Acompanhar a região ocular para efeitos ou análise de enquadramento.
- **Body Tracking:** acompanhamento da movimentação corporal.  
  **Caso de uso:** Acompanhar uma pessoa inteira para manter gráficos próximos ao corpo.
- **Pose Estimation:** identificação da posição das articulações.  
  **Caso de uso:** Animar um personagem digital com base nos movimentos de uma pessoa.
- **Hand Tracking:** rastreamento das mãos.  
  **Caso de uso:** Destacar gestos ou inserir um gráfico próximo às mãos em um tutorial.
- **Multi-object Tracking:** rastreamento simultâneo de múltiplos objetos.  
  **Caso de uso:** Acompanhar vários participantes de um evento sem confundir suas trajetórias.
- **Object Re-identification:** recuperação da identidade de um objeto após desaparecer temporariamente.  
  **Cobertura parcial no ClipForge.** O recorte que segue a pessoa volta a achá-la quando ela reaparece parecida. Só vale para pessoas.  
  **Caso de uso:** Retomar o acompanhamento do mesmo objeto após uma obstrução ou saída temporária.
- **Camera Tracking:** reconstrução da movimentação da câmera.  
  **Caso de uso:** Fazer elementos inseridos acompanharem os movimentos da filmagem.
- **3D Camera Tracking:** estimativa da movimentação da câmera em espaço tridimensional.  
  **Vale incluir:** a câmera de um vídeo filmado recuperada no Blender, de graça, com conferência manual em cada tomada; por comando, sem abrir a tela, não confirmado.  
  **Caso de uso:** Posicionar objetos virtuais no espaço de uma cena real com perspectiva coerente.
- **Surface Tracking:** acompanhamento de superfícies deformáveis.  
  **Caso de uso:** Aplicar gráficos a roupas ou outras superfícies que mudam de forma.
- **Motion Tracking:** acompanhamento da movimentação visual.  
  **Caso de uso:** Sincronizar textos e efeitos com o deslocamento de elementos filmados.
- **Motion Prediction:** estimativa da posição futura de um objeto.  
  **Caso de uso:** Antecipar deslocamentos curtos para manter o assunto no quadro com fluidez.
- **Occlusion Handling:** tratamento de situações em que o objeto fica encoberto.  
  **Cobertura parcial no ClipForge.** O recorte que segue a pessoa aguenta falhas curtas e avisa quando a perde. Só vale para pessoas.  
  **Caso de uso:** Evitar perder o rastreamento quando um objeto passa atrás de outro.
- **Tracking Data Export:** exportação dos dados de rastreamento.  
  **Cobertura parcial no ClipForge.** O caminho calculado para seguir a pessoa sai num relatório que a Edição reutiliza. Não há arquivo para outros programas.  
  **Caso de uso:** Reutilizar trajetórias calculadas em outro software ou etapa de processamento.
- **Tracking Attachment:** vinculação de textos, imagens ou efeitos ao objeto rastreado.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, marcas acompanham um site gravado que rola. Não seguem objetos filmados.  
  **Caso de uso:** Fazer nomes, setas ou desfoques acompanharem um objeto automaticamente.
- **Active Speaker Detection:** identificação da pessoa que está falando.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, o mapa de vozes separa quem fala por volume ou altura da voz. Não diz sozinho qual rosto está falando.  
  **Caso de uso:** Identificar quem deve receber destaque visual em uma conversa.
- **Speaker-following Camera:** reenquadramento orientado pelo falante ativo.  
  **Caso de uso:** Alternar ou mover o enquadramento para a pessoa que está falando.
- **Automatic Censor Tracking:** acompanhamento automático de elementos que precisam ser censurados.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, desfoque e tarja acompanham por pontos postos à mão. O acompanhamento não é automático.  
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
  **Cobertura parcial no ClipForge.** Só o estúdio de pixel art treme a tela inteira. Não vale para vídeo filmado.  
  **Vale incluir:** a câmera na mão, com o balanço de quem anda, e o tranco no instante de uma batida (Cinema 4D, Unity Cinemachine).  
  **Caso de uso:** Adicionar impacto a uma ação ou simular uma gravação instável intencionalmente.
- **Dolly Zoom:** simulação ou criação de alterações combinadas de perspectiva e distância focal.  
  **Caso de uso:** Criar uma sensação de estranhamento ou tensão pela mudança de perspectiva aparente.
- **Parallax Effect:** simulação de profundidade pela movimentação independente de camadas.  
  **Cobertura parcial no ClipForge.** As cenas em perspectiva do motor têm profundidade quando a câmera anda. Não separa planos de uma foto.  
  **Caso de uso:** Dar profundidade a uma imagem estática separando fundo e primeiro plano.

# **10. Correção de cor — Color Correction**

- **Highlights:** ajuste das regiões mais iluminadas.  
  **Caso de uso:** Recuperar detalhes de nuvens, janelas ou reflexos quando o material permite.
- **Shadows:** ajuste das regiões escuras.  
  **Caso de uso:** Revelar detalhes em roupas escuras ou regiões pouco iluminadas.
- **Whites:** controle dos tons próximos ao branco.  
  **Caso de uso:** Ajustar o ponto branco para dar brilho sem perder informação desnecessariamente.
- **Blacks:** controle dos tons próximos ao preto.  
  **Caso de uso:** Ajustar o ponto preto para obter profundidade sem esmagar sombras.
- **White Balance:** neutralização das dominantes de cor.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Temperatura e matiz no anúncio, com medida do branco na revisão.  
  **Caso de uso:** Fazer objetos neutros parecerem neutros e manter cores consistentes.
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
  **Cobertura parcial no ClipForge.** O anúncio vertical avisa quando a cor de um trecho destoa. A correção é manual.  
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
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. HDR do celular convertido para SDR no anúncio.  
  **Caso de uso:** Preservar a aparência de altas luzes ao converter HDR para SDR.
- **Color Space Transform:** conversão entre espaços de cor.  
  **Cobertura parcial no ClipForge.** O anúncio vertical converte HDR de celular para a cor comum. Gravação em Log não é convertida.  
  **Caso de uso:** Converter material Log ou de outra câmera para um espaço de trabalho comum.

# **11. Estilização de cor — Color Grading**

- **LUTs:** aplicação de tabelas de transformação de cores.  
  **Caso de uso:** Aplicar uma transformação cromática padronizada a várias tomadas.
- **Technical LUTs:** conversão técnica entre perfis e espaços de cor.  
  **Caso de uso:** Converter uma gravação Log para um espaço de cor de visualização adequado.
- **Creative LUTs:** aplicação de estilos cromáticos.  
  **Caso de uso:** Aplicar rapidamente uma estética de marca ou referência visual.
- **Cinematic Grading:** construção de estilos visuais cinematográficos.  
  **Cobertura parcial no ClipForge.** O anúncio vertical tem um visual escuro pronto e ajustes por cima. Não há outros estilos.  
  **Caso de uso:** Construir uma atmosfera visual coerente com o gênero e a narrativa.
- **Teal and Orange:** estilização baseada em contraste entre tons azulados e alaranjados.  
  **Caso de uso:** Separar visualmente tons de pele quentes de cenários frios.
- **Film Emulation:** simulação das características cromáticas de películas.  
  **Caso de uso:** Reproduzir a aparência de filmes analógicos em gravações digitais.
- **Bleach Bypass:** simulação de contraste elevado e baixa saturação.  
  **Caso de uso:** Criar uma aparência áspera, dramática ou industrial.
- **Sepia:** aplicação de tonalidades amarronzadas.  
  **Caso de uso:** Evocar fotografias antigas ou lembranças históricas.
- **Duotone:** estilização utilizando duas cores predominantes.  
  **Caso de uso:** Construir peças gráficas com uma paleta reduzida e identidade forte.
- **Color Isolation:** preservação seletiva de determinadas cores.  
  **Caso de uso:** Destacar um objeto colorido em um cenário dessaturado.
- **Split Toning:** aplicação de tonalidades diferentes em sombras e realces.  
  **Caso de uso:** Criar atmosferas contrastantes, como sombras frias e luzes quentes.
- **Halation:** simulação de dispersão luminosa nas áreas de alto brilho.  
  **Caso de uso:** Reproduzir halos luminosos característicos de certas películas.
- **Film Grain:** simulação de granulação de película.  
  **Cobertura parcial no ClipForge.** O motor de animação põe grão ajustável. A Edição não.  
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
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Pretos e brancos estourados por trecho, na revisão do anúncio.  
  **Caso de uso:** Detectar detalhes potencialmente perdidos por pretos esmagados ou brancos estourados.
- **Focus Peaking:** destaque das regiões com maior nitidez aparente.  
  **Caso de uso:** Identificar regiões aparentemente nítidas ao conferir o foco.
- **Pixel Inspector:** inspeção dos valores individuais dos pixels.  
  **Caso de uso:** Verificar valores precisos de cor ou luminosidade de uma região.
- **Split View:** comparação simultânea entre versões.  
  **Cobertura parcial no ClipForge.** Prévia põe a composição e a referência lado a lado no mesmo quadro de saída.  
  **Caso de uso:** Comparar duas correções ou tomadas lado a lado.
- **Gamut Warning:** identificação de cores fora do espaço cromático de destino.&#x20;  
  **Caso de uso:** Detectar cores que podem ser alteradas ou cortadas na conversão para o formato de entrega.

  [image](https://www.google.com/s2/favicons?domain=https://www.blackmagicdesign.com\&sz=32)

  Blackmagic Design+1



# **13. Efeitos visuais — VFX**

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
  **Cobertura parcial no ClipForge.** No anúncio vertical, rostos e placas podem ser escondidos com desfoque ou tarja. Não há efeito de mosaico.  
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
  **Cobertura parcial no ClipForge.** O estúdio de pixel art desenha fachos de luz e raios de sol. Não vale para vídeo filmado.  
  **Caso de uso:** Reforçar visualmente a presença de luz atravessando um ambiente.
- **Inner Shadow:** geração de sombras internas.  
  **Caso de uso:** Dar profundidade interna a botões, formas ou títulos.
- **Outer Glow:** brilho externo.  
  **Caso de uso:** Destacar um objeto ou texto luminoso sobre um fundo escuro.
- **Inner Glow:** brilho interno.  
  **Caso de uso:** Simular iluminação nas bordas internas de formas.
- **Chromatic Aberration:** separação cromática simulando imperfeições ópticas.  
  **Caso de uso:** Criar uma aparência óptica imperfeita ou estilizada.
- **RGB Split:** deslocamento independente dos canais de cor.  
  **Cobertura parcial no ClipForge.** O glitch do anúncio vertical já desloca as cores. A força não é ajustável.  
  **Caso de uso:** Simular interferências digitais ou enfatizar um impacto visual.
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
  **Cobertura parcial no ClipForge.** O motor de animação põe grão ajustável. A Edição não.  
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
  **Cobertura parcial no ClipForge.** Na animação, uma imagem semitransparente pode ficar sobre outra. Não há mistura própria para esse efeito.  
  **Caso de uso:** Combinar um retrato e uma paisagem em uma composição artística.
- **Strobe:** alternância rápida de estados visuais.  
  **Vale incluir:** o piscar só de um elemento, e não da imagem toda (Cavalry, Apple Motion).  
  **Caso de uso:** Criar um efeito rítmico de flashes, com moderação para evitar desconforto e riscos de fotossensibilidade.
- **Flicker:** variação intermitente de luminosidade.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, uma lâmpada pode piscar. Não vale para vídeo já gravado.  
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
  **Cobertura parcial no ClipForge.** No Cenário 3D, a tela de um aparelho faz parte da sala renderizada. Não há reflexo para uma tela posta sobre filmagem.  
  **Caso de uso:** Integrar uma tela virtual ao ambiente adicionando reflexos coerentes.
- **Artificial Relighting:** alteração simulada da iluminação da cena.  
  **Cobertura parcial no ClipForge.** A pessoa filmada pode acompanhar a luz da sala do Cenário 3D. Não há troca de luz numa filmagem comum.  
  **Caso de uso:** Ajustar a direção ou aparência da luz para integrar objetos ou melhorar a cena.

# **14. Composição visual — Compositing**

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
- **Premultiplied Alpha:** interpretação de imagens com transparência pré-multiplicada.  
  **Caso de uso:** Compor imagens cujo RGB já incorpora o alfa, evitando franjas nas bordas com interpretação correta.
- **Straight Alpha:** interpretação de transparência independente dos canais RGB.  
  **Caso de uso:** Compor imagens com cor independente do alfa, evitando halos por interpretação incorreta.
- **Merge:** combinação de múltiplas fontes visuais.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Primeiro plano sobre outro fundo.  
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
  **Cobertura parcial no ClipForge.** O Cenário 3D cria salas que não precisam ser filmadas. Não estende nem pinta um cenário real.  
  **Caso de uso:** Criar ambientes que seriam caros ou inviáveis de filmar fisicamente.
- **Reflection Compositing:** composição de reflexos.  
  **Caso de uso:** Fazer objetos digitais parecerem refletidos em superfícies reais.
- **Shadow Compositing:** integração de sombras.  
  **Cobertura parcial no ClipForge.** A pessoa filmada ganha sombra no chão da sala 3D. Um objeto virtual sobre filmagem real não.  
  **Vale incluir:** o chão invisível que só recebe a sombra do objeto 3D sobre a filmagem (Shadow Catcher, no Blender).  
  **Caso de uso:** Integrar objetos virtuais ao chão ou ao ambiente com sombras coerentes.
- **Light Wrap:** simulação da interação da iluminação do fundo com as bordas do objeto.  
  **Caso de uso:** Suavizar as bordas de um personagem recortado para que a luz pareça vir do novo fundo.
- **Depth Compositing:** composição baseada em informações de profundidade.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, um móvel pode ficar na frente da pessoa. Não calcula distância numa filmagem.  
  **Caso de uso:** Determinar quais elementos ficam à frente ou atrás com base em distância.
- **Multi-pass Compositing:** combinação de diferentes passes de renderização.  
  **Vale incluir:** o render 3D separado em luz, sombra e cor, para acertar sem renderizar de novo (Blender).  
  **Caso de uso:** Ajustar sombras, reflexos e iluminação separadamente após renderizar uma cena 3D.

# **15. Textos e tipografia**

- **Kerning:** ajuste do espaçamento entre pares de caracteres.  
  **Caso de uso:** Corrigir espaços visualmente irregulares entre letras específicas de um título.
- **Leading:** ajuste do espaçamento entre linhas.  
  **Caso de uso:** Evitar que linhas de um texto fiquem apertadas ou excessivamente afastadas.
- **Baseline Shift:** deslocamento vertical dos caracteres.  
  **Cobertura parcial no ClipForge.** As fórmulas da animação aceitam números elevados e rebaixados. Os outros textos não.  
  **Caso de uso:** Posicionar sobrescritos, subscritos ou caracteres em alturas específicas.
- **Text Justification:** justificação do texto.  
  **Caso de uso:** Criar blocos de texto com margens alinhadas quando apropriado.
- **Text Gradient:** aplicação de degradês.  
  **Caso de uso:** Criar uma aparência metálica, luminosa ou colorida em títulos.
- **Text on Path:** posicionamento de texto ao longo de uma trajetória.  
  **Caso de uso:** Posicionar textos ao redor de um círculo ou seguindo um objeto curvo.
- **Text Warp:** deformação do texto.  
  **Caso de uso:** Criar títulos estilizados que acompanham uma superfície deformada.
- **3D Text:** criação de texto tridimensional.  
  **Vale incluir:** o texto com volume e quina arredondada feito no Blender, por código.  
  **Caso de uso:** Produzir títulos com volume para aberturas ou apresentações.
- **Text Extrusion:** adição de profundidade ao texto.  
  **Caso de uso:** Dar espessura visual a letras para integrar iluminação e perspectiva.
- **Line Animation:** animação individual de linhas.  
  **Cobertura parcial no ClipForge.** Na animação, uma sigla se abre linha por linha. Na Edição, cada linha precisa ser um título separado.  
  **Vale incluir:** o traço que aparece sozinho dentro da cena 3D (Build, no Blender).  
  **Caso de uso:** Apresentar frases em etapas para facilitar a leitura.
- **Rolling Credits:** animação de créditos.  
  **Caso de uso:** Apresentar nomes e créditos de uma produção de maneira organizada.
- **Lower Thirds:** identificação visual de pessoas ou informações na parte inferior da tela.  
  **Cobertura parcial no ClipForge.** Um título com tempo próprio pode mostrar nome e cargo. Não há modelo pronto para isso.  
  **Caso de uso:** Identificar entrevistados, cargos, locais ou outras informações sem interromper a imagem.

# **16. Legendas e transcrição**

- **Sentence-level Timing:** sincronização por sentenças.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Uma legenda por frase no anúncio, no tempo da fala.  
  **Caso de uso:** Exibir frases completas no momento em que são pronunciadas.
- **Character-level Timing:** sincronização individual de caracteres.  
  **Caso de uso:** Sincronizar animações de letras ou sistemas de escrita que exigem granularidade por caractere.
- **Speaker Diarization:** separação da transcrição por falante.  
  **Cobertura parcial no ClipForge.** O anúncio vertical separa duas vozes por volume ou altura. Não separa vários participantes na transcrição do projeto.  
  **Caso de uso:** Separar falas de participantes de uma entrevista sem exigir seus nomes.
- **Speaker Identification:** associação de falas a identidades conhecidas.  
  **Caso de uso:** Associar falas a participantes previamente conhecidos, quando houver base confiável para isso.
- **Language Detection:** identificação automática do idioma.  
  **Cobertura parcial no ClipForge.** O programa de transcrição sabe achar o idioma. O aplicativo usa o idioma que está na configuração.  
  **Caso de uso:** Selecionar o modelo de transcrição e a configuração de legendas adequados ao idioma.
- **Subtitle Translation:** tradução de legendas.  
  **Caso de uso:** Tornar um vídeo compreensível para espectadores de outros idiomas.
- **Bilingual Captions:** exibição simultânea de legendas em dois idiomas.  
  **Caso de uso:** Atender simultaneamente públicos de duas línguas ou criar conteúdo educacional.
- **Forced Alignment:** alinhamento temporal entre uma transcrição existente e o áudio.  
  **Cobertura parcial no ClipForge.** Um texto corrigido herda os tempos das palavras ouvidas. Não alinha um roteiro inteiro à gravação.  
  **Caso de uso:** Corrigir os timestamps de um roteiro já existente usando a gravação real.
- **Keyword Coloring:** aplicação de cores específicas a palavras-chave.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Cor própria para a palavra-chave; problema e solução em cores diferentes.  
  **Caso de uso:** Diferenciar termos importantes ou categorias por cores específicas.
- **Emoji Insertion:** inserção de emojis associados ao conteúdo.  
  **Caso de uso:** Reforçar um significado ou tom de forma visual quando isso beneficia a comunicação.
- **Automatic Line Breaking:** quebra automática de linhas.  
  **Cobertura parcial no ClipForge.** A revisão de legibilidade propõe quebras editáveis no cue selecionado e mostra uma comparação visual, preservando texto e sincronização.  
  **Caso de uso:** Distribuir frases em linhas legíveis sem separar unidades de sentido desnecessariamente.
- **Punctuation Restoration:** restauração automática da pontuação.  
  **Caso de uso:** Transformar uma transcrição bruta em texto mais compreensível.
- **Profanity Filtering:** filtragem ou censura de palavras.  
  **Caso de uso:** Adequar a versão publicada a regras editoriais ou de audiência, mantendo a coerência com o áudio.
- **Collision Avoidance:** reposicionamento para evitar sobreposição com elementos visuais.  
  **Cobertura parcial no ClipForge.** A Edição sugere outra posição quando a legenda bate num título ou nos botões do Reels. Rostos são conferidos só no anúncio vertical, e gráficos, só na animação.  
  **Caso de uso:** Evitar que legendas escondam rostos, gráficos ou outros textos relevantes.
- **Closed Captions:** legendas que podem ser ativadas ou desativadas pelo espectador.  
  **Caso de uso:** Permitir que o público escolha se deseja visualizar as legendas.
- **Subtitle Import:** importação de arquivos de legenda.  
  **Caso de uso:** Reaproveitar transcrições ou traduções produzidas em outros sistemas.
- **Subtitle Export:** exportação em formatos como SRT, VTT, ASS e TTML.  
  **Cobertura parcial no ClipForge.** A transcrição grava um arquivo SRT na pasta do projeto. Não há exportação pela tela nem outros formatos.  
  **Caso de uso:** Entregar legendas editáveis e compatíveis com diferentes plataformas.
- **Transcript Search:** pesquisa por palavras na transcrição.  
  **Caso de uso:** Encontrar uma frase ou assunto sem assistir a todo o material.

  [image](https://www.google.com/s2/favicons?domain=https://www.adobe.com\&sz=32)

  Adobe+2



# **17. Edição e manipulação de áudio**

- **Audio Mixer:** controle centralizado de múltiplas fontes sonoras.  
  **Cobertura parcial no ClipForge.** Mixagem da sequência com ganho, balanço e silêncio por faixa.  
  **Caso de uso:** Equilibrar todas as fontes sonoras e conferir seus níveis em um único local.
- **Mono Conversion:** conversão para áudio mono.  
  **Caso de uso:** Centralizar uma fala ou preparar uma faixa compatível com saída mono.
- **Channel Mapping:** associação de canais de entrada e saída.  
  **Caso de uso:** Direcionar microfones ou canais específicos para as saídas corretas.
- **Audio Crossfade:** transição gradual entre dois áudios.  
  **Cobertura parcial no ClipForge.** Cada trecho tem entrada e saída suaves, sem estalo. Os dois sons ainda não se cruzam sozinhos.  
  **Caso de uso:** Unir trechos sonoros evitando estalos e mudanças perceptíveis.
- **Audio Automation:** registro e reprodução de alterações de parâmetros ao longo do tempo.  
  **Cobertura parcial no ClipForge.** A automação da sequência cobre ganho e balanço.  
  **Caso de uso:** Registrar ajustes de mixagem que devem variar ao longo da cena.
- **Peak Normalization:** normalização baseada nos picos.  
  **Caso de uso:** Ajustar o pico máximo de um clipe sem necessariamente uniformizar o volume percebido.
- **Automatic Gain Control:** controle automático de ganho.  
  **Caso de uso:** Compensar mudanças de intensidade na voz durante uma gravação.
- **Audio Synchronization:** sincronização entre arquivos de áudio e vídeo.  
  **Cobertura parcial no ClipForge.** O anúncio vertical calcula quanto deslocar cada gravação pelo som. A troca pelo microfone externo é feita à mão.  
  **Caso de uso:** Alinhar o áudio capturado por um microfone externo com a câmera.
- **Waveform Synchronization:** sincronização por comparação das ondas sonoras.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Deslocamento achado pela semelhança do som.  
  **Caso de uso:** Sincronizar gravações simultâneas que compartilham sons identificáveis.
- **Timecode Synchronization:** sincronização por códigos temporais.  
  **Caso de uso:** Alinhar múltiplos equipamentos usando códigos temporais compatíveis.
- **Voice-over Recording:** gravação de narração diretamente na timeline.  
  **Caso de uso:** Gravar uma narração enquanto se observa a montagem.
- **Audio Replacement:** substituição do áudio original.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, a voz pode vir de uma gravação e a imagem de outra. A Edição não troca o som do original.  
  **Caso de uso:** Trocar um áudio de baixa qualidade por uma gravação melhor.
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
  **Cobertura parcial no ClipForge.** O estúdio de pixel art abafa a voz conforme a distância. A Edição não tem o controle.  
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
- **Expander:** ampliação da faixa dinâmica.  
  **Caso de uso:** Aumentar a separação entre fala e ruído de baixo nível.
- **Noise Gate:** atenuação de sinais abaixo de determinado limite.  
  **Cobertura parcial no ClipForge.** O anúncio vertical aplica um gate leve sozinho. Não há controle na Edição.  
  **Caso de uso:** Atenuar o ruído ambiente entre falas sem eliminar palavras importantes.
- **De-noise:** redução de ruído de fundo.  
  **Cobertura parcial no ClipForge.** O tratamento de voz reduz até 18 dB do ruído contínuo, e o limpador de voz, opcional, tira mais. Só vale para a voz da sequência.  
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
  **Cobertura parcial no ClipForge.** Corte de graves, redução de ruído e limpador de voz, que separa a fala do resto. Não há tratamento próprio para rajadas.  
  **Caso de uso:** Melhorar gravações externas afetadas por rajadas de vento.
- **Breath Reduction:** redução dos sons de respiração.  
  **Caso de uso:** Suavizar respirações excessivamente altas em uma narração.
- **Plosive Removal:** redução de impactos sonoros provocados por consoantes.  
  **Caso de uso:** Reduzir impactos de ar em sons como P e B capturados pelo microfone.
- **Voice Isolation:** isolamento da voz.  
  **Cobertura parcial no ClipForge.** O limpador de voz da Edição separa a fala do barulho. Com muita gente falando em volta, pode comer palavras.  
  **Caso de uso:** Destacar a fala em gravações com música ou outros sons concorrentes.
- **Dialogue Enhancement:** melhoria da inteligibilidade das falas.  
  **Cobertura parcial no ClipForge.** Tratamento de voz da Edição, com limpador opcional e escuta de antes e depois. Não recupera fala coberta por outras vozes.  
  **Caso de uso:** Tornar diálogos mais compreensíveis em gravações difíceis.
- **Spectral Repair:** correção de regiões específicas do espectro sonoro.  
  **Caso de uso:** Remover um ruído localizado no tempo e na frequência sem afetar toda a faixa.
- **Audio Restoration:** recuperação de gravações degradadas.  
  **Cobertura parcial no ClipForge.** Tratamento de voz: graves, ruído, limpador, tom, «s» e compressão. Não há conserto de som estourado, estalos, zumbido nem eco.  
  **Caso de uso:** Recuperar entrevistas, registros históricos ou áudios com vários defeitos.
- **Dereverberation:** redução da ambiência acústica capturada.  
  **Caso de uso:** Reduzir o som refletido de salas grandes ou ambientes pouco tratados.
- **Dialogue Leveling:** uniformização do volume das falas.  
  **Cobertura parcial no ClipForge.** O anúncio vertical iguala o volume da fala de cada trecho. A Edição não iguala os participantes sozinha.  
  **Caso de uso:** Compensar diferenças de volume entre participantes de um podcast.
- **Source Separation:** separação de fontes sonoras presentes em uma mesma gravação.  
  **Caso de uso:** Obter componentes separados, como voz, música e bateria, para tratamento independente.
- **Vocal Removal:** remoção ou atenuação de vocais.  
  **Caso de uso:** Criar uma versão instrumental estimada ou reduzir a voz de uma música.
- **Instrument Isolation:** isolamento de instrumentos.  
  **Caso de uso:** Isolar um instrumento para análise, edição ou remix autorizado.
- **Reverb:** simulação de reverberação.  
  **Cobertura parcial no ClipForge.** O estúdio de pixel art põe a voz e os efeitos dentro de um lugar com eco. A Edição não tem.  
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
  **Cobertura parcial no ClipForge.** O programa mede o andamento e a virada da música. Não mostra cada batida.  
  **Caso de uso:** Localizar batidas para posicionar cortes ou mudanças visuais no ritmo da música.
- **BPM Detection:** identificação do andamento musical.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Andamento medido em cada faixa do catálogo.  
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
  **Cobertura parcial no ClipForge.** No anúncio vertical, a virada da música cai na palavra escolhida. Cortes e transições não acompanham as batidas.  
  **Caso de uso:** Sincronizar cortes e transições com uma música sem alinhar cada evento manualmente.
- **Audio-reactive Animation:** animações controladas por propriedades do áudio.  
  **Vale incluir:** o volume ou uma faixa do som movendo qualquer coisa da cena 3D (Blender 5.2, a versão instalada).  
  **Caso de uso:** Fazer um gráfico pulsar de acordo com graves ou batidas.
- **Audio-driven Keyframes:** geração de keyframes a partir de sinais sonoros.  
  **Caso de uso:** Converter a amplitude do áudio em controle de escala, opacidade ou outros parâmetros.
- **Music Remix:** adaptação da duração de uma música preservando sua estrutura.  
  **Cobertura parcial no ClipForge.** Uma música gerada pelo próprio programa pode ser refeita em outra duração. Músicas prontas não.  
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
- **Phase Meter:** análise das relações de fase entre canais.  
  **Caso de uso:** Detectar possíveis cancelamentos ou incompatibilidade entre os canais estéreo.
- **Dynamic Range Analysis:** análise da faixa dinâmica.  
  **Caso de uso:** Avaliar se a gravação alterna entre níveis confortáveis ou excessivamente variáveis.
- **Audio/Video Drift Detection:** identificação de perda progressiva de sincronização.  
  **Cobertura parcial no ClipForge.** QC confere o mapeamento temporal da fonte e a diferença de início e duração dos streams.  
  **Caso de uso:** Detectar quando áudio e vídeo começam sincronizados, mas se afastam progressivamente.

# **20. Design gráfico e elementos visuais**

- **Shape Layers:** criação de formas vetoriais.  
  **Cobertura parcial no ClipForge.** Há retângulos no carrossel e retângulos, linhas e setas na animação. Faltam formas livres.  
  **Caso de uso:** Criar gráficos escaláveis para títulos, interfaces e elementos de marca.
- **Ellipse Tool:** criação de círculos e elipses.  
  **Cobertura parcial no ClipForge.** A animação tem anel de progresso e círculo desenhado à mão. Não há círculo ou elipse livre.  
  **Caso de uso:** Criar indicadores circulares, marcadores ou elementos decorativos.
- **Polygon Tool:** criação de polígonos.  
  **Caso de uso:** Produzir formas geométricas para identidades visuais e animações.
- **Pen Tool:** criação de formas e trajetórias personalizadas.  
  **Cobertura parcial no ClipForge.** A animação desenha uma linha por pontos informados. Não há caneta na tela nem forma fechada.  
  **Caso de uso:** Desenhar contornos personalizados, ícones ou linhas de movimento.
- **Path Editing:** manipulação de trajetórias vetoriais.  
  **Caso de uso:** Refinar curvas e pontos de uma forma depois de criá-la.
- **Gradient Fill:** preenchimento por degradê.  
  **Caso de uso:** Criar transições suaves de cor em cartões ou fundos.
- **Boolean Operations:** união, interseção e subtração entre formas.  
  **Caso de uso:** Combinar formas simples para construir símbolos mais complexos.
- **Path Repeater:** repetição automática de formas.  
  **Cobertura parcial no ClipForge.** Na animação, um desenho se repete em linha, grade, círculo, espalhado ou por um caminho, cada cópia no seu tempo. A Edição não tem isso.  
  **Caso de uso:** Gerar padrões ou sequências de elementos sem duplicação manual.
- **Stickers:** inserção de adesivos gráficos.  
  **Cobertura parcial no ClipForge.** A animação tem um mascote que reage no canto. Não há coleção de adesivos.  
  **Caso de uso:** Adicionar reações ou elementos informais que reforcem a mensagem.
- **Timers:** criação de temporizadores.  
  **Cobertura parcial no ClipForge.** Um número animado pode contar de um valor a outro. Não há relógio com minutos e segundos.  
  **Caso de uso:** Exibir tempo transcorrido ou restante em desafios e tutoriais.
- **Countdowns:** criação de contagens regressivas.  
  **Cobertura parcial no ClipForge.** A animação tem um modelo de lista do 5 ao 1 e um número que desce até zero. Não há relógio de contagem regressiva.  
  **Caso de uso:** Criar expectativa para o início de um evento ou revelação.
- **Audio Visualizer:** representação visual do áudio.  
  **Caso de uso:** Transformar áudio em movimento visual para podcasts ou músicas.
- **Waveform Visualization:** renderização gráfica da onda sonora.  
  **Caso de uso:** Mostrar visualmente a fala ou intensidade sonora de uma gravação.
- **Spectrum Visualization:** representação animada das frequências.  
  **Caso de uso:** Criar barras animadas que respondem às frequências de uma música.
- **Logo Animation:** animação de logotipos.  
  **Cobertura parcial no ClipForge.** O anúncio vertical mostra o logotipo num lampejo, e a animação termina com ele parado. Não há animação própria do logotipo.  
  **Vale incluir:** o logotipo em desenho vetorial com volume, girando em 3D (Blender).  
  **Caso de uso:** Criar uma assinatura visual animada para uma marca.
- **Outro Templates:** criação e reutilização de encerramentos.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Encerramento da marca repetido em cada vídeo.  
  **Caso de uso:** Padronizar encerramentos e chamadas finais em diferentes publicações.

# **21. Motion Graphics e simulações**

- **Particle Physics:** aplicação de comportamentos físicos às partículas.  
  **Caso de uso:** Criar partículas com movimentos coerentes com forças e interações físicas.
- **Gravity Simulation:** simulação de gravidade.  
  **Vale incluir:** a queda de qualquer objeto, e não só de partículas: título, moeda ou caixa que cai e empilha, em 2D ou em 3D (Cavalry, Apple Motion, Blender).  
  **Caso de uso:** Simular elementos caindo naturalmente em uma cena.
- **Collision Simulation:** simulação de colisões.  
  **Vale incluir:** a batida entre objetos inteiros, em 2D ou em 3D, com o resultado fixado para sair sempre igual (Cavalry, Apple Motion, Blender).  
  **Caso de uso:** Fazer partículas ou objetos reagirem ao contato com superfícies.
- **Wind Simulation:** simulação de vento.  
  **Cobertura parcial no ClipForge.** O estúdio de pixel art tem rajada de vento e chuva inclinada. Não move folhas ou fumaça em vídeo filmado.  
  **Caso de uso:** Simular folhas, fumaça ou partículas transportadas pelo ar.
- **Turbulence:** movimentação procedural irregular.  
  **Caso de uso:** Adicionar irregularidade natural a movimentos de partículas e fluidos.
- **Fire Simulation:** simulação de fogo.  
  **Caso de uso:** Produzir chamas virtuais quando não há gravação prática disponível.
- **Smoke Simulation:** simulação de fumaça.  
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.  
  **Caso de uso:** Adicionar fumaça atmosférica ou efeitos de combustão a uma composição.
- **Rain Simulation:** simulação de chuva.  
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.  
  **Caso de uso:** Simular condições climáticas em tomadas originalmente sem chuva.
- **Snow Simulation:** simulação de neve.  
  **Caso de uso:** Adicionar precipitação de neve a uma cena de inverno.
- **Dust Particles:** geração de partículas de poeira.  
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.  
  **Caso de uso:** Criar atmosfera em cenas com luz volumétrica ou ambientes empoeirados.
- **Sparks:** geração de faíscas.  
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.  
  **Caso de uso:** Simular partículas luminosas provenientes de impactos ou soldagem.
- **Confetti:** geração de confetes.  
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. O motor de animação e a Edição não têm.  
  **Caso de uso:** Criar efeitos comemorativos em conquistas, anúncios ou eventos.
- **Fluid Simulation:** simulação do comportamento de fluidos.  
  **Vale incluir:** o líquido em 3D. É o que mais pesa: um relato de terceiro (não confirmado) fala em 40 GB de memória, e esta máquina tem 15 GB.  
  **Caso de uso:** Simular água, líquidos e interações com superfícies.
- **Shape Morphing:** transformação gradual entre formas.  
  **Cobertura parcial no ClipForge.** Na animação, só territórios de mapa mudam de forma. Ícones e formas não.  
  **Caso de uso:** Transformar um ícone em outro sem troca abrupta de formas.
- **Procedural Noise:** geração matemática de padrões.  
  **Caso de uso:** Gerar variações naturais para fundos, texturas e animações.
- **Fractal Noise:** geração de padrões complexos e orgânicos.  
  **Caso de uso:** Criar padrões semelhantes a nuvens, fumaça ou superfícies naturais.
- **Procedural Textures:** geração paramétrica de texturas.  
  **Cobertura parcial no ClipForge.** Os fundos de marca da animação são desenhados por código. Não há gerador livre de texturas.  
  **Caso de uso:** Produzir superfícies variadas sem depender de imagens de textura externas.
- **Motion Trails:** geração de rastros de movimento.  
  **Caso de uso:** Evidenciar a trajetória de um objeto ou criar efeitos luminosos de movimento.
- **Repeater:** duplicação procedural de elementos.  
  **Cobertura parcial no ClipForge.** A animação repete um ícone com posições sorteadas. Não repete outro elemento com deslocamento escolhido.  
  **Vale incluir:** cópias em grade, círculo ou sobre uma forma, com uma onda que muda só as que toca (Cinema 4D, Unreal, Blender).  
  **Caso de uso:** Criar múltiplos elementos com deslocamentos e propriedades controlados.

# **22. Ferramentas tridimensionais**

- **3D Layers:** posicionamento de camadas em espaço tridimensional.  
  **Cobertura parcial no ClipForge.** As cenas em perspectiva da animação põem objetos e personagem em profundidades diferentes. Textos e imagens soltos não.  
  **Caso de uso:** Distribuir textos e imagens em diferentes profundidades para criar perspectiva.
- **Camera Rotation:** controle da orientação da câmera.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, a câmera inclina para cima e para baixo e gira em órbita. Não vira livremente para os lados.  
  **Caso de uso:** Escolher a direção do olhar da câmera virtual.
- **Camera Depth of Field:** simulação de profundidade de campo.  
  **Vale incluir:** o foco de miniatura, em que só uma faixa fica nítida e a cena parece brinquedo.  
  **Caso de uso:** Simular foco seletivo em objetos situados a diferentes distâncias.
- **3D Object Import:** importação de modelos tridimensionais.  
  **Cobertura parcial no ClipForge.** O Cenário 3D usa modelos do catálogo dele, conferidos antes. Não importa um arquivo qualquer pela tela.  
  **Vale incluir:** o desenho técnico do fabricante (STEP). O Blender não lê sozinho; pede extensão, que a regra do projeto não aceita.  
  **Caso de uso:** Inserir produtos, personagens ou cenários modelados em 3D.
- **3D Text Extrusion:** criação de profundidade em textos.  
  **Caso de uso:** Criar títulos tridimensionais com espessura e iluminação reais na composição.
- **3D Shape Extrusion:** criação de profundidade em formas.  
  **Vale incluir:** o desenho vetorial que ganha volume e quina arredondada no Blender, por código.  
  **Caso de uso:** Transformar um logotipo vetorial em um objeto com volume.
- **Material Editing:** manipulação das propriedades dos materiais.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, pisos, paredes e alguns móveis usam materiais do catálogo. Brilho e aspereza não são ajustáveis.  
  **Vale incluir:** metal, plástico e vidro realistas. Vidro nunca foi medido aqui e pede o motor lento.  
  **Caso de uso:** Definir a aparência de superfícies, como metal, plástico ou vidro.
- **Spotlights:** fontes luminosas direcionadas.  
  **Caso de uso:** Direcionar um feixe de luz para destacar um objeto.
- **Directional Lights:** iluminação com direção uniforme.  
  **Caso de uso:** Simular luz distante, como a incidência uniforme de raios solares.
- **Reflection Rendering:** renderização de reflexos.  
  **Cobertura parcial no ClipForge.** O Cenário 3D já desenha reflexos nas salas, no rascunho e na entrega. Não há ajuste por objeto nem reflexo fora do Cenário 3D.  
  **Caso de uso:** Fazer superfícies brilhantes refletirem objetos e luzes do cenário.
- **Ambient Occlusion:** simulação do sombreamento em regiões próximas.  
  **Cobertura parcial no ClipForge.** No estúdio de pixel art, os cantos e contatos entre objetos escurecem. Não há controle disso no Cenário 3D.  
  **Caso de uso:** Reforçar a percepção de contato e profundidade entre superfícies próximas.
- **Z-Depth:** utilização de informações de distância.  
  **Vale incluir:** a distância de cada ponto gravada junto com o render 3D, para acertar foco e névoa depois (Blender).  
  **Caso de uso:** Aplicar névoa, desfoque ou composição conforme a distância dos objetos.
- **2.5D Compositing:** distribuição de camadas bidimensionais em espaço tridimensional.  
  **Caso de uso:** Criar profundidade e parallax com fotografias ou ilustrações em camadas.
- **Camera Projection:** projeção de imagens sobre superfícies 3D.  
  **Caso de uso:** Transformar fotografias de cenários em superfícies navegáveis dentro de limites.
- **3D Motion Tracking:** integração de objetos tridimensionais ao movimento de cenas reais.  
  **Vale incluir:** o rastreio a partir de um modelo 3D do objeto (GeoTracker, US$ 19,99 por mês em 24/12/2026).  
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
- **AI Super Resolution:** reconstrução estimada de detalhes durante o aumento de resolução.  
  **Caso de uso:** Gerar detalhes plausíveis durante a ampliação, sem garantir recuperação fiel do original.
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
  **Cobertura parcial no ClipForge.** Dá para clarear a imagem no anúncio vertical e na Edição. Não há tratamento próprio para gravação noturna.  
  **Caso de uso:** Melhorar a visibilidade de gravações noturnas ou subexpostas.
- **HDR Conversion:** adaptação de conteúdo para diferentes faixas dinâmicas.  
  **Cobertura parcial no ClipForge.** O anúncio vertical converte HDR para a cor comum. O caminho contrário não existe.  
  **Caso de uso:** Adaptar imagens para uma entrega com faixa dinâmica diferente, sem presumir detalhes novos reais.
- **Frame Reconstruction:** reconstrução estimada de quadros danificados ou ausentes.  
  **Caso de uso:** Preencher lacunas ou substituir quadros danificados com estimativas de movimento e imagem.

# **24. Inteligência artificial e automação de edição**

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
- **Highlight Ranking:** classificação dos momentos identificados por relevância.  
  **Cobertura parcial no ClipForge.** Ranking editorial de candidatos de corte com revisão humana.  
  **Caso de uso:** Priorizar os melhores momentos candidatos para revisão e edição.
- **Hook Detection:** identificação de possíveis ganchos narrativos.  
  **Cobertura parcial no ClipForge.** Cada trecho candidato recebe nota pela força da abertura. Não há busca só por ganchos.  
  **Caso de uso:** Encontrar aberturas capazes de introduzir uma história ou despertar curiosidade.
- **Clip Scoring:** atribuição de pontuações a trechos candidatos.  
  **Cobertura parcial no ClipForge.** Os candidatos têm pontuação editorial vinculada à análise.  
  **Caso de uso:** Comparar candidatos considerando clareza, contexto, ritmo e outros critérios editoriais.
- **Narrative Segmentation:** divisão de conteúdo em unidades narrativas.  
  **Caso de uso:** Separar histórias, argumentos ou sequências com começo e desenvolvimento identificáveis.
- **Topic Segmentation:** divisão de conteúdo por assuntos.  
  **Caso de uso:** Dividir podcasts ou aulas por mudanças de assunto para facilitar recortes.
- **Automatic Chapter Generation:** geração automática de capítulos.  
  **Cobertura parcial no ClipForge.** Na produção narrativa, os capítulos escolhidos recebem os tempos do vídeo sozinhos. O programa não acha os assuntos de um vídeo gravado.  
  **Caso de uso:** Organizar vídeos longos em capítulos navegáveis para o espectador.
- **Long-to-Short Conversion:** transformação de vídeos longos em conteúdos curtos.  
  **Cobertura parcial no ClipForge.** O fluxo transcreve mídia longa, revisa candidatos e renderiza cortes verticais aprovados.  
  **Caso de uso:** Transformar entrevistas, lives e podcasts em clipes curtos que façam sentido isoladamente.
- **Automatic B-Roll Selection:** seleção automatizada de imagens complementares.  
  **Cobertura parcial no ClipForge.** Na produção narrativa, o agente propõe imagens para cada cena, e a pessoa escolhe. Na Edição, a busca é manual.  
  **Caso de uso:** Encontrar imagens de apoio pertinentes a uma fala ou explicação.
- **Automatic B-Roll Placement:** posicionamento de imagens complementares.  
  **Cobertura parcial no ClipForge.** Na produção narrativa, a imagem aprovada entra no tempo do parágrafo dela. Na Edição, a pessoa ou o agente escolhe o lugar.  
  **Caso de uso:** Inserir imagens complementares nos momentos em que ajudam a explicar ou variar a montagem.
- **Automatic Punch In:** aplicação de aproximações com base em eventos identificados.  
  **Cobertura parcial no ClipForge.** O punch-in pode começar numa palavra escolhida. O programa não escolhe o momento sozinho.  
  **Caso de uso:** Destacar reações ou frases importantes com aproximações automáticas.
- **Intelligent Reframing:** adaptação do enquadramento ao conteúdo.  
  **Cobertura parcial no ClipForge.** O recorte vertical segue uma pessoa na Edição. Não acompanha outros elementos nem outros formatos.  
  **Caso de uso:** Manter elementos relevantes enquadrados ao mudar o formato ou acompanhar movimentos.
- **Automatic Layout Selection:** seleção de layouts conforme os elementos identificados.  
  **Caso de uso:** Escolher entre tela dividida, apresentador em destaque ou outros layouts conforme a cena.
- **Automatic Scene Composition:** composição automatizada de cenas.  
  **Caso de uso:** Organizar vídeos, textos e outros elementos automaticamente segundo regras de composição.
- **Automatic Transition Selection:** seleção contextual de transições.  
  **Caso de uso:** Escolher passagens coerentes com o ritmo e a linguagem das cenas.
- **Automatic Sound Effects Placement:** posicionamento automatizado de efeitos sonoros.  
  **Cobertura parcial no ClipForge.** No anúncio e no pixel art, o efeito cai no tempo da palavra ou da ação escolhida. O programa não escolhe os momentos sozinho.  
  **Caso de uso:** Inserir impactos, notificações ou efeitos nos momentos narrativos adequados.
- **Automatic Music Selection:** seleção de músicas com base no contexto.  
  **Cobertura parcial no ClipForge.** O catálogo guarda andamento, virada e licença de cada música. A escolha ainda é da pessoa ou do agente.  
  **Caso de uso:** Encontrar trilhas compatíveis com ritmo, atmosfera e restrições de uso do projeto.
- **Automatic Color Matching:** uniformização automática das cores.  
  **Caso de uso:** Reduzir diferenças cromáticas entre tomadas antes da revisão manual.
- **Automatic Subtitle Styling:** aplicação automatizada de estilos de legendas.  
  **Cobertura parcial no ClipForge.** O anúncio vertical mostra vários estilos de legenda no quadro do vídeo. Quem escolhe é a pessoa.  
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
- **Automatic Dubbing:** geração automatizada de dublagens.  
  **Caso de uso:** Criar versões em outros idiomas preservando a organização temporal do vídeo.
- **Lip Sync:** sincronização dos movimentos labiais com o áudio.  
  **Cobertura parcial no ClipForge.** A boca dos personagens desenhados acompanha a fala. Não vale para gente filmada.  
  **Vale incluir:** a boca feita a partir do texto e a mesma cena em dois idiomas (Moho, Cartoon Animator, Character Animator, Vyond). Em 3D, a ferramenta aberta pesquisada só reconhece bem o inglês.  
  **Caso de uso:** Ajustar movimentos labiais a uma dublagem ou narração autorizada.
- **Eye Contact Correction:** ajuste estimado da direção do olhar.  
  **Caso de uso:** Aproximar a direção aparente do olhar da câmera em uma apresentação.
- **AI Background Generation:** geração de cenários.  
  **Cobertura parcial no ClipForge.** O Cenário 3D cria salas por código para apresentadores filmados. Não gera cenário por IA.  
  **Caso de uso:** Criar cenários personalizados para apresentadores ou composições.
- **AI Avatar Generation:** criação de apresentadores virtuais.  
  **Cobertura parcial no ClipForge.** Personagens em pixel art contam a história com voz. Não há apresentador realista.  
  **Caso de uso:** Produzir apresentações com personagens virtuais sem uma filmagem convencional.
- **Generative Music:** geração de música.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Trilha criada por código, na duração do vídeo.  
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
- **Metadata Editing:** edição de metadados.  
  **Caso de uso:** Corrigir nomes, descrições ou informações de organização de uma mídia.
- **Media Tagging:** associação de etiquetas.  
  **Caso de uso:** Categorizar trechos por assunto, personagem, tipo de tomada ou finalidade.
- **Clip Rating:** classificação de clipes.  
  **Caso de uso:** Priorizar as melhores tomadas atribuindo notas durante a seleção.
- **Favorites:** marcação de arquivos favoritos.  
  **Caso de uso:** Guardar rapidamente materiais aprovados para uso posterior.
- **Search and Filtering:** pesquisa e filtragem de mídias.  
  **Cobertura parcial no ClipForge.** Há busca de projetos e, no Acervo, de itens prontos. Não há busca entre as gravações de um projeto.  
  **Caso de uso:** Encontrar mídias específicas em projetos com centenas de arquivos.
- **Thumbnail Generation:** geração de miniaturas.  
  **Cobertura parcial no ClipForge.** O Acervo tem uma imagem para cada item. As gravações importadas não têm miniatura.  
  **Caso de uso:** Reconhecer visualmente o conteúdo de cada arquivo sem reproduzi-lo.
- **Scene Indexing:** indexação das cenas.  
  **Caso de uso:** Localizar rapidamente cenas específicas dentro de gravações longas.
- **Media Relinking:** recuperação de vínculos com arquivos movidos.  
  **Cobertura parcial no ClipForge.** O anúncio vertical reencontra gravações movidas pelo conteúdo. Os projetos da Edição não.  
  **Caso de uso:** Restabelecer arquivos de um projeto após mover ou renomear pastas.
- **Offline Media Management:** gerenciamento de referências a arquivos indisponíveis.  
  **Caso de uso:** Manter a edição organizada enquanto arquivos originais estão temporariamente ausentes.
- **Duplicate Media Detection:** identificação de mídias duplicadas.  
  **Cobertura parcial no ClipForge.** O mesmo B-roll importado duas vezes não é duplicado. Gravações repetidas não são avisadas.  
  **Caso de uso:** Evitar importações redundantes e desperdício de armazenamento.
- **Media Consolidation:** centralização dos arquivos utilizados.  
  **Caso de uso:** Reunir as mídias necessárias para transferir ou arquivar um projeto.
- **Unused Media Detection:** identificação de mídias não utilizadas.  
  **Caso de uso:** Identificar arquivos que podem ser excluídos do pacote do projeto com segurança.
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
- **Undo/Redo:** reversão e reaplicação de operações.  
  **Cobertura parcial no ClipForge.** O editor de corte tem Desfazer e Refazer. Na sequência, dá para desfazer a última montagem e escolher versões antigas.  
  **Caso de uso:** Corrigir uma operação indesejada ou reaplicar uma alteração desfeita.
- **Project Templates:** criação de estruturas reutilizáveis.  
  **Cobertura parcial no ClipForge.** O estúdio de pixel art cria a pasta de uma história nova já montada. A Edição não tem modelo de projeto.  
  **Caso de uso:** Iniciar novos episódios ou campanhas a partir de uma estrutura padronizada.
- **Asset Library:** biblioteca de elementos reutilizáveis.  
  **Cobertura parcial no ClipForge.** O Acervo reúne músicas, efeitos, elementos, personagens e marcas, com busca. Os itens ainda são levados para cada módulo à mão.  
  **Caso de uso:** Reutilizar músicas, gráficos, fontes e elementos de identidade visual.

# **26. Reprodução, preview e desempenho**

- **Real-time Playback:** reprodução em tempo real.  
  **Cobertura parcial no ClipForge.** A animação e o carrossel tocam na hora. Na Edição, a prévia de um trecho precisa ser gerada antes.  
  **Caso de uso:** Avaliar o ritmo real da edição sem interrupções causadas por processamento.
- **Preview Resolution:** controle da resolução de pré-visualização.  
  **Cobertura parcial no ClipForge.** Animação, anúncio e Cenário 3D têm prévia menor e mais rápida. A Edição não deixa escolher.  
  **Caso de uso:** Reduzir o custo do preview durante edições que não exigem máxima nitidez.
- **Dynamic Preview Resolution:** adaptação da resolução conforme o desempenho.  
  **Caso de uso:** Manter a reprodução fluida adaptando a qualidade à carga de trabalho.
- **Smart Cache:** identificação automática de regiões que precisam de cache.  
  **Cobertura parcial no ClipForge.** O anúncio vertical guarda cada parte pronta e refaz só o que mudou. A Edição reaproveita prévias iguais, sem escolher trechos pesados.  
  **Vale incluir:** o reaproveitamento por cena: mudou uma, só ela é refeita (Manim).  
  **Caso de uso:** Armazenar automaticamente trechos pesados que prejudicam a reprodução.
- **GPU Acceleration:** aceleração de operações por GPU.  
  **Cobertura parcial no ClipForge.** A animação e o Cenário 3D usam a placa de vídeo para desenhar. Os filtros e a composição da Edição não.  
  **Caso de uso:** Acelerar filtros, composição e outras operações gráficas compatíveis.
- **Hardware Decoding:** decodificação acelerada por hardware.  
  **Caso de uso:** Reproduzir codecs pesados utilizando decodificadores especializados.
- **Hardware Encoding:** codificação acelerada por hardware.  
  **Cobertura parcial no ClipForge.** A animação pode codificar o vídeo pela placa de vídeo. A Edição usa só o processador.  
  **Caso de uso:** Reduzir o tempo de exportação em codecs compatíveis com o hardware.
- **Lazy Rendering:** processamento de conteúdo somente quando necessário.  
  **Cobertura parcial no ClipForge.** O anúncio vertical refaz só as etapas que mudaram. Na Edição, um pedido novo refaz a janela inteira.  
  **Caso de uso:** Evitar gastar recursos calculando elementos que ainda não precisam ser exibidos.
- **Region of Interest Rendering:** processamento limitado a determinada região.  
  **Caso de uso:** Processar somente a área visível ou relevante para uma operação.
- **Pre-rendering:** processamento antecipado de composições complexas.  
  **Cobertura parcial no ClipForge.** Animações e salas 3D são renderizadas antes e entram prontas no vídeo. Efeitos da Edição não têm isso.  
  **Caso de uso:** Preparar efeitos pesados para que possam ser reproduzidos sem interrupções.
- **Memory Caching:** utilização da memória RAM para conteúdo intermediário.  
  **Caso de uso:** Acessar rapidamente dados intermediários durante a edição, dentro do limite de RAM.
- **Dropped Frame Detection:** identificação de quadros perdidos durante a reprodução.  
  **Caso de uso:** Identificar quando o preview não está exibindo todos os quadros no tempo correto.
- **Performance Monitoring:** monitoramento do desempenho.  
  **Cobertura parcial no ClipForge.** A fila mede processador, memória e placa de vídeo e diz por que um trabalho espera. Não mostra o gargalo da edição.  
  **Caso de uso:** Localizar gargalos de CPU, GPU, memória ou armazenamento.
- **Effect Bypass:** desativação temporária de efeitos.  
  **Caso de uso:** Desativar efeitos pesados para agilizar a montagem e conferir a imagem original.
- **Low-resolution Proxies:** utilização de arquivos de baixa resolução para edição.  
  **Caso de uso:** Permitir navegação fluida em gravações 4K ou de codecs exigentes.
- **Loop Preview:** reprodução repetida de um intervalo.  
  **Cobertura parcial no ClipForge.** A prévia da animação repete a peça inteira. Não dá para repetir só um corte ou intervalo.  
  **Caso de uso:** Revisar repetidamente um corte, transição ou sincronização específica.
- **Multi-view Preview:** visualização simultânea de múltiplas fontes.  
  **Caso de uso:** Comparar câmeras simultaneamente durante a edição multicâmera.
- **External Monitor Output:** envio do preview para monitores externos.  
  **Caso de uso:** Avaliar cor, enquadramento e reprodução em uma tela de referência externa.

# **27. Presets, templates e extensibilidade**

- **Animation Presets:** armazenamento de configurações de animações.  
  **Cobertura parcial no ClipForge.** Cada marca tem o próprio jeito de mover títulos e gráficos na animação. A pessoa não salva os seus pela tela.  
  **Vale incluir:** o movimento 3D guardado com nome e usado em outro arquivo e em vários objetos (Blender).  
  **Caso de uso:** Padronizar movimentos de títulos e gráficos sem criar novos keyframes.
- **Transition Presets:** armazenamento de configurações de transições.  
  **Cobertura parcial no ClipForge.** As transições têm tipo, duração e curva escolhidos. Não dá para salvar uma combinação com nome.  
  **Caso de uso:** Aplicar transições recorrentes com duração e comportamento consistentes.
- **Color Presets:** armazenamento de configurações cromáticas.  
  **Cobertura parcial no ClipForge.** O anúncio vertical tem dois pontos de partida de cor. Não dá para salvar outros.  
  **Caso de uso:** Reproduzir a aparência cromática de uma série ou campanha.
- **Sequence Templates:** modelos de sequências.  
  **Caso de uso:** Começar a edição com trilhas, resolução e estrutura preconfiguradas.
- **Export Presets:** configurações reutilizáveis de exportação.  
  **Cobertura parcial no ClipForge.** Só o volume final tem perfis prontos. Tamanho e formato da saída são fixos.  
  **Caso de uso:** Repetir configurações de saída para plataformas ou clientes específicos.
- **Effect Reordering:** alteração da ordem de processamento dos efeitos.  
  **Caso de uso:** Ajustar o resultado quando a ordem entre efeitos altera a imagem ou o áudio.
- **Effect Enable/Disable:** ativação e desativação individual de efeitos.  
  **Caso de uso:** Comparar resultados e desativar tratamentos sem apagar suas configurações.
- **Global Parameters:** parâmetros compartilhados entre elementos.  
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, fora da Edição. Uma cor trocada num lugar muda tudo que a usa.  
  **Caso de uso:** Alterar a cor ou outro parâmetro de vários elementos a partir de um único controle.
- **Master Properties:** exposição de propriedades de composições internas.  
  **Vale incluir:** cópias com valores próprios, peça matriz que atualiza todas as cópias e painel criado a partir dos ajustes do modelo (After Effects, Rive, Remotion).  
  **Caso de uso:** Editar propriedades de uma composição interna sem precisar abri-la.
- **Macros:** agrupamento de operações repetitivas.  
  **Cobertura parcial no ClipForge.** Um pedido só monta um clipe inteiro, e um lote junta até 50 operações. A pessoa não grava a própria macro.  
  **Caso de uso:** Executar uma sequência frequente de ações com um único comando.
- **Plugin Support:** suporte a extensões externas.  
  **Caso de uso:** Adicionar recursos especializados que não fazem parte do editor original.
- **Custom Effects:** desenvolvimento de efeitos personalizados.  
  **Caso de uso:** Implementar efeitos específicos para necessidades não atendidas pelos efeitos existentes.
- **Custom Expressions:** criação de regras matemáticas para propriedades.  
  **Cobertura parcial no ClipForge.** No anúncio vertical, código liga posição e tamanho ao tempo e às palavras. A Edição recusa fórmulas.  
  **Caso de uso:** Relacionar propriedades a tempo, dados ou outros controles por regras próprias.
- **Custom Shaders:** criação de operações gráficas executadas pela GPU.  
  **Caso de uso:** Implementar filtros, transições e transformações gráficas eficientes na GPU.
- **Keyboard Shortcuts:** execução de operações por atalhos.  
  **Cobertura parcial no ClipForge.** As setas do teclado andam na linha do tempo narrativa e movem o enquadramento. Não há atalhos para as operações.  
  **Caso de uso:** Reduzir o número de ações com mouse durante operações frequentes.
- **Custom Workspaces:** personalização das áreas de trabalho.  
  **Caso de uso:** Organizar painéis conforme a atividade, como montagem, cor ou áudio.

# **28. Renderização e exportação**

- **Partial Export:** exportação de intervalos específicos.  
  **Cobertura parcial no ClipForge.** Trechos MP4 e WAV são baixáveis pela prévia. A exportação da sequência usa a revisão inteira.  
  **Vale incluir:** capítulos com nome que saem em arquivos separados, com um índice (Manim).  
  **Caso de uso:** Gerar apenas um trecho para aprovação, teste ou publicação.
- **Multi-format Export:** geração de diferentes formatos do mesmo projeto.  
  **Caso de uso:** Entregar o mesmo vídeo em formatos compatíveis com destinos diferentes.
- **Multi-resolution Export:** geração de diferentes resoluções.  
  **Cobertura parcial no ClipForge.** A animação sai em 720 ou 1080, e o 720 é só rascunho. Não há 4K nem escolha na Edição.  
  **Caso de uso:** Criar versões em 720p, 1080p ou 4K conforme a necessidade.
- **Multi-aspect-ratio Export:** geração de diferentes proporções.  
  **Vale incluir:** em 3D, deitado e em pé como duas câmeras da mesma cena, e não um recorte.  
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
  **Cobertura parcial no ClipForge.** O carrossel tem três tamanhos, e a animação, em pé ou deitada. A Edição sai sempre em 1080 × 1920.  
  **Caso de uso:** Atender à resolução exigida pela plataforma ou pelo cliente.
- **Frame Rate Control:** definição da taxa de quadros.  
  **Caso de uso:** Definir a fluidez da reprodução e adequar o vídeo ao padrão de entrega.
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
  **Cobertura parcial no ClipForge.** Animação, anúncio, carrossel e pixel art marcam a cor como BT.709. Não há outra opção.  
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
- **Image Sequence Export:** exportação como sequência de imagens.  
  **Cobertura parcial no ClipForge.** O anúncio vertical grava os quadros da interface em PNG na pasta de trabalho. Não há exportação do vídeo pronto em imagens.  
  **Caso de uso:** Renderizar quadros individuais para VFX, animação ou recuperação de renderizações interrompidas.
- **GIF Export:** exportação como GIF animado.  
  **Caso de uso:** Criar animações curtas para ambientes que aceitam GIF, respeitando suas limitações.
- **Subtitle-only Export:** exportação somente das legendas.  
  **Cobertura parcial no ClipForge.** A transcrição grava um SRT na pasta do projeto. As legendas editadas não saem em arquivo.  
  **Caso de uso:** Fornecer legendas externas para publicação, tradução ou revisão.
- **Estimated File Size:** estimativa do tamanho do arquivo final.  
  **Caso de uso:** Verificar antecipadamente se a saída atende a limites de armazenamento ou upload.
- **Maximum Render Quality:** utilização de algoritmos de processamento de maior qualidade.  
  **Caso de uso:** Priorizar a qualidade de reamostragem e processamento quando o tempo de renderização permite.
- **Smart Rendering:** reaproveitamento de segmentos compatíveis sem recodificação desnecessária.  
  **Cobertura parcial no ClipForge.** Guardar trechos da fonte copia sem recomprimir, e trocar a música do anúncio conserva a imagem. A exportação da Edição recodifica tudo.  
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
  **Cobertura parcial no ClipForge.** O anúncio vertical ajusta as áreas livres a Reels, Meta, TikTok e Shorts. Codec e tamanho não mudam por plataforma.  
  **Caso de uso:** Gerar arquivos com proporção, codec e demais parâmetros adequados ao destino de publicação.
- **Direct Publishing:** publicação direta em serviços integrados.  
  **Caso de uso:** Enviar o vídeo final ao serviço de distribuição integrado sem upload manual separado.

# **29. Controle de qualidade — Quality Control**

- **Frozen Frame Detection:** identificação de quadros congelados involuntariamente.  
  **Cobertura parcial no ClipForge.** A animação avisa quando a imagem fica parada por mais de 3 segundos. A Edição não confere.  
  **Caso de uso:** Identificar pausas involuntárias da imagem causadas por falhas na edição ou renderização.
- **Duplicate Frame Detection:** identificação de quadros repetidos.  
  **Caso de uso:** Detectar repetições anormais que podem indicar problemas de conversão ou captura.
- **Missing Frame Detection:** identificação de quadros ausentes.  
  **Caso de uso:** Verificar descontinuidades inesperadas na sequência temporal dos quadros.
- **Corrupted Frame Detection:** identificação de quadros corrompidos.  
  **Cobertura parcial no ClipForge.** O corte pronto só é aceito se puder ser lido até o fim. Não aponta qual quadro está ruim.  
  **Caso de uso:** Localizar quadros com defeitos de decodificação ou corrupção de dados.
- **Audio Sync Validation:** verificação da sincronização audiovisual.  
  **Cobertura parcial no ClipForge.** QC verifica mapeamento da fonte, inícios e durações dos streams com tolerância de um quadro.  
  **Caso de uso:** Verificar se movimentos labiais, impactos e outras ações correspondem ao áudio.
- **Subtitle Sync Validation:** verificação da sincronização das legendas.  
  **Cobertura parcial no ClipForge.** Os cues têm tempos inspecionáveis e a mesma revisão alimenta a prévia e o render.  
  **Caso de uso:** Conferir se as legendas aparecem no momento correto das falas.
- **Visual Collision Detection:** identificação de sobreposições indesejadas.  
  **Cobertura parcial no ClipForge.** A Edição acha choque entre legendas e títulos. A animação confere também objetos, e o anúncio vertical, rostos.  
  **Vale incluir:** o exame automático de posição, movimento e contraste antes de gerar o vídeo (HyperFrames).  
  **Caso de uso:** Encontrar conflitos entre legendas, gráficos, rostos e outros elementos.
- **Bitrate Validation:** verificação da taxa de bits.  
  **Caso de uso:** Confirmar que a taxa de bits atende aos limites técnicos da entrega.
- **Color Gamut Validation:** identificação de cores fora do espaço cromático permitido.  
  **Caso de uso:** Detectar cores que ultrapassam os limites da especificação de entrega.
- **Flicker Detection:** identificação de oscilações visuais.  
  **Cobertura parcial no ClipForge.** A animação bloqueia flashes repetidos demais. Vídeo filmado não é conferido.  
  **Caso de uso:** Localizar variações indesejadas de brilho entre quadros.
- **Compression Artifact Detection:** identificação de defeitos de compressão.  
  **Caso de uso:** Identificar blocos, borrões ou outros defeitos introduzidos pela compressão.
- **Blur Detection:** identificação de quadros excessivamente desfocados.  
  **Caso de uso:** Sinalizar tomadas cuja nitidez insuficiente pode prejudicar a compreensão.
- **Face Crop Detection:** identificação de rostos cortados inadequadamente.  
  **Cobertura parcial no ClipForge.** A Edição avisa quando boa parte da pessoa fica fora do recorte. Não confere só o rosto.  
  **Caso de uso:** Identificar momentos em que o recorte elimina partes relevantes do rosto involuntariamente.
- **VMAF:** avaliação computacional da qualidade perceptual de vídeo.  
  **Caso de uso:** Comparar a qualidade perceptual estimada de versões comprimidas com uma referência adequada.
- **SSIM:** avaliação da similaridade estrutural entre imagens.  
  **Caso de uso:** Comparar a preservação de estruturas visuais entre a saída e uma imagem de referência.
- **PSNR:** avaliação da diferença entre o conteúdo original e o processado.  
  **Caso de uso:** Medir a diferença de sinal entre quadros originais e processados, como apoio à avaliação técnica.

# **30. Criação de animação**

O que os programas feitos só para animar oferecem e que falta aqui, ou existe em parte. Pesquisa de 24/12/2026, pelas páginas dos próprios programas;
nenhum foi testado. «(não confirmado)» marca o que veio só de busca ou de terceiros.

## Começar sem marcar quadro a quadro

- **Comportamentos prontos de movimento (Behaviors):** a pessoa aplica «cair», «girar», «ser arremessado» ou «entrar pela borda» como uma peça, e o programa faz o movimento sem quadros-chave.  
  **Cobertura parcial no ClipForge.** A animação tem entradas prontas da marca, pulso e deslocamento. Faltam os comportamentos de física, como cair e ser arremessado.  
  **Onde existe:** Apple Motion, Cavalry.  
  **Caso de uso:** Dez figurinhas de um vídeo curto entram na tela, cada uma do seu jeito, sem animar uma por uma.
- **Entrar, destacar e sair (Build In / Action / Build Out):** cada elemento recebe três animações prontas: uma para chegar, uma para chamar atenção e uma para ir embora.  
  **Cobertura parcial no ClipForge.** As peças da animação têm entrada, pulso e saída da marca. A pessoa não escolhe esses três efeitos por elemento numa lista.  
  **Onde existe:** Keynote, PowerPoint, VideoScribe, Powtoon, Jitter, Figma Motion, Manim (destaques prontos, como circular e piscar).  
  **Caso de uso:** Numa aula, o item entra deslizando, pulsa quando a voz o cita e some quando o assunto muda.
- **Animar a página inteira com um clique (Magic Animate):** o programa escolhe um estilo e anima todos os elementos da página de uma vez (não confirmado).  
  **Onde existe:** Canva (não confirmado).  
  **Caso de uso:** Um carrossel parado de cinco páginas vira vídeo para os stories no mesmo dia.
- **Ordem de animação em lista (Animation Pane / Build Order):** os efeitos ficam numa lista, marcados como «junto com o anterior» ou «depois do anterior», e basta arrastar para mudar a ordem.  
  **Onde existe:** PowerPoint, Keynote, Jitter.  
  **Caso de uso:** Cinco vantagens de um curso entram em sequência, e a terceira passa a ser a primeira só arrastando a linha.
- **Gravar o movimento com a mão (Motion Sketch):** a pessoa arrasta o objeto pela tela, e o programa guarda o caminho e a velocidade da mão como animação.  
  **Onde existe:** After Effects, Canva (não confirmado), Procreate Dreams; Animaker, Keynote e PowerPoint gravam só o caminho.  
  **Caso de uso:** Um ponteiro passeia pela planilha como se fosse a mão do professor.

## Animar entre duas telas

- **Transição que reconhece o mesmo objeto (Morph / Magic Move / Smart Animate):** a pessoa duplica a tela e muda posição, tamanho ou cor, e cada objeto viaja do lugar antigo ao novo.  
  **Onde existe:** PowerPoint, Keynote, Figma, Canva (não confirmado), GSAP Flip, Anime.js, Canvas Commons.  
  **Caso de uso:** Os cartões das maiores empresas de 2016 trocam de lugar até formar a lista de 2026.
- **Dizer quem vira quem:** quando o programa erra o par, a pessoa dá o mesmo nome aos dois objetos, e um se transforma no outro.  
  **Onde existe:** PowerPoint, Figma.  
  **Caso de uso:** O ponto de uma cidade no mapa cresce e vira o cartão com os dados dela.
- **Palavras e letras que se rearrumam (By Word / By Character):** as palavras iguais das duas frases viajam para o novo lugar, e só as diferentes entram ou saem.  
  **Cobertura parcial no ClipForge.** A animação troca uma palavra dentro de uma frase fixa. As palavras iguais ainda não viajam para um novo lugar.  
  **Onde existe:** Keynote, PowerPoint.  
  **Caso de uso:** No gancho de um vídeo curto, «você não precisa de sorte» vira «você precisa de método» sem trocar a tela.

## Regras e controles

- **Modificadores empilháveis (Path Operations / Modifiers):** operações como tremer, dobrar e arredondar ficam numa pilha sobre o desenho e podem ser desligadas sem estragá-lo.  
  **Onde existe:** After Effects, Cavalry, Autograph.  
  **Caso de uso:** O contorno de um país treme só durante a frase sobre a invasão e depois volta ao normal.
- **Ligar um valor a outro (Pick Whip / Link):** a pessoa arrasta de uma propriedade para outra, e a segunda passa a seguir a primeira, sem fórmula.  
  **Onde existe:** After Effects, Apple Motion, Fusion, Cavalry.  
  **Caso de uso:** A sombra no chão encolhe sozinha quando o personagem pula.
- **Painel com estados prontos (Rig / Expression Controls):** um botão ou menu muda vários ajustes de uma vez, entre situações definidas antes.  
  **Cobertura parcial no ClipForge.** No pixel art, um ajuste só muda a sala inteira, da luz à hora do dia. É feito por código, sem botão na tela.  
  **Onde existe:** Apple Motion, After Effects, Cavalry.  
  **Caso de uso:** A opção «noite» troca o céu, acende as janelas e escurece a rua do cenário.
- **Zona de influência (Falloff):** uma área invisível diz onde o efeito age e com que força; quando ela anda, o efeito passa pelos elementos.  
  **Onde existe:** Cavalry.  
  **Caso de uso:** Uma onda sai da capital e acende as cidades do mapa conforme a notícia se espalha.
- **Letras com variação própria (Wiggly Selector):** cada letra recebe um valor diferente de posição, giro ou transparência, sorteado ou por regra.  
  **Cobertura parcial no ClipForge.** A animação tem letras soltas que se montam na frase e letras embaralhadas. Não há ajuste livre por letra.  
  **Onde existe:** After Effects, Autograph, Fusion.  
  **Caso de uso:** Num vídeo de mistério, a palavra «desaparecido» fica instável, letra por letra.
- **Fonte que engorda e estica (Variable Font):** o peso, a largura ou a inclinação da letra muda aos poucos, sem trocar de fonte.  
  **Onde existe:** After Effects, Cavalry.  
  **Caso de uso:** No anúncio, a palavra «dobro» engorda no momento em que é dita.

## Estados e interação

- **Máquina de estados (State Machine):** o desenho tem situações com nome, como parado, andando e assustado, e regras que dizem quando passar de uma para outra.  
  **Cobertura parcial no ClipForge.** No pixel art, um comando troca a ação ou a expressão, com passagem suave. Faltam regras que façam a troca sozinhas.  
  **Onde existe:** Rive, LottieFiles Creator, GB Studio (troca por comando).  
  **Caso de uso:** Na história, o personagem ouve a notícia e passa de «parado» para «assustado» com um só comando.
- **Movimentos somados em camadas (State Machine Layers / Blend States):** dois movimentos rodam juntos no mesmo personagem, ou se misturam conforme um valor.  
  **Cobertura parcial no ClipForge.** No pixel art, piscar, respirar e falar somam-se a qualquer ação. Não dá para misturar duas ações inteiras.  
  **Onde existe:** Rive.  
  **Caso de uso:** O personagem continua piscando e respirando enquanto caminha até a porta.
- **Resposta a clique e toque (Listeners / Triggers):** clique, toque ou mouse em cima dispara a animação; só vale fora do vídeo, em site ou aplicativo.  
  **Onde existe:** Rive, LottieFiles, SVGator, Figma, PowerPoint.  
  **Caso de uso:** A página do curso mostra o mesmo mapa do vídeo, e cada região abre seus números ao toque.

## Tempo guiado pela fala e pelo som

- **Marcos de tempo que comandam a animação (Time Events / On Bookmark):** a animação espera um marco com nome; a pessoa arrasta o marco, e os seguintes podem andar junto.  
  **Cobertura parcial no ClipForge.** As cenas seguem as palavras da narração, mesmo regravada. Não há marcos com nome para arrastar.  
  **Onde existe:** Motion Canvas, Canvas Commons; PowerPoint (marca dentro do áudio ou do vídeo).  
  **Caso de uso:** A narração foi regravada mais devagar, e basta arrastar os marcos para o gráfico voltar ao tempo certo.
- **Aviso preso a um quadro (Events):** um quadro da animação carrega um som ou uma informação, que vai junto quando a velocidade muda.  
  **Cobertura parcial no ClipForge.** No pixel art, cada som fica preso a um plano ou a uma fala. Ele não acompanha um quadro da ação, como o pé no chão.  
  **Onde existe:** Spine (menos na edição Essential), Live2D, Pixelorama (só a informação).  
  **Caso de uso:** O som do passo toca quando o pé encosta no chão, na caminhada lenta e na corrida.

## Modelos, dados e versões

- **Entrada e saída protegidas (Responsive Design – Time):** quando o modelo estica, só o meio cresce; a entrada e a saída mantêm a velocidade.  
  **Cobertura parcial no ClipForge.** Na animação, a entrada e a saída da marca têm tempo fixo. Uma peça pronta esticada na Edição não tem essa proteção.  
  **Onde existe:** After Effects, Apple Motion, Fusion (não confirmado).  
  **Caso de uso:** A mesma chamada serve para uma fala de 2 segundos e outra de 9 sem a entrada ficar lenta.
- **Lugar reservado para a mídia (Drop Zone):** o modelo marca onde entra a foto ou o vídeo, já com recorte e efeitos aplicados.  
  **Cobertura parcial no ClipForge.** Alguns modelos da animação têm lugar para imagem, já com movimento. A Edição não tem.  
  **Onde existe:** Apple Motion, After Effects.  
  **Caso de uso:** Na abertura da série, só se troca a foto do caso da semana.
- **Desenho que se reorganiza por formato (Responsive Layout):** os elementos se posicionam em relação à tela, então deitado, quadrado e em pé saem do mesmo projeto sem cortar.  
  **Cobertura parcial no ClipForge.** A animação e o pixel art têm arranjos para tela em pé e deitada. Falta o quadrado e o ajuste automático de qualquer peça.  
  **Onde existe:** Autograph, Rive.  
  **Caso de uso:** A animação de mapa do vídeo longo sai também em pé, com o texto embaixo em vez de ao lado.
- **Um vídeo por linha da planilha (Bulk Generation):** cada linha da tabela vira um vídeo, e alguns programas refazem só a linha que mudou.  
  **Onde existe:** Creatomate, Remotion, Shotstack, Plainly, Jitter, Cavalry, After Effects, Fusion (por código), Autograph (versão paga).  
  **Caso de uso:** Uma rede de lojas recebe 30 anúncios, cada um com sua cidade e seu preço.
- **Duração calculada pelos dados:** o tamanho do vídeo sai da quantidade de informação, e não de um tempo fixo.  
  **Cobertura parcial no ClipForge.** O modelo confere se o tempo combina com a quantidade de itens. Quem monta a cena ainda precisa informar a duração.  
  **Onde existe:** Remotion.  
  **Caso de uso:** Com o mesmo modelo, o ranking de 5 itens dura 20 segundos e o de 15 dura 50.
- **Temas trocáveis (Themes):** a mesma animação guarda versões de cor e estilo, trocadas sem refazer nada.  
  **Cobertura parcial no ClipForge.** Na animação, a marca escolhida define cor, fonte e movimento. A Edição não troca de tema.  
  **Onde existe:** LottieFiles, dotLottie, GEOlayers.app, Mult.dev (estilos de mapa).  
  **Caso de uso:** A mesma abertura e os mesmos mapas saem nas cores de cada canal.
- **Kit de marca (Brand Kit):** cores, fontes e logotipo ficam guardados e à mão em todo projeto.  
  **Cobertura parcial no ClipForge.** A animação e o pixel art guardam a aparência de cada marca. A Edição não usa esse kit, e ele não é editado pela tela.  
  **Onde existe:** Jitter, Vyond, Animaker, Powtoon, Canva (não confirmado).  
  **Caso de uso:** Três pessoas fazem anúncios do mesmo cliente, e todos saem com a mesma cara.

## Personagem: montar

- **Montador de personagem por peças (Character Creator):** a pessoa escolhe corpo, cabelo, rosto, roupa e cores e recebe o personagem pronto para usar.  
  **Cobertura parcial no ClipForge.** No pixel art, um personagem novo é montado com peças de cabelo, rosto e roupa. É feito por código, sem tela de escolha.  
  **Onde existe:** Vyond, Animaker, Doodly, Powtoon, RPG Maker MZ, Universal LPC, Character Animator, Cartoon Animator.  
  **Caso de uso:** Criar numa tarde 20 figurantes diferentes para a feira de uma história medieval.
- **Personagem chamado por características (Layered Image):** roupa, cabelo e expressão são camadas com nome, e o programa junta as pedidas sem misturar duas do mesmo tipo.  
  **Cobertura parcial no ClipForge.** No pixel art, roupa, expressão e objeto na mão são escolhidos pelo nome em alguns personagens. Nem toda combinação existe.  
  **Onde existe:** Ren'Py.  
  **Caso de uso:** Quatro roupas, quatro cabelos e seis expressões rendem 96 combinações sem desenhar 96 imagens.
- **Roupas trocáveis sobre a mesma animação (Skins):** o visual muda, e a caminhada e os gestos continuam os mesmos.  
  **Cobertura parcial no ClipForge.** No pixel art, as ações servem a qualquer roupa. Cada roupa nova é preparada por código, e nem todo personagem tem mais de uma.  
  **Onde existe:** Spine, GB Studio.  
  **Caso de uso:** O herói aparece de pijama, de uniforme e de armadura sem refazer o andar.
- **Personagem a partir de uma foto (Photo to Character):** a pessoa envia uma foto e recebe um boneco parecido, que pode trocar de roupa.  
  **Onde existe:** Vyond.  
  **Caso de uso:** O professor ganha uma versão desenhada que abre todas as aulas.
- **Troca de desenho (Drawing Substitution / Switch Layer):** mão, boca e olho têm várias versões, e escolhe-se qual aparece em cada momento.  
  **Cobertura parcial no ClipForge.** No pixel art, boca, olhos, mãos e objetos trocam conforme a cena. Não dá para fazer isso com um desenho trazido de fora.  
  **Onde existe:** Moho, Cartoon Animator, Harmony (não confirmado), Character Animator (não confirmado).  
  **Caso de uso:** A mão passa de fechada a apontando quando a narração diz «este número».
- **Virada de cabeça com poucos desenhos (Head Turn):** o programa cria os ângulos do meio entre posições preparadas do rosto.  
  **Cobertura parcial no ClipForge.** No pixel art, a cabeça tem vistas de frente, lado e costas. Os ângulos do meio não são criados sozinhos.  
  **Onde existe:** Cartoon Animator, Live2D (só rosto desenhado de frente), Moho, Harmony (não confirmado).  
  **Caso de uso:** O narrador desenhado olha para o gráfico ao lado e volta para o público.
- **Um controle para uma pose inteira (Smart Bones / Joysticks):** a pose é preparada uma vez, e depois um só botão move todas as partes envolvidas.  
  **Cobertura parcial no ClipForge.** No pixel art, o nome de uma expressão muda o rosto inteiro. A pessoa não cria os próprios controles pela tela.  
  **Onde existe:** Moho, Live2D, Harmony, Rive.  
  **Caso de uso:** O botão «bravo» franze a testa, fecha a boca e levanta os ombros em qualquer episódio.
- **Gaiola e curva que entortam o desenho (Deformers):** uma grade ou linha em volta do desenho dobra tudo o que está dentro, de forma suave.  
  **Onde existe:** Live2D, Moho, Adobe Animate, Harmony (não confirmado).  
  **Caso de uso:** A bandeira do castelo ondula, e a cauda do dragão se mexe, com um desenho só de cada.
- **Cabelo, roupa e acessório que balançam sozinhos (Spring Bones / Physics):** o que está pendurado no personagem reage ao movimento, com peso, vento e gravidade.  
  **Cobertura parcial no ClipForge.** No pixel art, o cabelo se mexe com atraso e com vento. Não há simulação de peso para qualquer roupa ou acessório.  
  **Onde existe:** Spine (menos na edição Essential), Live2D, Cartoon Animator, Moho, Harmony (não confirmado).  
  **Caso de uso:** A capa e o cabelo do herói ainda se movem depois que ele para de correr.
- **Traço vivo (Line Boil):** o contorno treme de leve, como se cada quadro tivesse sido desenhado à mão.  
  **Onde existe:** Moho.  
  **Caso de uso:** Um canal de lendas tem cara de caderno rabiscado, mesmo quando o personagem está parado.

## Personagem: atuar

- **Copiar e colar pose (Pose Copier):** a posição do corpo inteiro é guardada e aplicada em outro momento ou outra cena.  
  **Onde existe:** TVPaint (troca de poses), Harmony (não confirmado).  
  **Caso de uso:** O apresentador volta exatamente à posição neutra entre duas falas da aula.
- **Correção de uma boca só (Viseme Track):** depois do automático, a pessoa troca à mão o desenho de boca de um instante.  
  **Onde existe:** Moho, Cartoon Animator (não confirmado), Adobe Animate (não confirmado).  
  **Caso de uso:** O automático errou um nome estrangeiro, e só aquelas três bocas são consertadas.
- **Atuação pela câmera (Face and Body Tracking):** a pessoa atua diante da câmera, e o personagem copia cabeça, olhos, boca e, em alguns programas, o corpo.  
  **Onde existe:** Character Animator, Cartoon Animator, Moho (rosto), VTube Studio (não confirmado).  
  **Caso de uso:** O dono de um canal sem rosto grava a própria reação, e o público vê só o boneco.
- **Atuar e gravar por partes (Live Recording):** a pessoa mexe no personagem enquanto o áudio toca, e tudo vira animação que ainda dá para corrigir.  
  **Onde existe:** Moho, Live2D, Procreate Dreams (não confirmado).  
  **Caso de uso:** Grava-se primeiro a cabeça ouvindo a narração e depois os braços, por cima.
- **Gesto por tecla (Triggers):** uma tecla ou botão dispara uma expressão, um gesto ou uma atuação guardada.  
  **Onde existe:** Character Animator, Cartoon Animator, Moho, VTube Studio (não confirmado).  
  **Caso de uso:** Num vídeo de reação, a tecla 3 faz o boneco pôr a mão na testa.
- **Personagem ao vivo (Live Streaming):** o boneco entra em transmissão ou reunião no lugar da câmera.  
  **Onde existe:** Moho, Character Animator, Cartoon Animator, VTube Studio (não confirmado).  
  **Caso de uso:** Um professor desenhado responde perguntas numa aula ao vivo.

## Desenho quadro a quadro

- **Papel cebola (Onion Skin):** os quadros vizinhos aparecem transparentes por baixo do que está sendo desenhado.  
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, OpenToonz, TVPaint, Krita, Clip Studio Paint, Procreate Dreams.  
  **Caso de uso:** A moeda de uma história em pixel art gira sem pular de lugar.
- **Mesa de luz com referência que se move (Shift and Trace / Out of Pegs):** o desenho de referência é mudado de lugar só para guiar o próximo, sem alterar a animação.  
  **Onde existe:** OpenToonz, TVPaint.  
  **Caso de uso:** No meio de um salto, o corpo é desenhado no ponto certo do arco.
- **Planilha de quadros (X-sheet):** uma tabela mostra, quadro a quadro, qual desenho, som e anotação estão em cada camada.  
  **Onde existe:** OpenToonz, TVPaint, Harmony (não confirmado).  
  **Caso de uso:** Numa cena de diálogo, vê-se de relance em que quadro cada sílaba começa.
- **Um desenho em vários quadros (Linked Cels):** o mesmo desenho aparece em muitos quadros, cada um com sua duração, e é corrigido uma vez só.  
  **Onde existe:** Aseprite, OpenToonz, Pro Motion NG (só a duração), Harmony (não confirmado).  
  **Caso de uso:** A janela torta do fundo é consertada num quadro e muda nos outros 39.
- **Desenhos do meio automáticos (In-betweens):** o programa cria os quadros entre duas posições desenhadas.  
  **Onde existe:** TVPaint (edição Professional), Clip Studio Paint, Blender Grease Pencil (não confirmado).  
  **Caso de uso:** Uma porta desenhada aberta e fechada ganha o movimento sem ninguém desenhar os seis quadros do meio.

## Pixel art

- **Paleta ligada ao desenho (Indexed Color):** cada ponto usa uma cor da paleta, e trocar a cor na paleta repinta tudo.  
  **Cobertura parcial no ClipForge.** No pixel art, trocar uma sequência de tons repinta o que a usa. É feito por código e só vale para desenhos do próprio estúdio.  
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, OpenToonz.  
  **Caso de uso:** A mesma praça vira cena de noite, e o mesmo soldado vira o do exército inimigo.
- **Cores que giram na paleta (Color Cycling):** as cores mudam com o tempo sem nenhum desenho novo.  
  **Onde existe:** Pro Motion NG, OpenToonz, Aseprite (por script, não confirmado).  
  **Caso de uso:** A cachoeira corre, e o letreiro do bar pisca, numa cena de um desenho só.
- **Conferência de limites de máquina antiga (Color Constraints):** o programa confere se o desenho respeita as cores de um console ou computador da época.  
  **Onde existe:** Pro Motion NG, GB Studio (quatro cores nas caixas e nos balões).  
  **Caso de uso:** A lembrança de infância do personagem aparece com visual fiel de videogame portátil de 1989.
- **Traço e giro que respeitam o pixel (Pixel-perfect / RotSprite):** a linha sai sem cantos dobrados, e girar o desenho não vira borrão.  
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG (só o traço).  
  **Caso de uso:** A espada gira no golpe e continua nítida em todos os quadros.
- **Sombra pela sequência de tons (Shading Ink):** pintar por cima clareia ou escurece usando só os tons escolhidos da paleta.  
  **Cobertura parcial no ClipForge.** No pixel art, a sombra usa só os tons da cor escolhida. Não há pincel para pintar.  
  **Onde existe:** Aseprite, Pro Motion NG.  
  **Caso de uso:** A luz da fogueira bate no rosto do viajante sem criar cor fora da paleta.
- **Cenário por blocos com encaixe automático (Tilemap / Autotile):** o cenário é montado com peças repetidas, e o programa escolhe bordas e cantos.  
  **Onde existe:** Aseprite (sem encaixe automático confirmado), Pixelorama, Pro Motion NG.  
  **Caso de uso:** O chão de terra de uma vila inteira vira pedra trocando um bloco.
- **Desenho sem emenda e simetria (Tiled Mode):** a pessoa desenha vendo a repetição em volta, ou com o traço espelhado.  
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG.  
  **Caso de uso:** Um céu estrelado passa sem fim atrás do personagem que caminha.
- **Folha de quadros com descrição (Sprite Sheet + JSON):** todos os quadros saem numa imagem, com um arquivo que diz posição, duração e nome.  
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, Spine.  
  **Caso de uso:** Um personagem desenhado fora entra no programa do vídeo já com os tempos certos.
- **Ponto de apoio e moldura que estica (Slices / 9-slice):** o desenho guarda o ponto que fica parado e as bordas que não podem deformar.  
  **Cobertura parcial no ClipForge.** No pixel art, os pés servem de apoio e o balão cresce com o texto. Não dá para marcar isso num desenho trazido de fora.  
  **Onde existe:** Aseprite; GB Studio (só a moldura).  
  **Caso de uso:** Os pés ficam no mesmo lugar em todas as poses, e o balão cresce com o texto.

## História e cenário

- **Caixa de diálogo com nome e rosto (Dialogue Box):** a fala aparece numa moldura com o nome ou o retrato de quem fala.  
  **Cobertura parcial no ClipForge.** No pixel art, há balão de fala e legenda com o nome. Falta a caixa com o retrato de quem fala.  
  **Onde existe:** GB Studio (retrato), RPG Maker MZ (nome; retrato não confirmado).  
  **Caso de uso:** A conversa entre o rei e o mensageiro é entendida no celular sem som.
- **Cena dirigida por comandos (Move Route / Camera Events):** a cena é uma lista: ande até a porta, vire, trema a tela, siga o personagem com a câmera.  
  **Cobertura parcial no ClipForge.** No pixel art, a cena já é uma lista de ações, câmera e tremor. Os lugares são dados por medidas em código, e não por nomes como «porta».  
  **Onde existe:** GB Studio, RPG Maker MZ.  
  **Caso de uso:** O roteirista muda «vai até a janela» para «vai até a porta», e a cena se refaz.
- **Acervo de cenas no mesmo estilo:** escritório, sala de aula e objetos já desenhados com o mesmo traço são arrastados para a tela.  
  **Cobertura parcial no ClipForge.** O pixel art tem salas, ruas e objetos prontos para reusar. São chamados por código, sem arrastar na tela.  
  **Onde existe:** Vyond, Animaker, Powtoon, Doodly, VideoScribe.  
  **Caso de uso:** Um canal de finanças monta «banco», «casa» e «mercado» sem desenhar nada.

## Lousa e quadro grande

- **Mão que desenha (Hand Draw):** o elemento aparece traçado por uma mão com caneta, giz ou marcador.  
  **Cobertura parcial no ClipForge.** A animação tem um lápis que acompanha o traço. Falta a mão e o traçado de uma imagem qualquer.  
  **Onde existe:** VideoScribe, Doodly, Powtoon (não confirmado).  
  **Caso de uso:** Numa aula de biologia, a célula se monta traço a traço enquanto a voz explica.
- **Ordem do traçado da própria imagem:** a pessoa decide o que a mão desenha primeiro e por onde termina.  
  **Cobertura parcial no ClipForge.** Na animação, linhas, ícones e setas se desenham em sequência. Falta escolher a ordem dentro de uma imagem trazida de fora.  
  **Onde existe:** VideoScribe (ordem das camadas do desenho), Doodly.  
  **Caso de uso:** O mapa começa pela fronteira, e as cidades só aparecem depois.
- **Quadro gigante com a câmera passeando:** tudo fica num quadro só, e a câmera vai de um desenho a outro, com tempo de parada em cada um.  
  **Cobertura parcial no ClipForge.** A animação tem uma linha do tempo em que a câmera para em cada marco, com até oito. Falta o quadro livre, com volta para a vista geral.  
  **Onde existe:** VideoScribe, Manim.  
  **Caso de uso:** A história de uma guerra é percorrida de fato em fato, e no fim a câmera abre o quadro inteiro.

## Aula: código, fórmula e diagrama

- **Código como objeto da cena:** um trecho de programação aparece colorido, numerado e dentro de uma janela, sem gravar a tela.  
  **Cobertura parcial no ClipForge.** A animação tem uma janela de terminal com texto digitado. Faltam as cores do código e os números de linha.  
  **Onde existe:** Manim, Canvas Commons, Snappify, Code Hike.  
  **Caso de uso:** Uma aula de planilha mostra a fórmula em letras grandes, legível no celular.
- **Destaque de uma parte do código:** só a linha ou a palavra citada fica acesa, e o destaque anda para a próxima.  
  **Onde existe:** Canvas Commons, Code Hike (não confirmado).  
  **Caso de uso:** A voz diz «esta função», e todo o resto escurece.
- **Código que se transforma (Token Transitions / Magic Move):** entre duas versões, o que ficou desliza para o novo lugar, e só o novo aparece.  
  **Onde existe:** Code Hike, Shiki Magic Move, Canvas Commons.  
  **Caso de uso:** Um vídeo curto mostra dez linhas virando três, passo a passo.
- **Fórmula que se transforma (TransformMatchingTex):** ao mudar a equação, os termos iguais viajam para a nova posição.  
  **Cobertura parcial no ClipForge.** A animação mostra a fórmula termo a termo, com destaque. Os termos ainda não viajam para a nova posição.  
  **Onde existe:** Manim, Canvas Commons.  
  **Caso de uso:** O aluno vê o 5 mudar de lado enquanto o x fica sozinho.
- **Um número que move o desenho todo (Value Tracker):** ao mudar um valor, o ponto, a curva e o rótulo do gráfico andam juntos.  
  **Cobertura parcial no ClipForge.** Num cartão de número, a contagem e a linha embaixo andam juntas. Falta ligar um valor a gráficos e desenhos.  
  **Onde existe:** Manim, Motion Canvas, Revideo.  
  **Caso de uso:** O juro sobe de 1% a 10%, e a parcela cresce na tela ao mesmo tempo.
- **Deformar o plano inteiro (Linear Transformation):** a grade e tudo sobre ela se esticam ou giram juntos, com a posição original marcada.  
  **Onde existe:** Manim.  
  **Caso de uso:** Um canal de matemática mostra o que uma matriz faz com um quadrado.
- **Diagrama de ligações que se arruma sozinho (Graph):** pontos e linhas se organizam em árvore, círculo ou rede, e as linhas seguem os pontos.  
  **Cobertura parcial no ClipForge.** A animação tem árvore e fluxograma que se desenham. Falta a rede com ligações livres.  
  **Onde existe:** Manim.  
  **Caso de uso:** O organograma de um golpe financeiro cresce conforme novos nomes entram na história.

## Gráficos que contam história

- **Corrida de barras (Bar Chart Race):** as barras crescem e trocam de posição ao longo dos anos, com a data em destaque.  
  **Cobertura parcial no ClipForge.** A animação tem barras que crescem. Elas ainda não trocam de posição ao longo dos anos.  
  **Onde existe:** Flourish, bar_chart_race, Cavalry, D3 (por código).  
  **Caso de uso:** As maiores cidades do mundo de 1900 até hoje disputam o topo num vídeo longo.
- **Comentário preso a uma data dos dados (Timed Captions):** uma frase aparece quando o gráfico chega a certo ano, ou o programa calcula quem lidera.  
  **Cobertura parcial no ClipForge.** O mapa de territórios mostra uma legenda por ano. Os gráficos ainda não têm isso.  
  **Onde existe:** Flourish, bar_chart_race.  
  **Caso de uso:** A frase «em 2008 veio a crise» surge quando a corrida de barras chega a 2008.
- **O mesmo dado em outro gráfico:** as barras viram pizza ou pontos, e cada pedaço segue para o novo lugar.  
  **Onde existe:** Vizzu.  
  **Caso de uso:** O gasto total de uma família se abre por categoria sem corte de cena.

## Mapas e globo

- **Rota que se desenha (Route Reveal):** a linha avança pelo mapa, com ícone do meio de transporte se a pessoa quiser.  
  **Onde existe:** Mapbox, MapTiler, Mult.dev, GEOlayers, kepler.gl, Remotion com MapLibre.  
  **Caso de uso:** O caminho de uma fuga é riscado enquanto a história é contada.
- **Câmera que segue a rota (Follow Camera):** a câmera acompanha a ponta da linha e suaviza as curvas.  
  **Onde existe:** Mapbox, MapTiler, Mult.dev, GEOlayers (não confirmado).  
  **Caso de uso:** Uma viagem de moto de 3 mil quilômetros é vista sempre olhando para a frente.
- **Voo do espaço até a rua (Zoom-To):** a câmera sai do planeta inteiro e desce até um lugar, ou passa por vários pontos.  
  **Onde existe:** Google Earth Studio (só em conteúdo que não seja propaganda), Mapbox, Google Maps 3D, GEOlayers.app (plano Studio).  
  **Caso de uso:** Um vídeo de caso real abre no globo e mergulha até a cidade onde tudo aconteceu.
- **Câmera presa a um lugar (Orbit / Camera Target):** a câmera gira ou se desloca sem parar de olhar para o ponto escolhido.  
  **Onde existe:** Google Earth Studio, Google Maps 3D, kepler.gl.  
  **Caso de uso:** A imagem dá a volta no estádio enquanto a voz conta a final de 1950.
- **Acender país ou região (GeoFeatures / Choropleth):** a pessoa escolhe a região numa base pronta e a pinta, também conforme um valor.  
  **Cobertura parcial no ClipForge.** A animação acende países em sequência. Faltam estados e cidades, e a cor conforme um valor.  
  **Onde existe:** Flourish, Datawrapper (parado), GEOlayers (não confirmado).  
  **Caso de uso:** Os países de um bloco econômico acendem um a um, na ordem em que entraram.
- **Trajeto importado de arquivo (GPX / KML):** o mapa se monta com o registro do GPS, ou com o lugar guardado nas fotos.  
  **Onde existe:** Mult.dev, Google Earth Studio (KML), GEOlayers (não confirmado), MapTiler.  
  **Caso de uso:** O registro de uma trilha no relógio vira um vídeo de 30 segundos.
- **Milhares de pontos ao longo do tempo:** cada registro tem hora e lugar, e o mapa toca como um filme.  
  **Onde existe:** Flourish, kepler.gl (não confirmado).  
  **Caso de uso:** Os terremotos de 50 anos aparecem no mapa, um piscar por tremor.
- **Arcos entre cidades (Arc Map):** linhas curvas ligam a origem ao destino e mostram o volume do que circula (não confirmado).  
  **Onde existe:** Flourish (não confirmado).  
  **Caso de uso:** As exportações de café saem do Brasil em arcos para cada comprador.
- **Hora do dia no mapa:** o sol muda de posição, e o globo ganha céu, horizonte e estrelas.  
  **Onde existe:** Google Earth Studio, Mapbox.  
  **Caso de uso:** Amanhece sobre a cidade na primeira frase do vídeo.
- **Crédito do mapa gravado na imagem (Attribution):** o programa põe na tela o crédito obrigatório de quem forneceu as imagens.  
  **Cobertura parcial no ClipForge.** Os mapas da animação têm linha de fonte, obrigatória em alguns modelos. Falta o crédito automático de imagem de satélite.  
  **Onde existe:** Google Earth Studio.  
  **Caso de uso:** Um vídeo com imagem de satélite sai com o crédito certo durante toda a cena.

## Imagem e vídeo gerados por IA

- **Primeiro e último quadro (Start / End Frames):** a pessoa entrega as duas pontas, e a IA inventa o caminho; o meio pode deformar objetos.  
  **Onde existe:** Google Flow, Kling, Seedance, Firefly (não confirmado), Midjourney (não confirmado).  
  **Caso de uso:** Um anúncio de reforma vai da foto da cozinha velha à da nova numa passagem só.
- **Vários desenhos na linha do tempo (Image Keyframes):** a pessoa coloca imagens aprovadas em momentos escolhidos, e a IA passa por todas; cada geração tem no máximo cerca de 20 a 30 segundos.  
  **Onde existe:** Kling 4.0 (até 10), Luma Ray3.2 (até 16).  
  **Caso de uso:** Seis ilustrações aprovadas de uma lenda viram uma cena contínua, na ordem certa.
- **Pincel do que mexe e do que fica parado (Motion Brush):** a pessoa pinta a parte que se move, mostra a direção e protege o resto.  
  **Onde existe:** Kling (até seis partes).  
  **Caso de uso:** Numa foto antiga de rua, só o rio e as nuvens andam, e o letreiro não deforma.
- **Personagem salvo e chamado pelo nome (Characters / Elements):** rosto e roupa, e às vezes voz, ficam guardados para outras cenas; ainda há falhas de semelhança.  
  **Cobertura parcial no ClipForge.** No pixel art, o personagem fica guardado e é chamado pelo nome. Não há isso para vídeo gerado por IA.  
  **Onde existe:** Google Flow, Kling, LTX Studio, Higgsfield.  
  **Caso de uso:** A mesma investigadora aparece nos 30 vídeos de uma série.
- **Várias referências num pedido (Reference-to-Video):** a pessoa junta imagens de personagem, produto, lugar e estilo para a IA respeitar.  
  **Onde existe:** Vidu (até 7), Kling 4.0 (até 15), Seedance 2.5 (até 50), Google Flow.  
  **Caso de uso:** O mesmo frasco, a mesma pessoa e a mesma cozinha aparecem nos três planos do anúncio.
- **Copiar a atuação de um vídeo (Motion Transfer / Act-Two):** o personagem de uma imagem repete corpo e rosto de um vídeo-guia, em alguns com ajuste do exagero.  
  **Onde existe:** Kling, Runway, Viggle, Wan-Animate, Pika, Vyond (gestos de até 10 segundos).  
  **Caso de uso:** A pessoa se grava levando um susto no celular, e o personagem desenhado reage igual.
- **Trocar a pessoa filmada por um personagem (Swap):** o cenário e a câmera ficam, e só quem aparece muda.  
  **Onde existe:** Pika, Autodesk Flow Studio (não confirmado), Wan 2.2 Animate (não confirmado), Viggle (não confirmado).  
  **Caso de uso:** Um tutorial gravado em casa passa a ser apresentado por um robô.
- **Fala e som gerados junto com a cena (Native Audio):** diálogo, boca e ruídos saem de uma vez; no guia do Kling 3.0, a fala não inclui português.  
  **Onde existe:** Kling, Seedance.  
  **Caso de uso:** Duas pessoas discutem num café, com barulho de xícara ao fundo.
- **Movimento de câmera no menu (Camera Controls):** aproximar, girar ou dar a volta é escolhido numa lista, em vez de descrito em texto.  
  **Onde existe:** LTX Studio, Higgsfield, Kling (não confirmado), Firefly (não confirmado).  
  **Caso de uso:** O anúncio de um tênis tem uma volta lenta em torno do produto.
- **Copiar a câmera de outro vídeo (Camera Reference):** a IA reaproveita só o movimento da câmera do vídeo enviado.  
  **Onde existe:** Firefly, Seedance, Kling 4.0.  
  **Caso de uso:** Uma cena desenhada repete o voo de drone que funcionou em outro vídeo.
- **Outro ângulo de uma cena pronta (Viewpoint Control):** a pessoa pede a mesma cena vista de outro lugar; o que não foi filmado é inventado.  
  **Onde existe:** Google Flow, Seedance, Wan-Animate.  
  **Caso de uso:** Só existe a gravação de frente, e a de lado é criada para permitir um corte.
- **Várias cenas num pedido (Multi-shot):** a pessoa define quantos planos, o que acontece em cada um e quanto duram, dentro do limite de segundos.  
  **Onde existe:** Kling, Seedance, Runway.  
  **Caso de uso:** Uma história de 15 segundos sai com vista geral, susto em close e desfecho.
- **Roteiro que vira quadrinhos (AI Storyboard):** o roteiro é separado em cenas com imagem, personagem e lugar, antes de gerar vídeo.  
  **Cobertura parcial no ClipForge.** No pixel art, o roteiro vira um rascunho de cenas e uma folha com um quadro por plano. Não há imagem gerada por IA.  
  **Onde existe:** LTX Studio (a partir do plano Standard).  
  **Caso de uso:** Os 12 quadros de um anúncio são aprovados antes de gastar créditos.
- **Corrigir um quadro e espalhar a mudança (Frame-based Edit):** a pessoa acerta uma imagem parada, e a correção vale para o vídeo e seus cortes, em trechos de até 30 segundos.  
  **Onde existe:** Runway Aleph 2.0.  
  **Caso de uso:** A jaqueta muda de cor num quadro, a prévia é aprovada, e o vídeo todo acompanha.
- **Mudar só um intervalo (Timestamp Control):** a pessoa aponta de que segundo a que segundo a mudança vale.  
  **Onde existe:** Seedance 2.5, Google Flow (trechos de até 10 a 15 segundos).  
  **Caso de uso:** Só a reação do segundo 6 ao 9 é refeita, e o resto aprovado fica.
- **Rascunho barato antes do definitivo (Draft Mode):** a cena é gerada em qualidade baixa para escolher, e só a aprovada sobe de qualidade.  
  **Cobertura parcial no ClipForge.** A animação e o pixel art têm prévia pequena antes da entrega. Não há geração de vídeo por IA.  
  **Onde existe:** Google Gemini Omni, Seedance 2.5 no Runway.  
  **Caso de uso:** Cinco aberturas são testadas, e só a vencedora é paga em alta.

## Assistente, revisão e troca com outros programas

- **Ajuste com o mouse que volta para o código (Studio Interactivity):** a pessoa arrasta, gira e muda o tempo na tela, e o ajuste é gravado no próprio arquivo da cena.  
  **Cobertura parcial no ClipForge.** A animação tem formulário na tela, que grava no documento da cena. Falta arrastar e girar com o mouse.  
  **Onde existe:** Remotion Studio, Theatre.js (guarda no projeto), HyperFrames (em evolução).  
  **Caso de uso:** O agente monta a cena, e a pessoa só puxa a seta um pouco para a direita.
- **Comentário preso a um instante:** quem revisa escreve sobre um momento exato, e a equipe vê no mesmo projeto.  
  **Cobertura parcial no ClipForge.** A prévia do pixel art pode mostrar plano e segundo no canto, para a pessoa dizer onde mexer. Não há comentário preso ao vídeo.  
  **Onde existe:** Jitter, Figma.  
  **Caso de uso:** O cliente escreve «este texto some rápido demais» no segundo 4,2.
- **Desenho em camadas que já entra pronto para mover (SVG / PSD):** o arquivo do ilustrador chega separado em partes, cada uma animável.  
  **Onde existe:** After Effects, Apple Motion, Cavalry, Fusion, Autograph, Moho, Cartoon Animator.  
  **Caso de uso:** A ilustração de um castelo chega com torre, bandeira e nuvens separadas.
- **Animação leve para site e aplicativo (Lottie / Rive / SVG):** a animação sai num arquivo pequeno que o site toca, ou entra pronta no vídeo.  
  **Cobertura parcial no ClipForge.** A animação aceita peças Lottie dentro do vídeo. Não exporta nesse formato.  
  **Onde existe:** LottieFiles, Rive, Figma, Jitter, SVGator, Cavalry, Friction; DaVinci Resolve (só importa).  
  **Caso de uso:** O selo animado do vídeo vira também o ícone animado da página de vendas.
- **Movimento entregue como código:** tempos e curvas são copiados num formato que quem faz o site usa direto.  
  **Onde existe:** Figma, Jitter (só a curva).  
  **Caso de uso:** A página do produto repete exatamente a entrada do anúncio.
- **Saída para plataforma de curso (SCORM):** o vídeo sai num pacote que a plataforma de ensino reconhece e acompanha.  
  **Onde existe:** Vyond (planos Enterprise e Agency).  
  **Caso de uso:** Um treinamento obrigatório registra quem assistiu até o fim.
- **Personagem exportado para jogo (Runtime Export):** sai o personagem com seus movimentos, e não um vídeo.  
  **Onde existe:** Spine, Live2D, Moho.  
  **Caso de uso:** O mascote do canal vira personagem de um joguinho de divulgação.
- **Vídeo dividido entre várias máquinas (Distributed Rendering):** o vídeo é cortado em pedaços, cada máquina na internet faz um, e no fim eles são juntados.  
  **Cobertura parcial no ClipForge.** A animação retoma os trechos já prontos, mas tudo é feito numa máquina só.  
  **Onde existe:** Remotion, HyperFrames.  
  **Caso de uso:** Cem vídeos personalizados ficam prontos na mesma tarde.

# **31. Animação 3D**

O ClipForge usa o Blender para montar salas paradas, vistas por uma câmera simples, no anúncio vertical. Esta seção lista o que existe além disso em animação 3D.

A linha «Dá para fazer por código no Blender» é uma **avaliação sem teste**, feita pela leitura dos manuais e dos arquivos do programa. O peso na máquina também é estimativa, a não ser quando o texto diz que foi medido. «Não confirmado» marca o que a pesquisa não conseguiu ver na fonte. A consulta foi feita em 24/12/2026.

## Objetos que se movem

- **Objeto 3D que se move (Object Keyframes):** um objeto da cena anda, gira, cresce ou some ao longo do tempo, com partida e freada suaves.  
  **Cobertura parcial no ClipForge.** No Cenário 3D só mudam a câmera, a luz, os LEDs, o vídeo de uma tela e a sombra da pessoa. Nenhum objeto sai do lugar.  
  **Onde existe:** Blender, Cinema 4D, Maya, Unreal, KeyShot.  
  **Dá para fazer por código no Blender:** sim. A posição por quadro pode ser calculada por nós, como a câmera já é; leve.  
  **Caso de uso:** Num anúncio, a caixa do produto desliza sobre a bancada e para de frente para a câmera.
- **Objeto que troca de dono (Child Of / Copy World Space):** o objeto sai da mesa, vai junto com outro e fica onde foi deixado, sem dar um pulo na imagem.  
  **Cobertura parcial no ClipForge.** Um objeto pode ficar apoiado em outro ou preso a ele a cena inteira. Não troca de dono no meio.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Lê-se onde o objeto está de verdade e grava-se essa posição no novo dono.  
  **Caso de uso:** Uma esteira leva a caixa até o fim, e um braço mecânico a pega e coloca no caminhão.
- **Objeto que se apoia no terreno (Shrinkwrap / Floor):** o objeto fica grudado no chão ou numa superfície irregular enquanto anda.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. É uma regra pronta, mas só o Blender a calcula; para conferir por fora é preciso gravar as posições.  
  **Caso de uso:** Um carrinho sobe e desce as ladeiras de um mapa em relevo sem afundar nem flutuar.
- **Exagerar ou suavizar entre duas poses (Push / Relax / Breakdowner):** a pessoa pega um momento do meio do movimento e o deixa mais forte ou mais calmo.  
  **Onde existe:** Blender, Cascadeur (pose do meio por IA).  
  **Dá para fazer por código no Blender:** em parte. É ferramenta de mão; por código calcula-se a pose e grava-se o quadro.  
  **Caso de uso:** O salto de um dado parece mole, e a subida ganha mais força sem refazer o resto.
- **Movimentos como blocos na linha do tempo (NLA / Motion Mixer):** cada movimento vira um bloco que se corta, estica, repete e emenda com outro.  
  **Onde existe:** Blender, Houdini, iClone, Maya (não confirmado).  
  **Dá para fazer por código no Blender:** sim. As faixas e os blocos são criados por comando.  
  **Caso de uso:** «Abrir, esperar, fechar» de uma porta vira três blocos usados em vários vídeos.
- **Deformações guardadas (Shape Keys):** o objeto tem formas salvas, como inteiro, amassado e inflado, e passa de uma para outra aos poucos.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. As formas e a mistura entre elas são criadas por comando; leve.  
  **Caso de uso:** Uma lata amassa quando a narração fala em prejuízo e volta ao normal na solução.
- **Física calculada e depois fixada (Bake to Keyframes):** o programa calcula a física uma vez, e o resultado vira movimento comum, que sai igual em todo render.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Permite testar várias tentativas baratas e renderizar só a melhor; sem tela, precisa de teste.  
  **Caso de uso:** Vinte tentativas de uma fila de dominós são calculadas, e só a que cai direito vai para o vídeo.

## Câmera que segue regras

- **Câmera que acompanha quem se move (Follow / Look-at):** a pessoa diz qual é o assunto, e a câmera gira ou anda atrás dele com um pequeno atraso.  
  **Onde existe:** Unreal, Unity Cinemachine, Lumion, Blender.  
  **Dá para fazer por código no Blender:** sim. A conta pode ficar no nosso código, fora do Blender; leve.  
  **Caso de uso:** Um caminhão atravessa a maquete da cidade, e a câmera vai junto.
- **Lugar fixo do assunto na tela (Screen Position / Dead Zone):** a pessoa escolhe em que ponto da tela o assunto fica e quanto ele pode andar antes de a câmera reagir.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, a pessoa filmada é alinhada a uma marca no chão e a legenda é conferida contra a cabeça. A câmera não se corrige sozinha.  
  **Onde existe:** Unity Cinemachine.  
  **Dá para fazer por código no Blender:** em parte. Não há peça pronta; um cálculo por quadro acha o assunto na tela e corrige a câmera.  
  **Caso de uso:** Num vídeo em pé, o produto fica sempre no terço de cima e a legenda nunca o cobre.
- **Enquadrar um grupo em qualquer formato (Group Framing):** a câmera se afasta ou se aproxima até todos os escolhidos caberem na tela, deitada ou em pé.  
  **Onde existe:** Unity Cinemachine, Blender.  
  **Dá para fazer por código no Blender:** sim. O Blender tem uma função que faz a câmera caber num conjunto de pontos.  
  **Caso de uso:** A mesma cena com três produtos sai deitada e em pé, com os três inteiros nas duas.
- **Câmera que não atravessa parede (Deoccluder):** a câmera percebe o que está no caminho e se desvia para não perder o assunto.  
  **Cobertura parcial no ClipForge.** A conferência avisa quando um móvel fica entre a câmera e a cabeça da pessoa. A câmera não desvia sozinha.  
  **Onde existe:** Unity Cinemachine, Unreal.  
  **Dá para fazer por código no Blender:** em parte. Achar o obstáculo é conta simples; escolher o desvio é regra nossa.  
  **Caso de uso:** Um passeio pela casa não entra dentro do armário nem mostra o avesso da parede.
- **Passeio com altura e velocidade de gente (Walkthrough):** a câmera percorre um caminho na planta na altura dos olhos, sem correr, com paradas marcadas.  
  **Cobertura parcial no ClipForge.** O Cenário 3D tem deslize reto entre salas e confere a velocidade da câmera. Não faz curva nem pausa.  
  **Onde existe:** Blender, Revit (não confirmado).  
  **Dá para fazer por código no Blender:** sim. Falta aceitar um caminho livre; cada cômodo precisa ser desenhado, e isso pesa mais que a câmera.  
  **Caso de uso:** Uma visita de 30 segundos entra pela porta, passa pela cozinha e para na sala.

## Câmera: trilhos, lentes e cortes

- **Trilho e grua (Rail / Crane):** a câmera anda num trilho curvo ou sobe num braço, como nos equipamentos de cinema.  
  **Onde existe:** Unreal, Unity Cinemachine, Blender.  
  **Dá para fazer por código no Blender:** sim. Pode virar conta no nosso código, sem depender do Blender.  
  **Caso de uso:** A câmera sobe da mesa do mercador até mostrar a cidade inteira.
- **Catálogo de movimentos com nome (Preset Camera Paths):** a pessoa pede «volta completa», «panorâmica» ou «seguir objeto» e ajusta raio, altura e sentido.  
  **Cobertura parcial no ClipForge.** O Cenário 3D tem quatro câmeras: parada, deslize, aproximação e órbita curta. Faltam panorâmica, grua, volta completa e seguir objeto.  
  **Onde existe:** Lumion, KeyShot, D5 Render.  
  **Dá para fazer por código no Blender:** sim. Cada movimento é uma função nova, com a conferência dela.  
  **Caso de uso:** O roteiro pede «órbita de 6 segundos no produto», e o agente escolhe pelo nome.
- **Várias câmeras na mesma cena (Camera Cuts):** a cena tem várias câmeras montadas, e marcas no tempo dizem qual está no ar.  
  **Cobertura parcial no ClipForge.** Há corte seco entre salas diferentes. Dentro de uma sala existe um só enquadramento.  
  **Onde existe:** Blender, Unreal, Maya, KeyShot.  
  **Dá para fazer por código no Blender:** sim. O Blender troca de câmera por marcador; o nosso documento precisaria aceitar mais de uma.  
  **Caso de uso:** Plano geral da oficina, close na peça e volta ao geral, cortando nas palavras da narração.
- **Viagem entre duas câmeras (Camera Morph):** em vez de cortar, a imagem viaja de um enquadramento ao outro.  
  **Onde existe:** Cinema 4D, Unity Cinemachine.  
  **Dá para fazer por código no Blender:** sim. Uma terceira câmera mistura posição, direção e lente das outras duas.  
  **Caso de uso:** A vista do bairro inteiro desliza até a porta da loja.
- **Foco que acompanha ou troca de assunto (Focus Tracking):** o ponto nítido segue um objeto ou passa de um para outro no meio da fala.  
  **Onde existe:** Unreal, KeyShot, Blender.  
  **Dá para fazer por código no Blender:** sim. A câmera do Blender aceita focar num objeto; o desfoque aumenta o tempo de render.  
  **Caso de uso:** O foco sai da ferramenta velha e vai para a nova quando a narração diz o nome dela.
- **Lente de cinema larga (Anamorphic):** a câmera imita lentes de filme, com desfoque ovalado e tamanho de sensor escolhido.  
  **Cobertura parcial no ClipForge.** Já dá para escolher a distância focal, de 12 a 200 mm. Não há desfoque nem formato de lente.  
  **Onde existe:** Unreal, Twinmotion (não confirmado), Blender.  
  **Dá para fazer por código no Blender:** sim. Há ajustes de sensor e de formato do desfoque; a distorção se faz depois.  
  **Caso de uso:** A abertura de um canal de mistério ganha luzes ovais ao fundo de um corredor.
- **Copiar a câmera de uma foto (Camera Calibrator):** a pessoa marca linhas retas da foto, e o programa descobre a lente e a posição para o objeto 3D assentar nela.  
  **Cobertura parcial no ClipForge.** A ficha de gravação faz o celular copiar a câmera da sala 3D. O caminho contrário, da foto para o 3D, não existe.  
  **Onde existe:** Cinema 4D, Twinmotion (não confirmado).  
  **Dá para fazer por código no Blender:** em parte. A conta é possível com as linhas marcadas por fora; foto sem linhas retas não serve.  
  **Caso de uso:** Um armário 3D aparece encostado na parede da foto real do cliente.
- **Câmera movida com o celular na mão (Virtual Camera):** a pessoa anda segurando o telefone, e a câmera da cena repete o movimento (não confirmado).  
  **Onde existe:** Unreal (não confirmado).  
  **Dá para fazer por código no Blender:** não. Precisa de programa aberto na tela; o Unreal recomenda 32 GB de memória, o dobro desta máquina.  
  **Caso de uso:** A revelação de um galpão tem o andar natural de quem entra filmando.
- **Vista de maquete sem perspectiva (Isometric Camera):** a cena é vista de cima e de canto, e tudo mantém o mesmo tamanho, perto ou longe.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. É um tipo de câmera e dois ângulos; leve.  
  **Caso de uso:** Cada etapa de uma entrega é um bloquinho de uma cidade em miniatura.

## Produto e objeto por dentro

- **Produto que dá a volta completa (Turntable):** o objeto gira num prato, ou a câmera dá a volta inteira nele.  
  **Cobertura parcial no ClipForge.** A câmera do Cenário 3D dá uma volta curta, de até 20 graus. O objeto não gira.  
  **Onde existe:** Blender, KeyShot.  
  **Dá para fazer por código no Blender:** sim. É uma rotação por quadro; vidro e metal pedem o render mais lento.  
  **Caso de uso:** Um tênis mostra sola, lateral e costura em 6 segundos.
- **Vista explodida e remontagem (Exploded View):** as peças se afastam em ordem, param para serem vistas e voltam ao lugar.  
  **Onde existe:** KeyShot, Blender, Twinmotion (não confirmado).  
  **Dá para fazer por código no Blender:** sim. É só deslocar cada peça, desde que o modelo venha separado em peças; leve.  
  **Caso de uso:** Um fone de ouvido se abre e mostra bateria, placa e alto-falante.
- **Corte que mostra o interior (Cutaway):** um plano atravessa o objeto e revela o que há dentro, com a face cortada pintada.  
  **Onde existe:** Blender; extensões RadCut e CutAway (não confirmado).  
  **Dá para fazer por código no Blender:** sim. Há dois jeitos: um fecha a face cortada e pode falhar em peça complexa; o outro é leve e deixa o corte oco.  
  **Caso de uso:** «Como funciona uma fechadura», com a chave empurrando os pinos.
- **Casca transparente com a peça acesa (X-ray):** o objeto fica quase invisível, e só a parte citada aparece forte.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Troca-se o material por peça; muitas camadas transparentes pesam no render realista.  
  **Caso de uso:** O motor fica translúcido, e a bomba de óleo acende quando é citada.
- **Rótulo preso à peça (Callout):** o nome e a linha acompanham um ponto do objeto enquanto tudo gira.  
  **Onde existe:** Comum em programas de animação gráfica (não confirmado).  
  **Dá para fazer por código no Blender:** sim. O Blender informa onde o ponto cai na tela, e o texto é desenhado fora, nítido e fácil de traduzir.  
  **Caso de uso:** Numa aula, cada peça do motor é nomeada durante a volta.
- **Estúdio de luz com fundo infinito (Softbox / Cyclorama):** painéis de luz desenham o brilho do produto, e o fundo não tem quina.  
  **Onde existe:** Blender, KeyShot.  
  **Dá para fazer por código no Blender:** sim. Vira um visual pronto: painéis de luz e um fundo curvo.  
  **Caso de uso:** Uma garrafa aparece com duas faixas de brilho sobre a cor da marca.

## Casa, obra e cenário por peças

- **Planta que vira paredes (Floor Plan to 3D):** o programa lê o desenho da planta e levanta paredes, portas e janelas.  
  **Cobertura parcial no ClipForge.** As salas são retangulares e montadas por medida. O sistema não lê planta e não faz porta nem janela visível.  
  **Onde existe:** Extensões pagas do Blender, como HouseDraft (não confirmado).  
  **Dá para fazer por código no Blender:** sim. Serve para desenho em linhas; ler a planta a partir de uma foto é outro problema.  
  **Caso de uso:** Uma imobiliária mostra a planta do apartamento subindo em 3D.
- **Casa de boneca (Dollhouse View):** o teto e as paredes da frente somem para mostrar todos os cômodos de uma vez.  
  **Onde existe:** Programas de arquitetura (não confirmado).  
  **Dá para fazer por código no Blender:** sim. É ligar e desligar paredes ao longo do tempo.  
  **Caso de uso:** Os três quartos aparecem juntos antes de a câmera entrar em um deles.
- **Obra que se monta sozinha (Phasing):** as peças caem do alto, brotam do chão ou surgem uma a uma, na ordem escolhida.  
  **Onde existe:** Lumion, D5 Render.  
  **Dá para fazer por código no Blender:** sim. É o mesmo movimento com atraso entre as peças; leve.  
  **Caso de uso:** Um castelo cresce andar por andar enquanto a narração conta os séculos.
- **Cenário com peças que encaixam (Modular Kit):** paredes, telhados, ruas e árvores do mesmo estilo se combinam em grade para formar muitos lugares.  
  **Cobertura parcial no ClipForge.** As salas do Cenário 3D já saem de peças do catálogo. Não há peças de rua, vila, floresta ou área externa.  
  **Onde existe:** Pacotes Quaternius, KayKit e Kenney, usados no Blender.  
  **Dá para fazer por código no Blender:** sim. Formas simples são leves; cada pacote precisa entrar no catálogo com a licença aceita.  
  **Caso de uso:** Uma série de história remonta a mesma vila a cada episódio.

## Mapa e cidade em relevo

- **Montanhas a partir de dados de altitude (DEM):** o terreno verdadeiro de uma região vira relevo em 3D.  
  **Onde existe:** Blosm, BlenderGIS (não confirmado), Blender.  
  **Dá para fazer por código no Blender:** sim. Lê-se um arquivo de altitude e levanta-se a malha; área grande pesa na placa.  
  **Caso de uso:** Um vídeo de história mostra a passagem entre montanhas usada por um exército.
- **Bairro com prédios e ruas reais (OpenStreetMap):** os prédios sobem do mapa com a altura registrada, junto com ruas e rios.  
  **Onde existe:** Blosm, BlenderGIS (não confirmado).  
  **Dá para fazer por código no Blender:** sim. Um bairro cabe; uma cidade inteira pesa na placa e na memória. O crédito é obrigatório.  
  **Caso de uso:** O anúncio de uma loja mostra o quarteirão dela subindo do mapa.
- **Foto de satélite sobre o relevo (Imagery Draping):** a imagem vista de cima cobre as montanhas e o chão.  
  **Onde existe:** Blosm.  
  **Dá para fazer por código no Blender:** sim. O trabalho é achar imagem que possa ser usada em vídeo que dá dinheiro.  
  **Caso de uso:** Um voo sobre a região de uma notícia, com rios e plantações visíveis.

## Muita coisa ao mesmo tempo

- **Espalhar cópias sobre uma superfície (Scatter):** milhares de objetos se distribuem por um terreno com tamanho, giro e espaço variados.  
  **Cobertura parcial no ClipForge.** A sala espalha caixas, cabos e papéis por sorteio. Não cobre um terreno nem uma plateia.  
  **Onde existe:** Blender, Cinema 4D, Unreal.  
  **Dá para fazer por código no Blender:** sim. Cópias do mesmo modelo gastam pouca memória; modelos diferentes gastam muita.  
  **Caso de uso:** Uma floresta inteira nasce de três árvores.
- **Uma formação que vira outra (Morph Motion Object):** as mesmas cópias viajam de um arranjo para outro.  
  **Onde existe:** Cinema 4D.  
  **Dá para fazer por código no Blender:** sim. É misturar duas listas de posições.  
  **Caso de uso:** Mil moedas formam uma pilha e depois se arrumam no contorno do país.
- **Rua com trânsito que anda sozinho (Animated Paths):** a pessoa desenha um caminho, e ele se enche de carros com quantidade, velocidade e mão escolhidas.  
  **Onde existe:** Twinmotion, Lumion (não confirmado), iClone (multidão de pessoas).  
  **Dá para fazer por código no Blender:** em parte. Carros seguindo a rua, sim; pedestres pedem personagem 3D, que a regra do projeto não permite.  
  **Caso de uso:** A avenida da maquete fica movimentada sem animar carro por carro.
- **Gráfico em 3D a partir de planilha (3D Data):** cada linha da tabela vira uma torre, uma pilha ou um ponto no globo.  
  **Cobertura parcial no ClipForge.** O motor de animação faz gráficos em duas dimensões a partir de dados. Em 3D, não.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Um script lê os números e cria os objetos; leve. A perspectiva atrapalha comparar alturas, então o número deve aparecer escrito.  
  **Caso de uso:** A população de cinco cidades cresce como cinco prédios.
- **Texto com volume que entra por letra ou palavra (String to Curves / Text Object):** cada letra, palavra ou linha 3D tem o próprio movimento.  
  **Onde existe:** Cinema 4D, Blender.  
  **Dá para fazer por código no Blender:** sim. Os tempos das palavras da transcrição podem comandar a entrada; leve.  
  **Caso de uso:** As letras do preço caem uma a uma sobre a bancada e quicam.
- **Crescer e acumular com o tempo (Simulation Zone):** cada momento parte do anterior, então a coisa se espalha, empilha ou escorre.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. O resultado precisa ser gravado em disco antes do render, para sair sempre igual.  
  **Caso de uso:** A neve se acumula sobre o telhado enquanto a narração conta o inverno.

## Simulação

- **Tecido (Cloth):** bandeira, cortina, toalha ou balão se dobram, reagem ao vento e batem nas coisas.  
  **Onde existe:** Blender, Marvelous Designer.  
  **Dá para fazer por código no Blender:** sim. O cálculo é pesado para o processador; o sistema novo do Blender 5.2 ainda é experimental.  
  **Caso de uso:** Um pano escorrega e revela o produto.
- **Vento e pressão que mudam na hora certa (Wind Controller / Pressure):** a força do vento e o quanto o tecido infla mudam ao longo da cena.  
  **Onde existe:** Marvelous Designer, Blender.  
  **Dá para fazer por código no Blender:** sim. São valores que aceitam mudança no tempo; depois é preciso recalcular.  
  **Caso de uso:** A bandeira está parada e ganha vento quando a narração fala em guerra.
- **Roupa feita por moldes (Pattern-based Garment):** as peças são desenhadas em 2D, costuradas e vestidas num corpo.  
  **Onde existe:** Marvelous Designer.  
  **Dá para fazer por código no Blender:** em parte. O Blender simula a costura, mas não tem o desenho do molde.  
  **Caso de uso:** Uma camiseta aparece vestida num manequim invisível, no anúncio de uma confecção.
- **Pelo e cabelo (Hair Curves):** fios são criados sobre um objeto e balançam com o movimento.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** em parte. Gerar e simular, sim; pentear é trabalho de pincel. Pesado para a placa.  
  **Caso de uso:** Um tapete felpudo aparece em close, e os fios se mexem com o vento.
- **Objeto que quebra em cacos (Voronoi Fracture):** o objeto se parte em pedaços que podem ser movidos por regras ou pela física.  
  **Onde existe:** Cinema 4D.  
  **Dá para fazer por código no Blender:** em parte. A peça pronta vinha numa extensão antiga, Cell Fracture, que não está na nossa instalação; dá para calcular os cacos.  
  **Caso de uso:** O preço antigo se estilhaça, e o novo aparece atrás.
- **Marca deixada por onde passa (Dynamic Paint):** um objeto deixa pegada, rastro, tinta ou umidade em outro.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Precisa ser calculado antes do render; terreno grande pesa.  
  **Caso de uso:** A rota de uma expedição vira um rastro fundo na neve.
- **Som no instante da batida (Impact Sound):** o momento de cada choque é lido da simulação e recebe um som.  
  **Onde existe:** Trabalho quase sempre manual (não confirmado).  
  **Dá para fazer por código no Blender:** em parte. Os choques são calculados pelas posições gravadas, e o áudio é montado fora do Blender.  
  **Caso de uso:** Bolinhas caem numa escada de metal e tocam uma melodia.

## Luz e clima

- **Luz que muda aos poucos (Light Keyframes / Ambience Keyframes):** a força e a cor de cada luz sobem e descem com o tempo.  
  **Cobertura parcial no ClipForge.** No Cenário 3D, a luz acende, apaga e pisca presa à palavra falada. Não sobe aos poucos e não muda de cor.  
  **Onde existe:** Blender, Twinmotion.  
  **Dá para fazer por código no Blender:** sim. São valores por quadro; leve.  
  **Caso de uso:** A sala vai do azul frio ao laranja quente quando o problema é resolvido.
- **Sol e céu pela hora do dia (Sun Position / Sky):** a pessoa escolhe a hora, e o sol, o céu e as sombras acompanham.  
  **Cobertura parcial no ClipForge.** Há visual de escritório de dia e de noite, sem movimento. O sol não anda.  
  **Onde existe:** Blender, Twinmotion.  
  **Dá para fazer por código no Blender:** sim. O céu e o ângulo do sol são ajustáveis; a posição por endereço pede conta própria.  
  **Caso de uso:** A mesma rua passa do amanhecer à noite numa cena só.
- **Luz que só ilumina o escolhido (Light Linking):** uma luz afeta certos objetos e ignora os outros, e pode atravessar o que faria sombra.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. A sombra escolhida pode deixar o render mais lento.  
  **Caso de uso:** O produto ganha um contorno de luz sem clarear a parede atrás.
- **Névoa e facho de luz no ar (Volumetrics):** o ar da cena tem poeira ou neblina, e a luz desenha um feixe.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. É pesado para a placa e nunca foi medido aqui; o render rápido faz uma versão mais simples.  
  **Caso de uso:** O sol entra pela janela de um templo e mostra a poeira no ar.

## Cara de desenho, massinha e pixel

- **Sombra chapada de desenho (Toon / Cel Shading):** o 3D é pintado em poucos tons, sem a passagem suave de luz.  
  **Onde existe:** Cinema 4D, iClone, Blender.  
  **Dá para fazer por código no Blender:** sim. No Blender 5.2 funciona só no render rápido (não confirmado); controles melhores chegaram no 5.3.  
  **Caso de uso:** Um cenário 3D combina com um canal desenhado, e a câmera pode girar.
- **Contorno automático (Line Art / Freestyle):** o programa acha as bordas do objeto e desenha a linha por cima.  
  **Onde existe:** Blender, Cinema 4D.  
  **Dá para fazer por código no Blender:** sim. Um método pesa no processador e o outro na memória; é preciso conferir se a linha pisca.  
  **Caso de uso:** Uma máquina aparece com traço de manual de instruções.
- **Desenho à mão dentro da cena 3D (Grease Pencil):** traços ficam soltos no espaço, e a câmera pode passar por eles.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** em parte. Traço calculado, sim; desenhar à mão pede tela e caneta.  
  **Caso de uso:** Setas e rabiscos aparecem em volta do motor, e a câmera dá a volta neles.
- **Movimento em passos (On Twos):** o objeto muda de posição a cada dois ou três quadros, como numa animação feita à mão.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Repetir quadros pode cortar o tempo de render pela metade, se a câmera também parar.  
  **Caso de uso:** Uma vinheta tem jeito de massinha sem fotografar nada.
- **Massinha com marca de dedo (Clay Look):** a superfície tem marcas de dedo que mudam a cada pose.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. É um material com relevo trocado a cada passo; leve.  
  **Caso de uso:** Uma fábula narrada em que a casa e as árvores parecem modeladas à mão.
- **Papel recortado em camadas (Paper Cutout):** folhas finas ficam separadas, e a luz cria sombra entre elas.  
  **Onde existe:** Blender (não confirmado), After Effects (não confirmado).  
  **Dá para fazer por código no Blender:** sim. São planos finos com textura e luz de lado; leve.  
  **Caso de uso:** Uma lenda é contada como um livro que se abre.
- **Cena 3D que sai em pixel art (Pixel Render):** a cena é renderizada bem pequena e ampliada sem borrar.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. É o render mais barato de todos; manter a paleta e evitar pontos piscando dá trabalho.  
  **Caso de uso:** Um fundo com a câmera girando aparece atrás dos personagens em pixel art.

## Versões, acabamento e entrega

- **Uma cena, várias versões (Takes / Studios):** o mesmo arquivo guarda versões com outra cor, objeto, câmera ou luz, e todas saem em sequência.  
  **Cobertura parcial no ClipForge.** Uma das salas prontas tem duas arrumações, de frente e de lado. Não há lista de versões para qualquer cena.  
  **Onde existe:** Cinema 4D, KeyShot (não confirmado), Houdini (não confirmado).  
  **Dá para fazer por código no Blender:** sim. Falta um formato para a lista; cada versão custa um render inteiro.  
  **Caso de uso:** O mesmo anúncio sai com o produto em três cores e dois cenários.
- **Tentativas guardadas com nome (Take Recorder):** cada gravação de movimento fica salva com número e descrição, sem apagar a anterior.  
  **Onde existe:** Unreal.  
  **Dá para fazer por código no Blender:** em parte. Cada tentativa pode ser guardada e renderizada; não há gravador.  
  **Caso de uso:** Três quedas diferentes da caixa ficam lado a lado para a escolha.
- **Render rápido para a entrega (Real-time Render):** o vídeo final sai num motor muito mais rápido, menos fiel na luz.  
  **Cobertura parcial no ClipForge.** O motor rápido (EEVEE) só faz rascunho. A entrega sai sempre no realista (Cycles).  
  **Onde existe:** Blender, Unreal, Twinmotion, D5 Render.  
  **Dá para fazer por código no Blender:** sim. Na sala de teste, 0,69 segundo por quadro contra 6,1. Usar na entrega muda uma decisão registrada do projeto.  
  **Caso de uso:** Dez minutos de fundo estilizado saem em algumas horas, e não em mais de um dia.
- **Máscara automática de cada objeto (Cryptomatte):** o render entrega um recorte exato de cada objeto ou material.  
  **Cobertura parcial no ClipForge.** Só existe a máscara do móvel que fica na frente da pessoa. Não há uma para cada objeto.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Os arquivos ficam grandes, mas evitam um novo render.  
  **Caso de uso:** O cliente pede a embalagem em outra cor, e só ela é corrigida.
- **Objeto 3D com fundo transparente (Alpha Render):** só o objeto e a sombra saem, prontos para entrar por cima de qualquer vídeo.  
  **Onde existe:** Blender.  
  **Dá para fazer por código no Blender:** sim. Hoje a nossa saída não guarda transparência; é uma opção do render.  
  **Caso de uso:** Um selo 3D gira no canto de um vídeo filmado.
- **Câmera 3D entregue a outro programa (3D Camera Export):** a posição da câmera em cada quadro vai num arquivo, e títulos e desenhos ficam presos à cena.  
  **Onde existe:** Google Earth Studio, Autodesk Flow Studio (não confirmado).  
  **Dá para fazer por código no Blender:** sim. A nossa câmera já é uma conta por quadro; falta combinar o formato do arquivo.  
  **Caso de uso:** O nome da rua fica colado no chão enquanto a câmera voa.
- **Cena interativa que também vira vídeo (Interactive 3D):** a pessoa clica e gira o objeto no site, e a mesma cena é exportada em vídeo.  
  **Onde existe:** Spline.  
  **Dá para fazer por código no Blender:** não. O Blender entrega o vídeo e o modelo; a parte de clicar é feita em outro programa.  
  **Caso de uso:** Um produto gira no site da loja e no vídeo curto da campanha.

## Cenas escaneadas e inteligência artificial

- **Lugar real escaneado (Gaussian Splats):** muitas fotos de um lugar viram uma cena por onde a câmera passeia.  
  **Onde existe:** Blender 5.3, Houdini 22, D5 Render (não confirmado).  
  **Dá para fazer por código no Blender:** em parte. Só a partir do Blender 5.3, e o nosso é o 5.2.6; as próprias notas dizem que ainda é lento. Peso em 8 GB não confirmado.  
  **Caso de uso:** A fachada de uma loja é gravada com o celular e ganha um voo impossível.
- **Modelo 3D a partir de foto ou texto (Image-to-3D):** a pessoa envia uma imagem ou descreve o objeto e recebe um modelo.  
  **Onde existe:** Meshy, Viggle.  
  **Dá para fazer por código no Blender:** não. É serviço de IA na internet; a regra do Cenário 3D não aceita IA generativa, e o plano grátis do Meshy exige crédito (não confirmado).  
  **Caso de uso:** O desenho de um troféu vira um objeto que gira na abertura.
- **Maquete 3D como guia da IA (Clay Render Reference):** uma cena cinza define espaço e câmera, e a IA cria a imagem final por cima.  
  **Cobertura parcial no ClipForge.** O Cenário 3D já gera o esboço cinza com a câmera certa. Não o envia a nenhuma IA, e a regra atual não permite.  
  **Onde existe:** Seedance 2.5, Kling 4.0.  
  **Dá para fazer por código no Blender:** em parte. A maquete, sim; a imagem final vem de um serviço pago.  
  **Caso de uso:** O mesmo passeio pela sala sai em quatro estilos visuais.

## Personagem 3D (só informação)

> **Isto está proibido hoje.** A regra do Cenário 3D diz que gente na tela é sempre gente filmada e que não há pessoas nem personagens 3D (`index.html#cenario-3d-regras`). Os itens abaixo existem em outros programas e estão aqui para consulta. Usar qualquer um pede uma decisão nova.

- **Pessoa pronta e ajustável (MetaHuman / Digital Human) — só informação:** a pessoa escolhe corpo, rosto, cabelo e roupa e recebe um humano 3D com esqueleto.  
  **Onde existe:** Character Creator 5, Unreal MetaHuman; extensão MPFB do Blender (não confirmado).  
  **Dá para fazer por código no Blender:** não. O Blender não traz um gerador de pessoas; MetaHuman deve pesar demais para esta máquina.  
  **Caso de uso:** Um curso tem um apresentador virtual que não precisa gravar.
- **Cabeça 3D a partir de uma foto (Headshot) — só informação:** uma foto vira uma cabeça 3D parecida, pronta para animar.  
  **Onde existe:** Character Creator 5 com Headshot 3.  
  **Dá para fazer por código no Blender:** não. É um complemento pago, e a foto precisa do consentimento da pessoa.  
  **Caso de uso:** O dono do canal aparece como personagem, com a própria foto.
- **Esqueleto e controles automáticos (Auto-rig / Rigify) — só informação:** o programa coloca ossos, pesos e controles num modelo parado.  
  **Onde existe:** Blender (Rigify), AccuRIG, Meshy, Houdini, Mixamo (não confirmado).  
  **Dá para fazer por código no Blender:** em parte. O Rigify vem instalado; ajustar os ossos ao corpo pede olho humano.  
  **Caso de uso:** Um mascote cachorro passa a sentar e abanar o rabo.
- **Mão que alcança e olhar que acompanha (Reach / Look-at) — só informação:** a pessoa marca o alvo, e a mão vai até ele enquanto a cabeça olha.  
  **Onde existe:** IClone, Unreal, Blender.  
  **Dá para fazer por código no Blender:** sim. São regras prontas sobre o esqueleto.  
  **Caso de uso:** O personagem pega a xícara e olha para quem está falando.
- **Pose que se ajeita sozinha (AutoPosing) — só informação:** a pessoa move uma mão, e o resto do corpo se arruma de forma natural (não confirmado).  
  **Onde existe:** Cascadeur.  
  **Dá para fazer por código no Blender:** não. O Blender não tem algo parecido que a pesquisa tenha achado.  
  **Caso de uso:** Um herói é posto em posição de salto mexendo em três pontos.
- **Pulo e queda com peso certo (AutoPhysics / Ballistic Trajectory) — só informação:** o programa calcula o arco do corpo no ar, mostra uma versão corrigida ao lado e marca os quadros sem solução.  
  **Onde existe:** Cascadeur.  
  **Dá para fazer por código no Blender:** em parte. O arco é conta simples; corrigir pose e giro, não.  
  **Caso de uso:** O personagem pula um muro e não parece flutuar.
- **Movimentos prontos de catálogo (Motion Library) — só informação:** a pessoa escolhe andar, sentar ou apontar numa lista e aplica no personagem.  
  **Onde existe:** ActorCore, Meshy, Mixamo (não confirmado).  
  **Dá para fazer por código no Blender:** em parte. Importar o arquivo, sim; a licença de cada movimento precisa ser aceita.  
  **Caso de uso:** Um figurante caminha ao fundo de uma praça.
- **O mesmo movimento em outro corpo (Retargeting) — só informação:** o andar de um personagem é adaptado a outro, mais baixo ou mais largo.  
  **Onde existe:** DeepMotion, Rokoko, AccuRIG, Houdini.  
  **Dá para fazer por código no Blender:** em parte. Pede extensão ou um script que ligue os ossos de um corpo aos do outro.  
  **Caso de uso:** Adulto e criança de uma história usam a mesma caminhada.
- **Personagem que anda pelo caminho desenhado (Motion Director / MotionMaker) — só informação:** a pessoa traça a linha, e o programa cria os passos.  
  **Onde existe:** IClone, Maya 2027 (pessoas, cachorro e cavalo).  
  **Dá para fazer por código no Blender:** em parte. Seguir a linha, sim; criar o passo, não.  
  **Caso de uso:** Um cavalo segue a estrada de um mapa antigo.
- **Movimento copiado de um vídeo comum (Markerless Mocap) — só informação:** um vídeo de celular vira movimento 3D, sem roupa especial.  
  **Onde existe:** Move, DeepMotion, Rokoko Vision, Cascadeur.  
  **Dá para fazer por código no Blender:** não. É feito em outro programa ou na internet; o Blender só recebe o resultado.  
  **Caso de uso:** A pessoa grava uma dança, e o mascote dança igual.
- **Limpeza do movimento capturado (Mocap Cleaning) — só informação:** o programa tira tremor, pé escorregando e braço fora do lugar.  
  **Onde existe:** Cascadeur, DeepMotion.  
  **Dá para fazer por código no Blender:** em parte. Suavizar, sim; firmar o pé no chão pede regra própria.  
  **Caso de uso:** Numa aula de ginástica, os pés do personagem ficam firmes.
- **Texto que vira movimento (Text-to-Motion) — só informação:** a pessoa descreve a ação, e a IA cria a animação do corpo.  
  **Onde existe:** SayMotion, Meshy.  
  **Dá para fazer por código no Blender:** não. É serviço de IA pago por uso.  
  **Caso de uso:** O pedido «senta, pensa e levanta animado» move um boneco explicativo.
- **Rosto movido pela voz (Audio-driven Animation) — só informação:** o áudio mexe boca, piscadas e cabeça, com humor escolhido.  
  **Onde existe:** Unreal MetaHuman, iClone (boca, com 16 estilos de fala).  
  **Dá para fazer por código no Blender:** em parte. A boca pode seguir a transcrição; a expressão automática, não. Qualidade em português não confirmada.  
  **Caso de uso:** O narrador sussurra num trecho e se exalta em outro, e o rosto acompanha.
- **Corpo que desaba (Ragdoll) — só informação:** o personagem cai como boneco e é empurrado por vento ou batida.  
  **Onde existe:** Houdini 22.  
  **Dá para fazer por código no Blender:** em parte. Há corpos rígidos e juntas, mas o boneco precisa ser montado por script.  
  **Caso de uso:** Num vídeo de humor, uma rajada arremessa o boneco.
