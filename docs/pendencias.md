# Pendências

Lista curta do que espera uma decisão, um material ou uma conferência do usuário, e dos itens abertos
que não cabem num plano. O trabalho técnico que já tem solução está nos planos `docs/melhorias-*.md`,
na seção «Itens em aberto» de cada um: eles guardam só o que falta. Quando uma pendência for resolvida, apague o item no
mesmo commit; o histórico fica no Git. A numeração não é refeita, porque código e testes citam alguns
itens pelo número.

Material enviado e ainda sem resposta aparece como «à espera da resposta»: não conta como aprovado.
As imagens e os vídeos citados ficam em `artifacts/`, fora do Git.

Quem lê com o Markdown formatado vê a numeração seguida, sem os saltos. Ao responder, vale citar o nome do item.

## Cenário 3D

O que falta: `docs/melhorias-cenario-3d.md`. Uso: Skill `clipforge-scene3d`.

### Sem depender do usuário

1. **Cenários a partir de roteiros.** Existem três salas-base. Os outros kits entram quando uma pauta
   pedir (S17 do plano).
2. **Medições do agendador com trabalho real.** Os renders narrativo, de revisão e de remix foram
   medidos com mídia sintética, e o Whisper `medium`, com 168 s de fala sintética. Conferir com um
   trabalho real da API, que pode subir a RAM: `scheduler.py --measure`.
12. **Texto dos modelos.** Ainda sem `text`, por não terem sido vistos de perto: `tool_cart` (possível
    logotipo), `standing_chalkboard_01` (giz) e os quadros `hanging_picture_frame_02` e `_03`.
13. **Conferências do catálogo.** O `tile` do `metal027` (1 m) e do `paintedplaster017` (2 m) foi
    escolhido sem tamanho real na fonte; o `vintage_microwave` tem 1,07 m de largura pela própria
    Poly Haven; a maior parte dos modelos só foi medida, não vista num render.
16. **Balcões do catálogo.** Falta conferir:
    - a escala dos que vieram sem unidade: `modern_reception_desk_marble_wood_metal_tri` (0,00495; o
      braço do L dá 7,9 m), `reception_desk_01` (0,025; 5,35 m de largura), `island_counter` (0,327) e
      `counter_desk_with_cabinets_low_poly` (0,9). Ela seguiu o tampo de 0,9 a 1,1 m; uma segunda régua
      (`library inspect`) pode dar outra;
    - a URL do `.bin` do `painted_wooden_cabinet`, que segue o padrão da Poly Haven (`gltf/8k/`) e não
      foi baixada por ela: o arquivo foi conferido pelo MD5 da API.

### Decisões do usuário

Nada à espera: tudo foi respondido em 22/12. As decisões e o trabalho que elas liberaram estão no plano e em
`docs/index.html#cenario-3d`.

Para saber: refazer em qualidade final uma sala já aprovada pede aprovação nova, porque o construtor
mudou. Vídeo pronto não muda.

## Voz clonada

O que falta, causas medidas e correções A1 a A7: `docs/melhorias-voz-clonada.md`. O que gravar:
`docs/roteiro-gravacao-voz.md`. As ferramentas:
`skills/clipforge-narration-producer/references/voice-base.md`.

**Decisão do usuário (19/12):** gravar uma base de referência boa antes de otimizar mais o código da
narração. Em 21/12 ele gravou o estilo neutro, parte do anúncio e as duas referências, e pediu para
seguir com o que existe; o resto entra depois.

### Decisões do usuário

2. **Escolher a referência da voz.** Geração direta liberada em 22/12 («Pode gerar»). Falta ouvir os
   quatro pares às cegas em `artifacts/melhorias-2026-12/voz-sessao1/ouvir-voz-nova.html` e colar a linha que a
   página mostra.
3. **Resto das gravações, sem pressa:** a amostra neutra 07 de novo, Anúncio 09 a 25, as 10 leituras mais
   fortes, as Sessões 2 e 3 e as respirações.
4. **Guardar as gravações.** Copiar a sessão 1 e o roteiro de `artifacts/` para `voices/pt-BR/` da
   checkout principal, ou autorizar um agente. Hoje a
   importação só existe em `artifacts/melhorias-2026-12/`, fora do Git.
5. **Autorizar A1, A2 e A3; decidir sobre A4 a A7**, depois de ouvir a base nova.
6. **Estilo por peça ou por parágrafo.** Por parágrafo pede contrato novo.
7. **Quem ouve às cegas.** O critério pede três pessoas nativas. Há mais duas, ou vale só o usuário?
8. **Modelos de medição.** Verificador de locutor (ECAPA ou WavLM) e nota de naturalidade (UTMOS): não
   autorizados. Sem eles, a semelhança fica de ouvido.
9. **Respiração artificial** nos cortes de parágrafo, ou só atenuar a que o modelo cria?
10. **LoRA.** Só com GPU de fora, o que tira a voz da máquina. Fica para depois, se ele quiser.
11. **Anúncio 08.** O «link» do fim saiu fraco. Ouvir e, se não der para entender, regravar.

A pronúncia dos estrangeirismos não é bloqueio: decisão de 21/12, corrigir por peça quando aparecer.

## Produção

O que falta: `docs/melhorias-producao.md`.

### Produção narrativa

1. **MVP numa produção real.** As decisões humanas foram feitas sobre fixtures sintéticas. Pronto quando
   uma produção real exportar o ZIP com a aprovação do usuário registrada.
2. **Paridade em vídeos longos.** Passou em 1 e 5 min. Faltam 30, 60 e 120 min, com o computador livre
   por cerca de 1 h 30.
3. **Consultas autenticadas.** Quer usar Pexels e Pixabay? Se sim, criar as duas chaves gratuitas e pôr
   só no ambiente do Windows (`VisualAssetProviders__PexelsApiKey` e
   `VisualAssetProviders__PixabayApiKey`). O download continua sujeito à autorização por asset. O vidIQ
   entra por arquivo e nunca foi usado com uma conta real.
4. **Tempo de um editor humano.** O registro está pronto. No próximo corte, editar pelo app com o painel
   «Tempo de edição» aberto. Na primeira abertura o app aplica duas migrações, com cópia do banco antes.
5. **Publicação e analytics (futuro, depende do item 1).** OAuth fora do repositório; upload privado ou
   não listado por padrão; toda mudança com aprovação exata e leitura de volta; métrica ausente nunca é
   estimada. Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
6. **Otimização e geração visual local (futuro).** Só com ganho comprovado de qualidade ou
   produtividade, não porque a tecnologia cabe na VRAM.

Decisões em aberto: duração e nicho do primeiro canal piloto; catálogo e licença da música de fundo;
retenção dos assets baixados e dos caches de modelo; limite mensal de créditos do vidIQ; aviso de conteúdo
sintético e de voz gerada; formato de intercâmbio com outro editor, se um dia for preciso; retenção de
`agentRunId`, versão da Skill e trilha de auditoria.

### Anúncios verticais

1. **Arquivo do teste de trilha.** `Clips\Lote 30-11\Shiva Labs - Notebook na cama\003 - O notebook
   esquenta só na cama (teste trilha).mp4`, criado por um bug já corrigido, com uma faixa que não foi a
   escolhida. Manter ou apagar.
2. **Escuta humana da fila `review/listen.json` antes de publicar.** Pixel 002 R4 («foi até» × «Até»,
   possível «foi» fora de quadro); AtomX D («bio» ouvido como «Vue»); bordas de corte com voz baixa
   perto (AtomX H início, Cygana R4 fim e R5 início, Pixel R2 fim e R4 início, Shiva 001 R4 fim); Shiva
   001, legendas «continua/continuar» e «pra/para a»; Shiva teste 002, «usa assim?».
3. **Capa do Pixel em 1,6 s** cai numa animação de entrada. Escolher outro instante e regenerar.
4. **Pixel.** A oferta «revisão gratuita até 19/12» e a autorização de imagem bloqueiam a publicação até o
   usuário confirmar as duas.
7. **Material de 30/11 fora desta máquina.** Onde estão os brutos (`IMG_0034` da Cygana entre eles), o
   IRISAC 003 aprovado (MP4 ou pasta de trabalho) e a pasta da peça da Shiva? Sem eles não dá para rodar a
   revisão automática da Shiva, comparar os quadros 481 a 486 do IRISAC 003 nem testar o 4K60 real.
11. **MediaPipe para dizer se a pessoa olha para a câmera.** O pacote envia ao Google métricas de uso, e o
    aviso não diz como desligar. Instalar mesmo assim? Indicação: não. Se sim, faltam 5 palavras olhando
    e 5 não olhando, marcadas por ele.
16. **Interface do anúncio desenhada por software.** À espera da resposta: vira o padrão dos vídeos novos?
    Cerca de 2 min 20 s contra 14 min 40 s nessa etapa, num vídeo de 40 s (estimativa a partir de 592
    quadros, com a GPU medida em máquina ocupada). Vídeo aprovado fica como foi feito.
17. **Desenho do fluxo de ar (`Scenes.airflow`).** À espera da resposta.
18. **Endereço no fim dos vídeos:** `lotussquad.com/<braço>` ou o domínio de cada braço?
19. **Sobretítulo da Pixel:** «Terceirização de T.I.», como no site, ou «Suporte de T.I.», como no manual?

### Clipes verticais de live

Pedido do repositório Content Creation em 22/12, com sete clipes de referência feitos fora do ClipForge. Detalhes e critérios
no plano, em «Clipes verticais de live». Em ordem de prioridade:

1. Recorte que se move dentro da imagem original e segue a pessoa. (PRO S17)
2. Legenda com só a palavra falada em destaque, e troca de palavra sem perder o tempo. (PRO S18)
3. Um documento único de montagem, com tela cheia, tela dividida e câmera com jogo. (PRO S19)
4. Título com começo e fim próprios, atravessando cortes. (PRO S20)
5. Corte simples em tela inteira, sem número, caixa e barra. (PRO S21)
6. Live longa: usar sem copiar, baixar só um intervalo e guardar só os trechos. (PRO S22)
7. Reenquadramento assistido que acompanha a pessoa. (PRO S23)
8. Volume de −14 LUFS para clipes, com aviso quando não der. (PRO S24)
9. Skill curta de clipe de live, depois dos itens 1 a 4. (PRO S25)

## Motor de animação

O que falta: `docs/melhorias-motor-animacao.md`. Valores por marca:
`docs/identidade-animacao-lotus.md`.

### Peças e padrões

1. **Peça DataSound com dados reais.** Escolher as séries, com fonte, e aprovar a peça.
2. **Peças com a voz clonada.** As do Palco preto tech com a voz pt-BR v3 esperam a aprovação
   (`artifacts\animation-f4-v3\`). Em 22/12 essa pasta não foi encontrada; só existe a `animation-f4`, de antes. Se
   ele ainda quiser essas peças, gerar de novo.
3. **Uma peça por template da biblioteca.** Lousa dev, Pill na palavra-chave, Curiosidade pt-BR e Mapas só
   têm exemplo com material de demonstração; falta a peça de cada um, aprovada.
4. **Tom do Sonify.** O mapeamento do tom no valor (`pitch`) foi inferido pelo nome do formato. Ouvir as
   referências e confirmar ou ajustar `minHz`, `maxHz`, `scale` e a forma de onda.
5. **Margens do lint.** São uma proposta tirada de números de terceiros. Rever com prévias no celular.

### Marcas em movimento

8. **Jeito de cada marca se mover (gestos).** À espera da resposta sobre os seis vídeos.
9. **Transições entre cenas.** À espera da resposta sobre as cinco. Quer uma própria por marca?
10. **Lottie e fórmula.** À espera da resposta sobre os exemplos. Um arquivo Lottie real precisa ter a
    licença conferida antes.
11. **Regras de marca que o documento de identidade assume**, até ele dizer outra coisa: logotipo com corte
    seco, sem animação; Rosa Destaque como cor do problema também na Lotus; título com peso 600 no motor
    (o anúncio usa 800); texto cinético até 200 px, acima do teto de 120 do manual; título em degradê
    fora; andamento da trilha de cada braço (a da Cygana pode soar como «música de elevador», que ele vetou no
    carrossel).
12. **Trajetória da Lotus (2020, 2022, 2024, 2026).** Confirmar as datas antes de virar peça.
13. **Arquivos que faltam:** os seis PDFs dos manuais 2027; o logotipo da Lotus Squad em vetor, sem o qual
    o fecho da Lotus não sai; a versão certa do logotipo da Cygana, AtomX, Shiva e IRISAC em cada fundo; um
    PNG aprovado, com fundo transparente, de peças da Shiva; medidas reais para os gráficos. Os manuais iriam para uma
    pasta única fora do Git, com SHA-256, citada pelos kits.
14. **Conferência técnica** dos desenhos do cooler, da placa e do rack, por alguém da bancada.
15. **IRISAC na mesa da Lotus.** A mesa tem quatro abas, sem o IRISAC, por proposta do documento de identidade. Confirmar.

### Personagens

16. **Personagens principais em pixel art.** Em 22/12: «aprovo apenas  o 1 e o 2» (bonequinho e corpo inteiro). Falta dizer
    onde usar cada um (indicação: o 2 nas salas e o 1 quando aparece pequeno) e o nome, a mania, a frase e a voz de cada
    personagem.
17. **Aceite das pessoas retratadas**, para o desenho e para as falas, antes de publicar.
18. **Repositório privado.** O usuário quer privado; só quem administra a organização no GitHub consegue trocar. Os
    desenhos podem ir ao Git mesmo antes disso (22/12); fotos e nomes, não.
19. **Salas em pixel art.** Aprovadas em 22/12 (`pixel-salas-as-cinco.png` e `pixel-sala-<marca>.png`, em
    `artifacts/melhorias-2026-12/marcas/ambientes/`), com o personagem dentro. São imagens paradas. A Cygana não tem sala
    nem personagem principal em pixel art: fazer também? As salas e cenas atuais ficam guardadas: «da  pra gente  deixar como assets pra usar dps.»
20. **Roupas.** Falta aprovar a polo da Lotus, com calça e sapato pretos, e a segunda roupa, de maçom (foi assim que
    «mason» foi entendido). E a do personagem novo da Shiva Labs: macacão amarelo, como está, ou jaleco branco?
21. **Vídeos com o desenho antigo.** Não tiveram resposta: `*-com-principal*.mp4` e `*-com-personagem*.mp4`, em
    `artifacts/melhorias-2026-12/ambientes-movimento/`. Com o pixel art aprovado, eles ainda valem ou só ficam guardados?
22. **Anúncio da AtomX e do IRISAC.** À espera da resposta sobre o rearranjo: `atomx-anuncio-proposta.png` e
    `irisac-anuncio-proposta.png`, na mesma pasta. Só vale se o desenho antigo continuar em uso. (S41 do plano)
23. **Vídeos das histórias.** Os cinco, um por marca e ainda sem voz, foram aprovados em 22/12: «e sim aprovo os videos».
    Ficam como estão: a abertura da Shiva Labs, a placa da Lotus dentro da padaria e o logotipo da AtomX. Estão em
    `artifacts/melhorias-2026-12/historias/<marca>/<marca>-historia-v*.mp4`. Falta a voz (item 24).
24. **Vozes das histórias.** São três por vídeo, com mulheres e uma criança, e a voz clonada é uma só. Quem grava? Os
    vídeos estão no limite de 50 s: voz mais lenta que a estimativa pede corte.
25. **Símbolo da Lotus em vetor.** Só há a flor em PNG (`lotus-symbol.png`). Existe o arquivo original?

## Skills e contexto dos agentes

O que falta: `docs/melhorias-skills-contexto.md`.

5. **Skills mais flexíveis (prioridade).** Rever todas: hoje algumas forçam o estilo de um vídeo já aprovado, quando deviam
   partir do contexto. Fixo fica só o que protege; estilo, ritmo, duração e layout viram ponto de partida. (Skills S24)
6. **Papel do ClipForge no `AGENTS.md`.** Dizer, na abertura, que ele é a ferramenta de produção, que o hub criativo é o
   repositório vizinho Content Creation e que os pedidos chegam na pasta «Relatórios do ClipForge» dele. Decisão criativa
   e regra de canal ficam lá. O arquivo tem 197 linhas e o limite é 200: enxugar antes. Os repositórios continuam separados.

3. **Conferência das cores dos manuais 2027.** Falta um build de conferência por marca (pílula, checks, toast e selo sobre o rosa com texto preto; o `scenes-demo` sem
   âmbar). Os valores antigos que restam no kit da Pixel do motor são de propósito: documentos antigos podem
   citá-los.

### Decisões do usuário

1. **Cópias em `~/.codex/skills`** desatualizadas: sincronizar ou apagar.
2. **Registrar as Skills no Claude Code** (cerca de 1,6 mil tokens fixos por sessão) ou ficar só com o
   roteador do `AGENTS.md`.
3. **Testes a remover (fase J).** A lista está no plano. Indicação: não tirar nenhum, porque o ganho é de cerca de
   um minuto e cada um confere uma regra que nenhum outro confere. Nada foi apagado.
4. **`check_skills.py` antes do commit.** Hoje roda só nos testes. Quer um hook?

## Melhorias pedidas pelos agentes

O que atrapalhou os agentes que implementaram os planos, em 21 e 22/12, e ainda não foi resolvido. O usuário pediu para
manter aqui. O código no fim aponta a linha do plano com a solução: MOT é o do motor, SKI o de Skills e contexto, C3D o do
Cenário 3D, PRO o de produção e VOZ o da voz. Quando uma for feita, apague aqui e lá.

### Fila e testes

1. Trabalho grande no começo da fila ainda segura os pequenos atrás dele. (SKI S1)
2. Lint e quadros dourados do motor, que não usam a placa de vídeo, esperam na fila dela. (MOT S25)
3. Os testes de integração do render, os quadros dourados e o teste de ponta a ponta da animação não rodam na rodada
   completa. (SKI S10)
4. Um trabalho travado não é encerrado nem avisa ninguém. (SKI S5)
5. Medições pesadas de agentes diferentes param a fila várias vezes. Juntar numa janela só. (SKI S9)
6. A gravação sintética dos testes do Cenário 3D é lenta, usa muita memória e não pede vaga. (C3D S8)
7. O teste do Cenário 3D falha no cache se alguém muda o construtor durante a rodada. (C3D S9)
8. O teste de integração do render grava na pasta do projeto principal, mesmo rodando de outra cópia. (MOT S30)
44. Com o programa aberto, compilar a API fica preso; e compilar em outra pasta quebra os testes. (SKI S14)
45. Os testes de sequência e de montagem do anúncio são lentos, quase tudo em FFmpeg, e os casos rápidos de sequência ficam
    fora da rodada curta. (SKI fase J e S22)

### Vários agentes na mesma pasta

9. Não há como testar só o que foi commitado sem montar uma cópia à mão. (MOT S31, SKI S15)
10. O comando de commit não separa linhas coladas de dois agentes. (SKI S16)
11. O número da versão da Skill colide quando dois agentes gravam no mesmo dia. (SKI S18)
12. O fim de linha muda conforme a ferramenta e suja as diferenças. (SKI S17)
43. O comando de commit leva, sem avisar, o trecho de outro agente quando o arquivo entra inteiro. Aconteceu no commit da
    Shiva Labs com o personagem principal, que levou três trechos do tatu. (SKI S23)
13. Tropeços que se repetem: pasta temporária comum, porta presa, comando parado à espera do teclado e pedido entre
    agentes que não chega. Falta um bloco padrão na instrução de cada agente. (SKI S20 e S21)

### Ver e comparar o resultado

14. Não há comando para ver quadros soltos antes do render, nem para juntar imagens numa folha. (MOT S34, SKI S19)
15. Comparar dois renders do mesmo vídeo pede um script à parte. (MOT S21)
16. O comando que grava o vídeo de exemplo não regrava por cima. (MOT S33)
17. O lint do exemplo usa uma compilação velha sem avisar. (MOT S22)
18. Não há folha de poses pronta para um personagem do motor. (MOT S27)
19. O teste de quadros dourados já falha quando a cena dá erro, mas ainda passa com um desenho errado, se a primeira
    gravação saiu errada: a cabeça de um personagem sumia e só apareceu a olho. Pedir a folha vista antes de gravar os
    quadros de um elemento novo. (MOT S38)
20. Nem toda superfície de marca tem quadro dourado: o defeito no contorno da legenda só apareceu na Lotus. Uma peça curta
    por superfície resolveria. (MOT S47)
21. O vídeo de exemplo falha quando outro agente recompila o motor enquanto ele espera na fila. É a causa
    provável de duas falhas, uma da AtomX e uma da Shiva Labs, que passaram na segunda vez. A pasta compilada é a mesma
    para todos, e o comando de recompilar não olha a fila nem avisa. (MOT S39)
22. As pranchas do Cenário 3D não mostram a cor final do anúncio, e um material só dá para ver renderizando uma sala.
    (C3D S7 e S21)
48. A base das salas em pixel art apaga linhas de 1 pixel sem avisar, mancha superfícies grandes e claras e só abre porta
    e janela na parede esquerda; cada agente contornou do seu jeito. (MOT S53)
46. O painel do navegador do app engana sobre a fluidez de uma animação: mostra de 1 a 18 quadros por segundo, contra 56 a
    60 num Chrome sem janela. Medir sempre no Chrome sem janela.
47. O estado das conferências feitas à mão só aparece em registros fora do Git, e a lista de pendências repete números entre
    seções. Quem confere depois precisa cruzar tudo de novo.

### Estúdio em pixel art

Relatos de quem fez os cinco vídeos, em `artifacts/melhorias-2026-12/historias/relatorios/`. O estúdio está em
`pixelstudio/`, e o processo, na Skill `clipforge-story-animation`.

49. A legenda não desvia do rosto nem das mãos: a posição sai por tentativa em cada plano. (MOT S54)
50. A conferência não vê efeito próprio do vídeo sobre um rosto nem corpo que desliza sem andar. (MOT S54)
53. O texto que entra caindo passa por cima dos rostos. (MOT S56)
54. Letra de placa se desfaz de longe ou de lado. (MOT S56)
55. Faltam desenhos: mão no close, corpo visto de cima, pessoa deitada, abraço num objeto, objeto pequeno legível na mão e
    bigode branco sem cara de sorriso. (MOT S57)
56. A troca entre ações às vezes desce o braço no meio, o tempo inicial vale para o ator inteiro e o close aceita mais
    expressões que o corpo. (MOT S57)
57. Corpo e close têm as cores copiadas à mão e já saíram com tons diferentes. (MOT S58)
58. Lustre vira pedaços no fundo do close e objeto solto some com a câmera inclinada. (MOT S58)
59. O roteiro em texto não gera o esqueleto do vídeo: os planos são escritos de novo no código. (MOT S59)
60. Os vídeos foram conferidos só por folhas de quadros, nunca tocando nem no celular. (MOT S59)
61. O documento de roteiros da equipe só vem inteiro, e os antigos foram apagados em 11/12. Falta uma lista com título e
    uma linha de resumo de cada roteiro, para saber o que já foi contado. É no lotus-brain, não aqui.
62. Nome de efeito, parâmetro ou `estado` errado só aparece quando o quadro é desenhado; `planos` poderia acusar antes. A
    ordem dos argumentos dos móveis também varia de um para outro. (MOT S60)
63. No acervo, seis itens saem «sem imagem», os objetos pequenos de mão quase somem e o texto do `notebook_lista` se
    atropela. (MOT S60)
64. A mistura de voz não iguala o volume entre gravações de aparelhos diferentes, e só foi testada com som sintético.
    (MOT S60)
65. O `final` do estúdio não pede vez ao agendador da máquina. (MOT S61)
66. `confere` num vídeo de 50 s do zero passa dos 2 min que o terminal dos agentes espera: rodar em segundo plano.

### Material de teste e ferramentas

23. Os exemplos do anúncio não rodam do começo ao fim, porque faltam os vídeos brutos. (PRO S12 e S13)
24. Palavra errada guardada no cache do anúncio não é refeita, e o aviso não diz onde está. (PRO S15)
25. Quando o caminho de saída é relativo, o vídeo do anúncio vai para a raiz do projeto, e não para a pasta da peça.
    (PRO S16)
26. O exemplo de Lottie não abre direto num projeto. (MOT S26)
27. O gerador de elementos novos não tem ajuda nem modelo por tipo, e o lint aponta o campo errado no estouro para o lado.
    (MOT S23 e S24)
28. Animação que continua depois da entrada muda pixels conforme a ordem dos quadros. Falta uma regra que avise. (MOT S17)
29. As cores e regras da marca estão em três lugares e já ficaram diferentes uma vez. (MOT S19)
30. Testar uma voz pelo caminho oficial exige uma produção inteira aprovada e reiniciar o app. (VOZ S1 e S2)

### Cenas com personagem

31. Não há comando para ver os oito clientes numa mesma cena. Escolher quem cabe na sala da AtomX pediu uma imagem de
    cada um, feita à mão. (MOT S48)
32. O teste da legenda confere a mão e o corpo só nos personagens principais; nos clientes, ainda só a mão. Em nenhum
    dos dois ele confere os objetos: a mão levantada do IRISAC cobria um balão, e só o olho pegou. (MOT S49 e S4)
33. A legenda não aceita um bloco mais curto: pedir duas palavras ainda junta três. Para partir uma frase, foi preciso
    abrir outra camada de legenda. (MOT S50)
34. Um exemplo novo pode quebrar um teste que lê todos os exemplos, e o teste da própria cena não mostra isso. O balcão do
    IRISAC foi gravado assim. Falta avisar quais testes rodar ao criar um exemplo. (MOT S51)
40. Mão, legenda e objetos disputam o mesmo lugar, e a posição do personagem ainda sai por tentativa. (MOT S52)
41. Mudar o desenho de um personagem obriga a regravar os quadros dourados de todas as cenas que o usam. (MOT S52)
42. Não há comando que diga em que quadro começa cada frase, estado e gesto de um personagem. Para escolher os quadros a
    olhar, foi preciso um script à parte. (MOT S52)

### Anúncio com personagem

35. Nada avisa quando um personagem não cabe na área livre do anúncio. Na mesa da Pixel, o tatu, o multímetro, o peludo e o
    pinguim ficam com o rosto fora dela; só o teste da cena e a Skill dizem isso. (MOT S7)
36. A etiqueta «BACKUP» do HD da Pixel sai com 31 px no post e 29 px no anúncio. O recomendado é 32. (MOT S40)
39. O teste do rosto no anúncio não confere o lado direito: um rosto cortado ali passaria. (MOT S41)

### Voz

38. A audição da voz descarta fala boa quando o Whisper a escreve de outro jeito, como «9h30» no lugar de «nove e meia».
    O comando precisa aceitar a lista de grafias equivalentes, que a medição já aceita. (VOZ S11)

## Repositório

3. **Ícone padrão do Laravel no site da Lotus.** O `favicon` do site ainda é o do framework, e a cópia dele
   está em `artifacts/`. Trocar no site e apagar a cópia?
