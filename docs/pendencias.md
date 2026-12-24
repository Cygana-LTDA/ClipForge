# Pendências

Lista curta do que espera uma decisão, um material ou uma conferência do usuário, e dos itens abertos
que não cabem num plano. O trabalho a fazer está nos planos `docs/melhorias-*.md`,
na seção «Itens em aberto» de cada um: eles guardam só o que falta. O código entre parênteses aponta a linha do plano:
MOT é o do motor, SKI o de Skills e contexto, C3D o do Cenário 3D, PRO o de produção, VOZ o da voz e ORG o da organização
e biblioteca. Quando uma pendência for resolvida, apague o item no
mesmo commit; o histórico fica no Git. A numeração não é refeita, porque código e testes citam alguns
itens pelo número.

Material enviado e ainda sem resposta aparece como «à espera da resposta»: não conta como aprovado.
As imagens e os vídeos citados ficam em `artifacts/`, fora do Git.

Decisão sobre peça já feita e trabalho em outro lugar ficam em `docs/fora-dos-planos.md`.

Quem lê com o Markdown formatado vê a numeração seguida, sem os saltos. Ao responder, vale citar o nome do item.

## Cenário 3D

O que falta: `docs/melhorias-cenario-3d.md`. Uso: Skill `clipforge-scene3d`.

### Sem depender do usuário

1. **Cenários a partir de roteiros.** Existem três salas-base. Os outros kits entram quando uma pauta
   pedir. (C3D S17)
2. **Medições do agendador com trabalho real.** Os renders narrativo, de revisão e de remix foram
   medidos com mídia sintética, e o Whisper `medium`, com 168 s de fala sintética. Conferir com um
   trabalho real da API, que pode subir a RAM: `scheduler.py --measure`. (SKI, «A conferir»)
16. **Um endereço do catálogo.** A URL do `.bin` do `painted_wooden_cabinet` segue o padrão da Poly Haven, mas não foi baixada
    por ela. Conferir no próximo download autorizado. (C3D S30)
120. **Ray tracing do EEVEE.** Um comentário de `scene3d/builder/procedural.py` (`_lens`) diz que ele está desligado, e
    `engines.py` liga (`use_raytracing = True`). Ver qual vale, porque a lente foi feita sem refração por causa disso.

### Decisões do usuário

As perguntas de antes foram respondidas em 22/12; as decisões e o trabalho que elas liberaram estão no plano e em
`docs/index.html#cenario-3d`. Sem pressa, faltam:

69. **Linha fraca perto do pé.** Olhar de novo na próxima gravação sua dentro de uma sala. (C3D S22)
70. **OpenCV.** Autorizar a instalação só se a conferência de rosto errar numa gravação real. (C3D S23)
71. **Piloto.** A última frase é mais larga que a tela; corrigir quando ele for refeito. (C3D S27)

Para saber: refazer em qualidade final uma sala já aprovada pede aprovação nova, porque o construtor
mudou. Vídeo pronto não muda.

## Voz clonada

O que falta, causas medidas e correções A1 a A7: `docs/melhorias-voz-clonada.md`. O que gravar:
`docs/roteiro-gravacao-voz.md` (o usuário disse que esse roteiro está errado: não usar até ele corrigir). As ferramentas:
`skills/clipforge-narration-producer/references/voice-base.md`.

**Decisão do usuário (19/12):** gravar uma base de referência boa antes de otimizar mais o código da
narração. Em 21/12 ele gravou o estilo neutro, parte do anúncio e as duas referências, e pediu para
seguir com o que existe; o resto entra depois.

### Decisões do usuário

2. **Escolher a referência da voz.** Geração direta liberada em 22/12 («Pode gerar»). Falta ouvir os
   quatro pares às cegas em `artifacts/melhorias-2026-12/voz-sessao1/ouvir-voz-nova.html` e colar a linha que a
   página mostra. (VOZ, VE)
3. **Resto das gravações, sem pressa:** a amostra neutra 07 de novo, Anúncio 09 a 25, as 10 leituras mais
   fortes, as Sessões 2 e 3 e as respirações. (VOZ, VB)
4. **Guardar as gravações.** Copiar a sessão 1 e o roteiro de `artifacts/` para `voices/pt-BR/` da
   checkout principal, ou autorizar um agente. Hoje a
   importação só existe em `artifacts/melhorias-2026-12/`, fora do Git. (VOZ S12)
5. **Autorizar A1, A2 e A3; decidir sobre A4 a A7**, depois de ouvir a base nova. (VOZ, VG a VJ)
6. **Estilo por peça ou por parágrafo.** Por parágrafo pede contrato novo. (VOZ, VF)
7. **Quem ouve às cegas.** O critério pede três pessoas nativas. Há mais duas, ou vale só o usuário? (VOZ, VE)
8. **Modelos de medição.** Verificador de locutor (ECAPA ou WavLM) e nota de naturalidade (UTMOS): não
   autorizados. Sem eles, a semelhança fica de ouvido. (VOZ S3)
9. **Respiração artificial** nos cortes de parágrafo, ou só atenuar a que o modelo cria? (VOZ, VI e S8)
10. **LoRA.** Só com GPU de fora, o que tira a voz da máquina. Fica para depois, se ele quiser.
72. **Filtro do microfone.** Gravar a mesma frase com e sem ele, para comparar. (VOZ S9)
11. **Anúncio 08.** O «link» do fim saiu fraco. Ouvir e, se não der para entender, regravar. (VOZ, VB)

A pronúncia dos estrangeirismos não é bloqueio: decisão de 21/12, corrigir por peça quando aparecer.

## Produção

O que falta: `docs/melhorias-producao.md`.

### Produção narrativa

1. **MVP numa produção real.** As decisões humanas foram feitas sobre fixtures sintéticas. Pronto quando
   uma produção real exportar o ZIP com a aprovação do usuário registrada. (PRO, «A conferir»)
2. **Paridade em vídeos longos.** Passou em 1 e 5 min. Faltam 30, 60 e 120 min, com o computador livre
   por cerca de 1 h 30. (PRO, «A conferir»)
3. **Consultas autenticadas.** Quer usar Pexels e Pixabay? Se sim, criar as duas chaves gratuitas e pôr
   só no ambiente do Windows (`VisualAssetProviders__PexelsApiKey` e
   `VisualAssetProviders__PixabayApiKey`). O download continua sujeito à autorização por asset. O vidIQ
   entra por arquivo e nunca foi usado com uma conta real. (PRO S2 e «A conferir»)
4. **Tempo de um editor humano.** O registro está pronto. No próximo corte, editar pelo app com o painel
   «Tempo de edição» aberto. Na primeira abertura o app aplica as migrações que faltam, com cópia do banco antes. (PRO S3)
5. **Publicação e analytics (futuro, depende do item 1).** OAuth fora do repositório; upload privado ou
   não listado por padrão; toda mudança com aprovação exata e leitura de volta; métrica ausente nunca é
   estimada. Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
73. **Volume da narração com várias vozes.** Fica baixo quando elas variam muito. Medir com uma narração real antes de mudar o
   som. (PRO S9)
6. **Otimização e geração visual local (futuro).** Só com ganho comprovado de qualidade ou
   produtividade, não porque a tecnologia cabe na VRAM.

Decisões em aberto: duração e nicho do primeiro canal piloto; catálogo e licença da música de fundo;
retenção dos assets baixados e dos caches de modelo; limite mensal de créditos do vidIQ; aviso de conteúdo
sintético e de voz gerada; formato de intercâmbio com outro editor, se um dia for preciso; retenção de
`agentRunId`, versão da Skill e trilha de auditoria. (PRO S29)

### Anúncios verticais

7. **Material de 30/11 fora desta máquina.** Onde estão os brutos (`IMG_0034` da Cygana entre eles), o
   IRISAC 003 aprovado (MP4 ou pasta de trabalho) e a pasta da peça da Shiva? Sem eles não dá para rodar a
   revisão automática da Shiva, comparar os quadros 481 a 486 do IRISAC 003 nem testar o 4K60 real. (PRO S5)
11. **MediaPipe para dizer se a pessoa olha para a câmera.** O pacote envia ao Google métricas de uso, e o
    aviso não diz como desligar. Instalar mesmo assim? Indicação: não. Se sim, faltam 5 palavras olhando
    e 5 não olhando, marcadas por ele. (PRO S4)
16. **Interface do anúncio desenhada por software.** À espera da resposta: vira o padrão dos vídeos novos?
    Cerca de 2 min 20 s contra 14 min 40 s nessa etapa, num vídeo de 40 s (estimativa a partir de 592
    quadros, com a GPU medida em máquina ocupada). Vídeo aprovado fica como foi feito. (PRO S1)
85. **Opções de legenda do anúncio.** Oito, em `artifacts/melhorias-ondas/anuncios-2/folha-legendas.png`. Sai alguma, falta
    outra? São pontos de partida, não estilos aprovados.
17. **Desenho do fluxo de ar (`Scenes.airflow`).** À espera da resposta. (PRO S28)
18. **Endereço no fim dos vídeos:** `lotussquad.com/<braço>` ou o domínio de cada braço? As marcas já usam o primeiro
    desde 30/11, com domínio próprio só no IRISAC: confirmar que vale. (PRO S26)
74. **Onde cai o vídeo quando o caminho de saída é relativo.** Hoje parte da raiz do projeto. Passar para a pasta da peça, com
    aviso? Indicação: sim. (PRO S16)
94. **Marrom sobre o rosa.** Dois desenhos do anúncio (`scenes.css` e `flowchart.js`) escrevem em marrom `#1B1200`, e o resto da
    peça usa o preto do kit. Nos vídeos novos, trocar pelo preto? Indicação: sim.
19. **Sobretítulo da Pixel:** «Terceirização de T.I.», como no site, ou «Suporte de T.I.», como no manual? (PRO S27)

104. A cadeia de voz do anúncio vertical atrasa a voz cerca de 30 ms (1438 amostras) sem compensar; medido só com som
    sintético. Ver a cadeia em `verticalad/scripts/montagem/build.py`, perto da linha 2231.

### Clipes verticais de live

O pedido do repositório Content Creation de 22/12 está feito. Falta usar com uma live de verdade, com link autorizado: baixar só um
intervalo e arrastar a janela no celular. (PRO S37)

96. **Uma ideia dos agentes, que ele não pediu.** Importar só um trecho de um arquivo do computador, sem transcrever a live
    inteira (PRO S38). Fazer?
97. **Som do clipe feito num pedido só.** Ninguém ouviu `artifacts/melhorias-ondas/clipes-3/clipe-num-pedido.mp4` (35 s). Está bom?

## Motor de animação

O que falta: `docs/melhorias-motor-animacao.md`. Valores por marca:
`docs/identidade-animacao-lotus.md`.

### Peças e padrões

1. **Peça DataSound com dados reais.** Escolher as séries, com fonte, e aprovar a peça. (MOT S64)
2. **Peças com a voz clonada.** As do Palco preto tech com a voz pt-BR v3 esperam a aprovação
   (`artifacts\animation-f4-v3\`). Em 22/12 essa pasta não foi encontrada; só existe a `animation-f4`, de antes. Se
   ele ainda quiser essas peças, gerar de novo. (MOT S70)
3. **Uma peça por template da biblioteca.** Lousa dev, Pill na palavra-chave, Curiosidade pt-BR e Mapas só
   têm exemplo com material de demonstração; falta a peça de cada um, aprovada. (MOT S71)
4. **Tom do Sonify.** O mapeamento do tom no valor (`pitch`) foi inferido pelo nome do formato. Ouvir as
   referências e confirmar ou ajustar `minHz`, `maxHz`, `scale` e a forma de onda. (MOT S72)
5. **Margens do lint.** São uma proposta tirada de números de terceiros. Rever com prévias no celular. (MOT, «A conferir»)

### Marcas em movimento

8. **Jeito de cada marca se mover (gestos).** À espera da resposta sobre os seis vídeos. (MOT S62)
9. **Transições entre cenas.** À espera da resposta sobre as cinco. Quer uma própria por marca? (MOT S62 e S5)
10. **Lottie e fórmula.** À espera da resposta sobre os exemplos. Um arquivo Lottie real precisa ter a
    licença conferida antes. (MOT S62)
11. **Regras de marca que o documento de identidade assume**, até ele dizer outra coisa: logotipo com corte
    seco, sem animação; Rosa Destaque como cor do problema também na Lotus; título com peso 600 no motor
    (o anúncio usa 800); texto cinético até 200 px, acima do teto de 120 do manual; título em degradê
    fora; andamento da trilha de cada braço (a da Cygana pode soar como «música de elevador», que ele vetou no
    carrossel). (MOT S63)
12. **Trajetória da Lotus (2020, 2022, 2024, 2026).** Confirmar as datas antes de virar peça. (MOT S64)
13. **Arquivos que faltam:** os seis PDFs dos manuais 2027; o logotipo da Lotus Squad em vetor, sem o qual
    o fecho da Lotus não sai; a versão certa do logotipo da Cygana, AtomX, Shiva e IRISAC em cada fundo; um
    PNG aprovado, com fundo transparente, de peças da Shiva; medidas reais para os gráficos. Os manuais iriam para uma
    pasta única fora do Git, com SHA-256, citada pelos kits. (MOT S6 e S66)
14. **Conferência técnica** dos desenhos do cooler, da placa e do rack, por alguém da bancada. (MOT, «A conferir»)
15. **IRISAC na mesa da Lotus.** A mesa tem quatro abas, sem o IRISAC, por proposta do documento de identidade. Confirmar.
    (MOT S65)

### Personagens

16. **Personagens principais em pixel art.** Em 22/12: «aprovo apenas  o 1 e o 2» (bonequinho e corpo inteiro). Falta dizer
    onde usar cada um (indicação: o 2 nas salas e o 1 quando aparece pequeno) e o nome, a mania, a frase e a voz de cada
    personagem. Com os nomes, falta a busca de marca registrada. (MOT S67)
84. **Desenhos novos em pixel art.** Em 23/12: «A arte em si esta legal, mas o posicionamento das mãos está bem esquisito.
    Tipo, o braço fica grandao do nada». Os braços foram refeitos, com ombro e cotovelo: falta ele ver e aprovar
    `artifacts/melhorias-ondas/bracos-4/gestos-novos.mp4`. Nenhum vídeo
    antigo usa esses desenhos.
90. **Abraço e rosto na vista de cima.** Duas opções novas do estúdio em pixel art, em `artifacts/melhorias-ondas/motor-3/`:
    `s57-abraco-em-cima-antes-embaixo-novo.png` e `s57-rosto-na-vista-de-cima.png`. Estão boas? Nenhum vídeo antigo as usa.
89. **Cor das legendas e dos títulos dos clipes.** O amarelo pedido (`#FFD400`) sai um pouco alaranjado (255, 202, 0). Na legenda por
    palavra, que é nova, a cor já sai certa. Corrigir também as outras? Um clipe antigo exportado de novo mudaria um pouco de cor.
19. **Salas em pixel art.** Aprovadas em 22/12 (`pixel-salas-as-cinco.png` e `pixel-sala-<marca>.png`, em
    `artifacts/melhorias-2026-12/marcas/ambientes/`), com o personagem dentro. São imagens paradas.
    As salas e cenas atuais ficam guardadas: «da  pra gente  deixar como assets pra usar dps.» (MOT S68)
20. **Roupas.** Falta aprovar a polo da Lotus, com calça e sapato pretos, e a segunda roupa, de maçom (foi assim que
    «mason» foi entendido). E a do personagem novo da Shiva Labs: macacão amarelo, como está, ou jaleco branco? (MOT S67)
23. **Vídeos das histórias.** Os cinco, um por marca e ainda sem voz, foram aprovados em 22/12: «e sim aprovo os videos».
    Ficam como estão: a abertura da Shiva Labs, a placa da Lotus dentro da padaria e o logotipo da AtomX. Estão em
    `artifacts/melhorias-2026-12/historias/<marca>/<marca>-historia-v*.mp4`. Falta a voz (item 24).
24. **Vozes das histórias.** São três por vídeo, com mulheres e uma criança, e a voz clonada é uma só. Quem grava? Os
    vídeos estão no limite de 50 s: voz mais lenta que a estimativa pede corte. (MOT S69)
25. **Símbolo da Lotus em vetor.** Só há a flor em PNG (`lotus-symbol.png`). Existe o arquivo original? (MOT S6)

## Skills e contexto dos agentes

O que falta: `docs/melhorias-skills-contexto.md`.

### Decisões do usuário

1. **Cópias em `~/.codex/skills`** desatualizadas: sincronizar ou apagar.
2. **Registrar as Skills no Claude Code** (cerca de 1,6 mil tokens fixos por sessão) ou ficar só com o
   roteador do `AGENTS.md`.
3. **Testes a remover (fase J).** A lista está no plano. Indicação: não tirar nenhum, porque o ganho é de cerca de
   um minuto e cada um confere uma regra que nenhum outro confere. Nada foi apagado.
78. **Regras que passaram a valer só para a Lotus.** No máximo 2 glitches, trilha 18 dB abaixo da voz, pílula laranja proibida e
    zoom só na troca de trecho. Alguma devia valer para todo canal?
79. **Onde guardar a ficha de estilo de cada canal.** No Content Creation (em qual arquivo?) ou em `canais/` desta máquina, que o
    Git ignora. Enquanto não houver resposta, `canais/`.
4. **`check_skills.py` antes do commit.** Hoje roda só nos testes. Quer um hook? (SKI S27)

## Organização e biblioteca

O que falta: `docs/melhorias-organizacao.md`.

67. **Onde estão as trilhas.** A pasta `Clips/_trilhas`, com o `catalogo.json` que a API lê, não existe na máquina de mesa. Em
    qual notebook ela está? (ORG S20)
77. **Atualizar as outras máquinas.** O programa dos anúncios foi para `verticalad/` e a fila para `scheduler/`. Em cada máquina,
    depois de puxar, com a fila vazia e o app fechado: mover `skills/clipforge-vertical-ad/renderer/node_modules` para
    `verticalad/renderer/node_modules`, compilar a API com `dotnet build -m:2` e abrir de novo. Quando as três estiverem
    atualizadas, saem os atalhos de `skills/clipforge-vertical-ad/{scripts,covers,renderer}` e o teste deles.
68. **Arquivos que geram os cinco vídeos aprovados.** Só existem em `artifacts/melhorias-2026-12/historias/`, fora do Git. O
    repositório é público: guardar aqui, no `lotus-brain`, que é privado, ou deixar como está? (ORG)
91. **Pasta única das marcas.** Cor e fonte de cada marca ficam em quatro lugares, e agora um teste avisa quando um deles muda
    sozinho. Juntar tudo numa pasta só mexeria em 88 arquivos para ganhar pouco. Deixar como está? Indicação: sim. (ORG S12)
92. **Vermelho da Lotus no pixel art.** O estúdio usa `#C9303A`; o manual, `#BE1622`. Fica, ou os desenhos novos passam ao do
    manual? Os vídeos aprovados não mudam.

## Melhorias pedidas pelos agentes

O que atrapalhou os agentes que implementaram os planos, de 21 a 24/12, e ainda não foi resolvido. O usuário pediu para
manter aqui, com o código do plano que traz a solução. Quando uma for feita, apague aqui e lá.

### Fila e testes

45. Os testes de sequência e de montagem do anúncio são lentos, quase tudo em FFmpeg. (SKI fase J)
117. **Conferir se a fila de testes ficou mais rápida no dia a dia.** Pedido do usuário, em 24/12/2026, para não esquecer. A partir de
    26/12, com um ou dois dias de uso, comparar a espera e dizer a ele o resultado, bom ou ruim. As melhorias são de 24/12: a
    segunda rodada entra quando cabe, entregas à espera rodam juntas e o `--changed` pede a memória que usou da última vez. Antes: 109 s
    de espera média por rodada na máquina (9:35 a 15:35). Logo depois da primeira melhoria subiu para 157 s, num período curto e com os
    ensaios do agente no meio, então não serve de conclusão. Registros: `~/.cache/clipforge/run-tests/rodadas.jsonl` (espera
    total de cada rodada) e `%LOCALAPPDATA%\ClipForge\scheduler\history.jsonl` (só a da máquina). Se não melhorou, começar pela
    memória: em 254 dos 408 minutos de espera daquele dia ela estava entre os motivos.
121. **Erro de compilação em C# só aparece depois da fila.** O `run_tests.py` compila dentro da vez. Compilar antes de pedir a vez.
122. **`run_tests.py --alone` leva o arquivo compartilhado inteiro,** com os trechos de outro agente junto; falta aceitar só os
    trechos de quem pede. E sem `docs/index.html` na lista ele acusa âncora inexistente: falta um aviso.
123. **A segunda medição do teste lento engana no Node.** Ela roda o arquivo inteiro e não olha se o teste falhou: uma falha
    rápida sai como «dentro do limite» (`time_alone`). Quem mais precisa dela é o teste de retomada do render, com 14 s de 15 s.
124. **Tempo e medição na fila.** O `whisper_lock.py` não declara quantos áudios vai ouvir, e um lote longo entra na fila como
    curto. O `scheduler.py --measure` só mede com a fila parada, o que não acontece com vários agentes: falta um comando que meça
    um trabalho avulso dentro da vez dele.
119. **Estalo de 1 ms em vídeo da Edição sem música: corrigir muda o som de hoje.** O codificador AAC do FFmpeg pode criar um pico
    curto acima do teto. Com música já está corrigido (`-aac_pns 0`). Sem música, usar a mesma opção muda o arquivo de som de todo
    vídeo novo; na fala da prova o estalo não apareceu. Medir em vídeos reais e perguntar ao usuário antes de mudar.

### Estúdio em pixel art

Relatos de quem fez os cinco vídeos, em `artifacts/melhorias-2026-12/historias/relatorios/`. O estúdio está em
`pixelstudio/`, e o processo, na Skill `clipforge-story-animation`.

60. Os vídeos foram conferidos só por folhas de quadros. Em 23/12 ele abriu o da AtomX no celular («Deu boa»). Falta ver os
    outros quatro tocando.
64. O ajuste de volume por fala só foi testado com som sintético. (MOT S60)
98. **«Não pisca» (Cygana): robô leve ou médio na voz do olho?** Ele vai decidir com o pessoal. As duas versões estão em
    `artifacts/historias/cygana-sexta/entrega-v2/`, com a receita no `LEIA.md`.
99. **«Casa comigo?» (IRISAC): a versão 3 com vozes está boa?** `artifacts/melhorias-ondas/irisac-final/irisac-casa-comigo-teste-v3.mp4`.
100. **Vozes para publicar.** O áudio dos dois vídeos é do plano grátis do ElevenLabs, só para teste. Falta o usuário assinar o
    Starter, na conta que escolher; depois, gerar as falas de novo e montar as versões finais.
101. **Ouvir os temas sozinhos.** Ninguém ouviu `sons.py tema` das duas músicas. Há 20 s de cada em `artifacts/melhorias-ondas/sons-acervo/`.
102. O efeito de robô e o corte das falas são scripts da história da Cygana (`vozes/robo.py`, `vozes/cortar.py`). Levar ao estúdio
    se a voz com robô for aprovada ou outra história precisar deles.
103. **Acabamento do olho da Cygana: linha lisa ou com luz?** Os vídeos usam «com luz», escolha provisória do agente.
109. Na vertical, `Efeito('sombra_de_cima')` ignora `em=`. Corrigir muda um desenho registrado: decidir junto com o registro.
110. Na vertical, dois `Close` no mesmo plano escurecem o primeiro. Na horizontal está certo.
111. A biblioteca desenha a imagem de cada efeito só na vertical (`comandos/acervo.py` e `imagens.py`).

### Motor de animação

113. A lista de camadas de fundo que o `motion.move` recusa está escrita em TypeScript (`GROUND_ELEMENTS`, em
    `layer-hosting.ts`) e em C#. Só o lado TypeScript tem teste que compara a lista com o catálogo: um fundo novo pode ficar
    fora da lista do C# sem ninguém ver.
125. **Abrir a placa de vídeo leva 5 s por trecho de render: posso limpar uma lista do driver?** O driver da AMD anota cada
    programa que usa a placa em `HKCU\SOFTWARE\AMD\HKIDs` e relê a lista inteira toda vez. Em 24/12 havia 155 anotações, quase
    todas de navegadores de render já fechados. Custa até 1 min num vídeo de 10 min e 2 min num de 20. Indicação: sim, com cópia
    da chave antes e nenhum render rodando, medindo antes e depois. Se resolver, automatizar a limpeza.
126. **O lint da entrega roda dentro do pedido, fora da fila da máquina.** Num vídeo de 20 min pode levar muitos minutos e disputar
    a máquina com outro trabalho.
127. **Overlay:** não retoma um render interrompido e recusa a tela deitada, até a sequência da Edição comparar tamanhos.
128. **Tela da animação:** não mostra quantos quadros um render reaproveitou, embora a API devolva `resumedFrames`. E o estilo geral
    de `label` em `App.css` deixa alguns rótulos com letra de 9 px, como «Quadro» e «Repetir».
129. **`media.lottie` na vertical muda com a ordem dos quadros,** em 23 dos 210 do exemplo. Na horizontal está certo. O conserto
    muda pixels: só numa versão nova do elemento.
130. **Avisos que faltam na tela deitada:** foto em pé com `cover`, que mostra só uma faixa; e nome de uma palavra só, muito longo,
    que pode encostar no vizinho em `data.scale-compare` com cinco países.
131. O `new-template.ts` só cria template vertical.
132. `media.image`, `media.ken-burns` e `media.video` não têm quadro de referência na vertical: uma mudança no desenho passa sem aviso.

### Material de teste e ferramentas

30. Comparar vozes clonadas candidatas pelo app ainda exige trocar o arquivo de referência e reiniciar. (VOZ S2)
133. **Fim de linha misturado.** Na cópia de trabalho há arquivos em CRLF e em LF, até vizinhos, e o `sed -i` troca um pelo outro.
    Falta uma regra única em `.gitattributes`.
134. **Erros da API que não dizem a causa.** Serviço novo numa rota derruba os testes que montam a API à mão, com «The input does
    not contain any JSON tokens» (a lista de serviços está em `SequenceReviewContextTests.cs`). E a API aberta com
    `--contentRoot .` procura o manifesto da animação dentro de `bin/`; com o caminho completo funciona.

### Edição

105. `finish-video` e `finish-text` perdem o primeiro ajuste quando o mesmo trecho é ajustado duas vezes no lote sem
    simular. A solução usada no som é `currentSound`, em `frontend/src/sequenceVoice.ts`.
116. **Transparência rápida na Edição, como opção.** Decidido pelo usuário em 24/12/2026: ela é escolhida conforme a necessidade
    do roteiro, por projeto e por trecho; sem escolha, fica como hoje. Falta implementar, depois da base da Edição horizontal.
    Hoje a transparência com curva simples leva 109 s para exportar 10 s de vídeo; a máscara das curvas de ritmo, 22 s, com até
    um nível de cor de diferença em alguns quadros.
106. Na Edição, corte fora de décimo exato de segundo pula uma amostra do original (0,02 ms). Corrigir muda o som de hoje:
    decidir na etapa de J-cut e L-cut.
107. **Tratamento de voz com gravações reais.** Os pontos de partida Rua, Vento e Multidão foram acertados só com voz e ruído
    artificiais. Falta conferir com três gravações reais do usuário (rua, vento e gente em volta, de 30 a 60 s cada), que ele
    não pode fazer agora. Até lá, os valores são provisórios.
108. **«Rua», «Vento» e «Multidão» devem usar o limpador de voz?** O som do limpador na Edição foi aprovado pelo usuário em 24/12
    («Aprovada»). Os três pontos de partida continuam na redução simples, porque nem toda máquina tem o programa.
