# H. Gerar com inteligência artificial (seção 32)

Pesquisa de 28/12/2026. Só leitura: nada foi baixado, instalado nem testado na máquina. «Fxx» aponta para a fonte na parte 6. «Não confirmado» é o que não abriu, não foi achado ou só um teste responde.

## 1. Resposta em 10 linhas

1. **Comece sem IA.** O sistema já compõe por código (`pixelstudio/som`, `verticalad/scripts/trilha/musicgen.py`). O item essencial, várias respostas com nota (H006), sai daí sem baixar nada.
2. **Depois, um motor opcional atrás de uma interface.** Sem o peso no disco, a função aparece desligada, com o motivo.
3. **Candidato a motor único:** audio.cpp (Apache-2.0), programa à parte, pronto para Windows com Vulkan, sem CUDA. É novo (junho de 2026, versão 0.9.9).
4. **Primeiro modelo a testar:** Stable Audio 3 Small. Roda no processador e é o que melhor declara os dados de treino.
5. **Efeito por descrição:** Stable Audio 3 Small SFX contra MOSS-SoundEffect v2 (Apache-2.0), às cegas.
6. **Música e emenda por IA:** ACE-Step 1.5 (MIT no código e nos pesos).
7. **Canção em português:** ACE Music V1 Flash declara `pt` na ficha dos pesos; o ACE-Step 1.5 só o lista no código. A qualidade em pt-BR não está confirmada. A licença do Flash tem condições.
8. **Som a partir do vídeo (H008):** não achei modelo que caiba em 8 GB e seja limpo para uso comercial. Use as marcas de ação que a animação já tem.
9. **Não vale a pena:** MusicGen, AudioGen, MMAudio, Woosh, YuE2 para empresa, LeVo e HunyuanVideo-Foley (licença); HeartMuLa e MiniMax Music 3 (tamanho).
10. **O que vale é o WAV guardado, não a semente.** Prévia e vídeo final leem o mesmo arquivo; ninguém gera de novo.

> Atenção ao nome: o nosso `musicgen.py` é código próprio em numpy. Não tem relação com o MusicGen da Meta, cujos pesos proíbem uso comercial.

## 2. Blocos de construção

### Bloco 1. Motor opcional atrás de uma interface

**O que é.** A peça que deixa qualquer modelo entrar e sair sem o resto do sistema depender dele. Serve a todos os outros blocos.

| Forma | Prós | Contras | Licença | Roda aqui? |
|---|---|---|---|---|
| **A. audio.cpp como programa à parte (recomendada para testar)** | um executável para muitos modelos; pronto para Windows (Vulkan 59 a 92 MB); sem Python | novo, antes da 1.0; o caminho otimizado é CUDA; Vulkan tem falhas relatadas (F1) | Apache-2.0; cada peso tem a sua | deve rodar; falta teste nesta placa |
| B. PyTorch ROCm no ambiente da narração | já existe aqui, com supervisor e fila | cada modelo pede ajustes próprios; mais memória e disco | a de cada modelo | sim, a narração prova |
| C. Um programa por modelo (acestep.cpp, LiteRT) | mais leve; o autor cuida só daquele modelo | vários programas para manter | MIT (acestep.cpp, código do Stable Audio 3) | acestep.cpp tem versão Windows; LiteRT usa o processador |

**Como a interface funciona**
- **Ficha do modelo:** nome, versão, o que sabe fazer, arquivos com SHA-256, licença do código e dos pesos, memória pedida, limites de duração.
- **Estados:** `pronto`, `sem peso`, `sem placa`, `sem memória`, `licença não aceita`, `reprovado no teste`. A tela mostra o motivo e o que falta.
- **Pesos:** em `%USERPROFILE%\.cache\clipforge\`, conferidos antes de cada uso. Nunca baixa sozinho.
- **Pedido:** um processo novo por pedido, pela fila da máquina, com limite de tempo e cancelamento.
- **Conferência da saída:** duração, silêncio, valor inválido (NaN), nível contínuo (DC), estalo, pico. Reprovou, não entra.
- **Resultado:** WAV imutável mais ficha de origem: modelo, versão, hash do peso, motor, texto, semente, licença e data.
- **Sem o motor:** os WAV já gerados continuam tocando e renderizando. Só gerar de novo fica desligado.

**O que já existe aqui.** `worker/narration/gpu_supervisor.py` (limite de tempo para placa travada), `worker/narration/gpu_engine.py` (um adaptador por modelo), a fila com reserva de memória (`docs/index.html#fila-recursos`), o limpador de voz (programa externo que grava blocos por hash) e a biblioteca com dono e licença.

**Riscos.** No Vulkan do audio.cpp há relatos de NaN escondido como sinal no máximo (F1): a conferência da saída é obrigatória. No ACE-Step há relato de NaN no primeiro item de cada lote numa RX 9060 XT de 16 GB, no Linux (F6).

**Como provar que ficou bom.** Tirar o peso da pasta e ver a função desligar com o motivo; trocar um byte e ver a recusa; cancelar no meio e não sobrar arquivo parcial; render de um projeto antigo sem o motor instalado.

#### Fluxo
Caso de uso: alguém pede um som de IA e o programa decide se pode gerar.
Itens: H001, H002, H003, H004, H005, H006, H007, H008, H009, H010 (base comum; o caminho de cada um está no bloco dele)
- P1. O som já foi gerado e está guardado? → sim: OPÇÃO A / não: P2
- P2. O peso está no disco e confere? → sim: P3 / não: OPÇÃO B
- P3. A licença serve para este uso? → sim: P4 / não: OPÇÃO B
- P4. Cabe na memória livre agora? → sim: OPÇÃO C / não: OPÇÃO D

- OPÇÃO A: Usar o WAV guardado | cache por hash | a do modelo de origem | P | sim | nada **(recomendada)**
- OPÇÃO B: Função desligada, com motivo | estado na ficha | nenhuma | P | sim | não gera; o resto segue
- OPÇÃO C: Gerar num processo à parte | audio.cpp pela fila | Apache-2.0 + a do peso | M | falta teste | tempo de espera
- OPÇÃO D: Esperar na fila | reserva de memória que já existe | nenhuma | P | sim | demora mais

### Bloco 2. Criar música por pedido

**O que é.** De uma descrição sai uma faixa (H001), com letra (H002), ou várias para escolher (H006).

| Forma | Prós | Contras | Licença (código / pesos) | Roda aqui? |
|---|---|---|---|---|
| **A. Compor por código (recomendada como base)** | resultado repetível; autoria clara; cada nota editável | não entende descrição livre; timbre limitado ao que foi construído | nossa | sim, já roda |
| B. Stable Audio 3 Small Music | processador; até 120 s; dados de treino declarados | só instrumental; texto em inglês; exige cadastro para uso comercial | MIT / Stability Community | sim pela página; falta teste |
| C. ACE-Step 1.5 turbo 2B | licença MIT; 10 s a 10 min; canta | origem do treino declarada só em termos gerais; relatos de falha em AMD | MIT / MIT | faixa de 6 a 8 GB é oficial; falta teste em AMD de 8 GB |
| D. ACE Music V1 Flash | o mais novo (11/12/2026); aceita `pt`; obedece partitura | licença com condições; sem plano automático para AMD no Windows | Apache-2.0 / Community própria | só o modelo de linguagem foi medido numa RX 9060 XT de 16 GB; música inteira nesta placa, não confirmado; falta teste |

**A nota automática (H006).** Três camadas, nesta ordem:
1. **Defeito, por código:** silêncio, estalo, pico, duração, fim cortado. Reprova sozinha.
2. **Pedido, por código:** andamento, tom, volume, ponto da virada. Dá nota.
3. **Descrição, com CLAP:** só se o modelo do bloco 6 existir. Ordena, não reprova.

A nota nunca mede gosto. A pessoa escolhe entre as que sobraram, e as descartadas continuam visíveis.

**O que já existe aqui.** `musicgen.py` (três climas, clima próprio em JSON, virada no segundo certo, semente), `music.py scan` (andamento e virada), `pixelstudio/som/compor.py` (partitura, instrumentos, mixagem).

**Riscos.** Músicas longas do Flash podem piorar no fim; o próprio artigo diz isso (F4). No ACE-Step, gerar em lote gasta mais memória: em 8 GB, gere uma por vez e conte oito pedidos.

**Como provar.** Oito pedidos, cada um com oito sementes: nenhuma faixa com defeito passa; repetir o mesmo pedido devolve o mesmo WAV; a pessoa concorda com o descarte.

#### Fluxo
Caso de uso: preciso de um tema novo e só tenho a ideia escrita.
Itens: H001, H006
- P1. Precisa obedecer a corte, virada ou duração exata? → sim: P2 / não: P3
- P2. Um dos climas ou instrumentos daqui serve? → sim: OPÇÃO A / não: OPÇÃO B
- P3. É esboço para escolher o rumo? → sim: P4 / não: OPÇÃO B
- P4. Aceita um modelo de IA nesta faixa? → sim: P5 / não: OPÇÃO A
- P5. Passa de 2 minutos? → sim: OPÇÃO D / não: OPÇÃO C

- OPÇÃO A: Oito sementes por código, com nota | musicgen.py + medição | nossa | M | sim, já roda | não entende texto livre **(recomendada)**
- OPÇÃO B: Compor a peça em partitura | pixelstudio/som | nossa | M | sim, já roda | cada peça dá trabalho
- OPÇÃO C: Esboço por IA no processador | Stable Audio 3 Small | Stability Community | M | falta teste | sem letra; texto em inglês
- OPÇÃO D: Esboço por IA na placa | ACE-Step 1.5 turbo | MIT | M | falta teste | treino só declarado em geral

#### Fluxo
Caso de uso: tenho uma letra em português e quero ouvi-la cantada.
Itens: H002
- P1. Alguém pode cantar e gravar? → sim: OPÇÃO A / não: P2
- P2. É só um guia para testar a letra? → sim: OPÇÃO B / não: P3
- P3. As condições da licença do Flash servem? → sim: OPÇÃO C / não: OPÇÃO B

- OPÇÃO A: Voz gravada sobre base própria | gravação + música por código | nossa | M | sim | precisa de quem cante **(recomendada)**
- OPÇÃO B: Canção com ACE-Step 1.5 | acestep.cpp, LM de 0,6B | MIT | M | falta teste | sotaque não confirmado
- OPÇÃO C: Canção com ACE Music V1 Flash | audio.cpp, versão Q4 | Community própria | M | falta teste | licença com condições

### Bloco 3. Guiar e costurar com material próprio

**O que é.** O ponto de partida já existe: um clima (H003), duas músicas (H004) ou uma melodia (H005).

| Forma | Prós | Contras | Licença | Roda aqui? |
|---|---|---|---|---|
| **A. Por código, a partir da partitura (recomendada)** | melodia idêntica nota por nota; emenda no compasso; repetível | só vale para música que temos em notas | nossa | sim |
| B. ACE-Step 1.5: referência, `cover`, `repaint` | aceita áudio pronto; MIT | muda detalhes que não foram pedidos; há relato de mudança fora do trecho | MIT / MIT | falta teste |
| C. Stable Audio 3: áudio inicial e trecho refeito | processador; várias regiões; continua um áudio | áudio inicial conserva mais que o clima; sem partitura | MIT / Stability Community | falta teste |

**Pontos que decidem**
- **H003:** por código dá para medir e aproximar cor (equalização), volume, largura e densidade. Timbre novo exige modelo.
- **H004:** refazer só a emenda e **colar de volta o áudio original fora dela**. Assim, o que não foi pedido fica igual amostra por amostra, seja qual for o modelo.
- **H005:** o Flash aceita melodia e acordes escritos em texto (notação ABC). Escrever a partitura à mão é limpo. Extrair a partitura de um áudio usa SheetSage2, de licença não comercial (F4).
- **Continuar ou refazer áudio próprio no Flash:** o codificador que ele pede é complemento só para pesquisa e uso pessoal. Para uso comercial, use ACE-Step ou Stable Audio 3.

**O que já existe aqui.** Partitura e instrumentos em `pixelstudio/som`; `music.py` mede andamento e virada; reajuste de duração (`musicgen.py --from-track`).

**Riscos.** Referência com música de terceiros traz risco de direito. Regra: só áudio próprio ou licenciado para isso, com a licença anotada.

**Como provar.** H003: dez faixas, medição de cor e volume próxima da referência e nenhuma melodia repetida. H004: fora da emenda, diferença zero. H005: extrair as notas do resultado por código e comparar com a melodia dada.

#### Fluxo
Caso de uso: uma faixa minha aprovada deve guiar o clima das outras.
Itens: H003
- P1. A faixa-guia é própria ou licenciada para isso? → sim: P2 / não: OPÇÃO C
- P2. Ela foi feita por código aqui? → sim: OPÇÃO A / não: P3
- P3. Basta aproximar cor e volume? → sim: OPÇÃO C / não: OPÇÃO B

- OPÇÃO A: Reusar a receita da faixa | mesmos instrumentos e mesa | nossa | P | sim | fica no mesmo universo sonoro **(recomendada)**
- OPÇÃO B: Áudio como referência no modelo | ACE-Step 1.5 | MIT | M | falta teste | pode se afastar do pedido
- OPÇÃO C: Medir e aproximar por código | equalização, volume, largura | nossa | M | sim | não copia timbre

#### Fluxo
Caso de uso: duas músicas precisam virar uma peça só.
Itens: H004
- P1. As duas existem em partitura aqui? → sim: OPÇÃO A / não: P2
- P2. Andamento e tom são próximos? → sim: OPÇÃO B / não: P3
- P3. Pode haver pausa ou impacto no meio? → sim: OPÇÃO B / não: OPÇÃO C

- OPÇÃO A: Compor a ponte | pixelstudio/som | nossa | M | sim | só música feita aqui **(recomendada)**
- OPÇÃO B: Emendar no compasso | corte na batida + efeito | nossa | M | sim | não cria notas novas
- OPÇÃO C: Refazer só a emenda por IA | repaint do ACE-Step + colagem | MIT | M | falta teste | várias tentativas até encaixar

#### Fluxo
Caso de uso: a melodia do tema deve ficar igual em dez arranjos.
Itens: H005
- P1. A melodia está escrita em notas? → sim: P2 / não: P4
- P2. Os instrumentos daqui bastam? → sim: OPÇÃO A / não: P3
- P3. Aceita as condições da licença do Flash? → sim: OPÇÃO B / não: OPÇÃO C
- P4. Dá para escrever as notas de ouvido? → sim: OPÇÃO A / não: OPÇÃO C

- OPÇÃO A: Rearranjar por código | pixelstudio/som | nossa | M | sim | timbres que já temos **(recomendada)**
- OPÇÃO B: Dar a partitura ao modelo | Flash, notação ABC | Community própria | M | falta teste | bateria-guia não confirmada
- OPÇÃO C: Dar o áudio ao modelo | cover do ACE-Step 1.5 | MIT | M | falta teste | melodia pode variar

### Bloco 4. Ensinar o próprio estilo

**O que é.** Um ajuste pequeno (LoRA) treinado com músicas próprias (H007).

| Forma | Prós | Contras | Memória declarada | Cabe em 8 GB? |
|---|---|---|---|---|
| **A. Receita de estilo por código (recomendada)** | sem treino; repetível | só o que sabemos descrever em regras | nenhuma | sim |
| B. LoRA no Stable Audio 3 Small | leve | documentado para CUDA; sem voz | 2,5 GB, ou 2 GB com meia precisão | pela conta, sim; ROCm não confirmado |
| B2. LoRA no Stable Audio 3 Medium | melhor que o Small | exige Flash Attention no PyTorch | 6,5 GB, ou 5,5 GB | apertado; ROCm não confirmado |
| C. LoRA no ACE-Step 1.5 | canta | tutorial pede 16 GB no mínimo e recomenda 20; a página do projeto fala em 12 GB | 12 a 17 GB | **não** |

Carregar um LoRA pronto é leve; treinar é que pesa. Treine só com música própria. Música feita por outra IA pode ter cláusula que proíbe treinar com ela: a do Flash tem.

**O que já existe aqui.** Clima próprio em JSON (`musicgen.py --mood-file`) e as receitas do estúdio de pixel art.

**Riscos.** Oito músicas são pouco: o modelo pode decorar em vez de aprender. **Como provar.** Comparação às cegas entre receita, modelo sem ajuste e modelo com ajuste; e busca de trecho repetido das músicas de treino.

#### Fluxo
Caso de uso: as faixas novas devem soar como as oito que já tenho.
Itens: H007
- P1. As oito são próprias, sem dúvida de direito? → sim: P2 / não: OPÇÃO A
- P2. O estilo cabe em regras (instrumento, acorde, ritmo)? → sim: OPÇÃO A / não: P3
- P3. A música tem voz cantada? → sim: OPÇÃO C / não: OPÇÃO B

- OPÇÃO A: Receita de estilo por código | clima em JSON + instrumentos | nossa | P | sim | só o que vira regra **(recomendada)**
- OPÇÃO B: Treinar um ajuste pequeno | LoRA no Stable Audio 3 Small | Stability Community | G | falta teste em ROCm | só instrumental
- OPÇÃO C: Guiar com áudio de referência | ACE-Step 1.5, sem treino | MIT | M | falta teste | menos fiel que um treino

### Bloco 5. Som para a imagem

**O que é.** Um vídeo mudo ganha ruídos no tempo certo (H008). São dois problemas: **quando** toca e **que som** toca.

| Forma | Prós | Contras | Licença | Roda aqui? |
|---|---|---|---|---|
| **A. Marcas de ação + som por código (recomendada)** | tempo exato; repetível | cada som precisa existir | nossa | sim |
| B. Marcas de ação + efeito por descrição | variedade; serve a várias frentes | texto em inglês; escolher entre tentativas | Stable Audio 3 SFX: Stability; MOSS v2: Apache-2.0 | falta teste |
| C. Modelo que olha o vídeo | rascunho sem marcar nada | licença, tamanho ou os dois | ver tabela abaixo | não recomendo |

**Por que nenhum modelo de vídeo para som serve hoje**

| Modelo | Licença dos pesos | Memória | Motivo da recusa |
|---|---|---|---|
| MMAudio | CC BY-NC 4.0 | cerca de 6 GB | não comercial |
| Woosh (Sony) | CC BY-NC | não confirmado | não comercial |
| HunyuanVideo-Foley | Tencent | 8 GB com descarga; 16 normal | proíbe usar o resultado na União Europeia, Reino Unido e Coreia do Sul |
| ThinkSound / PrismAudio | a ficha marca MIT, o texto diz só pesquisa | não confirmado | uso comercial pede autorização |
| FoleyCrafter | repositório Apache | não confirmado | para uso comercial, manda conferir a licença do Auffusion |
| ControlFoley, AudioX | CC BY-NC | não confirmado | não comercial |
| Foley-Omni | marcada MIT | arquivo de 22 GB | não cabe; inclui peças não comerciais |

**Efeito por descrição: os dois candidatos**

| | Stable Audio 3 Small SFX | MOSS-SoundEffect v2.0 |
|---|---|---|
| Pesos | Stability Community: grátis abaixo de US$ 1 milhão de receita por ano, com cadastro | Apache-2.0 |
| Dados de treino | declarados: 806 mil gravações licenciadas e 473 mil do Freesound | não confirmado |
| Duração | até 120 s; abaixo de 20 s a página avisa que pode piorar | até 30 s |
| Peso Q8 no audio.cpp | 1,7 GB | 4,0 GB |
| Onde roda | processador | placa |
| Relato em AMD | desnecessário | Windows com ROCm numa Radeon 8060S: 0,54 s por passo; 100 passos dão cerca de 54 s (conta nossa). Meia precisão fp16 quebra; bf16 funciona |

**O que já existe aqui.** As ações da animação e do pixel art já têm quadro certo; `pixelstudio/som/pecas.py` e o acervo de sons; `pista.py` põe cada som no tempo.

**Riscos.** Em filmagem, movimento na imagem não é sempre som: a pessoa confirma cada marca. **Como provar.** Diferença entre a ação e o começo do som de até um quadro; vídeo com e sem som comparado pela pessoa.

#### Fluxo
Caso de uso: uma animação muda precisa de passos, batidas e portas.
Itens: H008
- P1. As ações têm quadro marcado (animação)? → sim: P2 / não: P3
- P2. O som já existe aqui ou sai por código? → sim: OPÇÃO A / não: OPÇÃO B
- P3. São poucas ações, dá para marcar à mão? → sim: P2 / não: OPÇÃO C

- OPÇÃO A: Som por código em cada marca | pixelstudio/som + pista.py | nossa | M | sim | cada som novo dá trabalho **(recomendada)**
- OPÇÃO B: Efeito por descrição em cada marca | SA3 Small SFX ou MOSS v2 | Stability / Apache-2.0 | M | falta teste | texto em inglês; escolher
- OPÇÃO C: Sugerir marcas pelo movimento | FFmpeg + pessoa confirma | nossa | M | sim | erra; exige conferir

### Bloco 6. Ler e conferir um som

**O que é.** Tirar a ficha de uma música (H009) e medir se um som combina com a descrição (H010).

| Forma | Prós | Contras | Licença (código / pesos) | Roda aqui? |
|---|---|---|---|---|
| **A. Medir por código (recomendada para H009)** | andamento, virada, volume e tom, repetível | não descreve clima | nossa | sim |
| **B. CLAP da LAION (recomendada para H010)** | compara som e texto; dá etiquetas de uma lista nossa | peso antigo (2023) e só em formato `.bin` (pickle) | CC0 / Apache-2.0 | deve rodar no processador; falta teste |
| C. ACE-Step 1.5 no modo «entender» | andamento, tom, compasso, descrição e letra | é um modelo de linguagem pequeno; pode inventar | MIT / MIT | falta teste |
| D. Beat This | batida e primeiro tempo do compasso | só isso | MIT / MIT | falta teste |

**Fora:** MuQ-MuLan (pesos CC BY-NC), Music Flamingo (NVIDIA, só pesquisa não comercial), Qwen2-Audio 7B (Apache-2.0, mas grande para 8 GB sem reduzir), HeartCLAP (repositório não encontrado).

**Cuidado com o pickle.** Um `.bin` pode carregar código. Abra só no modo que lê apenas números, converta uma vez para safetensors e fixe o SHA-256 do convertido.

**O que já existe aqui.** `music.py scan` mede andamento e virada e grava no catálogo; na música feita aqui, tom e instrumentos vêm da partitura.

**Riscos.** Andamento dobrado ou pela metade; tom relativo trocado; nota do CLAP lida como qualidade. **Como provar.** H009: 30 faixas com ficha conhecida, incluindo as nossas, em que a partitura é a resposta certa. H010: 40 sons já rotulados pela pessoa; os errados devem cair na metade de baixo.

#### Fluxo
Caso de uso: trinta faixas licenciadas entram no catálogo com ficha.
Itens: H009
- P1. A faixa foi feita por código aqui? → sim: OPÇÃO A / não: P2
- P2. Bastam andamento, tom, virada e volume? → sim: OPÇÃO B / não: P3
- P3. Uma lista fixa de climas resolve? → sim: OPÇÃO C / não: OPÇÃO D

- OPÇÃO A: Ler da partitura | retrato em compor.py | nossa | P | sim | só música feita aqui
- OPÇÃO B: Medir por código | music.py + detector de tom | nossa | M | sim | não descreve clima **(recomendada)**
- OPÇÃO C: Etiquetas de uma lista nossa | CLAP da LAION | Apache-2.0 | M | falta teste | só os climas da lista
- OPÇÃO D: Descrição em texto livre | ACE-Step, modo entender | MIT | M | falta teste | pode inventar; pessoa revisa

#### Fluxo
Caso de uso: de quarenta versões de um som, quais batem com o pedido?
Itens: H010
- P1. O pedido é medível (duração, tom, volume)? → sim: OPÇÃO A / não: P2
- P2. São mais de dez versões? → sim: OPÇÃO B / não: OPÇÃO C

- OPÇÃO A: Conferir por código | medições do bloco 2 | nossa | P | sim | não entende descrição
- OPÇÃO B: Ordenar pela semelhança com o texto | CLAP da LAION | Apache-2.0 | M | falta teste | não mede gosto nem defeito **(recomendada)**
- OPÇÃO C: Ouvir lado a lado | página de escuta | nossa | P | sim | tempo da pessoa

### Bloco 7. Música ao vivo (só informação)

**O que é.** O modelo toca sem parar e muda na hora (H011).

| Forma | Prós | Contras | Licença | Roda aqui? |
|---|---|---|---|---|
| **A. Camadas prontas que entram e saem (recomendada)** | leve; repetível; serve a jogo | só varia dentro do que foi feito | nossa | sim |
| B. Magenta RealTime 2 ou 3 | muda conforme texto e som | feito primeiro para Apple; tempo real nesta placa não confirmado; quebra a regra de repetir | Apache-2.0 / CC BY 4.0 (com crédito) | não confirmado |

O uso interessante do Magenta RealTime 3 aqui não é ao vivo: ele gera acompanhamento por papel (baixo, bateria, outros) para um áudio que entra. Fora do tempo real, seria candidato a **acompanhar uma voz**.

**Riscos.** Placa ocupada o tempo todo; nada se repete. **Como provar.** Não proponho teste ao vivo agora.

#### Fluxo
Caso de uso: a trilha muda enquanto o público interage.
Itens: H011
- P1. As mudanças possíveis são conhecidas antes? → sim: OPÇÃO A / não: P2
- P2. Pode ser gravado e escolhido depois? → sim: OPÇÃO B / não: OPÇÃO C

- OPÇÃO A: Camadas prontas por estado | música por código em partes | nossa | M | sim | só varia no que foi feito **(recomendada)**
- OPÇÃO B: Gerar antes várias versões | blocos 1 e 2 | a do modelo | M | falta teste | não reage na hora
- OPÇÃO C: Modelo tocando ao vivo | Magenta RealTime 3 | Apache-2.0 / CC BY 4.0 | X | não confirmado | não se repete; ocupa a placa

### Os modelos lado a lado

**Licença e dados de treino**

| Modelo (data) | Código / pesos | Comercial? | Dados de treino declarados e risco |
|---|---|---|---|
| Stable Audio 3 (20/05/2026) | MIT / Stability Community | sim, até US$ 1 milhão de receita por ano, com cadastro obrigatório | 1.278.902 gravações: AudioSparx licenciado e Freesound, com filtro. **Menor risco** |
| ACE-Step 1.5 (02/2026; XL 04/2026) | MIT / MIT | sim | a ficha diz licenciado, livre de royalties e sintético; o artigo não lista as fontes. Risco médio |
| ACE Music V1 Flash (11/12/2026) | Apache-2.0 / Community (TimeDomain) | sim, com condições | parte do mesmo conjunto do ACE-Step 1.5. Risco médio |
| HeartMuLa 3B (12/2026) | Apache-2.0 / Apache-2.0 | sim | não confirmado |
| MOSS-SoundEffect v2 (05/2026) | Apache-2.0 / Apache-2.0 | sim | não confirmado |
| Magenta RealTime 3 (07/12/2026) | Apache-2.0 / CC BY 4.0 | sim, com crédito | cerca de 71 mil horas de música de catálogo |
| DiffRhythm 2 (11/2025) | Apache-2.0 / Apache-2.0 | sim | não confirmado |
| MiDashengLM-Gen (08/2026) | Apache-2.0 / Apache-2.0 | sim | não confirmado; sai em 16 kHz |
| MiniMax Music 3 (08/2026) | licença própria | sim, com nome na tela e aviso de IA | não confirmado |
| YuE2 (09/2026) | pesos CC BY-NC 4.0 | pessoa física pode ganhar com o resultado; **empresa não** | não confirmado |
| YuE 1 (03/2025) | Apache-2.0 nos pesos | sim | não confirmado |
| MusicGen, AudioGen, JASCO | MIT / CC BY-NC 4.0 | **não** | não reli |
| LeVo / SongGeneration | licença própria | **não**: só pesquisa e ensino | não reli |
| SongBloom | repositório e pesos não abriram; cópias se contradizem | não confirmado | não confirmado |
| TangoFlux, AudioLDM2 | pesos só para pesquisa / CC BY-NC-SA | **não** | não reli |

**Condições do Flash** (licença, F3)
- **Receita (§4.2):** acima de US$ 500 mil por ano, somando afiliadas, avisar em 30 dias e ter licença à parte após 90.
- **Serviço de geração (§4.3):** oferecer a outros um serviço ou aplicativo feito principalmente para gerar música pede licença escrita, **com qualquer receita**. Ficam livres: música gerada dentro de um produto com outro fim principal (o texto cita editor de vídeo e jogo) e entregar só a música pronta a um cliente.
- **Treino (§5.3):** o som gerado não pode treinar nem melhorar outra IA, fora o próprio Flash e derivados. Exceção: detectar áudio de IA.
- **Crédito (§3):** produto ou integração que outros possam usar mostra «ACE Music» com link, mesmo sem fins comerciais. A música em si não precisa. Se um módulo que usa o Flash for publicado, confira este ponto antes.
- **Dono do som (§6.2):** a empresa não reclama direitos; a responsabilidade é de quem usa.

**Condições do Stable Audio 3** (Stability Community, texto de 05/07/2024, F33)
- **Cadastro:** obrigatório para uso comercial, mesmo de graça.
- **Receita:** grátis até US$ 1 milhão por ano, somando afiliadas e contando toda a receita. Acima disso a licença termina e é preciso pedir outra.
- **Dono do som:** quem gerou, até onde a lei permitir.
- **Treino:** nem o modelo nem o som gerado podem criar ou melhorar outro modelo generativo de base.
- **Crédito:** só ao distribuir o modelo ou um produto que o usa: cópia da licença, aviso e «Powered by Stability AI».

**Pesos do ACE-Step 1.5:** o metadado de licença é `mit` no pacote principal (traz o turbo, o LM de 1,7B, o VAE e o codificador de texto), no LM de 0,6B, no modelo base e na conversão GGUF usada pelo acestep.cpp (F7 e F34).

**Máquina**

| Modelo | Memória | Tempo publicado | Duração | Português cantado | CUDA obrigatório? | AMD | Formato |
|---|---|---|---|---|---|---|---|
| Stable Audio 3 Small | 1,7 a 2,4 GB; 0,8 GB de RAM só no gerador (LiteRT) | mais rápido que o real num processador de notebook | 120 s | não canta | não | dispensa placa | safetensors, TFLite, GGUF |
| Stable Audio 3 Medium | 5,1 a 6,5 GB | não confirmado aqui | 380 s | não canta | pede Flash Attention no PyTorch; o LiteRT dispensa | GGUF em Vulkan: falta teste | igual |
| ACE-Step 1.5 2B | faixa oficial de 6 a 8 GB com LM 0,6B e INT8 | 30 s para 2 min numa Radeon profissional (AMD, por terceiro) | 10 min | `pt` na lista do código; a página dos pesos não cita; qualidade não confirmada | não | guia da AMD; NaN em RX 9060 XT 16 GB no Linux | safetensors, GGUF |
| ACE-Step 1.5 XL | 12 GB ou mais | não confirmado | 10 min | igual | não | não cabe com folga | igual |
| ACE Music V1 Flash | «a partir de 8 GB»; 4,2 GB no modo por etapas; Q4 no audio.cpp 5,2 GB (RTX) | 103 s para 182 s de música numa RTX 5060 de 8 GB | 10 min | `pt` na ficha dos pesos; qualidade não confirmada | não | modelo de linguagem medido numa RX 9060 XT de 16 GB; música inteira só numa RX 9070 XT no Linux; no Windows, instalação manual | safetensors, GGUF |
| HeartMuLa 3B | Q8 de 7,7 GB | não confirmado | não reli | não | não confirmado | nenhum relato confirmado | safetensors, GGUF |
| MOSS-SoundEffect v2 | 8 a 10 GB inteiro; 4 a 5 GB no modo econômico (terceiros) | cerca de 54 s por som na 8060S | 30 s | não se aplica | não | Windows com ROCm testado por terceiro | safetensors e um `.pth`; GGUF |
| Magenta RealTime 3 | Q8 de 3,6 GB | tempo real não confirmado | contínuo | não canta letra | não | não confirmado | GGUF |
| DiffRhythm 2 | arquivos de 4,5 GB e mais | não confirmado | não reli | não confirmado | não confirmado | não confirmado | decodificador em `.bin` |
| MiniMax Music 3 | 8 GB com descarga; 22 GB de RAM (terceiro) | não confirmado | não reli | não confirmado | não confirmado | RAM não basta | parte em `.pth` |

xformers não apareceu como exigência nos modelos recomendados. **Manutenção:** audio.cpp, acestep.cpp e ACE Music têm entregas em dezembro de 2026; o código principal do ACE-Step 1.5 parou em agosto; o CLAP da LAION, em maio de 2025; o AudioLDM2, em setembro de 2024.

### Com IA ou sem IA

| | Por código (hoje) | Com modelo |
|---|---|---|
| Autoria | clara: notas e receita são nossas | fraca se for só texto; melhora com edição humana |
| Repetir igual | sim, por construção | só guardando o WAV |
| Mudar uma nota | sim | refaz o trecho inteiro |
| Texto livre | não | sim |
| Timbre realista | limitado | melhor, com sorteio |
| Voz cantada | não | sim, qualidade a testar |
| Disco e placa | nada | 2 a 7 GB por modelo e fila |

**Melhor caminho para «música feita por nós»:** partitura e receita por código como versão final; IA para esboço, efeito difícil e canção-guia.

### Mesma semente, mesmo som?

- **Na narração daqui:** o Qwen3-TTS deu arquivos idênticos em 3 de 3 repetições com a mesma semente. Ajudou descartar a primeira geração após carregar.
- **No audio.cpp:** numa Radeon 8060S, repetir com os mesmos ajustes deu bytes iguais. Mudar o ajuste ou o tamanho do lote muda o resultado (F1).
- **No acestep.cpp:** o mesmo pedido, duas vezes no mesmo processo, saiu diferente em Vulkan e ROCm. Processo novo dá sempre a primeira música (F5).
- **Decisão:** semente fixa, processo novo e lote de um ajudam. A garantia é o WAV guardado com hash. Driver ou versão nova pode mudar o som.

### De quem é a música, e o que as plataformas pedem

- **Brasil, lei:** autor é pessoa física criadora (Lei 9.610/98, art. 11). Música só de IA tende a não ter autor protegido. Isso é dedução nossa, não regra expressa.
- **Brasil, tribunal:** em 2025, o TJSC, em decisão provisória no caso de um parque contra o Ecad, não aceitou que música de IA fique automaticamente livre de cobrança. Li por fontes secundárias, não o acórdão.
- **Brasil, projeto:** o PL 2338/2023 passou no Senado e **não é lei**. Na Câmara está em urgência; em 21/12/2026 constava como não apreciado no plenário.
- **Estados Unidos:** para o Copyright Office (janeiro de 2025), só o texto do pedido não torna a pessoa autora. Arranjo, seleção e mudança humana podem ser protegidos. Em 02/03/2026 a Suprema Corte não aceitou rever o caso Thaler.
- **YouTube, aviso:** é preciso declarar conteúdo realista gerado por IA, e a lista cita música gerada que seja o foco do vídeo. Música de fundo não está explícita na página. Declarar não reduz, por si, alcance nem ganho.
- **Content ID:** só aceita quem tem direito exclusivo; efeitos, bases e material sem exclusividade ficam fora. **Não registre música de IA.** Um terceiro ainda pode reclamar o som: guarde a ficha de origem e o WAV como prova.
- **Meta e TikTok:** não pesquisei. Fica para a frente de direitos.

Não é parecer jurídico. Para uma marca ou jingle, consulte um profissional.

### Quais IAs ajudam as outras frentes

| Necessidade | Melhor candidato | Situação |
|---|---|---|
| Texto para efeito | Stable Audio 3 Small SFX; MOSS v2 | testar os dois |
| Continuar ou refazer trecho | Stable Audio 3; ACE-Step 1.5 | testar; colar o original fora do trecho |
| Mudar o estilo | ACE-Step 1.5 (`cover`) | testar; ruim para manter a melodia exata |
| Acompanhar uma voz | ACE-Step 1.5 base; Magenta RealTime 3 | não confirmado; depois dos primeiros testes |
| Separar instrumentos | HTDemucs (62 MB em Q8) | funciona bem segundo os autores, mas **a licença dos pesos é incerta**: o próprio autor diz isso. O audio.cpp lista como MIT |
| Separar instrumentos, licença mais clara | Mel-Band RoFormer (252 MB, listado MIT) | conferir a origem do peso antes |
| Separar fala, música e efeitos | DBS (19 MB, Apache-2.0) | sai em mono; bom para rascunho |
| Achar a batida | Beat This (MIT nos dois) | útil para cortes no ritmo |
| Áudio para notas | dettato, basic-pitch (Apache-2.0) | depende de teste |
| Voz cantada em português | ACE Music V1 Flash; ACE-Step 1.5 | teste de escuta com nativo |

## 3. Tabela de cobertura

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| [H001] | Descrever e receber música | `musicgen.py` com clima em JSON; IA só para esboço | Stable Audio 3 Small ou ACE-Step 1.5 | 2 | M | texto livre só com modelo |
| [H002] | Canção com letra | voz gravada sobre base própria | ACE-Step 1.5 ou ACE Music V1 Flash | 2 | M | pt-BR depende de teste de escuta |
| [H003] | Imitar o clima de um áudio | reusar instrumentos e mesa da faixa; medir cor e volume | referência no ACE-Step 1.5 | 3 | M | só áudio próprio ou licenciado |
| [H004] | Costurar duas músicas | ponte em partitura ou emenda no compasso | `repaint` do ACE-Step + colagem do original | 3 | M | fora da emenda, diferença zero |
| [H005] | Melodia, acordes ou bateria como guia | rearranjo por código em `pixelstudio/som` | partitura ABC no Flash; `cover` no ACE-Step | 3 | M | bateria-guia por IA não confirmada |
| [H006] | Várias respostas com nota | 8 sementes por código + defeito + medição | mesmas notas sobre saídas de IA; CLAP | 2 | M | essencial; não precisa de download |
| [H007] | Ensinar o próprio estilo | receita de estilo em JSON | LoRA no Stable Audio 3 Small | 4 | P (receita); G (LoRA) | LoRA do ACE-Step não cabe em 8 GB |
| [H008] | Som a partir das imagens | marcas de ação + som por código | marcas + Stable Audio 3 SFX ou MOSS v2 | 5 | M | nenhum modelo de vídeo limpo e que caiba |
| [H009] | Ler música e devolver a ficha | `music.py` + detector de tom em numpy | CLAP com lista de climas; ACE-Step «entender» | 6 | M | descrição livre exige revisão |
| [H010] | Conferir se o som bate com o pedido | CLAP da LAION no processador | medição por código; escuta | 6 | M | converter o pickle; não mede gosto |
| [H011] | Tocar o modelo ao vivo | nenhuma IA: camadas prontas por estado | Magenta RealTime 3 | 7 | X (IA) | só informação; não se repete e ocupa a placa |

Esforço é estimativa. Todo «M» com IA conta que o bloco 1 já existe e que o modelo passou no teste.

## 4. O que este assunto diz sobre ter ou não um módulo de áudio

**A IA sozinha não justifica um módulo.** Ela justifica **uma interface de motor de som**, que um módulo de áudio usaria junto com os outros.

**Compartilhar**
- **Formato:** WAV imutável com ficha de origem, igual para som gravado, por código ou por IA.
- **Motor:** a interface do bloco 1, a fila e o supervisor de placa.
- **Cache:** por hash do pedido, do peso e do motor. O padrão do limpador de voz já serve.
- **Conferência:** um só medidor de volume, pico, estalo, silêncio, andamento e tom.
- **Tela:** ouvir várias versões lado a lado, com nota e motivo do descarte.

**Deixar onde está**
- **Narração** e as vozes próprias: contrato, aprovação e transcrição são outros. Dividir só o supervisor de placa.
- **Partituras aprovadas** do estúdio e o gerador do anúncio: mudar o lugar arrisca mudar o som.
- **Mixagem da Edição** no FFmpeg: ela recebe o WAV pronto.

**Sentido da dependência:** Edição, animação e jogo recebem um WAV. Nenhum deles conhece o modelo.

## 5. Perguntas em aberto

### Só um teste responde

Ordem sugerida. **Cada download pede o ok do usuário**; os tamanhos são os publicados em 28/12/2026.

| # | O que testar | Download | Disco | Passa se | Ok do usuário para |
|---|---|---|---|---|---|
| 0 | H006 por código: 8 sementes com nota | nada | menos de 1 GB | defeito plantado é sempre descartado; repetir dá o mesmo WAV | nada |
| 1 | audio.cpp Vulkan + Stable Audio 3 Small SFX e Music (Q8) | 0,1 + 1,7 + 1,7 GB | 5 GB | gera sem NaN; mesmo pedido em processo novo dá bytes iguais; até 60 s por som de 10 s; metade dos sons serve | baixar; cadastro e licença da Stability |
| 2 | MOSS-SoundEffect v2 (Q8), às cegas contra o 1 | 4,0 GB | 6 GB | até 7,5 GB de placa; até 2 min por som; ganha em pelo menos 6 de 10 pedidos | baixar |
| 3 | CLAP da LAION | 0,8 GB | 2 GB | 8 de 10 sons errados na metade de baixo; roda no processador | baixar; abrir e converter um pickle |
| 4 | ACE-Step 1.5 turbo no acestep.cpp, com LM de 0,6B | cerca de 4,2 GB | 7 GB | até 7,5 GB de placa e sem travar; 3 de 3 iguais em processo novo; emenda aceita; fora dela, diferença zero após a colagem | baixar |
| 5 | ACE Music V1 Flash (Q4) cantando em pt-BR | 4,9 GB | 7 GB | até 7,5 GB de placa; Whisper erra até 15% das palavras; nativo aprova o sotaque | baixar; aceitar a licença |

- Tudo soma cerca de 17,5 GB de download e 28 GB de disco. O disco C tinha 338 GB livres.
- **Pare no primeiro que resolver.** O 2 só faz sentido se o 1 não bastar; o 5, só se houver canção em vista.
- Os limites de tempo e de acerto são propostas minhas, não números de fabricante.
- Treino de LoRA fica fora: só depois de o teste 1 aprovar o som do Stable Audio 3.

Perguntas que esses testes fecham:
- O audio.cpp em Vulkan é estável nesta placa? (1, 2 e 5)
- O aviso de NaN do ACE-Step acontece também em Vulkan e com 8 GB? (4)
- O Stable Audio 3 SFX faz bem som curto, já que a página recomenda 20 s ou mais? Teste gerando 20 s e cortando. (1)
- Texto em português funciona nos modelos de efeito e no CLAP, ou é preciso traduzir? (1 e 3)
- 16 GB de RAM bastam com o resto do sistema aberto? (4 e 5)

### Só o usuário responde

1. **Quer IA na música final, só em esboço, ou em nada?** Recomendo só esboço e efeitos.
2. **Autoriza baixar o teste 1** e fazer o cadastro da Stability? O cadastro e o aceite são da pessoa.
3. **A receita anual passa de US$ 500 mil ou de US$ 1 milhão?** Isso muda as licenças do Flash e da Stability.
4. **Os canais publicam como pessoa ou como empresa?** Decide o YuE2.
5. **A regra «sem LLM local» vale para modelo de linguagem que só planeja música** (ACE-Step, Flash)? Entendo que é outro uso, mas a regra é do usuário.
6. **Haverá canção cantada?** Se não, os testes 4 e 5 perdem prioridade.

## 6. Fontes

Acesso em 28/12/2026.

| | Link | O que sustenta |
|---|---|---|
| F1 | https://github.com/0xShug0/audio.cpp , `docs/model_licenses.md`, versão 0.9.9 e relatos 1839, 1937, 1938 e PR 1698 | licença, versões Windows, modelos, falhas em Vulkan, repetição igual na 8060S |
| F2 | https://huggingface.co/audio-cpp/audio.cpp-gguf | tamanhos dos pesos em GGUF |
| F3 | https://github.com/ACE-Music/ACE-Music-V1-Flash e https://huggingface.co/ACE-Music/ACE-Music-V1-Flash | licença (`LICENSE`); `pt` no metadado `language` do README do Hugging Face; medição do modelo de linguagem na RX 9060 XT em `docs/INSTALL.md` e `acemusic/backend/README.md`; RX 9070 XT em `docs/RESULTS.md` |
| F4 | https://arxiv.org/html/2612.40640 | conjunto de treino do Flash, piora em músicas longas, partitura e SheetSage2 |
| F5 | https://github.com/ServeurpersoCom/acestep.cpp , relatos 130, 136, 139 e 140 | versão C++, tamanhos, falhas em AMD, repetição e emenda |
| F6 | https://github.com/ACE-Music/ACE-Step-1.5 , `docs/en/GPU_COMPATIBILITY.md`, `docs/en/LoRA_Training_Tutorial.md`, `acestep/constants.py`, relato 1389 | faixas de memória, LoRA com 16 GB, `pt` na lista, NaN na RX 9060 XT |
| F7 | https://huggingface.co/ACE-Music/Ace-Step1.5 e https://arxiv.org/abs/2602.00744 | licença MIT dos pesos, declaração dos dados de treino |
| F8 | https://www.amd.com/en/blogs/2026/commercial-grade-ai-music-generation-on-amd-ryzen-ai-and-radeon-ace-step-1-5.html e https://www.tweaktown.com/news/110042/ai-music-generation-comes-to-amd-ryzen-ai-processors-and-radeon-gpus/index.html | ACE-Step em Radeon; o tempo de 30 s vem do segundo, por resumo de busca |
| F9 | https://github.com/Stability-AI/stable-audio-3 , `docs/workflows/lora.md` e `optimized/tflite/README.md` | processador, memória, LoRA, duração mínima sugerida |
| F10 | https://huggingface.co/stabilityai/stable-audio-3-optimized | licença e dados de treino |
| F11 | https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0 | licença, tamanho, duração, línguas |
| F12 | https://github.com/VladimirTalyzin/MOSS-SoundEffect_v2.0_MPS_ROCm e https://comfy.icu/extension/Linchwe__ComfyUI-MOSS-SFX | terceiros: AMD no Windows, tempo por passo, fp16 quebra; modo econômico (este por resumo de busca) |
| F13 | https://huggingface.co/HeartMuLa/HeartMuLa-oss-3B | licença e línguas |
| F14 | https://github.com/hkchengrex/MMAudio | memória, dados e licença |
| F15 | https://github.com/SonyResearch/Woosh | pesos CC BY-NC |
| F16 | https://github.com/open-mmlab/FoleyCrafter | aviso sobre a licença do Auffusion |
| F17 | Páginas do HunyuanVideo-Foley, ThinkSound, ControlFoley e Foley-Omni no Hugging Face | licenças e tamanhos |
| F18 | https://github.com/levo-demo/LeVo (arquivo de licença) | uso só para pesquisa e ensino |
| F19 | Páginas do YuE2, MiniMax Music 3, DiffRhythm 2, MusicGen, TangoFlux, AudioLDM2, MuQ e Magenta RealTime no Hugging Face e no GitHub | licenças e tamanhos |
| F20 | https://huggingface.co/laion/larger_clap_music | Apache-2.0, 776 MB, só `.bin` |
| F21 | https://github.com/adefossez/demucs (seção License) | licença incerta dos pesos |
| F22 | https://huggingface.co/nvidia/music-flamingo-hf | só pesquisa não comercial |
| F23 | https://huggingface.co/mispeech/midashenglm-gen | Apache-2.0, 16 kHz |
| F24 | https://github.com/CPJKU/beat_this | licença do código e dos pesos |
| F25 | https://support.google.com/youtube/answer/14328491 | aviso de conteúdo gerado |
| F26 | https://support.google.com/youtube/answer/2605065 | quem pode usar o Content ID |
| F27 | https://www.copyright.gov/newsnet/2025/1060.html | posição do Copyright Office |
| F28 | https://www.planalto.gov.br/ccivil_03/leis/l9610.htm | autor como pessoa física |
| F29 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/2487262 | andamento do PL 2338/2023 em 21/12/2026 |
| F30 | https://www.conjur.com.br/2025-set-06/cobranca-de-direitos-autorais-pelo-ecad-em-tempos-de-ia/ e https://diplomatique.org.br/a-decisao-do-tribunal-de-justica-de-santa-catarina/ | caso do TJSC; secundárias, lidas por resumo de busca |
| F31 | https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityrad/windows/windows_compatibility.html | RX 9060 XT aceita no Windows 11; a página cobre até ROCm 7.2.1 |
| F32 | Deste repositório: `worker/narration/gpu_engine.py`, `verticalad/scripts/trilha/musicgen.py`, `verticalad/scripts/trilha/music.py`, `pixelstudio/som/`, `docs/index.html#fila-recursos` | o que já existe |
| F33 | https://stability.ai/community-license-agreement | cadastro, limite de receita, dono do som, treino e crédito |
| F34 | https://huggingface.co/ACE-Music/acestep-5Hz-lm-0.6B , https://huggingface.co/ACE-Music/acestep-v15-base e https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF | licença MIT de cada peso; a conversão GGUF lista `pt` |

O caso Thaler na Suprema Corte (02/03/2026) veio de escritórios de advocacia, fonte de terceiros.
