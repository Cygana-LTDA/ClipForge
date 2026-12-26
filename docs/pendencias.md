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

Escolha criativa ou de marca (estilo, cor, texto, padrão dos vídeos novos) não é pendência daqui: o ClipForge é a ferramenta, e
quem decide é o pedido ou o repositório da marca (usuário, 24/12/2026). Aqui só entra o que falta para o sistema permitir a escolha.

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

2. **Paridade em vídeos longos.** Passou em 1 e 5 min. Faltam 30, 60 e 120 min, com o computador livre
   por cerca de 1 h 30. (PRO, «A conferir»)
4. **Tempo de um editor humano.** O registro está pronto. No próximo corte, editar pelo app com o painel
   «Tempo de edição» aberto. Na primeira abertura o app aplica as migrações que faltam, com cópia do banco antes. (PRO S3)
5. **Publicação e analytics (futuro).** OAuth fora do repositório; upload privado ou
   não listado por padrão; toda mudança com aprovação exata e leitura de volta; métrica ausente nunca é
   estimada. Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
73. **Volume da narração com várias vozes.** Fica baixo quando elas variam muito. Medir com uma narração real antes de mudar o
   som. (PRO S9)
6. **Otimização e geração visual local (futuro).** Só com ganho comprovado de qualidade ou
   produtividade, não porque a tecnologia cabe na VRAM.

Pexels e Pixabay não são usados, e a busca neles saiu do programa: o material dos vídeos é feito por nós, sem depender de fora (usuário, 24/12/2026).
O vidIQ também saiu: a pesquisa de temas é feita no navegador e registrada como tema manual, com link e data.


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

10. **Lottie e fórmula.** À espera da resposta sobre os exemplos. Um arquivo Lottie real precisa ter a
    licença conferida antes. (MOT S62)
12. **Trajetória da Lotus (2020, 2022, 2024, 2026).** Confirmar as datas antes de virar peça. (MOT S64)
13. **Arquivos que faltam:** os seis PDFs dos manuais 2027; o logotipo da Lotus Squad em vetor, sem o qual
    o fecho da Lotus não sai; a versão certa do logotipo da Cygana, AtomX, Shiva e IRISAC em cada fundo; um
    PNG aprovado, com fundo transparente, de peças da Shiva; medidas reais para os gráficos. Os manuais iriam para uma
    pasta única fora do Git, com SHA-256, citada pelos kits. (MOT S6 e S66)
14. **Conferência técnica** dos desenhos do cooler, da placa e do rack, por alguém da bancada. (MOT, «A conferir»)

### Personagens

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
    As salas e cenas atuais ficam guardadas: «da  pra gente  deixar como assets pra usar dps.»
20. **Roupas.** Falta aprovar a polo da Lotus, com calça e sapato pretos, e a segunda roupa, de maçom (foi assim que
    «mason» foi entendido). E a do personagem novo da Shiva Labs: macacão amarelo, como está, ou jaleco branco? (MOT S67)
23. **Vídeos das histórias.** Os cinco, um por marca e ainda sem voz, foram aprovados em 22/12: «e sim aprovo os videos».
    Ficam como estão: a abertura da Shiva Labs, a placa da Lotus dentro da padaria e o logotipo da AtomX. Estão em
    `artifacts/melhorias-2026-12/historias/<marca>/<marca>-historia-v*.mp4`; o que os gera, em `pixelstudio/historias/`. Falta a voz (item 24).
24. **Vozes das histórias.** São três por vídeo, com mulheres e uma criança, e a voz clonada é uma só. Quem grava? Os
    vídeos estão no limite de 50 s: voz mais lenta que a estimativa pede corte. (MOT S69)
25. **Símbolo da Lotus em vetor.** Só há a flor em PNG (`lotus-symbol.png`). Existe o arquivo original? (MOT S6)

## Skills e contexto dos agentes

O que falta: `docs/melhorias-skills-contexto.md`.

### Decisões do usuário

1. **Cópias em `~/.codex/skills`** desatualizadas: sincronizar ou apagar.
2. **Registrar as Skills no Claude Code** (cerca de 1,6 mil tokens fixos por sessão) ou ficar só com o
   roteador do `AGENTS.md`.
79. **Onde guardar a ficha de estilo de cada canal.** No Content Creation (em qual arquivo?) ou em `canais/` desta máquina, que o
    Git ignora. Enquanto não houver resposta, `canais/`.

## Organização e biblioteca

O que falta: `docs/melhorias-organizacao.md`.

67. **Onde estão as trilhas.** A pasta `Clips/_trilhas`, com o `catalogo.json` que a API lê, não existe na máquina de mesa. Em
    qual notebook ela está? (ORG S20)
77. **Atualizar as outras máquinas.** O programa dos anúncios foi para `verticalad/` e a fila para `scheduler/`. Em cada máquina,
    depois de puxar, com a fila vazia e o app fechado: mover `skills/clipforge-vertical-ad/renderer/node_modules` para
    `verticalad/renderer/node_modules`, compilar a API com `dotnet build -m:2` e abrir de novo. Quando as três estiverem
    atualizadas, saem os atalhos de `skills/clipforge-vertical-ad/{scripts,covers,renderer}` e o teste deles.

## Melhorias pedidas pelos agentes

O que atrapalhou os agentes que implementaram os planos, de 21 a 24/12, e ainda não foi resolvido. O usuário pediu para
manter aqui, com o código do plano que traz a solução. Quando uma for feita, apague aqui e lá.

### Fila e testes

45. **Testes de sequência e de montagem: o que sobrou.** Falta o desfoque em tamanho menor, que muda um pouco o tom do fundo e não
    foi aprovado. Guardar o resultado do FFmpeg e
    conferir o plano do anúncio sem gerar vídeo ficaram de fora.
117. **Conferir se a fila de testes ficou mais rápida no dia a dia.** Pedido do usuário, em 24/12/2026, para não esquecer. A partir de
    26/12, com um ou dois dias de uso, comparar a espera e dizer a ele o resultado, bom ou ruim. As melhorias são de 24/12: a
    segunda rodada entra quando cabe, entregas à espera rodam juntas e o `--changed` pede a memória que já usou. Em 25/12 entraram mais: suítes
    em partes, reserva de memória que aprende com o uso e a música do pixel art mais rápida. O número de 26/12 mede tudo junto. Antes: 109 s
    de espera média por rodada na máquina (9:35 a 15:35). Logo depois da primeira melhoria subiu para 157 s, num período curto e com os
    ensaios do agente no meio, então não serve de conclusão. Registros: `~/.cache/clipforge/run-tests/rodadas.jsonl` (espera
    total de cada rodada) e `%LOCALAPPDATA%\ClipForge\scheduler\history.jsonl` (só a da máquina). Se não melhorou, começar pela
    memória: em 254 dos 408 minutos de espera daquele dia ela estava entre os motivos. A tabela da fila real de um dia inteiro fica
    para 26/12, sempre com a mesma régua: `python scripts/queue_waits.py 2026-12-26T09:00 2026-12-26T18:00` (começo e fim). Para
    comparar, `2026-12-24T12:38 2026-12-24T20:38`, antes da segunda leva de melhorias: 597 trabalhos, espera média de 120 s e
    mediana de 8 s; os curtos, 86 e 5 s; os pedidos na tela, 58 e 0 s. Das 198 esperas de mais de 60 s, 40 tinham a memória entre os motivos.
    Falta a medida de um pedido: `vertical-ad -- -m render` declara 1.200 MiB, uma parte da suíte, pela regra dos renders focados,
    mas a memória que ele usa nunca foi registrada. Conferir na próxima vez que alguém o rodar, sem rodar só para isso.
161. **Reserva de memória que se ajusta sozinha: o que falta.** Pedido do usuário em 25/12/2026. Os scripts, as suítes de teste e a API já
    medem o que usam, reservam pelos últimos 5 picos e avisam quando passam (`docs/index.html#reserva-de-memoria`). Faltam:
    - medir, com a máquina parada, a linha de `animation-integration`: em 25/12, com o lint em quatro navegadores, ela usou
      5.116 MiB e reservava 4.160;
    - conferir a medida em trabalhos de verdade: um render e uma narração pela API, uma transcrição, um Blender e um anúncio. Os testes
      medem processos reais, mas pequenos. A linha `whisper-api` (1.050 MiB) já foi passada uma vez, com 1.596;
    - separar os renders da API em `queue_waits.py`: o histórico não leva o rótulo, então corte, carrossel, narrativa e música de anúncio
      saem numa linha só. O `job-memory.json` já guarda cada um separado.
162. **Dificuldades com o rodador e a fila, relatadas em 25/12.** Nenhuma impede o trabalho:
    - `--alone` sem `--changed` sai com erro 2 e não testa nada, sem dizer o que faltou;
    - o `--status` chama uma rodada `--alone` de «copia-1», sem dizer de qual pasta ela é;
    - o «pico de» que o rodador mostra é memória comprometida, e a reserva usa outra medida: `scripts` mostra 1.287 MiB e reserva por 277;
    - o limite de tempo de um teste soma os casos de um `[Theory]` do .NET, e isso só aparece no `--changed`;
    - `sons.py compor` ainda declara à fila o tempo e a memória de antes de 25/12, quando compor ficou três vezes mais rápido;
    - a suíte `library` lê `animation/dist`, que não vai para o Git, e falha numa worktree nova até alguém rodar a suíte `animation`. No
      `--full` ela vem antes do build: foi a única falha da rodada de 26/12, e passou sem mudar nada depois dele;
    - o `commit_paths.py` não aceita a página de arquitetura inteira: ela só entra por `--take`, mesmo quando só um agente a mudou;
    - `whisper_lock.py -- powershell Wait-Process` ensina à reserva a memória de quem só espera, não a do Whisper;
    - em Edição, a voz já limpa no cache não avisa a reserva, porque a conta da memória nunca incluiu o limpador.
157. **Exportar muitos cortes gasta memória demais.** Vale para a vertical e para o QC: a exportação deitada longa já sai em
    pedaços. O FFmpeg abre todos os trechos da sequência de uma vez, e cada um guarda quadros
    até a sua hora: 50 cortes simples de um original em 1080p usaram 3,5 GB, e em 4K passam de 4,4 GB (a conta dá 7,4 GB; num 4K de
    celular, em HEVC de 10 bits, uns 12 GB). A fila já espera a memória certa, mas num notebook ou com outro programa aberto pode faltar.
    Cada transição abre o original mais uma vez, e o comando do Windows aceita umas 170 entradas: pela conta, 85 cortes com transição em
    todos já passam do limite numa rodada só. Com desfoque e janela que anda em 4K, o FFmpeg compromete até 18 GB e usa 6,5, e a fila não
    conta o comprometido. A medição da voz também abre até 100 trechos de uma vez, fora da conta.
    Estudar abrir cada trecho só na sua hora, ou desenhar em partes, sem mudar a imagem. (`SequenceRenderPlan`)
119. **Estalo de 1 ms em vídeo da Edição sem música: corrigir muda o som de hoje.** O codificador AAC do FFmpeg pode criar um pico
    curto acima do teto. Com música já está corrigido (`-aac_pns 0`). Sem música, usar a mesma opção muda o arquivo de som de todo
    vídeo novo; na fala da prova o estalo não apareceu. Medir em vídeos reais e perguntar ao usuário antes de mudar.

### Estúdio em pixel art

Relatos de quem fez os cinco vídeos, em `artifacts/melhorias-2026-12/historias/relatorios/`. O estúdio está em
`pixelstudio/`, e o processo, na Skill `clipforge-story-animation`.


### Motor de animação

140. **Canal novo sem marca e voz em português sem placa.** Todo kit visual é de uma marca, e criar um exige código. E a API só
    oferece, em português, vozes que usam a placa de vídeo: falta o Kokoro em português.
    Caminho previsto: o projeto descreve o kit num arquivo (cores, fontes, logo), com um kit neutro de partida. Em 25/12/2026 o
    usuário deixou para a próxima etapa.
    Já se sabe: a lista de marcas do Cenário 3D tem de ser igual às pastas de kits do anúncio (`scene3d/tests/test_registry.py`), então
    uma pasta nova ali quebra o teste; as vozes `pm_alex` e `pf_dora` já rodaram no teste de vozes, com o mesmo arquivo que a API
    confere; e a API precisa aceitar `pf_`/`pm_` e o idioma `pt-br`. Os pesos do Kokoro não estão em `models/kokoro`, então a voz padrão
    em inglês também não roda no app. Os dois arquivos certos, com o SHA-256 esperado, estão em `artifacts/milestone-0/models/kokoro`
    do checkout principal: basta passá-los ao `scripts/setup-narration.ps1`, sem baixar nada.
159. **Movimento na tela: o que ainda é na aba JSON.** No Studio da animação já se arrastam a curva, os pontos e o caminho. Repetição,
    tremor, a fonte de um vínculo e o `id` de um nó do caminho ainda se escrevem na aba JSON. Passar por um ponto do meio sem parar
    pede calcular a curva à mão: a tela não faz essa conta.
### Material de teste e ferramentas

30. Comparar vozes clonadas candidatas pelo app ainda exige trocar o arquivo de referência e reiniciar. (VOZ S2)
133. **Fim de linha misturado.** Na cópia de trabalho há arquivos em CRLF e em LF, até vizinhos, e o `sed -i` troca um pelo outro.
    Falta uma regra única em `.gitattributes`.

### Edição

135. **Edição na tela deitada: falta o resto.** O QC da sequência inteira ainda é uma rodada só do FFmpeg: gasta muita memória
    em vídeo longo e não roda com cerca de 170 cortes ou mais (cada transição conta como um corte). Até lá, confira em janelas (`startFrame` e `endFrame`).
    As capacidades ainda não dizem se o original do projeto pede a escolha de `original` (a tela só pergunta depois da recusa).
    Os pontos de partida e os limites de `personFraming` não vêm nas capacidades: a tela repete os de `SequenceHorizontalPerson`.
137. **Repetição e tremor na Edição valem só na imagem do trecho.** Falta em título, cor, transparência e enquadramento na fonte;
    os números são escritos pelo agente, sem campo na tela. Os avisos de luz da animação (vermelho, piscar longo e listras)
    também não olham os vídeos da Edição.
141. **Rota no mapa: o que falta.** A API já recusa a rota que cruza a borda no mundo inteiro ou com `centerLongitude`.
    Parada fora do mapa, e cruzamento com `focus` sem `centerLongitude`, só o lint e o render recusam: levar isso à API pede
    as projeções e o atlas de países em C#, ou a API chamar o programa em Node ao validar.
154. **Grupo e vínculo: o que falta.** A Edição não tem grupo nem vínculo: título, imagem e trecho se movem cada um por si.
155. **Padrões: o que falta.** O `motion.pattern` não repete a `ui.progress-bar`: as cópias dividiriam o mesmo recorte interno, e
    a barra precisa antes de uma versão com um recorte para cada cópia. E a Edição não tem padrões.
156. **Celular em faixa cheia de cor, no vertical.** O MP4 vertical da Edição sai na faixa do original (`yuvj420p`, 0 a 255). A marca está
    certa, mas o programa que a ignora mostra o contraste errado. O deitado já converte ([regra](index.html#faixa-de-cor)). Fazer o mesmo no
    vertical muda uma exportação refeita: o arquivo passa a sair em 16 a 235 e os quadros não saem idênticos, com diferença de cor
    pequena em quem lê a marca e contraste diferente em quem a ignora. Os MP4s já feitos não mudam.
158. **Achar a pessoa sozinho falha em gravação real.** Num vídeo de cozinha, sem região marcada, o detector não soube quem seguir em
    40 de 79 leituras (mãos e braços à mostra, rosto de lado). Com a região marcada, não perdeu nenhuma. A região vale para um item
    por pedido, então a câmera não é calculada junto quando a tomada tem corte. Faltam um detector melhor e uma região por item.
160. **O som entrar antes da imagem ou continuar depois dela (J-cut e L-cut), com passagem suave.** Pedido do usuário; em 25/12/2026 ele
    deixou para a próxima etapa. Na Edição, cada emenda ganha dois campos, quanto o som entra antes da imagem e quanto continua depois
    dela, e mais um para a passagem suave entre dois sons. Tudo opcional e desligado: sem os campos, o som sai idêntico ao de hoje.
    - Sem material gravado antes ou depois do corte, recusa com mensagem clara.
    - Pronto quando 0,3 s e 0,6 s saem no quadro certo, sem repetir fala, sem estalo e sem buraco de volume, em −14 LUFS e até −1,5 dBTP.
    - No fim, antes e depois para o usuário ouvir: a aprovação do som é dele. O item 106 se decide junto.
106. Na Edição, corte fora de décimo exato de segundo pula uma amostra do original (0,02 ms). Corrigir muda o som de hoje:
    decidir na etapa de J-cut e L-cut.
107. **Tratamento de voz com gravações reais.** Os pontos de partida Rua, Vento e Multidão foram acertados só com voz e ruído
    artificiais. Falta conferir com três gravações reais do usuário (rua, vento e gente em volta, de 30 a 60 s cada), que ele
    não pode fazer agora. Até lá, os valores são provisórios.
108. **«Rua», «Vento» e «Multidão» devem usar o limpador de voz?** O som do limpador na Edição foi aprovado pelo usuário em 24/12
    («Aprovada»). Os três pontos de partida continuam na redução simples, porque nem toda máquina tem o programa.
