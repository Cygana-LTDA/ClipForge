# C. Tratar, restaurar, dar acabamento, misturar e finalizar

Pesquisa de 28/12/2026, só leitura. Nada foi baixado para uso, instalado ou ouvido. Toda nota de qualidade abaixo é de quem publicou, não nossa.

## 1. Resposta em 10 linhas

1. **Primeiro, a corrente de efeitos salva** (C042): uma lista ordenada, com nome e versão. Quase todos os 89 itens viram um elo dela.
2. **O FFmpeg 9.0 resolve bem** filtros, equalizador, compressor, gate, zumbido fixo, eco por convolução, modulações simples, medição e volume final.
3. **O FFmpeg resolve mal** som estourado, estalo e crepitação, e não tem filtro próprio para eco de sala, respiração, P e B ou vento.
4. **A maior surpresa:** os pacotes `@audio/*` (licença MIT, Node e navegador) cobrem justamente essa falta. São de um autor só e muito novos: provar antes de adotar.
5. **Eco de sala:** o limpador que já temos tira só uma parte. Há duas saídas: um cálculo com licença MIT, mais leve, e um modelo mais forte, com pesos GPL-3.
6. **Separar voz e música:** começar pelo Inworld v1.5, que já está na pasta de teste. Os pesos são Apache-2.0.
7. **Separar bateria e baixo:** SCNet-large é o caminho mais defensável. HTDemucs sai: o autor retirou a etiqueta MIT dos pesos em 31/08/2026.
8. **Efeitos criativos:** numpy nosso e FFmpeg bastam. O pedalboard é GPL-3 e não faz falta.
9. **Volume por destino:** só Spotify e Apple Podcasts publicam número. YouTube e Meta não o informam nas páginas que abri, e do TikTok não achei nada oficial.
10. **Não vale agora:** 5.1, instrumento solto por IA fora dos quatro grupos, e restauração que recria a voz.

## 2. O que as fontes respondem

### Filtros do FFmpeg: até onde vão

Opções lidas no FFmpeg 9.0 local. Comportamento lido na documentação e no código.

| Filtro | Serve para | Limite |
|---|---|---|
| `adeclip` | estouro leve | Só interpola pelo passado do som (autorregressivo). Teste do audiojs, fala a 7 dB: 12,1 dB, contra 24,1 do pacote deles |
| `adeclick` | clique digital curto | No mesmo teste tira 8 dB de um estalo, contra 34, e altera milhares de amostras de som limpo |
| `afftdn` | ruído constante | Já em uso. Precisa do perfil medido e atrasa 1.200 amostras. Não segue ruído que muda |
| `anlmdn` | chiado leve | Força difícil de acertar. Sem vantagem sobre o que já temos |
| `arnndn` | ruído em fala | Exige arquivo de modelo, só 48 kHz, 22 faixas. O DeepFilterNet3 já cobre |
| `deesser` | «s» | Não se escolhe a frequência em Hz. `f` é quanto do original fica |
| `adynamicequalizer` | corte só quando precisa | Limiar é amplitude; corta o dobro do pedido, com regra conhecida. O problema é a lentidão: 50 a 460 ms (medido em L) |
| `mcompand` | compressor por faixa | Tudo num texto só, sem automação. Melhor `acrossover` com um `acompressor` por faixa |
| `acompressor` | compressor | Bom. Tem modo para cima (`mode=upward`) e mistura (`mix`) |
| `agate` | gate e expansor | Bom. `range` limita quanto baixa |
| `dialoguenhance` | voz no centro | Entra estéreo e sai em três canais. Não serve para voz mono nem sai pronto para o vídeo |
| `speechnorm`, `dynaudnorm` | igualar volume | Mexem no ganho o tempo todo e sobem o fundo. `speechnorm` age a cada meia onda |
| `bandreject` em série | zumbido fixo | Bom em 60 Hz e múltiplos. Não acha a frequência nem segue se ela variar |
| `afir` | eco por convolução | Bom, até 60 s. Fixar `gtype`, porque o padrão mexe no ganho sozinho |
| `afreqshift` | deslocar frequências | Bom |
| `aexciter` | brilho | Só de 2 a 12 kHz. Fácil de exagerar |
| `asubboost`, `virtualbass` | grave | `virtualbass` sai em 2.1 e precisa voltar a estéreo. O nosso harmônico em numpy é mais direto |
| `atilt` | inclinar o tom | Funciona. Dois filtros de prateleira são mais previsíveis |
| `stereotools` | centro e lados | Bom para abrir, fechar e trabalhar em centro/lados |
| `surround` | estéreo para 5.1 | Estima, não recupera. Só para quem precisa entregar 5.1 |
| `sofalizer` | som em volta no fone | Exige arquivo de medidas da cabeça. SADIE II é Apache-2.0. Não vale em alto-falante |
| `loudnorm` | volume final | Com duas passadas é linear só se pico e variação couberem. Se não, **muda para dinâmico sem falhar** |
| `alimiter` | limitador | Lê pico de amostra, não pico real. A Edição já resolve subindo para 192 kHz antes |
| `asoftclip` | aparar pico | `oversample` vem em 1. Usar 4 ou mais para não criar aspereza |
| `sidechaincompress` | um som abaixa outro | Perde os últimos blocos quando uma entrada acaba. O anúncio já contorna |

### Ordem da cadeia

A regra da iZotope é tratar primeiro o dano mais fundo, porque o passo seguinte o amplia. O artigo dela vai de estouro para alinhamento de canais, estalos, zumbido, ruído constante e ruído variável. O `@audio/chain` diz seguir a ordem do assistente do RX 12: estouro, estalo, zumbido, ruído, eco, «s». O `cathar`, outro projeto aberto, usa ordem parecida, mas tira o vento antes do estouro.

**Ordem recomendada aqui:**
1. estouro
2. alinhamento dos canais
3. estalo e crepitação
4. P e B, vento e corte de graves
5. zumbido
6. ruído ou limpador
7. eco de sala
8. respiração
9. tom
10. «s»
11. compressão
12. volume
13. limitador

Dois motivos concretos: o corte de graves «toca» em cima de um estalo e o espalha; e o ruído constante parece um eco que nunca acaba, então o eco vem depois. O «s» fica depois do tom porque a clareza o aumenta, como a Edição já faz.

### Restauração por modelo

| Modelo | Código | Pesos | Inventa som? | Situação |
|---|---|---|---|---|
| DeepFilterNet3 0.5.6 | MIT ou Apache-2.0 | os mesmos; o autor deixou isso escrito em 06/11/2026 | não, só filtra | Instalado. Treinou com eco em 10% das misturas e tira parte dele |
| Inworld v1.5 | Apache-2.0 | Apache-2.0 | não | Na pasta de teste. **Mantém o eco da sala**; a v1 tirava a cauda. Dados: CC BY, ODC-By e dados comprados |
| anvuew `dereverb_room` | MIT (arquitetura) | **GPL-3.0** | pouco | 29,4 M de parâmetros, 118 MB, ou 60 MB em ONNX. Dados de voz não informados |
| audiojs `restore` | MIT | **OpenRAIL**, com restrições de uso | **sim**, acima do limite do som | 36 MB. Inglês, francês e russo; sem teste em português nem de palavras erradas |
| Sidon v0.1 | MIT | MIT | **sim**, refaz a voz | No artigo, o reconhecimento de fala erra mais depois dele que no som ruidoso. O artigo cita o EARS (não comercial) entre os dados |
| SGMSE+ 48 kHz | MIT | MIT na etiqueta | **sim**, é difusão | Treinado no EARS, que é CC BY-NC. Lento por natureza; tempo não confirmado |
| Resemble Enhance | MIT | MIT na etiqueta | **sim** | 713 MB. Código sem mudança desde 12/2024 |
| VoiceFixer | MIT | CC BY 4.0 (Zenodo 5600188) | **sim** | Comercial com crédito; continua refazendo a voz |
| AP-BWE | MIT | MIT, escrito pelo autor | **sim**, só o agudo que falta | Não tira eco nem ruído |
| ClearerVoice (MossFormer2 48 kHz) | Apache-2.0 | Apache-2.0 | não confirmado | Tira ruído. Repete o papel do que já temos |
| FlowSE | não confirmado | não confirmado | não confirmado | O repositório parente que achei (FlowMSE) não declara licença |

**WPE**, o método clássico contra eco, tem código livre (`nara_wpe`, MIT), mas o método tem patente da NTT. O Google Patents mostra US8467538 ativa até 02/03/2030 e US8848933 até 21/07/2031. As famílias listam EUA, Japão e China; Brasil não aparece. Isto é leitura de registro, não parecer jurídico. O `dereverb` do audiojs usa WPE; o modelo anvuew, não.

### Separação de fontes

| Modelo | Separa | Pesos | Nota de voz (SDR) | Tempo na CPU deles* |
|---|---|---|---|---|
| Inworld v1.5, modo `vocals` | voz e resto | Apache-2.0 | não publicada | não publicado |
| Mel-Band RoFormer (Kim) | voz e resto | MIT na ficha; dados de treino não ditos | 12,1 | 1,4× |
| SCNet-large | voz, bateria, baixo, resto | MIT, confirmado pelo autor em 17/07/2026 | 11,0 | 2,1× |
| SCNet | os mesmos quatro | MIT, idem | 9,9 | 0,7× |
| MRX | fala, música, efeitos | MIT (MERL) | – | 0,2× |
| TIGER-DnR | fala, música, efeitos | Apache-2.0 | – | 7,5 a 23× |
| HTDemucs | quatro ou seis | **sem licença clara** | 8,9 | 1,4× |
| BS-RoFormer (anvuew) | voz e resto | GPL-3.0 | não comparada | não publicado |
| BS-RoFormer SW (seis grupos) | também guitarra e piano | **sem licença** | não comparada | não publicado |
| Open-Unmix `umxhq` / `umxl` | quatro | MIT / **não comercial** | 6,8 / – | 0,2× / – |
| SAM Audio (Meta) | o que o texto pedir | licença própria, acesso com login | – | pede placa CUDA; 5,1 GB no menor |

\* Vezes a duração do som, num Apple M4 Max ocupado, medido pelo audiojs. **Não é o tempo da nossa máquina.**

- **Risco que sobra nos SCNet:** o treino usou MUSDB18-HQ, de uso educacional. O autor liberou os pesos, mas se o termo do conjunto alcança os pesos ninguém resolveu.
- **Demucs, nas palavras do próprio repositório:** a licença dos pesos não é clara. Em 2022 o autor já dizia que eram só para fins científicos.
- **Na nossa placa:** o PyTorch ROCm instalado é o primeiro caminho. O DirectML é tratado pela Microsoft como legado; o Windows ML oferece hoje um provedor AMD e um WebGPU. Memória e tempo na RX de 8 GB: só teste.
- **Música feita aqui não precisa de separador:** as faixas já nascem separadas. Basta guardá-las.

### Volume por destino

| Destino | O que está publicado | Fonte |
|---|---|---|
| TV europeia, EBU R 128 v5.0 (11/2023) | −23 LUFS; pico real até −1 dBTP | EBU |
| Streaming de emissora, EBU R 128 s2 v3 (2023) | −23 com metadados; sem eles, provisoriamente −20 a −16 | EBU |
| Spotify | −14 LUFS e −1 dBTP; −2 se for mais alto. Abaixo do alvo, sobe só até sobrar 1 dB | Spotify |
| Apple Podcasts | −16 ±1, pico até −1 | Apple |
| YouTube | Página de envio lida em parte, sem número. «Volume estável» vem ligado. O −14 é de terceiros | Google |
| Instagram e Facebook | Dizem levar tudo ao mesmo volume, sem publicar o número | Meta, 2023 |
| TikTok | Nada oficial encontrado. Terceiros divergem entre −10 e −16 | – |

A medida mudou de edição neste mês: **ITU-R BS.1770-6**, aprovada em 15/12/2026. Ela ainda descreve o estéreo pelo mesmo tipo de filtro. Não comparei linha a linha com a anterior.

## 3. Blocos de construção e fluxos

### B1. Corrente de efeitos salva

Lista ordenada de elos `{efeito, versão, valores, mistura}`, com nome.

- **Formas:** (a) lista no documento, traduzida para FFmpeg e numpy; (b) grafo livre com ramos; (c) hospedar plug-ins VST3 com pedalboard (GPL-3).
- **Recomendada:** (a), com «mistura» em cada elo. Isso já dá compressão paralela sem grafo.
- **Base:** `voice` na Edição, com ordem fixa. As receitas salvas mudam de identidade quando o som muda.
- **Riscos:** cada filtro atrasa um tanto. O motor precisa declarar e descontar o atraso de cada elo, senão a mistura e o «ouvir a diferença» soam ocos.
- **Prova:** elo neutro devolve o original; corrente dividida em dois trechos soa igual à inteira.

#### Fluxo
- Caso de uso: aplicar a mesma «voz de rádio» em todos os episódios.
- Itens: C042, C050, C073, C076, C078
- P1. É só limpar grave inútil antes de somar? → sim: OPÇÃO A / não: P2
- P2. Quer ouvir só o que o efeito mudou? → sim: OPÇÃO B / não: P3
- P3. A ordem é uma fila simples? → sim: OPÇÃO C / não: P4
- P4. Precisa de um plug-in de fora? → sim: OPÇÃO E / não: OPÇÃO D
- OPÇÃO A: Limpeza por faixa | highpass e dcshift do FFmpeg | GPL à parte | P | sim | nada audível
- OPÇÃO B: Ouvir a diferença | depois menos antes, alinhado | nosso | P | sim | exige atraso exato
- OPÇÃO C: Corrente em fila (recomendada) | lista salva com mistura por elo | nosso | M | sim | não tem ramos
- OPÇÃO D: Corrente com ramos e envios | grafo com envio antes ou depois | nosso | G | sim | tela mais difícil
- OPÇÃO E: Plug-in VST3 | pedalboard como programa à parte | GPL-3 | M | sim | depende de plug-in de terceiro

### B2. Equalizador e filtros

- **Formas:** (a) FFmpeg (`equalizer`, `highpass`, `lowpass`, `bandpass`, `bandreject`, prateleiras); (b) curva única em numpy, de fase mínima; (c) `@audio/eq`.
- **Recomendada:** (a) para ajuste fixo. (b) para curvas livres.
- **Base:** corte de graves, corpo e clareza na Edição; `_minima` em `pixelstudio/som/espaco.py`; `_celular` em `compor.py`.
- **Riscos:** a curva desenhada na tela tem de sair da mesma conta do render.
- **Prova:** varredura de tons; ganho medido a menos de 0,2 dB do pedido.

#### Fluxo
- Caso de uso: uma frequência incomoda ou o tom está errado o tempo todo.
- Itens: C001, C002, C003, C004, C005, C006, C007, C055
- P1. O problema está só no centro ou só nos lados? → sim: OPÇÃO D / não: P2
- P2. É tirar uma ponta inteira ou imitar telefone? → sim: OPÇÃO A / não: P3
- P3. É um apito fino, sempre no mesmo tom? → sim: OPÇÃO B / não: P4
- P4. Quer controles simples, de poucas faixas? → sim: OPÇÃO E / não: OPÇÃO C
- OPÇÃO A: Cortar grave, agudo ou os dois | highpass, lowpass, bandpass | GPL à parte | P | sim | tira também o que é útil ali
- OPÇÃO B: Corte estreito | bandreject do FFmpeg | GPL à parte | P | sim | erra se o tom variar
- OPÇÃO C: Faixas livres (recomendada) | equalizer: frequência, ganho, largura | GPL à parte | P | sim | pede ouvido treinado
- OPÇÃO D: Centro e lados | stereotools e equalizer | GPL à parte | P | sim | não age em som mono
- OPÇÃO E: Faixas fixas | dez controles sobre o equalizer | GPL à parte | P | sim | pouca precisão

### B3. Dinâmica: forte, fraco, ataque

- **Formas:** (a) FFmpeg; (b) envelope em numpy; (c) `@audio/dynamics`.
- **Recomendada:** (a) para compressor, gate, expansor e faixas. (b) para moldar ataque, que o FFmpeg não tem. Igualar falas é **um ganho por fala, medido**, não um filtro que age sem parar.
- **Base:** `acompressor` na Edição, `agate` no anúncio e o nivelamento por trecho de `take_speech.py`.
- **Riscos:** gate come fim de palavra; compressor sobe o fundo.
- **Prova:** palavras erradas pelo Whisper não aumentam; diferença entre falantes abaixo de 1 LU.

#### Fluxo
- Caso de uso: o volume varia demais, ou falta impacto.
- Itens: C008, C009, C010, C011, C026, C051, C052, C056, C057
- P1. A diferença é entre pessoas ou entre trechos? → sim: OPÇÃO A / não: P2
- P2. O problema aparece só nas pausas? → sim: OPÇÃO B / não: P3
- P3. Só uma faixa do som passa do ponto? → sim: OPÇÃO C / não: P4
- P4. É o ataque da batida que está errado? → sim: OPÇÃO D / não: P5
- P5. É só uma ponta que passa do teto? → sim: OPÇÃO F / não: OPÇÃO E
- OPÇÃO A: Um ganho por fala (recomendada) | medir LUFS e corrigir cada trecho | nosso | P | sim | não age dentro da frase
- OPÇÃO B: Gate ou expansor suave | agate com range limitado | GPL à parte | P | sim | pode comer fim de palavra
- OPÇÃO C: Agir só na faixa | EQ dinâmico ou compressor por faixa | GPL à parte | M | sim | exige calibrar o limiar
- OPÇÃO D: Moldar o ataque | dois envelopes em numpy | nosso | P | sim | exagero soa artificial
- OPÇÃO E: Compressor, normal ou para cima | acompressor, mode e mix | GPL à parte | P | sim | sobe o ruído de fundo
- OPÇÃO F: Aparar a ponta | asoftclip com oversample 4 ou mais | GPL à parte | P | sim | suja se passar de uns 3 dB

### B4. Um som abre espaço para outro

- **Formas:** (a) abaixar tudo (`sidechaincompress`); (b) abaixar só as frequências em choque, em numpy; (c) curva fixa na região da voz.
- **Recomendada:** (b) para música sob fala; (a) para bombeio de propósito. O áudio é por arquivo, então dá para olhar à frente e abaixar **antes** da palavra.
- **Base:** abaixamento no anúncio e na narrativa; `lado` em `compor.py`, que é a opção (c).
- **Riscos:** bombeio audível. Medir pelo trecho todo, não por quadro.
- **Prova:** Whisper na mistura; relação entre voz e música por faixa, antes e depois.

#### Fluxo
- Caso de uso: a música cobre a fala, ou deve pulsar com a batida.
- Itens: C045, C049, C053, C077
- P1. Um evento forte deve calar todos os fracos? → sim: OPÇÃO D / não: P2
- P2. É o eco da própria voz que atrapalha? → sim: OPÇÃO C / não: P3
- P3. A queda de volume deve ser percebida? → sim: OPÇÃO A / não: P4
- P4. O choque está só em algumas frequências? → sim: OPÇÃO B / não: OPÇÃO A
- OPÇÃO A: Abaixar o som inteiro | sidechaincompress com fim protegido | GPL à parte | P | sim | a música afunda junto
- OPÇÃO B: Abrir só o que choca (recomendada) | choque medido e EQ no tempo, numpy | nosso | M | sim | mais lento que abaixar tudo
- OPÇÃO C: Eco que cede à fala | sidechaincompress só no eco | GPL à parte | P | sim | exige eco em faixa separada
- OPÇÃO D: Janela de importância | regra de prioridade em numpy | nosso | M | sim | pouco útil em vídeo

### B5. Consertar defeito

- **Formas:** (a) filtros do FFmpeg; (b) `@audio/denoise`, em Node à parte; (c) portar para numpy só o que faltar, já que a licença MIT permite.
- **Recomendada:** (b) **se passar na nossa prova**. A versão é 0.13.0, de 21/11/2026, licença MIT, Node 18 ou mais. É JavaScript puro, sem placa e sem modelo. Para zumbido fixo, (a) basta.
- **Por quê:** estouro usa interpolação e A-SPADE juntos; o conserto de estalo age só no estalo; P e B, vento e respiração têm detector próprio. No teste do autor contra o RX 12, foi igual ou melhor em quase tudo.
- **Contras:** um autor só, cerca de 4 mil instalações no mês, 22 dependências, testes feitos pelo próprio autor. Fixar versão e soma. O adendo «Krishnized» nas licenças declara que não altera a MIT.
- **Alternativa de segurança:** `cathar` (Rust, MIT ou Apache-2.0, 0.8.0 de 21/09/2026) cobre lista parecida, também de um autor só.
- **Base:** nenhuma para estes defeitos. O corte de graves ajuda no vento.
- **Riscos:** consertar o que não está quebrado. Cada conserto deve devolver o som intacto quando não acha o defeito. Som estourado de verdade não volta: é estimativa.
- **Prova:** som limpo do usuário entra e sai igual; defeitos postos por nós, com a voz limpa conhecida; escuta.

#### Fluxo
- Caso de uso: a gravação tem um defeito que se reconhece ao ouvir.
- Itens: C013, C014, C015, C016, C018, C019, C020, C023, C024
- P1. São vários defeitos ao mesmo tempo? → sim: OPÇÃO E / não: P2
- P2. É um zumbido parado no mesmo tom? → sim: OPÇÃO A / não: P3
- P3. Tem nome: estouro, estalo, P e B, vento, respiro? → sim: P4 / não: OPÇÃO D
- P4. Acontece só uma ou duas vezes? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Cortes no zumbido e múltiplos | bandreject em série | GPL à parte | P | sim | erra se o tom variar
- OPÇÃO B: Conserto próprio de cada defeito (recomendada) | @audio/denoise em Node, versão fixa | MIT | M | sim, falta provar | autor único, projeto novo
- OPÇÃO C: Baixar o trecho à mão | automação de volume no ponto | nosso | P | sim | abaixa a fala junto
- OPÇÃO D: Pincel no espectro | marcar tempo e frequência, numpy | nosso | G | sim | precisa de tela nova
- OPÇÃO E: Assistente na ordem certa | medir, propor corrente, a pessoa aceita | nosso e MIT | M | sim | depende da opção B

### B6. Ruído e voz por cima

- **Formas:** (a) `afftdn`; (b) DeepFilterNet3; (c) Inworld v1.5.
- **Recomendada:** manter (a) e (b). Oferecer (c) como opção pesada quando há gente ou música por cima.
- **Base:** tudo já testado em `artifacts/audio-2026-12/relatorios/limpadores.md`: multidão, 3 palavras erradas em 50 no Inworld, 10 no DeepFilterNet3; cerca de 80 s de placa por minuto de som.
- **Riscos:** com duas vozes juntas, o Inworld guarda a mais alta. O modo `both` guarda todas e não foi testado.
- **Prova:** as mesmas cenas, com `both`; escuta do usuário.

#### Fluxo
- Caso de uso: a fala está coberta por barulho, música ou outras vozes.
- Itens: C012, C021, C022
- P1. A voz já está limpa, só pouco clara? → sim: OPÇÃO D / não: P2
- P2. O barulho é constante, como ventilador? → sim: OPÇÃO A / não: P3
- P3. Há gente ou música por cima? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Redução simples | afftdn com perfil medido, já existe | GPL à parte | P | sim | não segue ruído que muda
- OPÇÃO B: Limpador leve (recomendada) | DeepFilterNet3, já existe | MIT ou Apache-2.0 | P | sim, CPU | erra com muita gente falando
- OPÇÃO C: Limpador forte | Inworld v1.5, foreground ou both | Apache-2.0 | M | sim, placa | 80 s por minuto de som
- OPÇÃO D: Realce de clareza | EQ e compressão, já existe | GPL à parte | P | sim | não recupera fala coberta

### B7. Eco de sala

- **Formas:** (a) `dereverb` do audiojs, WPE mais redução da cauda, MIT; (b) modelo anvuew, pesos GPL-3; (c) recriar a voz com Sidon, `restore` ou SGMSE+.
- **Recomendada:** testar (a) e (b) lado a lado. No teste do autor a nota de qualidade (PESQ) foi de 1,39 para 1,53 com (a) e 2,65 com (b); o RX 12 De-reverb ajustado ficou em 1,45.
- **GPL nos pesos:** usar aqui, num programa à parte, não abre o nosso código, e o som produzido em geral não é coberto. **Distribuir** o modelo com o ClipForge traria as obrigações da GPL.
- **Base:** o limpador, que tira parte da cauda.
- **Riscos:** (a) aprende a sala com a tomada inteira: tem de rodar no original completo, e não no corte. (b) tira também os primeiros reflexos, um pouco do grave, e estraga música.
- **Prova:** voz limpa do usuário posta nas nossas salas de `sala()`, onde a resposta certa é conhecida; palavras erradas; escuta.

#### Fluxo
- Caso de uso: a voz foi gravada numa sala que ecoa.
- Itens: C017, C025
- P1. Dá para gravar de novo mais perto? → sim: OPÇÃO A / não: P2
- P2. O eco é leve e as palavras estão claras? → sim: OPÇÃO B / não: P3
- P3. Pesos GPL-3 em programa à parte servem? → sim: OPÇÃO C / não: P4
- P4. Aceita que a voz seja recriada? → sim: OPÇÃO D / não: OPÇÃO B
- OPÇÃO A: Regravar | microfone a um palmo, cômodo com pano | – | P | sim | a tomada original
- OPÇÃO B: Conta que aprende a sala | @audio/denoise, dereverb | MIT; método com patente | M | sim, CPU | tira menos eco
- OPÇÃO C: Modelo que seca a voz (recomendada) | anvuew dereverb_room em ONNX | pesos GPL-3 | M | provável, falta medir | tira um pouco de corpo
- OPÇÃO D: Recriar a voz | Sidon ou restore | MIT; OpenRAIL | M | falta medir | pode trocar palavra e timbre

### B8. Separar fontes

- **Formas:** (a) Inworld `vocals`; (b) SCNet-large; (c) Mel-Band RoFormer de Kim; (d) MRX para fala, música e efeitos.
- **Recomendada:** (a) para voz e fundo, porque a licença é a mais limpa. (b) para quatro grupos. (d) quando o som vem de um vídeo pronto.
- **Base:** Inworld v1.5 e PyTorch ROCm já estão na máquina, fora do produto. Falta a cola.
- **Riscos:** vaza som entre os grupos. O resto é estimado, e a soma pode não bater. Para só abaixar a bateria, tirar uma parte da bateria estimada do som original soa melhor que remontar tudo.
- **Pesos em `.ckpt`** podem conter código: preferir `safetensors` ou ONNX.
- **Licença da música:** separar não dá direito sobre a gravação.
- **Prova:** músicas nossas, cujas faixas conhecemos. É material próprio e mede de verdade.

#### Fluxo
- Caso de uso: mexer só na voz ou na bateria de uma música pronta.
- Itens: C027, C028, C029, C088
- P1. A música foi feita aqui? → sim: OPÇÃO A / não: P2
- P2. Basta separar voz e fundo? → sim: OPÇÃO B / não: P3
- P3. São fala, música e efeitos de um vídeo? → sim: OPÇÃO D / não: P4
- P4. É bateria ou baixo? → sim: OPÇÃO C / não: OPÇÃO E
- OPÇÃO A: Usar as faixas originais (recomendada) | guardar cada faixa no render | nosso | P | sim | nada
- OPÇÃO B: Voz e fundo | Inworld v1.5, modo vocals | Apache-2.0 | M | provável, falta medir | voz perde brilho sob bateria
- OPÇÃO C: Quatro grupos | SCNet-large | MIT; treino em dado educacional | M | falta medir | algum vazamento
- OPÇÃO D: Fala, música, efeitos | MRX em ONNX | MIT | M | provável, CPU | separação grosseira
- OPÇÃO E: Instrumento solto | nenhum com licença limpa hoje | – | – | não | esperar ou pedir as faixas

### B9. Lugar, eco e repetição

- **Formas:** (a) as nossas salas e filtros em numpy; (b) `afir` e `aecho`; (c) `@audio/reverb` (placa, mola, shimmer); (d) pedalboard, GPL-3.
- **Recomendada:** (a). `sala()` já calcula paredes e cauda por faixa de frequência. Falta expor o tempo por faixa, aceitar uma resposta gravada e fazer repetição no tempo da música.
- **Resposta de lugar real:** gravar a nossa, com um estalo ou uma varredura. O acervo do MIT não declara licença. Outros acervos: não confirmado.
- **Base:** `espaco.py`, `base.py`, `musicgen.py`.
- **Riscos:** o FFmpeg não faz laço com retorno entre filtros: shimmer e congelar pedem numpy.
- **Prova:** tempo de queda medido por faixa; em mono, o timbre não cava.

#### Fluxo
- Caso de uso: pôr um som num lugar ou fazê-lo repetir.
- Itens: C030, C031, C032, C043, C044, C046, C047, C048
- P1. São repetições que se contam, uma a uma? → sim: P2 / não: P3
- P2. Têm de cair no tempo da música? → sim: OPÇÃO A / não: OPÇÃO B
- P3. É um lugar real específico? → sim: OPÇÃO C / não: P4
- P4. A cauda deve parar no ar ou subir de tom? → sim: OPÇÃO E / não: OPÇÃO D
- OPÇÃO A: Repetição no compasso | atraso pelo mapa de tempo, numpy | nosso | P | sim | precisa do andamento
- OPÇÃO B: Eco simples | aecho ou atraso com retorno | GPL à parte ou nosso | P | sim | soa seco sem filtro
- OPÇÃO C: Resposta gravada | gravação nossa do lugar e afir | nosso | P | sim | alguém tem de gravar
- OPÇÃO D: Sala calculada (recomendada) | sala() com queda por faixa | nosso | P | sim | não é um lugar exato
- OPÇÃO E: Congelar ou brilho de oitava | cauda em laço, numpy | nosso | M | sim | uso raro

### B10. Movimento e cópias

- **Formas:** (a) FFmpeg; (b) atraso variável em numpy; (c) `@audio/effect`.
- **Recomendada:** (a) no simples, (b) para dobrar voz e alto-falante giratório. Um atraso que varia no tempo resolve quase todos.
- **Base:** `_uma_nota` e os ecos curtos de `robo.py`. Mais nada.
- **Riscos:** cópias mono e atrasadas somem ou cavam no celular. Sortear com semente fixa.
- **Prova:** mesmo pedido, mesmos bytes; volume em mono cai menos de 1 LU.

#### Fluxo
- Caso de uso: engrossar um som ou fazê-lo ondular.
- Itens: C033, C034, C035, C065, C066, C067
- P1. Deve parecer mais de uma voz? → sim: OPÇÃO B / não: P2
- P2. Deve soar errado, fora da harmonia? → sim: OPÇÃO C / não: P3
- P3. Imita a caixa giratória de órgão? → sim: OPÇÃO D / não: OPÇÃO A
- OPÇÃO A: Onda pronta | flanger ou aphaser do FFmpeg | GPL à parte | P | sim | poucos controles
- OPÇÃO B: Cópias desiguais (recomendada) | atraso e altura variando, numpy | nosso | P | sim | conferir em mono
- OPÇÃO C: Deslocar frequências | afreqshift do FFmpeg | GPL à parte | P | sim | nada
- OPÇÃO D: Giratório | dois rotores com atraso e volume, numpy | nosso | M | sim | uso raro

### B11. Sujeira e caráter

- **Formas:** (a) FFmpeg (`asoftclip`, `acrusher`, `aexciter`); (b) curva em numpy com mais amostras por dentro; (c) `@audio/saturate` e `@audio/amp`.
- **Recomendada:** (b), um só gerador de harmônicos com faixa escolhida. Ele resolve saturação, faixas, brilho e grave de celular.
- **Base:** `amplificador`, `_harmonicos_do_grave` e `_celular`, já ouvidos em músicas aprovadas.
- **Riscos:** sem amostras a mais por dentro surge aspereza. Mais alto parece melhor: comparar sempre no mesmo volume.
- **Prova:** tom puro na entrada: o que não é múltiplo dele fica abaixo de −80 dB.

#### Fluxo
- Caso de uso: o som está limpo demais, velho de menos ou sem corpo.
- Itens: C036, C037, C058, C059, C060, C061, C062, C063
- P1. Deve soar como aparelho antigo ou quebrado? → sim: P2 / não: P3
- P2. O defeito é digital? → sim: OPÇÃO A / não: OPÇÃO B
- P3. É guitarra ou instrumento amplificado? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: Menos bits e amostras | acrusher do FFmpeg | GPL à parte | P | sim | aspereza é o efeito
- OPÇÃO B: Fita, disco e rádio | faixa, chiado, estalo, oscilação, numpy | nosso | M | sim | exige desenho de som
- OPÇÃO C: Harmônicos por faixa (recomendada) | curva em numpy, 4x por dentro | nosso | M | sim | fácil de exagerar
- OPÇÃO D: Amplificador e caixa | curva e resposta da caixa por afir | nosso | M | sim | realismo pede caixa gravada

### B12. Transformar a voz e quebrar o tempo

- **Formas:** (a) `rubberband`, já no FFmpeg, muda a altura mantendo ou deslocando o timbre; (b) vocoder em numpy; (c) conversão de voz por IA, assunto da frente H.
- **Recomendada:** (a) e (b).
- **Base:** `robo.py`; `rubberband` na instalação.
- **Riscos:** picote e parada mudam o tempo: legenda e boca precisam saber, ou o efeito fica só na música.
- **Prova:** Whisper entende a fala transformada; a duração é a pedida.

#### Fluxo
- Caso de uso: virar personagem, ou fazer o som falhar e parar.
- Itens: C041, C064, C068, C069
- P1. É para o som falhar, repetir ou parar? → sim: P2 / não: P3
- P2. Deve perder velocidade até parar? → sim: OPÇÃO A / não: OPÇÃO B
- P3. A voz deve cantar por um instrumento? → sim: OPÇÃO C / não: P4
- P4. Deve parecer outra pessoa de verdade? → sim: OPÇÃO E / não: OPÇÃO D
- OPÇÃO A: Parada de fita | releitura cada vez mais lenta, numpy | nosso | P | sim | nada
- OPÇÃO B: Picote no compasso | repetir fatias com emenda, numpy | nosso | P | sim | precisa do andamento
- OPÇÃO C: Vocoder | envelope da fala em outro som, numpy | nosso | M | sim | perde um pouco de clareza
- OPÇÃO D: Altura e timbre (recomendada) | rubberband no FFmpeg | GPL à parte | P | sim | exagero soa artificial
- OPÇÃO E: Outra voz por IA | ver a frente H | ver H | – | ver H | consentimento e licença

### B13. Largura, em volta e mono

- **Formas:** (a) centro e lados; (b) binaural com `sofalizer`; (c) 5.1 com `surround` ou mistura própria.
- **Recomendada:** (a) com conferência em mono sempre. (b) só para fone.
- **Base:** lado e distância em `espaco.py`, já com cuidado para mono.
- **Riscos:** celular soma os lados; o que foi aberto por atraso some.
- **Prova:** volume e tom por faixa, estéreo contra mono.

#### Fluxo
- Caso de uso: abrir o som sem perder nada no celular.
- Itens: C038, C039, C040, C089
- P1. Quer só conferir o que some em mono? → sim: OPÇÃO A / não: P2
- P2. O destino toca mais de dois canais? → sim: OPÇÃO D / não: P3
- P3. Quem ouve estará de fone? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Conferência em mono | somar e medir por faixa | nosso | P | sim | só avisa
- OPÇÃO B: Centro e lados (recomendada) | stereotools, grave preso no centro | GPL à parte | P | sim | não envolve de verdade
- OPÇÃO C: Som em volta no fone | sofalizer com SADIE II | Apache-2.0 nas medidas | M | sim | ruim em alto-falante
- OPÇÃO D: 5.1 | mistura própria ou surround | GPL à parte | G | sim | dobra a conferência

### B14. Estado da mistura

- **Formas:** (a) dados nossos: grupos, fotos e transições, viram automação; (b) deixar para o motor de jogo.
- **Recomendada:** (a) para vídeo, com o mesmo dado exportável para jogo (frente G).
- **Base:** automação de volume na Edição e curvas por faixa em `compor.py`.
- **Riscos:** duas fotos mexendo no mesmo controle. Regra clara: soma em dB ou substitui, com força de 0 a 100.
- **Prova:** força 0 não muda nada; ir e voltar devolve o mesmo som.

#### Fluxo
- Caso de uso: mudar vários volumes e efeitos de uma vez.
- Itens: C070, C071, C072, C074, C075
- P1. Ainda não há mistura nenhuma? → sim: OPÇÃO D / não: P2
- P2. É um ajuste único para vários grupos? → sim: OPÇÃO A / não: P3
- P3. A mistura muda no meio da cena? → sim: OPÇÃO B / não: OPÇÃO C
- OPÇÃO A: Controle de grupos | ganho somado em dB a cada grupo | nosso | P | sim | nada
- OPÇÃO B: Fotos com transição (recomendada) | valores salvos que viram automação | nosso | M | sim | regra de conflito a definir
- OPÇÃO C: Palco visual | tela: lado e volume por ponto | nosso | M | sim | uso raro
- OPÇÃO D: Rascunho automático | regras por medição, com o motivo | nosso | M | sim | não substitui o gosto

### B15. Tom de família e referência

- **Formas:** (a) média do espectro e filtro de fase mínima, em numpy; (b) matchering 2.1.0 (GPL-3, 26/12/2026) como programa à parte; (c) curva por estilo.
- **Recomendada:** (a). A conta é pequena, e `_minima` já existe. Suavizar por terço de oitava e limitar a ±6 dB.
- **Base:** `_minima`, `lufs` e a medição da Edição.
- **Riscos:** copiar o tom de música com outro arranjo piora. Oferecer força de 0 a 100. A referência serve para medir, nunca entra no som.
- **Prova:** o mesmo som com EQ conhecido volta ao original a menos de 1 dB.

#### Fluxo
- Caso de uso: deixar episódios ou trilhas com o mesmo tom.
- Itens: C054, C083, C085, C086
- P1. Quer só comparar, sem mudar nada? → sim: OPÇÃO A / não: P2
- P2. O problema é só o grave? → sim: OPÇÃO D / não: P3
- P3. Há uma música de referência? → sim: OPÇÃO B / não: OPÇÃO C
- OPÇÃO A: Comparar no mesmo volume | igualar LUFS só na escuta | nosso | P | sim | só informa
- OPÇÃO B: Copiar o tom (recomendada) | espectro médio e filtro, numpy | nosso | P | sim | arranjo diferente engana
- OPÇÃO C: Curva da casa | média das músicas aprovadas | nosso | M | sim | precisa de aprovadas
- OPÇÃO D: Grave sob controle | faixa grave: nível, mono, harmônicos | nosso | M | sim | conferir em caixa pequena

### B16. Finalizar

- **Formas:** (a) medir, ganho único e limitador em 192 kHz, como a Edição já faz; (b) `loudnorm` direto; (c) limitador próprio em numpy.
- **Recomendada:** (a) para tudo: anúncio, animação e música passam a usar a mesma conta. Hoje há medidas e tetos diferentes.
- **Base:** `SequenceAudioLevel.cs`, `B.limiter` e `Limitador`.
- **Riscos:** o AAC sobe o pico: medir depois de codificar e repetir com teto mais baixo; a Edição hoje mede, mas não repete. `loudnorm` pode virar dinâmico sem avisar: ler `normalization_type` na saída.
- **Prova:** sinais de teste da EBU; pico real lido em outro medidor.

#### Fluxo
- Caso de uso: o vídeo está pronto e vai para um destino.
- Itens: C079, C080, C081, C082, C084, C087
- P1. A música já veio esmagada? → sim: OPÇÃO E / não: P2
- P2. Quer só saber como vai ficar? → sim: OPÇÃO D / não: P3
- P3. O pico bate no teto antes do alvo? → sim: P4 / não: OPÇÃO A
- P4. Quer mais impacto, mesmo com menos respiro? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Um ganho só (recomendada) | medir e aplicar ganho único, já existe | GPL à parte | P | sim | nada
- OPÇÃO B: Ganho e limitador | alimiter em 192 kHz, já existe | GPL à parte | P | sim | apara os picos
- OPÇÃO C: Mais alto com caráter | aparar, comprimir por faixa e limitar | nosso | M | sim | perde respiro
- OPÇÃO D: Medidor no tempo e por serviço | ebur128 e regras publicadas | GPL à parte | P | sim | só Spotify e Apple são exatos
- OPÇÃO E: Devolver picos | acompressor mode=upward ou @audio | GPL à parte ou MIT | M | sim | não recupera o original

## 4. Tabela de cobertura

Esforço é estimativa. «FF» = filtro do FFmpeg.

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| C001 | Equalizador | FF `equalizer` e prateleiras, em lista de faixas | curva em numpy | B2 | P | falta tela com a curva |
| C002 | Parametric EQ | FF `equalizer` com Hz, dB e largura | `@audio/eq` | B2 | P | mesmo motor do C001 |
| C003 | Graphic EQ | dez faixas fixas sobre o C002 | FF `superequalizer` | B2 | P | é só outra tela |
| C004 | High-pass | FF `highpass` duplo, já existe | – | B2 | P | liberar em qualquer faixa |
| C005 | Low-pass | FF `lowpass` | numpy `filtra` | B2 | P | |
| C006 | Band-pass | FF `highpass` + `lowpass` | `_celular` do pixel art | B2 | P | |
| C007 | Notch | FF `bandreject` | `equalizer` negativo estreito | B2 | P | achar o tom pelo espectro |
| C008 | Compressor | FF `acompressor` com todos os controles | `@audio/dynamics` | B3 | P | hoje só há força |
| C009 | Multiband Compressor | FF `acrossover` + `acompressor` por faixa | FF `mcompand` | B3 | M | conferir soma plana |
| C010 | Expander | FF `agate` com razão baixa | FF `compand` | B3 | P | |
| C011 | Noise Gate | FF `agate` com `range` | ganho pela transcrição | B3 | P | proteger fim de palavra |
| C012 | De-noise | `afftdn` e DeepFilterNet3, já existem | Inworld v1.5 | B6 | P | levar a outras faixas |
| C013 | De-hum | `bandreject` em 60 Hz e múltiplos | `dehum` do audiojs | B5 | P | medir se é 50 ou 60 Hz |
| C014 | De-click | `declick` do audiojs | FF `adeclick` | B5 | M | FF altera som limpo |
| C015 | De-crackle | `decrackle` do audiojs | FF `adeclick` | B5 | M | |
| C016 | De-clip | `declip` do audiojs (AR + A-SPADE) | FF `adeclip` | B5 | M | primeiro elo da cadeia |
| C017 | De-reverb | modelo anvuew, à parte | `dereverb` do audiojs | B7 | M | GPL-3 nos pesos |
| C018 | Wind Noise | `dewind` do audiojs, depois limpador | corte de graves + limpador | B5 | M | rajada que estourou não volta |
| C019 | Breath Reduction | `debreath` do audiojs, −12 dB | ganho nas pausas da transcrição | B5 | M | baixar, não apagar |
| C020 | Plosive Removal | `deplosive` do audiojs | corte de graves só no instante | B5 | M | |
| C021 | Voice Isolation | DeepFilterNet3; Inworld com gente em volta | SCNet para música | B6 | M | |
| C022 | Dialogue Enhancement | corrente de voz já existente | FF `dialoguenhance` | B6 | P | FF sai em três canais |
| C023 | Spectral Repair | máscara em tempo e frequência, numpy | `repair` do audiojs | B5 | G | o trabalho é a tela |
| C024 | Audio Restoration | medir, propor corrente na ordem certa | `@audio/chain` | B5 | M | depende dos consertos |
| C025 | Dereverberation | igual ao C017 | igual ao C017 | B7 | M | mesmo mecanismo |
| C026 | Dialogue Leveling | um ganho por fala, medido em LUFS | FF `dynaudnorm` | B3 | P | base em `take_speech.py` |
| C027 | Source Separation | Inworld `vocals`; SCNet-large | MRX para som de vídeo | B8 | M | faixas próprias dispensam |
| C028 | Vocal Removal | Inworld `vocals`, usar o fundo | Mel-Band RoFormer de Kim | B8 | M | música feita aqui já tem |
| C029 | Instrument Isolation | SCNet-large: só bateria e baixo | pedir as faixas ao autor | B8 | X | outros: sem pesos com licença limpa |
| C030 | Reverb | `sala()` do pixel art, para todos | FF `afir` com resposta nossa | B9 | P | |
| C031 | Delay | atraso com retorno, numpy | FF `aecho` | B9 | P | |
| C032 | Echo | FF `aecho` | numpy com filtro no retorno | B9 | P | caverna pede agudo caindo |
| C033 | Chorus | atraso variável, numpy | FF `chorus` | B10 | P | |
| C034 | Flanger | FF `flanger` | numpy | B10 | P | |
| C035 | Phaser | FF `aphaser` | `@audio/effect` | B10 | P | |
| C036 | Distortion | curva em numpy, 4x por dentro | FF `asoftclip` | B11 | P | |
| C037 | Saturation | a mesma curva, suave, com mistura | `@audio/saturate` | B11 | P | |
| C038 | Stereo Widening | FF `stereotools` em centro/lados | FF `stereowiden` | B13 | P | sempre com C089 |
| C039 | Spatial Audio | lado e distância; fone com `sofalizer` | FF `headphone` | B13 | M | SADIE II é Apache-2.0 |
| C040 | Surround Sound | 5.1 por mistura própria | FF `surround` | B13 | X | sem destino hoje; o YouTube aceita estéreo + 5.1 |
| C041 | Voice Changer | FF `rubberband` + tom + efeitos | conversão por IA (frente H) | B12 | P | |
| C042 | Ordem livre e corrente salva | lista ordenada, com nome e versão | grafo com ramos | B1 | M | construir primeiro |
| C043 | Eco de um lugar real | FF `afir` ou `convolve` com gravação nossa | `sala()` | B9 | P | gravar é decisão do usuário |
| C044 | Eco no ritmo | atraso pelo mapa de tempo, numpy | FF `adelay` com tempo fixo | B9 | P | segue mudança de andamento |
| C045 | Reverb que abre espaço | `sidechaincompress` no eco | envelope em numpy | B4 | P | eco em faixa separada |
| C046 | Reverb congelado | trecho da cauda em laço, fase sorteada | `sala()` com queda enorme | B9 | M | semente fixa |
| C047 | Shimmer | retorno uma oitava acima, numpy | `@audio/reverb-shimmer` | B9 | M | raro |
| C048 | Eco por frequência | expor a queda por faixa de `sala()` | três ecos por faixa | B9 | P | a conta já existe |
| C049 | Sidechain | `sidechaincompress`, escolher quem abaixa quem | envelope em numpy | B4 | P | cuidar dos blocos do fim |
| C050 | Compressão paralela | FF `acompressor` com `mix` | mistura por elo (C042) | B1 | P | |
| C051 | Compressão para cima | FF `acompressor` `mode=upward` | FF `compand` | B3 | P | sobe o ruído |
| C052 | Dynamic EQ | envelope por faixa, numpy | FF `adynamicequalizer` | B3 | M | FF depende de calibração |
| C053 | Unmask | medir choque por faixa e abrir espaço | curva fixa, já existe | B4 | M | mesmo motor do C052 |
| C054 | EQ match | espectro médio e fase mínima, numpy | matchering à parte (GPL-3) | B15 | P | limitar a ±6 dB |
| C055 | Mid/side EQ | `stereotools` ida e volta com `equalizer` | numpy | B2 | P | |
| C056 | Transient shaper | dois envelopes, numpy | `@audio/dynamics` | B3 | P | FF não tem |
| C057 | Clipper | FF `asoftclip` com `oversample` | FF `apsyclip` | B3 | P | |
| C058 | Bitcrush | FF `acrusher` | numpy | B11 | P | |
| C059 | Exciter | harmônicos só do agudo, numpy | FF `aexciter` | B11 | P | FF começa em 2 kHz |
| C060 | Bass enhancement | `_harmonicos_do_grave`, com controle | FF `virtualbass` | B11 | P | FF sai em 2.1 |
| C061 | Multiband saturation | FF `acrossover` + curva por faixa | `@audio/saturate` | B11 | P | |
| C062 | Amp e cabinet | `amplificador` do pixel art + resposta de caixa | `@audio/amp` | B11 | M | realismo pede gravação |
| C063 | Fita, vinil, rádio | faixa + chiado + estalo + oscilação, numpy | `@audio/saturate-tape` | B11 | M | chiado sintetizado aqui |
| C064 | Vocoder | envelope por faixa sobre outro som, numpy | `@audio/filter` | B12 | M | evolui o `robo.py` |
| C065 | Rotary | dois rotores, numpy | `@audio/effect-rotary` | B10 | M | raro |
| C066 | Frequency shifter | FF `afreqshift` | numpy | B10 | P | |
| C067 | Doubler | cópias com atraso e altura variáveis | FF `rubberband` + `adelay` | B10 | P | conferir mono |
| C068 | Stutter, gate, scratch | fatias no compasso, numpy | `@audio/effect-stutter` | B12 | P | só na música, para não quebrar legenda |
| C069 | Tape stop | releitura desacelerada, numpy | `@audio/effect-tapestop` | B12 | P | |
| C070 | Snapshots | conjunto de valores que vira automação | motor de jogo | B14 | M | formato comum com a frente G |
| C071 | Blending / Overriding | soma em dB ou substitui, com força | – | B14 | P | depois do C070 |
| C072 | VCA | ganho em dB somado a cada grupo | – | B14 | P | |
| C073 | Pre/post fader | campo no envio de cada faixa | – | B1 | P | exige envios (C042) |
| C074 | Visual mixer | tela de pontos sobre lado e volume | – | B14 | M | só tela |
| C075 | Mix assistant | regras por medição, com o motivo de cada uma | modelo de `@audio/chain` | B14 | M | propõe, nunca aplica sozinho |
| C076 | Conditioning | FF `highpass` e `dcshift` por faixa | – | B1 | P | |
| C077 | HDR Audio | prioridade por evento, numpy | recurso do Wwise | B4 | M | confirmado: Wwise tem HDR desde 2013 |
| C078 | Delta | depois menos antes, com atraso descontado | saída de ruído do próprio FF | B1 | P | igualar volume também |
| C079 | Loudness | medir + ganho único, já existe; medir o arquivo final e repetir se passar do teto | FF `loudnorm` em duas passadas | B16 | P | medido: em até 3 voltas coube em 20 de 20 |
| C080 | True peak limiter | `alimiter` em 192 kHz, já existe | `Limitador` em numpy | B16 | P | levar a faixas soltas e efeitos |
| C081 | Momentary, LRA, PLR | FF `ebur128` com `metadata=1` | `lufs_aos_poucos` | B16 | P | falta o gráfico |
| C082 | Streaming preview | ganho pela regra publicada | – | B16 | P | YouTube, Meta e TikTok: rotular como estimativa |
| C083 | Reference | igualar LUFS só na escuta | – | B15 | P | a A/B já iguala volume |
| C084 | Maximizer | aparar + faixas + limitador, três níveis | só limitador | B16 | M | igualar comerciais é difícil |
| C085 | Tonal balance | curva média das músicas aprovadas | `@audio/chain` | B15 | M | propõe, com força |
| C086 | Bass control | faixa grave: nível, mono, harmônicos | FF `asubboost` | B15 | M | |
| C087 | Unlimiter | FF `acompressor` `mode=upward` | `unlimit` do audiojs | B16 | M | raro; não recupera o original |
| C088 | Stem EQ, rebalance | tirar parte do grupo estimado do original | faixas próprias | B8 | M | depende do C027 |
| C089 | Mono check | somar, medir por faixa, avisar | FF `aphasemeter` | B13 | P | barato e essencial |

## 5. O que isto diz sobre um módulo de áudio

**Sim, vale um módulo**, mas de contrato e contas, não um motor que troque tudo.

- **Precisa ser um só:** a corrente de efeitos; a tabela de efeitos com nome, versão, atraso e limites; a medição de volume e pico; o cache do som pronto; os componentes de tela (curva, medidor, antes e depois).
- **Três executores por baixo:** FFmpeg, numpy e Node ou PyTorch para consertos e modelos. A corrente não deve saber qual roda.
- **Cache:** identidade pelo hash do original, corrente, versão de cada elo e hash do modelo. Consertos que leem a tomada inteira (eco, estouro) rodam no original completo, antes dos blocos do limpador.
- **Compatibilidade:** ordem ou filtro novo pede receita nova. O som já aprovado continua igual.
- **Fica onde está:** corte e sincronia na Edição; composição no estúdio; o limpador atual, que vira um elo.
- **Aposta a testar:** os `@audio/*` rodam no navegador e no Node com o mesmo código. Se o som for idêntico, dá para ouvir mexendo no controle sem criar um segundo motor.

## 6. Perguntas em aberto

**Só um teste responde**
1. *audiojs serve para nós?* Dez trechos limpos do usuário e dez com defeito posto por nós. Medir: limpo sai igual, erro do defeito cai, palavras erradas não sobem.
2. *Qual tira o eco?* A mesma voz em três salas de `sala()`: DeepFilterNet3, `dereverb`, anvuew. Medir, contar palavras e ouvir.
3. *Separadores na RX de 8 GB:* um minuto de música nossa em Inworld `vocals`, SCNet-large e Mel-Band RoFormer. Tempo, memória e erro contra as faixas reais.
4. *`adynamicequalizer` obedece?* Tom de nível conhecido; comparar corte pedido e obtido. Decide entre ele e numpy.
5. *Node e navegador dão os mesmos bytes?* Uma corrente curta nos dois.
6. *O limitador atual segura o pico real?* Sinais de teste da EBU, antes e depois do AAC.

**Só o usuário responde**
1. Pode baixar os pacotes `@audio/*` para a prova? São MIT, sem modelo.
2. Aceita pesos GPL-3 para o eco, rodando à parte e sem distribuir com o ClipForge?
3. Aceita pesos liberados pelo autor, mas treinados em dados de uso educacional (SCNet)?
4. Quer som em tempo real nos controles, ou basta a prévia pronta?
5. Quer gravar lugares e caixas de som de verdade para os ecos?
6. O ClipForge será distribuído ou usado só aqui? Muda as respostas 2 e 3.

## 7. Fontes (acesso em 28/12/2026)

| Link | O que sustenta |
|---|---|
| FFmpeg 9.0 local, `ffmpeg -h filter=…` | opções de cada filtro |
| https://ffmpeg.org/ffmpeg-filters.html | comportamento, saídas em 3.0 e 2.1, `afir` até 60 s |
| https://github.com/FFmpeg/FFmpeg/tree/master/libavfilter | `alimiter` por amostra, condição linear do `loudnorm`, `adeclick`, `deesser` |
| https://www.izotope.com/en/learn/order-of-audio-repair-operations | ordem por profundidade do dano |
| https://github.com/audiojs/chain | ordem do assistente do RX 12, segundo o autor; motivo de cada posição |
| https://cedaraudio.com/article/000001/audio-restoration | estalo, crepitação e depois chiado (visto só no resumo da busca) |
| https://docs.rs/crate/cathar/latest | outra cadeia, licença e versão |
| https://github.com/audiojs/denoise | algoritmos, notas contra `adeclip`, `adeclick` e RX 12 |
| https://github.com/audiojs/audio/blob/main/docs/rx.md | comparação do autor com o RX 12 |
| https://registry.npmjs.org/@audio%2Fdenoise | versão, licença, dependências |
| https://github.com/krishnized/license | o adendo não altera a MIT |
| https://github.com/audiojs/neural/tree/main/packages/neural-separate | notas, tempos e licenças dos separadores |
| https://github.com/audiojs/neural/tree/main/packages/neural-denoise | DeepFilterNet3: eco em 10% do treino |
| https://github.com/Rikorose/DeepFilterNet | licença dos pesos, 06/11/2026; versão 0.5.6 |
| https://github.com/inworld-ai/voice-isolator, `MODEL_CARD.md` e `NOTICE` | modos, eco mantido, dados, licença |
| https://huggingface.co/anvuew/dereverb_room e https://huggingface.co/audiojs/dereverb-room | GPL-3, tamanho, notas |
| https://huggingface.co/audiojs/restore | OpenRAIL, dados, limites |
| https://huggingface.co/sarulab-speech/sidon-v0.1 e https://arxiv.org/html/2509.17052v3 | licença, dados, erro de palavras |
| https://huggingface.co/sp-uhh/speech-enhancement-sgmse e https://github.com/facebookresearch/ears_dataset | etiqueta MIT; EARS não comercial |
| https://huggingface.co/ResembleAI/resemble-enhance, https://github.com/haoheliu/voicefixer, https://github.com/yxlu-0102/AP-BWE, https://github.com/modelscope/ClearerVoice-Studio, https://github.com/seongq/flowmse | licenças e atividade |
| https://github.com/adefossez/demucs#license | licença dos pesos não é clara |
| https://github.com/facebookresearch/demucs/issues/327 | pesos só para fins científicos |
| https://huggingface.co/adefossez/HTDemucs/commits/main | etiqueta de licença retirada em 31/08/2026 |
| https://github.com/starrytong/SCNet/issues/35 | autor confirma MIT nos pesos |
| https://huggingface.co/KimberleyJSN/melbandroformer | MIT, sem dados de treino |
| https://huggingface.co/Ryan5453/unblend | licenças por modelo (terceiro) |
| https://github.com/facebookresearch/sam-audio | licença SAM, acesso com login, CUDA |
| https://learn.microsoft.com/en-us/windows/ai/new-windows-ml/supported-execution-providers | DirectML legado, provedores AMD e WebGPU |
| https://patents.google.com/patent/US8467538B2/en e https://patents.google.com/patent/US8848933B2/en | patentes do WPE, validade e países |
| https://github.com/fgnt/nara_wpe | código MIT, 0.0.11 |
| https://zenodo.org/records/12092466 | SADIE II, Apache-2.0 |
| https://github.com/spotify/pedalboard, https://pypi.org/project/pedalboard/ | GPL-3, 0.9.26, Windows |
| https://github.com/sergree/matchering, https://pypi.org/project/matchering/ | GPL-3, 2.1.0 |
| https://www.gnu.org/licenses/gpl-faq.html | programa à parte e som produzido |
| https://tech.ebu.ch/docs/r/r128.pdf e https://tech.ebu.ch/docs/r/r128s2.pdf | −23, pico −1, faixa provisória |
| https://www.itu.int/rec/R-REC-BS.1770-6-202612-I/en | edição 6, dezembro de 2026 |
| https://support.spotify.com/us/artists/article/loudness-normalization/ | regra do Spotify |
| https://podcasters.apple.com/support/893-audio-requirements | regra do Apple Podcasts |
| https://support.google.com/youtube/answer/14106294 e https://support.google.com/youtube/answer/1722171 | volume estável; formatos, sem LUFS na parte lida |
| https://engineering.fb.com/2023/04/11/video-engineering/high-quality-audio-xhe-aac-codec-meta/ | Meta iguala volume, sem número |
| https://www.audiokinetic.com/en/community/blog/wwise-hdr-overview-and-best-practices-for-game-mixing/ | HDR do Wwise |
| Repositório: `docs/index.html`, `SequenceVoiceFilters.cs`, `SequenceAudioLevel.cs`, `ad_sound.py`, `pixelstudio/som/*.py`, `limpadores.md` | o que já existe |
