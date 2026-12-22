# Pendências

Lista viva das pendências do ClipForge que ainda não foram resolvidas. Quando uma
pendência for resolvida, apague o item daqui no mesmo commit que a resolve; o
histórico fica no Git. Itens novos entram na seção da sua área.

## Cenário 3D

O módulo está implementado até a F5 (arquitetura e contratos em `docs/index.html`,
seção `cenario-3d`; uso na Skill `skills/clipforge-scene3d`). A F4 (cartão com câmera
em movimento) não foi feita e depende da decisão abaixo; não há F6.

### Sem depender do usuário

A solução de quase todos estes itens está pesquisada e planejada em fases no
`docs/melhorias-cenario-3d.md` (pesquisa de 19/12 em `pesquisa-pendencias-cenario-3d.md` nas
notas): itens 1 e 5 nas fases O e P; 3, 4 e 6 na M; 7 na I; 8 na J; 10 na K; 11, 14 e 16 na N;
12 na L. Os itens 2 e 17 (agendador) estão em andamento; 9 é a Fase G; 13 e 15 são trabalho
manual, sem pesquisa.

1. **Cenários a partir de roteiros.** Kits novos de sala (escritório, reunião,
   recepção, copa, depósito, sala de estar ou home office, loja, corredor) e a Skill
   `clipforge-scene3d` levando o roteiro a salas, objetos e eventos.
2. **Medições do agendador com trabalho real.** Todas as linhas da tabela já têm pico
   medido (18/12), mas os renders narrativo, de revisão e de remix da API foram medidos
   repetindo os argumentos de FFmpeg do código sobre mídia sintética, e o Whisper `medium`
   sobre 168 s de fala sintética. Conferir com um trabalho real da API (narrativo com a
   voz clonada e imagens de verdade, revisão sobre um bruto 4K, Whisper sobre um bruto
   longo), que pode subir a RAM. Além disso, `scheduler.py --measure` não segura a trava
   de medição nem espera a máquina ficar quieta (as medições usaram um envoltório para
   isso), e o aumento de VRAM que ele reporta pega ruído de outros programas (17 a 72 MiB
   sem a RX em uso).
3. **Tempos das prévias.** A previsão do EEVEE da F0 ficou baixa para salas reais
   (~55 s medidos contra 31 s previstos na primeira sessão); o N5 levou 7,5 s por
   quadro contra 6,1 s na F0, com outra sala. Rever a tabela da F0 com salas reais.
4. **Fixture do N5.** `sala-servidor.json` reenquadra a sala e não tem câmera: sai sem
   matte e sem sombra.
5. **Catálogo inicial ainda não coberto** (sob demanda, quando uma pauta pedir): os rigs
   de aproximação lenta e de órbita curta (entram no registro com
   `camera.rig_not_available` antes do construtor); os kits de bancada técnica, recepção
   ou balcão de loja e corredor ou garagem (junto do item 1); os objetos por braço
   (Shiva Labs: bancada, notebook aberto, console, ferramentas; IRISAC: balcão com
   celular, monitor com tela de atendimento; Cygana: monitor com site); e as telas dentro
   da cena recebendo como textura um MP4 do motor de animação ou do modelo de demo,
   sempre com dados fictícios.
6. **Quadros das pranchas ainda não escolhidos.** `scene3d/preview/frames.py` ainda não
   propõe o quadro de gesto (maior largura do alfa da pessoa), o da cabeça mais alta nem
   as palavras-chave e as trocas de grupo da legenda (precisam do `captions.js` do
   anúncio). Os de maior oclusão e de maior ângulo do cartão dependem da F4.

7. **Recorte RVM: atritos de uso** (teste com vídeo real em 18/12; relatório completo nas
   notas da sessão). O `matte.py` procura o modelo dentro do repositório
   (`artifacts/vertical-ad/_models/rvm/`) e não em `%USERPROFILE%\.cache\clipforge\rvm\`;
   o SHA-256 só é conferido no `--download`, nunca ao carregar; não há como pedir «o vídeo
   inteiro», e a troca de 24 para 30 fps duplica quadros sem aviso (a rede roda de novo em
   cada um); o recorte avulso não passa pelo agendador (não há tipo `matte` no
   `job-resources.json`); o `--help` não descreve as opções nem as variáveis de ambiente; a
   Skill fala em ~0,5 s por quadro e o medido foi 0,2 s; o cache dos recortes fica preso a
   cada checkout; o render não diz que existe recorte feito com outro modelo; e falta um
   comando de prévia do recorte sobre fundo e de checagem da borda de uma pasta avulsa.
   Medido no desktop: MobileNetV3 0,20 s por quadro, ResNet50 0,30 s.
8. **Gravação real na sala: ferramentas** (teste da fase 2 em 18/12, relatório nas notas
   da sessão). `scene3d.person.pilot` só aceita o boneco sintético (falta `--recording
   VIDEO`); não há comando que encaixe a camada na marca do chão (hoje é conta à mão com
   `placement.py`; proposta `scene3d.person fit`); a camada só se edita à mão no
   `edit.json`, sem revisão (proposta `author layer`); não há modo «take sem fala» para as
   palavras; cada evento de luz é um comando e uma revisão; o `build.py` quebra com take
   mudo (`loudnorm measured_I -inf`, sem dizer que o take não tem som); as pranchas não
   geram o N6 limpo; o `--matte` não troca a gravação, só o recorte; a checagem legenda ×
   cabeça dá alarme falso com barba e braço levantado (`HEAD_MAX_SHARE` é relativo ao
   quadro); a checagem de borda ignora o `feather` da camada; o `--help` do `author` não
   descreve as opções.
9. **Pessoa acompanha a luz da sala** (decidido pelo usuário em 18/12). A camada escurece
   com os eventos de luz na proporção da luz que chega ao lugar dela: num apagão em lugar
   fechado e sem nenhuma luz, ela some; num lugar pouco iluminado (tela acesa, LED, janela,
   luz de fora), ela fica escura mas visível. Medir a luz no lugar da pessoa a partir da
   própria sala (render sem a pessoa), não por um fator fixo por evento.
10. **Sombra de contato automática** (decidido em 18/12: tem de valer para qualquer gravação
   sem ajuste manual). Desenhar a sombra sob os pés a partir do recorte, quadro a quadro, e
   corrigir o começo dela nas solas; a ficha de gravação continua pedindo os pés na linha da
   marca como boa prática, não como requisito.
11. **Peças dos kits do catálogo.** O campo `nodes` deixa uma entrada usar só parte de um
   glTF, mas o mesmo arquivo não entra em duas entradas. Hoje: `modular_airduct_rectangular_01`
   só com o trecho reto triplo (as curvas, junções e grelhas ficam fora),
   `metal_trash_can` só com a lata enferrujada, `rollershutter_door` só com a porta lisa, e
   `modular_electric_cables` (49 peças) e `mounted_fluorescent_lights` (7 luminárias) entram
   inteiros. Usar outra peça pede a escolha da peça no documento de cena (mudança do
   `clipforge.scene3d-document`) ou entradas por peça que dividam os arquivos.
12. **Texto dos modelos.** O `text.glyph` dos 10 modelos com texto foi estimado na textura
    de 1k pela densidade de texels da Poly Haven, e os 6 px de `TEXT_MAX_GLYPH_PX` são número
    de planejamento: medir num N4 de perto (a que distância cada marca fica legível) e ajustar.
    Ainda sem `text`, por não terem sido conferidos de perto: `tool_cart` (possível logotipo),
    `standing_chalkboard_01` (giz), `power_box_01` (etiquetas pequenas) e os quadros
    `hanging_picture_frame_02` e `_03` (fotos de prédios reais, sem texto legível).
13. **Conferências do catálogo novo.** O `tile` do `metal027` (1 m) e do `paintedplaster017`
    (2 m) foi escolhido sem tamanho real na API do ambientCG; o `vintage_microwave` tem 1,07 m
    de largura pela própria Poly Haven; `wooden_display_shelves_01`, `modern_coffee_table_01`
    e `wooden_crate_02` vêm girados 90° no glTF (nota no catálogo); `potted_plant_01` tem 176
    mil triângulos. O render de prova (N3, 18/12) mostrou escala e materiais certos em
    `laminate_floor_02`, `paintedplaster017`, `officeceiling001`, `modern_wooden_cabinet`,
    `ceramic_vase_01`, `wall_clock`, `cardboard_box_01` e `metal_trash_can`; os outros 60 só
    foram medidos, não vistos num render.
14. **Hash do take e os campos antigos do catálogo.** O `tile`, a `scale` e o `size` dos
    assets sem `nodes` nem mapas não entram no hash do take: mudar o `tile` de um material
    `.blend` não invalida o cache das salas que o usam. Corrigir junto de um próximo
    `BUILDER_VERSION`, que já invalida tudo.
15. **Skill `clipforge-scene3d`.** Não cita os 68 assets novos, o campo `text` (marca longe
    da câmera, `prop.brand_legible`), o `nodes` nem os materiais do ambientCG. Atualizar depois
    da reestruturação das Skills em andamento.
16. **Balcões do catálogo (19/12).** Os 12 balcões escolhidos estão no catálogo, medidos e
    vistos numa prancha N3 de frente e de fundo (`balcoes-catalogo-relatorio.md` nas notas da
    sessão de 19/12). Conferir ainda:
    - a escala dos que vieram sem unidade: `modern_reception_desk_marble_wood_metal_tri`
      (0,00495; o braço do L dá 7,9 m), `reception_desk_01` (0,025; 5,35 m de largura),
      `island_counter` (0,327) e `counter_desk_with_cabinets_low_poly` (0,9). A escala
      seguiu o tampo de 0,9–1,1 m; outra régua (a profundidade, uma porta) pode dar outra;
    - o `exclude` acha os nós pelo nome que o Blender dá ao objeto importado; se outro
      objeto da cena já tiver o mesmo nome (`Cylinder.001`), o Blender renomeia e o nó pode
      não ser achado (o build para) ou, no pior caso, outro vaso igual sai no lugar;
    - a URL do `.bin` do `painted_wooden_cabinet` segue o padrão dos outros da Poly Haven
      (`gltf/8k/`) e não foi baixada por ela: o arquivo veio da pasta de downloads, conferido
      pelo MD5 da API;
    - `cabinet_base_four_drawers` pesa 21 equivalentes 2k (21 texturas de 2k, a maioria de
      cor lisa): baixar a versão 1k reduziria para ~5.
17. **Declarações da tabela que impedem o paralelismo (aceites 2 e 8 da F1.5).**
    O `vertical-ad-render` declara o pior estágio do build (85% de CPU) para todas as
    etapas, mas só o `base` e o `compose` usam isso; os 270 s do `frames` ficam a 8%. E o
    `blender-preview` declara o pico do orçamento por sala (3.480 MiB de RAM, 4.915 MiB de
    VRAM), não o da sala real (1,6 GiB e 2,3 GiB no piloto). Numa máquina de 15 GB com ~9 GB
    já em uso por outros programas, o limite de 85% de RAM nunca deixa uma prévia entrar ao
    lado do build, mesmo com `cpuSlots` 2. Caminhos: declaração por etapa do build (a
    admissão já lê o uso medido); declarar a prévia pelos equivalentes 2k e triângulos da
    sala em vez do teto; ou aceitar que, neste desktop, só o `blender-preview` pequeno cabe
    ao lado de um trabalho de CPU. Depois, repetir os aceites 2 e 8 com a prévia chegando
    com o build já nos quadros (`aceites.py stagger`, no relatório) e exigir um ganho mínimo
    no teste do aceite 8 (hoje ele passa com 0,4 s de diferença, dentro do ruído) e ao
    menos um par sobreposto na rodada do aceite 2.

### Decisões e material do usuário

1. **F4.** Rever a prancha cartão × camada e decidir se o cartão com câmera em
   movimento entra; no teste da F2 o cartão não foi melhor que a camada.
2. **Entrega N7 do piloto.** O usuário viu a peça N6 de 19/12 (sala nova, voz corrigida) e
   disse: «Gostei. O personagem ali eventualmente vai virar uma pessoa, né? Então tá ok. E o
   áudio vai ser melhorado depois nas atualizações que vão ser feitas com a melhoria de áudio.
   Então fechou. Acho que por isso nessa parte ok.» A sala virou a sala inicial
   `sala-servidor` e o piloto versionado. O N7 não foi pedido: rodar só se o usuário pedir,
   e o arquivo de aprovação do módulo só com a frase dele para essa peça.
3. **Texto do piloto.** Continua provisório.
4. **Aceites 2 e 8 da F1.5 (3 e 7 medidos).** Decisão do usuário em 19/12: «Manter 2 e corrigir» (`cpuSlots`
   continua 2; corrigir as declarações do item 17 de «Sem depender do usuário» e repetir os
   aceites 2 e 8). Rodados em 19/12 no desktop (`cpuSlots`
   2) com o piloto sintético: build do anúncio (~310 s, 405 quadros de interface) e
   prévia N3+N1 da mesma sala (~24 s), só com a fila quieta (carga externa anotada e
   descartada quando houve). Resultado:
   - **3 (GPU nunca dividida): ok.** `scheduler.py --check-history --gpu-only` dá 0 pares,
     com Blender e `animation-render` no histórico.
   - **7 (mesmos hashes): ok, com ressalva.** Os 12 hashes de pixels do N1 (Workbench) e
     os 405 hashes de quadro do MP4 do build são idênticos em todas as execuções. O N3
     (EEVEE) não repete o pixel nem sozinho contra sozinho (por isso o perfil é
     «tolerance»), então o teste exato só vale no N1. Com a tabela atual os dois jobs
     nunca rodaram lado a lado; a única sobreposição real (3,4 s, na rodada de teste com
     a tabela alterada) deu os mesmos hashes.
   - **2 e 8: não atendidos.** O build e a prévia **não rodam juntos** com a tabela atual:
     0 pares em 2 rodadas completas, e a prévia espera com `CPU: 85% em uso, faltam 10
     pontos`. Os tempos juntos (311 e 340 s, fila quieta) contra em sequência (~340 s)
     ficam dentro da variação entre execuções (build sozinho 308 a 320 s), sem ganho
     atribuível ao paralelismo. Em teste com o `cpuPercent` do build rebaixado para 10
     (tabela alterada só no clone de teste e já revertida), a prévia continuou
     esperando, agora por `RAM: 11,7 GB de 15,1 GB em uso, faltam 2,3 GB (declara 3,4
     GB)` e pela VRAM: o `blender-preview` declara o pico do orçamento por sala (3.480
     MiB de RAM e 4.915 MiB de VRAM), a sala do piloto usa 1,6 GiB e 2,3 GiB, e o
     desktop já tem ~9 GB de RAM e ~1,8 GB de VRAM em uso por outros programas. Nessa
     rodada o histórico real passou a ter 2 pares sobrepostos (N1 com `frames`, N3 com
     `compose`), que vêm da tabela alterada: o teste do aceite 2 passa por causa deles,
     não pela configuração real.
   - **Decisão do usuário:** pela regra do agendador, sem ganho o `cpuSlots` fica 1 no
     `machine.json` do desktop (não alterei o arquivo, que segue em 2). A causa não é a
     CPU, e sim as declarações da tabela (ver o item 16 de «Sem depender do usuário»):
     escolher entre voltar a 1 já, ou manter 2 até o item 16 e repetir os aceites.
5. **Assets com marca ou texto.** Os 7 modelos com marca de terceiros entram só longe da
   câmera (o validador recusa a marca acima de 6 px). Rever numa prancha se o limite basta ou
   se algum deles merece textura nova sem a marca.
6. **Licenças além do CC0.** Decidido em 19/12/2026, nas palavras do usuário: «sobre o
   ponto 6, a gente poderia colocar a descrição no post, pode ser. Dá para puxar os assets
   também.» CC BY (4.0 e 3.0) entra com o crédito na descrição do post: `attribution` no
   catálogo, `python -m scene3d.library credits` e `<entrega>.creditos.txt` ao lado do MP4.
   Ainda em aberto: CC BY-SA entra? O que é o «console» da Shiva Labs, e o que entra pela
   AtomX? A lista de downloads para as salas-base (39 assets CC0 e CC BY, 425,0 MB; 133,2 MB
   na prioridade 1) espera o OK do usuário, item a item: `downloads-propostos-salas.md` nas
   notas da sessão de 19/12. Os 19 do Sketchfab exigem login da conta do usuário e URL
   temporária: o usuário baixa à mão e o `fetch` diz onde pôr e confere o SHA-256 (19/12). A vitrine de candidatos está em
   `artifacts/scene3d/referencias-assets/index.html`, fora do Git.
7. **Sombra da pessoa e o cache da sala.** Confirmar a regra da F2, já implementada: com a
   pessoa recortada na sala (modo camada com sombra), trocar a gravação refaz o render da
   sala, porque a sombra vem do alfa dela. Sem recorte, mudar a pessoa ou a legenda não
   refaz a sala.
   Medido em 19/12 (N3, logs em `scene3d-piloto-n6\item7\`): trocar a legenda ou o texto
   do take reaproveita a sala; trocar a gravação refaz a sala (só os takes com a pessoa
   recortada); sem recorte, trocar a pessoa não refaz nada. Refazer a sala de uma peça de 40 s
   custa ~15–24 min no N6 e ~2–3,5 h no N7 (estimativa). Alternativa futura: a sombra num passe
   separado (item da S3).
8. **Gravação real do piloto.** A pessoa do piloto ainda é a silhueta sintética e a fala
   vem do clone da voz. Falta filmar o usuário pela ficha de gravação
   (`python -m scene3d.sheet`) e recortar com o RVM (MobileNetV3, o modelo escolhido).
9. **Salas-base dos braços da Lotus.** Cada braço ganha a sua casa, usada na maior parte
   das histórias (pedido do usuário em 18/12). Propostas recomendadas pelos agentes
   (detalhe em `identidade-cenario-*.md` nas as notas da sessão de 18/12): Shiva Labs «Laboratório de
   precisão» (bancada, limpeza, peças e fila); AtomX «A Base» (galpão com bobinas, bancada de
   crimpar e testar e o rack de demonstração arrumado); Pixel «Central Pixel» (atendimento e
   monitoramento, com a sala técnica atrás do vidro); Cygana «Estúdio aberto» (mesa de
   design, parede de rascunhos e tela vertical). Decidir: aprovar as quatro ou trocar alguma,
   por qual braço começar, e se a sala do rack vira o rack de demonstração da AtomX e o anexo
   da Pixel. A cadeira giratória e um reboco escuro não estão no catálogo: código ou download
   novo (só com OK). Candidatos de cada sala na lista de downloads do item 6.
10. **Pessoa atrás da bancada.** Pesquisa de 18/12 (`pesquisa-pessoa-atras-da-bancada.md`
   nas as notas da sessão de 18/12) recomenda uma máscara de oclusão parada: um quadro de Workbench por take
   com os objetos marcados como «frente», cortados na altura do tampo, e o build do anúncio
   repõe a sala por cima da pessoa onde a máscara é branca (`maskedmerge`), com menos de 1 s
   por take; somada a uma mesa substituta coberta com o pano do fundo na gravação, 1–2 cm
   mais alta que a bancada 3D. Muda o documento de cena (campo novo, aditivo na v1 ou uma
   v2: decisão do usuário), o construtor (`BUILDER_VERSION`), o manifesto do render, o build,
   o `capface` e as pranchas; o `edit.json` não muda. Alternativas avaliadas: cartão parado,
   passe da frente em RGBA, profundidade estimada por modelo (descartada). Prova real em 19/12
   (`prova-oclusao-relatorio.md` nas notas; saídas em
   `%USERPROFILE%\.cache\clipforge\scene3d-oclusao-teste\`, 95 MB, apagar depois): a pessoa
   fica atrás do balcão nos 276 quadros, com corte limpo e mãos e papel inteiros; sobra uma
   faixa de 85 px de calça sobre o tampo (balcão de 0,74 m de fundo com a câmera a 1,35 m).
   Decidir: se a faixa é aceitável ou qual correção (tampo mais raso, câmera mais baixa, mesa
   coberta na gravação, corte na borda de trás com as mãos altas); se a máscara vira recurso
   e o formato do campo (aditivo na v1 ou v2); um procedural «balcão» ou escala por eixo
   (desde 19/12 o catálogo tem 12 balcões; item 16 acima). Sem depender do usuário, depois da decisão: o passe no
   construtor, esconder o plano de sombra no N1/N2 (aparece como painel cinza no Workbench),
   e as propostas de uso da prova (`--no-person`, `author prop add|remove`, aviso de prop fora
   da sala, aviso da faixa do tampo, gancho no build depois das camadas).
11. **Vários enquadramentos da mesma sala.** Pesquisa de 18/12
   (`pesquisa-varios-enquadramentos.md` nas as notas da sessão de 18/12) recomenda: já, o `zoom` do take para
   chegar mais perto, depois de um teste N7 em 1,1, 1,2 e 1,3 para fixar o limite; depois,
   câmeras com nome escolhidas por sala no documento (esforço médio, o anúncio não muda),
   com a mesma posição e só a lente mudando quando a pessoa aparece, para ela ser gravada uma
   vez; e, quando o segundo vídeo de um braço começar, a sala-base num arquivo próprio preso
   por SHA-256. Uma cópia do documento por enquadramento sai cara (render de takes que
   ninguém vê, sombra recalculada, aprovação de takes não mostrados). O anúncio já aceita duas
   fontes `scene3d` pelo código, sem teste. Decidir se segue.
12. **Páginas do manual do Blender bloqueadas para os agentes** (403 em 18/12): abrir no
   navegador do usuário e conferir o que as pesquisas tiraram só dos resumos de busca:
   `docs.blender.org/manual/en/latest/render/layers/introduction.html`,
   `.../5.1/render/layers/passes.html`, `.../4.3/render/cameras.html` (deslocamento da lente)
   e `.../latest/animation/markers.html` (Bind Camera to Markers).
13. **Melhorias da edição das salas.** Plano em fases em `docs/melhorias-cenario-3d.md`
   (verbos por id com cascata e lote, avisos de colisão, balcão e caixa por código, sala-base
   com variantes). Antes de começar: a ordem, onde ficam as salas-base, as variantes de cada
   braço, procedural ou catálogo para os balcões (e o `BUILDER_VERSION`), aviso ou erro nas
   colisões. Seção «Decisões do usuário antes de começar» do plano.
14. **Sombra num passe separado (S3 da pesquisa da clean plate).** O usuário achou o ponto
   interessante e quer testar antes de decidir (19/12): separar a sombra da pessoa do render da
   sala, para trocar a gravação sem refazer a sala. Quando chegar a hora, rodar primeiro o teste
   de ruído da razão com/sem o shadow proxy no Cycles HIP com OIDN e mostrar o resultado; a
   decisão de adotar fica com o usuário. Detalhe em `docs/melhorias-cenario-3d.md` (Fase H) e
   em `pesquisa-clean-plate.md` nas notas da sessão.
15. **Balcões: o que falta decidir.** Em 19/12 o usuário viu as pranchas dos 12 balcões e
   respondeu: quais ficam, «Todos.»; sobre a escala tirada pelo tampo, «Qualquer coisa a gente
   adapta depois.»; sobre o caixa `cash_counter_checkout` (tampo a 0,91 m) com a pessoa atrás,
   «Dps vemos esse». Sobre a palavra «SERVICE» na frente do `serivce_counter` aparecer no
   vídeo: «Pode, aham.» Fica aberto só o caixa.

## Voz clonada

Plano de 19/12 em `docs/melhorias-voz-clonada.md` (pesquisa `pesquisa-pendencias-voz.md`
nas notas): revisão do roteiro de gravação na fase VA, gravação VB, cortes VC, medição VD,
escolha VE, perfil por estilo VF; as correções A1–A7 nas fases VG a VJ, depois da base.

Guia para o usuário gravar mais amostras da própria voz e lista das correções de áudio
que ainda esperam a decisão dele. A voz pt-BR da narração é o clone `voxcpm2:clone-user`
(VoxCPM2 na GPU), feito hoje a partir de **uma única referência** em `voices/pt-BR/`
(gitignorado). As regras de pesos fixados, perfil de voz e transcrição estão no
`AGENTS.md` e em `voices/README.md`.

**Decisão do usuário (19/12), depois de ouvir o piloto N6:** a respiração repetida sumiu,
mas o erro de pronúncia mudou de palavra; antes de otimizar mais o código da narração, a
prioridade é gravar uma base de referência boa (roteiro abaixo). As correções A1–A7 esperam
essa gravação.

### O que está errado hoje

Medido na narração do piloto do Cenário 3D (análise numérica, sem audição):

- **A respiração repetida tem causa medida.** Todos os trechos de uma revisão usam a mesma
  seed, e o motor volta a ela a cada frase. Com o mesmo contexto de clonagem, o começo de
  cada trecho segue o mesmo caminho. Quando o modelo inspira antes de falar, a inspiração
  sai idêntica: dois parágrafos do piloto começam com a mesma forma de onda (correlação
  0,98).
- **Trechos curtos demais.** O compositor cria um parágrafo por frase, sem pausa. Trechos de
  1,7 a 2,1 s deixam o modelo instável, e é daí que vêm as palavras «bugadas».
- **Nada tira a respiração depois.** O corte de silêncio atua abaixo de −50 dBFS e a
  respiração fica perto de −43 dBFS. A cadeia de voz do anúncio (redução de ruído, gate,
  compressor), feita para microfone real, ainda a realça 2 a 4 dB.
- **Texto:** as reticências provocam hesitação e respiração, e estrangeirismos como «rack»
  não têm tratamento.

### Correções sem gravar (pendentes: esperam o OK do usuário)

Mexem na narração (`worker/narration`, API e compositor do motor de animação), fora do
módulo Cenário 3D. Ficam paradas até o usuário autorizar.

| # | Mudança | Ganho | Custo |
|---|---|---|---|
| A1 | Seed diferente por parágrafo e por frase, ainda reproduzível (hash da seed da tomada com o número do parágrafo e o índice da frase). | Acaba com as respirações copiadas. | Poucas horas; `PipelineVersion` 2 e testes. |
| A2 | Juntar frases em trechos de 3 a 8 s de fala e pausar de 400 a 700 ms entre parágrafos. | Trechos estáveis, menos palavras bugadas, respiro real entre ideias. | 1 a 2 h no compositor e na Skill. |
| A3 | Evitar «…» no roteiro e usar o glossário do roteiro para estrangeirismos; depois, um léxico pt-BR de anglicismos. | Menos hesitação; pronúncia controlada. | Glossário: zero código. Léxico: algumas horas. |
| A4 | Atenuar de 10 a 15 dB, ou remover, a inspiração antes da primeira fala; um banco de respirações (não uma só) se a respiração artificial for ligada. | Controle direto do sintoma. | Meio dia, sem GPU. |
| A5 | Rodada A/B de parâmetros pela fila: cfg 2,0 × 1,7, 10 × 16 × 20 passos, fp16 × bf16, 3 seeds; audição cega e WER do Whisper. | Mais nitidez e menos falhas. | Cerca de 1 min de GPU por variante. Valores novos criam outro perfil de voz. |
| A6 | Cadeia de voz própria para narração sintética no anúncio (sem redução de ruído, gate desligado ou mais baixo). | Respiração não realçada. | 1 a 2 h, testada por A/B. |
| A7 | Cópia nova da referência com a respiração do meio atenuada. | Pode reduzir respirações geradas. | Mínimo, mas cria outra voz: só se o usuário decidir ouvindo. |

A1, A2 e A3 juntas resolvem o grosso. A4 e A5 refinam.

### Roteiro de gravação

Serve para trocar a referência e criar uma voz por estilo agora e, sem regravar, para um
ajuste fino (LoRA) no futuro.

#### Quanto gravar

- Cerca de **15 min de fala** em ~150 frases de 4 a 15 s (mínimo: 10 min e 100 frases).
- **6 referências** de 15 a 20 s, uma por estilo, lidas de um texto contínuo.
- **15 a 20 respirações** isoladas (pela boca e pelo nariz, curtas e médias).

#### Estilos (~25 frases cada)

1. **Neutro/narrativo:** ritmo de conversa, 140 a 160 palavras por minuto.
2. **Animado:** «sorriso na voz», um pouco mais rápido, sem gritar.
3. **Sério/explicativo:** mais lento e grave, pausa antes da informação-chave.
4. **Pergunta:** perguntas reais, com subida natural no fim.
5. **Ênfase:** uma palavra marcada por frase (sublinhada no roteiro).
6. **Anúncio/CTA:** direto e confiante, energia alta, sem «locutor de rádio».

Inclua 15 frases com os **estrangeirismos e nomes** que o projeto usa (rack, switch, cloud,
backup, Wi-Fi, firewall, nomes de clientes), ditos como no dia a dia, e frases com números
e datas já escritos por extenso.

#### Como atuar

- Leia cada frase **duas vezes**: uma natural e outra com a intenção do estilo um pouco
  mais forte.
- Fale para uma pessoa, não para o microfone.
- Respire à vontade **entre** as frases, mas comece e termine cada arquivo com ~0,3 s de
  silêncio, sem inspirar no fim.
- Não sussurre nem force o grave.
- Mantenha a mesma distância do microfone o tempo todo.

#### Equipamento e sala

- O mesmo microfone e a mesma sala para tudo: microfone USB ou dinâmico com anti-pop, a
  15–20 cm, levemente fora do eixo.
- Um cômodo com tecido (armário de roupas, cobertor), sem ar-condicionado nem ventilador.
- **WAV de 48 kHz, 24 bits, mono**, picos perto de −6 dBFS.
- Sem nenhum processamento: desligue redução de ruído, ganho automático e as «melhorias»
  do Windows ou do aplicativo. Nada de WhatsApp, MP3 ou Opus.

#### Onde guardar

Só dentro de `voices/` (gitignorado). Nunca commitar nem enviar para fora da máquina.

```
voices/pt-BR/amostras/<estilo>/<nn>.wav + <nn>.txt   (texto exato lido)
voices/pt-BR/referencias/<estilo>-v1.wav + .txt
voices/pt-BR/respiracoes/<nn>.wav
```

- Um manifesto local com o SHA-256 de cada arquivo.
- O texto de cada frase vem de um roteiro preparado antes, para a transcrição ser exata.
- A conversão para 24 kHz e o corte das pontas viram **cópias novas**: o original fica
  intacto.

#### Como escolher a referência

1. Gerar o mesmo texto de teste (5 frases) com cada referência candidata e 3 seeds.
2. O usuário ouve às cegas.
3. Fica, por estilo, a referência de melhor nota cujo WER no Whisper não piora.
4. Depois, ou a peça inteira usa um estilo (uma voz por estilo, sem contrato novo), ou
   cada parágrafo indica o seu (contrato novo, `clipforge.script-import` v3).

### Decisões do usuário

1. Autorizar A1, A2 e A3; decidir sobre A4 a A7.
2. Gravar conforme o roteiro acima e escolher entre estilo por peça ou por parágrafo.
3. **LoRA:** o treino pede ~20 GB de VRAM e não roda na RX 9060 XT de 8 GB nem no ROCm do
   Windows. Só com GPU de fora, o que tira a voz da máquina. Fica para depois, se o usuário
   quiser.

## Produção

Produção narrativa (arquitetura em `docs/index.html`, seção `producao-narrativa`) e
anúncios verticais. O fluxo narrativo funciona de ponta a ponta em sandbox; falta uso real.

### Produção narrativa

Plano de 19/12 em `docs/melhorias-producao.md` (pesquisa `pesquisa-pendencias-producao.md`):
item 2 na fase C, 3 na A, 4 na B; 5 e 6 ficam de fora (futuros).

1. **MVP numa produção real.** As decisões humanas de vídeo e de checklist foram feitas
   sobre fixtures sintéticas. Pronto quando uma produção real exportar o ZIP com a aprovação
   do usuário registrada (a revisão humana de fatos, direitos e idioma é dele).
2. **Paridade de áudio, efeitos e composição em vídeos longos.** O spike do editor mediu só
   virtualização, navegação e seek, com proxies sintéticos. Validar no fluxo definitivo.
3. **Consultas autenticadas.** vidIQ, Pexels e Pixabay só foram validados com fixtures e sem
   credenciais (opcionais). O download de stock continua sujeito à autorização por asset.
4. **Tempo de um editor humano.** O piloto vertical (Marco 0C) não registrou tempo ativo nem
   intervenções de uma pessoa sobre um corte real.
5. **Publicação e analytics (futuro, depende do item 1).** OAuth do Google fora do
   repositório; upload privado ou não listado por padrão; edição de metadados e agendamento
   com aprovação exata e leitura de volta após cada alteração; coleta idempotente de views,
   impressões, CTR, watch time e retenção; comparação por tema, duração, voz, estrutura,
   template e thumbnail. Nenhuma ação externa sem aprovação; tokens revogáveis e fora dos
   logs; métrica ausente nunca é estimada; recomendação separa correlação de causalidade.
   Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
6. **Otimização e geração visual local (futuro).** Imagem local com provedor substituível,
   derivação automática de Shorts, testes de título e thumbnail, pré-carregamento de modelos
   e limpeza de cache com política recuperável. Só começa com ganho comprovado de qualidade
   ou produtividade, não porque a tecnologia cabe na VRAM.

Decisões em aberto: duração e nicho do primeiro canal piloto; catálogo e licença da música
de fundo; política de retenção dos assets baixados e dos caches de modelo; limite mensal de
créditos do vidIQ; política de disclosure de conteúdo sintético e de voz gerada; formato de
intercâmbio caso um dia se precise interoperar com outro editor; retenção de `agentRunId`,
versão da Skill e trilha de auditoria.

### Anúncios verticais

Plano de 19/12 em `docs/melhorias-producao.md`: item 6 na fase G; 7, 9 e 10 na E; 11 na F;
12 na H; 13 na D; 15 na I. Itens 5, 8 e 14 têm só uma linha no plano.

Lista herdada das melhorias de 01/12/2026 (commit `ac29913`). Parte dos itens técnicos foi
tratada depois (por exemplo, o detector de rosto opcional de 10/12): reconfira cada um no
código antes de agir.

**Decisões do usuário**

1. **Arquivo do teste de trilha.** `Clips\Lote 30-11\Shiva Labs - Notebook na cama\003 - O
   notebook esquenta só na cama (teste trilha).mp4`, criado pelo bug de cancelamento (já
   corrigido) com a faixa Party Pop, que não foi a escolhida. Manter ou apagar.
2. **Escuta humana da fila `review/listen.json` antes de publicar.** Pixel 002 R4 («foi
   até» × «Até», possível «foi» fora de quadro); AtomX D («bio» ouvido como «Vue»); bordas de
   corte com voz baixa perto (AtomX H início, Cygana R4 fim e R5 início, Pixel R2 fim e R4
   início, Shiva 001 R4 fim); Shiva 001, legendas «continua/continuar» e «pra/para a»; Shiva
   teste 002, «usa assim?». Pronto quando cada item estiver marcado na fila.
3. **Capa do Pixel em 1,6 s** cai numa animação de entrada. Escolher outro instante e
   regenerar a capa.
4. **Pixel.** A oferta «revisão gratuita até 19/12» e a autorização de imagem continuam
   bloqueando a publicação até o usuário confirmar as duas.

**App e Skill**

5. **Refazer o teste como usuário** nos cenários: cancelamento real via HTTP
   (`POST /api/jobs/{id}/cancel`, em job na fila e em execução), tiras de olhar como imagem,
   âncora padrão da trilha, fontes «não verificadas» (UNC), «Trocar legenda» e conflito de
   `Idempotency-Key` com corpo diferente.
6. **Cenas.** Faltam cenas específicas (notebook, entrada de ar ou ventilação); o termômetro
   só sobe; nos cortes a cena que sai se sobrepõe à que entra.
7. **`review.py`.** A checagem de ditado perto do corte usa só a energia do bruto e ignora o
   `speakers.json`; a revisão automática da Shiva na regressão não chegou a rodar.
8. **Build.** Mudar só a caixa ou a pontuação de uma legenda refaz a etapa `words`
   (retranscreve tudo, ~5 min). Cachear a transcrição por take.
9. **`takes.py`.** A primeira palavra sai colada ao início do intervalo (erro de borda do
   Whisper), o que gera falsos alertas.
10. **`speakers.py`.** Limites de frase do Whisper erram (ditado em 91,00 s; a energia diz
    91,45 s); conversa de bastidor perto do limiar vira apresentador; lento (~12 min para 99
    s de bruto com a máquina carregada). Refinar os limites pela energia, dar caso de teste ao
    limiar e medir o tempo de novo.
11. **`face.py`.** Detecção heurística (falha com câmera em movimento, várias pessoas ou
    rosto fora do centro); `gaze` é sempre `unknown`. Documentar na Skill ou aprovar um
    detector local.
12. **`preview.py`.** Os quadros padrão não pegam o fim de cada cena e `--sample` pequeno
    corta inícios de take.
13. **Determinismo.** O Chrome não é 100% função pura de t (ruído ±1, até ~45 dB na tela
    final conforme a sessão), e a mixagem do FFmpeg varia nos últimos ~0,15 s. Fixar o fim das
    entradas em `total`; pronto quando dois renders seguidos tiverem áudio idêntico e vídeo
    dentro da tolerância documentada.
14. **IRISAC 003.** Quadros 481–486 da tela final diferem do exemplo aprovado (provável
    recentralização do `#eBtn`). Confirmar visualmente e ajustar o exemplo ou o código.
15. **Bruto 4K60 real** (Cygana `IMG_0034`, ausente de `_brutos`) não foi testado; só o
    sintético.

## Motor de animação

O motor está implementado e validado (arquitetura, contratos e decisões em `docs/index.html`,
seção `motor-animacao`; uso nas Skills `skills/clipforge-animation-engine` e
`skills/clipforge-animation-composer`). Falta o que depende do usuário ou do uso real.

### Decisões e aprovações do usuário

1. **Peça DataSound com dados reais.** A peça de demonstração usa números de exemplo. Falta
   escolher as séries reais, com fonte, e o usuário aprovar a peça.
2. **Peças com a voz clonada.** As peças do Palco preto tech refeitas com a voz pt-BR v3
   esperam a aprovação do usuário (rodadas em `artifacts\animation-f4-v3\`).
3. **Uma peça por template da biblioteca.** Lousa dev, Pill na palavra-chave, Curiosidade pt-BR
   e Mapas têm exemplo com B-roll e números de demonstração; falta a peça de cada um com B-roll
   e narração reais, aprovada pelo usuário.
4. **Tom do Sonify.** O mapeamento do tom no valor (`pitch`) foi inferido pelo nome do formato,
   sem ouvir os vídeos de referência. Ouvir as referências e confirmar ou ajustar os padrões
   (`minHz`, `maxHz`, `scale`, forma de onda); os parâmetros já são campos do documento.
5. **Margens do lint.** As margens mínimas de área segura são uma proposta derivada de números
   de terceiros. Rever com prévias reais no celular antes de tratá-las como definitivas.

### Sem depender do usuário

Plano de 19/12 em `docs/melhorias-motor-animacao.md` (pesquisa
`pesquisa-pendencias-motor-animacao.md`): catálogo nas fases A a F, legendas na G, templates de
segunda prioridade na H, `LottieLayer` na I, transição entre cenas na J, `Globe` na K,
`SeamlessLoop` na L, tipografia 3D na M. Nada entra sem uma peça real que peça.

1. **Catálogo sob demanda.** O que o desenho previa e ainda não existe no manifesto (conferir o
   manifesto antes de começar): `BarReveal` e `BarChartRace`, `ProgressRing`, `StatCard`,
   `CounterWithMetric`, `MirroredRankBars`, `TimelineScroll`, `KineticWordStack`,
   `MarkerHighlight`, `CharScramble`, `WordRotate`, `PerLetterScatter`, `TitlePopScale`,
   `AcronymReveal`, `FormulaBlock` (KaTeX local), `WindowFrame`, `SplitScreen`, `Letterbox`,
   `MeshGradient`, `Particles`, `FilmDamage`, `PaperCutout`, `ClipWipe`, `ZoomBlurPunch`,
   `ZoomPulse`, as legendas `phrase` e `window` e os templates de segunda prioridade
   (tipografia cinética, flat, demonstração matemática, tela dividida com contador, faixa de
   manchete, palavras empilhadas até a sigla, produto com tipografia cinética, corte anotado).
   Entram quando uma história real pedir, com qualidade acima de volume.
2. **Extras.** `LottieLayer` (sem expressões), `GLTransition` e efeitos WebGL quando houver GPU,
   `Globe`, `SeamlessLoop`, tipografia 3D em CSS, 60 fps e outros formatos de quadro, se um caso
   justificar.

## Skills e contexto dos agentes

Plano de 19/12 em `docs/melhorias-skills-contexto.md` (pesquisa `pesquisa-pendencias-skills.md`):
`--help` nas fases A e B, comentários que citam seções na C, tetos de contexto na D, versão ×
CHANGELOG na E, atritos dos relatórios de dificuldades na F, suítes de teste mais leves nas fases
G a J (o usuário decidiu em 21/12 fazer; a suíte completa do item 3 espera por elas).

O padrão de autoria está em `skills/README.md` e o `scripts/check_skills.py` o confere
(`pytest scripts/tests`). Sobrou o que não é Markdown:

1. **`--help` dos scripts do anúncio.** As references do `clipforge-vertical-ad` ainda
   descrevem opções em texto; o `build.py` tem `help=` em 8 dos 13 argumentos. Completar o
   `help=` do `build.py`, `preview.py`, `review.py` e `ingest.py` e trocar as listas de
   opções das references por «rode `<script> --help`».
2. **Comentários de código que citam seções do `edit-json.md`** (`adlib.py`, `build.py`,
   `site.cjs`, `scene3d/person/footage.py`): as seções de fontes e extras foram para
   `edit-json-fontes.md` e `edit-json-extras.md`. O sumário do `edit-json.md` aponta cada
   uma; atualizar os comentários na próxima mudança desses arquivos.
3. **Conferência das cores dos manuais 2027 (vertical-ad 1.7.4 e motion-composer 1.5.1,
   21/12/2026).** Os kits trocaram `accentDeep`, `accentLight` e `problem` (Pixel, Cygana e
   IRISAC saíram do azul e do verde para o Rosa Destaque), e o template passou a usar
   `problemInk` no `.scn-tone-solid`, no `.scn-ex-toast` e no `#badgeOk`. Rodaram só
   `test_build_compose.py`, `test_scenes.py`, `test_scenes_fitsafe.py`, `test_motion_base.py`
   e `scripts/tests` (a suíte completa leva dias, decisão do usuário). Falta:
   - rodar a suíte completa do `clipforge-vertical-ad` e um build de conferência por marca
     (pílula, checks, toast e selo sobre o rosa com texto preto; o `scenes-demo` sem o âmbar);
   - atualizar `animation/fixtures/brand-guide/brand-guides.json` e
     `animation/fixtures/manifest/animation.manifest.json`, que ainda copiam o kit antigo da
     Pixel (`accentLight` `#F1A3AC`, `problem` `#0078D7`), junto com os validadores em C# e em
     TypeScript, como pede o `animation/fixtures/README.md`.

### Decisões do usuário

1. As cópias em `~/.codex/skills` estão desatualizadas (a `editorial-editing` está na 1.0.0
   lá e na 1.14.1 no repositório): sincronizar ou apagar.
2. Registrar as Skills no Claude Code (descoberta automática, ~1,6 mil tokens fixos de
   descriptions por sessão) ou ficar só com o roteador do `AGENTS.md`.
3. Em que horário a medição das suítes (fase G) pode ocupar o computador.

## Fora de escopo, já conhecido

- `skills/clipforge-vertical-ad/tests/test_site_tools.py::test_scroll_writes_the_video_and_the_scroll_json`
  falha porque o ffprobe 9.0 escreve uma vírgula no fim do número de quadros.
