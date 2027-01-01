# Pendências

Lista curta do que espera uma decisão, um material ou uma conferência do usuário, e dos itens abertos
que não cabem num plano. O trabalho maior está nos planos `docs/planos/melhorias-*.md`,
na seção «Itens em aberto» de cada um: eles guardam só o que falta. O código entre parênteses aponta a linha do plano:
MOT é o do motor, C3D o do Cenário 3D, VOZ o da voz, COR o da correção de cor e AUD o do áudio. Os planos de produção, de Skills, de organização e de
modularidade acabaram em 01/01/2027, e o que sobrou deles está aqui. Quando uma pendência for resolvida, apague o item no
mesmo commit; o histórico fica no Git. A numeração não é refeita, porque código e testes citam alguns
itens pelo número.

Material enviado e ainda sem resposta aparece como «à espera da resposta»: não conta como aprovado.
As imagens e os vídeos citados ficam em `artifacts/`, fora do Git.

Decisão sobre peça já feita e trabalho em outro lugar ficam no fim, em [Peças prontas e fora do repositório](#peças-prontas-e-fora-do-repositório).

Escolha criativa ou de marca (estilo, cor, texto, padrão dos vídeos novos) não é pendência daqui: o ClipForge é a ferramenta, e
quem decide é o pedido ou o repositório da marca (usuário, 24/12/2026). Aqui só entra o que falta para o sistema permitir a escolha.

Quem lê com o Markdown formatado vê a numeração seguida, sem os saltos. Ao responder, vale citar o nome do item.

## Cenário 3D

O que falta: `docs/planos/melhorias-cenario-3d.md`. Uso: Skill `clipforge-scene3d`.

### Sem depender do usuário

1. **Cenários a partir de roteiros.** Existem três salas-base. Os outros kits entram quando uma pauta
   pedir. (C3D S17)
2. **Medições do agendador com trabalho real.** Os renders narrativo, de revisão e de remix foram
   medidos com mídia sintética, e o Whisper `medium`, com 168 s de fala sintética. Conferir com um
   trabalho real da API, que pode subir a RAM. Cada trabalho já se mede sozinho: basta usar e olhar o `job-memory.json` do agendador.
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

O que falta, causas medidas e correções A1 a A7: `docs/planos/melhorias-voz-clonada.md`. O que gravar:
`voices/pt-BR/roteiro/roteiro-gravacao-voz-2026-12.md`, só nesta máquina (o usuário disse que esse roteiro está errado: não usar até ele corrigir). As ferramentas:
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

### Produção narrativa

2. **Paridade em vídeos longos.** Passou em 1 e 5 min. Faltam 30, 60 e 120 min, com o computador livre
   por cerca de 1 h 30: `CLIPFORGE_NARRATIVE_PARITY_MINUTES` e `CLIPFORGE_NARRATIVE_PARITY_OUT`, com
   `run_tests.py api -- --filter FullyQualifiedName~NarrativeParity`.
4. **Tempo de um editor humano.** O registro está pronto. No próximo corte, editar pelo app com o painel
   «Tempo de edição» aberto. Na primeira abertura o app aplica as migrações que faltam, com cópia do banco antes. Só se a
   medição mostrar que importa: contar o fim da sessão e o tempo de ver o original, e gravar quem criou o corte (a tela ou um script).
5. **Publicação e analytics (futuro).** OAuth fora do repositório; upload privado ou
   não listado por padrão; toda mudança com aprovação exata e leitura de volta; métrica ausente nunca é
   estimada. Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
73. **Volume da narração com várias vozes.** Fica baixo quando elas variam muito. Medir com uma narração real antes de mudar o
   som: numa fixture saiu −19,5 LUFS em 1 min, para um alvo de −16. Duas passadas resolvem. (`NarrativeRenderer.cs`)
311. **Narrativa com música: o fim pode sair mudo (não provado).** A música abaixa na voz com `sidechaincompress`, sem a proteção que o anúncio tem
    para o fim do arquivo. Conferir: 20 renders e medir os últimos 0,3 s. (`NarrativeRenderer.cs`)
312. **Caches de modelo.** Falta decidir por quanto tempo guardar, e limpar com confirmação.
6. **Otimização e geração visual local (futuro).** Só com ganho comprovado de qualidade ou
   produtividade, não porque a tecnologia cabe na VRAM.
313. **Nunca conferido de verdade:** quem fala no vídeo, numa gravação com duas vozes (janela de 0,6 s, contraste de 10 dB e limiar de 3 dB foram escolhidos
    sem ela; `speakers.py`); o painel «Tempo de edição» na timeline narrativa e num corte promovido; `captions.joinShort`; o aviso de sapato perdido; o
    limitador com fala; a escolha de aparência nos candidatos e o aviso de pico na tela de volume.

Pexels e Pixabay não são usados, e a busca neles saiu do programa: o material dos vídeos é feito por nós, sem depender de fora (usuário, 24/12/2026).
O vidIQ também saiu: a pesquisa de temas é feita no navegador e registrada como tema manual, com link e data. O MediaPipe não entra: o pacote envia
métricas de uso ao Google (usuário, 24/12/2026).

### Clipes verticais de live

O pedido do repositório Content Creation de 22/12 está feito. Falta usar com uma live de verdade, com link autorizado: baixar só um
intervalo de 60 a 90 s e ver se o arquivo começa no segundo pedido, arrastar a janela com o dedo no celular e ler o motivo da espera nas telas da sequência.

96. **Uma ideia dos agentes, que ele não pediu.** Importar só um trecho de um arquivo do computador, sem transcrever a live
    inteira, com a transcrição só dele. Fazer? (`LocalSourceImporter.cs`, `TranscriptionAudioCache.cs`)
97. **Som do clipe feito num pedido só.** Ninguém ouviu `artifacts/melhorias-ondas/clipes-3/clipe-num-pedido.mp4` (35 s). Está bom?
286. **Nomes do vídeo e «ouvir de novo» na tela (o usuário disse sim em 01/01/2027; falta fazer).** A transcrição já aceita os nomes do vídeo e refaz só um trecho com um modelo
    maior, mas só pela API (`docs/index.html#transcricao`). Na tela faltam o campo de nomes, o botão para ouvir de novo um trecho, a contagem de palavras
    antes e depois, e o aviso de que já há uma transcrição em andamento.
287. **Transcrição: o que falta.** Fala baixa, que o detector de voz não ouve, continua com a legenda adiantada («Because», no Beast Games). Os nomes
    alongam a transcrição em perto de metade. Falta conferir num vídeo em português, num episódio inteiro e numa live de horas.

290. **Mapa de planos e aviso de rosto coberto: o que falta.** Numa panorâmica rápida a janela proposta pode perder a pessoa e cortar o rosto; a frase
    diz em quantos quadros ele foi achado, mas não avisa que foi cortado. O aviso de texto sobre rosto olha poucos quadros, e o relatório `qc` não o faz.
    Falta conferir com vídeo deitado, HDR e de celular com quadros irregulares.

## Áudio

O que vem primeiro, e por quê: `docs/planos/melhorias-audio.md`. A pesquisa inteira, com 477 itens, está em `docs/planos/audio/`: nada nela foi
descartado, e cada item entra conforme a necessidade (usuário, 28/12/2026). O som já mora num módulo só (`docs/index.html#audio`); nenhuma função nova
foi construída.

### Decisões do usuário

268. **Pastas de som fora do Git.** O vídeo do HD, a demonstração do gato e «lugar da voz» já acabaram? Nelas os programas ainda chamam o endereço antigo.
    Se uma for reaberta: `from som import …` vira `from audio.oficina import B, C, P, notas`, e `comandos/voz.py mixar` vira `python -m audio mixar`.
277. **Doze diferenças de som entre os módulos.** Igualar muda o som, então cada uma ficou como estava. O usuário ouve, decide, e diz se vale só para vídeo
    novo. As de volume se decidem na 269.
    - Volume e pico: alvo de −16 na narrativa, na narração e na Edição em pé, e −14 no resto; teto de −1 na animação, perto de −1 no carrossel e −1,5 no
      resto; o atraso do limitador sem compensação; e o gerador de música, que mede força média e não volume percebido.
    - Voz e música: a voz sai 30 ms atrasada no anúncio sem `voiceSync`; a receita da voz é fixa no anúncio e ajustável na Edição; a música desce pelas
      palavras (Edição, animação), pelo volume da voz (anúncio) ou pelo tempo da fala (pixel art), e abre para a voz em 2.000 ou 2.100 Hz.
    - Efeitos e gravação: efeito no centro sai 3 dB mais baixo no anúncio; há duas tabelas de salas com nomes iguais; uns arredondam e outros cortam a
      fração ao gravar; e a proteção contra estalo do AAC (`-aac_pns 0`) só existe na Edição com música e numa história.

### As próximas, nesta ordem

269. **Volume final igual em todo vídeo,** com o arquivo pronto medido. Muda o som de vídeo novo: o usuário ouve antes. Resolve a 119. (AUD S3)
270. **Versões de som num comando, e trocar só o som.** Resolve a 258. (AUD S4)
271. **Ouvir no Acervo antes de escolher.** (AUD S5)
272. **Efeito sonoro na hora certa** na animação, na Edição e no carrossel. Resolve a parte de som da 190. (AUD S6)
273. **Som antes ou depois da imagem, na Edição:** é a 160, junto com a 106. (AUD S7)
274. **Música do tamanho do vídeo** na Edição e no carrossel. (AUD S8)

### Esperam um vídeo que precise

275. **Sete funções com o sinal que chama cada uma:** origem da música, juntar câmeras pelo som, voz difícil no anúncio, som de lugar e silêncio, vídeo
    contínuo (254), como sai no celular e corte na batida. (AUD S11 a S17)
276. **O resto da pesquisa.** Quando um pedido precisar, procurar em `docs/planos/audio/pesquisa.html` e passar o item para o plano.

## Motor de animação

O que falta: `docs/planos/melhorias-motor-animacao.md`. Valores por marca:
`docs/planos/identidade-animacao-lotus.md`.

### Peças e padrões

4. **Tom do Sonify.** O mapeamento do tom no valor (`pitch`) foi inferido pelo nome do formato. Ouvir as
   referências e confirmar ou ajustar `minHz`, `maxHz`, `scale` e a forma de onda. (MOT S72)
5. **Margens do lint.** São uma proposta tirada de números de terceiros. Rever com prévias no celular. (MOT, «A conferir»)

### Marcas em movimento

10. **Lottie e fórmula.** À espera da resposta sobre os exemplos. Um arquivo Lottie real precisa ter a
    licença conferida antes. (MOT S62)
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

## Correção de cor

O que falta no plano, com o caminho técnico: `docs/planos/melhorias-cor.md`. Onde fica cada função na tela: `docs/index.html#cor-funcoes`. As
imagens citadas estão em `artifacts/cor-2026-12/entregas/`. O visual da cor foi aprovado em 27/12/2026.

«Nível» é um passo de cor numa escala de 255, do preto ao branco. Até 2, quase ninguém vê a diferença.

### Sem depender do usuário

**No vídeo e na prévia**

217. **Faixa de cor treme um pouco no quase preto.** Quando a cor é aplicada só numa faixa de tom, as partes quase pretas podem piscar até 2
    níveis entre um quadro e outro. O conserto já medido enfraquece a correção na pele escura, e por isso não foi feito. Fazer: outro caminho
    que poupe a pele escura, provado nela. (`GradeMasks`, parte `range`; COR S17)
198. **Limites da cor automática.** Ela propõe pouco de propósito, e a pessoa decide. Mas ainda:
    - avisa do contraste em excesso, da marca que pega movimento e da cor que estoura, mas não corrige nenhum dos três;
    - ao igualar sem marcar as peles, a imagem pode ficar mais parecida e o rosto, pior;
    - ao igualar, não devolve a sombra que a gravação perdeu: para antes, com aviso, em vez de trocá-la por cinza;
    - não conta a cor da sequência inteira, o halo nem o grão, e avisa.

    Uma cena toda azulada também não é corrigida, porque pode ser luz escolhida: marque algo branco. Fazer: sugerir as peles pelo detector de
    rosto que já existe. (COR S8)
203. **Máscaras: olhe antes de confiar.** A máscara de pele pode pegar cabelo ou madeira de cor parecida: use «Ver a máscara». Ao seguir um
    rosto, dois casos só foram testados com um rosto de mentira: trecho com mais de 30 segundos e rosto coberto por muito tempo enquanto o
    programa procura para trás. Fazer: repetir os dois numa gravação real. (O segundo mudou no commit `74a95077` e não foi visto de novo; COR,
    «A conferir»)
199. **Cores quase puras saem um pouco diferentes da conta.** Até 20 a 23 níveis em «Sombras e luzes tingidas» e «Azul-esverdeado e laranja», e
    até 9 numa curva quase vertical. A tela e o vídeo mostram a mesma cor, então não há surpresa ao exportar. Só mexer se aparecer num
    vídeo real. (COR S9)
283. **Seguir o rosto sem perceber o erro.** Em 30/12, a janela pegou um reflexo no chão, e em outra vez largou o rosto no meio do trecho e parou no fundo.
    O programa contou o rosto como visto em todas as leituras, então a tela só pode pedir para conferir. Falta ele notar a troca e o salto.
200. **HDR: a prévia e a luz muito forte.** A prévia pode errar até 7 níveis em poucos pontos; o vídeo sai certo. Luz gravada acima do branco
    normal do arquivo vira branco nos dois. Nenhuma gravação medida tinha essa luz. (COR S10)

**No anúncio vertical**

193. **O anúncio recusa halo, grão e máscara.** Máscara é a cor aplicada só numa parte da imagem. O aviso aparece ao montar. Fazer quando um
    anúncio pedir. (COR S3)
195. **A pessoa recortada sai um pouco mais escura que a tomada, no anúncio.** É 1,16 nível, em gravação comum. Consertar obriga a refazer os
    recortes guardados. Fazer junto com a próxima mudança do recorte. (COR S5)

**Tempo, memória e disco**

196. **Exportação mais lenta com cor.** A meta era perder no máximo 20%. Um corte HDR (a imagem de luz mais forte dos celulares) de 3 s já fica
    nos 20%. Ainda passam: a cor que muda ao longo do trecho (29%) e muitos cortes HDR curtos (43% em vinte cortes de um terço de segundo).
    Fazer: ler a tabela de cor uma vez por vídeo; hoje é uma vez por trecho. (COR S6)

**Mensagens, números e arquivos**

238. **Duas sobras pequenas da cor.**
    - A vírgula nos números foi testada no Chrome, em português e em inglês. Falta testar no Firefox.
    - Com dois ClipForge abertos sobre os mesmos dados, se um travar enquanto mexe nas LUTs ou nos estilos salvos, o outro pode esperar até
      5 segundos ao abrir essa lista. No uso normal há um só. (`ColorTurn`, em `ColorLibrary.cs`)

**O que falta experimentar**

204. **Funciona nos testes, mas ninguém viu:**
    - um anúncio inteiro com Log ou com cor que muda, a capa de um anúncio com HDR de celular ou Log, e a sala 3D com a cor nova;
    - o aviso de que a gravação do anúncio parece Log, com uma gravação Log de verdade;
    - halo e grão numa gravação HDR ou Log pela tela, e o grão em movimento, que só foi visto parado;
    - o painel com um leitor de tela de verdade;
    - o giro novo de tom (28/12) numa gravação real, e um ajuste de cor só de um trecho num anúncio de verdade. Um azul puro, de logotipo ou LED, girado
      para o ciano sai menos vivo que antes. Imagens de teste: `artifacts/pendencias-2026-12-28/cor/`;
    - cancelar a medida da cor automática no meio da leitura.

    (COR, «A conferir»)

### Materiais que faltam para conferir

Um trecho de 10 segundos basta em cada caso.

212. **Gravações em Log:** Apple Log, V-Log (Panasonic), C-Log (Canon), D-Log (DJI), F-Log2 (Fujifilm) e Blackmagic. A conversão existe, feita com os
    números dos fabricantes, mas nunca viu um arquivo real dessas câmeras. Se um dia usar uma, compare o resultado antes de entregar.
    ARRI e Sony já foram conferidas.
213. **HDR com gente.** Um vídeo de iPhone ou de outro celular em HDR, com um rosto. Os que vimos não tinham pessoa. Falta também um HDR do tipo
    PQ que informe a luz máxima.
214. **Duas câmeras na mesma cena,** com a cor errada em uma delas e gente se mexendo. «Igualar» e «Acertar a pele» só foram provados com imagens
    paradas da ARRI, também entre dois projetos: o erro de branco foi simulado, e a referência em HDR foi feita a partir de uma delas.
215. **Os notebooks.** Abrir a Edição em cada um, entrar na área «Cor», mexer num controle e dizer se a imagem acompanha a mão. Só o
    computador de mesa foi medido.

## Skills e contexto dos agentes

### Decisões do usuário

79. **Onde guardar a ficha de estilo de cada canal.** No Content Creation (em qual arquivo?) ou em `canais/` desta máquina, que o
    Git ignora. Enquanto não houver resposta, `canais/`.

### A conferir com trabalho real

314. **Skill que cria não fixa estilo** (usuário, 22/12/2026: «As skills nesse repo só devem auxiliar o uso do sistema, nada além disso»). Na Skill criativa
    nova ou alterada, dois pedidos bem diferentes, a agentes sem contexto, têm de dar resultados diferentes.
315. **Fila e máquina.** Nunca conferidos: o limite de 15 min do `--measure`; o teto de RAM com o Blender; Ctrl+C do `run_tests.py` num console de verdade;
    desligar a máquina com a fila ocupada; dois benchmarks na mesma trava morta; o E2E do agendador (`CLIPFORGE_SCHEDULER_E2E=1`); e a memória do Cycles
    numa sala pequena, numa no limite e num N7 longo.

## Organização e biblioteca

67. **Onde estão as trilhas.** A pasta `Clips/_trilhas`, com o `catalogo.json` que a API lê, não existe na máquina de mesa. Em
    qual notebook ela está? Falta também o clima e o canal de cada trilha no catálogo, para a biblioteca filtrar por eles.
77. **Atualizar as outras máquinas.** O programa dos anúncios foi para `verticalad/` e a fila para `scheduler/`. Em cada
    máquina, depois de puxar, com a fila vazia e o app fechado: mover `skills/clipforge-vertical-ad/renderer/node_modules`
    para `verticalad/renderer/node_modules`, rodar `npm install --prefix carousel`, compilar a API com `dotnet build -m:2` e
    abrir de novo. Quando as três estiverem atualizadas, saem os atalhos de
    `skills/clipforge-vertical-ad/{scripts,covers,renderer}` e o teste deles.

## Modularidade e tempo de manutenção

O que ainda deixa o ClipForge lento de mexer. Vem do levantamento pedido pelo usuário em 26/12/2026. A maior parte foi corrigida no mesmo dia, e
aqui ficou só o que falta. Nenhum item muda vídeo pronto. O relatório com as provas fica só nesta máquina, em
`artifacts/modularidade-2026-12/relatorio.html`; o número entre parênteses é o do item lá. Fila, avisos e atalhos antigos têm item próprio (77,
117, 163, 169). Os consertos da auditoria de 28/12/2026 estão feitos: `python scripts/boundaries.py` recusa ligação nova (`docs/index.html#arquitetura-fronteiras`).

**Não desfazer nem arrumar por estética,** pelo que a auditoria mediu: separar de vez o anúncio e o 3D; mover o leitor do `edit.json` (`adlib.py`); separar a Cor
da Edição; juntar as cores das marcas numa pasta só (usuário, 24/12); e igualar qualquer coisa que mude imagem ou som.

### Para uma próxima rodada

231. **Mudar a Edição, a animação ou uma peça comum roda todos os testes do programa central.** Oito pastas já chamam só os seus
    (`API_FOLDERS`, em `scripts/suite_map.py`). As outras não: os testes da Edição, que levam a maior parte do tempo, alcançam 245 dos 307 arquivos do programa.
    Fazer: primeiro diminuir essas ligações. Não apagar testes de vídeo. (item 8)

### Quando alguém mexer ali

316. **Medição do Blender fora da regra.** `scene3d/bench` chama o `blender.exe` direto, e o `AGENTS.md` só aceita pelo `scene3d.render`. Escrever a exceção
    ou mudar a medição.
317. **Guardador repetido na produção narrativa.** `MutateAsync` aparece em sete serviços (roteiro, pesquisa, plano, linha do tempo e outros), e a regra do `Idempotency-Key`, em 19 arquivos. Mexe em transação do
    banco e nenhum defeito foi achado: juntar só quando alguém for trabalhar ali.
242. **Pastas da tela: o que sobrou.** Os arquivos já estão em pastas por assunto (`docs/index.html#tela-pastas`).
    - Os testes da tela continuam todos numa pasta só, porque o mapa de testes cita sete deles pelo caminho. (`frontend/tests`, `scripts/suite_map.py`)
    - Uma parte registrada sozinha pode não compilar, e o registro aceita. (`commit_paths.py`)
243. **Sete arquivos grandes para dividir só quando alguém já for mexer neles** (usuário, 27/12/2026). Funcionam e não têm pressa. O relatório fica só
    nesta máquina, em `artifacts/modularidade-2026-12/arquivos-grandes.md`.
    - Tela de editar animação: um bloco de cerca de 520 linhas junta abrir, desfazer, conferir, salvar e desenhar. É a que mais merece, mas nenhum
      teste abre essa tela: criar um antes. (`AnimationWorkspace.tsx`)
    - Render da animação e download do YouTube: vistos só por cima. Ler antes de decidir se vale. (`AnimationRendering.cs`, `YoutubeDownloadService.cs`)
    - Testes da API: sete assuntos num arquivo só; separar por assunto. (`CoreTests.cs`)
    - Roteiro de corte em papel: leitura, cálculo e desenho juntos. (`paperedit.py`)
    - Quem fala no vídeo: a função principal calcula e imprime o relatório junto. (`speakers.py`)
    - Uma cena da animação: uma função de 561 linhas, que dá para partir em etapas. (`handoff/logic.ts`, `handoffModel`)

## API local

Os itens 291 a 297 e o 300 foram feitos em 01/01/2027: [a API](index.html#api), [os erros](index.html#api-erros) e [quem pode mudar dados](index.html#api-origem).
O porquê de cada um: <https://claude.ai/artifact/W4UuVFbWg7QJpqXeCizvLk>.

### Decisões do usuário

322. **Quem pode gravar uma aprovação.** As 11 rotas que gravam a decisão de uma pessoa (pauta, briefing, dossiê, roteiro, narração, imagem, vídeo final e
    textos de publicação) só recusam o agente que se declara em `actor`. Quem não manda `actor` passa como pessoa. Já era assim antes deste trabalho; a frase
    de cada rota agora diz que agente não deve chamar. Caminhos: exigir `actor` em toda decisão, ou aceitar decisão só vinda da tela. Mudar?

### Sem pressa

298. **Lista de projetos em páginas.** `GET /api/projects` traz todos os projetos com todos os clipes. Fazer quando a tela ficar lenta, medindo antes.
299. **Avisar o progresso em vez de a tela perguntar.** Várias telas perguntam de tempos em tempos se o trabalho acabou, e só a Animação e a
    revisão da Edição têm `/wait`. Se incomodar, o servidor avisa por eventos (SSE), ainda dentro do HTTP.
323. **Envio interrompido pela queda da API.** Se ela cai no meio de um envio, sobra `data/projects/envio-….parcial`, que pode ter até 10 GB. Nenhum projeto é
    afetado. Falta apagar na abertura só o que nenhum programa aberto está usando. (`ProjectUpload.cs`)
324. **Dois ClipForge abertos: o que ainda só se protege dentro de um programa.** O `project.json` da animação e do carrossel, as decisões da escuta do anúncio e
    os pedidos de transcrição e de download. Com nome temporário fixo: `TranscriptionAudioCache` e `SequencePieces`. A trava pronta é `Services/Base/FolderTurn.cs`.
325. **API: miudezas.**
    - Ainda sai texto em inglês em `performance-imports`, no detalhe de um JSON de candidatos inválido e, na tela de importar, quando a API está fora do ar.
    - Um formulário de envio cortado no meio dá 500.
    - Disco cheio na hora de gravar no banco ainda sai como falha da API, sem dizer o motivo. No envio do vídeo já diz. (`FullDisk.cs`)
    - A frase da rota não diz o cabeçalho `Idempotency-Key`, o campo `file` do carrossel nem os valores de `profile` do render da animação; estão nas Skills.
    - Na Edição, quase todo 404 sai como `sequence_item_not_found`: separar pede exceções com código nos serviços.
    - Depois que o original é liberado, o envio repetido é comparado só pelo nome do arquivo.
326. **O carrossel só tem três letras** (Arial, Exo 2 e Urbanist), nenhuma com serifa ou arredondada, e a área segura do quadrado não está definida. Apareceu em
    01/01/2027, na prova das Skills, com um escritório de advocacia e um canal infantil. (`MotionDocument.cs`: `FontFamilies`)

## Remendos: trocar pela solução da causa

Levantamento de 01/01/2027, a pedido do usuário («Talvez tenhae ses tipos de remendo pelo sistema»): 51 suspeitos lidos no código e no histórico, 35 descartados, 7 que já
estavam aqui e estes nove, do mais caro ao mais barato. A lista inteira, com o que parecia remendo e está certo, fica só nesta máquina, em `artifacts/remendos-2027-01/remendos.md`.
Resolvem-se juntos: 329, 335 e 336 (a recusa passa a levar código); 331 e 333 (o trabalho diz o seu estado, com uma mudança só no banco). O 330 é a mesma ideia na fila, em entrega separada.

328. **O mapa dos testes é uma lista à mão do que o programa já sabe calcular.** Quem muda um arquivo precisa dizer, à mão, que testes ele chama. Ao
    lado há testes que calculam a mesma lista lendo o código, e só servem para reprovar quem esqueceu de copiar. Custou 70 mudanças no mapa em seis
    dias (26/12 a 01/01), 44 delas de trabalho de outro assunto (a divisão é pelo título do commit), 18 consertos, e outras 24 mudanças antes, quando
    ele morava no `run_tests.py`. Um agente espera o outro por causa dele. Fazer: o rodador faz a conta, e o mapa guarda só o que é decisão (o que
    chamar sempre, o que ficou de fora por medida). Começar pela API: a conta leva menos de um segundo e já cobre as oito pastas de hoje sem faltar
    nenhum teste. Outras oito pastas, que hoje chamam os 806 testes, chamariam de 43 a 159, mais os de sempre. Depois: som, anúncio e rodador. Risco
    médio: um teste que ninguém chama passa em silêncio, então rodar a conta e a lista lado a lado antes de trocar. Completa a 231, a 241 e a 242.
    (`scripts/suite_map.py`: `API_FOLDERS`, `API_ROUTES_READERS`, `AUDIO_TESTS`, `AD_SUBJECTS`, `AD_BUILD_FILES`, `RUNNER_PARTS`; a conta:
    `scripts/tests/test_api_folders.py`, `test_suite_map.py`, `test_ad_subjects.py`, `test_testrunner_parts.py`)
329. **A tela da Edição traduz a mensagem do servidor procurando palavras nela.** O servidor recusa com uma frase para programas, e a tela tem 62
    padrões de texto para adivinhar qual recusa foi. Na Cor isso já foi trocado por código e dados em 26/12 (`48f6c580`); três dias depois o mesmo
    jeito voltou para o resto da Edição (`bf263330`), com dois consertos no mesmo dia, porque a troca escondia defeito do arquivo da pessoa. O teste
    que protege isso lê o código do servidor e precisou de um remendo hoje, para pular a descrição das rotas. Fazer: levar para o resto da Edição o
    que a Cor já usa (`EditRefusal`: código e valores junto da recusa), por assunto, e apagar cada padrão que ficar sem uso. Mensagem sem código
    continua passando como veio. Grande, mas em partes; risco baixo. (`plainReason.ts`, `plainReason.test.ts`, `EditRefusal.cs`, `Core/Editing`,
    `Services/Editing`)
330. **O motivo da espera na fila é descoberto lendo a frase.** A fila sabe se falta memória, processador ou a vez. Ela escreve uma frase, e três
    lugares leem a frase de volta: a fila em Python, a fila em C# e a tela. Cada palavra mudada na frase pode calar os três. Custou quatro mudanças no
    leitor da tela, uma delas conserto (dizia «em uso» do que só estava reservado). E já ficou para trás: «um trabalho com a máquina inteira» existe
    na fila, e a tela não o conhece, então diz só «Esperando a vez». Fazer: a fila guarda o motivo como dado (código e números) ao lado da frase, num
    campo novo que a versão antiga ignora. Tamanho médio; risco médio, porque a fila está viva e é de todos. (`scheduler/scheduler.py`: `WAIT_KEYS`;
    `MachineScheduler.cs`: `WaitKeys`; `JobWaitReasons.cs`: `Friendly`)
331. **O estado do corte é uma cópia do estado do trabalho.** Cada corte guarda o seu «na fila», «gerando» e «pronto», e alguém tem de lembrar de
    copiar. Três consertos: corte cancelado preso na fila para sempre (`f1c9ceb7`), cancelar um render antigo mudava o corte novo (`b3d3599f`), pedir
    de novo (`6e566daa`), e uma limpeza na abertura só para soltar os presos. As palavras também diferem: a lista de projetos procura «running», que
    corte nenhum tem (o dele é «rendering»), e desde 05/12 não diz «Renderizando» durante o render, só na fila. Fazer: o estado sai do último trabalho
    daquele corte; o corte guarda só o vídeo que tem. Antes disso, o conserto da palavra é de uma linha. Médio; risco médio, por causa dos bancos
    antigos. (`ClipRenderJob.cs`, `ClipProductionService.cs`, `EditRevisionService.cs`, `ProjectLibrary.tsx`)
332. **Trocar um arquivo pequeno sem ninguém ler pela metade tem dezenas de cópias.** O Windows recusa a troca enquanto alguém lê. Uma cópia boa
    espera e tenta de novo; achei 6 que esperam e 47 trocas que não esperam (contagem por programa; li 8: 7 sem espera e a da Cor protegida por uma
    vez própria; nem todas têm leitor ao mesmo tempo). O mesmo defeito foi consertado de novo em lugares diferentes: cinco consertos, entre eles a
    volta sem fim na pasta sem permissão, no anúncio em 27/12 e na fila e na voz em 28/12. Hoje três desses arquivos foram mexidos (Radar, referências
    e lotes de download) e seguiram com a cópia sem espera. Fazer: C# usa `JsonFile` e Python usa `media/safe_write.py`; o conferidor de ligações
    recusa uma troca nova fora deles. A fila e a narração ficam com a sua, por serem separadas. Médio, em partes; risco baixo. Ajuda a 324.
    (`JsonFile.cs`, `media/safe_write.py`, `RadarStore.cs`, `RadarReferenceService.cs`, `DownloadBatchService.cs`, `YtDlpHealth.cs`,
    `scene3d/render/pipeline.py`, `scripts/testrunner/`)
333. **«Foi cancelado e está parando» só existe como uma frase.** O trabalho cancelado continua «em andamento» até o programa dele fechar. O único
    sinal é a mensagem ser igual a «Cancelamento solicitado.». Por isso a API compara a frase, a narração adivinha pelo botão de gerar, e as outras
    telas não sabem. Custou hoje três commits e 26 arquivos só no primeiro. Pela leitura, se o programa for derrubado nesse meio-tempo, a abertura
    seguinte troca a frase e roda de novo o que a pessoa cancelou (concluído, não testado). Fazer: gravar a hora do pedido de cancelar no trabalho,
    devolver isso na API, cancelar na abertura o que já estava pedido, e a tela mostrar «Cancelando» em todo lugar. Médio: uma coluna nova no banco,
    com a cópia de segurança de sempre. Risco baixo a médio. (`JobQueue.cs`, `JobRequests.cs`, `Entities.cs`: `Job`, `JobDto`;
    `ProductionNarrationPanel.tsx`: `stopping`)
334. **A lista dos programas de vídeo que acompanham o aplicativo é escrita à mão em três lugares.** O detector de rosto e o recorte da pessoa são
    copiados arquivo por arquivo. A mesma lista está no projeto, no código e no mapa dos testes. Custou oito mudanças desde 23/12 e um defeito: o
    detector da versão publicada parou porque faltou um arquivo (`0f2233f0`). Fazer: copiar a pasta inteira e ler os nomes dela; só o que entra na
    identidade do resultado guardado fica escolhido. Pequeno; risco baixo (um resultado guardado pode ser refeito uma vez). (`ClipForge.Api.csproj`,
    `SequencePerson.cs`: `Files`, `SequenceReframingRenderer.cs`: `DetectorFiles`, `suite_map.py`: `PERSON_FILES`)
335. **O código do «não existe» sai da frase.** Seis frases, de cerca de quarenta, viram código por comparação de texto; as outras levam o código da
    rota. A frase estava copiada em 23 arquivos, e juntar custou 42 arquivos hoje. Nenhuma tela usa esses seis códigos ainda, então o dano de não
    fazer nada é pequeno. Juntar as frases foi melhora de verdade, mas a causa ficou: o aviso de «não existe» não carrega o código. Fazer: uma exceção
    com código, lançada por quem procurou. Inclui o caso igual do corpo que não é JSON (`ApiPipeline.cs`, `NeedsJson`). Pequeno a médio; risco baixo.
    Completa a linha da 325 sobre `sequence_item_not_found`. (`NotFoundSentences.cs`, `ApiError.cs`: `Missing`)
336. **O motivo de a música do anúncio não ficar pronta é reconhecido por três pedaços de frase.** O resto do anúncio já usa código. Nenhum defeito
    achado. Fazer: o trabalho guarda o código da falha. Pequeno, risco baixo. O mesmo jeito aparece uma vez na base de voz («formato desconhecido»).
    (`plainAdReason.ts`: `plainAdFailure`; `VerticalAdMusicService.cs`; `voicebase/coverage.py`: `validate`)

## Melhorias pedidas pelos agentes

O que atrapalhou os agentes que implementaram os planos, de 21 a 24/12, e ainda não foi resolvido. O usuário pediu para
manter aqui, com o código do plano que traz a solução. Quando uma for feita, apague aqui e lá.

Os itens 163 a 190 vêm das cinco peças produzidas em 26/12/2026 (Pill, Curiosidade, DataSound, Lotus na horizontal e uma cena em
pixel art), a pedido do usuário. Nenhuma dificuldade impediu uma peça. «Conferido» quer dizer que a linha foi vista no código; o resto é
relato de quem produziu.

### Narração e legenda

163. **Frase de até três palavras ainda sai errada às vezes.** O `narrative.json` já diz onde quebrar e quanto esperar, o programa avisa o trecho
    (`speech-check.json`) e a tela deixa voltar a uma tomada anterior ou gerar outra com semente. Mas a frase curta sozinha entre duas
    pausas continua errada: 0 de 3 na prova de 28/12, com `voxcpm2:designed-ptbr`. Juntar a frase à vizinha resolve; falta uma saída para
    quando ela precisa ficar sozinha.
248. **Narração: o que sobrou da legenda e da conferência.** Medido em 28/12. Nada impede uma entrega.
    - Cada revisão transcreve a narração inteira de novo, mesmo quando só um trecho mudou, e a conferência soma de 20 a 40 s por minuto de fala.
      Quando a primeira passada sai com um tempo inválido, vem outra sem lote, que levou 73 s em 67 s de fala.
    - Se a voz foge muito do roteiro, a transcrição com pista demora mais: de 109 para 354 s em 45 s de fala.
    - Sem pista, o Whisper às vezes inventa ou perde uma palavra, e o aviso é falso: quem decide é quem ouve.
    - A tela diz quando a fala não foi conferida, mas não lista os trechos para ouvir. O `composer.py` lista.
    - `fromWord` e `toWord` de um intervalo sem palavra nenhuma não dão aviso, e uma faixa da cor do destaque esconde o destaque.

### Fila e testes

327. **A validação completa refaz o que já passou** (usuário, 01/01/2027: «tem que usar se não for afetar encontrar algum problema, pra acelerar o processo de testes e nao
    refazer o que ja foi feito»). O `--full` só reaproveita uma suíte se nenhum arquivo do repositório mudou. Fazer: partir da última completa que passou e rodar só
    as suítes que o mapa (`CHANGE_RULES` e `RENDER_SUITE_RULES`) diz que as mudanças desde então alcançam, dizendo quais ficaram de fora e de quando é o resultado delas.
    Um arquivo que nenhuma regra conhece, ou uma mudança no rodador ou no mapa, roda tudo. Neste pacote a conta foi feita à mão: 4 suítes de 24. (`kept_results.py`)
288. **Trabalho pequeno com a memória cheia (o usuário disse sim em 01/01/2027; falta fazer).** Com a memória no limite, a fila segura até um trabalho de 50 MiB, e a prévia de um clipe espera o
    jogo fechar. Proposta: deixar passar um por vez, de até 256 MiB, se sobrar ao menos 1 GB livre. Muda a regra para a máquina toda.
45. **Testes de sequência e de montagem: o que sobrou.** Falta o desfoque em tamanho menor, que muda um pouco o tom do fundo e não
    foi aprovado. Guardar o resultado do FFmpeg e
    conferir o plano do anúncio sem gerar vídeo ficaram de fora.
117. **Memória do teste de anúncio que gera vídeo.** A fila ficou mais rápida, e o usuário já sabe (27/12). Falta uma medida: `vertical-ad -- -m render`
    declara 1.200 MiB, uma parte da suíte, pela regra dos renders focados, mas a memória que ele usa nunca foi registrada. Conferir na próxima
    vez que alguém o rodar, sem rodar só para isso. Para comparar a espera de dois dias: `python scripts/queue_waits.py COMEÇO FIM`.
161. **Reserva de memória que se ajusta sozinha: o que falta.** Pedido do usuário em 25/12/2026. Os scripts, as suítes de teste e a API já
    medem o que usam, reservam pelos últimos 5 picos e avisam quando passam (`docs/index.html#reserva-de-memoria`). A reserva para em uma vez e
    meia a linha da tabela. Quem usa mais termina normalmente, mas a máquina pode ficar sem memória com outro trabalho junto. Faltam:
    - `vertical-ad` com arquivos escolhidos: usou até 2.151 MiB com 1.800 reservados, já no teto. Rever a linha;
    - a etapa `compose` do anúncio: usou 2.030 MiB com 1.254 reservados, uma vez só. As duas seguintes ficaram abaixo de 1.250. Medir de novo
      antes de mexer na linha;
    - conferir a medida num trabalho de verdade do Blender;
    - separar os renders da API em `queue_waits.py`: o histórico não leva o rótulo, então corte, carrossel, narrativa e música de anúncio
      saem numa linha só. O `job-memory.json` já guarda cada um separado.
201. **Testes perto do limite de tempo.** Podem reprovar na validação completa sem defeito nenhum, quando a máquina está cheia, e não se achou
    preparação para cortar neles:
    - `ReframingPreservesHistorical…` (1,7 s) e `TheOldControlsCount…` (2,0 s), com limite de 3 s: o que pesa é a partida do .NET;
    - o desenho de uma gravação HDR leva 9 s em dois casos, com limite de 15.
241. **Proteções dos testes: o que elas não pegam.** São as que evitam a fila parada de 26/12:
    - uma pasta com o rodador antigo não espera a validação completa e não grava a causa da falha. Passa quando a pasta receber a versão nova;
    - o teste lento é cobrado de quem o criou. Se outra linha de trabalho nesta máquina já tem aquele commit, só a validação completa cobra;
    - a conferência do mapa de testes não vê quem lê uma pasta inteira (`test_map_reads.py`);
    - a que segura a cor separada do resto não vê chamadas encadeadas, sem variável no meio (`ColorBoundaryTests`);
    - todo agente precisa mexer no mapa de testes, e um espera o outro (`scripts/suite_map.py`);
    - teste sem fim para em 10 minutos, ou em 30 se for `render`. Só os programas do tipo `script` seguem sem prazo;
    - o aviso de testes novos soma 69 s de entregas já aceitas depois de 24/12: refazer a lista. (`scripts/test-time/existing.json`)
    - os limites do sinal que diz se cabe mais um agente vieram de um dia só. A partir de 02/01/2027, com uma semana de registro, refazer a conta.
      (`scripts/agent_folder.py`)
169. **Trabalho curto preso atrás de longo, com várias produções ao mesmo tempo.** Em 26/12: 7 s de trabalho esperaram 12 min, 1 min esperou 14 e
    20 s esperaram 5 min 31 s. A voz já declara quanto deve levar, e a espera aparece no comando com o motivo. Falta:
    - a transcrição reserva 84% do processador e em 28/12 esperou mais de 20 min atrás de testes;
    - desenho em navegador, sem placa, não tem linha própria: a mais parecida reserva 86% do processador e o trabalho usou 8%. Falta também
      declarar processador e memória medidos na chamada;
    - no `dev_server.py api`, a porta fica no fim de uma saída longa de migrações.
119. **Estalo de 1 ms em vídeo da Edição sem música: corrigir muda o som de hoje.** O codificador AAC do FFmpeg pode criar um pico
    curto acima do teto. Com música já está corrigido (`-aac_pns 0`). Sem música, usar a mesma opção muda o arquivo de som de todo
    vídeo novo; na fala da prova o estalo não apareceu. Medir em vídeos reais e perguntar ao usuário antes de mudar.
    O `python -m audio mixar` também não usa a opção: nele, som igual nos dois lados sai com até −23 dB de diferença, contra −44 com ela.

### Estúdio em pixel art

Relatos de quem fez os cinco vídeos, em `artifacts/melhorias-2026-12/historias/relatorios/`. O estúdio está em
`pixelstudio/`, e o processo, na Skill `clipforge-story-animation`.

183. **Corpo, mãos e roupa: o que falta.** Pede o olho do usuário em cada desenho:
    - mão de perto por juntas, com pose livre: o estúdio só tem poses junto ao rosto, e `mao_solta` desenha uma por vez;
    - troca de duas mãos para uma sem que um braço suma de um quadro para o outro;
    - roupa comprida que se dobra no chão quando a pessoa agacha;
    - close em outros ângulos: hoje, só de frente e de perfil.
246. **Opções novas para ver quando quiser.** Nascem desligadas, e nenhum vídeo antigo as usa: a sombra projetada, a luz do rosto vinda de baixo ou da
    direita (`Close(luz_de=...)`) e a boca nítida em rosto pequeno (`boca_nitida=True`), que em alguns tamanhos parece bigode. Com a luz de baixo, a
    mão na frente do rosto segue com a luz comum. O movimento só foi visto em folhas de quadros. Imagens: `artifacts/pendencias-2026-12-28/pixel/`.
188. **Acervo: o que falta.** A voz projetada em português é masculina (`appsettings.json`), e história com mulher fica sem voz (veja o item 24). A
    biblioteca não tem o tipo «técnica», que só aparece no `acervo.py`. A conta que projeta a sombra está em dois lugares: `acervo/objetos/sombra_com_forma.py`
    e `motor/sombra_.py`.
251. **«Como funciona um HD?»: conferência técnica.** O vídeo está aprovado, mas o desenho saiu de pesquisa. Falta alguém da bancada olhar um HD de mesa aberto e dizer se
    batem o número de bobinas (9) e de polos do ímã (12), o ímã em volta das bobinas, as medidas do eixo e do braço e o descanso na rampa. Melhor antes de publicar: se algo
    mudar, muda em `pixelstudio/acervo/objetos/hd_aberto.py`, e o vídeo é refeito.
252. **«Como funciona um HD?»: ver num celular de verdade.** A leitura das etiquetas em tamanho real e o som no alto-falante só foram medidos no computador.

As de 253 a 266 vieram de «Como funciona um HD?», o primeiro vídeo só de objeto. O usuário mandou anotar todas em 28/12/2026. O relato, com o custo de
cada uma, está em `artifacts/historias/shiva-hd-por-dentro/dificuldades-e-melhorias.md`, na mesma ordem de valor.

253. **Conferir o MP4 pronto num comando só.** O `confere` olha gente, fala e letra de placa. Falta receber o MP4 e uma lista de tempos e medir entradas fora da
    batida, emenda do fim com o começo, trecho parado, tremor de câmera e atraso entre som e imagem, dizendo também o que não conferiu.
254. **Vídeo contínuo, que emenda no começo.** O jeito manual está no `pixelstudio/README.md`. Falta o estúdio fazer sozinho: `Video.continuo(...)`, com câmera e efeitos
    que não recomeçam a cada plano, e `volta=True` em `audio/compor/partitura.py`, com a cauda do fim passando para o começo.
256. **Placa, painel e etiqueta: o que falta.** Já existem em `acervo/efeitos/explica.py`. Falta a etiqueta receber o nome da peça e achar sozinha um ponto visível dela,
    e o conjunto funcionar na horizontal.
257. **Fato técnico conferido antes do desenho.** A Skill pede fatos com fonte só em caso real ou curiosidade. Levar para todo vídeo que explica: tabela de fatos no
    passo do roteiro, com fonte e situação, e nada de folha de modelo enquanto um fato que muda o desenho estiver sem fonte.
258. **Versões de som num comando só.** Receber o vídeo mudo e as trilhas, igualar o volume, copiar a imagem sem codificar de novo e gravar a tabela de sincronia.
259. **Guia de vídeo só de objeto.** A Skill aceita história sem fala, mas o resto trata de elenco, boca e legenda. Referência curta: o que ler, o que pular, fundo
    vazio (`S.ceu`, que não está no README), grupos com nome, `estado` e câmera.
260. **Ver um objeto sozinho e desmontado.** `folha_objeto <lugar> giro=... estado=...` e uma vista explodida que diga quanto de cada peça fica à vista.
261. **Giro rápido e batida entre dois quadros.** Uma ajuda `giro(rpm)`, que devolva ângulo e borrão e avise quando a marca cai sempre nos mesmos lugares. Escrever em
    «Tempo», no README, que as marcas de 0,25 e 0,75 s aparecem 16,7 ms depois da batida.
262. **Cor fora da paleta e texto onde a rede social tampa.** `paleta=` e `faixa_segura=` como opções do vídeo, com aviso no `confere`, e também aviso de etiqueta sobre a
    própria peça.
263. **Alternativas sem apagar a versão mostrada.** `versao=` em `quadro`, `quadros` e `previa`, e `previa 26.5 29` dando a volta em vídeo que emenda.
264. **Erros que dizem o que fazer.** Hoje saem `'prata' is not in list` (rampa registrada fora do lugar), `unexpected keyword argument 'u'` no letreiro e
    `No module named 'fonte'` (faltou importar `estudio` antes).
265. **Matérias foscas e efeitos em fundo claro.** O fio de cabelo e os estilhaços com contorno já estão no acervo. Faltam uma folha de matérias (metal, borracha, cabelo,
    papel) e o contorno como opção nos outros efeitos.
266. **Miudezas do estúdio:**
    - `silencio` cala planos inteiros: aceitar início e duração;
    - o detector de estalos acusou o começo normal de notas graves: dizer qual instrumento causou;
    - «LABS» some no logotipo da Shiva com menos de 96 pixels: versão para tela pequena, aprovada pela marca;
    - conferir se o cache nota mudança num módulo do próprio vídeo, sem precisar de ajuda;
    - o pedido só começar com os anexos citados já na pasta.

### Motor de animação

174. **O guia da Lotus se contradiz.** `lotus.guide.ts`, linhas 21, 27 e 30, conflita com outras regras do projeto: voz do usuário, legenda e
    logotipo montado. Depende do usuário dizer qual vale.
175. **Vídeo horizontal: faltam elementos.** Cenas em perspectiva, telas de aparelho, janela e terminal e o personagem só aceitam o vertical. A peça
    horizontal usou placas verticais.
179. **O kit `atomx` não tem cores `data.*`.** Um gráfico com essa marca precisa das cores escolhidas pelo usuário.
190. **Faixas no degradê, efeitos sonoros e ilustração.**
    - O brilho padrão da Lotus ganha faixas no MP4. O granulado de 0,03 a 0,10 foi testado e não resolve; um brilho de até 0,06 de força ou 400 px
      de raio quase não mostra faixa. O lint avisa quando o documento passa do brilho da marca. Mudar o padrão é decisão do usuário
      (folha em `artifacts/pendencias-2026-12-28/motor/190-faixas-do-degrade-no-mp4.png`, só nesta máquina).
    - Efeitos sonoros continuam faltando no documento, e uma peça ficou sem os dela. (MOT S18)
    - O motor não gera ilustração: as imagens de fundo de duas peças foram desenhadas em código, fora dele.
249. **Exemplos do motor que reprovam no lint.** `caption-ground-demo`, `horizontal-base-demo` e `parts-demo` têm erro de contraste ou de área segura
    (28/12, origem não investigada). Consertar o exemplo ou dizer nele por que está assim.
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
250. **Duplicar cena com camadas ligadas.** No Studio, a cópia ganha camadas com `id` novo, mas as ligações continuam apontando para as da cena
    original (`layerRef` e vínculo de movimento), e a revisão é recusada até alguém corrigir na aba JSON. Já era assim antes de 28/12.

### Material de teste e ferramentas

30. Comparar vozes clonadas candidatas pelo app ainda exige trocar o arquivo de referência: falta escolher a referência em cada pedido. (VOZ S2)

### Edição

137. **Repetição e tremor na Edição valem só na imagem do trecho.** Falta em título, cor, transparência e enquadramento na fonte;
    os números são escritos pelo agente, sem campo na tela. Os avisos de luz da animação (vermelho, piscar longo e listras)
    também não olham os vídeos da Edição.
141. **Rota no mapa: o que falta.** A API já recusa a rota que cruza a borda no mundo inteiro ou com `centerLongitude`.
    Parada fora do mapa, e cruzamento com `focus` sem `centerLongitude`, só o lint e o render recusam: levar isso à API pede
    as projeções e o atlas de países em C#, ou a API chamar o programa em Node ao validar.
282. **Logo com fundo transparente por cima do vídeo (decisão do usuário).** Hoje a exportação ignora a transparência: aparece a cor guardada embaixo dela, muitas
    vezes um retângulo preto ou branco, e o palco mostra o mesmo. Só o fundo desfocado a usa. Respeitá-la pede mudar `OverlayBroll` e o palco, e muda a exportação refeita
    de versões que já têm essas imagens: passar a respeitar, ou oferecer como opção.
281. **Legenda ao esticar, em dois casos raros.** Depois de mudar o tempo de uma legenda até a borda do trecho, ou de corrigi-la com menos palavras e refazer,
    a palavra cortada pela borda pode voltar como foi dita ou ficar sem legenda. (`SequenceCaptionRest.cs`: `Merge` e `Fill`)
284. **Vídeo de série e filme repete quadros (usuário, 01/01/2027: pôr nas pendências).** A Edição exporta sempre a 30 quadros por segundo. Num original de
    23,976, comum em série, filme e TV, um quadro em cada cinco sai repetido, e um movimento lento de câmera pode ficar menos suave. Som, corte, janela e
    legenda continuam certos, e original de 30 ou 60 não tem isso. Exportar na cadência do original é reforma grande: o documento salvo guarda posições em
    quadros de 30, e mudam o contrato, a prévia (27 arquivos de `frontend/src/sequence`), os gráficos do motor, que só existem a 30, o B-roll, o
    reenquadramento e as variantes. Retomar se um clipe desses parecer travado. (`SequenceDocument.cs`: `FrameRate`)
289. **Legenda ao esticar: `breakBefore` fora do trecho.** Uma palavra pedida para começar bloco, e que está fora do trecho na hora do pedido, não é lembrada
    quando o trecho é esticado até ela. (`SequenceCaptionRest.cs`)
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
106. Na Edição, corte fora de décimo exato de segundo pula uma amostra do original (0,02 ms). O «Novo corte» também cria cortes assim. Corrigir muda o som de hoje:
    decidir na etapa de J-cut e L-cut.
107. **Tratamento de voz com gravações reais.** Os pontos de partida Rua, Vento e Multidão foram acertados só com voz e ruído
    artificiais. Falta conferir com três gravações reais do usuário (rua, vento e gente em volta, de 30 a 60 s cada), que ele
    não pode fazer agora. Até lá, os valores são provisórios.
108. **«Rua», «Vento» e «Multidão» devem usar o limpador de voz?** O som do limpador na Edição foi aprovado pelo usuário em 24/12
    («Aprovada»). Os três pontos de partida continuam na redução simples, porque nem toda máquina tem o programa.

## Peças prontas e fora do repositório

Decisão ou conferência do usuário sobre peça já feita, e trabalho em outro lugar.

318. **Peças de anúncio.**
    - `003 - O notebook esquenta só na cama (teste trilha).mp4`, da Shiva Labs, saiu com uma faixa que não foi a escolhida. Manter ou apagar? Em 22/12 não foi
      achado nesta máquina.
    - Ouvir antes de publicar, pela fila `review/listen.json`: Pixel 002 R4 («foi até» × «Até»); AtomX D («bio» ouvido como «Vue»); bordas de corte perto de voz
      baixa (AtomX H início, Cygana R4 fim e R5 início, Pixel R2 fim e R4 início, Shiva 001 R4 fim); Shiva 001, «continua/continuar» e «pra/para a»; Shiva teste
      002, «usa assim?».
    - Capa do anúncio da Pixel em 1,6 s: cai numa animação de entrada. Escolher outro instante.
    - Publicação do anúncio da Pixel: a oferta venceu em 19/12, e falta confirmar a autorização de imagem. Sem as duas, não publicar.
319. **Aceite das pessoas retratadas** em pixel art, para o desenho e para as falas, antes de publicar.
320. **Repositório privado.** O usuário quer privado, e hoje ele é público. Quem administra a organização no GitHub troca. Até lá, foto e nome de pessoa não
    entram no Git.
321. **Fora daqui:** uma lista com título e uma linha de cada roteiro da equipe (`lotus-brain`), e o ícone do site da Lotus, que ainda é o padrão do Laravel.
