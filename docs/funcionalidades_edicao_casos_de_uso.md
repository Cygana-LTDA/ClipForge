## O que está nesta lista

**Só o que o ClipForge ainda não tem, ou tem em parte.** O que já está pronto saiu da lista em 24/12/2026, a pedido do usuário; as 45 funções de cor (seções 10 e 11) saíram em 27/12/2026, depois de aprovadas; ao terminar uma
funcionalidade, tire o item daqui. São 415 itens com **Cobertura parcial no ClipForge**, com o que já existe descrito em cada um, e 745 sem cobertura. Em 01/01/2027, uma amostra de 60 foi conferida no código: os demais podem ter mudado. Os exemplos de uso saíram em 01/01/2027, para a lista ficar curta; estão no histórico do Git. «Vale incluir» traz o que outros programas acrescentam à mesma função.

O que já existe está descrito em: [Sequência e acabamento](index.html#sequencia-edicao) · [Cor](index.html#cor-funcoes) · [Prévia, QC e percepção](index.html#api-revisao-sequencia) · [Escuta A/B de redução de ruído](index.html#api-recuperacao-audio-sequencia) · [Tratamento de voz](index.html#tratamento-voz-sequencia) · [Legenda por palavra](index.html#legenda-por-palavra) · [Motor de animação](index.html#motor-animacao) · [Estúdio de pixel art](index.html#estudio-pixel) · [Cenário 3D](index.html#cenario-3d) · [Anúncios verticais](index.html#composicoes-verticais) · [Produção narrativa](index.html#producao-narrativa) · [Biblioteca](index.html#biblioteca)

# **1. Timeline e manipulação de clipes**

- **Timeline multitrilhas:** organização de vídeos, áudios, imagens, textos e efeitos em camadas independentes.
  **Cobertura parcial no ClipForge.** Sequência com faixas de vídeo, áudio, títulos e legendas.
- **Magnetic Timeline:** reorganização automática dos clipes para evitar espaços vazios e sobreposições indesejadas.
  **Cobertura parcial no ClipForge.** Aparar e apagar fecham o vazio, esticar e inserir empurram os seguintes, e arrastar um trecho sobre outro troca a ordem sem lacuna. Levar um trecho para um espaço livre ainda deixa o lugar dele vazio.
- **Rolling Edit:** movimentação do ponto de corte entre dois clipes sem alterar a duração total da sequência.
- **Slip Edit:** alteração do trecho utilizado de um vídeo sem alterar sua posição ou duração na timeline.
- **Slide Edit:** movimentação de um clipe ajustando a duração dos clipes adjacentes.
- **Rate Stretch:** ajuste da velocidade de reprodução pela alteração da duração do clipe.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Anúncio: o trecho inteiro cabe na duração pedida, com velocidade constante.
- **Replace Clip:** substituição de um clipe preservando sua posição e, quando possível, seus atributos.
  **Cobertura parcial no ClipForge.** B-roll e música podem ser trocados no mesmo lugar. O trecho de vídeo principal ainda não.
- **Snapping:** encaixe automático entre clipes, marcadores e pontos de corte.
  **Cobertura parcial no ClipForge.** O ímã da linha do tempo gruda a borda na linha, nos cortes e nas palavras da fala. Não há marcadores para grudar.
- **Track Lock:** bloqueio de trilhas contra alterações.
- **Track Visibility:** controle da visibilidade de uma trilha de vídeo.
  **Cobertura parcial no ClipForge.** A prévia pode mostrar uma faixa só. Não há botão para esconder uma faixa na montagem.
- **Track Solo:** reprodução isolada de uma trilha.
  **Cobertura parcial no ClipForge.** «Escutar o som», em Revisar, pode isolar uma faixa ou um item.
- **Clip Grouping:** agrupamento de múltiplos elementos.
  **Cobertura parcial no ClipForge.** Mover um trecho leva junto vídeo, som e legendas dele. Não dá para agrupar elementos escolhidos.
- **Link / Unlink:** associação ou separação entre áudio e vídeo.
  **Cobertura parcial no ClipForge.** Roteamento independente de vídeo e áudio do trecho, inclusive para retirar um componente da composição.
- **Nesting:** transformação de uma sequência inteira em um único elemento editável.
  **Cobertura parcial no ClipForge.** Uma peça do motor de animação entra na sequência como um item só. Uma sequência dentro de outra ainda não.
- **Compound Clips:** combinação de múltiplos clipes em um contêiner.
  **Cobertura parcial no ClipForge.** Uma peça animada inteira entra na sequência como um item só, que se move e se repete. Não dá para juntar itens já postos nela.
- **Adjustment Layers:** camadas que aplicam efeitos simultaneamente aos elementos inferiores.
  **Cobertura parcial no ClipForge.** No anúncio vertical, um ajuste de cor vale para o vídeo inteiro. Não há camada de ajuste na Edição.
- **Markers:** marcações temporais para referência.
- **Frame-by-frame Navigation:** navegação quadro a quadro.
  **Cobertura parcial no ClipForge.** A prévia da animação anda um quadro por vez. Na Edição, as setas fazem o mesmo com a régua da linha do tempo escolhida. Não há botão nem atalho geral.
- **Copy/Paste Attributes:** transferência de propriedades entre clipes.
  **Cobertura parcial no ClipForge.** Na Cor, a cor inteira de um trecho vai para os outros marcados. Enquadramento e efeitos, não.
- **Match Frame:** localização do quadro correspondente no arquivo original.
  **Cobertura parcial no ClipForge.** «Ver na gravação original», e o vínculo aos PTS de origem em «Detalhes técnicos».
- **Gap Removal:** identificação e remoção de espaços vazios.
  **Cobertura parcial no ClipForge.** O QC aponta lacunas. Aparar e Apagar perguntam se o espaço fecha ou fica vazio.
- **Multicam Editing:** alternância entre diferentes câmeras sincronizadas.
  **Cobertura parcial no ClipForge.** No anúncio vertical, as câmeras são alinhadas pelo som e a imagem de cada trecho sai da câmera escolhida. Falta a troca ao vivo, vendo todas.
- **Filmstrip:** visualização de miniaturas dos quadros de um clipe.
  **Cobertura parcial no ClipForge.** A prévia gera uma prancha amostrada de quadros, em uma execução da versão.

# **2. Transformação espacial e enquadramento**

- **Flip Horizontal:** espelhamento horizontal.
- **Flip Vertical:** espelhamento vertical.
- **Skew:** inclinação geométrica da imagem.
- **Perspective Transform:** alteração da perspectiva visual.
  **Cobertura parcial no ClipForge.** No Cenário 3D, um vídeo aparece em perspectiva na tela de um aparelho da sala. Não vale para imagem solta na Edição.
- **Corner Pin:** manipulação independente dos quatro cantos de uma imagem.
- **Stretch:** preenchimento do quadro por deformação das proporções.
  **Cobertura parcial no ClipForge.** A Edição estica largura e altura em separado, até 2 vezes. Não há opção de preencher o quadro de uma vez.
- **Aspect Ratio Conversion:** conversão entre formatos como 16:9, 9:16, 4:5 e 1:1.
  **Cobertura parcial no ClipForge.** A Edição compõe fontes de diferentes proporções para saída em pé (9:16) ou deitada (16:9). Não há 4:5 nem 1:1 nela.
- **Auto Reframe:** reenquadramento automático do conteúdo.
  **Cobertura parcial no ClipForge.** Na Edição, o recorte vertical acha um rosto ou acompanha uma pessoa. Só vale para 9:16 e não segue objetos.
- **Smart Crop:** recorte orientado pelo conteúdo visual.
  **Cobertura parcial no ClipForge.** O recorte assistido preserva um rosto ou a região marcada pela pessoa. Não reconhece textos nem objetos sozinho.
- **Safe Zones:** delimitação de áreas seguras para textos e elementos.
  **Cobertura parcial no ClipForge.** Preset de título na área segura da sequência. A folha de quadros do anúncio verifica áreas por destino.
- **Alignment:** alinhamento de elementos.
- **Distribution:** distribuição uniforme de elementos.
- **Grid Guides:** utilização de grades como referência visual.

# **3. Animações e Keyframes**

- **Effect Keyframes:** animação dos parâmetros de efeitos.
  **Cobertura parcial no ClipForge.** Brilho, contraste e saturação mudam ao longo do trecho. O desfoque é parado.
- **Mask Keyframes:** animação de máscaras.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a caixa de desfoque ou tarja anda e muda de tamanho por pontos marcados à mão. Só há caixa retangular.
- **Graph Editor:** edição gráfica das curvas de animação.
  **Cobertura parcial no ClipForge.** As curvas da Edição são ajustadas por números. Não há desenho da curva para arrastar.
- **Motion Path:** definição da trajetória de movimentação.
  **Vale incluir:** a linha desenhada por onde o objeto passa, para conferir antes do render (Blender, Maya, Cascadeur).
- **Path Animation:** movimentação ao longo de um caminho personalizado.
  **Cobertura parcial no ClipForge.** Na animação, só o lápis segue um caminho desenhado. Outros elementos andam em linha reta.
- **Motion Blur:** desfoque associado ao movimento.
  **Vale incluir:** o borrão real calculado pelo Blender no 3D, que custa tempo de render.
- **Bounce Animation:** simulação de movimento elástico ou de quique.
- **Spring Animation:** movimentação baseada em parâmetros de mola.
  **Cobertura parcial no ClipForge.** Na animação, títulos e cartões entram com a mola definida pela marca. A pessoa ainda não ajusta a mola em qualquer elemento.
- **Wiggle:** geração de movimentos aleatórios ou semialeatórios.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art treme a tela, e o card do anúncio dá uma tremida curta. A Edição e o motor ainda não têm.
  **Vale incluir:** o tremor no 3D como regra sobre o movimento, sem marcar quadros (Blender).
- **Loop Animation:** repetição contínua de uma animação.
  **Cobertura parcial no ClipForge.** Na animação, qualquer valor animado e uma animação Lottie podem repetir. Na Edição, só a imagem do trecho.
  **Vale incluir:** o laço de um clipe gerado por IA, com o primeiro e o último quadro iguais; e, no 3D, o fundo que renderiza um ciclo só e repete.
- **Ping-Pong Animation:** repetição alternada entre início e fim.
  **Cobertura parcial no ClipForge.** Existe em qualquer valor animado da animação e, na Edição, só na imagem do trecho.
- **Parenting:** vinculação das transformações de um elemento a outro.
  **Cobertura parcial no ClipForge.** Na animação, várias camadas andam, crescem e giram como uma só, e no Cenário 3D um objeto fica preso a outro. A Edição não tem vínculo.
  **Vale incluir:** o objeto 3D que leva outros junto, como a base que carrega as peças (Blender).
- **Null Objects:** objetos invisíveis utilizados como controladores.
  **Cobertura parcial no ClipForge.** Na animação, outras camadas podem seguir o valor ou o lugar de um grupo. A Edição não tem.
- **Expressions:** utilização de expressões matemáticas ou código para controlar propriedades.
  **Cobertura parcial no ClipForge.** Na animação, um valor segue o tempo ou outra camada por ligações prontas, sem fórmula. No anúncio vertical, a interface é movida por código em função do tempo. A Edição recusa fórmulas.
  **Vale incluir:** o mecanismo ligado, em que girar uma engrenagem move as outras na proporção certa (Blender).
- **Puppet Animation:** deformação e movimentação de partes específicas de uma imagem.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art move braços e pernas dos personagens dele. Não deforma uma ilustração qualquer.

# **4. Manipulação de tempo e velocidade**

- **Speed Control:** alteração da velocidade de reprodução.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem do trecho pode ficar mais lenta ou mais rápida. O som não muda de velocidade, e a Edição não tem o controle.
- **Slow Motion:** reprodução em câmera lenta.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Câmera lenta constante, com quadros interpolados, no anúncio.
- **Fast Motion:** reprodução acelerada.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Imagem acelerada até 30 vezes no anúncio.
- **Reverse Playback:** reprodução invertida.
- **Freeze Frame:** congelamento de um quadro.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Quadro congelado no anúncio, com a fala por cima.
- **Frame Hold:** manutenção de um quadro por determinado intervalo.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Quadro parado no anúncio e imagem parada sob a narração.
- **Speed Ramping:** transição gradual entre velocidades diferentes.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem acelera ou desacelera numa rampa por trecho. Não há várias mudanças no mesmo trecho nem na Edição.
- **Time Remapping:** controle independente da relação entre tempo original e tempo de reprodução.
- **Time Stretch:** expansão ou compressão da duração do conteúdo.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a imagem de um trecho é ajustada à duração. O som não estica nem encolhe.
- **Optical Flow:** geração de quadros intermediários baseada na estimativa de movimento.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Quadros intermediários por movimento na câmera lenta do anúncio.
- **Frame Blending:** combinação de quadros adjacentes para suavizar movimentos.
- **Frame Sampling:** seleção ou repetição de quadros existentes.
  **Cobertura parcial no ClipForge.** A Edição repete ou descarta quadros para chegar a 30 por segundo. Mudar velocidade assim só existe no anúncio vertical.
- **Frame Interpolation:** geração de quadros intermediários.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Quadros intermediários na câmera lenta do anúncio.
- **Time Lapse:** compressão temporal de acontecimentos longos.
  **Cobertura parcial no ClipForge.** No anúncio vertical, um trecho pode correr até 30 vezes mais rápido. Horas em poucos segundos pedem mais que isso.
- **Hyperlapse:** compressão temporal combinada com deslocamento de câmera.
- **Boomerang:** reprodução normal seguida de reprodução invertida.
  **Vale incluir:** o vai e volta só no tempo de um elemento (Cavalry, Apple Motion).
- **Pitch Preservation:** preservação da tonalidade da voz ao alterar a velocidade do áudio.
- **Loop Playback:** repetição de determinado intervalo.
  **Cobertura parcial no ClipForge.** A prévia da animação repete a peça inteira. Não dá para repetir só um intervalo.
  **Vale incluir:** a repetição só no tempo de um elemento, enquanto o resto da cena segue (Cavalry, Apple Motion).
- **Temporal Offset:** deslocamento temporal entre camadas.
  **Cobertura parcial no ClipForge.** Na animação, cada camada começa no quadro que a pessoa quiser. Não há efeito que crie as cópias atrasadas.
  **Vale incluir:** a entrada em onda, com um só ajuste para o atraso entre dezenas de elementos (Cavalry, After Effects, Figma).
- **Frame Rate Conversion:** conversão entre diferentes taxas de quadros.
  **Cobertura parcial no ClipForge.** A sequência compõe fontes CFR ou VFR na grade fixa de 30 fps.

# **5. Cortes e mecanismos de montagem**

- **Match Cut:** conexão entre cenas por semelhança visual, sonora ou de movimento.
- **J-Cut:** início do áudio da próxima cena antes da troca de imagem.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a fala de um trecho pode tocar sobre a imagem de outra fonte. Na Edição não há esse corte pronto.
- **L-Cut:** continuação do áudio da cena anterior após a troca de imagem.
  **Cobertura parcial no ClipForge.** A imagem de apoio cobre a emenda com a fala contínua. Falta escolher quanto o som continua depois do corte.
- **Reaction Cut:** alternância para a reação de uma pessoa.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Contraplano de quem reage, com a fala do outro.
- **Cut on Action:** corte realizado durante um movimento.
- **Beat Cutting:** sincronização dos cortes com batidas musicais.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a virada da música cai na palavra escolhida, e a trilha gerada pode escolher o andamento para os cortes informados caírem na batida. O corte não se move para a batida de uma música pronta.
- **Silence Cutting:** remoção de intervalos sem fala.
  **Cobertura parcial no ClipForge.** A partir de um alerta de silêncio, o editor pode revisar uma proposta de encurtamento entre duas palavras indexadas, ajustar a margem nas bordas e ouvir o A/B antes de aplicar o corte.
- **Pause Shortening:** redução da duração de pausas sem eliminá-las completamente.
  **Cobertura parcial no ClipForge.** Inspecione os alertas de silêncio e ajuste as bordas com trim.
- **Filler Word Removal:** remoção de vícios de linguagem e hesitações.
- **Scene Detection:** identificação automática de mudanças de cena.
  **Cobertura parcial no ClipForge.** «Tirar pausas», em Revisar, também sinaliza mudanças de cena por contraste na janela revisada.
- **Shot Boundary Detection:** identificação dos limites entre tomadas.
  **Cobertura parcial no ClipForge.** O alerta mostra o quadro anterior e o inicial da mudança detectada.
- **Text-Based Editing:** manipulação dos cortes por meio da transcrição.
  **Cobertura parcial no ClipForge.** Trim e inserção ancorados aos índices inclusivos de palavras.
- **Multi-camera Switching:** alternância entre diferentes fontes de vídeo.
  **Cobertura parcial no ClipForge.** No anúncio vertical, cada trecho escolhe de qual câmera sai a imagem. A Edição usa um original só.
- **Audio-based Cutting:** determinação de cortes com base em eventos sonoros.
  **Cobertura parcial no ClipForge.** Os cortes podem partir de palavras e de alertas de silêncio. Risadas, batidas e outros sons não são reconhecidos.

# **6. Transições**

- **Spin Transition:** transição por rotação.
- **Whip Pan:** transição simulando movimentação rápida de câmera.
  **Cobertura parcial no ClipForge.** Existe no estúdio de pixel art. Não junta tomadas filmadas.
- **Motion Blur Transition:** transição com desfoque de movimento.
- **Glitch Transition:** transição simulando falhas digitais.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Janelas de glitch no anúncio, na imagem e na interface.
- **Blur Transition:** transição por desfoque.
- **RGB Split Transition:** separação temporária dos canais de cor.
  **Cobertura parcial no ClipForge.** O glitch do anúncio vertical separa os canais de cor por um instante. Não é uma transição escolhida à parte.
- **Light Leak Transition:** transição simulando vazamento de luz.
- **Film Burn:** transição simulando queima de película.
- **Mask Transition:** transição utilizando máscaras.
  **Cobertura parcial no ClipForge.** No Cenário 3D, uma pilastra esconde a troca de sala. Não há máscara feita com um objeto filmado.
- **Luma Transition:** transição baseada na luminosidade dos pixels.
- **Morph Transition:** transformação gradual entre duas imagens.
- **Seamless Transition:** transição que busca continuidade visual entre cenas.
  **Cobertura parcial no ClipForge.** No Cenário 3D, a câmera desliza de uma sala a outra com o corte escondido. Não vale para tomadas filmadas.
- **3D Transition:** transição utilizando transformações tridimensionais.
- **Custom Transition:** criação de transições personalizadas com efeitos, máscaras e keyframes.
  **Cobertura parcial no ClipForge.** A Edição deixa escolher tipo, duração e curva da transição. Não dá para criar uma nova com máscaras e pontos-chave.

# **7. Máscaras, recortes e isolamento**

- **Rectangle Mask:** máscara retangular.
  **Cobertura parcial no ClipForge.** Na Cor, a janela retangular limita uma correção. No anúncio vertical, uma região retangular recebe desfoque ou tarja. Outros efeitos não ficam presos à região.
- **Ellipse Mask:** máscara elíptica.
  **Cobertura parcial no ClipForge.** Na Cor, a janela elíptica limita uma correção de cor. Não recorta a imagem nem prende outros efeitos.
- **Polygon Mask:** máscara poligonal.
  **Cobertura parcial no ClipForge.** Na Cor, a janela de 3 a 32 pontos limita uma correção de cor. Não recorta a imagem nem prende outros efeitos.
- **Freehand Mask:** máscara desenhada manualmente.
- **Bezier Mask:** máscara com curvas ajustáveis.
- **Linear Gradient Mask:** máscara com transparência gradual linear.
  **Cobertura parcial no ClipForge.** Na Cor, a janela em degradê limita uma correção. No anúncio vertical, a borda de uma camada pode sumir aos poucos de um lado. Não mistura duas imagens.
- **Radial Gradient Mask:** máscara com transparência gradual radial.
  **Cobertura parcial no ClipForge.** A vinheta do anúncio vertical escurece as bordas com suavidade. O centro e o tamanho não são ajustáveis.
- **Mask Feather:** suavização das bordas da máscara.
  **Cobertura parcial no ClipForge.** A borda das máscaras da Cor e a das camadas do anúncio vertical são suaves. Não há máscara para outros efeitos.
- **Mask Expansion:** expansão ou contração da área mascarada.
  **Cobertura parcial no ClipForge.** No anúncio vertical, dá para apertar a borda do recorte da pessoa. Não há margem para outras áreas.
- **Mask Opacity:** controle da intensidade da máscara.
  **Cobertura parcial no ClipForge.** Cada parte de uma máscara da Cor tem força própria. Só vale para cor.
- **Mask Inversion:** inversão da região selecionada.
  **Cobertura parcial no ClipForge.** A máscara da Cor e cada parte dela podem ser invertidas. Só vale para cor.
- **Mask Tracking:** movimentação automática da máscara acompanhando um objeto.
  **Cobertura parcial no ClipForge.** Na Cor, a janela segue um rosto sozinha ou anda por pontos. No anúncio vertical, o desfoque anda por pontos postos à mão. Não segue outros objetos.
- **Chroma Key:** remoção de uma cor específica do vídeo.
- **Green Screen:** isolamento de elementos sobre fundo verde.
- **Blue Screen:** isolamento de elementos sobre fundo azul.
- **Luma Key:** isolamento com base na luminosidade.
- **Color Key:** isolamento com base em valores de cor.
  **Cobertura parcial no ClipForge.** Na Cor, uma faixa de cor escolhe onde a correção vale. Não deixa a região transparente.
- **Difference Key:** isolamento por diferença entre imagens.
- **Rotoscoping:** isolamento de elementos ao longo dos quadros.
  **Cobertura parcial no ClipForge.** O anúncio vertical recorta pessoas automaticamente e as põe sobre outra imagem. Não há recorte manual nem de objetos.
- **AI Rotoscoping:** isolamento automatizado de pessoas e objetos.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Recorte automático de pessoa com RVM.
- **Background Removal:** remoção automática do fundo.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Recorte sem fundo, sem chroma key.
- **Background Replacement:** substituição do cenário original.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Pessoa sobre site, imagem ou sala 3D.
- **Garbage Matte:** remoção de regiões indesejadas ao redor do elemento principal.
- **Spill Suppression:** remoção de reflexos da cor utilizada no chroma key.
- **Edge Refinement:** refinamento das extremidades do recorte.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Níveis da borda que tiram o halo do recorte.
- **Hair Masking:** isolamento detalhado de cabelos e fios.
  **Cobertura parcial no ClipForge.** O recorte de pessoa do anúncio vertical tem borda semitransparente. Não há ajuste próprio para fios de cabelo.
- **Alpha Matte:** utilização da transparência de uma camada como máscara.
- **Luma Matte:** utilização da luminosidade de uma camada como máscara.
- **Depth Mask:** isolamento baseado na profundidade estimada da cena.
- **Semantic Segmentation:** separação de elementos por categorias semânticas, como pessoa, céu e vegetação.
  **Cobertura parcial no ClipForge.** O programa separa pessoa e fundo. Céu, vegetação e outras categorias não.

# **8. Tracking e rastreamento**

- **Point Tracking:** rastreamento de um ponto específico da imagem.
- **Two-Point Tracking:** rastreamento de dois pontos para estimar posição, escala e rotação.
- **Multi-Point Tracking:** rastreamento simultâneo de múltiplos pontos.
- **Planar Tracking:** rastreamento de superfícies planas em perspectiva.
- **Object Tracking:** acompanhamento de objetos.
- **Face Detection:** identificação de rostos presentes no quadro.
  **Cobertura parcial no ClipForge.** O rosto achado orienta o recorte vertical na Edição e no anúncio, com conferência da pessoa. A censura precisa ser marcada à mão.
- **Face Tracking:** acompanhamento da posição de rostos.
  **Cobertura parcial no ClipForge.** A Skill de Anúncios verticais relocaliza o rosto periodicamente em bruto longo.
- **Facial Landmark Tracking:** rastreamento de olhos, boca, nariz e outros pontos faciais.
- **Eye Tracking:** acompanhamento da posição dos olhos.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a direção do olhar é medida para escolher tomadas. Nenhum efeito acompanha os olhos.
- **Body Tracking:** acompanhamento da movimentação corporal.
- **Pose Estimation:** identificação da posição das articulações.
- **Hand Tracking:** rastreamento das mãos.
- **Multi-object Tracking:** rastreamento simultâneo de múltiplos objetos.
- **Object Re-identification:** recuperação da identidade de um objeto após desaparecer temporariamente.
  **Cobertura parcial no ClipForge.** O recorte que segue a pessoa volta a achá-la quando ela reaparece parecida. Só vale para pessoas.
- **Camera Tracking:** reconstrução da movimentação da câmera.
- **3D Camera Tracking:** estimativa da movimentação da câmera em espaço tridimensional.
  **Vale incluir:** a câmera de um vídeo filmado recuperada no Blender, de graça, com conferência manual em cada tomada; por comando, sem abrir a tela, não confirmado.
- **Surface Tracking:** acompanhamento de superfícies deformáveis.
- **Motion Tracking:** acompanhamento da movimentação visual.
- **Motion Prediction:** estimativa da posição futura de um objeto.
- **Occlusion Handling:** tratamento de situações em que o objeto fica encoberto.
  **Cobertura parcial no ClipForge.** O recorte que segue a pessoa aguenta falhas curtas e avisa quando a perde. Só vale para pessoas.
- **Tracking Data Export:** exportação dos dados de rastreamento.
  **Cobertura parcial no ClipForge.** O caminho calculado para seguir a pessoa sai num relatório que a Edição reutiliza. Não há arquivo para outros programas.
- **Tracking Attachment:** vinculação de textos, imagens ou efeitos ao objeto rastreado.
  **Cobertura parcial no ClipForge.** No anúncio vertical, marcas acompanham um site gravado que rola. Não seguem objetos filmados.
- **Active Speaker Detection:** identificação da pessoa que está falando.
  **Cobertura parcial no ClipForge.** No anúncio vertical, o mapa de vozes separa quem fala por volume ou altura da voz. Não diz sozinho qual rosto está falando.
- **Speaker-following Camera:** reenquadramento orientado pelo falante ativo.
- **Automatic Censor Tracking:** acompanhamento automático de elementos que precisam ser censurados.
  **Cobertura parcial no ClipForge.** No anúncio vertical, desfoque e tarja acompanham por pontos postos à mão. O acompanhamento não é automático.

# **9. Estabilização e correção de câmera**

- **Video Stabilization:** redução de movimentações indesejadas.
- **Warp Stabilization:** estabilização por transformação espacial de regiões da imagem.
- **Perspective Stabilization:** estabilização utilizando correções de perspectiva.
- **Translation Stabilization:** correção de deslocamentos horizontais e verticais.
- **Rotation Stabilization:** correção de rotações.
- **Horizon Leveling:** alinhamento automático do horizonte.
- **Rolling Shutter Correction:** correção de deformações provocadas pela leitura sequencial do sensor.
- **Lens Distortion Correction:** correção das distorções ópticas da lente.
- **Fisheye Correction:** correção de distorções de lentes grande-angulares.
- **Lens Profile Correction:** aplicação de correções específicas para determinada lente.
- **Auto Crop Stabilization:** recorte automático das bordas resultantes da estabilização.
- **Camera Shake:** simulação de tremores de câmera.
  **Cobertura parcial no ClipForge.** Só o estúdio de pixel art treme a tela inteira. Não vale para vídeo filmado.
  **Vale incluir:** a câmera na mão, com o balanço de quem anda, e o tranco no instante de uma batida (Cinema 4D, Unity Cinemachine).
- **Dolly Zoom:** simulação ou criação de alterações combinadas de perspectiva e distância focal.
- **Parallax Effect:** simulação de profundidade pela movimentação independente de camadas.
  **Cobertura parcial no ClipForge.** As cenas em perspectiva do motor têm profundidade quando a câmera anda. Não separa planos de uma foto.

# **12. Instrumentos de análise de imagem**

- **Histogram:** análise da distribuição de luminosidade e cores.
- **False Color:** representação da exposição por cores artificiais.
- **Zebra Pattern:** identificação de regiões que atingem determinados níveis de exposição.
- **Focus Peaking:** destaque das regiões com maior nitidez aparente.
- **Pixel Inspector:** inspeção dos valores individuais dos pixels.
- **Split View:** comparação simultânea entre versões.
  **Cobertura parcial no ClipForge.** Prévia põe a composição e a referência lado a lado no mesmo quadro de saída.
- **Gamut Warning:** identificação de cores fora do espaço cromático de destino.

# **13. Efeitos visuais — VFX**

- **Directional Blur:** desfoque orientado por direção.
- **Radial Blur:** desfoque radial.
- **Zoom Blur:** desfoque simulando aproximação.
- **Lens Blur:** simulação de desfoque óptico.
- **Depth of Field:** simulação de profundidade de campo.
- **Bokeh:** simulação de pontos luminosos desfocados.
- **Mosaic:** pixelização de regiões.
  **Cobertura parcial no ClipForge.** No anúncio vertical, rostos e placas podem ser escondidos com desfoque ou tarja. Não há efeito de mosaico.
- **Sharpen:** aumento de nitidez.
- **Unsharp Mask:** aumento de nitidez por contraste localizado.
- **Glow:** geração de brilho ao redor de elementos luminosos.
- **Bloom:** dispersão de luminosidade em regiões brilhantes.
- **Lens Flare:** simulação de reflexos internos de lentes.
- **Light Rays:** simulação de raios luminosos.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art desenha fachos de luz e raios de sol. Não vale para vídeo filmado.
- **Inner Shadow:** geração de sombras internas.
- **Outer Glow:** brilho externo.
- **Inner Glow:** brilho interno.
- **Chromatic Aberration:** separação cromática simulando imperfeições ópticas.
- **RGB Split:** deslocamento independente dos canais de cor.
  **Cobertura parcial no ClipForge.** O glitch do anúncio vertical já desloca as cores. A força não é ajustável.
- **VHS Effect:** simulação de gravações analógicas.
- **CRT Effect:** simulação de monitores antigos.
- **Scanlines:** geração de linhas horizontais.
- **Posterize:** redução da quantidade de níveis tonais.
- **Posterize Time:** redução aparente da taxa de quadros.
- **Pixelation:** redução aparente da resolução.
- **Noise:** adição de ruído visual.
  **Cobertura parcial no ClipForge.** O motor de animação e a Cor, na Edição, põem grão ajustável. Não há ruído de outro tipo.
- **Distortion:** deformação da imagem.
- **Wave Warp:** deformação por ondas.
- **Displacement Map:** deformação orientada por outra imagem.
- **Turbulent Displace:** deformação procedural irregular.
- **Liquify:** manipulação localizada dos pixels.
- **Mirror:** criação de reflexos simétricos.
- **Kaleidoscope:** repetição simétrica de padrões.
- **Echo:** repetição de imagens em diferentes intervalos temporais.
- **Ghosting:** sobreposição de rastros temporais.
- **Double Exposure:** combinação de duas imagens sobrepostas.
  **Cobertura parcial no ClipForge.** Na animação, uma imagem semitransparente pode ficar sobre outra. Não há mistura própria para esse efeito.
- **Strobe:** alternância rápida de estados visuais.
  **Vale incluir:** o piscar só de um elemento, e não da imagem toda (Cavalry, Apple Motion).
- **Flicker:** variação intermitente de luminosidade.
  **Cobertura parcial no ClipForge.** No Cenário 3D, uma lâmpada pode piscar. Não vale para vídeo já gravado.
- **Edge Detection:** identificação e destaque de contornos.
- **Emboss:** simulação de relevo.
- **Oil Paint:** estilização semelhante à pintura.
- **Cartoon Effect:** estilização semelhante a desenhos.
- **Sketch Effect:** simulação de desenhos feitos à mão.
- **Halftone:** simulação de impressão por pontos.
- **Old Film:** simulação de películas antigas.
- **Film Scratches:** simulação de riscos em película.
- **Water Ripple:** simulação de ondulações aquáticas.
- **Heat Distortion:** simulação de distorções provocadas por calor.
- **Screen Reflection:** simulação de reflexos em superfícies.
  **Cobertura parcial no ClipForge.** No Cenário 3D, a tela de um aparelho faz parte da sala renderizada. Não há reflexo para uma tela posta sobre filmagem.
- **Artificial Relighting:** alteração simulada da iluminação da cena.
  **Cobertura parcial no ClipForge.** A pessoa filmada pode acompanhar a luz da sala do Cenário 3D. Não há troca de luz numa filmagem comum.

# **14. Composição visual — Compositing**

- **Node Compositing:** combinação de elementos por nós conectados.
- **Blend Modes:** modos matemáticos de combinação entre pixels.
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
- **Straight Alpha:** interpretação de transparência independente dos canais RGB.
- **Merge:** combinação de múltiplas fontes visuais.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Primeiro plano sobre outro fundo.
- **Clean Plate:** utilização de uma imagem limpa do cenário.
- **Object Removal:** remoção de objetos indesejados.
- **Content-Aware Fill:** preenchimento de regiões removidas com conteúdo estimado.
- **Inpainting:** reconstrução de regiões ausentes.
- **Screen Replacement:** substituição do conteúdo de telas.
- **Sky Replacement:** substituição do céu.
- **Set Extension:** expansão virtual do cenário.
- **Matte Painting:** integração de cenários digitais.
  **Cobertura parcial no ClipForge.** O Cenário 3D cria salas que não precisam ser filmadas. Não estende nem pinta um cenário real.
- **Reflection Compositing:** composição de reflexos.
- **Shadow Compositing:** integração de sombras.
  **Cobertura parcial no ClipForge.** A pessoa filmada ganha sombra no chão da sala 3D. Um objeto virtual sobre filmagem real não.
  **Vale incluir:** o chão invisível que só recebe a sombra do objeto 3D sobre a filmagem (Shadow Catcher, no Blender).
- **Light Wrap:** simulação da interação da iluminação do fundo com as bordas do objeto.
- **Depth Compositing:** composição baseada em informações de profundidade.
  **Cobertura parcial no ClipForge.** No Cenário 3D, um móvel pode ficar na frente da pessoa. Não calcula distância numa filmagem.
- **Multi-pass Compositing:** combinação de diferentes passes de renderização.
  **Vale incluir:** o render 3D separado em luz, sombra e cor, para acertar sem renderizar de novo (Blender).

# **15. Textos e tipografia**

- **Kerning:** ajuste do espaçamento entre pares de caracteres.
- **Leading:** ajuste do espaçamento entre linhas.
- **Baseline Shift:** deslocamento vertical dos caracteres.
  **Cobertura parcial no ClipForge.** As fórmulas da animação aceitam números elevados e rebaixados. Os outros textos não.
- **Text Justification:** justificação do texto.
- **Text Gradient:** aplicação de degradês.
- **Text on Path:** posicionamento de texto ao longo de uma trajetória.
- **Text Warp:** deformação do texto.
- **3D Text:** criação de texto tridimensional.
  **Vale incluir:** o texto com volume e quina arredondada feito no Blender, por código.
- **Text Extrusion:** adição de profundidade ao texto.
- **Line Animation:** animação individual de linhas.
  **Cobertura parcial no ClipForge.** Na animação, uma sigla se abre linha por linha. Na Edição, cada linha precisa ser um título separado.
  **Vale incluir:** o traço que aparece sozinho dentro da cena 3D (Build, no Blender).
- **Rolling Credits:** animação de créditos.
- **Lower Thirds:** identificação visual de pessoas ou informações na parte inferior da tela.
  **Cobertura parcial no ClipForge.** Um título com tempo próprio pode mostrar nome e cargo. Não há modelo pronto para isso.

# **16. Legendas e transcrição**

- **Sentence-level Timing:** sincronização por sentenças.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Uma legenda por frase no anúncio, no tempo da fala.
- **Character-level Timing:** sincronização individual de caracteres.
- **Speaker Diarization:** separação da transcrição por falante.
  **Cobertura parcial no ClipForge.** O anúncio vertical separa duas vozes por volume ou altura. Não separa vários participantes na transcrição do projeto.
- **Speaker Identification:** associação de falas a identidades conhecidas.
- **Language Detection:** identificação automática do idioma.
  **Cobertura parcial no ClipForge.** O programa de transcrição sabe achar o idioma. O aplicativo usa o idioma que está na configuração.
- **Subtitle Translation:** tradução de legendas.
  **Cobertura parcial no ClipForge.** A tradução é feita pelo agente, à mão, seguindo a Skill de edição. O programa não traduz sozinho.
- **Bilingual Captions:** exibição simultânea de legendas em dois idiomas.
- **Forced Alignment:** alinhamento temporal entre uma transcrição existente e o áudio.
  **Cobertura parcial no ClipForge.** Um texto corrigido herda os tempos das palavras ouvidas. Não alinha um roteiro inteiro à gravação.
- **Keyword Coloring:** aplicação de cores específicas a palavras-chave.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Cor própria para a palavra-chave; problema e solução em cores diferentes.
- **Emoji Insertion:** inserção de emojis associados ao conteúdo.
- **Automatic Line Breaking:** quebra automática de linhas.
  **Cobertura parcial no ClipForge.** A revisão de legibilidade propõe quebras editáveis no cue selecionado e mostra uma comparação visual, preservando texto e sincronização.
- **Punctuation Restoration:** restauração automática da pontuação.
- **Profanity Filtering:** filtragem ou censura de palavras.
- **Collision Avoidance:** reposicionamento para evitar sobreposição com elementos visuais.
  **Cobertura parcial no ClipForge.** A Edição sugere outra posição quando a legenda bate num título ou nos botões do Reels. O clipe montado avisa quando um texto cobre um rosto, sem sugerir outro lugar. Gráficos são conferidos só na animação.
- **Closed Captions:** legendas que podem ser ativadas ou desativadas pelo espectador.
- **Subtitle Import:** importação de arquivos de legenda.
- **Subtitle Export:** exportação em formatos como SRT, VTT, ASS e TTML.
  **Cobertura parcial no ClipForge.** A transcrição grava um arquivo SRT na pasta do projeto. Não há exportação pela tela nem outros formatos.
- **Transcript Search:** pesquisa por palavras na transcrição.

# **17. Edição e manipulação de áudio**

- **Audio Mixer:** controle centralizado de múltiplas fontes sonoras.
  **Cobertura parcial no ClipForge.** Mixagem da sequência com ganho, balanço e silêncio por faixa. No pixel art, a música tem volume, posição e sala por instrumento, escritos em código.
- **Mono Conversion:** conversão para áudio mono.
- **Channel Mapping:** associação de canais de entrada e saída.
- **Audio Crossfade:** transição gradual entre dois áudios.
  **Cobertura parcial no ClipForge.** Cada trecho tem entrada e saída suaves, sem estalo. Os dois sons ainda não se cruzam sozinhos.
- **Audio Automation:** registro e reprodução de alterações de parâmetros ao longo do tempo.
  **Cobertura parcial no ClipForge.** A automação da sequência cobre ganho e balanço. Dentro da música criada, os ajustes são automáticos, sem curva para desenhar.
- **Peak Normalization:** normalização baseada nos picos.
- **Automatic Gain Control:** controle automático de ganho.
- **Audio Synchronization:** sincronização entre arquivos de áudio e vídeo.
  **Cobertura parcial no ClipForge.** O anúncio vertical calcula quanto deslocar cada gravação pelo som. A troca pelo microfone externo é feita à mão.
- **Waveform Synchronization:** sincronização por comparação das ondas sonoras.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Deslocamento achado pela semelhança do som.
- **Timecode Synchronization:** sincronização por códigos temporais.
- **Voice-over Recording:** gravação de narração diretamente na timeline.
- **Audio Replacement:** substituição do áudio original.
  **Cobertura parcial no ClipForge.** No anúncio vertical, a voz pode vir de uma gravação e a imagem de outra. A Edição não troca o som do original.
- **Audio Time Stretch:** alteração da duração do áudio.
- **Pitch Shift:** alteração da tonalidade sonora.
- **Formant Shift:** alteração das características de ressonância da voz.
- **Phase Inversion:** inversão da polaridade do sinal.
- **Channel Separation:** separação dos canais de áudio.
- **Audio Bussing:** agrupamento de sinais em barramentos.
- **Submix:** mixagem intermediária de um conjunto de trilhas.
- **Send/Return:** encaminhamento de sinais para processamento compartilhado.

# **18. Processamento e tratamento de áudio**

- **Equalizer (EQ):** ajuste de faixas de frequência.
  **Cobertura parcial no ClipForge.** No tratamento de voz da Edição, corpo e clareza mexem em faixas fixas, com um controle de força cada. Não há escolha de frequência, ganho ou largura.
- **Parametric EQ:** equalização com frequência, ganho e largura de banda ajustáveis.
- **Graphic EQ:** equalização por bandas predefinidas.
- **High-pass Filter:** remoção de frequências abaixo de determinado limite.
  **Cobertura parcial no ClipForge.** Corte de graves do tratamento de voz: 24 dB por oitava, de 60 a 150 Hz, só na voz da sequência.
- **Low-pass Filter:** remoção de frequências acima de determinado limite.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art abafa a voz conforme a distância. A Edição não tem o controle. Um trecho da música do pixel art também pode soar como celular.
- **Band-pass Filter:** preservação de uma faixa específica.
  **Cobertura parcial no ClipForge.** No pixel art, um trecho da música ou alguns efeitos podem soar como celular ou alto-falante pequeno. A faixa é fixa.
- **Notch Filter:** remoção de uma faixa estreita de frequência.
- **Compressor:** redução da diferença entre sons fortes e fracos.
  **Cobertura parcial no ClipForge.** No tratamento de voz, razão de até 5:1 com um controle de força. Limiar, ataque e soltura são fixos.
- **Multiband Compressor:** compressão independente por faixa de frequência.
- **Expander:** ampliação da faixa dinâmica.
- **Noise Gate:** atenuação de sinais abaixo de determinado limite.
  **Cobertura parcial no ClipForge.** O anúncio vertical aplica um gate leve sozinho. Não há controle na Edição.
- **De-noise:** redução de ruído de fundo.
  **Cobertura parcial no ClipForge.** O tratamento de voz reduz até 18 dB do ruído contínuo, e o limpador de voz, opcional, tira mais. Só vale para a voz da sequência.
- **De-hum:** remoção de zumbidos.
- **De-click:** remoção de estalos.
- **De-crackle:** remoção de crepitações.
- **De-clip:** reconstrução de sinais com saturação.
- **De-reverb:** redução da reverberação.
- **Wind Noise Removal:** redução de ruídos provocados pelo vento.
  **Cobertura parcial no ClipForge.** Corte de graves, redução de ruído e limpador de voz, que separa a fala do resto. Não há tratamento próprio para rajadas.
- **Breath Reduction:** redução dos sons de respiração.
- **Plosive Removal:** redução de impactos sonoros provocados por consoantes.
- **Voice Isolation:** isolamento da voz.
  **Cobertura parcial no ClipForge.** O limpador de voz da Edição separa a fala do barulho. Com muita gente falando em volta, pode comer palavras.
- **Dialogue Enhancement:** melhoria da inteligibilidade das falas.
  **Cobertura parcial no ClipForge.** Tratamento de voz da Edição, com limpador opcional e escuta de antes e depois. Não recupera fala coberta por outras vozes.
- **Spectral Repair:** correção de regiões específicas do espectro sonoro.
- **Audio Restoration:** recuperação de gravações degradadas.
  **Cobertura parcial no ClipForge.** Tratamento de voz: graves, ruído, limpador, tom, «s» e compressão. Não há conserto de som estourado, estalos, zumbido nem eco.
- **Dereverberation:** redução da ambiência acústica capturada.
- **Dialogue Leveling:** uniformização do volume das falas.
  **Cobertura parcial no ClipForge.** O anúncio vertical iguala o volume da fala de cada trecho. A Edição não iguala os participantes sozinha.
- **Source Separation:** separação de fontes sonoras presentes em uma mesma gravação.
- **Vocal Removal:** remoção ou atenuação de vocais.
- **Instrument Isolation:** isolamento de instrumentos.
- **Reverb:** simulação de reverberação.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art põe a voz e os efeitos dentro de um lugar com eco. A Edição não tem. Cada instrumento da música do pixel art tem o seu lugar na sala, e a trilha do anúncio usa um eco pronto.
- **Delay:** repetição temporal do áudio.
- **Echo:** geração de ecos.
  **Cobertura parcial no ClipForge.** Só no chip do pixel art e no arpejo da trilha do anúncio.
- **Chorus:** simulação de múltiplas fontes sonoras.
- **Flanger:** combinação modulada de sinais com atraso.
- **Phaser:** alteração modulada das relações de fase.
- **Distortion:** distorção do sinal.
- **Saturation:** simulação de saturação harmônica.
  **Cobertura parcial no ClipForge.** Só na guitarra surf do pixel art e no bumbo do anúncio, sem controle livre.
- **Stereo Widening:** ampliação da sensação espacial estéreo.
- **Spatial Audio:** posicionamento de fontes em espaço sonoro.
  **Cobertura parcial no ClipForge.** No pixel art, voz e instrumentos têm lado e distância em estéreo. Não há som em volta.
- **Surround Sound:** mixagem multicanal.
- **Voice Changer:** modificação das características de uma voz.
  **Cobertura parcial no ClipForge.** No pixel art, a voz pode ganhar um toque de robô, com força escolhida.

# **19. Análise e sincronização sonora**

- **Beat Detection:** identificação automática de batidas musicais.
  **Cobertura parcial no ClipForge.** O programa mede o andamento e a virada da música. Não mostra cada batida.
- **BPM Detection:** identificação do andamento musical.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Andamento medido em cada faixa do catálogo. No pixel art, o andamento da música composta já sai da partitura.
- **Beat Markers:** geração de marcadores nas batidas.
  **Cobertura parcial no ClipForge.** A música composta no pixel art grava o pulso de cada trecho num arquivo. A Edição não o lê.
- **Downbeat Detection:** identificação do início dos compassos.
- **Audio Onset Detection:** identificação do início de eventos sonoros.
- **Transient Detection:** identificação de mudanças rápidas de amplitude.
- **Audio Peak Detection:** identificação de picos sonoros.
- **Music Detection:** identificação de trechos contendo música.
- **Sound Event Detection:** identificação de eventos sonoros específicos.
- **Laughter Detection:** identificação de risadas.
- **Applause Detection:** identificação de aplausos.
- **Scream Detection:** identificação de gritos.
- **Audio Classification:** classificação de diferentes tipos de sons.
- **Audio Fingerprinting:** identificação de gravações por características acústicas.
- **Automatic Beat Sync:** sincronização de elementos visuais com batidas.
  **Cobertura parcial no ClipForge.** A música gerada se ajusta ao vídeo: no anúncio, aos cortes informados; no pixel art, aos planos e às falas. Cortes e transições não se movem para seguir uma música pronta.
- **Audio-reactive Animation:** animações controladas por propriedades do áudio.
  **Vale incluir:** o volume ou uma faixa do som movendo qualquer coisa da cena 3D (Blender 5.2, a versão instalada).
- **Audio-driven Keyframes:** geração de keyframes a partir de sinais sonoros.
- **Music Remix:** adaptação da duração de uma música preservando sua estrutura.
  **Cobertura parcial no ClipForge.** Uma música gerada pelo próprio programa pode ser refeita em outra duração. Músicas prontas não. Vale no anúncio e no pixel art.
- **Music Loop Detection:** identificação de regiões adequadas para repetição.
- **Spectrum Analyzer:** visualização da distribuição de frequências.
- **Spectrogram:** representação temporal das frequências.
- **Peak Meter:** monitoramento dos picos de áudio.
  **Cobertura parcial no ClipForge.** QC informa o pico de amostra da mixagem em dBFS. O ajuste de volume da Edição e o comando de som do pixel art também medem o pico real.
- **Phase Meter:** análise das relações de fase entre canais.
- **Dynamic Range Analysis:** análise da faixa dinâmica.
- **Audio/Video Drift Detection:** identificação de perda progressiva de sincronização.
  **Cobertura parcial no ClipForge.** QC confere o mapeamento temporal da fonte e a diferença de início e duração dos streams.

# **20. Design gráfico e elementos visuais**

- **Shape Layers:** criação de formas vetoriais.
  **Cobertura parcial no ClipForge.** Há retângulos no carrossel e retângulos, linhas e setas na animação. Faltam formas livres.
- **Ellipse Tool:** criação de círculos e elipses.
  **Cobertura parcial no ClipForge.** A animação tem anel de progresso e círculo desenhado à mão. Não há círculo ou elipse livre.
- **Polygon Tool:** criação de polígonos.
- **Pen Tool:** criação de formas e trajetórias personalizadas.
  **Cobertura parcial no ClipForge.** A animação desenha uma linha por pontos informados. Não há caneta na tela nem forma fechada.
- **Path Editing:** manipulação de trajetórias vetoriais.
- **Gradient Fill:** preenchimento por degradê.
- **Boolean Operations:** união, interseção e subtração entre formas.
- **Path Repeater:** repetição automática de formas.
  **Cobertura parcial no ClipForge.** Na animação, um desenho se repete em linha, grade, círculo, espalhado ou por um caminho, cada cópia no seu tempo. A Edição não tem isso.
- **Stickers:** inserção de adesivos gráficos.
  **Cobertura parcial no ClipForge.** A animação tem um mascote que reage no canto. Não há coleção de adesivos.
- **Timers:** criação de temporizadores.
  **Cobertura parcial no ClipForge.** Um número animado pode contar de um valor a outro. Não há relógio com minutos e segundos.
- **Countdowns:** criação de contagens regressivas.
  **Cobertura parcial no ClipForge.** A animação tem um modelo de lista do 5 ao 1 e um número que desce até zero. Não há relógio de contagem regressiva.
- **Audio Visualizer:** representação visual do áudio.
- **Waveform Visualization:** renderização gráfica da onda sonora.
- **Spectrum Visualization:** representação animada das frequências.
- **Logo Animation:** animação de logotipos.
  **Cobertura parcial no ClipForge.** O anúncio vertical mostra o logotipo num lampejo, e a animação termina com ele parado. Não há animação própria do logotipo.
  **Vale incluir:** o logotipo em desenho vetorial com volume, girando em 3D (Blender).
- **Outro Templates:** criação e reutilização de encerramentos.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Encerramento da marca repetido em cada vídeo.

# **21. Motion Graphics e simulações**

- **Particle Physics:** aplicação de comportamentos físicos às partículas.
- **Gravity Simulation:** simulação de gravidade.
  **Vale incluir:** a queda de qualquer objeto, e não só de partículas: título, moeda ou caixa que cai e empilha, em 2D ou em 3D (Cavalry, Apple Motion, Blender).
- **Collision Simulation:** simulação de colisões.
  **Vale incluir:** a batida entre objetos inteiros, em 2D ou em 3D, com o resultado fixado para sair sempre igual (Cavalry, Apple Motion, Blender).
- **Wind Simulation:** simulação de vento.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art tem rajada de vento e chuva inclinada. Não move folhas ou fumaça em vídeo filmado.
- **Turbulence:** movimentação procedural irregular.
- **Fire Simulation:** simulação de fogo.
- **Smoke Simulation:** simulação de fumaça.
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.
- **Rain Simulation:** simulação de chuva.
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.
- **Snow Simulation:** simulação de neve.
- **Dust Particles:** geração de partículas de poeira.
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.
- **Sparks:** geração de faíscas.
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. Não vale para vídeo filmado.
- **Confetti:** geração de confetes.
  **Cobertura parcial no ClipForge.** Existe como desenho no estúdio de pixel art. O motor de animação e a Edição não têm.
- **Fluid Simulation:** simulação do comportamento de fluidos.
  **Vale incluir:** o líquido em 3D. É o que mais pesa: um relato de terceiro (não confirmado) fala em 40 GB de memória, e esta máquina tem 15 GB.
- **Shape Morphing:** transformação gradual entre formas.
  **Cobertura parcial no ClipForge.** Na animação, só territórios de mapa mudam de forma. Ícones e formas não.
- **Procedural Noise:** geração matemática de padrões.
- **Fractal Noise:** geração de padrões complexos e orgânicos.
- **Procedural Textures:** geração paramétrica de texturas.
  **Cobertura parcial no ClipForge.** Os fundos de marca da animação são desenhados por código. Não há gerador livre de texturas.
- **Motion Trails:** geração de rastros de movimento.
- **Repeater:** duplicação procedural de elementos.
  **Cobertura parcial no ClipForge.** A animação repete um ícone com posições sorteadas. Não repete outro elemento com deslocamento escolhido.
  **Vale incluir:** cópias em grade, círculo ou sobre uma forma, com uma onda que muda só as que toca (Cinema 4D, Unreal, Blender).

# **22. Ferramentas tridimensionais**

- **3D Layers:** posicionamento de camadas em espaço tridimensional.
  **Cobertura parcial no ClipForge.** As cenas em perspectiva da animação põem objetos e personagem em profundidades diferentes. Textos e imagens soltos não.
- **Camera Rotation:** controle da orientação da câmera.
  **Cobertura parcial no ClipForge.** No Cenário 3D, a câmera inclina para cima e para baixo e gira em órbita. Não vira livremente para os lados.
- **Camera Depth of Field:** simulação de profundidade de campo.
  **Vale incluir:** o foco de miniatura, em que só uma faixa fica nítida e a cena parece brinquedo.
- **3D Object Import:** importação de modelos tridimensionais.
  **Cobertura parcial no ClipForge.** O Cenário 3D usa modelos do catálogo dele, conferidos antes. Não importa um arquivo qualquer pela tela.
  **Vale incluir:** o desenho técnico do fabricante (STEP). O Blender não lê sozinho; pede extensão, que a regra do projeto não aceita.
- **3D Text Extrusion:** criação de profundidade em textos.
- **3D Shape Extrusion:** criação de profundidade em formas.
  **Vale incluir:** o desenho vetorial que ganha volume e quina arredondada no Blender, por código.
- **Material Editing:** manipulação das propriedades dos materiais.
  **Cobertura parcial no ClipForge.** No Cenário 3D, pisos, paredes e alguns móveis usam materiais do catálogo. Brilho e aspereza não são ajustáveis.
  **Vale incluir:** metal, plástico e vidro realistas. Vidro nunca foi medido aqui e pede o motor lento.
- **Spotlights:** fontes luminosas direcionadas.
- **Directional Lights:** iluminação com direção uniforme.
- **Reflection Rendering:** renderização de reflexos.
  **Cobertura parcial no ClipForge.** O Cenário 3D já desenha reflexos nas salas, no rascunho e na entrega. Não há ajuste por objeto nem reflexo fora do Cenário 3D.
- **Ambient Occlusion:** simulação do sombreamento em regiões próximas.
  **Cobertura parcial no ClipForge.** No estúdio de pixel art, os cantos e contatos entre objetos escurecem. Não há controle disso no Cenário 3D.
- **Z-Depth:** utilização de informações de distância.
  **Vale incluir:** a distância de cada ponto gravada junto com o render 3D, para acertar foco e névoa depois (Blender).
- **2.5D Compositing:** distribuição de camadas bidimensionais em espaço tridimensional.
- **Camera Projection:** projeção de imagens sobre superfícies 3D.
- **3D Motion Tracking:** integração de objetos tridimensionais ao movimento de cenas reais.
  **Vale incluir:** o rastreio a partir de um modelo 3D do objeto (GeoTracker, US$ 19,99 por mês em 24/12/2026).

# **23. Restauração e aprimoramento de vídeo**

- **Video Denoising:** redução de ruído visual.
- **Temporal Denoising:** redução de ruído pela comparação entre quadros.
- **Spatial Denoising:** redução de ruído dentro de um quadro.
- **AI Denoising:** redução de ruído utilizando modelos de inteligência artificial.
- **AI Super Resolution:** reconstrução estimada de detalhes durante o aumento de resolução.
- **Deblocking:** redução de artefatos de compressão em blocos.
- **Debanding:** redução de faixas tonais visíveis em degradês.
- **Deinterlacing:** conversão de vídeo entrelaçado em progressivo.
- **Deblur:** redução de desfoque.
- **Motion Deblur:** redução de desfoque associado ao movimento.
- **Face Restoration:** reconstrução estimada de detalhes faciais.
- **Detail Recovery:** recuperação ou reconstrução de detalhes visuais.
- **Artifact Removal:** redução de artefatos visuais.
- **Dead Pixel Removal:** correção de pixels defeituosos.
- **Dust Removal:** remoção de marcas de poeira.
- **Scratch Removal:** remoção de riscos.
- **Deflicker:** redução de oscilações indesejadas de luminosidade.
- **Colorization:** colorização de conteúdo em preto e branco.
- **Low-light Enhancement:** melhoria de imagens capturadas com pouca iluminação.
  **Cobertura parcial no ClipForge.** Dá para clarear a imagem no anúncio vertical e na Edição. Não há tratamento próprio para gravação noturna.
- **HDR Conversion:** adaptação de conteúdo para diferentes faixas dinâmicas.
  **Cobertura parcial no ClipForge.** O anúncio vertical converte HDR para a cor comum. O caminho contrário não existe.
- **Frame Reconstruction:** reconstrução estimada de quadros danificados ou ausentes.

# **24. Inteligência artificial e automação de edição**

- **Semantic Video Analysis:** interpretação do conteúdo e contexto visual.
- **Semantic Search:** pesquisa de conteúdo por significado.
- **Natural Language Video Search:** localização de cenas por descrições textuais.
- **Visual Embeddings:** representação vetorial das características visuais.
- **Audio Embeddings:** representação vetorial das características sonoras.
- **Transcript Embeddings:** representação vetorial do significado das falas.
- **Scene Classification:** classificação de ambientes e acontecimentos.
- **Shot Classification:** classificação de enquadramentos e tipos de tomada.
- **Action Recognition:** identificação de ações.
- **Object Detection:** identificação e localização de objetos.
- **Facial Expression Recognition:** classificação estimada de expressões faciais visíveis.
- **Speech Sentiment Analysis:** estimativa do sentimento expresso na fala.
- **Audio Energy Analysis:** análise da intensidade e das variações sonoras.
- **Highlight Ranking:** classificação dos momentos identificados por relevância.
  **Cobertura parcial no ClipForge.** Ranking editorial de candidatos de corte com revisão humana.
- **Hook Detection:** identificação de possíveis ganchos narrativos.
  **Cobertura parcial no ClipForge.** Cada trecho candidato recebe nota pela força da abertura. Não há busca só por ganchos.
- **Clip Scoring:** atribuição de pontuações a trechos candidatos.
  **Cobertura parcial no ClipForge.** Os candidatos têm pontuação editorial vinculada à análise.
- **Narrative Segmentation:** divisão de conteúdo em unidades narrativas.
- **Topic Segmentation:** divisão de conteúdo por assuntos.
- **Automatic Chapter Generation:** geração automática de capítulos.
  **Cobertura parcial no ClipForge.** Na produção narrativa, os capítulos escolhidos recebem os tempos do vídeo sozinhos. O programa não acha os assuntos de um vídeo gravado.
- **Long-to-Short Conversion:** transformação de vídeos longos em conteúdos curtos.
  **Cobertura parcial no ClipForge.** O fluxo transcreve mídia longa, revisa candidatos e renderiza cortes verticais aprovados.
- **Automatic B-Roll Selection:** seleção automatizada de imagens complementares.
  **Cobertura parcial no ClipForge.** Na produção narrativa, o agente propõe imagens para cada cena, e a pessoa escolhe. Na Edição, a busca é manual.
- **Automatic B-Roll Placement:** posicionamento de imagens complementares.
  **Cobertura parcial no ClipForge.** Na produção narrativa, a imagem aprovada entra no tempo do parágrafo dela. Na Edição, a pessoa ou o agente escolhe o lugar.
- **Automatic Punch In:** aplicação de aproximações com base em eventos identificados.
  **Cobertura parcial no ClipForge.** O punch-in pode começar numa palavra escolhida. O programa não escolhe o momento sozinho.
- **Intelligent Reframing:** adaptação do enquadramento ao conteúdo.
  **Cobertura parcial no ClipForge.** O recorte vertical segue uma pessoa na Edição. Não acompanha outros elementos nem outros formatos.
- **Automatic Layout Selection:** seleção de layouts conforme os elementos identificados.
- **Automatic Scene Composition:** composição automatizada de cenas.
- **Automatic Transition Selection:** seleção contextual de transições.
- **Automatic Sound Effects Placement:** posicionamento automatizado de efeitos sonoros.
  **Cobertura parcial no ClipForge.** No anúncio e no pixel art, o efeito cai no tempo da palavra ou da ação escolhida. O programa não escolhe os momentos sozinho.
- **Automatic Music Selection:** seleção de músicas com base no contexto.
  **Cobertura parcial no ClipForge.** O catálogo guarda andamento, virada e licença de cada música. A escolha ainda é da pessoa ou do agente. No pixel art, a ficha traz gênero, clima, tom e cenas para que a música serve, com busca por palavra.
- **Automatic Color Matching:** uniformização automática das cores.
- **Automatic Subtitle Styling:** aplicação automatizada de estilos de legendas.
  **Cobertura parcial no ClipForge.** O anúncio vertical mostra vários estilos de legenda no quadro do vídeo. Quem escolhe é a pessoa.
- **Automatic Censorship:** identificação e ocultação de conteúdo definido como indesejado.
- **Generative Fill:** preenchimento generativo de regiões.
- **Generative Extend:** extensão generativa da duração do conteúdo.
- **Generative Outpainting:** expansão generativa das extremidades da imagem.
- **Text-to-Video:** geração de vídeo a partir de instruções textuais.
- **Image-to-Video:** geração de movimento a partir de uma imagem.
- **Video-to-Video:** transformação generativa de um vídeo existente.
- **Automatic Dubbing:** geração automatizada de dublagens.
- **Lip Sync:** sincronização dos movimentos labiais com o áudio.
  **Cobertura parcial no ClipForge.** A boca dos personagens desenhados acompanha a fala. Não vale para gente filmada.
  **Vale incluir:** a boca feita a partir do texto e a mesma cena em dois idiomas (Moho, Cartoon Animator, Character Animator, Vyond). Em 3D, a ferramenta aberta pesquisada só reconhece bem o inglês.
- **Eye Contact Correction:** ajuste estimado da direção do olhar.
- **AI Background Generation:** geração de cenários.
  **Cobertura parcial no ClipForge.** O Cenário 3D cria salas por código para apresentadores filmados. Não gera cenário por IA.
- **AI Avatar Generation:** criação de apresentadores virtuais.
  **Cobertura parcial no ClipForge.** Personagens em pixel art contam a história com voz. Não há apresentador realista.
- **Generative Music:** geração de música.
  **Cobertura parcial no ClipForge.** Existe no anúncio vertical e no pixel art, fora da Edição. No anúncio, a pessoa escolhe clima, tom e acordes. No pixel art, alguém escreve as notas, e o programa toca com instrumentos calculados. Não há tela para compor. O detalhe está na seção 32.
- **OCR:** extração de textos presentes nos quadros.
- **Duplicate Scene Detection:** identificação de cenas repetidas.

# **25. Organização e gerenciamento de mídias**

- **Media Browser:** navegação pelos arquivos disponíveis.
- **Media Bin:** organização de arquivos em pastas virtuais.
- **Smart Bins:** agrupamento automático baseado em regras.
- **Media Pool:** gerenciamento centralizado dos arquivos de mídia.
- **Metadata Editing:** edição de metadados.
- **Media Tagging:** associação de etiquetas.
- **Clip Rating:** classificação de clipes.
- **Favorites:** marcação de arquivos favoritos.
- **Search and Filtering:** pesquisa e filtragem de mídias.
  **Cobertura parcial no ClipForge.** Há busca de projetos e, no Acervo, de itens prontos. Não há busca entre as gravações de um projeto.
- **Thumbnail Generation:** geração de miniaturas.
  **Cobertura parcial no ClipForge.** O Acervo tem uma imagem para cada item. As gravações importadas não têm miniatura.
- **Scene Indexing:** indexação das cenas.
- **Media Relinking:** recuperação de vínculos com arquivos movidos.
  **Cobertura parcial no ClipForge.** O anúncio vertical reencontra gravações movidas pelo conteúdo. Os projetos da Edição não.
- **Offline Media Management:** gerenciamento de referências a arquivos indisponíveis.
- **Duplicate Media Detection:** identificação de mídias duplicadas.
  **Cobertura parcial no ClipForge.** O mesmo B-roll importado duas vezes não é duplicado. Gravações repetidas não são avisadas.
- **Media Consolidation:** centralização dos arquivos utilizados.
- **Unused Media Detection:** identificação de mídias não utilizadas.
- **Media Transcoding:** conversão dos arquivos para outros formatos.
- **Proxy Generation:** geração de versões leves dos arquivos.
- **Proxy Switching:** alternância entre proxies e arquivos originais.
- **Optimized Media:** criação de versões otimizadas para edição.
- **Project Archiving:** arquivamento completo de projetos.
- **Project Backup:** criação de cópias de segurança.
- **Autosave:** salvamento automático.
  **Cobertura parcial no ClipForge.** Na Edição, os gestos e quase todos os controles gravam ao soltar, cada um como uma versão. Tempo exato, transparência rápida, cor e tratamento de voz esperam «Aplicar».
- **Project Templates:** criação de estruturas reutilizáveis.
  **Cobertura parcial no ClipForge.** O estúdio de pixel art cria a pasta de uma história nova já montada. A Edição não tem modelo de projeto.
- **Asset Library:** biblioteca de elementos reutilizáveis.
  **Cobertura parcial no ClipForge.** O Acervo reúne músicas, efeitos, elementos, personagens e marcas, com busca. Os itens ainda são levados para cada módulo à mão.

# **26. Reprodução, preview e desempenho**

- **Real-time Playback:** reprodução em tempo real.
  **Cobertura parcial no ClipForge.** A animação, o carrossel e a montagem da Edição tocam na hora. Na Edição, limpeza da voz, halo e grão só aparecem na prévia exata, que é gerada antes.
- **Preview Resolution:** controle da resolução de pré-visualização.
  **Cobertura parcial no ClipForge.** Animação, anúncio e Cenário 3D têm prévia menor e mais rápida. A Edição não deixa escolher.
- **Dynamic Preview Resolution:** adaptação da resolução conforme o desempenho.
- **Smart Cache:** identificação automática de regiões que precisam de cache.
  **Cobertura parcial no ClipForge.** O anúncio vertical guarda cada parte pronta e refaz só o que mudou. A Edição reaproveita prévias iguais, sem escolher trechos pesados.
  **Vale incluir:** o reaproveitamento por cena: mudou uma, só ela é refeita (Manim).
- **GPU Acceleration:** aceleração de operações por GPU.
  **Cobertura parcial no ClipForge.** A animação e o Cenário 3D usam a placa de vídeo para desenhar. Os filtros e a composição da Edição não.
- **Hardware Decoding:** decodificação acelerada por hardware.
- **Hardware Encoding:** codificação acelerada por hardware.
  **Cobertura parcial no ClipForge.** A animação pode codificar o vídeo pela placa de vídeo. A Edição usa só o processador.
- **Lazy Rendering:** processamento de conteúdo somente quando necessário.
  **Cobertura parcial no ClipForge.** O anúncio vertical refaz só as etapas que mudaram. Na Edição, um pedido novo refaz a janela inteira.
- **Region of Interest Rendering:** processamento limitado a determinada região.
- **Pre-rendering:** processamento antecipado de composições complexas.
  **Cobertura parcial no ClipForge.** Animações e salas 3D são renderizadas antes e entram prontas no vídeo. Efeitos da Edição não têm isso.
- **Memory Caching:** utilização da memória RAM para conteúdo intermediário.
- **Dropped Frame Detection:** identificação de quadros perdidos durante a reprodução.
- **Performance Monitoring:** monitoramento do desempenho.
  **Cobertura parcial no ClipForge.** A fila mede processador, memória e placa de vídeo e diz por que um trabalho espera. Não mostra o gargalo da edição.
- **Effect Bypass:** desativação temporária de efeitos.
- **Low-resolution Proxies:** utilização de arquivos de baixa resolução para edição.
- **Loop Preview:** reprodução repetida de um intervalo.
  **Cobertura parcial no ClipForge.** A prévia da animação repete a peça inteira. Não dá para repetir só um corte ou intervalo.
- **Multi-view Preview:** visualização simultânea de múltiplas fontes.
- **External Monitor Output:** envio do preview para monitores externos.

# **27. Presets, templates e extensibilidade**

- **Animation Presets:** armazenamento de configurações de animações.
  **Cobertura parcial no ClipForge.** Cada marca tem o próprio jeito de mover títulos e gráficos na animação. A pessoa não salva os seus pela tela.
  **Vale incluir:** o movimento 3D guardado com nome e usado em outro arquivo e em vários objetos (Blender).
- **Transition Presets:** armazenamento de configurações de transições.
  **Cobertura parcial no ClipForge.** As transições têm tipo, duração e curva escolhidos. Não dá para salvar uma combinação com nome.
- **Color Presets:** armazenamento de configurações cromáticas.
  **Cobertura parcial no ClipForge.** O anúncio vertical tem dois pontos de partida de cor. Não dá para salvar outros.
- **Sequence Templates:** modelos de sequências.
- **Export Presets:** configurações reutilizáveis de exportação.
  **Cobertura parcial no ClipForge.** Só o volume final tem perfis prontos. Tamanho e formato da saída são fixos.
- **Effect Reordering:** alteração da ordem de processamento dos efeitos.
- **Effect Enable/Disable:** ativação e desativação individual de efeitos.
- **Global Parameters:** parâmetros compartilhados entre elementos.
  **Cobertura parcial no ClipForge.** Existe só no anúncio vertical, não nos projetos da Edição. Uma cor trocada num lugar muda tudo que a usa.
- **Master Properties:** exposição de propriedades de composições internas.
  **Vale incluir:** cópias com valores próprios, peça matriz que atualiza todas as cópias e painel criado a partir dos ajustes do modelo (After Effects, Rive, Remotion).
- **Macros:** agrupamento de operações repetitivas.
  **Cobertura parcial no ClipForge.** Um pedido só monta um clipe inteiro, e um lote junta até 64 operações. A pessoa não grava a própria macro.
- **Plugin Support:** suporte a extensões externas.
- **Custom Effects:** desenvolvimento de efeitos personalizados.
- **Custom Expressions:** criação de regras matemáticas para propriedades.
  **Cobertura parcial no ClipForge.** No anúncio vertical, código liga posição e tamanho ao tempo e às palavras. A Edição recusa fórmulas.
- **Custom Shaders:** criação de operações gráficas executadas pela GPU.
- **Keyboard Shortcuts:** execução de operações por atalhos.
  **Cobertura parcial no ClipForge.** A Edição tem atalhos para tocar, dividir, aparar, mover, apagar, desfazer, refazer e procurar uma ferramenta. As outras telas têm poucos, e não dá para trocar as teclas.
- **Custom Workspaces:** personalização das áreas de trabalho.

# **28. Renderização e exportação**

- **Partial Export:** exportação de intervalos específicos.
  **Cobertura parcial no ClipForge.** Trechos MP4 e WAV são baixáveis pela prévia. A exportação da sequência usa a revisão inteira.
  **Vale incluir:** capítulos com nome que saem em arquivos separados, com um índice (Manim).
- **Multi-format Export:** geração de diferentes formatos do mesmo projeto.
- **Multi-resolution Export:** geração de diferentes resoluções.
  **Cobertura parcial no ClipForge.** A animação sai em 720 ou 1080, e o 720 é só rascunho. Não há 4K nem escolha na Edição.
- **Multi-aspect-ratio Export:** geração de diferentes proporções.
  **Vale incluir:** em 3D, deitado e em pé como duas câmeras da mesma cena, e não um recorte.
- **Codec Selection:** seleção do codec de compressão.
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
- **Frame Rate Control:** definição da taxa de quadros.
- **Variable Frame Rate:** exportação com taxa de quadros variável, quando suportado.
- **Constant Bitrate:** codificação com taxa de bits constante.
- **Variable Bitrate:** codificação com taxa de bits variável.
- **Constant Quality Encoding:** codificação orientada por um nível de qualidade.
- **Two-pass Encoding:** codificação em duas passagens.
- **Keyframe Interval:** configuração do intervalo entre quadros-chave de compressão.
- **Chroma Subsampling:** configuração da resolução das informações cromáticas.
- **Bit Depth Selection:** configuração da profundidade de bits.
- **Color Space Selection:** definição do espaço de cor.
  **Cobertura parcial no ClipForge.** Animação, anúncio, carrossel e pixel art marcam a cor como BT.709. Não há outra opção.
- **HDR Metadata:** configuração de metadados HDR.
- **Audio Codec Selection:** seleção do codec de áudio.
- **Audio Bitrate:** configuração da taxa de bits do áudio.
- **Audio Sample Rate:** configuração da taxa de amostragem.
- **Audio Channel Configuration:** configuração dos canais de áudio.
- **Image Sequence Export:** exportação como sequência de imagens.
  **Cobertura parcial no ClipForge.** O anúncio vertical grava os quadros da interface em PNG na pasta de trabalho. Não há exportação do vídeo pronto em imagens.
- **GIF Export:** exportação como GIF animado.
- **Subtitle-only Export:** exportação somente das legendas.
  **Cobertura parcial no ClipForge.** A transcrição grava um SRT na pasta do projeto. As legendas editadas não saem em arquivo.
- **Estimated File Size:** estimativa do tamanho do arquivo final.
- **Maximum Render Quality:** utilização de algoritmos de processamento de maior qualidade.
- **Smart Rendering:** reaproveitamento de segmentos compatíveis sem recodificação desnecessária.
  **Cobertura parcial no ClipForge.** Guardar trechos da fonte copia sem recomprimir, e trocar a música do anúncio conserva a imagem. A exportação da Edição recodifica tudo.
- **Project Interchange:** transferência de informações de edição entre softwares.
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
- **Direct Publishing:** publicação direta em serviços integrados.

# **29. Controle de qualidade — Quality Control**

- **Frozen Frame Detection:** identificação de quadros congelados involuntariamente.
  **Cobertura parcial no ClipForge.** A animação avisa quando a imagem fica parada por mais de 3 segundos. A Edição não confere.
- **Duplicate Frame Detection:** identificação de quadros repetidos.
- **Missing Frame Detection:** identificação de quadros ausentes.
- **Corrupted Frame Detection:** identificação de quadros corrompidos.
  **Cobertura parcial no ClipForge.** O corte pronto só é aceito se puder ser lido até o fim. Não aponta qual quadro está ruim.
- **Audio Sync Validation:** verificação da sincronização audiovisual.
  **Cobertura parcial no ClipForge.** QC verifica mapeamento da fonte, inícios e durações dos streams com tolerância de um quadro.
- **Subtitle Sync Validation:** verificação da sincronização das legendas.
  **Cobertura parcial no ClipForge.** Os cues têm tempos inspecionáveis e a mesma revisão alimenta a prévia e o render.
- **Visual Collision Detection:** identificação de sobreposições indesejadas.
  **Cobertura parcial no ClipForge.** A Edição acha choque entre legendas e títulos. A animação confere também objetos, e o anúncio vertical, rostos.
  **Vale incluir:** o exame automático de posição, movimento e contraste antes de gerar o vídeo (HyperFrames).
- **Bitrate Validation:** verificação da taxa de bits.
- **Color Gamut Validation:** identificação de cores fora do espaço cromático permitido.
- **Flicker Detection:** identificação de oscilações visuais.
  **Cobertura parcial no ClipForge.** A animação bloqueia flashes repetidos demais. Vídeo filmado não é conferido.
- **Compression Artifact Detection:** identificação de defeitos de compressão.
- **Blur Detection:** identificação de quadros excessivamente desfocados.
- **Face Crop Detection:** identificação de rostos cortados inadequadamente.
  **Cobertura parcial no ClipForge.** A Edição avisa quando boa parte da pessoa fica fora do recorte. Não confere só o rosto.
- **VMAF:** avaliação computacional da qualidade perceptual de vídeo.
- **SSIM:** avaliação da similaridade estrutural entre imagens.
- **PSNR:** avaliação da diferença entre o conteúdo original e o processado.

# **30. Criação de animação**

O que os programas feitos só para animar oferecem e que falta aqui, ou existe em parte. Pesquisa de 24/12/2026, pelas páginas dos próprios programas;
nenhum foi testado. «(não confirmado)» marca o que veio só de busca ou de terceiros.

## Começar sem marcar quadro a quadro

- **Comportamentos prontos de movimento (Behaviors):** a pessoa aplica «cair», «girar», «ser arremessado» ou «entrar pela borda» como uma peça, e o programa faz o movimento sem quadros-chave.
  **Cobertura parcial no ClipForge.** A animação tem entradas prontas da marca, pulso e deslocamento. Faltam os comportamentos de física, como cair e ser arremessado.
  **Onde existe:** Apple Motion, Cavalry.
- **Entrar, destacar e sair (Build In / Action / Build Out):** cada elemento recebe três animações prontas: uma para chegar, uma para chamar atenção e uma para ir embora.
  **Cobertura parcial no ClipForge.** As peças da animação têm entrada, pulso e saída da marca. A pessoa não escolhe esses três efeitos por elemento numa lista.
  **Onde existe:** Keynote, PowerPoint, VideoScribe, Powtoon, Jitter, Figma Motion, Manim (destaques prontos, como circular e piscar).
- **Animar a página inteira com um clique (Magic Animate):** o programa escolhe um estilo e anima todos os elementos da página de uma vez (não confirmado).
  **Onde existe:** Canva (não confirmado).
- **Ordem de animação em lista (Animation Pane / Build Order):** os efeitos ficam numa lista, marcados como «junto com o anterior» ou «depois do anterior», e basta arrastar para mudar a ordem.
  **Onde existe:** PowerPoint, Keynote, Jitter.
- **Gravar o movimento com a mão (Motion Sketch):** a pessoa arrasta o objeto pela tela, e o programa guarda o caminho e a velocidade da mão como animação.
  **Onde existe:** After Effects, Canva (não confirmado), Procreate Dreams; Animaker, Keynote e PowerPoint gravam só o caminho.

## Animar entre duas telas

- **Transição que reconhece o mesmo objeto (Morph / Magic Move / Smart Animate):** a pessoa duplica a tela e muda posição, tamanho ou cor, e cada objeto viaja do lugar antigo ao novo.
  **Onde existe:** PowerPoint, Keynote, Figma, Canva (não confirmado), GSAP Flip, Anime.js, Canvas Commons.
- **Dizer quem vira quem:** quando o programa erra o par, a pessoa dá o mesmo nome aos dois objetos, e um se transforma no outro.
  **Onde existe:** PowerPoint, Figma.
- **Palavras e letras que se rearrumam (By Word / By Character):** as palavras iguais das duas frases viajam para o novo lugar, e só as diferentes entram ou saem.
  **Cobertura parcial no ClipForge.** A animação troca uma palavra dentro de uma frase fixa. As palavras iguais ainda não viajam para um novo lugar.
  **Onde existe:** Keynote, PowerPoint.

## Regras e controles

- **Modificadores empilháveis (Path Operations / Modifiers):** operações como tremer, dobrar e arredondar ficam numa pilha sobre o desenho e podem ser desligadas sem estragá-lo.
  **Onde existe:** After Effects, Cavalry, Autograph.
- **Ligar um valor a outro (Pick Whip / Link):** a pessoa arrasta de uma propriedade para outra, e a segunda passa a seguir a primeira, sem fórmula.
  **Onde existe:** After Effects, Apple Motion, Fusion, Cavalry.
- **Painel com estados prontos (Rig / Expression Controls):** um botão ou menu muda vários ajustes de uma vez, entre situações definidas antes.
  **Cobertura parcial no ClipForge.** No pixel art, um ajuste só muda a sala inteira, da luz à hora do dia. É feito por código, sem botão na tela.
  **Onde existe:** Apple Motion, After Effects, Cavalry.
- **Zona de influência (Falloff):** uma área invisível diz onde o efeito age e com que força; quando ela anda, o efeito passa pelos elementos.
  **Onde existe:** Cavalry.
- **Letras com variação própria (Wiggly Selector):** cada letra recebe um valor diferente de posição, giro ou transparência, sorteado ou por regra.
  **Cobertura parcial no ClipForge.** A animação tem letras soltas que se montam na frase e letras embaralhadas. Não há ajuste livre por letra.
  **Onde existe:** After Effects, Autograph, Fusion.
- **Fonte que engorda e estica (Variable Font):** o peso, a largura ou a inclinação da letra muda aos poucos, sem trocar de fonte.
  **Onde existe:** After Effects, Cavalry.

## Estados e interação

- **Máquina de estados (State Machine):** o desenho tem situações com nome, como parado, andando e assustado, e regras que dizem quando passar de uma para outra.
  **Cobertura parcial no ClipForge.** No pixel art, um comando troca a ação ou a expressão, com passagem suave. Faltam regras que façam a troca sozinhas.
  **Onde existe:** Rive, LottieFiles Creator, GB Studio (troca por comando).
- **Movimentos somados em camadas (State Machine Layers / Blend States):** dois movimentos rodam juntos no mesmo personagem, ou se misturam conforme um valor.
  **Cobertura parcial no ClipForge.** No pixel art, piscar, respirar e falar somam-se a qualquer ação. Não dá para misturar duas ações inteiras.
  **Onde existe:** Rive.
- **Resposta a clique e toque (Listeners / Triggers):** clique, toque ou mouse em cima dispara a animação; só vale fora do vídeo, em site ou aplicativo.
  **Onde existe:** Rive, LottieFiles, SVGator, Figma, PowerPoint.

## Tempo guiado pela fala e pelo som

- **Marcos de tempo que comandam a animação (Time Events / On Bookmark):** a animação espera um marco com nome; a pessoa arrasta o marco, e os seguintes podem andar junto.
  **Cobertura parcial no ClipForge.** As cenas seguem as palavras da narração, mesmo regravada. Não há marcos com nome para arrastar.
  **Onde existe:** Motion Canvas, Canvas Commons; PowerPoint (marca dentro do áudio ou do vídeo).
- **Aviso preso a um quadro (Events):** um quadro da animação carrega um som ou uma informação, que vai junto quando a velocidade muda.
  **Cobertura parcial no ClipForge.** No pixel art, cada som fica preso a um plano ou a uma fala. Ele não acompanha um quadro da ação, como o pé no chão. O som também pode repetir no pulso da música.
  **Onde existe:** Spine (menos na edição Essential), Live2D, Pixelorama (só a informação).

## Modelos, dados e versões

- **Entrada e saída protegidas (Responsive Design – Time):** quando o modelo estica, só o meio cresce; a entrada e a saída mantêm a velocidade.
  **Cobertura parcial no ClipForge.** Na animação, a entrada e a saída da marca têm tempo fixo. Uma peça pronta esticada na Edição não tem essa proteção.
  **Onde existe:** After Effects, Apple Motion, Fusion (não confirmado).
- **Lugar reservado para a mídia (Drop Zone):** o modelo marca onde entra a foto ou o vídeo, já com recorte e efeitos aplicados.
  **Cobertura parcial no ClipForge.** Alguns modelos da animação têm lugar para imagem, já com movimento. A Edição não tem.
  **Onde existe:** Apple Motion, After Effects.
- **Desenho que se reorganiza por formato (Responsive Layout):** os elementos se posicionam em relação à tela, então deitado, quadrado e em pé saem do mesmo projeto sem cortar.
  **Cobertura parcial no ClipForge.** A animação e o pixel art têm arranjos para tela em pé e deitada. Falta o quadrado e o ajuste automático de qualquer peça.
  **Onde existe:** Autograph, Rive.
- **Um vídeo por linha da planilha (Bulk Generation):** cada linha da tabela vira um vídeo, e alguns programas refazem só a linha que mudou.
  **Onde existe:** Creatomate, Remotion, Shotstack, Plainly, Jitter, Cavalry, After Effects, Fusion (por código), Autograph (versão paga).
- **Duração calculada pelos dados:** o tamanho do vídeo sai da quantidade de informação, e não de um tempo fixo.
  **Cobertura parcial no ClipForge.** O modelo confere se o tempo combina com a quantidade de itens. Quem monta a cena ainda precisa informar a duração.
  **Onde existe:** Remotion.
- **Temas trocáveis (Themes):** a mesma animação guarda versões de cor e estilo, trocadas sem refazer nada.
  **Cobertura parcial no ClipForge.** Na animação, a marca escolhida define cor, fonte e movimento. A Edição não troca de tema.
  **Onde existe:** LottieFiles, dotLottie, GEOlayers.app, Mult.dev (estilos de mapa).
- **Kit de marca (Brand Kit):** cores, fontes e logotipo ficam guardados e à mão em todo projeto.
  **Cobertura parcial no ClipForge.** A animação e o pixel art guardam a aparência de cada marca. A Edição não usa esse kit, e ele não é editado pela tela.
  **Onde existe:** Jitter, Vyond, Animaker, Powtoon, Canva (não confirmado).

## Personagem: montar

- **Montador de personagem por peças (Character Creator):** a pessoa escolhe corpo, cabelo, rosto, roupa e cores e recebe o personagem pronto para usar.
  **Cobertura parcial no ClipForge.** No pixel art, um personagem novo é montado com peças de cabelo, rosto e roupa. É feito por código, sem tela de escolha.
  **Onde existe:** Vyond, Animaker, Doodly, Powtoon, RPG Maker MZ, Universal LPC, Character Animator, Cartoon Animator.
- **Personagem chamado por características (Layered Image):** roupa, cabelo e expressão são camadas com nome, e o programa junta as pedidas sem misturar duas do mesmo tipo.
  **Cobertura parcial no ClipForge.** No pixel art, roupa, expressão e objeto na mão são escolhidos pelo nome em alguns personagens. Nem toda combinação existe.
  **Onde existe:** Ren'Py.
- **Roupas trocáveis sobre a mesma animação (Skins):** o visual muda, e a caminhada e os gestos continuam os mesmos.
  **Cobertura parcial no ClipForge.** No pixel art, as ações servem a qualquer roupa. Cada roupa nova é preparada por código, e nem todo personagem tem mais de uma.
  **Onde existe:** Spine, GB Studio.
- **Personagem a partir de uma foto (Photo to Character):** a pessoa envia uma foto e recebe um boneco parecido, que pode trocar de roupa.
  **Onde existe:** Vyond.
- **Troca de desenho (Drawing Substitution / Switch Layer):** mão, boca e olho têm várias versões, e escolhe-se qual aparece em cada momento.
  **Cobertura parcial no ClipForge.** No pixel art, boca, olhos, mãos e objetos trocam conforme a cena. Não dá para fazer isso com um desenho trazido de fora.
  **Onde existe:** Moho, Cartoon Animator, Harmony (não confirmado), Character Animator (não confirmado).
- **Virada de cabeça com poucos desenhos (Head Turn):** o programa cria os ângulos do meio entre posições preparadas do rosto.
  **Cobertura parcial no ClipForge.** No pixel art, a cabeça tem vistas de frente, lado e costas. Os ângulos do meio não são criados sozinhos.
  **Onde existe:** Cartoon Animator, Live2D (só rosto desenhado de frente), Moho, Harmony (não confirmado).
- **Um controle para uma pose inteira (Smart Bones / Joysticks):** a pose é preparada uma vez, e depois um só botão move todas as partes envolvidas.
  **Cobertura parcial no ClipForge.** No pixel art, o nome de uma expressão muda o rosto inteiro. A pessoa não cria os próprios controles pela tela.
  **Onde existe:** Moho, Live2D, Harmony, Rive.
- **Gaiola e curva que entortam o desenho (Deformers):** uma grade ou linha em volta do desenho dobra tudo o que está dentro, de forma suave.
  **Onde existe:** Live2D, Moho, Adobe Animate, Harmony (não confirmado).
- **Cabelo, roupa e acessório que balançam sozinhos (Spring Bones / Physics):** o que está pendurado no personagem reage ao movimento, com peso, vento e gravidade.
  **Cobertura parcial no ClipForge.** No pixel art, o cabelo se mexe com atraso e com vento. Não há simulação de peso para qualquer roupa ou acessório.
  **Onde existe:** Spine (menos na edição Essential), Live2D, Cartoon Animator, Moho, Harmony (não confirmado).
- **Traço vivo (Line Boil):** o contorno treme de leve, como se cada quadro tivesse sido desenhado à mão.
  **Onde existe:** Moho.

## Personagem: atuar

- **Copiar e colar pose (Pose Copier):** a posição do corpo inteiro é guardada e aplicada em outro momento ou outra cena.
  **Onde existe:** TVPaint (troca de poses), Harmony (não confirmado).
- **Correção de uma boca só (Viseme Track):** depois do automático, a pessoa troca à mão o desenho de boca de um instante.
  **Onde existe:** Moho, Cartoon Animator (não confirmado), Adobe Animate (não confirmado).
- **Atuação pela câmera (Face and Body Tracking):** a pessoa atua diante da câmera, e o personagem copia cabeça, olhos, boca e, em alguns programas, o corpo.
  **Onde existe:** Character Animator, Cartoon Animator, Moho (rosto), VTube Studio (não confirmado).
- **Atuar e gravar por partes (Live Recording):** a pessoa mexe no personagem enquanto o áudio toca, e tudo vira animação que ainda dá para corrigir.
  **Onde existe:** Moho, Live2D, Procreate Dreams (não confirmado).
- **Gesto por tecla (Triggers):** uma tecla ou botão dispara uma expressão, um gesto ou uma atuação guardada.
  **Onde existe:** Character Animator, Cartoon Animator, Moho, VTube Studio (não confirmado).
- **Personagem ao vivo (Live Streaming):** o boneco entra em transmissão ou reunião no lugar da câmera.
  **Onde existe:** Moho, Character Animator, Cartoon Animator, VTube Studio (não confirmado).

## Desenho quadro a quadro

- **Papel cebola (Onion Skin):** os quadros vizinhos aparecem transparentes por baixo do que está sendo desenhado.
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, OpenToonz, TVPaint, Krita, Clip Studio Paint, Procreate Dreams.
- **Mesa de luz com referência que se move (Shift and Trace / Out of Pegs):** o desenho de referência é mudado de lugar só para guiar o próximo, sem alterar a animação.
  **Onde existe:** OpenToonz, TVPaint.
- **Planilha de quadros (X-sheet):** uma tabela mostra, quadro a quadro, qual desenho, som e anotação estão em cada camada.
  **Onde existe:** OpenToonz, TVPaint, Harmony (não confirmado).
- **Um desenho em vários quadros (Linked Cels):** o mesmo desenho aparece em muitos quadros, cada um com sua duração, e é corrigido uma vez só.
  **Onde existe:** Aseprite, OpenToonz, Pro Motion NG (só a duração), Harmony (não confirmado).
- **Desenhos do meio automáticos (In-betweens):** o programa cria os quadros entre duas posições desenhadas.
  **Onde existe:** TVPaint (edição Professional), Clip Studio Paint, Blender Grease Pencil (não confirmado).

## Pixel art

- **Paleta ligada ao desenho (Indexed Color):** cada ponto usa uma cor da paleta, e trocar a cor na paleta repinta tudo.
  **Cobertura parcial no ClipForge.** No pixel art, trocar uma sequência de tons repinta o que a usa. É feito por código e só vale para desenhos do próprio estúdio.
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, OpenToonz.
- **Cores que giram na paleta (Color Cycling):** as cores mudam com o tempo sem nenhum desenho novo.
  **Onde existe:** Pro Motion NG, OpenToonz, Aseprite (por script, não confirmado).
- **Conferência de limites de máquina antiga (Color Constraints):** o programa confere se o desenho respeita as cores de um console ou computador da época.
  **Onde existe:** Pro Motion NG, GB Studio (quatro cores nas caixas e nos balões).
- **Traço e giro que respeitam o pixel (Pixel-perfect / RotSprite):** a linha sai sem cantos dobrados, e girar o desenho não vira borrão.
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG (só o traço).
- **Sombra pela sequência de tons (Shading Ink):** pintar por cima clareia ou escurece usando só os tons escolhidos da paleta.
  **Cobertura parcial no ClipForge.** No pixel art, a sombra usa só os tons da cor escolhida. Não há pincel para pintar.
  **Onde existe:** Aseprite, Pro Motion NG.
- **Cenário por blocos com encaixe automático (Tilemap / Autotile):** o cenário é montado com peças repetidas, e o programa escolhe bordas e cantos.
  **Onde existe:** Aseprite (sem encaixe automático confirmado), Pixelorama, Pro Motion NG.
- **Desenho sem emenda e simetria (Tiled Mode):** a pessoa desenha vendo a repetição em volta, ou com o traço espelhado.
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG.
- **Folha de quadros com descrição (Sprite Sheet + JSON):** todos os quadros saem numa imagem, com um arquivo que diz posição, duração e nome.
  **Onde existe:** Aseprite, Pixelorama, Pro Motion NG, Spine.
- **Ponto de apoio e moldura que estica (Slices / 9-slice):** o desenho guarda o ponto que fica parado e as bordas que não podem deformar.
  **Cobertura parcial no ClipForge.** No pixel art, os pés servem de apoio e o balão cresce com o texto. Não dá para marcar isso num desenho trazido de fora.
  **Onde existe:** Aseprite; GB Studio (só a moldura).

## História e cenário

- **Caixa de diálogo com nome e rosto (Dialogue Box):** a fala aparece numa moldura com o nome ou o retrato de quem fala.
  **Cobertura parcial no ClipForge.** No pixel art, há balão de fala e legenda com o nome. Falta a caixa com o retrato de quem fala.
  **Onde existe:** GB Studio (retrato), RPG Maker MZ (nome; retrato não confirmado).
- **Cena dirigida por comandos (Move Route / Camera Events):** a cena é uma lista: ande até a porta, vire, trema a tela, siga o personagem com a câmera.
  **Cobertura parcial no ClipForge.** No pixel art, a cena já é uma lista de ações, câmera e tremor. Os lugares são dados por medidas em código, e não por nomes como «porta».
  **Onde existe:** GB Studio, RPG Maker MZ.
- **Acervo de cenas no mesmo estilo:** escritório, sala de aula e objetos já desenhados com o mesmo traço são arrastados para a tela.
  **Cobertura parcial no ClipForge.** O pixel art tem salas, ruas e objetos prontos para reusar. São chamados por código, sem arrastar na tela.
  **Onde existe:** Vyond, Animaker, Powtoon, Doodly, VideoScribe.

## Lousa e quadro grande

- **Mão que desenha (Hand Draw):** o elemento aparece traçado por uma mão com caneta, giz ou marcador.
  **Cobertura parcial no ClipForge.** A animação tem um lápis que acompanha o traço. Falta a mão e o traçado de uma imagem qualquer.
  **Onde existe:** VideoScribe, Doodly, Powtoon (não confirmado).
- **Ordem do traçado da própria imagem:** a pessoa decide o que a mão desenha primeiro e por onde termina.
  **Cobertura parcial no ClipForge.** Na animação, linhas, ícones e setas se desenham em sequência. Falta escolher a ordem dentro de uma imagem trazida de fora.
  **Onde existe:** VideoScribe (ordem das camadas do desenho), Doodly.
- **Quadro gigante com a câmera passeando:** tudo fica num quadro só, e a câmera vai de um desenho a outro, com tempo de parada em cada um.
  **Cobertura parcial no ClipForge.** A animação tem uma linha do tempo em que a câmera para em cada marco, com até oito. Falta o quadro livre, com volta para a vista geral.
  **Onde existe:** VideoScribe, Manim.

## Aula: código, fórmula e diagrama

- **Código como objeto da cena:** um trecho de programação aparece colorido, numerado e dentro de uma janela, sem gravar a tela.
  **Cobertura parcial no ClipForge.** A animação tem uma janela de terminal com texto digitado. Faltam as cores do código e os números de linha.
  **Onde existe:** Manim, Canvas Commons, Snappify, Code Hike.
- **Destaque de uma parte do código:** só a linha ou a palavra citada fica acesa, e o destaque anda para a próxima.
  **Onde existe:** Canvas Commons, Code Hike (não confirmado).
- **Código que se transforma (Token Transitions / Magic Move):** entre duas versões, o que ficou desliza para o novo lugar, e só o novo aparece.
  **Onde existe:** Code Hike, Shiki Magic Move, Canvas Commons.
- **Fórmula que se transforma (TransformMatchingTex):** ao mudar a equação, os termos iguais viajam para a nova posição.
  **Cobertura parcial no ClipForge.** A animação mostra a fórmula termo a termo, com destaque. Os termos ainda não viajam para a nova posição.
  **Onde existe:** Manim, Canvas Commons.
- **Um número que move o desenho todo (Value Tracker):** ao mudar um valor, o ponto, a curva e o rótulo do gráfico andam juntos.
  **Cobertura parcial no ClipForge.** Num cartão de número, a contagem e a linha embaixo andam juntas. Falta ligar um valor a gráficos e desenhos.
  **Onde existe:** Manim, Motion Canvas, Revideo.
- **Deformar o plano inteiro (Linear Transformation):** a grade e tudo sobre ela se esticam ou giram juntos, com a posição original marcada.
  **Onde existe:** Manim.
- **Diagrama de ligações que se arruma sozinho (Graph):** pontos e linhas se organizam em árvore, círculo ou rede, e as linhas seguem os pontos.
  **Cobertura parcial no ClipForge.** A animação tem árvore e fluxograma que se desenham. Falta a rede com ligações livres.
  **Onde existe:** Manim.

## Gráficos que contam história

- **Corrida de barras (Bar Chart Race):** as barras crescem e trocam de posição ao longo dos anos, com a data em destaque.
  **Cobertura parcial no ClipForge.** A animação tem barras que crescem. Elas ainda não trocam de posição ao longo dos anos.
  **Onde existe:** Flourish, bar_chart_race, Cavalry, D3 (por código).
- **Comentário preso a uma data dos dados (Timed Captions):** uma frase aparece quando o gráfico chega a certo ano, ou o programa calcula quem lidera.
  **Cobertura parcial no ClipForge.** O mapa de territórios mostra uma legenda por ano. Os gráficos ainda não têm isso.
  **Onde existe:** Flourish, bar_chart_race.
- **O mesmo dado em outro gráfico:** as barras viram pizza ou pontos, e cada pedaço segue para o novo lugar.
  **Onde existe:** Vizzu.

## Mapas e globo

- **Rota que se desenha (Route Reveal):** a linha avança pelo mapa, com ícone do meio de transporte se a pessoa quiser.
  **Onde existe:** Mapbox, MapTiler, Mult.dev, GEOlayers, kepler.gl, Remotion com MapLibre.
- **Câmera que segue a rota (Follow Camera):** a câmera acompanha a ponta da linha e suaviza as curvas.
  **Onde existe:** Mapbox, MapTiler, Mult.dev, GEOlayers (não confirmado).
- **Voo do espaço até a rua (Zoom-To):** a câmera sai do planeta inteiro e desce até um lugar, ou passa por vários pontos.
  **Onde existe:** Google Earth Studio (só em conteúdo que não seja propaganda), Mapbox, Google Maps 3D, GEOlayers.app (plano Studio).
- **Câmera presa a um lugar (Orbit / Camera Target):** a câmera gira ou se desloca sem parar de olhar para o ponto escolhido.
  **Onde existe:** Google Earth Studio, Google Maps 3D, kepler.gl.
- **Acender país ou região (GeoFeatures / Choropleth):** a pessoa escolhe a região numa base pronta e a pinta, também conforme um valor.
  **Cobertura parcial no ClipForge.** A animação acende países em sequência. Faltam estados e cidades, e a cor conforme um valor.
  **Onde existe:** Flourish, Datawrapper (parado), GEOlayers (não confirmado).
- **Trajeto importado de arquivo (GPX / KML):** o mapa se monta com o registro do GPS, ou com o lugar guardado nas fotos.
  **Onde existe:** Mult.dev, Google Earth Studio (KML), GEOlayers (não confirmado), MapTiler.
- **Milhares de pontos ao longo do tempo:** cada registro tem hora e lugar, e o mapa toca como um filme.
  **Onde existe:** Flourish, kepler.gl (não confirmado).
- **Arcos entre cidades (Arc Map):** linhas curvas ligam a origem ao destino e mostram o volume do que circula (não confirmado).
  **Onde existe:** Flourish (não confirmado).
- **Hora do dia no mapa:** o sol muda de posição, e o globo ganha céu, horizonte e estrelas.
  **Onde existe:** Google Earth Studio, Mapbox.
- **Crédito do mapa gravado na imagem (Attribution):** o programa põe na tela o crédito obrigatório de quem forneceu as imagens.
  **Cobertura parcial no ClipForge.** Os mapas da animação têm linha de fonte, obrigatória em alguns modelos. Falta o crédito automático de imagem de satélite.
  **Onde existe:** Google Earth Studio.

## Imagem e vídeo gerados por IA

- **Primeiro e último quadro (Start / End Frames):** a pessoa entrega as duas pontas, e a IA inventa o caminho; o meio pode deformar objetos.
  **Onde existe:** Google Flow, Kling, Seedance, Firefly (não confirmado), Midjourney (não confirmado).
- **Vários desenhos na linha do tempo (Image Keyframes):** a pessoa coloca imagens aprovadas em momentos escolhidos, e a IA passa por todas; cada geração tem no máximo cerca de 20 a 30 segundos.
  **Onde existe:** Kling 4.0 (até 10), Luma Ray3.2 (até 16).
- **Pincel do que mexe e do que fica parado (Motion Brush):** a pessoa pinta a parte que se move, mostra a direção e protege o resto.
  **Onde existe:** Kling (até seis partes).
- **Personagem salvo e chamado pelo nome (Characters / Elements):** rosto e roupa, e às vezes voz, ficam guardados para outras cenas; ainda há falhas de semelhança.
  **Cobertura parcial no ClipForge.** No pixel art, o personagem fica guardado e é chamado pelo nome. Não há isso para vídeo gerado por IA.
  **Onde existe:** Google Flow, Kling, LTX Studio, Higgsfield.
- **Várias referências num pedido (Reference-to-Video):** a pessoa junta imagens de personagem, produto, lugar e estilo para a IA respeitar.
  **Onde existe:** Vidu (até 7), Kling 4.0 (até 15), Seedance 2.5 (até 50), Google Flow.
- **Copiar a atuação de um vídeo (Motion Transfer / Act-Two):** o personagem de uma imagem repete corpo e rosto de um vídeo-guia, em alguns com ajuste do exagero.
  **Onde existe:** Kling, Runway, Viggle, Wan-Animate, Pika, Vyond (gestos de até 10 segundos).
- **Trocar a pessoa filmada por um personagem (Swap):** o cenário e a câmera ficam, e só quem aparece muda.
  **Onde existe:** Pika, Autodesk Flow Studio (não confirmado), Wan 2.2 Animate (não confirmado), Viggle (não confirmado).
- **Fala e som gerados junto com a cena (Native Audio):** diálogo, boca e ruídos saem de uma vez; no guia do Kling 3.0, a fala não inclui português.
  **Onde existe:** Kling, Seedance.
- **Movimento de câmera no menu (Camera Controls):** aproximar, girar ou dar a volta é escolhido numa lista, em vez de descrito em texto.
  **Onde existe:** LTX Studio, Higgsfield, Kling (não confirmado), Firefly (não confirmado).
- **Copiar a câmera de outro vídeo (Camera Reference):** a IA reaproveita só o movimento da câmera do vídeo enviado.
  **Onde existe:** Firefly, Seedance, Kling 4.0.
- **Outro ângulo de uma cena pronta (Viewpoint Control):** a pessoa pede a mesma cena vista de outro lugar; o que não foi filmado é inventado.
  **Onde existe:** Google Flow, Seedance, Wan-Animate.
- **Várias cenas num pedido (Multi-shot):** a pessoa define quantos planos, o que acontece em cada um e quanto duram, dentro do limite de segundos.
  **Onde existe:** Kling, Seedance, Runway.
- **Roteiro que vira quadrinhos (AI Storyboard):** o roteiro é separado em cenas com imagem, personagem e lugar, antes de gerar vídeo.
  **Cobertura parcial no ClipForge.** No pixel art, o roteiro vira um rascunho de cenas e uma folha com um quadro por plano. Não há imagem gerada por IA.
  **Onde existe:** LTX Studio (a partir do plano Standard).
- **Corrigir um quadro e espalhar a mudança (Frame-based Edit):** a pessoa acerta uma imagem parada, e a correção vale para o vídeo e seus cortes, em trechos de até 30 segundos.
  **Onde existe:** Runway Aleph 2.0.
- **Mudar só um intervalo (Timestamp Control):** a pessoa aponta de que segundo a que segundo a mudança vale.
  **Onde existe:** Seedance 2.5, Google Flow (trechos de até 10 a 15 segundos).
- **Rascunho barato antes do definitivo (Draft Mode):** a cena é gerada em qualidade baixa para escolher, e só a aprovada sobe de qualidade.
  **Cobertura parcial no ClipForge.** A animação e o pixel art têm prévia pequena antes da entrega. Não há geração de vídeo por IA.
  **Onde existe:** Google Gemini Omni, Seedance 2.5 no Runway.

## Assistente, revisão e troca com outros programas

- **Ajuste com o mouse que volta para o código (Studio Interactivity):** a pessoa arrasta, gira e muda o tempo na tela, e o ajuste é gravado no próprio arquivo da cena.
  **Cobertura parcial no ClipForge.** A animação tem formulário na tela, que grava no documento da cena. Falta arrastar e girar com o mouse.
  **Onde existe:** Remotion Studio, Theatre.js (guarda no projeto), HyperFrames (em evolução).
- **Comentário preso a um instante:** quem revisa escreve sobre um momento exato, e a equipe vê no mesmo projeto.
  **Cobertura parcial no ClipForge.** A prévia do pixel art pode mostrar plano e segundo no canto, para a pessoa dizer onde mexer. Não há comentário preso ao vídeo.
  **Onde existe:** Jitter, Figma.
- **Desenho em camadas que já entra pronto para mover (SVG / PSD):** o arquivo do ilustrador chega separado em partes, cada uma animável.
  **Onde existe:** After Effects, Apple Motion, Cavalry, Fusion, Autograph, Moho, Cartoon Animator.
- **Animação leve para site e aplicativo (Lottie / Rive / SVG):** a animação sai num arquivo pequeno que o site toca, ou entra pronta no vídeo.
  **Cobertura parcial no ClipForge.** A animação aceita peças Lottie dentro do vídeo. Não exporta nesse formato.
  **Onde existe:** LottieFiles, Rive, Figma, Jitter, SVGator, Cavalry, Friction; DaVinci Resolve (só importa).
- **Movimento entregue como código:** tempos e curvas são copiados num formato que quem faz o site usa direto.
  **Onde existe:** Figma, Jitter (só a curva).
- **Saída para plataforma de curso (SCORM):** o vídeo sai num pacote que a plataforma de ensino reconhece e acompanha.
  **Onde existe:** Vyond (planos Enterprise e Agency).
- **Personagem exportado para jogo (Runtime Export):** sai o personagem com seus movimentos, e não um vídeo.
  **Onde existe:** Spine, Live2D, Moho.
- **Vídeo dividido entre várias máquinas (Distributed Rendering):** o vídeo é cortado em pedaços, cada máquina na internet faz um, e no fim eles são juntados.
  **Cobertura parcial no ClipForge.** A animação retoma os trechos já prontos, mas tudo é feito numa máquina só.
  **Onde existe:** Remotion, HyperFrames.

# **31. Animação 3D**

O ClipForge usa o Blender para montar salas paradas, vistas por uma câmera simples, no anúncio vertical. Esta seção lista o que existe além disso em animação 3D.

A linha «Dá para fazer por código no Blender» é uma **avaliação sem teste**, feita pela leitura dos manuais e dos arquivos do programa. O peso na máquina também é estimativa, a não ser quando o texto diz que foi medido. «Não confirmado» marca o que a pesquisa não conseguiu ver na fonte. A consulta foi feita em 24/12/2026.

## Objetos que se movem

- **Objeto 3D que se move (Object Keyframes):** um objeto da cena anda, gira, cresce ou some ao longo do tempo, com partida e freada suaves.
  **Cobertura parcial no ClipForge.** No Cenário 3D só mudam a câmera, a luz, os LEDs, o vídeo de uma tela e a sombra da pessoa. Nenhum objeto sai do lugar.
  **Onde existe:** Blender, Cinema 4D, Maya, Unreal, KeyShot.
  **Dá para fazer por código no Blender:** sim. A posição por quadro pode ser calculada por nós, como a câmera já é; leve.
- **Objeto que troca de dono (Child Of / Copy World Space):** o objeto sai da mesa, vai junto com outro e fica onde foi deixado, sem dar um pulo na imagem.
  **Cobertura parcial no ClipForge.** Um objeto pode ficar apoiado em outro ou preso a ele a cena inteira. Não troca de dono no meio.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Lê-se onde o objeto está de verdade e grava-se essa posição no novo dono.
- **Objeto que se apoia no terreno (Shrinkwrap / Floor):** o objeto fica grudado no chão ou numa superfície irregular enquanto anda.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. É uma regra pronta, mas só o Blender a calcula; para conferir por fora é preciso gravar as posições.
- **Exagerar ou suavizar entre duas poses (Push / Relax / Breakdowner):** a pessoa pega um momento do meio do movimento e o deixa mais forte ou mais calmo.
  **Onde existe:** Blender, Cascadeur (pose do meio por IA).
  **Dá para fazer por código no Blender:** em parte. É ferramenta de mão; por código calcula-se a pose e grava-se o quadro.
- **Movimentos como blocos na linha do tempo (NLA / Motion Mixer):** cada movimento vira um bloco que se corta, estica, repete e emenda com outro.
  **Onde existe:** Blender, Houdini, iClone, Maya (não confirmado).
  **Dá para fazer por código no Blender:** sim. As faixas e os blocos são criados por comando.
- **Deformações guardadas (Shape Keys):** o objeto tem formas salvas, como inteiro, amassado e inflado, e passa de uma para outra aos poucos.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. As formas e a mistura entre elas são criadas por comando; leve.
- **Física calculada e depois fixada (Bake to Keyframes):** o programa calcula a física uma vez, e o resultado vira movimento comum, que sai igual em todo render.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Permite testar várias tentativas baratas e renderizar só a melhor; sem tela, precisa de teste.

## Câmera que segue regras

- **Câmera que acompanha quem se move (Follow / Look-at):** a pessoa diz qual é o assunto, e a câmera gira ou anda atrás dele com um pequeno atraso.
  **Onde existe:** Unreal, Unity Cinemachine, Lumion, Blender.
  **Dá para fazer por código no Blender:** sim. A conta pode ficar no nosso código, fora do Blender; leve.
- **Lugar fixo do assunto na tela (Screen Position / Dead Zone):** a pessoa escolhe em que ponto da tela o assunto fica e quanto ele pode andar antes de a câmera reagir.
  **Cobertura parcial no ClipForge.** No Cenário 3D, a pessoa filmada é alinhada a uma marca no chão e a legenda é conferida contra a cabeça. A câmera não se corrige sozinha.
  **Onde existe:** Unity Cinemachine.
  **Dá para fazer por código no Blender:** em parte. Não há peça pronta; um cálculo por quadro acha o assunto na tela e corrige a câmera.
- **Enquadrar um grupo em qualquer formato (Group Framing):** a câmera se afasta ou se aproxima até todos os escolhidos caberem na tela, deitada ou em pé.
  **Onde existe:** Unity Cinemachine, Blender.
  **Dá para fazer por código no Blender:** sim. O Blender tem uma função que faz a câmera caber num conjunto de pontos.
- **Câmera que não atravessa parede (Deoccluder):** a câmera percebe o que está no caminho e se desvia para não perder o assunto.
  **Cobertura parcial no ClipForge.** A conferência avisa quando um móvel fica entre a câmera e a cabeça da pessoa. A câmera não desvia sozinha.
  **Onde existe:** Unity Cinemachine, Unreal.
  **Dá para fazer por código no Blender:** em parte. Achar o obstáculo é conta simples; escolher o desvio é regra nossa.
- **Passeio com altura e velocidade de gente (Walkthrough):** a câmera percorre um caminho na planta na altura dos olhos, sem correr, com paradas marcadas.
  **Cobertura parcial no ClipForge.** O Cenário 3D tem deslize reto entre salas e confere a velocidade da câmera. Não faz curva nem pausa.
  **Onde existe:** Blender, Revit (não confirmado).
  **Dá para fazer por código no Blender:** sim. Falta aceitar um caminho livre; cada cômodo precisa ser desenhado, e isso pesa mais que a câmera.

## Câmera: trilhos, lentes e cortes

- **Trilho e grua (Rail / Crane):** a câmera anda num trilho curvo ou sobe num braço, como nos equipamentos de cinema.
  **Onde existe:** Unreal, Unity Cinemachine, Blender.
  **Dá para fazer por código no Blender:** sim. Pode virar conta no nosso código, sem depender do Blender.
- **Catálogo de movimentos com nome (Preset Camera Paths):** a pessoa pede «volta completa», «panorâmica» ou «seguir objeto» e ajusta raio, altura e sentido.
  **Cobertura parcial no ClipForge.** O Cenário 3D tem quatro câmeras: parada, deslize, aproximação e órbita curta. Faltam panorâmica, grua, volta completa e seguir objeto.
  **Onde existe:** Lumion, KeyShot, D5 Render.
  **Dá para fazer por código no Blender:** sim. Cada movimento é uma função nova, com a conferência dela.
- **Várias câmeras na mesma cena (Camera Cuts):** a cena tem várias câmeras montadas, e marcas no tempo dizem qual está no ar.
  **Cobertura parcial no ClipForge.** Há corte seco entre salas diferentes. Dentro de uma sala existe um só enquadramento.
  **Onde existe:** Blender, Unreal, Maya, KeyShot.
  **Dá para fazer por código no Blender:** sim. O Blender troca de câmera por marcador; o nosso documento precisaria aceitar mais de uma.
- **Viagem entre duas câmeras (Camera Morph):** em vez de cortar, a imagem viaja de um enquadramento ao outro.
  **Onde existe:** Cinema 4D, Unity Cinemachine.
  **Dá para fazer por código no Blender:** sim. Uma terceira câmera mistura posição, direção e lente das outras duas.
- **Foco que acompanha ou troca de assunto (Focus Tracking):** o ponto nítido segue um objeto ou passa de um para outro no meio da fala.
  **Onde existe:** Unreal, KeyShot, Blender.
  **Dá para fazer por código no Blender:** sim. A câmera do Blender aceita focar num objeto; o desfoque aumenta o tempo de render.
- **Lente de cinema larga (Anamorphic):** a câmera imita lentes de filme, com desfoque ovalado e tamanho de sensor escolhido.
  **Cobertura parcial no ClipForge.** Já dá para escolher a distância focal, de 12 a 200 mm. Não há desfoque nem formato de lente.
  **Onde existe:** Unreal, Twinmotion (não confirmado), Blender.
  **Dá para fazer por código no Blender:** sim. Há ajustes de sensor e de formato do desfoque; a distorção se faz depois.
- **Copiar a câmera de uma foto (Camera Calibrator):** a pessoa marca linhas retas da foto, e o programa descobre a lente e a posição para o objeto 3D assentar nela.
  **Cobertura parcial no ClipForge.** A ficha de gravação faz o celular copiar a câmera da sala 3D. O caminho contrário, da foto para o 3D, não existe.
  **Onde existe:** Cinema 4D, Twinmotion (não confirmado).
  **Dá para fazer por código no Blender:** em parte. A conta é possível com as linhas marcadas por fora; foto sem linhas retas não serve.
- **Câmera movida com o celular na mão (Virtual Camera):** a pessoa anda segurando o telefone, e a câmera da cena repete o movimento (não confirmado).
  **Onde existe:** Unreal (não confirmado).
  **Dá para fazer por código no Blender:** não. Precisa de programa aberto na tela; o Unreal recomenda 32 GB de memória, o dobro desta máquina.
- **Vista de maquete sem perspectiva (Isometric Camera):** a cena é vista de cima e de canto, e tudo mantém o mesmo tamanho, perto ou longe.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. É um tipo de câmera e dois ângulos; leve.

## Produto e objeto por dentro

- **Produto que dá a volta completa (Turntable):** o objeto gira num prato, ou a câmera dá a volta inteira nele.
  **Cobertura parcial no ClipForge.** A câmera do Cenário 3D dá uma volta curta, de até 20 graus. O objeto não gira.
  **Onde existe:** Blender, KeyShot.
  **Dá para fazer por código no Blender:** sim. É uma rotação por quadro; vidro e metal pedem o render mais lento.
- **Vista explodida e remontagem (Exploded View):** as peças se afastam em ordem, param para serem vistas e voltam ao lugar.
  **Onde existe:** KeyShot, Blender, Twinmotion (não confirmado).
  **Dá para fazer por código no Blender:** sim. É só deslocar cada peça, desde que o modelo venha separado em peças; leve.
- **Corte que mostra o interior (Cutaway):** um plano atravessa o objeto e revela o que há dentro, com a face cortada pintada.
  **Onde existe:** Blender; extensões RadCut e CutAway (não confirmado).
  **Dá para fazer por código no Blender:** sim. Há dois jeitos: um fecha a face cortada e pode falhar em peça complexa; o outro é leve e deixa o corte oco.
- **Casca transparente com a peça acesa (X-ray):** o objeto fica quase invisível, e só a parte citada aparece forte.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Troca-se o material por peça; muitas camadas transparentes pesam no render realista.
- **Rótulo preso à peça (Callout):** o nome e a linha acompanham um ponto do objeto enquanto tudo gira.
  **Onde existe:** Comum em programas de animação gráfica (não confirmado).
  **Dá para fazer por código no Blender:** sim. O Blender informa onde o ponto cai na tela, e o texto é desenhado fora, nítido e fácil de traduzir.
- **Estúdio de luz com fundo infinito (Softbox / Cyclorama):** painéis de luz desenham o brilho do produto, e o fundo não tem quina.
  **Onde existe:** Blender, KeyShot.
  **Dá para fazer por código no Blender:** sim. Vira um visual pronto: painéis de luz e um fundo curvo.

## Casa, obra e cenário por peças

- **Planta que vira paredes (Floor Plan to 3D):** o programa lê o desenho da planta e levanta paredes, portas e janelas.
  **Cobertura parcial no ClipForge.** As salas são retangulares e montadas por medida. O sistema não lê planta e não faz porta nem janela visível.
  **Onde existe:** Extensões pagas do Blender, como HouseDraft (não confirmado).
  **Dá para fazer por código no Blender:** sim. Serve para desenho em linhas; ler a planta a partir de uma foto é outro problema.
- **Casa de boneca (Dollhouse View):** o teto e as paredes da frente somem para mostrar todos os cômodos de uma vez.
  **Onde existe:** Programas de arquitetura (não confirmado).
  **Dá para fazer por código no Blender:** sim. É ligar e desligar paredes ao longo do tempo.
- **Obra que se monta sozinha (Phasing):** as peças caem do alto, brotam do chão ou surgem uma a uma, na ordem escolhida.
  **Onde existe:** Lumion, D5 Render.
  **Dá para fazer por código no Blender:** sim. É o mesmo movimento com atraso entre as peças; leve.
- **Cenário com peças que encaixam (Modular Kit):** paredes, telhados, ruas e árvores do mesmo estilo se combinam em grade para formar muitos lugares.
  **Cobertura parcial no ClipForge.** As salas do Cenário 3D já saem de peças do catálogo. Não há peças de rua, vila, floresta ou área externa.
  **Onde existe:** Pacotes Quaternius, KayKit e Kenney, usados no Blender.
  **Dá para fazer por código no Blender:** sim. Formas simples são leves; cada pacote precisa entrar no catálogo com a licença aceita.

## Mapa e cidade em relevo

- **Montanhas a partir de dados de altitude (DEM):** o terreno verdadeiro de uma região vira relevo em 3D.
  **Onde existe:** Blosm, BlenderGIS (não confirmado), Blender.
  **Dá para fazer por código no Blender:** sim. Lê-se um arquivo de altitude e levanta-se a malha; área grande pesa na placa.
- **Bairro com prédios e ruas reais (OpenStreetMap):** os prédios sobem do mapa com a altura registrada, junto com ruas e rios.
  **Onde existe:** Blosm, BlenderGIS (não confirmado).
  **Dá para fazer por código no Blender:** sim. Um bairro cabe; uma cidade inteira pesa na placa e na memória. O crédito é obrigatório.
- **Foto de satélite sobre o relevo (Imagery Draping):** a imagem vista de cima cobre as montanhas e o chão.
  **Onde existe:** Blosm.
  **Dá para fazer por código no Blender:** sim. O trabalho é achar imagem que possa ser usada em vídeo que dá dinheiro.

## Muita coisa ao mesmo tempo

- **Espalhar cópias sobre uma superfície (Scatter):** milhares de objetos se distribuem por um terreno com tamanho, giro e espaço variados.
  **Cobertura parcial no ClipForge.** A sala espalha caixas, cabos e papéis por sorteio. Não cobre um terreno nem uma plateia.
  **Onde existe:** Blender, Cinema 4D, Unreal.
  **Dá para fazer por código no Blender:** sim. Cópias do mesmo modelo gastam pouca memória; modelos diferentes gastam muita.
- **Uma formação que vira outra (Morph Motion Object):** as mesmas cópias viajam de um arranjo para outro.
  **Onde existe:** Cinema 4D.
  **Dá para fazer por código no Blender:** sim. É misturar duas listas de posições.
- **Rua com trânsito que anda sozinho (Animated Paths):** a pessoa desenha um caminho, e ele se enche de carros com quantidade, velocidade e mão escolhidas.
  **Onde existe:** Twinmotion, Lumion (não confirmado), iClone (multidão de pessoas).
  **Dá para fazer por código no Blender:** em parte. Carros seguindo a rua, sim; pedestres pedem personagem 3D, que a regra do projeto não permite.
- **Gráfico em 3D a partir de planilha (3D Data):** cada linha da tabela vira uma torre, uma pilha ou um ponto no globo.
  **Cobertura parcial no ClipForge.** O motor de animação faz gráficos em duas dimensões a partir de dados. Em 3D, não.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Um script lê os números e cria os objetos; leve. A perspectiva atrapalha comparar alturas, então o número deve aparecer escrito.
- **Texto com volume que entra por letra ou palavra (String to Curves / Text Object):** cada letra, palavra ou linha 3D tem o próprio movimento.
  **Onde existe:** Cinema 4D, Blender.
  **Dá para fazer por código no Blender:** sim. Os tempos das palavras da transcrição podem comandar a entrada; leve.
- **Crescer e acumular com o tempo (Simulation Zone):** cada momento parte do anterior, então a coisa se espalha, empilha ou escorre.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. O resultado precisa ser gravado em disco antes do render, para sair sempre igual.

## Simulação

- **Tecido (Cloth):** bandeira, cortina, toalha ou balão se dobram, reagem ao vento e batem nas coisas.
  **Onde existe:** Blender, Marvelous Designer.
  **Dá para fazer por código no Blender:** sim. O cálculo é pesado para o processador; o sistema novo do Blender 5.2 ainda é experimental.
- **Vento e pressão que mudam na hora certa (Wind Controller / Pressure):** a força do vento e o quanto o tecido infla mudam ao longo da cena.
  **Onde existe:** Marvelous Designer, Blender.
  **Dá para fazer por código no Blender:** sim. São valores que aceitam mudança no tempo; depois é preciso recalcular.
- **Roupa feita por moldes (Pattern-based Garment):** as peças são desenhadas em 2D, costuradas e vestidas num corpo.
  **Onde existe:** Marvelous Designer.
  **Dá para fazer por código no Blender:** em parte. O Blender simula a costura, mas não tem o desenho do molde.
- **Pelo e cabelo (Hair Curves):** fios são criados sobre um objeto e balançam com o movimento.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** em parte. Gerar e simular, sim; pentear é trabalho de pincel. Pesado para a placa.
- **Objeto que quebra em cacos (Voronoi Fracture):** o objeto se parte em pedaços que podem ser movidos por regras ou pela física.
  **Onde existe:** Cinema 4D.
  **Dá para fazer por código no Blender:** em parte. A peça pronta vinha numa extensão antiga, Cell Fracture, que não está na nossa instalação; dá para calcular os cacos.
- **Marca deixada por onde passa (Dynamic Paint):** um objeto deixa pegada, rastro, tinta ou umidade em outro.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Precisa ser calculado antes do render; terreno grande pesa.
- **Som no instante da batida (Impact Sound):** o momento de cada choque é lido da simulação e recebe um som.
  **Onde existe:** Trabalho quase sempre manual (não confirmado).
  **Dá para fazer por código no Blender:** em parte. Os choques são calculados pelas posições gravadas, e o áudio é montado fora do Blender.

## Luz e clima

- **Luz que muda aos poucos (Light Keyframes / Ambience Keyframes):** a força e a cor de cada luz sobem e descem com o tempo.
  **Cobertura parcial no ClipForge.** No Cenário 3D, a luz acende, apaga e pisca presa à palavra falada. Não sobe aos poucos e não muda de cor.
  **Onde existe:** Blender, Twinmotion.
  **Dá para fazer por código no Blender:** sim. São valores por quadro; leve.
- **Sol e céu pela hora do dia (Sun Position / Sky):** a pessoa escolhe a hora, e o sol, o céu e as sombras acompanham.
  **Cobertura parcial no ClipForge.** Há visual de escritório de dia e de noite, sem movimento. O sol não anda.
  **Onde existe:** Blender, Twinmotion.
  **Dá para fazer por código no Blender:** sim. O céu e o ângulo do sol são ajustáveis; a posição por endereço pede conta própria.
- **Luz que só ilumina o escolhido (Light Linking):** uma luz afeta certos objetos e ignora os outros, e pode atravessar o que faria sombra.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. A sombra escolhida pode deixar o render mais lento.
- **Névoa e facho de luz no ar (Volumetrics):** o ar da cena tem poeira ou neblina, e a luz desenha um feixe.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. É pesado para a placa e nunca foi medido aqui; o render rápido faz uma versão mais simples.

## Cara de desenho, massinha e pixel

- **Sombra chapada de desenho (Toon / Cel Shading):** o 3D é pintado em poucos tons, sem a passagem suave de luz.
  **Onde existe:** Cinema 4D, iClone, Blender.
  **Dá para fazer por código no Blender:** sim. No Blender 5.2 funciona só no render rápido (não confirmado); controles melhores chegaram no 5.3.
- **Contorno automático (Line Art / Freestyle):** o programa acha as bordas do objeto e desenha a linha por cima.
  **Onde existe:** Blender, Cinema 4D.
  **Dá para fazer por código no Blender:** sim. Um método pesa no processador e o outro na memória; é preciso conferir se a linha pisca.
- **Desenho à mão dentro da cena 3D (Grease Pencil):** traços ficam soltos no espaço, e a câmera pode passar por eles.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** em parte. Traço calculado, sim; desenhar à mão pede tela e caneta.
- **Movimento em passos (On Twos):** o objeto muda de posição a cada dois ou três quadros, como numa animação feita à mão.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Repetir quadros pode cortar o tempo de render pela metade, se a câmera também parar.
- **Massinha com marca de dedo (Clay Look):** a superfície tem marcas de dedo que mudam a cada pose.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. É um material com relevo trocado a cada passo; leve.
- **Papel recortado em camadas (Paper Cutout):** folhas finas ficam separadas, e a luz cria sombra entre elas.
  **Onde existe:** Blender (não confirmado), After Effects (não confirmado).
  **Dá para fazer por código no Blender:** sim. São planos finos com textura e luz de lado; leve.
- **Cena 3D que sai em pixel art (Pixel Render):** a cena é renderizada bem pequena e ampliada sem borrar.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. É o render mais barato de todos; manter a paleta e evitar pontos piscando dá trabalho.

## Versões, acabamento e entrega

- **Uma cena, várias versões (Takes / Studios):** o mesmo arquivo guarda versões com outra cor, objeto, câmera ou luz, e todas saem em sequência.
  **Cobertura parcial no ClipForge.** Uma das salas prontas tem duas arrumações, de frente e de lado. Não há lista de versões para qualquer cena.
  **Onde existe:** Cinema 4D, KeyShot (não confirmado), Houdini (não confirmado).
  **Dá para fazer por código no Blender:** sim. Falta um formato para a lista; cada versão custa um render inteiro.
- **Tentativas guardadas com nome (Take Recorder):** cada gravação de movimento fica salva com número e descrição, sem apagar a anterior.
  **Onde existe:** Unreal.
  **Dá para fazer por código no Blender:** em parte. Cada tentativa pode ser guardada e renderizada; não há gravador.
- **Render rápido para a entrega (Real-time Render):** o vídeo final sai num motor muito mais rápido, menos fiel na luz.
  **Cobertura parcial no ClipForge.** O motor rápido (EEVEE) só faz rascunho. A entrega sai sempre no realista (Cycles).
  **Onde existe:** Blender, Unreal, Twinmotion, D5 Render.
  **Dá para fazer por código no Blender:** sim. Na sala de teste, 0,69 segundo por quadro contra 6,1. Usar na entrega muda uma decisão registrada do projeto.
- **Máscara automática de cada objeto (Cryptomatte):** o render entrega um recorte exato de cada objeto ou material.
  **Cobertura parcial no ClipForge.** Só existe a máscara do móvel que fica na frente da pessoa. Não há uma para cada objeto.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Os arquivos ficam grandes, mas evitam um novo render.
- **Objeto 3D com fundo transparente (Alpha Render):** só o objeto e a sombra saem, prontos para entrar por cima de qualquer vídeo.
  **Onde existe:** Blender.
  **Dá para fazer por código no Blender:** sim. Hoje a nossa saída não guarda transparência; é uma opção do render.
- **Câmera 3D entregue a outro programa (3D Camera Export):** a posição da câmera em cada quadro vai num arquivo, e títulos e desenhos ficam presos à cena.
  **Onde existe:** Google Earth Studio, Autodesk Flow Studio (não confirmado).
  **Dá para fazer por código no Blender:** sim. A nossa câmera já é uma conta por quadro; falta combinar o formato do arquivo.
- **Cena interativa que também vira vídeo (Interactive 3D):** a pessoa clica e gira o objeto no site, e a mesma cena é exportada em vídeo.
  **Onde existe:** Spline.
  **Dá para fazer por código no Blender:** não. O Blender entrega o vídeo e o modelo; a parte de clicar é feita em outro programa.

## Cenas escaneadas e inteligência artificial

- **Lugar real escaneado (Gaussian Splats):** muitas fotos de um lugar viram uma cena por onde a câmera passeia.
  **Onde existe:** Blender 5.3, Houdini 22, D5 Render (não confirmado).
  **Dá para fazer por código no Blender:** em parte. Só a partir do Blender 5.3, e o nosso é o 5.2.6; as próprias notas dizem que ainda é lento. Peso em 8 GB não confirmado.
- **Modelo 3D a partir de foto ou texto (Image-to-3D):** a pessoa envia uma imagem ou descreve o objeto e recebe um modelo.
  **Onde existe:** Meshy, Viggle.
  **Dá para fazer por código no Blender:** não. É serviço de IA na internet; a regra do Cenário 3D não aceita IA generativa, e o plano grátis do Meshy exige crédito (não confirmado).
- **Maquete 3D como guia da IA (Clay Render Reference):** uma cena cinza define espaço e câmera, e a IA cria a imagem final por cima.
  **Cobertura parcial no ClipForge.** O Cenário 3D já gera o esboço cinza com a câmera certa. Não o envia a nenhuma IA, e a regra atual não permite.
  **Onde existe:** Seedance 2.5, Kling 4.0.
  **Dá para fazer por código no Blender:** em parte. A maquete, sim; a imagem final vem de um serviço pago.

## Personagem 3D (só informação)

> **Isto está proibido hoje.** A regra do Cenário 3D diz que gente na tela é sempre gente filmada e que não há pessoas nem personagens 3D (`index.html#cenario-3d-regras`). Os itens abaixo existem em outros programas e estão aqui para consulta. Usar qualquer um pede uma decisão nova.

- **Pessoa pronta e ajustável (MetaHuman / Digital Human) — só informação:** a pessoa escolhe corpo, rosto, cabelo e roupa e recebe um humano 3D com esqueleto.
  **Onde existe:** Character Creator 5, Unreal MetaHuman; extensão MPFB do Blender (não confirmado).
  **Dá para fazer por código no Blender:** não. O Blender não traz um gerador de pessoas; MetaHuman deve pesar demais para esta máquina.
- **Cabeça 3D a partir de uma foto (Headshot) — só informação:** uma foto vira uma cabeça 3D parecida, pronta para animar.
  **Onde existe:** Character Creator 5 com Headshot 3.
  **Dá para fazer por código no Blender:** não. É um complemento pago, e a foto precisa do consentimento da pessoa.
- **Esqueleto e controles automáticos (Auto-rig / Rigify) — só informação:** o programa coloca ossos, pesos e controles num modelo parado.
  **Onde existe:** Blender (Rigify), AccuRIG, Meshy, Houdini, Mixamo (não confirmado).
  **Dá para fazer por código no Blender:** em parte. O Rigify vem instalado; ajustar os ossos ao corpo pede olho humano.
- **Mão que alcança e olhar que acompanha (Reach / Look-at) — só informação:** a pessoa marca o alvo, e a mão vai até ele enquanto a cabeça olha.
  **Onde existe:** IClone, Unreal, Blender.
  **Dá para fazer por código no Blender:** sim. São regras prontas sobre o esqueleto.
- **Pose que se ajeita sozinha (AutoPosing) — só informação:** a pessoa move uma mão, e o resto do corpo se arruma de forma natural (não confirmado).
  **Onde existe:** Cascadeur.
  **Dá para fazer por código no Blender:** não. O Blender não tem algo parecido que a pesquisa tenha achado.
- **Pulo e queda com peso certo (AutoPhysics / Ballistic Trajectory) — só informação:** o programa calcula o arco do corpo no ar, mostra uma versão corrigida ao lado e marca os quadros sem solução.
  **Onde existe:** Cascadeur.
  **Dá para fazer por código no Blender:** em parte. O arco é conta simples; corrigir pose e giro, não.
- **Movimentos prontos de catálogo (Motion Library) — só informação:** a pessoa escolhe andar, sentar ou apontar numa lista e aplica no personagem.
  **Onde existe:** ActorCore, Meshy, Mixamo (não confirmado).
  **Dá para fazer por código no Blender:** em parte. Importar o arquivo, sim; a licença de cada movimento precisa ser aceita.
- **O mesmo movimento em outro corpo (Retargeting) — só informação:** o andar de um personagem é adaptado a outro, mais baixo ou mais largo.
  **Onde existe:** DeepMotion, Rokoko, AccuRIG, Houdini.
  **Dá para fazer por código no Blender:** em parte. Pede extensão ou um script que ligue os ossos de um corpo aos do outro.
- **Personagem que anda pelo caminho desenhado (Motion Director / MotionMaker) — só informação:** a pessoa traça a linha, e o programa cria os passos.
  **Onde existe:** IClone, Maya 2027 (pessoas, cachorro e cavalo).
  **Dá para fazer por código no Blender:** em parte. Seguir a linha, sim; criar o passo, não.
- **Movimento copiado de um vídeo comum (Markerless Mocap) — só informação:** um vídeo de celular vira movimento 3D, sem roupa especial.
  **Onde existe:** Move, DeepMotion, Rokoko Vision, Cascadeur.
  **Dá para fazer por código no Blender:** não. É feito em outro programa ou na internet; o Blender só recebe o resultado.
- **Limpeza do movimento capturado (Mocap Cleaning) — só informação:** o programa tira tremor, pé escorregando e braço fora do lugar.
  **Onde existe:** Cascadeur, DeepMotion.
  **Dá para fazer por código no Blender:** em parte. Suavizar, sim; firmar o pé no chão pede regra própria.
- **Texto que vira movimento (Text-to-Motion) — só informação:** a pessoa descreve a ação, e a IA cria a animação do corpo.
  **Onde existe:** SayMotion, Meshy.
  **Dá para fazer por código no Blender:** não. É serviço de IA pago por uso.
- **Rosto movido pela voz (Audio-driven Animation) — só informação:** o áudio mexe boca, piscadas e cabeça, com humor escolhido.
  **Onde existe:** Unreal MetaHuman, iClone (boca, com 16 estilos de fala).
  **Dá para fazer por código no Blender:** em parte. A boca pode seguir a transcrição; a expressão automática, não. Qualidade em português não confirmada.
- **Corpo que desaba (Ragdoll) — só informação:** o personagem cai como boneco e é empurrado por vento ou batida.
  **Onde existe:** Houdini 22.
  **Dá para fazer por código no Blender:** em parte. Há corpos rígidos e juntas, mas o boneco precisa ser montado por script.

# **32. Criação de música e som**

O que os programas feitos para criar música, efeitos e som de jogo oferecem e que falta aqui, ou existe em parte. As seções 17 a 19 cuidam de editar, tratar e medir som; esta cuida de criar. Pesquisa de 26/12/2026, pelas páginas e manuais dos programas; nenhum foi testado. «(não confirmado)» marca o que veio só de busca ou de terceiros.

**O que já existe.** O estúdio de pixel art toca partituras escritas em código, com 43 instrumentos calculados, e tem 56 efeitos prontos. O anúncio vertical cria trilha eletrônica por clima, tom e acordes. A Edição não cria: importa a música e a mistura. Ninguém avaliou de ouvido todos esses sons.

**Peso** é uma sugestão para quem quer fazer trilha e efeitos completos: essencial, útil ou raro. A linha «Dá para fazer por código» só aparece quando a resposta não é um simples sim. É **avaliação sem teste**, para um programa local em Python e FFmpeg.

**No jogo, quem toca é a engine.** Nas funções de jogo, o papel do ClipForge é gerar os arquivos e as regras e deixar ouvir um ensaio.

**Decisões que são do usuário:** usar gravações de instrumentos, que o estúdio hoje não usa; baixar qualquer modelo de inteligência artificial; e ter som em tempo real, que é outro tipo de sistema. Serviços pela internet aparecem só como exemplo de onde a função existe, porque o ClipForge roda no computador da pessoa.

## Escrever as notas

- **Grade de notas (Piano Roll):** a pessoa desenha a música em uma grade, em que a altura é o som mais agudo ou mais grave e a largura é o tempo que ele dura.
  **Onde existe:** Ableton Live, FL Studio, Bitwig, Reaper, Reason, LMMS, GarageBand, FamiStudio. **Dá para fazer por código:** em parte, porque guardar e mudar notas é fácil, mas a grade para arrastar exige uma tela própria. **Peso:** essencial.
- **Escrever a música como texto (Mini-notation / TinyNotation):** uma linha curta de texto descreve notas, pausas, repetições e acordes.
  **Cobertura parcial no ClipForge.** No pixel art, a melodia já se escreve numa linha de texto, com acento, nota curta e pausa. É um arquivo Python, e cada linha serve a um instrumento.
  **Onde existe:** Strudel, TidalCycles, music21, Renoise. **Peso:** essencial.
- **Escrever nota por nota, com a música parada (Step Input / Step Recording):** a pessoa toca uma tecla de cada vez e o programa avança sozinho para o próximo ponto.
  **Onde existe:** Ableton Live, Reaper, LMMS, Cubase. **Peso:** útil.
- **Tocar com o teclado do computador ou um teclado musical (MIDI Input):** as teclas viram notas gravadas, com a força de cada toque quando o aparelho mede isso.
  **Onde existe:** Ableton Live, Reaper, MuseScore, Renoise, FamiStudio, Furnace. **Dá para fazer por código:** em parte, porque exige biblioteca de MIDI e resposta rápida do som. **Peso:** útil.
- **Cortar, juntar e completar notas (Split / Chop / Join / Legato):** uma nota longa vira várias curtas, várias viram uma, ou cada nota se estica até encostar na próxima.
  **Onde existe:** Ableton Live, FL Studio, Reason. **Peso:** essencial.
- **Achar notas por regra (Find and Select / Logical Edit):** o programa seleciona de uma vez todas as notas fracas, curtas, fora da escala ou de certa altura.
  **Onde existe:** Ableton Live, FL Studio, Reason. **Peso:** útil.
- **Calar uma nota sem apagar (Deactivate / Mute Note):** a nota continua escrita, mas não toca até ser ligada de novo.
  **Onde existe:** Ableton Live, FL Studio, Reason. **Peso:** útil.
- **Ver outra parte ao fundo (Ghost Notes / Layered Editing):** as notas de outro instrumento aparecem apagadas atrás das que a pessoa está escrevendo.
  **Onde existe:** FL Studio, Bitwig, LMMS. **Dá para fazer por código:** em parte, porque depende da tela da grade de notas. **Peso:** útil.
- **Editar vários trechos juntos (Multi-clip Editing):** notas de vários trechos ou instrumentos ficam na mesma tela e mudam de uma vez.
  **Onde existe:** Ableton Live, Bitwig. **Peso:** útil.
- **Força de cada nota (Velocity):** cada nota guarda se foi tocada fraca ou forte, e dá para desenhar, limitar ou criar uma subida.
  **Cobertura parcial no ClipForge.** Cada nota do pixel art já tem um número de força. Falta desenhar uma subida ou mudar a força de várias de uma vez.
  **Onde existe:** Ableton Live, FL Studio, Reason, Logic Pro. **Peso:** essencial.
- **Subir, descer e inverter a melodia (Transpose / Invert / Reverse):** as notas mudam de altura juntas, viram de cabeça para baixo ou tocam de trás para a frente.
  **Onde existe:** Ableton Live, FL Studio, Renoise, Reason, Strudel. **Peso:** essencial.
- **Esticar ou apertar um trecho de notas (Note Stretch / Scale Tempo):** um grupo de notas passa a durar o dobro, a metade ou o tempo exato pedido.
  **Onde existe:** Ableton Live, Reason, Renoise, Cubase. **Peso:** essencial.
- **Mudar muitos valores de uma vez (MIDI Transform / Advanced Edit):** soma, multiplica, limita ou cria uma passagem gradual em notas, força e controles.
  **Onde existe:** Logic Pro, Renoise, FL Studio, Cubase. **Peso:** útil.
- **Embaralhar o que já existe (Recombine / Alter Notes):** altura, ritmo ou força trocam de lugar entre as notas, sem criar material estranho à música.
  **Onde existe:** Ableton Live, Reason, TidalCycles. **Peso:** útil.
- **Enfeites de nota (Ornament / Flam / Grace Notes):** notas rapidíssimas entram antes da principal, como faz um baterista ou flautista.
  **Onde existe:** Ableton Live, FL Studio, MuseScore. **Peso:** útil.
- **Encher o espaço entre duas notas (Connect):** o programa cria notas de passagem para ligar uma nota à outra.
  **Onde existe:** Ableton Live. **Peso:** raro.
- **Tocar o acorde como violão (Strum):** as notas do acorde entram uma depois da outra, para cima ou para baixo.
  **Cobertura parcial no ClipForge.** O pixel art já atrasa as cordas de um acorde, nos dois sentidos, em cordas dedilhadas, piano, vibrafone e celesta. Falta na trilha do anúncio.
  **Onde existe:** Ableton Live, FL Studio, Bitwig, Cubase, LMMS. **Peso:** útil.
- **Jeito de tocar a nota (Articulation):** notas ligadas, soltas ou bem curtas, mudando a duração de cada uma.
  **Cobertura parcial no ClipForge.** No pixel art, a nota pode ser ligada, curta, com palheta ou beliscada, conforme o instrumento. Falta uma lista única de jeitos de tocar que valha para todos.
  **Onde existe:** Ableton Live, FL Studio, MuseScore. **Peso:** útil.
- **Trocar o jeito do instrumento na escrita (Expression Maps / Sound Variations):** a pessoa escreve «arco» ou «beliscado», e o instrumento troca para a gravação certa.
  **Onde existe:** Cubase, Dorico. **Dá para fazer por código:** em parte, porque exige um instrumento com gravações de cada jeito. **Peso:** útil.

## Ritmo e jeito de tocar

- **Pôr as notas no tempo (Quantize):** notas tortas vão para o ponto certo da batida, por inteiro ou só um pouco.
  **Cobertura parcial no ClipForge.** As notas já nascem no ponto certo. Falta acertar algo tocado ou importado.
  **Onde existe:** Ableton Live, FL Studio, Reaper, Reason, Bitwig, Renoise. **Peso:** essencial.
- **Pôr o áudio no tempo (Audio Quantize):** o mesmo acerto, feito em uma gravação de verdade, esticando pedaços dela.
  **Onde existe:** Ableton Live, Reason. **Dá para fazer por código:** em parte, porque achar os ataques é viável, mas esticar sem defeito depende de um bom algoritmo. **Peso:** útil.
- **Balanço (Swing / Shuffle):** uma nota sim, uma não atrasa um pouco, e o ritmo reto ganha gingado.
  **Cobertura parcial no ClipForge.** No pixel art, cada trecho tem um suingue, de reto a tercina. Falta mudar no meio do trecho e usar na trilha do anúncio.
  **Onde existe:** FL Studio, Bitwig, Reason, MuseScore, Strudel. **Peso:** essencial.
- **Copiar o jeito de tocar de outra música (Groove Template / Extract Groove):** o programa mede o tempo e a força de um trecho e aplica esse jeito em outro.
  **Cobertura parcial no ClipForge.** A música do pixel art já sai com pequenos erros de tempo e força, em quantidade fixa. Falta escolher a quantidade ou copiar o jeito de outra gravação.
  **Onde existe:** Ableton Live, Reason, FL Studio. **Dá para fazer por código:** em parte, porque notas são fáceis; tirar o jeito de uma gravação depende de achar bem cada ataque. **Peso:** útil.
- **Acento que se repete (Accent):** algumas batidas ficam um pouco mais fortes em intervalos regulares.
  **Cobertura parcial no ClipForge.** No pixel art, a primeira nota de cada quatro sai mais forte, sempre com o mesmo peso.
  **Onde existe:** Bitwig, Ableton Live. **Peso:** útil.
- **Bateria por quadradinhos (Step Sequencer):** o tempo é dividido em casas, e a pessoa acende as que devem soar.
  **Cobertura parcial no ClipForge.** No pixel art, a batida já se escreve como um desenho de letras e pontos. No anúncio, os padrões são fixos por clima. Falta a tela de casas.
  **Onde existe:** FL Studio, Logic Pro, Reason, Cubase, BandLab. **Peso:** essencial.
- **Gerador de ritmo (Rhythm Generator / Beat Map):** cria uma batida a partir de densidade, acentos e divisão do tempo.
  **Onde existe:** Ableton Live, Reason. **Peso:** essencial.
- **Batidas espalhadas por igual (Euclidean Rhythm):** a pessoa diz quantas batidas cabem em quantos espaços, e elas se distribuem da forma mais regular.
  **Onde existe:** Ableton Live, Strudel, TidalCycles. **Peso:** útil.
- **Chance de cada nota tocar (Note Probability / Chance):** uma nota pode tocar sempre, às vezes ou quase nunca a cada volta.
  **Onde existe:** Ableton Live, Bitwig, Renoise, Strudel, TidalCycles. **Peso:** essencial.
- **Nota que só toca em certas voltas (Recurrence / Conditional Trig):** a nota aparece só na primeira volta, na quarta, ou quando outra não tocou.
  **Onde existe:** Bitwig, Strudel. **Peso:** útil.
- **Grupo em que só uma nota é sorteada (Play One / Random Choice):** entre várias opções escritas, o programa escolhe uma por vez.
  **Onde existe:** Ableton Live, Strudel, TidalCycles. **Peso:** útil.
- **Sorteio que dá para repetir (Random Seed):** o acaso tem um número; com o mesmo número, a música sai idêntica.
  **Cobertura parcial no ClipForge.** A mesma entrada dá sempre o mesmo som. No anúncio, a pessoa escolhe a semente; no comando do pixel art, ainda não.
  **Onde existe:** Sonic Pi, Bitwig, FL Studio, Strudel. **Peso:** essencial.
- **Acaso suave (Perlin Noise / Smooth Random):** o valor muda sozinho, sem pulos, como o vento.
  **Onde existe:** TidalCycles, Strudel. **Peso:** útil.
- **Nota que se repete sozinha (Note Repeat / Ratchet / Bouncing):** uma nota vira várias, iguais, aceleradas ou como uma bola quicando.
  **Cobertura parcial no ClipForge.** A lista de efeitos do pixel art já repete e acelera um som. Notas de música, não.
  **Onde existe:** Bitwig, Renoise, TidalCycles. **Peso:** útil.
- **Mudança só de vez em quando (Every / Sometimes):** uma regra, como «toque ao contrário», vale a cada tantas voltas ou às vezes.
  **Onde existe:** TidalCycles, Strudel. **Peso:** útil.
- **Virada automática no fim do ciclo (Fills / Rhythmic Variation):** o ritmo fica mais cheio perto da troca de trecho, preenchendo os silêncios.
  **Onde existe:** SuperCollider, Bitwig. **Peso:** útil.
- **Voltas de tamanhos diferentes (Polymeter):** cada instrumento repete em um comprimento, e o encontro entre eles vai mudando.
  **Onde existe:** Strudel, FL Studio, Logic Pro. **Peso:** útil.
- **Curva que controla um valor (Signals / Pattern LFO):** uma onda desenhada sobe e desce a força, a altura ou outro ajuste das notas.
  **Onde existe:** Strudel, Ableton Live, FL Studio. **Peso:** útil.

## Escalas e acordes

- **Só notas que combinam (Scale / Snap to Scale):** a pessoa escolhe um clima ou escala, e o programa destaca ou corrige as notas que não pertencem a ela.
  **Cobertura parcial no ClipForge.** A trilha do anúncio aceita quatro escalas por nome ou uma lista própria. O pixel art não confere escala.
  **Onde existe:** Ableton Live, FL Studio, Cubase, Bitwig, Reason, Strudel. **Peso:** essencial.
- **Subir por degraus da escala (Diatonic Transpose):** a melodia muda de altura e continua dentro do tom, em vez de só deslizar.
  **Onde existe:** Ableton Live, Cubase, Strudel. **Peso:** útil.
- **Acordes prontos (Chord Stamp / Chord Tool):** um clique põe o acorde inteiro, ou uma nota só vira um acorde.
  **Cobertura parcial no ClipForge.** No anúncio, o acorde sai pelo grau da escala, um por compasso. No pixel art, é escrito nota por nota. Nenhum dos dois entende «Am7».
  **Onde existe:** FL Studio, Ableton Live, Reason, Bitwig. **Peso:** essencial.
- **Botões de acorde (Chord Pads):** cada botão guarda um acorde; a pessoa toca vários até achar a ordem que gosta.
  **Onde existe:** Cubase. **Dá para fazer por código:** em parte, porque os acordes são simples, mas tocar na hora pede uma tela com som imediato. **Peso:** útil.
- **Linha de acordes que manda em todos (Chord Track):** os acordes ficam em uma faixa própria, e os instrumentos se ajustam quando ela muda.
  **Cobertura parcial no ClipForge.** No anúncio, baixo, fundo e arpejo seguem os acordes informados. No pixel art, cada parte é escrita à mão.
  **Onde existe:** Fender Studio Pro, Logic Pro, Cubase. **Peso:** essencial.
- **Descobrir os acordes de uma música (Chord Detection / Chord ID):** o programa ouve um áudio ou lê as notas e escreve quais acordes estão ali.
  **Onde existe:** Fender Studio Pro, Logic Pro. **Dá para fazer por código:** em parte, porque com notas escritas é viável, mas em áudio misturado o acerto varia. **Peso:** útil.
- **Descobrir o tom (Key Detection):** diz em que tom a música está e com quanta certeza.
  **Cobertura parcial no ClipForge.** O pixel art descobre o tom da música que ele mesmo compôs, pela partitura. De um áudio pronto, não.
  **Onde existe:** music21, Fender Studio Pro, FL Studio. **Peso:** útil.
- **Sugerir o próximo acorde (Chord Assistant):** o programa mostra opções que combinam com o que já foi escrito, das óbvias às ousadas.
  **Onde existe:** Cubase, Fender Studio Pro, FL Studio. **Peso:** útil.
- **Criar a sequência de acordes inteira (Chord Progression Generator):** a pessoa escolhe tom e quão comum ou ousada quer a harmonia, e recebe quatro ou mais acordes.
  **Onde existe:** FL Studio, Logic Pro. **Peso:** essencial.
- **Acordes que combinam com a melodia (Harmonize / Analyze):** a melodia já existe, e o programa procura os acordes que cabem embaixo dela.
  **Onde existe:** FL Studio, Bitwig. **Peso:** útil.
- **Passagem suave entre acordes (Voicing / Adaptive Voicing):** as notas de um acorde andam o mínimo possível até o próximo, como faz um pianista.
  **Onde existe:** Cubase, Strudel, FL Studio. **Peso:** essencial.
- **Aviso de choque entre vozes (Voice-leading Check):** confere se duas melodias andam coladas ou se cruzam de um jeito que a tradição evita.
  **Onde existe:** music21. **Peso:** raro.
- **Outras afinações (Microtuning / Tuning Systems):** a música usa notas que ficam entre as teclas do piano, como em várias culturas.
  **Onde existe:** Ableton Live, Bitwig, LMMS. **Peso:** útil.
- **Ler e escrever acordes por graus (Roman Numerals / Nashville):** o acorde é escrito pela função que tem no tom, e a mesma sequência serve em qualquer tom.
  **Cobertura parcial no ClipForge.** A trilha do anúncio aceita acordes por grau. O pixel art, não.
  **Onde existe:** FL Studio, Logic Pro, music21, Cubase. **Peso:** útil.

## Criar ideias e variar um tema

- **Gerador de melodia (Riff Machine / Seed / Shape):** o programa inventa uma melodia dentro dos limites que a pessoa escolheu.
  **Onde existe:** FL Studio, Ableton Live, Waveform. **Peso:** essencial.
- **Acorde que vira melodia rápida (Arpeggiator):** as notas do acorde tocam uma por vez, subindo, descendo ou em ordem sorteada.
  **Cobertura parcial no ClipForge.** Há acorde aberto e troca rápida de notas do chip no pixel art, e um arpejo pronto por clima no anúncio. Falta escolher sentido, oitavas e ritmo sobre qualquer acorde.
  **Onde existe:** Ableton Live, FL Studio, Bitwig, Reason, Strudel. **Peso:** essencial.
- **Criar uma variação do que já existe (Pattern Mutator):** o programa muda um pouco altura, tempo e força, mantendo a ideia reconhecível.
  **Cobertura parcial no ClipForge.** No anúncio, a mesma faixa sai com outra semente, outro tom ou outra duração. No pixel art, a variação é escrita à mão.
  **Onde existe:** Reason. **Peso:** essencial.
- **Frases que sabem quem vem depois (Phrase Network / Markov):** cada trecho tem uma lista do que pode segui-lo, e a ordem é sorteada sem quebrar a música.
  **Onde existe:** SuperCollider, TidalCycles. **Peso:** útil.
- **Músicos virtuais (Session Players / Drummer):** baterista, baixista e tecladista criam a parte deles seguindo os acordes e o estilo pedido.
  **Cobertura parcial no ClipForge.** O anúncio monta sozinho bateria, baixo e acompanhamento, em três climas com arranjo parecido. Não há músicos de outros estilos.
  **Onde existe:** Logic Pro, GarageBand. **Dá para fazer por código:** em parte, porque dá para criar padrões por estilo, mas soar como músico real exige muita referência. **Peso:** útil.
- **Ideias prontas para começar (SongStarter / Loop Starter):** o programa entrega um ponto de partida musical para a pessoa modificar.
  **Cobertura parcial no ClipForge.** O anúncio tem três climas prontos e aceita um próprio, em arquivo. O pixel art começa de uma partitura vazia ou de uma das duas músicas do acervo.
  **Onde existe:** BandLab, FL Studio. **Peso:** útil.
- **Continuar a frase (Continue):** dado um começo, o programa escreve os próximos compassos, até 32.
  **Onde existe:** Magenta Studio. **Peso:** útil.
- **Misturar duas ideias (Interpolate):** o programa cria até 16 passos entre dois ritmos ou duas melodias.
  **Onde existe:** Magenta Studio. **Dá para fazer por código:** em parte, por regras fica mais simples. **Peso:** útil.
- **Mudar o estilo e manter a música (Cover / Remix):** a melodia e a estrutura ficam, e mudam instrumentos e estilo, com um controle de fidelidade.
  **Onde existe:** ACE-Step 1.5. **Peso:** essencial.
- **Refazer só um pedaço (Repaint / Inpainting):** escolhe-se do segundo 20 ao 35, e só isso muda.
  **Onde existe:** Locais: ACE-Step 1.5 (3 a 90 segundos), Stable Audio 3; internet: ElevenLabs. **Peso:** essencial.
- **Mudar uma nota sem refazer a música (Incremental Render):** só o pedaço mudado é calculado de novo, e o resto fica como estava.
  **Cobertura parcial no ClipForge.** Hoje a música inteira é calculada de novo a cada mudança. Um tema de 20 segundos levou de 10 a 14 segundos.
  **Peso:** essencial.
- **Esticar a música além do fim (Extend / Continuation):** o programa ouve o final e escreve mais.
  **Cobertura parcial no ClipForge.** A música feita no programa pode ser refeita em outra duração. Ela é recalculada inteira, e música pronta não se estende.
  **Onde existe:** Locais: Stable Audio 3, MusicGen; internet: Suno e Udio (não confirmado). **Peso:** essencial.
- **Juntar um instrumento novo (Lego / Add Layer):** dá-se a música, pede-se bateria, e ela vem no mesmo ritmo e harmonia.
  **Onde existe:** ACE-Step 1.5, só no modelo «base». **Peso:** essencial.
- **Bateria tirada de outro ritmo (Drumify):** o ritmo de qualquer parte vira uma levada.
  **Onde existe:** Magenta Studio. **Peso:** raro.
- **Pedido curto que vira pedido completo (Query Rewriting):** a pessoa escreve uma frase, e o programa completa estilo, andamento e partes.
  **Onde existe:** ACE-Step 1.5. **Peso:** útil.

## Montar a música

- **Padrão que se repete e muda em um lugar só (Pattern / Alias / Instance):** o trecho é escrito uma vez e usado muitas; corrigir um corrige todos, ou a pessoa solta uma cópia.
  **Cobertura parcial no ClipForge.** No pixel art, um bloco repete, e o motor contínuo reusa um trecho pelo nome, dentro da mesma partitura.
  **Onde existe:** FL Studio, Renoise, FamiStudio, BeepBox. **Peso:** essencial.
- **Lista de partes com nome (Arranger Track / Blocks / Sections):** introdução, tema, refrão e final viram blocos que se arrastam e se repetem.
  **Cobertura parcial no ClipForge.** A partitura do pixel art já tem blocos e trechos com nome, em código. Falta a tela para arrastar.
  **Onde existe:** Fender Studio Pro, Cubase, Reason, Renoise. **Peso:** essencial.
- **Mudar a força de cada bloco (Section Energy):** cada parte da música tem nível de energia e instrumentos próprios (não confirmado).
  **Cobertura parcial no ClipForge.** O anúncio segue sempre a mesma forma: abertura, levada, subida, virada e fecho. Não se escolhe a força de cada parte.
  **Onde existe:** Soundraw (não confirmado). **Peso:** essencial.
- **Grade de trechos para disparar (Session View / Clip Launcher):** os trechos ficam em uma grade, e a pessoa toca qualquer combinação sem sair do ritmo.
  **Onde existe:** Ableton Live, Bitwig, Logic Pro, FL Studio, Waveform. **Dá para fazer por código:** em parte, porque gerar as combinações é simples, mas tocar na hora pede um motor em tempo real. **Peso:** útil.
- **Conjunto de trechos que entram juntos (Scenes):** uma linha da grade reúne o que cada instrumento toca, e pode ter velocidade própria.
  **Onde existe:** Ableton Live, Bitwig. **Peso:** útil.
- **O que toca depois, por regra ou sorte (Follow Actions):** quando um trecho acaba, vem o próximo, um sorteado ou o mesmo de novo.
  **Onde existe:** Ableton Live. **Peso:** útil.
- **Gravar a improvisação como música (Session to Arrangement):** tudo o que a pessoa disparou e mexeu vira uma linha do tempo pronta para corrigir.
  **Onde existe:** Ableton Live. **Dá para fazer por código:** em parte, porque depende de tocar em tempo real. **Peso:** raro.
- **Rascunho ao lado da música (Scratch Pad):** uma área separada para testar outra ordem sem estragar a versão principal.
  **Onde existe:** Fender Studio Pro. **Peso:** útil.
- **Mexer no tempo de todas as faixas (Insert / Delete / Duplicate Time):** abrir, tirar ou repetir um pedaço da música empurra tudo o que vem depois.
  **Onde existe:** Ableton Live, FL Studio. **Peso:** essencial.
- **Marcas na linha do tempo da música (Locators / Time Markers):** pontos com nome para saltar, repetir ou trocar de compasso.
  **Cobertura parcial no ClipForge.** Os marcos do pixel art prendem a música a planos e falas. Falta marcar um ponto da própria música e levá-lo para fora.
  **Onde existe:** Ableton Live, FL Studio, Reaper. **Peso:** essencial.
- **Vários arranjos no mesmo projeto (Arrangements / Project Alternatives):** versão curta, longa e sem bateria convivem com os mesmos instrumentos.
  **Cobertura parcial no ClipForge.** Tema do pixel art e trilha do anúncio saem em outra duração. Falta guardar versões curta, longa e sem melodia no mesmo projeto.
  **Onde existe:** FL Studio, Logic Pro, Cubase. **Peso:** essencial.
- **Versões guardadas de uma faixa (Track Versions / Track Alternatives):** só um instrumento tem versões A, B e C, e a pessoa troca enquanto ouve.
  **Onde existe:** Logic Pro, Cubase. **Peso:** útil.
- **Projeto dentro do projeto (Subprojects):** uma peça pronta entra como um item só e se atualiza quando o original muda.
  **Onde existe:** Reaper. **Peso:** útil.
- **Juntar partes de outro projeto (Merge Songs / Import Tracks):** traz faixas, instrumentos ou trechos de outra música para a atual.
  **Onde existe:** Ableton Live, FamiStudio. **Peso:** útil.
- **Separar e juntar vozes (Implode / Explode / Extract Notes):** um acorde é dividido entre vários instrumentos, ou várias partes viram uma só.
  **Onde existe:** MuseScore, Reason. **Peso:** útil.
- **Biblioteca de frases e padrões próprios (Phrases / Pattern Browser / Live Clips):** trechos bons ficam guardados com o instrumento e são reutilizados.
  **Cobertura parcial no ClipForge.** O acervo guarda músicas inteiras, com ficha e busca. Falta guardar frases, levadas e trechos.
  **Onde existe:** Renoise, Logic Pro, Ableton Live. **Peso:** essencial.
- **Qualquer instrumento na mesma música (One Engine):** todos os instrumentos do programa podem tocar juntos na mesma peça.
  **Cobertura parcial no ClipForge.** O pixel art tem dois motores. Chip e bateria tocam em um; arco, clarinete e celesta, no outro. Uma música não junta os dois grupos.
  **Peso:** essencial.
- **Compor sem vídeo (Standalone Project):** a música existe sozinha, com duração, compassos e partes próprias.
  **Cobertura parcial no ClipForge.** O pixel art já compõe o tema de uma música só com a duração, de 8 a 90 segundos. A partitura completa ainda pede os tempos de um vídeo.
  **Peso:** essencial.

## Andamento e encaixe na imagem

- **Velocidade que muda no caminho (Tempo Map / Tempo Automation):** a música acelera, desacelera ou salta de velocidade em pontos escolhidos.
  **Cobertura parcial no ClipForge.** No pixel art, cada trecho tem o próprio andamento, sempre constante. Falta acelerar ou segurar aos poucos.
  **Onde existe:** Ableton Live, Logic Pro, Reaper, Renoise, Furnace. **Peso:** essencial.
- **Trocar o compasso no meio (Time Signature Changes):** a contagem passa, por exemplo, de quatro para três tempos em um trecho.
  **Onde existe:** Ableton Live, FL Studio, Reaper, MuseScore. **Peso:** útil.
- **Desacelerar uma frase com expressão (Time Warp / Rubato):** as notas de um trecho seguem uma curva de velocidade, sem mudar o resto.
  **Onde existe:** Ableton Live, Cubase. **Peso:** útil.
- **Marcar a velocidade batendo o dedo (Tap Tempo):** a pessoa bate no ritmo que imagina, e o programa calcula o número.
  **Onde existe:** Ableton Live, Logic Pro, LMMS, Reason. **Peso:** útil.
- **Clique para tocar junto (Metronome / Count-in):** um som marca o tempo e conta antes de a gravação começar.
  **Onde existe:** Ableton Live, Reason, MuseScore. **Peso:** útil.
- **Música que segue o músico (Smart Tempo / Tempo Follower):** a pessoa toca sem clique, e o projeto aprende a velocidade dela.
  **Onde existe:** Logic Pro, Ableton Live, Cubase. **Dá para fazer por código:** em parte, porque medir batidas é viável, mas ritmo livre erra com frequência. **Peso:** útil.
- **Compor vendo o vídeo (Scoring to Picture):** o vídeo roda junto da música, com o tempo da cena à vista.
  **Onde existe:** Ableton Live, Logic Pro, Dorico. **Dá para fazer por código:** em parte, porque juntar o som ao vídeo é com FFmpeg, mas ver e escrever junto pede tela. **Peso:** essencial.
- **Lista de onde entra música (Spotting Notes):** a equipe decide e escreve onde cada música começa, acaba e por quê (não confirmado).
  **Onde existe:** Prática de cinema, em livro da Packt (não confirmado). **Peso:** essencial.
- **Pontos que a música precisa acertar (Hit Points / Markers):** marcam-se os instantes importantes da cena, e os mais importantes recebem destaque.
  **Cobertura parcial no ClipForge.** No pixel art, a música já se prende a planos e falas. Falta marcar um ponto qualquer da cena e dizer quais importam mais.
  **Onde existe:** Dorico, Logic Pro (não confirmado). **Peso:** essencial.
- **Velocidade que faz tudo cair na hora (Find Tempo / Hit Points):** a pessoa marca os momentos da cena, e o programa procura a velocidade que põe batidas fortes neles.
  **Cobertura parcial no ClipForge.** No anúncio, o andamento pode ser escolhido para os cortes informados caírem na batida. No pixel art, cada trecho ajusta o andamento para caber entre dois marcos. Falta fazer isso para um vídeo qualquer.
  **Onde existe:** Dorico. **Peso:** essencial.
- **Pontos tirados dos cortes do vídeo (Movie Scene Markers):** as trocas de plano viram marcas automáticas (não confirmado).
  **Onde existe:** Logic Pro (não confirmado). **Peso:** útil.
- **Refazer o encaixe quando a montagem muda (ReConform):** compara-se o corte velho com o novo, e o som é levado para os lugares certos.
  **Cobertura parcial no ClipForge.** No pixel art, música e efeitos se refazem com os tempos novos do vídeo. A Edição não tem isso.
  **Onde existe:** Nuendo. **Peso:** essencial.
- **Escolher o tamanho exato do final (Play Count / Render Length):** o arquivo sai com duas voltas, com 90 segundos ou com a cauda do som inteira.
  **Onde existe:** FamiStudio. **Peso:** essencial.
- **Andar junto com outros programas (Ableton Link / MIDI Clock / Timecode) — só informação:** dois programas ou aparelhos ficam na mesma batida.
  **Por que só informação:** depende de tocar ao vivo em rede, e o ClipForge gera arquivos.
  **Onde existe:** Ableton Live, Cubase, Sonic Pi, Reaper. **Peso:** raro.

## Expressão ao longo da música

- **Mudança presa ao trecho (Clip Envelopes / Modulation):** o trecho leva a própria variação para onde for, e ela pode ter outro tamanho de volta.
  **Onde existe:** Ableton Live. **Peso:** útil.
- **Expressão em cada nota (MPE / Note Expression):** altura, brilho e pressão mudam dentro de uma nota, e não no instrumento todo.
  **Onde existe:** Ableton Live, Bitwig, Cubase. **Peso:** útil.
- **Escorregar de uma nota a outra (Glide / Slide / Portamento):** a altura desliza, em vez de saltar.
  **Cobertura parcial no ClipForge.** Existe no arco, nos sopros e no chip do pixel art, escrito nota por nota.
  **Onde existe:** FL Studio, Ableton Live, FamiStudio, Renoise, Bitwig. **Peso:** essencial.
- **Tremer a nota (Vibrato / Tremolo):** altura ou volume balançam devagar ou rápido.
  **Cobertura parcial no ClipForge.** O tremor de altura é uma opção da nota em alguns instrumentos do pixel art. O de volume só existe no amplificador da guitarra.
  **Onde existe:** Renoise, FamiStudio. **Peso:** útil.
- **Efeito escrito na nota (Tracker Effect Commands):** uma letra e um número ao lado da nota mandam cortar, atrasar, repetir ou tocar ao contrário.
  **Onde existe:** Renoise, FamiStudio. **Peso:** útil.
- **Respeitar o limite de um videogame antigo (Channel / Chip Limits):** o programa só deixa usar as vozes e os sons que aquele aparelho tinha.
  **Cobertura parcial no ClipForge.** O pixel art tem pulso, triângulo e ruído, mas não limita quantas vozes tocam juntas nem imita um aparelho específico.
  **Onde existe:** FamiStudio, Furnace. **Dá para fazer por código:** em parte, porque imitar ondas simples é fácil, mas copiar cada chip com fidelidade não é. **Peso:** útil.

## Tocar e gravar

- **Ouvir enquanto muda (Real-time Editing / Live Coding):** a música continua tocando, e a mudança entra sem parar.
  **Cobertura parcial no ClipForge.** O pixel art toca um efeito na hora, só no Windows. Música só se ouve depois de o arquivo inteiro ficar pronto.
  **Onde existe:** Sonic Pi, Renoise, Reaper, BeepBox. **Dá para fazer por código:** em parte, porque gerar de novo só o trecho mudado aproxima, mas não é instantâneo. **Peso:** essencial.
- **Gravar várias faixas (Multitrack Recording):** voz e instrumentos entram em faixas separadas, juntos ou um por vez.
  **Onde existe:** Reaper, Ableton Live, Logic Pro, GarageBand, BandLab. **Dá para fazer por código:** em parte, porque o FFmpeg grava microfone, mas acertar o atraso e ouvir junto dá trabalho. **Peso:** útil.
- **Gravar por cima, em camadas (Overdub / Loop Recording):** o trecho se repete, e cada volta acrescenta algo.
  **Onde existe:** Ableton Live, Reaper, Bitwig. **Dá para fazer por código:** em parte, porque exige som em tempo real. **Peso:** útil.
- **Gravar só o pedaço errado (Punch-in / Punch-out):** a gravação liga e desliga sozinha nos pontos marcados.
  **Onde existe:** Ableton Live, Reaper. **Dá para fazer por código:** em parte, porque trocar o pedaço é fácil, mas gravar junto da música pede tempo real. **Peso:** útil.
- **Montar a melhor versão com várias tentativas (Comping / Take Lanes):** as tentativas ficam empilhadas, e a pessoa escolhe a melhor parte de cada uma.
  **Onde existe:** Ableton Live, Logic Pro, Reaper, Reason, Bitwig. **Peso:** útil.
- **Salvar o que já foi tocado (Capture MIDI / Flashback / Retrospective Record):** a pessoa tocou algo bom sem gravar, e o programa recupera.
  **Onde existe:** Ableton Live, Logic Pro, FL Studio, Reaper, Waveform. **Dá para fazer por código:** em parte, porque exige um programa ouvindo o tempo todo. **Peso:** raro.
- **Afinar o canto nota por nota (Pitch Editing / Flex Pitch / NewTone):** a voz gravada aparece como notas que se arrastam para o lugar certo.
  **Onde existe:** Logic Pro, FL Studio, Reason. **Dá para fazer por código:** em parte, porque achar a altura de uma voz só é viável, mas mudar sem som artificial é difícil. **Peso:** útil.
- **Ligar edições de várias faixas (Linked Tracks / Edit Groups):** cortar uma gravação corta igual todas as que foram feitas juntas.
  **Onde existe:** Ableton Live, Reaper. **Peso:** útil.

## Do som para as notas

- **Assobiar ou cantar e receber as notas (Audio to MIDI, Melody):** a melodia feita com a boca vira notas que qualquer instrumento toca.
  **Onde existe:** Ableton Live, FL Studio, Basic Pitch. **Dá para fazer por código:** em parte. O Basic Pitch é aberto e roda no computador, mas precisa de download autorizado, e a página dele cita Python 3.7 a 3.11. **Peso:** essencial.
- **Tirar os acordes de uma gravação (Audio to MIDI, Harmony):** várias notas ao mesmo tempo são separadas e escritas.
  **Onde existe:** Ableton Live, Fender Studio Pro, Basic Pitch. **Dá para fazer por código:** em parte, porque sobram e faltam notas, principalmente com vários instrumentos juntos. **Peso:** útil.
- **Tirar o ritmo de uma gravação (Audio to MIDI, Drums):** bumbo, caixa e prato de um áudio viram notas separadas.
  **Onde existe:** Ableton Live, Fender Studio Pro. **Dá para fazer por código:** em parte, porque achar ataques é simples, mas dizer qual tambor é cada um erra. **Peso:** útil.
- **Cortar um som em pedaços tocáveis (Slicing):** o áudio é fatiado nas batidas, e cada fatia vira uma nota.
  **Onde existe:** Ableton Live, Bitwig, Reason, Strudel, LMMS. **Peso:** útil.
- **Áudio que acompanha a velocidade da música (Warp / Flex Time):** o som estica ou encolhe em pontos marcados, sem mudar a altura.
  **Onde existe:** Ableton Live, Logic Pro, Reaper, Reason. **Dá para fazer por código:** em parte, porque o FFmpeg estica por inteiro; com vários pontos a qualidade cai. **Peso:** essencial.
- **Escolher como o som é esticado (Warp Modes):** um modo cuida de bateria, outro de voz, outro de fundos longos.
  **Onde existe:** Ableton Live, Reaper. **Dá para fazer por código:** em parte, porque cada tipo pede um método; o de fundos longos é o mais viável. **Peso:** útil.
- **Trocar a nota pelo som pronto (Bounce / Freeze):** o instrumento vira áudio, para o computador respirar ou para mexer nele como som.
  **Cobertura parcial no ClipForge.** As faixas do pixel art já saem em arquivos. Falta trazê-las de volta como material da música.
  **Onde existe:** Ableton Live, Logic Pro, FL Studio. **Peso:** essencial.
- **Fazer a banda para uma voz (Complete / Vocal2BGM):** uma linha cantada ou tocada recebe acompanhamento.
  **Onde existe:** ACE-Step 1.5, só no modelo «base». **Dá para fazer por código:** em parte, notas da voz e acordes por regra. **Peso:** útil.

## Letra e canto

- **Letra presa às notas (Lyrics on Notes):** cada sílaba fica embaixo da nota em que é cantada e anda junto com ela.
  **Onde existe:** MuseScore, Fender Studio Pro, Cubase. **Peso:** útil.
- **Letra que acende na hora (Lyric Display / Karaoke):** a linha ou palavra em curso fica destacada durante a música.
  **Onde existe:** Fender Studio Pro. **Peso:** útil.
- **Cantor virtual (Singing Voice Synthesis):** a pessoa escreve notas e letra, e uma voz de computador canta.
  **Onde existe:** Cubase, OpenUtau, DiffSinger. **Dá para fazer por código:** em parte, porque exige um modelo de voz; idioma, licença e autorização da voz precisam ser conferidos. **Peso:** útil.
- **Ajustar a voz cantada (Vibrato, Breath and Pitch Curves):** a pessoa muda tremor, energia, sopro e deslize da voz sintética.
  **Onde existe:** OpenUtau, DiffSinger. **Dá para fazer por código:** em parte, porque depende do que o modelo de voz aceita. **Peso:** raro.

## Partitura e troca de arquivos

- **Ver e escrever em partitura (Notation):** as notas aparecem no papel de música, com sinais de volume, ligação e respiração.
  **Onde existe:** MuseScore, Dorico, Reaper, Cubase. **Dá para fazer por código:** em parte, porque dá para escrever MusicXML com music21; o desenho bonito sai em outro programa. **Peso:** útil.
- **Folha de cada músico (Parts):** da partitura completa sai uma folha para cada instrumento.
  **Onde existe:** MuseScore, Dorico. **Dá para fazer por código:** em parte, porque separar é simples, e o MuseScore exporta por linha de comando. **Peso:** raro.
- **Números para violão e baixo (Tablature):** a música mostra corda e casa, sem exigir leitura de partitura.
  **Onde existe:** MuseScore. **Dá para fazer por código:** em parte, porque escolher a melhor posição da mão exige regras. **Peso:** raro.
- **Partitura em vídeo (Score Video Export):** sai um vídeo com a partitura andando junto do som.
  **Onde existe:** MuseScore. **Dá para fazer por código:** em parte, porque usa o MuseScore ou uma animação própria com os tempos das notas. **Peso:** raro.
- **Revisor de partitura (Proofreading):** aponta sinais repetidos, fora do lugar ou faltando.
  **Onde existe:** Dorico. **Dá para fazer por código:** em parte, porque só regras simples são viáveis. **Peso:** raro.
- **Trocar notas com outros programas (Standard MIDI File):** um arquivo leva notas, tempo e instrumentos, mas não leva o som.
  **Onde existe:** Ableton Live, FL Studio, LMMS, MuseScore, FamiStudio, music21. **Peso:** essencial.
- **Trocar partituras (MusicXML):** leva a partitura de um programa a outro, com mais detalhe que o MIDI.
  **Onde existe:** MuseScore, Dorico, Cubase, Logic Pro, Reaper, music21. **Peso:** útil.
- **Levar o projeto inteiro a outro programa (DAWproject):** vão faixas, notas, áudio, automação e volumes, em formato aberto.
  **Onde existe:** Bitwig, Fender Studio Pro, Cubase. **Dá para fazer por código:** em parte, porque o formato é aberto, mas efeitos próprios precisam ir como áudio. **Peso:** útil.
- **Arquivo para tocar em videogame antigo (NSF / VGM / ROM) — só informação:** a música sai no formato que o aparelho ou emulador entende.
  **Por que só informação:** exige o programa de cada aparelho; FamiStudio e Furnace já fazem.
  **Onde existe:** FamiStudio, Furnace. **Peso:** raro.
- **A música inteira em um link ou texto (URL / Text Project):** o projeto cabe em texto, que se copia, compara e guarda.
  **Cobertura parcial no ClipForge.** A partitura do pixel art e o clima do anúncio já são texto. Falta um formato só, que sirva aos dois e a uma tela.
  **Onde existe:** BeepBox, FamiStudio, Strudel. **Peso:** essencial.
- **Ver a música tocar (Pianoroll / Scope / Highlight):** notas, ondas e o texto que está soando aparecem em movimento.
  **Onde existe:** Strudel, FamiStudio, Furnace. **Peso:** útil.
- **Projeto guardado na internet e passado adiante (Cloud Sync / Sharing):** a música abre em vários aparelhos e pode ser compartilhada com outra pessoa.
  **Onde existe:** BandLab, GarageBand. **Dá para fazer por código:** em parte, porque arquivos de texto facilitam a troca; edição ao mesmo tempo pede servidor. **Peso:** raro.

## Criar timbre

- **Som por corte de filtro (Síntese subtrativa):** parte de uma onda rica, como serra ou quadrada, e tira o que sobra com um filtro até achar o timbre.
  **Cobertura parcial no ClipForge.** O anúncio usa cinco ondas com corte de agudos, em valores de cada clima. O pixel art não tem.
  **Onde existe:** Surge XT, Vital, Phase Plant, Ableton Analog e Drift. **Peso:** essencial.
- **Som por ondas que mexem em outras ondas (Síntese FM):** uma onda faz outra tremer tão rápido que nasce um timbre novo, metálico, de sino ou de piano elétrico.
  **Onde existe:** Dexed (modelo do DX7), Surge XT (FM2 e FM3), Ableton Operator, Phase Plant, Decent Sampler. **Peso:** essencial.
- **Tabela de ondas que se transforma (Síntese wavetable):** o som passeia por uma fila de formatos de onda, e o timbre muda enquanto a nota dura.
  **Onde existe:** Vital, Serum 2, Surge XT, Phase Plant, Ableton Wavetable. **Peso:** essencial.
- **Criar a própria tabela de ondas (Wavetable editor):** desenha ondas, ou transforma uma gravação ou até um texto em tabela de ondas.
  **Onde existe:** Vital, Phase Plant, Surge XT (carrega áudio como tabela). **Peso:** útil.
- **Torcer a onda enquanto toca (Warp, sync e largura de pulso):** dobra, espreme ou reinicia a onda para achar timbres agressivos ou nasais.
  **Cobertura parcial no ClipForge.** Só a largura do pulso, no chip do pixel art.
  **Onde existe:** Vital, Serum 2, Phase Plant. **Peso:** útil.
- **Som feito de grãos (Síntese granular):** corta uma gravação em pedacinhos minúsculos e os espalha, formando nuvens e texturas.
  **Onde existe:** Phase Plant, Serum 2, GameSynth (Particles), Ableton Grain Delay, Surge XT (Nimbus). **Peso:** essencial.
- **Soma de tons puros (Síntese aditiva):** escolhe a força de cada harmônico, um por um, para montar o timbre.
  **Cobertura parcial no ClipForge.** Arco e sopros do pixel art nascem de harmônicos somados, sem controle para a pessoa.
  **Onde existe:** Ableton Operator (16 a 64 parciais), Decent Sampler (barras de órgão). **Peso:** útil.
- **Refazer o som pelo espectro (Síntese espectral, ressíntese):** desmonta uma gravação em frequências e a remonta mais longa, mais aguda ou congelada.
  **Onde existe:** Serum 2, Ableton Spectral Time e Spectral Resonator. **Dá para fazer por código:** em parte, dá para fazer com análise em janelas; ataques podem borrar. **Peso:** útil.
- **Instrumento simulado pela física (Modelagem física):** calcula corda, tubo, placa ou pele vibrando, sem usar gravação.
  **Cobertura parcial no ClipForge.** O pixel art calcula cordas, arco, flauta, clarinete, vibrafone, metais com surdina e percussão. Só tocam pela partitura.
  **Onde existe:** Pianoteq, Chromaphone 3, Ableton Collision, Tension e Electric, Surge XT (String). **Peso:** essencial.
- **Excitar um objeto e ouvir a ressonância (Exciter e resonator):** escolhe o que bate, como baqueta ou ruído, e o que vibra, como viga, corda, prato ou tubo.
  **Cobertura parcial no ClipForge.** A conta existe dentro dos efeitos prontos do pixel art. Falta escolher o que bate e o que vibra.
  **Onde existe:** Ableton Collision e Corpus, Chromaphone 3, Surge XT (Resonator). **Peso:** essencial.
- **Ruído com cor (Noise generator):** gera chiado branco, rosa, marrom ou afinado, base de vento, mar, chuva e pratos.
  **Cobertura parcial no ClipForge.** Existe por dentro dos efeitos, sem opção para a pessoa.
  **Onde existe:** Audacity, Phase Plant, Surge XT, Ableton Analog. **Peso:** essencial.
- **Tom, varredura e sinal de telefone (Tone, chirp, DTMF):** gera um tom puro, um tom que sobe ou desce e os bipes de discagem.
  **Onde existe:** Audacity. **Peso:** útil.
- **Misturar fontes no mesmo instrumento (Layering):** junta vários geradores ou instrumentos na mesma nota, cada um com seu volume.
  **Cobertura parcial no ClipForge.** A partitura toca vários instrumentos juntos, mas não guarda a combinação como um instrumento.
  **Onde existe:** Phase Plant, Ableton Racks, Chromaphone 3, Surge XT (Dual). **Peso:** essencial.
- **Dividir o teclado (Key split):** os graves tocam um instrumento e os agudos, outro.
  **Onde existe:** Surge XT, Ableton Racks, Chromaphone 3. **Peso:** raro.
- **Um som multiplicando outro (Ring modulation):** multiplica dois sons e cria tons estranhos, metálicos ou robóticos.
  **Onde existe:** Surge XT, Phase Plant, Serum 2, Ableton Shifter. **Peso:** útil.
- **Criar um timbre parecido com uma gravação (Genopatch):** a pessoa dá um som, e o programa procura ajustes de sintetizador que soem parecido.
  **Onde existe:** Synplant 2. **Dá para fazer por código:** em parte, dá para buscar ajustes por tentativa e comparação de espectro; o acerto varia. **Peso:** útil.
- **Montar o próprio gerador ligando blocos (Modular patching):** liga blocos de som, controle e efeito num diagrama e cria um sintetizador novo.
  **Onde existe:** GameSynth (mais de 130 módulos), Phase Plant. **Dá para fazer por código:** em parte, por arquivo de texto com os blocos; tela de ligar fios é outro trabalho. **Peso:** útil.
- **Leve desafino e calor analógico (Drift, character):** cada nota sai um pouco diferente, como em aparelhos antigos.
  **Cobertura parcial no ClipForge.** O grupo de cordas do pixel art já toca um pouco fora um do outro. Falta para os outros sons.
  **Onde existe:** Surge XT. **Peso:** útil.
- **Bumbo sintetizado (Kick synth):** controla a queda da altura, o corpo grave e o clique do começo.
  **Cobertura parcial no ClipForge.** Existe no anúncio, com valores de cada clima.
  **Onde existe:** DrumSynth Live, Ableton DS Kick, Microtonic. **Peso:** essencial.
- **Caixa, chimbal, palma e pratos (Drum synth):** mistura tom e ruído com quedas próprias para cada peça.
  **Cobertura parcial no ClipForge.** No anúncio, palma, caixa e chimbal eletrônicos. No pixel art, percussão acústica. Os padrões do anúncio são fixos.
  **Onde existe:** Ableton DS, DrumSynth Live, Microtonic, Audacity (Risset Drum). **Peso:** essencial.
- **Um som por tecla, com ajuste próprio (Drum rack):** cada peça tem volume, lado, efeito e envio separados.
  **Onde existe:** Ableton Drum Rack, DrumSynth Live, Leap. **Peso:** essencial.
- **Processador de bateria (Drum buss):** junta compressão, ataque, sujeira e reforço de grave num só controle.
  **Onde existe:** Ableton Drum Buss. **Peso:** útil.

## Dar movimento ao timbre

- **Começo, meio e fim da nota (Envelope ADSR):** define quão rápido o som entra, quanto cai, onde se sustenta e quanto demora para sumir.
  **Cobertura parcial no ClipForge.** Entrada e saída da nota existem em cada som do programa, com valores fixos ou no arquivo de clima do anúncio.
  **Onde existe:** Surge XT, Phase Plant, Ableton Drift, SFZ. **Peso:** essencial.
- **Curva desenhada ponto a ponto (MSEG):** desenha uma curva livre, com quantos pontos quiser, para volume, altura ou filtro.
  **Cobertura parcial no ClipForge.** Existe por dentro do pixel art, só para quem escreve código.
  **Onde existe:** Surge XT, Phase Plant (Curve), Vital (LFO desenhado), Ableton Shaper. **Peso:** essencial.
- **Movimento que se repete (LFO):** uma onda lenta balança altura, volume, filtro ou lado, sozinha.
  **Onde existe:** Surge XT, Vital, Phase Plant, Ableton, LabChirp. **Peso:** essencial.
- **Som que anda de um lado para o outro (Auto-pan):** o som passeia entre esquerda e direita num ritmo escolhido.
  **Cobertura parcial no ClipForge.** A lista de efeitos leva um fundo de um lado ao outro uma vez. Falta repetir o movimento.
  **Onde existe:** Ableton Auto Pan-Tremolo. **Peso:** útil.
- **Passos de controle (Step sequencer de modulação):** em vez de curva, uma fila de degraus muda o filtro ou a altura a cada tempo.
  **Onde existe:** Surge XT (16 passos), Saturn 2 (XLFO). **Peso:** útil.
- **Acaso controlado (Random, sample and hold):** valores sorteados, dentro de um limite, mexem no som para ele não soar igual.
  **Onde existe:** Vital (ruído Perlin), Phase Plant, Surge XT. **Peso:** essencial.
- **Ligar qualquer controle a qualquer parâmetro (Matriz de modulação):** escolhe a origem, o destino e a força, por exemplo «força do toque abre o filtro».
  **Onde existe:** Surge XT, Vital, Phase Plant, Ableton Wavetable, Saturn 2. **Peso:** essencial.
- **Um botão que mexe em vários (Macros):** um controle com nome, como «tensão», move vários ajustes ao mesmo tempo.
  **Onde existe:** Surge XT (8), Phase Plant (8), Ableton Racks (até 16), Chromaphone 3, liftFX. **Peso:** essencial.
- **Guardar e trocar estados do som (Snapshots, macro variations):** salva combinações de ajustes e pula de uma para outra.
  **Onde existe:** Ableton Racks, Decent Sampler. **Peso:** útil.
- **Passar de um timbre a outro (Morphing):** transforma aos poucos um som em outro.
  **Onde existe:** Pianoteq (entre instrumentos), DrumSynth Live, bfxr 2 (Transfxr). **Dá para fazer por código:** em parte, misturar ajustes é fácil; misturar gravações diferentes exige análise de espectro. **Peso:** útil.
- **O volume de um som mexendo em outro (Envelope follower):** mede a força de um áudio e usa isso para mover filtro, efeito ou volume de outro.
  **Onde existe:** Ableton Envelope Follower, Phase Plant (Audio Follower), Saturn 2. **Peso:** útil.
- **Filtro que se move (Auto filter, wah):** o corte de grave ou agudo anda com o tempo, com o toque ou com um pedal.
  **Cobertura parcial no ClipForge.** A subida antes da virada do anúncio abre o filtro sozinha. O trompete e o trombone do pixel art têm wah. Falta em qualquer som.
  **Onde existe:** Ableton Auto Filter, Audacity (Wahwah), Surge XT, Pianoteq. **Peso:** essencial.
- **Filtros de caráter (Comb, formante, notch, passa-tudo):** filtros que dão sabor de tubo, vogal ou metal, e não só cortam.
  **Onde existe:** Surge XT, Ableton Meld, Phase Plant. **Peso:** útil.
- **Várias cópias desafinadas (Unison):** toca a mesma nota em várias cópias levemente diferentes e o som fica largo e cheio.
  **Cobertura parcial no ClipForge.** A trilha do anúncio e o grupo de cordas do pixel art já somam cópias desafinadas, em número fixo.
  **Onde existe:** Vital, Phase Plant, Surge XT, Ableton Wavetable e Tension. **Peso:** essencial.
- **Uma voz só ou várias (Mono, poly, prioridade):** decide se notas novas cortam as anteriores e quantas soam juntas.
  **Onde existe:** Surge XT, DrumSynth Live, SFZ. **Peso:** útil.
- **Ver o som enquanto mexe (Osciloscópio, curva do filtro):** mostra a onda, o filtro e o movimento em tempo real.
  **Onde existe:** Vital, Surge XT, Decent Sampler. **Dá para fazer por código:** em parte, gráfico parado é fácil; ao vivo pede tela própria. **Peso:** raro.

## Instrumentos feitos de gravações

- **Tocar uma gravação como nota (Sampler):** coloca uma gravação no teclado, e ela sobe ou desce de altura conforme a nota.
  **Onde existe:** Kontakt, Decent Sampler, Ableton Sampler e Simpler, Phase Plant. **Peso:** essencial.
- **Mapa de gravações no teclado (Zones, key mapping):** diz qual gravação toca em cada nota e em que nota ela foi gravada.
  **Onde existe:** Kontakt, Decent Sampler, Ableton Sampler, SFZ. **Peso:** essencial.
- **Ler bibliotecas livres (SFZ, SoundFont, DLS):** abre instrumentos prontos em formatos abertos e toca com eles.
  **Onde existe:** sforzando, FluidSynth, Decent Sampler (formato próprio). **Dá para fazer por código:** em parte, FluidSynth resolve SoundFont como programa separado; SFZ simples pode ser lido em Python. **Peso:** essencial.
- **Biblioteca de orquestra livre de direitos (Sample library CC0):** gravações reais de instrumentos que podem ser usadas sem pagar nem citar.
  **Onde existe:** VSCO 2 Community Edition. **Peso:** essencial.
- **Montar instrumento a partir de arquivos (Auto-map, detectar nota):** joga uma pasta de gravações, e o programa descobre nota, força e ordem de cada uma.
  **Onde existe:** Decent Sampler, Kontakt (pelo nome do arquivo). **Peso:** essencial.
- **Camadas de força (Velocity layers):** o toque fraco usa uma gravação, e o forte, outra.
  **Onde existe:** Kontakt, Decent Sampler, SFZ, Ableton Sampler. **Peso:** essencial.
- **Passagem suave entre camadas (Velocity crossfade):** mistura duas camadas vizinhas para a troca não ser percebida.
  **Onde existe:** SFZ, Kontakt, Ableton Sampler e Racks. **Peso:** útil.
- **Alternar gravações da mesma nota (Round robin):** cada repetição usa outra gravação, em ordem ou sorteada, e some o «efeito metralhadora».
  **Cobertura parcial no ClipForge.** A lista de efeitos já alterna entre vários sons quando repete. Falta o mesmo em instrumento musical e em sons soltos.
  **Onde existe:** Decent Sampler, Kontakt, SFZ. **Peso:** essencial.
- **Ligação real entre notas (Legato):** usa um som próprio para a passagem de uma nota a outra, em vez de reiniciar o ataque.
  **Cobertura parcial no ClipForge.** Arco e sopros calculados já ligam as notas sem novo ataque. Falta com gravações.
  **Onde existe:** SFZ, Decent Sampler, Surge XT. **Peso:** essencial.
- **Som ao soltar (Release trigger):** toca o abafador, o clique ou a cauda quando a nota termina.
  **Onde existe:** SFZ, Decent Sampler, Kontakt. **Peso:** útil.
- **Um som que cala outro (Choke group):** o chimbal fechado interrompe o aberto, por exemplo.
  **Cobertura parcial no ClipForge.** A lista de efeitos cala sons durante um plano. Falta um som calar outro.
  **Onde existe:** Ableton Drum Rack, Decent Sampler, SFZ, DrumSynth Live. **Peso:** útil.
- **Pedal e ressonância das outras cordas (Sustain, sympathetic resonance):** as cordas soltas vibram junto quando o pedal está apertado.
  **Onde existe:** Pianoteq, Surge XT (pedal). **Dá para fazer por código:** em parte, o pedal é simples; a ressonância convincente pede bom modelo. **Peso:** raro.
- **Misturar microfones perto e longe (Mic positions):** controla quanto se ouve do instrumento de perto, da sala e do ambiente.
  **Cobertura parcial no ClipForge.** No pixel art, a distância até o instrumento muda o som, mas fica fixa na música toda. Falta com gravações.
  **Onde existe:** Pianoteq (até 5 ou 8, conforme a edição), Decent Sampler. **Peso:** útil.
- **Estado do instrumento e ruídos mecânicos (Condition, noises):** vai de novo a gasto, com barulho de tecla, pedal e martelo.
  **Cobertura parcial no ClipForge.** O chiado do dedo na corda já existe no pixel art, automático.
  **Onde existe:** Pianoteq, Ableton Electric. **Dá para fazer por código:** em parte, desafinar e somar ruído é fácil; realismo depende do modelo. **Peso:** útil.
- **Sustentar a nota com laço (Sample loop com crossfade):** repete um pedaço da gravação sem emenda para a nota durar quanto precisar.
  **Onde existe:** Decent Sampler, Kontakt, Ableton Sampler, SFZ. **Peso:** essencial.
- **Gravar um teclado inteiro sozinho (Auto sampler):** toca e grava cada nota de um aparelho, apara, acha o laço e monta o instrumento.
  **Onde existe:** Decent Sampler. **Dá para fazer por código:** em parte, a preparação dá; gravar exige aparelho ligado. **Peso:** raro.
- **Tocar ao contrário (Reverse):** inverte a gravação para criar sucção, tensão ou estranheza.
  **Onde existe:** Audacity, Ableton Looper, Gross Beat. **Peso:** essencial.
- **Esticar ao extremo (Paulstretch):** transforma segundos em minutos sem mudar a altura e cria um fundo parado e etéreo.
  **Onde existe:** Audacity. **Peso:** útil.

## Criar efeitos sonoros

- **Gerador por categoria (moeda, tiro, pulo, explosão, dano):** clica no tipo e recebe um efeito novo e pronto a cada clique.
  **Cobertura parcial no ClipForge.** O anúncio cria oito tipos de som, como clique, sopro e impacto. Falta o botão que sorteia um novo a cada vez e os tipos de jogo, como moeda, tiro e dano.
  **Onde existe:** jsfxr, bfxr, ChipTone, LabChirp. **Peso:** essencial.
- **Descrever e receber um efeito (Text-to-SFX):** escreve-se «porta de ferro batendo num túnel», e sai o som.
  **Onde existe:** Locais: Stable Audio 3 Small SFX, Stable Audio Open, AudioGen; internet: ElevenLabs. **Dá para fazer por código:** em parte, só com pesos autorizados. **Peso:** útil.
- **Mudar um pouco (Mutate):** parte de um som de que se gostou e cria um parente próximo.
  **Onde existe:** jsfxr, bfxr, LabChirp, Microtonic. **Peso:** essencial.
- **Travar o que está bom (Lock):** protege ajustes escolhidos enquanto o resto é sorteado.
  **Onde existe:** bfxr, liftFX, Ableton Racks. **Peso:** útil.
- **Fábrica de variações (Batch Variations):** um modelo de som gera dezenas de versões parecidas em arquivos separados.
  **Cobertura parcial no ClipForge.** O pixel art tem 83 variações, todas escritas à mão. No teste, mudar o sorteio do passo quase não mudou o som. Falta pedir «vinte parecidos».
  **Onde existe:** GameSynth (não confirmado). **Peso:** essencial.
- **Receita do som em texto (Preset serializado):** o som vira um texto curto que pode ser copiado, guardado e refeito.
  **Cobertura parcial no ClipForge.** Cada efeito é uma função em Python. Falta uma receita curta, que se copie e se ajuste sem mexer em código.
  **Onde existe:** jsfxr (JSON, link), bfxr. **Peso:** essencial.
- **Modelo com versões (Preset):** várias versões herdam a mesma receita e mudam só alguns valores.
  **Cobertura parcial no ClipForge.** Os sons do pixel art têm variantes que usam a mesma função. Falta criar uma versão nova sem escrever código.
  **Onde existe:** Unreal MetaSounds. **Peso:** útil.
- **Um som montado de partes (Event Instrument / Layered Event):** começo, corpo e fim vêm de listas separadas e se combinam na hora.
  **Cobertura parcial no ClipForge.** Dá para somar sons no mesmo instante da lista ou montar um em código. Falta guardar a combinação e trocar cada parte.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Batida entre materiais (Impact / Contact):** escolhe objeto, material e força e recebe pancada, raspão ou queda.
  **Cobertura parcial no ClipForge.** Há coco, frasco, papel, tecla e peça que encaixa, todos prontos. Falta escolher objeto, material e força.
  **Onde existe:** GameSynth, Nemisindo (Impact, Metal Impact). **Peso:** essencial.
- **Passagem de ar (Whoosh):** gera o vento de espada, objeto ou letreiro que cruza a tela.
  **Cobertura parcial no ClipForge.** O anúncio tem um sopro pronto, e o pixel art tem a peça por dentro. Falta seguir a velocidade do que cruza a tela.
  **Onde existe:** GameSynth, Nemisindo. **Peso:** essencial.
- **Desenhar o som com a mão (Sketch pad):** risca na tela, e a velocidade e o caminho do traço viram o movimento do som.
  **Onde existe:** GameSynth, Reformer Pro (Dynamic Input). **Dá para fazer por código:** em parte, a curva dá para receber; desenhar pede tela. **Peso:** útil.
- **Som guiado pela animação ou pelo vídeo (Foley sincronizado):** toca o vídeo junto ou lê a curva da animação, e o som segue o movimento.
  **Cobertura parcial no ClipForge.** Os sons seguem planos e falas. Não seguem a curva do movimento.
  **Onde existe:** GameSynth. **Peso:** essencial.
- **Passos (Footsteps):** escolhe piso, calçado, ritmo e firmeza, e cada pisada sai diferente.
  **Cobertura parcial no ClipForge.** O pixel art tem três passos feitos para cenas. Falta escolher piso, calçado e ritmo.
  **Onde existe:** GameSynth, Nemisindo, bfxr (Footsteppr). **Peso:** essencial.
- **Foley tocado por voz ou microfone (Input replacement):** a pessoa faz «tch, tch» no microfone, e saem folhas, couro ou armadura no mesmo ritmo.
  **Onde existe:** Reformer Pro. **Dá para fazer por código:** em parte, trocar cada ataque por um trecho parecido é possível com o áudio já gravado. **Peso:** útil.
- **Clima e natureza (Chuva, vento, trovão, mar, fogo):** escolhe força e superfície, e o som não se repete.
  **Cobertura parcial no ClipForge.** O pixel art tem chuva, trovão, mar e outros prontos. Falta controlar a força e fazer o tempo piorar aos poucos.
  **Onde existe:** GameSynth (Weather), Nemisindo. **Peso:** essencial.
- **Fundo contínuo de lugar (Ambience, drone):** gera sala, cidade, caverna ou zumbido que dura o tempo que precisar.
  **Cobertura parcial no ClipForge.** O pixel art tem oito fundos que repetem sem estalo, de 4 a 13,5 segundos. Falta um fundo longo, que não volte sempre igual.
  **Onde existe:** Reformer Pro (Continuous Mode), Nemisindo (Night Scene, Fan), GameSynth. **Peso:** essencial.
- **Copiar o fundo de outra gravação (Ambience match):** aprende o ruído do lugar e o põe nos buracos deixados pelos cortes.
  **Onde existe:** iZotope RX (não confirmado em página aberta). **Peso:** essencial.
- **Motor e máquina (Engine):** gera carro, moto, helicóptero ou ventilador que muda com rotação e carga.
  **Onde existe:** GameSynth (vendido à parte), Nemisindo. **Dá para fazer por código:** em parte, máquina simples sim; carro realista é difícil. **Peso:** útil.
- **Sons de tela (UI sounds):** cliques, avisos, sucesso e erro que parecem da mesma família.
  **Cobertura parcial no ClipForge.** Há clique, tique, sino, falha, botão e «certo», espalhados entre anúncio e pixel art. Falta uma família que combine.
  **Onde existe:** jsfxr (Click, Blip), GameSynth (Retro), Nemisindo (Beep, Alert). **Peso:** essencial.
- **Subida, queda e estouro de tensão (Riser, downlifter, bass drop):** cresce até um instante marcado, em compassos ou segundos.
  **Cobertura parcial no ClipForge.** A trilha do anúncio cria subida e impacto dentro da faixa. O impacto também sai solto; a subida, não.
  **Onde existe:** liftFX, Audacity (Chirp). **Peso:** essencial.
- **Som antigo de videogame (Chiptune, bit e taxa baixos):** usa pulso, triângulo e ruído e reduz a qualidade de propósito.
  **Cobertura parcial no ClipForge.** As vozes de chip tocam só na partitura do pixel art. Falta usá-las para criar efeitos.
  **Onde existe:** jsfxr, bfxr, ChipTone, GameSynth (Retro). **Peso:** essencial.
- **Repetir, picotar e acelerar o efeito (Retrigger, arpejo):** o som se repete dentro dele mesmo ou salta entre alturas.
  **Cobertura parcial no ClipForge.** A lista de efeitos repete e acelera, e o chip troca notas depressa. Falta dentro de um efeito qualquer.
  **Onde existe:** jsfxr, GameSynth (Retro), DrumSynth Live. **Peso:** útil.
- **Passagem com aproximação e afastamento (Doppler):** o carro chega agudo, passa e sai grave, com o pico no instante escolhido.
  **Onde existe:** Sound Particles Doppler, Surge XT (Rotary, caso simples). **Peso:** útil.
- **Ar e distância (Air absorption):** quanto mais longe, menos agudo e menos força.
  **Cobertura parcial no ClipForge.** O pixel art abafa a voz pela distância, em metros. Os efeitos só têm lugares prontos.
  **Onde existe:** Sound Particles Air. **Peso:** útil.
- **Efeito sonoro feito como música curta (SFX from Song):** um trecho muito curto, escrito com notas, sai como efeito do jogo.
  **Onde existe:** FamiStudio. **Peso:** essencial.
- **Vários acontecimentos num pedido (Sound Sequence):** os sons são descritos em ordem e saem numa gravação só.
  **Onde existe:** Internet: ElevenLabs. **Peso:** raro.

## Sons que não cansam

- **Não repetir o último (Avoid Repeating Last / Shuffle):** o sorteio não escolhe o que acabou de tocar, ou só repete depois de usar todos.
  **Onde existe:** Godot, Unity, FMOD Studio. **Peso:** essencial.
- **Tocar em ordem (Sequence Container):** as versões saem uma depois da outra; no FMOD a ordem pode valer para o jogo todo.
  **Cobertura parcial no ClipForge.** A lista de efeitos já passa de um som ao outro em ordem, dentro de um plano.
  **Onde existe:** Godot, Unity, FMOD Studio. **Peso:** essencial.
- **Peso no sorteio (Weight / Play Percentage):** algumas versões saem mais que outras.
  **Onde existe:** Godot, FMOD Studio. **Peso:** útil.
- **Pequena mudança de tom e volume (Pitch / Volume Randomization):** cada repetição sai um pouco mais aguda, grave, forte ou fraca.
  **Onde existe:** Godot, Unity, FMOD Studio. **Peso:** essencial.
- **Intervalo sorteado (Delay / Offset Randomization):** a pausa entre um som e outro varia entre um mínimo e um máximo.
  **Onde existe:** Unity, FMOD Studio. **Peso:** essencial.
- **Repetição em passo fixo (Pulse Trigger):** o som dispara em ritmo constante, sem esperar o anterior acabar.
  **Cobertura parcial no ClipForge.** A lista de efeitos já repete em passo fixo, dentro de um plano.
  **Onde existe:** Unity. **Peso:** útil.
- **Chance de tocar (Trigger Probability):** o som às vezes não toca, de propósito.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Número de repetições fixo ou sorteado (Play Count / Loop Count):** diz-se quantas vezes o som ou a lista repete.
  **Onde existe:** Unity, FMOD Studio. **Peso:** útil.
- **Espalhar sons no tempo e no espaço (Scatterer):** o programa solta sons de uma lista em momentos, volumes e lugares sorteados.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Ambiente que se monta sozinho (Soundscape):** regras escolhem os sons do lugar enquanto o jogador anda.
  **Onde existe:** Unreal. **Peso:** útil.
- **Som calculado na hora, sem gravação (Procedural Audio):** vento, chuva ou motor nascem de contas, com controles para mudar o caráter.
  **Cobertura parcial no ClipForge.** Vários efeitos do pixel art já nascem de contas. Falta o controle que a pessoa mexe, como a força da chuva.
  **Onde existe:** Unreal MetaSounds, FMOD Studio com módulos da Le Sound. **Peso:** útil.

## Música que muda com o jogo

- **Camadas que entram e saem (Vertical Layering):** várias faixas da mesma música tocam juntas, e o jogo sobe ou desce o volume de cada uma.
  **Cobertura parcial no ClipForge.** O pixel art grava um arquivo por instrumento, todos do mesmo tamanho. No teste, a soma passou do limite em 2,7 dB. Falta agrupar em camadas e garantir a soma.
  **Onde existe:** Godot (até 32 faixas), CRI ADX. **Peso:** essencial.
- **Um número que manda na intensidade (Intensity Parameter / RTPC / AISAC):** um único valor, como o perigo de 0 a 100, decide quantas camadas soam e com que força.
  **Onde existe:** CRI ADX, FMOD Studio, Wwise (não confirmado). **Peso:** essencial.
- **Trechos trocados conforme a cena (Horizontal Re-sequencing):** a música é cortada em blocos completos, e o jogo escolhe qual vem depois.
  **Onde existe:** Godot, FMOD Studio, CRI ADX. **Peso:** essencial.
- **Música presa ao estado do jogo (State / Selector / Labeled Parameter):** cada situação tem um nome, como «furtivo» ou «combate», e a música troca quando o nome muda.
  **Onde existe:** CRI ADX, FMOD Studio, Wwise (não confirmado). **Peso:** essencial.
- **Troca na batida ou no compasso (Quantized Transition):** o pedido de mudança espera a próxima batida ou o próximo compasso, para não cortar a música no meio.
  **Onde existe:** Godot, FMOD Studio, Unreal Quartz, CRI ADX. **Peso:** essencial.
- **Portas de saída e de chegada (Transition Marker / Destination Marker):** marcas na música dizem de onde se pode sair e em que ponto se pode cair.
  **Onde existe:** FMOD Studio, Wwise com pontos de entrada e saída (não confirmado). **Peso:** essencial.
- **Trecho de passagem (Transition Timeline / Filler Clip / Transition Segment):** um pedaço curto liga uma música à outra.
  **Onde existe:** Godot, FMOD Studio, Wwise (não confirmado). **Peso:** essencial.
- **Tabela de passagens entre todas as músicas (Transition Matrix):** para cada par de trechos, uma regra diz quando sair, onde entrar e como misturar; «qualquer um» serve de regra geral.
  **Onde existe:** Godot, Wwise (não confirmado). **Peso:** essencial.
- **Jeito de misturar na troca (Fade Mode):** escolhe-se se a nova sobe, a velha desce, as duas se cruzam ou nada disso, com duração em batidas.
  **Onde existe:** Godot. **Peso:** essencial.
- **Continuar do mesmo ponto (Same Position):** a música nova começa no mesmo segundo em que a outra estava.
  **Onde existe:** Godot. **Peso:** útil.
- **Retomar de onde parou (Previous Position / Return to Hold):** depois de uma interrupção, a música anterior volta do ponto em que estava, ou o jogo lembra qual era.
  **Onde existe:** Godot. **Dá para fazer por código:** em parte, simula aqui, mas quem retoma é o jogo. **Peso:** útil.
- **Passar sozinho para o próximo (Auto-advance):** quando um trecho acaba, outro já escolhido começa.
  **Onde existe:** Godot. **Peso:** útil.
- **Segurar até o jogo liberar (Sustain Point / Key Off):** a música para num ponto e só segue quando algo acontece.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, exige um trecho que aguente repetir. **Peso:** útil.
- **Região que puxa a música (Magnet Region):** quando a condição vale, a música salta de onde estiver para essa parte.
  **Onde existe:** FMOD Studio. **Peso:** raro.
- **Introdução uma vez e depois repetição (Intro + Loop):** a abertura toca só no começo, e a volta recai num ponto mais adiante.
  **Onde existe:** Godot (ponto de retorno), FMOD Studio (região de repetição). **Peso:** essencial.
- **Repetição que acaba quando a condição muda (Conditional Loop):** o trecho repete enquanto uma regra for verdadeira e depois segue para o final.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Repetição com cauda (Pre-entry / Post-exit / Tail):** o eco do fim continua soando por cima do novo começo, e notas de antes do compasso podem entrar mais cedo.
  **Cobertura parcial no ClipForge.** Os fundos de efeito repetem sem estalo. A música, não: ela morre no fim e deixa um buraco. Um teste em cópia mostrou que o conserto é possível.
  **Onde existe:** Wwise (não confirmado); o Reaper grava a sobra depois do fim. **Peso:** essencial.
- **Toque curto por cima da música (Stinger):** uma frase de um ou dois segundos marca um acontecimento e combina com a música que toca.
  **Cobertura parcial no ClipForge.** O anúncio tem impacto e sopro soltos. Falta a frase curta no tom da música.
  **Onde existe:** Reactional Music, Wwise (não confirmado). **Peso:** essencial.
- **Efeito sonoro no ritmo da música (Quantized SFX):** o efeito espera a próxima batida, para parecer parte da trilha.
  **Cobertura parcial no ClipForge.** A lista do pixel art já repete um som no pulso da música, em vídeo. Falta esperar a próxima batida.
  **Onde existe:** Reactional Music, Unreal Quartz. **Peso:** útil.
- **Escolhas em cadeia com sorte e prioridade (Logic Points / Probability):** várias saídas ficam no mesmo ponto; vence a primeira cuja regra vale, ou uma chance sorteada.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Aviso da batida para o resto do jogo (Beat Callback):** a música avisa o jogo a cada batida ou compasso.
  **Cobertura parcial no ClipForge.** O pixel art grava num arquivo o pulso de cada trecho. Falta a lista de batidas em formato que outro programa leia.
  **Onde existe:** Unreal Quartz. **Peso:** útil.
- **Andamento e compasso guardados com a música (Tempo Marker / BPM, Beat Count, Bar Beats):** o arquivo leva quantas batidas por minuto, quantas batidas ao todo e quantas por compasso.
  **Cobertura parcial no ClipForge.** O programa sabe o andamento do que compôs e o guarda em arquivo ao lado. Falta contar batidas e compassos.
  **Onde existe:** Godot, FMOD Studio. **Peso:** essencial.
- **Música que se compõe enquanto toca (Generative / Procedural Music):** regras escolhem notas e ritmos na hora, em vez de tocar uma gravação fixa.
  **Cobertura parcial no ClipForge.** O programa cria música por regras no anúncio, antes de tocar. Música que muda ao vivo depende da engine.
  **Onde existe:** Unreal MetaSounds, Reactional Music. **Peso:** útil.
- **Silêncio com duração marcada (Silence Instrument):** uma pausa entra na lista como se fosse um som.
  **Cobertura parcial no ClipForge.** O motor contínuo do pixel art aceita silêncio marcado dentro da música. Falta entre músicas, com duração sorteada.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Mais de um relógio musical (Quartz Clocks) — só informação:** partes diferentes do jogo seguem andamentos próprios, com precisão de amostra.
  **Por que só informação:** a precisão ao vivo é da engine do jogo.
  **Onde existe:** Unreal Quartz. **Peso:** raro.

## Números do jogo que mexem no som

- **Valor contínuo, em degraus ou por nome (Continuous / Discrete / Labeled Parameter):** a pessoa cria um controle do tipo que a situação pede.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Mudança com inércia (Seek Speed):** o valor não salta: sobe e desce na velocidade escolhida, que pode ser diferente em cada sentido.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Valor que anda sozinho (Parameter Velocity):** o número cresce ou cai numa velocidade fixa até o limite.
  **Onde existe:** FMOD Studio. **Peso:** raro.
- **Medidas prontas do espaço (Built-in Parameters):** distância, direção, altura e velocidade entram sem o jogo calcular.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, a posição vem do jogo ou da cena. **Peso:** útil.
- **Curva entre o número e o som (Automation Curve):** desenha-se como um valor vira volume, tom ou efeito.
  **Onde existe:** FMOD Studio, CRI ADX. **Peso:** essencial.
- **Tom que segue o valor (Autopitch):** o som fica mais agudo ou grave conforme o número, a partir de um ponto de referência.
  **Onde existe:** FMOD Studio. **Peso:** útil.

## Som no espaço do jogo

- **Perder força com a distância (Distance Attenuation):** escolhe-se a curva e as distâncias em que o som enfraquece e some.
  **Cobertura parcial no ClipForge.** O pixel art enfraquece a voz pela distância. Falta escolher a curva e usar em qualquer som.
  **Onde existe:** Godot, FMOD Studio, Unreal. **Peso:** essencial.
- **Som que tem frente (Emission Cone):** o som fica mais fraco para quem está atrás da fonte.
  **Onde existe:** Godot. **Peso:** raro.
- **Parede no caminho (Occlusion / Obstruction):** um obstáculo tira volume e agudos.
  **Onde existe:** Unreal, Wwise (não confirmado). **Dá para fazer por código:** em parte, o filtro sim; saber da parede é do jogo. **Peso:** útil.
- **Área que muda o som (Audio Area / Reverb Zone):** ao entrar num lugar, os sons passam pelo efeito dele.
  **Cobertura parcial no ClipForge.** O pixel art tem lugares prontos para voz e efeitos, escolhidos por cena. Falta passar de um a outro.
  **Onde existe:** Godot. **Peso:** essencial.
- **Salas ligadas por portas (Rooms and Portals) — só informação:** o som do cômodo vizinho sai pela porta e contorna o canto (não confirmado).
  **Por que só informação:** precisa da planta do jogo em tempo real.
  **Onde existe:** Wwise (não confirmado). **Peso:** raro.
- **Som em outro aparelho (Port Bus) — só informação:** parte do som sai no controle, no fone pessoal ou vira vibração.
  **Por que só informação:** depende do console.
  **Onde existe:** FMOD Studio. **Peso:** raro.

## Efeitos de acabamento

- **Ordem livre e corrente salva (Effect rack, preset de cadeia):** arrasta a ordem dos efeitos, divide em caminhos paralelos e salva a corrente.
  **Onde existe:** Ableton Racks, Phase Plant, Chromaphone 3. **Peso:** essencial.
- **Eco de um lugar real (Convolution reverb):** usa a «assinatura» gravada de uma igreja, túnel ou alto-falante.
  **Cobertura parcial no ClipForge.** O programa calcula salas próprias. Falta abrir a gravação de um lugar real.
  **Onde existe:** Ableton Hybrid Reverb, Surge XT, Pianoteq, Decent Sampler, Sound Forge (Acoustic Mirror). **Peso:** essencial.
- **Eco no ritmo da música (Tempo-synced delay):** as repetições caem na colcheia ou na semínima, mesmo se o andamento mudar.
  **Cobertura parcial no ClipForge.** O arranjo do anúncio tem um eco no tempo da música, pronto por clima. Falta escolher em qualquer som.
  **Onde existe:** Ableton Delay, Decent Sampler. **Peso:** essencial.
- **Reverb que abre espaço para a voz (Ducking no reverb):** o eco abaixa enquanto a pessoa fala e aparece nas pausas.
  **Onde existe:** FabFilter Pro-R 2, Ableton Echo. **Peso:** útil.
- **Reverb congelado (Freeze):** segura a cauda do eco para sempre, como um fundo.
  **Onde existe:** FabFilter Pro-R 2, Ableton Hybrid Reverb. **Peso:** raro.
- **Reverb com brilho de oitava (Shimmer):** a cauda sobe uma oitava e soa celestial.
  **Onde existe:** Ableton Hybrid Reverb. **Peso:** raro.
- **Tempo de eco por frequência (Decay rate EQ):** o grave morre logo e o agudo continua, ou o contrário.
  **Onde existe:** FabFilter Pro-R 2. **Peso:** raro.
- **Baixar outro som pela batida ou pela voz (Sidechain):** um som controla o volume de outro, para abrir espaço ou bombear.
  **Cobertura parcial no ClipForge.** O bumbo já abaixa baixo e música no anúncio, e a música já cede à fala e a efeitos. Falta escolher quem abaixa quem.
  **Onde existe:** Ableton Compressor, FabFilter Pro-C 3, Neutron. **Peso:** essencial.
- **Compressão paralela (Dry/wet, New York):** mistura o som natural com uma cópia bem apertada.
  **Onde existe:** Ableton Drum Buss (dry/wet). **Peso:** útil.
- **Compressão para cima (Upward):** levanta o que está baixo sem mexer nos picos.
  **Onde existe:** Neutron (Density), FabFilter Pro-C 3, Ableton Multiband Dynamics. **Peso:** útil.
- **EQ que age só quando precisa (Dynamic EQ):** corta uma frequência apenas nos momentos em que ela passa do limite.
  **Onde existe:** FabFilter Pro-Q 4, Neutron (Sculptor). **Peso:** essencial.
- **Tirar o choque entre dois sons (Unmask):** acha onde a música cobre a voz e abre espaço só naquelas frequências.
  **Cobertura parcial no ClipForge.** A música do pixel art já abre espaço na região da voz, com curva pronta. Falta medir o choque e tratar música importada.
  **Onde existe:** Neutron, FabFilter Pro-Q 4 (mostra a colisão). **Peso:** essencial.
- **Copiar o equilíbrio de outra música (EQ match):** mede uma referência e aplica a mesma balança de grave e agudo.
  **Onde existe:** FabFilter Pro-Q 4. **Peso:** essencial.
- **EQ separado para centro e lados (Mid/side):** mexe na voz, que fica no centro, sem tocar no que está aberto dos lados.
  **Onde existe:** FabFilter Pro-Q 4, RX 11, Neutron, Ableton Limiter. **Peso:** útil.
- **Moldar o ataque e a cauda (Transient shaper):** deixa a batida mais seca ou mais macia sem depender do volume.
  **Onde existe:** NI Transient Master, Neutron, Ableton Drum Buss. **Peso:** essencial.
- **Cortar picos sem compressor (Clipper, soft clip):** apara a ponta da onda para ganhar volume.
  **Onde existe:** Neutron, Ableton Limiter (Soft Clip). **Peso:** útil.
- **Reduzir a qualidade de propósito (Bitcrush, downsample):** menos bits e menos amostras deixam o som áspero e antigo.
  **Onde existe:** Ableton Redux, Decent Sampler, Saturn 2. **Peso:** útil.
- **Dar brilho criando harmônicos (Exciter):** cria agudos que não existiam, em vez de só aumentar.
  **Onde existe:** Surge XT, Neutron. **Peso:** útil.
- **Reforçar o grave que o celular não toca (Bass enhancement):** cria harmônicos do grave para o ouvido completar o que falta.
  **Cobertura parcial no ClipForge.** A música do pixel art já ganha harmônicos do grave, sem controle.
  **Onde existe:** Ableton Drum Buss (Boom); FFmpeg (virtualbass). **Peso:** útil.
- **Sujeira por faixa (Multiband saturation):** esquenta o médio e deixa o grave limpo.
  **Onde existe:** FabFilter Saturn 2. **Peso:** útil.
- **Amplificador e caixa (Amp, cabinet):** simula o amplificador de guitarra e o alto-falante dele.
  **Cobertura parcial no ClipForge.** Só na guitarra surf do pixel art.
  **Onde existe:** Ableton Amp, Cabinet e Pedal, Pianoteq, Chromaphone 3. **Dá para fazer por código:** em parte, distorção e caixa simples dão; realismo depende da gravação da caixa. **Peso:** útil.
- **Fita, vinil e rádio velho (Tape, vinyl, lo-fi):** acrescenta chiado, estalo e altura instável de aparelho antigo.
  **Cobertura parcial no ClipForge.** Há som de celular e de alto-falante pequeno no pixel art. Falta chiado, disco e fita.
  **Onde existe:** Surge XT (Tape), Ableton Vinyl Distortion, Kontakt (Wow/Flutter). **Peso:** essencial.
- **Voz que fala pelo instrumento (Vocoder):** a boca de um som molda o timbre de outro.
  **Cobertura parcial no ClipForge.** O pixel art põe a voz em uma nota só, como robô. Falta seguir uma melodia ou um instrumento.
  **Onde existe:** Audacity, Ableton, Surge XT. **Peso:** útil.
- **Alto-falante giratório (Rotary):** simula a caixa de órgão que roda.
  **Onde existe:** Surge XT. **Peso:** raro.
- **Mudar frequências sem manter a harmonia (Frequency shifter):** desloca tudo por um valor fixo e soa estranho.
  **Onde existe:** Ableton Shifter, Surge XT. **Peso:** raro.
- **Dobrar uma voz (Doubler):** cria cópias com atraso e altura levemente diferentes.
  **Onde existe:** Ableton Phaser-Flanger (modo doubler). **Peso:** útil.
- **Picote, repetição e disco riscado (Stutter, gate, scratch):** repete pedaços, corta no ritmo ou arrasta o tempo.
  **Onde existe:** Ableton Beat Repeat, Gross Beat, Decent Sampler, Leap. **Peso:** útil.
- **Parada de fita ou toca-discos (Tape stop):** a música perde velocidade e altura até parar.
  **Onde existe:** Serum 2 (Rate). **Peso:** útil.

## Misturar

- **Fotos da mistura (Snapshots):** guarda-se um conjunto de volumes e efeitos e passa-se de um para outro.
  **Onde existe:** Unity, FMOD Studio. **Peso:** essencial.
- **Foto que soma ou substitui, com força (Blending / Overriding Snapshot, Intensity):** uma mudança pode se juntar à atual ou tomar o lugar dela, de 0 a 100%.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Um controle para vários grupos (VCA):** um só botão muda o volume de grupos que não passam pelo mesmo caminho.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Envio antes ou depois do volume (Pre/post fader):** decide se baixar a faixa também baixa o eco dela.
  **Onde existe:** Ableton. **Peso:** raro.
- **Mapa visual da mixagem (Visual mixer):** cada som é um ponto: para os lados muda o lado, para cima, o volume.
  **Onde existe:** Neutron. **Dá para fazer por código:** em parte, a conta é simples; a tela é outro trabalho. **Peso:** raro.
- **Ponto de partida automático (Mix assistant):** escuta as faixas e propõe volume, lado, EQ e compressão.
  **Onde existe:** Neutron, RX (Repair Assistant). **Dá para fazer por código:** em parte, regras por medição dão um começo; o gosto continua da pessoa. **Peso:** útil.
- **Limpar o que não se ouve (Conditioning por faixa):** tira grave inútil e deslocamento da onda antes de somar.
  **Onde existe:** FFmpeg (dcshift, highpass). **Peso:** útil.
- **O importante empurra o resto (HDR Audio):** sons mais fortes tiram os fracos da frente por um instante (não confirmado).
  **Onde existe:** Wwise (não confirmado). **Peso:** raro.
- **Ouvir só o que o efeito mudou (Delta):** toca a diferença entre antes e depois.
  **Onde existe:** Neutron, FabFilter Pro-L 2 (compara em volume igual). **Peso:** útil.

## Finalizar

- **Volume percebido no alvo (Loudness, LUFS):** acerta o volume que o ouvido sente e o teto de cada destino.
  **Cobertura parcial no ClipForge.** A Edição já deixa escolher o volume final. Trilha do anúncio, música do pixel art e animação têm valor fixo ou outra medida.
  **Onde existe:** Youlean, FabFilter Pro-L 2, RX 11, Audacity, Sound Forge. **Peso:** essencial.
- **Limitador com pico real (True peak limiter):** segura o topo inclusive entre as amostras, para não estourar ao converter.
  **Cobertura parcial no ClipForge.** Age sozinho nas músicas do programa e é opcional na Edição. Não protege cada faixa separada nem os efeitos soltos.
  **Onde existe:** FabFilter Pro-L 2, Ableton Limiter. **Peso:** essencial.
- **Volume ao longo do tempo (Momentary, short-term, LRA, PLR):** mostra se há trecho baixo demais, além da média.
  **Onde existe:** Youlean. **Peso:** útil.
- **Como fica em cada serviço (Streaming preview):** ouve o ajuste que Spotify, YouTube e outros farão no volume.
  **Onde existe:** RX 11. **Dá para fazer por código:** em parte, simular o ganho é simples; as regras mudam e precisam de fonte atual. **Peso:** útil.
- **Comparar com referência no mesmo volume (Reference):** alterna entre a própria música e uma referência, sem a mais alta ganhar.
  **Onde existe:** Ozone 12 (Reference, visto só em busca), Pro-L 2 (ganho igualado). **Peso:** essencial.
- **Maximizar com caráter (Maximizer):** sobe o volume final escolhendo quão limpo ou agressivo.
  **Onde existe:** Ozone 12, FabFilter Pro-L 2 (8 algoritmos). **Dá para fazer por código:** em parte, limitador simples sim; igualar os comerciais é difícil. **Peso:** útil.
- **Equilíbrio automático de tom (Stabilizer, tonal balance):** compara a música com a média de um estilo e corrige aos poucos.
  **Onde existe:** Ozone 12, Neutron (Tonal Balance Control). **Dá para fazer por código:** em parte, exige curvas de referência próprias. **Peso:** útil.
- **Controle do grave (Bass control):** acerta corpo, soco e sustentação dos graves.
  **Onde existe:** Ozone 12, Ableton Drum Buss (Boom). **Peso:** útil.
- **Refazer picos esmagados (Unlimiter):** devolve vida a música que já veio apertada demais.
  **Onde existe:** Ozone 12 Advanced, Ableton (expansão para cima). **Dá para fazer por código:** em parte, a expansão simples dá; a versão por aprendizado de máquina, não. **Peso:** raro.
- **Mexer num instrumento da música pronta (Stem EQ, rebalance):** separa voz, baixo, bateria e resto e ajusta cada um.
  **Onde existe:** Ozone 12, RX 11. **Dá para fazer por código:** em parte, depende de um separador por IA. **Peso:** útil.
- **Conferir em uma caixa só (Mono check):** ouve e mede o que some quando esquerda e direita se juntam.
  **Onde existe:** Sound Forge, Ableton Utility, SPAN. **Peso:** essencial.

## Exportar

- **Uma faixa por instrumento (Stems / Per-channel Export):** cada parte sai em um arquivo do mesmo tamanho.
  **Cobertura parcial no ClipForge.** O pixel art já grava um arquivo por instrumento. O anúncio não. Falta juntar em grupos e garantir que a soma não estoure.
  **Onde existe:** Reaper, FamiStudio, Furnace, FL Studio. **Peso:** essencial.
- **Exportar por trechos marcados (Region Render / Batch):** cada região com nome vira um arquivo, tudo de uma vez.
  **Cobertura parcial no ClipForge.** O comando grava todos os efeitos de uma vez. Falta fazer o mesmo com várias músicas, trechos e versões.
  **Onde existe:** Reaper. **Peso:** essencial.
- **Escolher que faixas vão em cada região (Render Matrix):** uma grade diz quais instrumentos saem em cada trecho.
  **Onde existe:** Reaper. **Peso:** útil.
- **Nome automático dos arquivos (Wildcards):** o nome é montado com projeto, região, número e versão.
  **Onde existe:** Reaper, Render Blocks. **Peso:** essencial.
- **Acertar volume no lote (Batch Normalize):** cada arquivo sai no nível pedido, por volume percebido ou por pico.
  **Onde existe:** Reaper. **Peso:** essencial.
- **Aparar silêncio e suavizar as pontas (Trim, Pad, Fade):** o vazio do começo e do fim some, com entrada e saída suaves.
  **Onde existe:** Reaper, Godot só corta. **Peso:** essencial.
- **Cortar um arquivo por marcas (Export by labels):** marca trechos numa gravação e salva cada um com nome.
  **Onde existe:** Audacity, Sound Forge (marcas de voz). **Peso:** essencial.
- **Conferir antes de gravar (Dry Run / Render Statistics):** o programa mede tudo sem criar arquivos.
  **Cobertura parcial no ClipForge.** O comando do pixel art mede volume, pico e estalos de arquivos prontos. Falta medir o lote antes de gravar.
  **Onde existe:** Reaper. **Peso:** útil.
- **Pontos de repetição dentro do WAV (Loop Points / smpl):** o arquivo diz onde a volta começa e acaba.
  **Onde existe:** Godot lê do WAV. **Peso:** essencial.
- **Pontos de repetição no OGG (Loop Offset / LOOPSTART):** a volta é guardada na importação ou numa etiqueta do arquivo; a etiqueta não é igual em todo motor (não confirmado).
  **Onde existe:** Godot na importação; RPG Maker por etiqueta (não confirmado). **Peso:** essencial.
- **Repetição de trás para a frente (Ping-pong / Backward Loop):** o som vai e volta, ou repete invertido.
  **Onde existe:** Godot, só em WAV. **Peso:** raro.
- **Formato certo para cada uso (Format Choice):** WAV para sons curtos e repetidos; OGG para música, fala e efeitos longos.
  **Cobertura parcial no ClipForge.** O pixel art grava WAV de 16 bits, e o anúncio, de 24. Não há saída em OGG, FLAC ou MP3 para música e efeitos.
  **Onde existe:** Godot. **Peso:** essencial.
- **Qualidade por aparelho e por arquivo (Platform Encoding):** cada plataforma tem seu tipo de compressão, com exceção para um som específico.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, OGG e Opus sim; formatos de console não. **Peso:** útil.
- **Diminuir sem ninguém notar (Force Mono / Max Rate):** passa-se para um canal ou menos detalhe quando não faz falta.
  **Onde existe:** Godot, Unity (não confirmado). **Peso:** útil.
- **Carregar inteiro ou aos poucos (Load Type / Streaming):** sons curtos ficam na memória; músicas longas são lidas do disco.
  **Onde existe:** FMOD Studio separa os dois tipos; Unity (não confirmado). **Dá para fazer por código:** em parte, só marcar na lista. **Peso:** útil.
- **Etiquetas dentro do arquivo (Embedded Metadata):** título, autor, licença e descrição viajam com o som.
  **Cobertura parcial no ClipForge.** Os dados ficam em ficha ou nota ao lado do arquivo. Nada viaja dentro dele.
  **Onde existe:** Reaper. **Peso:** essencial.
- **Marcas gravadas no arquivo (Embedded Markers / Cues):** nomes e tempos importantes viajam dentro do som.
  **Onde existe:** Reaper. **Peso:** útil.
- **Nome e categoria padronizados (UCS):** grava no arquivo o tipo de som, para qualquer programa de busca entender.
  **Cobertura parcial no ClipForge.** O acervo tem ficha própria por som. Falta o código de categoria que outros programas entendem.
  **Onde existe:** GameSynth. **Peso:** útil.
- **Música e efeitos sem fala (M&E):** uma versão completa, sem diálogo, serve para dublar (não confirmado).
  **Cobertura parcial no ClipForge.** Voz, música e mistura do anúncio já ficam separadas para troca. Falta em outros módulos.
  **Onde existe:** Exigência da Netflix (não confirmado). **Peso:** útil.
- **Levar a música direto para a Edição (Send to Timeline):** a música feita aqui entra na sequência já com nome, licença e andamento.
  **Cobertura parcial no ClipForge.** O WAV do pixel art pode ser importado na Edição à mão, escrevendo a licença de novo. Falta o caminho direto.
  **Peso:** útil.

## Pacote para a engine

- **Som chamado por nome (Event):** o jogo pede «porta/abrir», e quem faz o som muda tudo sem mexer no código.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, gerar a lista de nomes e arquivos. **Peso:** essencial.
- **Lugar vago para o jogo preencher (Programmer Instrument):** o tratamento fica pronto, e o arquivo é escolhido na hora.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Pacotes de som (Banks):** os sons são reunidos por fase, para carregar e soltar da memória juntos.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, pasta e lista sim; o formato fechado do FMOD não. **Peso:** útil.
- **Atualizar regras sem baixar os sons (Separate Asset Banks):** ajustes e gravações ficam em arquivos separados.
  **Onde existe:** FMOD Studio. **Peso:** raro.
- **Falas trocadas por idioma (Audio Tables / Localization):** a mesma chave aponta para o arquivo do idioma escolhido.
  **Onde existe:** FMOD Studio (a troca por idioma não foi confirmada). **Peso:** útil.
- **Limite de cópias ao mesmo tempo (Max Instances / Polyphony / Concurrency):** decide-se quantas vezes o mesmo som pode soar junto.
  **Onde existe:** FMOD Studio, Godot, Unreal. **Peso:** essencial.
- **Quem sai quando lota (Voice Stealing):** corta-se o mais antigo, o mais distante ou o mais fraco, ou não se aceita o novo.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Importância de cada som (Priority):** os mais importantes nunca são cortados.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Descanso entre dois disparos (Cooldown):** um tempo mínimo impede que o mesmo som dispare colado.
  **Onde existe:** FMOD Studio. **Peso:** útil.
- **Teto de memória por pacote (Memory Budget):** cada fase tem um limite, e a lista mostra o que passou.
  **Onde existe:** FMOD Studio mede por pacote; o teto como regra não foi confirmado. **Peso:** útil.
- **Medidor de gasto (Profiler: CPU, Memory, Voices):** mostra quanto o som usa de processador, memória e vozes.
  **Onde existe:** FMOD Studio. **Dá para fazer por código:** em parte, conta sons por cena; o gasto real é no jogo. **Peso:** útil.
- **Um som que comanda outros (Command Instrument):** ao tocar, ele liga, para ou muda outro som.
  **Onde existe:** FMOD Studio. **Peso:** raro.
- **Volumes separados para quem joga (Volume Categories):** a pessoa regula ou cala música, vozes, efeitos, ambiente, narração e conversa.
  **Onde existe:** Pedido no guia do Xbox; Unity e FMOD Studio dão o meio. **Dá para fazer por código:** em parte, entregar faixas separadas; o menu é do jogo. **Peso:** essencial.
- **Som que segue mudo e volta (Virtual Voice) — só informação:** o som fraco para de gastar processamento, mas o tempo dele continua.
  **Por que só informação:** é trabalho da engine.
  **Onde existe:** FMOD Studio. **Peso:** útil.

## Ouvir e testar

- **Mesa de ensaio (Sandbox / Soundcaster):** tocam-se vários sons e mexe-se nos números como se o jogo estivesse rodando.
  **Onde existe:** FMOD Studio, Wwise (não confirmado). **Peso:** essencial.
- **Ensaio de repetição longa (Looped Listening):** a emenda toca muitas vezes seguidas, para achar estalo e cansaço.
  **Onde existe:** webMUSHRA repete trechos no teste; Unity tem repetição sem fim. **Peso:** essencial.
- **Gravar a partida e ouvir de novo com outro som (Simulate Playback):** os pedidos do jogo ficam gravados, e a partida é refeita com a versão nova.
  **Onde existe:** FMOD Studio. **Peso:** essencial.
- **Ouvir na biblioteca antes de escolher (Library Preview):** a pessoa clica no som ou na música da lista e escuta ali mesmo.
  **Cobertura parcial no ClipForge.** A tela Acervo lista e procura músicas e sons, mas não toca nenhum. A Edição toca a música que foi importada nela.
  **Peso:** essencial.
- **Achar defeito sozinho (Find clipping, clicks):** marca onde o som estourou, estalou ou ficou mudo.
  **Cobertura parcial no ClipForge.** O pixel art acha estalos em arquivos. Falta marcar som estourado, silêncio e arquivo mudo num lote.
  **Onde existe:** Audacity, Sound Forge. **Peso:** essencial.
- **Medir quanto o som se repete (Repetition Metric):** conta-se quantas vezes o mesmo trecho volta por minuto e quão parecidas são as versões.
  **Onde existe:** Não confirmado em nenhum programa. **Peso:** essencial.
- **Comparar sem saber qual é qual (Blind A/B):** duas versões tocam sem nome, com troca instantânea.
  **Onde existe:** webMUSHRA. **Peso:** essencial.
- **Volume igual na comparação (Loudness-matched Comparison):** as versões são niveladas antes, porque a mais alta costuma parecer melhor (não confirmado).
  **Onde existe:** Não confirmado em nenhum programa. **Peso:** essencial.
- **Dar nota a cada qualidade (MUSHRA / Likert):** avaliam-se várias versões com notas ou perguntas, e o resultado vira tabela.
  **Onde existe:** webMUSHRA. **Peso:** útil.
- **Eliminar por rodadas (Ranking by Elimination):** sai a pior a cada vez, até sobrar a preferida.
  **Onde existe:** webMUSHRA. **Peso:** útil.
- **Guardar o gosto e o motivo (Taste Memory):** cada aprovação ou recusa fica com a razão e pesa na próxima geração.
  **Cobertura parcial no ClipForge.** O acervo guarda as palavras de quem aprovou. Falta guardar o motivo das recusas e usá-lo na próxima vez.
  **Onde existe:** Não confirmado em nenhum programa. **Peso:** essencial.
- **Ajustar com o jogo aberto (Live Update) — só informação:** a mudança feita no programa de som é ouvida na hora no jogo.
  **Por que só informação:** falta escolher a engine do jogo.
  **Onde existe:** FMOD Studio. **Peso:** útil.

## Timbres e biblioteca

- **Banco de timbres com nome (Preset browser):** abre categorias e escolhe um som pronto como ponto de partida.
  **Cobertura parcial no ClipForge.** O acervo tem 56 efeitos e duas músicas com ficha. Falta um banco de timbres para usar em músicas novas.
  **Onde existe:** Surge XT (mais de 3.500), Kontakt, Ableton, liftFX. **Peso:** essencial.
- **Busca por nome, autor e categoria (Search, tags, filters):** digita e filtra por tipo, instrumento ou clima.
  **Cobertura parcial no ClipForge.** O acervo procura por palavra, tipo e canal. Falta filtrar por duração e andamento.
  **Onde existe:** Surge XT, Ableton, Kontakt, XO. **Peso:** essencial.
- **Ouvir no andamento do projeto (Preview in sync):** testa o som já na velocidade da música atual.
  **Onde existe:** Ableton. **Dá para fazer por código:** em parte, gerar a prévia dá; troca instantânea pede tela. **Peso:** útil.
- **Sortear um ponto de partida (Random patch):** carrega ou inventa um timbre qualquer para sair do branco.
  **Onde existe:** Surge XT, Ableton Racks, jsfxr, Microtonic. **Peso:** útil.
- **Conferir se o instrumento está inteiro (Validate preset):** avisa se falta gravação ou se um caminho está errado.
  **Onde existe:** Decent Sampler. **Peso:** útil.

## Planejar e guardar direitos

- **Planilha de sons (Asset List):** uma linha por som: nome, função, gatilho, volta, prioridade, dono e estado (não confirmado).
  **Cobertura parcial no ClipForge.** O pixel art tem a lista de efeitos de cada vídeo. Falta a planilha do projeto, com o que falta, quem faz e o que foi aprovado.
  **Onde existe:** Prática de estúdio, em artigo e modelos (não confirmado). **Peso:** essencial.
- **Folha de músicas usadas (Cue Sheet):** uma tabela lista cada música, tempo de entrada e saída, duração, uso, autores, editoras e porcentagens.
  **Onde existe:** GBH e redes de TV. **Peso:** útil.
- **Número para cada entrada de música (Cue Number):** cada música tem um código por parte do filme e ordem, como 1m1 (não confirmado).
  **Onde existe:** Prática de cinema, em livro da Packt (não confirmado). **Peso:** útil.
- **Ficha de origem de cada som (Provenance Record):** cada arquivo guarda de onde veio, quem fez, licença, data, link, prova e o que foi mudado.
  **Cobertura parcial no ClipForge.** Acervo, trilha do anúncio e música da Edição guardam a origem. O WAV do pixel art sai sem ela.
  **Onde existe:** Não confirmado em nenhum programa. **Peso:** essencial.
- **Licença por plano e por data (License Tier):** o mesmo serviço dá direitos diferentes conforme o plano no dia em que o som foi feito.
  **Cobertura parcial no ClipForge.** A Edição só aceita música com licença e autorização preenchidas. Falta conferir plano, data e uso em jogo.
  **Onde existe:** AIVA, Suno, Soundraw. **Peso:** essencial.
- **Lista de créditos pronta (Attribution List):** o programa junta os autores que precisam ser citados (não confirmado).
  **Onde existe:** Exigência da licença CC BY, vista em fórum do Freesound (não confirmado). **Peso:** essencial.
- **Selo de origem no arquivo (Content Credentials / C2PA):** o som leva um registro assinado de como foi feito (não confirmado para áudio aqui).
  **Onde existe:** Padrão C2PA, com WAV, MP3 e FLAC (não confirmado). **Dá para fazer por código:** em parte, precisa de biblioteca e certificado próprios. **Peso:** útil.
- **Marca inaudível (Audio Watermark):** um sinal escondido permite reconhecer depois que o som é gerado.
  **Onde existe:** AudioSeal, da Meta. **Dá para fazer por código:** em parte, exige modelo com pesos autorizados. **Peso:** raro.
- **Declarar o uso de IA (AI Disclosure):** a lista do que foi gerado sai pronta para a loja ou a plataforma (não confirmado).
  **Onde existe:** Steam pede essa declaração (não confirmado). **Peso:** essencial.
- **Procurar semelhança com obra conhecida (Copyright Screening):** compara-se o som com gravações identificadas, para achar cópia.
  **Onde existe:** Usado na limpeza dos dados do Stable Audio Open. **Dá para fazer por código:** em parte, só contra o próprio catálogo; obra conhecida exige serviço externo. **Peso:** útil.

## Acessibilidade do som

- **Legenda de som (Sound Captions):** sons importantes aparecem escritos, como «porta range».
  **Onde existe:** Guia do Xbox; Minecraft, Gears 5. **Peso:** essencial.
- **Seta de onde vem o som (Directional Caption):** a legenda mostra o lado da fonte.
  **Onde existe:** Guia do Xbox; Minecraft, Far Cry New Dawn. **Peso:** essencial.
- **Aviso da mudança da música (Music Caption):** o texto conta o que a trilha comunica, como «a música fica tensa».
  **Onde existe:** Guia do Xbox; Gears 5. **Peso:** útil.
- **Escolher que legendas aparecem (Caption Categories):** conversa, falas de fundo e ruídos são ligados em separado.
  **Onde existe:** Guia do Xbox; The Outer Worlds. **Dá para fazer por código:** em parte, entregar separadas; o menu é do jogo. **Peso:** útil.
- **Baixar o jogo para o leitor de tela (Assistive Audio Ducking) — só informação:** quando o leitor fala, o som do jogo diminui.
  **Por que só informação:** depende do jogo e do aparelho.
  **Onde existe:** Guia do Xbox. **Peso:** útil.

## Gerar com inteligência artificial

Tudo aqui depende de baixar um modelo, com autorização, e de placa de vídeo. Pelas páginas lidas em 26/12/2026, a ficha do ACE-Step 1.5 (MIT) libera o uso comercial da música, e o HeartMuLa usa a licença Apache 2.0; os pesos de MusicGen, AudioGen, JASCO e MMAudio proíbem uso comercial. Confira de novo antes de baixar.

- **Descrever e receber música (Text-to-Music):** escreve-se estilo, clima e instrumentos, e sai uma faixa pronta.
  **Cobertura parcial no ClipForge.** A trilha por código não usa modelo e não entende descrição livre.
  **Onde existe:** Locais: ACE-Step 1.5, Stable Audio 3, HeartMuLa, MusicGen; internet: ElevenLabs. **Dá para fazer por código:** em parte, só com pesos autorizados e placa de vídeo. **Peso:** útil.
- **Canção com letra (Lyrics-to-Song):** a letra escrita sai cantada, em muitas línguas.
  **Onde existe:** Locais: ACE-Step 1.5, HeartMuLa; internet: ElevenLabs. **Dá para fazer por código:** em parte, só com modelo; voz por regras não convence. **Peso:** raro.
- **Imitar o clima de um áudio (Audio Reference):** um exemplo dá timbre e atmosfera, sem copiar a melodia.
  **Onde existe:** Local: ACE-Step 1.5; internet: ElevenLabs. **Dá para fazer por código:** em parte, medir e aproximar cor e volume; o resto exige modelo. **Peso:** útil.
- **Costurar duas músicas (Join by Repaint):** o trecho da emenda é refeito para uma passar para a outra.
  **Onde existe:** ACE-Step 1.5. **Peso:** útil.
- **Dar melodia, acordes ou bateria como guia (Melody / Chord / Drum Conditioning):** o modelo segue o que foi dado e completa o resto.
  **Onde existe:** MusicGen Melody, JASCO. **Peso:** útil.
- **Várias respostas de uma vez (Batch Generation):** saem até oito versões do mesmo pedido, com nota automática de qualidade.
  **Onde existe:** ACE-Step 1.5. **Peso:** essencial.
- **Ensinar o próprio estilo (LoRA / Finetune):** poucas músicas próprias ajustam o modelo ao som do projeto.
  **Onde existe:** Locais: ACE-Step 1.5, Stable Audio 3; internet: ElevenLabs. **Dá para fazer por código:** em parte, só com pesos, placa e músicas com direitos. **Peso:** raro.
- **Som criado a partir das imagens (Video-to-Audio / Foley):** o modelo olha o vídeo e faz passos e batidas no tempo certo.
  **Onde existe:** MMAudio. **Dá para fazer por código:** em parte, regras ligam som a ação marcada; os pesos não permitem uso comercial. **Peso:** útil.
- **Ler uma música e devolver a ficha (Audio Understanding):** o programa diz andamento, tom, compasso e descrição.
  **Cobertura parcial no ClipForge.** O programa mede andamento e virada de um arquivo. Tom e descrição, não.
  **Onde existe:** ACE-Step 1.5. **Dá para fazer por código:** em parte, andamento e tom sim; descrição só com modelo. **Peso:** útil.
- **Conferir se o som bate com o pedido (Text-Audio Alignment / CLAP):** um modelo mede quanto o áudio combina com a descrição.
  **Onde existe:** HeartCLAP. **Dá para fazer por código:** em parte, exige pesos autorizados; não mede gosto. **Peso:** útil.
- **Tocar o modelo ao vivo (Live Generation) — só informação:** a música nunca para e muda em cerca de 0,2 segundo conforme texto, som ou notas.
  **Por que só informação:** seria uma IA rodando junto com o jogo.
  **Onde existe:** Magenta RealTime 2. **Peso:** raro.
