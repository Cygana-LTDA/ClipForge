# Pendências

Lista curta do que espera uma decisão, um material ou uma conferência do usuário, e dos itens abertos
que não cabem num plano. O trabalho a fazer está nos planos `docs/melhorias-*.md`,
na seção «Itens em aberto» de cada um: eles guardam só o que falta. O código entre parênteses aponta a linha do plano:
MOT é o do motor, SKI o de Skills e contexto, C3D o do Cenário 3D, PRO o de produção, VOZ o da voz, COR o da correção de cor
e ORG o da organização e biblioteca. Quando uma pendência for resolvida, apague o item no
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

O que falta no plano, com o caminho técnico: `docs/melhorias-cor.md`. Onde fica cada função na tela: `docs/index.html#cor-funcoes`. As
imagens citadas estão em `artifacts/cor-2026-12/entregas/`. As perguntas para você estão juntas, em «Decisões do usuário», logo abaixo da
lista de trabalho.

«Nível» é um passo de cor numa escala de 255, do preto ao branco. Até 2, quase ninguém vê a diferença.

### Sem depender do usuário

**No vídeo e na prévia**

216. **Girar muito o tom de uma cor viva pode estourar.** Em «Mudar o tom de uma cor», um giro grande (perto do limite de 60 graus) leva a cor
    para fora do que a tela mostra, e ela vira uma mancha chapada, sem aviso. Com pouco giro não acontece. O conserto foi medido em 26/12 e não
    foi feito: mudaria também cores que hoje não estouram, até 59 níveis, e a aparência de estilos já salvos. Fazer: uma versão nova da conta,
    usada só em ajuste novo, para os salvos ficarem como estão. (`hueHue` em `AdjustLayer`; o erro chega a 197 níveis com 60°; COR S16)
217. **Faixa de cor treme um pouco no quase preto.** Quando a cor é aplicada só numa faixa de tom, as partes quase pretas podem piscar até 2
    níveis entre um quadro e outro. O conserto já medido enfraquece a correção na pele escura, e por isso não foi feito. Fazer: outro caminho
    que poupe a pele escura, provado nela. (`GradeMasks`, parte `range`; COR S17)
198. **Limites da cor automática.** Ela propõe pouco de propósito, e a pessoa decide. Mas ainda:
    - não corrige contraste em excesso;
    - ao igualar, funciona mal quando a pessoa se mexe para dentro ou para fora da marca;
    - ao igualar sem marcar as peles, a imagem pode ficar mais parecida e o rosto, pior;
    - ao igualar, uma cor forte ainda pode estourar um pouco mais que na referência, sem aviso: aconteceu em 5 de 320 propostas de teste;
    - ao igualar, não devolve a sombra que a gravação perdeu: para antes, com aviso, em vez de trocá-la por cinza;
    - não conta a cor da sequência inteira, o halo nem o grão, e avisa.

    Uma cena toda azulada também não é corrigida, porque pode ser luz escolhida: marque algo branco. Fazer: medir o contraste, avisar quando a
    marca pega movimento e quando uma cor estoura. (COR S8)
203. **Máscaras: olhe antes de confiar.** A máscara de pele pode pegar cabelo ou madeira de cor parecida: use «Ver a máscara». Ao seguir um
    rosto, dois casos só foram testados com um rosto de mentira: trecho com mais de 30 segundos e rosto coberto por muito tempo enquanto o
    programa procura para trás. Fazer: repetir os dois numa gravação real. (O segundo mudou no commit `74a95077` e não foi visto de novo; COR,
    «A conferir»)
199. **Cores quase puras saem um pouco diferentes da conta.** Até 20 a 23 níveis em «Sombras e luzes tingidas» e «Azul-esverdeado e laranja», e
    até 9 numa curva quase vertical. A tela e o vídeo mostram a mesma cor, então não há surpresa ao exportar. Só mexer se aparecer num
    vídeo real. (COR S9)
200. **HDR: a prévia e a luz muito forte.** A prévia pode errar até 7 níveis em poucos pontos; o vídeo sai certo. Luz gravada acima do branco
    normal do arquivo vira branco nos dois. Nenhuma gravação medida tinha essa luz. (COR S10)

**No anúncio vertical**

192. **No anúncio, a cor vale para o vídeo inteiro.** Percebe-se quando uma tomada sai diferente das outras: a revisão mostra os números que a
    aproximariam, mas não há onde aplicá-los só nela. Fazer: um ajuste por tomada. (COR S2)
193. **O anúncio recusa halo, grão e máscara.** Máscara é a cor aplicada só numa parte da imagem. O aviso aparece ao montar. Fazer quando um
    anúncio pedir. (COR S3)
195. **A pessoa recortada sai um pouco mais escura que a tomada, no anúncio.** É 1,16 nível, em gravação comum. Consertar obriga a refazer os
    recortes guardados. Fazer junto com a próxima mudança do recorte. (COR S5)

**Tempo, memória e disco**

196. **Exportação mais lenta com cor.** A meta era perder no máximo 20%. A conversão de HDR (a imagem de luz mais forte dos celulares) deixa um
    corte curto 24% mais lento e, com cor que muda ao longo do trecho, 61%. Em 4K, a cor que muda custa de 20% a 23%. Fazer: ler uma vez
    só a tabela de cor que hoje é lida de novo em cada trecho. (COR S6)
197. **Muita memória em 4K.** Doze trechos com cor que muda usam de 7,5 a 9 GB; com halo, 5,7 GB. Num computador com pouca memória, a exportação
    espera na fila. A saída é a mesma do item 157. (COR S7)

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
    - cancelar a medida da cor automática no meio da leitura.

    (COR, «A conferir»)

### Decisões do usuário

205. **As entregas de cor estão aprovadas?** Nada foi aprovado ainda. Em `artifacts/cor-2026-12/entregas/`, comece por `estilos/`, `prova-real/`
    (câmeras de verdade), `duas-gravacoes/`, `mascaras/`, `halo-grao/` e `anuncio/`. As telas estão em `tela/`.
    - Opções: aprovar tudo, aprovar por pasta ou dizer o que mudar.
    - Recomendação: responder por pasta. Em `prova-real/01`, veja a pele clara: ela sai com 20% a 35% mais cor que na conversão da
      fabricante, a ARRI.
206. **Corrigir a mudança de cor na abertura também nos anúncios de visual antigo?** Quando a tomada se junta à abertura preta, a cor muda em média
    1,6 nível, e até 22 numa cor viva. Com a cor nova isso já não acontece.
    - Opções: corrigir em todos ou deixar o visual antigo como está.
    - Recomendação: deixar como está. Um anúncio já aprovado sairia um pouco diferente se fosse refeito. Os vídeos prontos não mudam em nenhum dos
      casos. (COR S14)
207. **Guardar ou apagar as gravações baixadas para os testes?** São 773 MB numa pasta temporária, que o Windows pode limpar, e cinco arquivos na sua
    pasta Downloads, 609 MB: quatro imagens da ARRI e um vídeo da Sony. As licenças não deixam publicar.
    - Opções: guardar tudo numa pasta fixa fora do projeto, guardar só o principal ou apagar tudo.
    - Recomendação: guardar numa pasta fixa até a cor ser aprovada, porque servem para repetir a prova, e depois apagar.
209. **Duas funções ficaram mais simples que nos programas grandes. Está bom assim?** «HDR Grading» ajusta uma gravação HDR, mas o vídeo sai em cor
    comum. «Node-based Grading» é uma lista de camadas, e não um desenho de caixas ligadas.
    - Opções: ficar assim ou pedir a versão completa de uma delas, ou das duas.
    - Recomendação: ficar assim. A primeira pediria uma tela HDR para você aprovar; a segunda mudaria o jeito de usar, e não a cor do vídeo.
208. **Autorizar o download do OpenColorIO?** É um programa livre de cor, de cerca de 4 MB. Serviria só para conferir as contas nos testes; os vídeos
    não dependem dele.
    - Opções: autorizar ou dispensar.
    - Recomendação: dispensar por agora. As conversões já foram conferidas com gravações reais da ARRI e da Sony.
210. **Podemos tirar da sua lista de funcionalidades as funções de cor que ficaram prontas?** Em
    `docs/funcionalidades_edicao_casos_de_uso.md`, as seções 10 e 11 ainda trazem as 45 como faltando, seis delas com «Cobertura parcial». A
    regra da lista manda tirar o que terminou. O arquivo é seu e não foi mexido.
    - Opções: nós tiramos as prontas, nós só corrigimos as marcas ou você mesmo mexe.
    - Recomendação: tirarmos as prontas depois da sua resposta ao item 205. As duas do item 209 ficam na lista se você quiser as versões completas.
211. **Podemos apagar o arquivo vazio `nul`** da pasta principal do projeto? Foi criado em 26/12 às 11h45, e não se sabe por qual programa.
    - Opções: apagar ou deixar.
    - Recomendação: apagar. Ele está vazio, e o nome atrapalha alguns programas do Windows.

### Materiais que faltam para conferir

Um trecho de 10 segundos basta em cada caso.

212. **Gravações em Log:** Apple Log, V-Log (Panasonic), C-Log (Canon), D-Log (DJI), F-Log2 (Fujifilm) e Blackmagic. A conversão existe, feita com os
    números dos fabricantes, mas nunca viu um arquivo real dessas câmeras. Se um dia usar uma, compare o resultado antes de entregar.
    ARRI e Sony já foram conferidas.
213. **HDR com gente.** Um vídeo de iPhone ou de outro celular em HDR, com um rosto. Os que vimos não tinham pessoa. Falta também um HDR do tipo
    PQ que informe a luz máxima.
214. **Duas câmeras na mesma cena,** com a cor errada em uma delas e gente se mexendo. «Igualar» e «Acertar a pele» só foram provados com imagens
    paradas da ARRI, também entre dois projetos: o erro de branco foi simulado, e a referência em HDR foi feita a partir de uma delas.
215. **Os notebooks.** Abrir a Edição em cada um, entrar em «Montagem», «Cor», mexer num controle e dizer se a imagem acompanha a mão. Só o
    computador de mesa foi medido.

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

## Modularidade e tempo de manutenção

O que ainda deixa o ClipForge lento de mexer. Vem do levantamento pedido pelo usuário em 26/12/2026. A maior parte foi corrigida no mesmo dia, e
aqui ficou só o que falta. Nenhum item muda vídeo pronto. O relatório com as provas fica só nesta máquina, em
`artifacts/modularidade-2026-12/relatorio.html`; o número entre parênteses é o do item lá. Fila, avisos e atalhos antigos têm item próprio (77,
117, 162, 163, 169).

### Para uma próxima rodada

230. **O programa que roda os testes ainda é grande demais.** O mapa de testes já saiu para um arquivo próprio, mas ele continua com cerca de 3.350
    linhas e é dos que mais mudam. Fazer: não acrescentar recursos e tirar uma parte por vez. (`scripts/run_tests.py`; item 7)
231. **Qualquer mudança no programa central roda os testes dele todos.** Mexer na narração roda também os de cor. Separar os da Edição, que levam a
    maior parte do tempo, não resolve sozinho: eles alcançam 245 dos 307 arquivos do programa, e quase toda mudança continuaria a chamá-los.
    Fazer: primeiro diminuir essas ligações. Não apagar testes de vídeo. (`CHANGE_RULES` em `scripts/suite_map.py`, suíte `api`; item 8)

### Quando alguém mexer ali

233. **Três lugares ainda concentram coisa demais.**
    - O distribuidor de trabalhos conhece todos os tipos pelo nome, e o tipo decide também a ordem, a retomada e a limpeza. Um tipo novo obriga a
      mexer nele. (`JobQueue.cs`; item 11)
    - O passo a passo das conferências da Edição ainda se divide por tipo. A etiqueta que diz se um resultado guardado serve já sai de uma tabela.
      (`SequenceReviewService.ProcessAsync`; item 5)
    - Os kits de marca (cores, fontes e logotipos) moram na Skill do anúncio e são lidos por seis módulos. A documentação já diz que é exceção.
      (`skills/clipforge-vertical-ad/brands`; item 12)
239. **Pedido de anúncio: o que a conferência ainda deixa passar.** O programa que monta e o aplicativo já leem os mesmos exemplos. Faltam quatro
    casos, e em todos o erro aparece tarde ou só de um lado:
    - a imagem acelerada que não cobre o trecho inteiro: o aplicativo aceita, e a montagem recusa;
    - a falta da camada de textos e animações ou da marca: a montagem só percebe na etapa que as usa;
    - os limites máximos: só o aplicativo os confere;
    - um campo novo que só a montagem lê, num grupo que aceita nomes livres: o teste não percebe.

    (`picture.speed`, `overlay` e `brand`; `cases-edit.json`, `VerticalAdEditContract.cs`, `adlib.py`; item 1)
240. **Programa que monta o anúncio: o que sobrou da divisão.** A conta de posição e tamanho da pessoa já saiu para um arquivo próprio.
    - Mudar um filtro da pessoa recortada refaz também a base de anúncio que não tem pessoa recortada. Só custa tempo.
    - Ao contrário, mudar a compressão do vídeo ou a emenda dos trechos no código não refaz a base guardada, que sairia com o jeito antigo. Quem
      mudar precisa trocar a chave à mão. (`FILTERS_OF_ALWAYS` não vê o x264 nem o grafo do concat)
    - A prancha e o recorte da pessoa ainda pedem funções ao arquivo grande. (`build.X` em `sheet.py` e `layer_matte.py`; item 4)
    - O guia do pedido está no limite de tamanho: antes de acrescentar algo, é preciso tirar ou mudar de arquivo. (`edit-json.md`, 8.000 tokens)

## Melhorias pedidas pelos agentes

O que atrapalhou os agentes que implementaram os planos, de 21 a 24/12, e ainda não foi resolvido. O usuário pediu para
manter aqui, com o código do plano que traz a solução. Quando uma for feita, apague aqui e lá.

Os itens 163 a 190 vêm das cinco peças produzidas em 26/12/2026 (Pill, Curiosidade, DataSound, Lotus na horizontal e uma cena em
pixel art), a pedido do usuário. Nenhuma dificuldade impediu uma peça. «Conferido» quer dizer que a linha foi vista no código; o resto é
relato de quem produziu. Por onde começar: 163, 164, 165 e 166, que custaram mais tempo, e 181 e 182 antes de outra história em pixel art.

### Narração e legenda

163. **Frase curta sai errada, e o `narrative.json` não controla parágrafo nem pausa.** O `narrate` manda um parágrafo por frase; com duas a
    cinco palavras, `voxcpm2:designed-ptbr` engole ou inventa sons. A pausa é sempre zero (conferido: `composer.py:412`), embora a API
    aceite `pauseAfterMilliseconds`, e `narrative-method.md:129` diz que o programa põe de 150 a 300 ms. As três peças com voz escreveram
    um script próprio. Pronto quando o `narrative.json` diz onde quebrar o parágrafo e quanto esperar, e cinco frases de até três palavras saem
    reconhecidas na transcrição.
164. **A transcrição padrão erra em português.** Sem configuração, usa o Whisper `small` (conferido: `NarrationTranscription.cs:39`). Com o `medium`
    e as palavras do tema, uma peça foi de cerca de 20 palavras erradas para 2. Usar o `medium` em português quando já estiver instalado e dar o
    texto do roteiro como pista em cada narração: `Worker:Hotwords` vale para o servidor inteiro. O mesmo áudio também sai com outra
    grafia a cada revisão; transcrever cada trecho sozinho evitaria isso.
165. **A legenda não pode ser corrigida.** Ela mostra o que o Whisper ouviu, e duas peças saíram com uma palavra diferente do roteiro. Falta usar a
    grafia do roteiro aprovado quando a palavra casa em tempo e posição, e aceitar troca ou retirada por índice no documento. Pronto quando
    uma palavra muda sem gerar áudio nem mexer no tempo dela.
166. **Refazer um trecho da narração é sorteio.** A tomada nova acerta uma cena e estraga outra. Não dá para voltar à anterior nem escolher a semente
    por parágrafo, e cada revisão cria outro projeto de animação, com as imagens importadas de novo. Guardar as tomadas de cada trecho e deixar
    escolher. O `POST /api/narration-tests` ajuda a achar a semente, mas o `composer.py` não o oferece (conferido); dois de cinco testes
    falharam com «timestamp de segmento inválido», sem nova tentativa.
167. **`align` e corte por palavra.**
    - Número por extenso não casa com algarismo («dois mil e vinte e seis» e «2026»), e a palavra cai na cena errada.
    - O fim da última palavra encosta na seguinte e esconde a pausa real. Aparar pelo silêncio do áudio.
    - `wordEnd` não aceita folga, e o texto sai da tela no quadro em que a fala acaba.
    - O trecho mal falado só é avisado no fim, pelo `align`. Comparar com o texto logo depois da síntese.
168. **Legenda sobre imagem clara some.** O kit `pixel` não tem faixa de fundo opcional, e o destaque rosa do `cygana` perde contraste no claro. Nos
    templates, a legenda também não aceita começo e fim próprios.

### Fila e testes

45. **Testes de sequência e de montagem: o que sobrou.** Falta o desfoque em tamanho menor, que muda um pouco o tom do fundo e não
    foi aprovado. Guardar o resultado do FFmpeg e
    conferir o plano do anúncio sem gerar vídeo ficaram de fora.
117. **Conferir se a fila de testes ficou mais rápida no dia a dia.** Pedido do usuário, em 24/12/2026, para não esquecer. A partir de
    26/12, com um ou dois dias de uso, comparar a espera e dizer a ele o resultado, bom ou ruim. As melhorias são de 24/12: a
    segunda rodada entra quando cabe, entregas à espera rodam juntas e o `--changed` pede a memória que já usou. Em 25/12 entraram mais: suítes
    em partes, reserva de memória que aprende com o uso e a música do pixel art mais rápida. O número de 26/12 mede tudo junto. Antes: 109 s
    de espera média por rodada na máquina (9:35 a 15:35). Logo depois da primeira melhoria subiu para 157 s, num período curto e com os
    ensaios do agente no meio, então não serve de conclusão. Registros: `~/.cache/clipforge/run-tests/rodadas-2.jsonl`
    (espera total de cada rodada e, se falhou, a causa; as rodadas antigas estão em `rodadas.jsonl`, sem a causa) e
    `%LOCALAPPDATA%\ClipForge\scheduler\history.jsonl` (só a da máquina). Se não melhorou, começar pela
    memória: em 254 dos 408 minutos de espera daquele dia ela estava entre os motivos. A tabela da fila real de um dia inteiro fica
    para 26/12, sempre com a mesma régua: `python scripts/queue_waits.py 2026-12-26T09:00 2026-12-26T18:00` (começo e fim). Para
    comparar, `2026-12-24T12:38 2026-12-24T20:38`, antes da segunda leva de melhorias: 597 trabalhos, espera média de 120 s e
    mediana de 8 s; os curtos, 86 e 5 s; os pedidos na tela, 58 e 0 s. Das 198 esperas de mais de 60 s, 40 tinham a memória entre os motivos.
    Falta a medida de um pedido: `vertical-ad -- -m render` declara 1.200 MiB, uma parte da suíte, pela regra dos renders focados,
    mas a memória que ele usa nunca foi registrada. Conferir na próxima vez que alguém o rodar, sem rodar só para isso.
161. **Reserva de memória que se ajusta sozinha: o que falta.** Pedido do usuário em 25/12/2026. Os scripts, as suítes de teste e a API já
    medem o que usam, reservam pelos últimos 5 picos e avisam quando passam (`docs/index.html#reserva-de-memoria`). A reserva para em uma vez e
    meia a linha da tabela. Quem usa mais termina normalmente, mas a máquina pode ficar sem memória com outro trabalho junto. Faltam:
    - `vertical-ad` com arquivos escolhidos: usou até 2.151 MiB com 1.800 reservados, já no teto. Rever a linha;
    - a etapa `compose` do anúncio: usou 2.030 MiB com 1.254 reservados, uma vez só. As duas seguintes ficaram abaixo de 1.250. Medir de novo
      antes de mexer na linha;
    - conferir a medida num trabalho de verdade do Blender;
    - separar os renders da API em `queue_waits.py`: o histórico não leva o rótulo, então corte, carrossel, narrativa e música de anúncio
      saem numa linha só. O `job-memory.json` já guarda cada um separado.
162. **Dificuldades com o rodador e a fila.** Relatadas em 25 e 26/12. Nenhuma impede o trabalho:
    - o «pico de» que o rodador mostra é memória comprometida, e a reserva usa outra medida: `scripts` mostra 1.287 MiB e reserva por 277;
    - o limite de tempo de um teste soma os casos de um `[Theory]` do .NET, e a mensagem não diz isso;
    - `sons.py compor` ainda declara à fila o tempo e a memória de antes de 25/12, quando compor ficou três vezes mais rápido;
    - a suíte `library` lê `animation/dist`, que não vai para o Git, e falha numa pasta aberta à mão até alguém rodar a suíte `animation`. A pasta
      aberta por `agent_folder.py` já vem com ele;
    - `whisper_lock.py -- powershell Wait-Process` ensina à reserva a memória de quem só espera, não a do Whisper;
    - em Edição, a voz já limpa no cache não avisa a reserva, porque a conta da memória nunca incluiu o limpador;
    - o `commit_paths.py` recusa pasta: é preciso dizer cada arquivo. Os arquivos que todos mudam, como a página de arquitetura, só entram por
      `--take`, mesmo quando um agente só mexeu. E ele olha a pasta em que foi chamado, não a pasta em que ele está.
201. **Testes perto do limite de tempo.** Podem reprovar na validação completa sem defeito nenhum, quando a máquina está cheia:
    - `ReframingPreservesHistorical…` e `TheOldControlsCount…`: o teste é curto, e o que pesa é a partida do .NET;
    - `AFileAloneInItsStage…` soma 2,5 s nos oito casos, com limite de 3;
    - o desenho de uma gravação HDR leva de 8 a 10 s, com limite de 15.

    Fazer: diminuir a preparação de cada um, sem aumentar limite.
236. **Posso mandar para a Lixeira as pastas de teste antigas?** São cerca de 4.600 na pasta temporária do Windows, desde 09/11, quase todas vazias.
    Os testes já apagam as que criam. Continuam a sobrar alguns arquivos pequenos do próprio .NET.
    - Opções: mandar para a Lixeira ou deixar.
    - Recomendação: mandar, com os testes parados. (`clipforge-*` em `%TEMP%`)
241. **Proteções dos testes: o que elas não pegam.** São as que evitam a fila parada de 26/12:
    - uma pasta com o rodador antigo não espera a validação completa e não grava a causa da falha. Passa quando a pasta receber a versão nova;
    - o teste lento é cobrado de quem o criou. Se outra linha de trabalho nesta máquina já tem aquele commit, só a validação completa cobra;
    - a conferência do mapa de testes não vê caminho montado aos pedaços nem quem lê uma pasta inteira (`test_map_reads.py`);
    - a que segura a cor separada do resto não vê uma ligação escrita só com `var` (`ColorBoundaryTests`);
    - todo agente precisa mexer no mapa de testes, e um espera o outro (`scripts/suite_map.py`);
    - os limites do sinal que diz se cabe mais um agente vieram de um dia só. A partir de 02/01/2027, com uma semana de registro, refazer a conta.
      (`scripts/agent_folder.py`)
169. **Trabalho curto preso atrás de longo, com várias produções ao mesmo tempo.** Em 26/12: 7 s de trabalho esperaram 12 min, 1 min esperou 14 e
    20 s esperaram 5 min 31 s. Nos trabalhos da cor, um teste de 5 s esperou até 4 min. Medir junto com o item 117. Além da espera:
    - a transcrição da narração ocupa a vaga da placa de vídeo, e os agentes relatam que o Whisper roda no processador;
    - o `composer.py` só mostra «queued 0%», e `waitReason` vem vazio: falta dizer o lugar na fila ou o que ocupa a vaga;
    - a estimativa do `narrate` apareceu como 40.000 s;
    - desenho em navegador, sem placa, não tem linha própria: a mais parecida reserva 86% do processador e o trabalho usou 8%. Falta também
      declarar processador e memória medidos na chamada;
    - a primeira consulta de vozes numa cópia nova do servidor passou de 3 min, sem mostrar andamento;
    - no `dev_server.py api`, a porta fica no fim de uma saída longa de migrações.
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

181. **Sombra com forma própria.** O ator só liga ou desliga a sombra (conferido: `estudio.py:188`), e a luz de `focos` não projeta nenhuma
    (conferido: `motor.py:628`). A solução da cena está no acervo (`acervo/objetos/sombra_com_forma.py`), mas depende da ordem interna de `cena()`
    e repete a conta de luz do motor: se uma delas mudar, a sombra sai errada sem aviso. Levar ao estúdio, com forma, luz e tom escolhidos no
    plano, e devolver o tom de cada ponto antes da cor. Faltam também:
    - avisar quando a pessoa tem a sombra comum e a projetada ao mesmo tempo;
    - a sombra seguir o passo do ator pelo nome;
    - a silhueta em resolução maior, porque ampliada o cabelo vira chifre ou coroa;
    - sombra pequena sobre objetos miúdos, que hoje se quebra e some.
182. **Direção da luz no rosto de perto.** A luz vem sempre do alto, à esquerda (conferido: `gente/rosto.py:60`). O acervo já tem a luz de baixo
    (`acervo/efeitos/luz_de_baixo.py`), feita completando funções em memória. Falta ser opção do `Close`.
183. **Corpo, mãos e roupa.**
    - Mão de perto por juntas, com pose livre: o estúdio só tem poses junto ao rosto, e `mao_solta` desenha uma por vez.
    - Troca de duas mãos para uma sem que um braço suma de um quadro para o outro. Não resolvido na cena.
    - Roupa comprida que se dobra no chão quando a pessoa agacha.
    - Registro oficial para um corte de roupa novo: hoje só trocando função do módulo em memória.
    - A semente do cabelo na ficha: os fios saem das letras do id (conferido: `gente/gente_cabeca.py:314`), e mudar o id muda o cabelo.
    - Rosto reduzido no meio do plano perde a boca: redesenhar olhos e boca no tamanho final.
    - Close só de frente e de perfil.
184. **O `confere` e as folhas não mostram movimento.** Sombra que desliza e mão que se solta do puxador só apareceram olhando 12 quadros por
    segundo. Falta um comando que grave essa folha por plano. E ainda:
    - aceitar uma lista de planos: numa cena de 26 planos ele leva cerca de 3 min;
    - marcar um aviso como intencional, para um novo não se perder entre os outros;
    - reconhecer expressão registrada pela própria história, hoje acusada como inexistente.
185. **Legenda de história sem voz.** A do estúdio segue o ritmo da voz e mostra um nome por plano. Falta o modo mudo, com o nome em cada fala.
186. **Erros e avisos que não ajudam.**
    - `Close(nome=...)` é ignorado sem aviso, e a boca para de falar. O `Ator` aceita o mesmo argumento.
    - Vídeo criado num arquivo auxiliar derruba o render com «processo encerrado de repente», sem dizer que a variável `v` não foi achada.
    - Script fora do `video.py` falha se `PIXELSTUDIO_FORMATO` não estiver definido ou se `_aplica` e `monta` não vierem antes, e o erro não diz o
      que fazer.
    - A folga das falas esticou três planos sem avisar.
    - `letra_tela` com a largura da peça dá um erro interno do NumPy.
    - O `final` não sobrescreve, o que é bom, mas só diz o nome novo na última linha.
    - `acervo.py listar` falha no Python do sistema, por falta do NumPy, sem indicar a `.venv`.
187. **Cenário e movimento.** A parede direita some em sala larga, sem aviso (conferido: `motor.py:328`, só com `dir<3`). Com `limpa=True`, luz fraca
    na parede vira curvas grandes. O `Tremor` vai até 1,5 vaivém por segundo (conferido: `estudio.py:130`), pouco para mão nervosa.
188. **Acervo e guias.** Não há tipo para uma técnica, como a da sombra. A folha não mostra efeito de close nem filtra só os itens novos. Peça de uma
    história não serve como objeto comum sem importar o arquivo em cada lugar. `GENTE.md` e
    `ROSTO.md` trazem medidas só da vertical. A voz projetada em português é masculina (conferido: `appsettings.json:52`), e história com mulher
    fica sem voz (veja o item 24).

### Motor de animação

170. **Peça sem narração não entra no `composer.py`.** O `narrative.json` exige narração, e o `save` só aceita projeto que já existe (conferido:
    `composer.py:626`). Pronto com cena por duração no `narrative.json` e `save --new-project "Nome"`.
171. **A API não devolve o relatório de áudio.** As Skills prometem `output.audio` (conferido: `references/audio.md:104` e `SKILL.md:302` do motor), mas a
    resposta de `AnimationEndpoints.cs` não o traz. Incluir e mostrar no `composer.py render`.
172. **`composer.py asset` recusa Lottie.** A API aceita `.json` (conferido: `AnimationAssetStore.cs:71`); a lista do comando, na linha 687, não.
173. **Fonte que não é página da internet.** O `narrative.json` exige endereço HTTP, e história da própria empresa não tem. Conta própria também não
    cabe em `data[]`, que pede endereço e pelo menos dois pontos.
174. **Documentação e guias desencontrados.**
    - O manifesto compilado fica atrás do código sem aviso.
    - `brand/pixel.guide.ts:24` diz que o corte seco é a única transição do documento, e a v2 aceita outras (conferido).
    - `lotus.guide.ts`, linhas 21, 27 e 30, conflita com outras regras, segundo o roteirista: voz do usuário, legenda e logotipo montado.
    - Padrões que brigam com o kit `cygana`: o número da seta curva nasce laranja, que o guia proíbe, e o rótulo do `diagram.icon-draw` pede a
      fonte manuscrita, que o kit não tem. O guia também não lista `curiosity.scene`.
    - `character-script.md:17` diz que o motor não tem personagem, e ele tem `character.client` (conferido).
    - `elements-perspective.md` não avisa que as cenas são só verticais (conferido).
175. **Vídeo horizontal: faltam elementos.** Cenas em perspectiva, telas de aparelho, janela e terminal e o personagem só aceitam o vertical. A peça
    horizontal usou placas verticais.
176. **Templates fechados demais.** `curiosity.scene` e `story.*` não aceitam camada extra, nota de fonte nem legenda que comece no meio. O
    `story.hook-reveal` fixa o texto em y 760. No `story.myth-truth`, a explicação (y 1360) bate na legenda (y 1380).
177. **`media.image` pinta fundo opaco atrás de PNG transparente.** `background` tem padrão `bg` (conferido: `media/shared.ts:66`). Falta `none`.
178. **Texto.**
    - `text.marker-highlight` ignora quebra manual e espaço que não quebra.
    - `text.kinetic-word-stack` à esquerda entra de fora da margem, gera erro no lint e não tem `x`.
    - `text.scene-title` não tem `keywordColor`: num gráfico, a cor da marca apontou para a linha errada.
    - `basic.text` não tem largura própria e pode quebrar fora da área segura.
    - `text.formula-block` não encolhe para caber.
    - `keyword-pill.scene` separa a vírgula que vem depois da palavra-chave (`keyword-pill/hook.ts`).
    - `label.source-footnote` nasce em y 1746, fora da área segura (conferido).
    - Rótulos do `curiosity.scene` são pequenos e de tamanho fixo.
179. **Gráficos e DataSound.**
    - O título da métrica escolhe o corpo pelo número de letras e deixa palavra solta na segunda linha (conferido: `MetricView.tsx:68`).
    - `data.line-chart` não esconde a moldura, e o `motion.zoom-pulse` numa série sobreposta a amplia junto.
    - `data.sprite-swarm` abre buracos quando a grade não fecha, e o tamanho do ponto depende da caixa.
    - O layout `safe` do DataSound gera dois avisos fixos por métrica, que escondem os que importam.
    - Só um `audio.sonify` por documento: comparar dois sons exige dois projetos e dois renders da mesma imagem.
    - Não há como conferir o tom sem ouvir: exportar o tom por quadro. Quedas curtas quase não se ouvem.
    - O ícone `baby` sorri, e em assunto triste falta uma versão neutra. O kit `atomx` não tem cores `data.*`.
180. **Movimento e formas.**
    - `media.ken-burns` não desliza com zoom 1, e a descrição do foco parece um deslocamento.
    - `motion.zoom-pulse` cresce a partir do meio, sem ponto fixo.
    - `basic.block` sempre entra com animação: falta um retângulo parado. Dois retângulos encostados mostram uma emenda.
    - `diagram.curved-arrow` sempre desacelera no fim (`diagram/draw.ts:25`), e o número tem 28 px fixos (conferido: `CurvedArrow.tsx:58`).
    - `diagram.tree` não abre cada folha numa palavra.
    - O gesto da Lotus calcula o ângulo pelo índice, e não pela posição do bloco (conferido: `radialAngle`, em `brand/gesture.ts`).
189. **Cenas prontas.**
    - `data.timeline-scroll` refaz o passo anterior no começo da cena: falta dizer em que marco ela já começa parada.
    - `scene.team-room` recusa pasta sem nome, e o nome reprova no lint por tamanho e contraste. As salas só trocam de tomada por palavra
      (conferido: `scene/rooms/entry.ts:53`), o que não serve a peça sem voz.
190. **Lint e imagem final.**
    - A dissolvência mistura os textos da cena que sai e da que entra no mesmo lugar, sem aviso.
    - Degradê escuro ganha faixas no MP4: no brilho da Lotus, saltos de 3 a 7 níveis, contra 1 ou 2 no original. Conserto provável, não testado:
      `texture.grain` por cima.
    - Efeitos sonoros continuam faltando no documento, e uma peça ficou sem os dela. (MOT S18)
    - O motor não gera ilustração: as imagens de fundo de duas peças foram desenhadas em código, fora dele.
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
237. **«Cortes do projeto», a parte antiga: três defeitos pequenos.** Já eram assim antes da cor:
    - a barra pula de 5% para 95%, sem mostrar o andamento. A exportação da sequência já mostra (`MediaService`);
    - o cartão do corte diz «queued», em inglês, e a contagem diz «1 cortes» (`ProjectEditor`);
    - em «Novo corte», o início e o fim só aceitam décimos de segundo.
106. Na Edição, corte fora de décimo exato de segundo pula uma amostra do original (0,02 ms). Corrigir muda o som de hoje:
    decidir na etapa de J-cut e L-cut.
107. **Tratamento de voz com gravações reais.** Os pontos de partida Rua, Vento e Multidão foram acertados só com voz e ruído
    artificiais. Falta conferir com três gravações reais do usuário (rua, vento e gente em volta, de 30 a 60 s cada), que ele
    não pode fazer agora. Até lá, os valores são provisórios.
108. **«Rua», «Vento» e «Multidão» devem usar o limpador de voz?** O som do limpador na Edição foi aprovado pelo usuário em 24/12
    («Aprovada»). Os três pontos de partida continuam na redução simples, porque nem toda máquina tem o programa.
