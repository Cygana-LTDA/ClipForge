# L. Laboratório: o que as medições responderam

Medido em 28/12/2026, nesta máquina, com o FFmpeg 9.0 local e o código do commit `d7c50047`. Só sons artificiais ou a música que o próprio código da casa gera. **Ninguém ouviu nada:** os números dizem onde há erro, não se ele incomoda. Nada do repositório foi alterado.

## Respostas

| # | Pergunta | Resposta em uma linha | Número | O que muda |
|---|---|---|---|---|
| 1 | Onde o estalo do AAC aparece? | Em música com percussão cheia de chiado, em Edição, anúncio, pixel art, animação e corte simples. Na fala, nunca | 21 de 320 casos artificiais, 0 de 80 só com fala; 1 de 126 com a música da casa | Pendência 119; C079, bloco B16 de C |
| 1 | `-aac_pns 0` resolve? | Ajuda, mas **não garante o teto**. Só medir o MP4 e repetir garante | Medindo e repetindo: 20 de 20 couberam em até 3 voltas | C079, C084 (B16) |
| 2 | Os limitadores seguram o pico real? | Os de 192 kHz, quase sempre. Os de 48 kHz (narrativa com música e carrossel), não | 48 kHz: até +2,6 dB em música artificial e +4,6 dB no pior sinal | C079, C084 |
| 2 | O `loudnorm` segura? | Passa um pouco, na volta de 192 para 48 kHz | até +0,8 dB (animação e anúncio) | C079 |
| 2 | Os medidores em numpy valem? | Sim. A diferença só aparece em som muito curto ou em rajada de ruído | volume: 0,05 dB em som longo; pico: 0,1 dB | A base comum pode ser o numpy |
| 3 | As faixas somam a mistura? | Só quando o limitador não age. Com a curva aplicada em cada faixa, somam | hoje: soma até 12 dB acima; conserto: resíduo abaixo de −200 dB, ou −78 a −94 dB em 16 bits | G049 e G012: conserto provado |
| 4 | `rubberband`: atraso constante? | Constante para cada velocidade, e muda com ela. O começo se perde | de −5,1 a +5,6 ms; sobra até 0,8 ms depois de corrigir | B013, B014 |
| 4 | `atempo`? | Não dá para corrigir com um número só | cliques de −9 a −23 ms; som 16 a 30 ms mais curto | B013: não serve onde o ponto exato importa |
| 5 | Laço com cauda dobrada? | Igual ao de duas voltas, se a dobra vier antes de saturação e limitador | diferença abaixo de −200 dB | G028: recomendação confirmada, com ordem |
| 5 | OGG do FFmpeg? | Preserva o número de amostras e as duas etiquetas | 0 amostras de diferença | G058, G060: confirmados |
| 6 | `adynamicequalizer` obedece? | Obedece, com regra conhecida: corta **o dobro** do pedido. Mas demora | 50 a 460 ms para cortar, com `attack` 5 | C052: numpy segue recomendado |
| 6 | `asendcmd` em blocos de 64? | Limpo em mudança lenta; suja em mudança rápida | −60 dB em 1 s; −40 dB em 0,1 s | B005: serve para filtro, com limite |
| 7 | numpy é rápido o bastante? | Sim, com folga. Numba não é necessário | 0,35 s para 10 s de som | F, bloco 1: T1 fechado |
| 7 | Refazer um trecho em até 2 s? | Hoje, só na música leve. Reaproveitando os ganhos, sim | hoje 1,9 a 5,2 s; protótipo 0,3 a 1,9 s | E062, E105 |
| 8 | 4x basta para FM? | Basta no uso comum; não em nota aguda com índice ou razão altos | de −200 dB a quase 0 dB | F002, F015: escolher por nota |
| 9 | Chromaprint com voz por cima? | Bom até a voz ficar 6 dB abaixo da música. Com voz igual, só trecho de 10 s ou mais | −6 dB: 60 de 60; 0 dB: 7, 18 e 20 de 20 (5, 10 e 20 s) | D014 |
| 10 | GCC-PHAT vale a pena? | Muito. Com eco, o `sync.py` erra cerca de 20 ms | GCC 0,1 amostra; `sync.py` 11 a 22 ms com eco | B008, B009, D025 |

## O que precisa mudar nos outros arquivos

| Arquivo e linha | Hoje diz | Deveria dizer |
|---|---|---|
| B, linha 332 | GCC-PHAT refina numa janela de ±20 ms | **±60 ms.** Com eco, o `sync.py` chegou a errar 39 ms; em ±20 ms o ponto certo ficaria de fora |
| B, linhas 13 e 431 | `rubberband` do FFmpeg «pode perder o começo» | Perde: um clique no instante zero some, e o som leva 16 ms para chegar inteiro. Há compensação medida (teste 4) |
| B, linha 430 e fluxo da linha 467 | `atempo` recomendado para ajuste pequeno | Só quando a posição não importa (fala solta). Com legenda, boca ou batida, `rubberband` compensado |
| B, linha 121 | Bloco de 64 dá um degrau a cada 1,33 ms | Acrescentar: use para mudança de 0,5 s ou mais |
| C, linha 32 | `adynamicequalizer`: limiar em escala própria, precisa de calibração | O limiar é amplitude (`10^(dB/20)`). Corte = 2 × `ratio` × dB acima do limiar, até 2 × `range`. O problema é a lentidão |
| C, linha 447 | O AAC sobe o pico: medir depois, «como a Edição faz» | A Edição mede e avisa, mas não repete. É preciso repetir com o teto mais baixo |
| D, linha 229 | `sync.py`: precisão abaixo de 10 ms | Vale para microfones parecidos (pior caso de 2 ms em trechos de 20 s). Com eco forte, 11 a 22 ms |
| D, linhas 430 e 448 | `sync.py` por janelas mede a deriva | Mede mal com eco (+34 ppm onde havia +50). Refinar cada janela com GCC-PHAT |
| E, itens E062 e E105 | Alvo de 2 s: medir antes | É possível, com ganhos guardados e semente por nota |
| F, linhas 100, 505 e 518 | FM em taxa 4x | 4x como padrão e 8x, ou índice menor, nas notas agudas |
| G, linha 16 | «Os stems hoje não somam a mistura» | Não somam **quando o limitador age**. No tema de 20 s a −16 LUFS, ele não agiu e somaram |
| G, linha 41 | Limitador em círculo nos dois casos | Acrescentar: dobrar a cauda **antes** da saturação e do limitador |

---

## 1. Estalo do AAC (pendência 119)

**Como.** Voz e música artificiais, 8 sorteios de cada, passaram pelo acabamento de cada módulo e pelos argumentos de AAC dele. Depois abri o arquivo e medi. «Só do PNS» é o pico acima do teto e mais de 0,5 dB acima tanto do original quanto da versão com `-aac_pns 0`.

| Módulo | Taxa | Só do PNS, em 32 | Pior pico, com e sem PNS | Passa do teto antes do AAC? |
|---|---|---|---|---|
| Edição (teto −1) | 192k | 5 | +1,36 / +0,40 | não |
| Corte simples (sem teto; contei 0 dB) | 192k | 1 | +0,18 / −0,26 | às vezes |
| Narrativa sem música (−1,5) | 192k | 0 | −1,03 / −0,51 | sim, até +0,45 dB |
| Narrativa com música (−1,5) | 192k | 0 (1 com a música da casa) | +0,44 / +0,44 | sim, até +2,6 dB |
| Animação, entrega (−1) | 320k | 2 | +0,97 / −0,24 | sim, até +0,8 dB |
| Animação, rascunho (−1) | 128k | 2 | +0,37 / +0,20 | igual |
| Anúncio (−1,5) | 256k | 6 | +0,69 / −0,64 | sim, até +0,8 dB |
| Carrossel (−1) | 192k | 0 | +0,53 / +1,71 | sim, até +2,5 dB |
| Cenário 3D (−1,5) | 192k | 0 | −2,28 / −2,28 | não: a voz vai a −20 LUFS |
| Pixel art, `voz.py` (−1,5) | 256k | 5 | +0,15 / −0,65 | quase nada (+0,1) |

- **Fala sozinha: 0 em 80. Fala com música 12 dB mais baixa: 0 em 80.** Todos os 21 casos são de música sozinha.
- **Música da casa** (temas da Cygana e da orquestra, sozinhos e com voz, 7 dos caminhos): 1 em 126. A música artificial tem muito mais chiado que a da casa: ela é o pior caso, não o comum.
- **Na narrativa com música e no carrossel** o teto já se perde antes do AAC, no limitador (teste 2). Mudar o AAC não resolve ali.
- **Edição com música já usa `-aac_pns 0`** e mesmo assim passou do teto em 13 de 16 casos artificiais, até +0,40 dBTP. Ela mostra isso na medição final, mas não corrige.

**Som igual nos dois lados.** O PNS cria chiado diferente em cada canal: diferença típica de −20 dB na música e −43 dB na fala; sem ele, −41 a −75 e quase sempre abaixo de −75. Às vezes sobra diferença na fala mesmo sem PNS (−36 dB), e ela some com `-aac_is 0`.

**Custo de desligar.** Na música com chiado, o erro cai de 1 a 9 dB. Na música da casa em estéreo, sobe de 1 a 3 dB em seis dos sete caminhos; a causa provável é que faltam bits para o resto.

**Um resultado que não se repetiu.** Desligar também o estéreo por intensidade (`-aac_is 0`) pareceu perfeito em 12 casos. Com mais 48, falhou em 14. **Nenhuma opção do codificador garante o teto.**

**O que garante.** Medir o MP4 e, se passou, baixar o teto do limitador e codificar de novo. Em 10 músicas artificiais, com e sem PNS, todas couberam. Sem PNS, 8 na primeira tentativa; com PNS, 3. O `voz.py` já faz isso, mas só com voz num lugar.

**Recomendação para a 119:** não mexer na fala. Onde há música, `-aac_pns 0` **e** a volta de medição. O som dos vídeos novos com música muda, então a decisão é do usuário.

Scripts: `t1_aac.py "<módulo>|<módulo>" 0:3`, `t1_resumo.py`, `t1b_mono.py`, `t1c_casa.py`, `t1d_volta.py`, `t1e_is.py`, `t1f_is_mais.py 192`. Dados em `laboratorio/resultados/`.

**Limites.** O acabamento foi copiado do código, não rodado pela API. Não codifiquei vídeo junto. Não medi vídeos reais.

## 2. Limitadores e medidores

Tudo entrou 6 dB acima do teto. Número: pico real menos o teto prometido, em dB. Referência: 16 vezes mais amostras.

| Limitador | Seno 12 kHz a 45° | Impulsos opostos | Ruído branco | Voz | Música | Pior depois do AAC |
|---|---|---|---|---|---|---|
| numpy, só a função `limiter` | +3,0 | +4,6 | +1,7 | 0,0 | +1,8 | +4,1 |
| numpy com ajuste pelo pico real (`compor.py`) | −0,1 | −0,1 | 0,0 | −0,4 | 0,0 | +0,8 |
| `alimiter` 48 kHz (narrativa) | +3,0 | +4,6 | +3,0 | 0,0 | +1,8 | +4,1 |
| `alimiter` 48 kHz (carrossel) | +3,0 | +4,6 | +3,0 | 0,0 | +1,8 | +6,1 |
| `alimiter` 192 kHz (Edição) | −0,6 | −0,6 | 0,0 | −0,6 | −0,5 | +2,0 (ruído) |
| `alimiter` 192 kHz (`voz.py`) | −0,3 | −0,3 | +0,3 | −0,3 | −0,1 | +1,9 (ruído) |

- O seno de 11.025 Hz não é difícil a 48 kHz: todos passaram. O caso difícil aqui é o de 12.000 Hz.
- A trilha do anúncio (`musicgen.py`) usa o mesmo limitador e o mesmo tipo de ajuste do `compor.py`, com teto de −1,2. Li o código; não o rodei.
- O +6,1 é um pico no ataque do seno de 12 kHz. Repetido, deu +5,1 no mesmo ponto; some com `-aac_is 0` ou a 256k. É sinal de laboratório.
- `loudnorm`: a 192 kHz fica exatamente no teto; ao voltar para 48 kHz, passa até 0,4 dB aqui e 0,8 dB no teste 1. **Conserto simples:** pedir 1 dB a menos, ou limitar depois a 192 kHz com folga, como a Edição.

**Medidores**
- **Pico:** numpy, `ebur128` e `loudnorm` concordam em 0,1 dB. Em rajadas de ruído, o numpy ficou 0,2 dB abaixo da referência e o FFmpeg, 0,6.
- **Volume:** nos três sinais que montei pela norma da EBU, o numpy deu −22,99, −32,99 e −23,01 (certo: −23, −33 e −23). Contra o `ebur128`, até 0,05 dB em som de 10 s ou mais, 0,2 em 2 s e 0,7 em 0,5 s.
- `loudnorm` e `ebur128`, os dois do FFmpeg, diferem em até 0,3 dB com canais muito desiguais.
- **Regra:** não comparar volume de som com menos de 3 s entre medidores. Para efeitos curtos, a casa já tem `forca()`.

Scripts: `t2_limitadores.py lim 0`, `lim 1` e `med`; `t2b_repete.py`; `t2c_ataque_aac.py`.

## 3. Faixas que somam a mistura

| Caso | O limitador tirou | Hoje: volume da soma contra o da mistura | Com o conserto |
|---|---|---|---|
| Tema da casa a −16 LUFS | 0 dB | igual | igual |
| Tema da casa a −9 | 11,9 dB | −3,65 contra −9,25 LUFS | diferença abaixo de −200 dB |
| Artificial a −10 | 12,0 dB | −4,08 contra −12,14 LUFS | diferença abaixo de −200 dB |

**O conserto.** Cada faixa recebe ganho × curva do limitador × ajuste final. A música não muda, porque o cálculo dela é o mesmo.

**Em WAV de 16 bits:** resíduo médio de −78 dB com 10 faixas e −88 com 4. A causa é o chiado de arredondamento (dither), que usa **a mesma semente em todas as faixas** e se soma. Com uma semente por faixa cai para −86; sem ele, −94. Para faixas de trabalho, prefira 24 bits ou ponto flutuante.

**Limite.** Os casos com limitador trabalhando foram forçados. O `+2,7 dB` citado em G não foi refeito. Script: `t3_stems.py` (precisa do arquivo que `t7b_tema.py cygana_assalto 20` grava).

## 4. `rubberband` e `atempo` do FFmpeg

`tempo=0,8` deixa mais lento. Negativo: o som sai adiantado.

| Velocidade | `rubberband`, cliques | variação | `rubberband`, fala | `atempo`, cliques |
|---|---|---|---|---|
| 0,80 | −5,1 ms | −6,3 a −4,5 | −4,6 | −21 a −12 |
| 0,85 | −3,2 | −3,8 a −2,9 | −3,4 | −19 a −10 |
| 0,90 | −3,1 | −3,4 a −2,5 | −2,7 | −19 a −9 |
| 0,95 | −1,5 | −1,6 a −1,3 | −2,3 | −23 a −13 |
| 1,05 | +1,3 | +1,2 a +1,5 | +1,9 | −20 a −19 |
| 1,10 | +2,5 | +2,3 a +2,8 | +2,5 | −19 a −17 |
| 1,18 | +4,3 | +3,8 a +4,8 | +3,5 | −18 a −15 |
| 1,25 | +5,6 | +5,0 a +6,3 | +4,1 | −18 a −13 |

- **Duração.** `rubberband`: certa. `atempo`: 16 a 30 ms a menos.
- **Começo.** No `rubberband`, um clique no instante zero some. Um tom chega à metade da altura em 10 ms e a 90% em 16 ms.
- **Compensação testada:** 1 s de silêncio antes e depois; cortar a frente em `1/velocidade` segundos mais o valor da tabela. Erro final de até 0,8 ms, com o número certo de amostras. Um clique bem no zero, a 0,8, ainda saiu com a ponta cortada.
- **Não acumula** ao longo do som. Só no modo `window=long` o desvio mais que dobra: cada modo precisa da sua tabela.
- **`atempo`** pula de um jeito diferente conforme o conteúdo, e enfraqueceu um clique de 0,79 para 0,08. Na fala, o desvio típico foi de −6 a +4 ms.

**Limite.** Vale para o motor R2 deste FFmpeg. Não diz nada sobre qualidade da voz nem sobre o R3. Scripts: `t4_tempo.py`, `t4b_outro_jeito.py`.

## 5. Laço e OGG

- **Eco linear:** cauda dobrada e segunda volta são iguais (−240 dB, o piso da conta).
- **Saturação depois da sala:** dobrar depois dela deixa diferença de até −15 dBFS. Dobrar **antes** volta a ser igual.
- **Limitador reto sobre o laço:** a emenda salta −24 dBFS, contra −50 com o limitador em círculo (três voltas, guardando a do meio).
- O detector de cliques da casa não acusou nenhuma dessas emendas, nem a cortada seca. **Ele não serve de prova de laço;** compare com a segunda volta.

| Formato | Amostras a mais ou a menos | Salto na emenda (WAV: −58 e −65 dBFS) | Etiquetas `LOOPSTART` e `LOOPLENGTH` |
|---|---|---|---|
| OGG Vorbis | 0 | −51 e −54 | preservadas, também ao copiar |
| Opus | 0 | −45 e −53 | preservadas |
| FLAC | 0 | igual ao WAV | preservadas |
| MP3 | 0 | −40 e −40 | preservadas |
| AAC (`m4a`) | 0 | −34 e −52 | **perdidas** |

**Limite.** O zero do MP3 e do AAC vale para o FFmpeg, que lê o corte gravado no arquivo. Um motor de jogo pode não ler: a regra de G («nunca em laço») continua. Falta provar no Godot. Script: `t5_laco.py`.

## 6. `adynamicequalizer` e `asendcmd`

**A regra do filtro** (modo `cutabove`):
- limiar = `10^(dB/20)`; acima de 1 ele nunca age em som normal;
- corte = 2 × `ratio` × (nível − limiar), com máximo de 2 × `range`.

Para «1 dB por dB, até 12 dB»: `ratio=0.5:range=6`. Em 64 combinações de frequência e nível, com `release` 100, o erro foi de até 0,8 dB. Com `release` 10, o filtro corta até 2,9 dB a menos que o pedido.

**A surpresa é o tempo.** Quem manda no corte é o `release`, não o `attack`. Com `attack=5:release=100`, chegar a 63% do corte levou 461 ms; o `acompressor` com os mesmos números levou 2 ms.

| `release` (com `attack` 5) | 63% do corte em | solta em | sujeira num tom de 150 Hz |
|---|---|---|---|
| 100 | 461 ms | 195 ms | −95 dB |
| 25 | 125 ms | 57 ms | −76 dB |
| 10 | 51 ms | 30 ms | −65 dB |

Subir o `attack` para soltar devagar estraga a calibração: com 100 e 5, um tom que devia perder 10 dB não perdeu nada. **Conclusão:** serve para abrir espaço devagar. Para chiado de «s» e golpe, numpy.

**`asendcmd`** com `asetnsamples=64`, equalizador indo de 0 a −12 dB e voltando. Energia que não é do tom:

| Bloco | Ida e volta em 1 s | Em 0,1 s |
|---|---|---|
| 64 | −60 dB (−78 em 100 Hz) | −40 dB |
| 256 | −48 dB | −27 dB |
| 1024 | −35 dB | −18 dB |

O ganho obtido segue o pedido com erro de até 0,2 dB na mudança lenta. Com bloco de 64, 4 s de som levaram 0,2 s. Scripts: `t6a_dyneq.py a`, `t6b.py`, `t6c_ataque.py`.

## 7. Velocidade

**T1 de F:** 28 ondas com filtro andando, 10 s em estéreo.

| Etapa | Tempo |
|---|---|
| 28 ondas dente de serra | 0,27 s |
| Filtro andando, por pedaços de espectro | 0,08 s |
| Alternativa: filtro ressonante, amostra por amostra em Python (medido em 0,5 s e multiplicado) | ~0,7 s |
| Sala da casa | 0,06 s |

O limite era 5 s. **Numba não é necessário.** Um filtro ressonante próprio para cada uma das 28 cópias ainda levaria perto de 10 s (conta, não medida). Script: `t7a_acorde.py`.

**Tema de 20 s do pixel art, código de hoje, um processo:**

| Tema | Instrumentos | Notas e sala | Mesa | Volume final | Total | Mudar uma nota hoje |
|---|---|---|---|---|---|---|
| HD por dentro | 3 | 0,9 s | 0,3 s | 1,4 s | 2,6 s | 1,9 a 2,1 s |
| Cygana | 10 | 5,9 s | 0,9 s | 2,0 s | 8,8 s | 3,1 a 4,5 s |
| Irisac (orquestra) | 12 | 11,3 s | 1,3 s | 1,7 s | 14,3 s | 3,2 a 5,2 s |

- «Mudar uma nota hoje» supõe guardar as outras faixas; o comando atual refaz tudo. Dois processos não ajudaram em 20 s: 8,5 s no tema da Cygana.
- **Protótipo de prévia rápida:** refazer só o instrumento e reaproveitar os ganhos da mistura anterior. De 0,3 a 1,9 s nos dez instrumentos testados. **Cabe em 2 s.**
- **Não fica idêntica à inteira:** diferença de −24 a −64 dB, com volume geral a até 0,07 dB. Serve para ouvir; o arquivo final deve ser refeito inteiro.
- **Prévia por janelas de 5 s:** igual à inteira (−138 dBFS ou menos), menos no meio segundo de cada ponta da música, onde a diferença chega a −52 dBFS. É o comportamento já escrito em `som/fita.py`.
- **Mudar uma nota mexe nas outras.** No clarinete, trocar uma nota mudou o que vem depois tanto quanto a própria nota (−4 dBFS), porque o sorteio é um só para o instrumento. No contrabaixo do tema da Cygana, o efeito foi de −40 dBFS, porque o reforço do grave usa o pico do trecho inteiro. **Guardar por nota exige semente por nota**, e isso muda o som das músicas aprovadas: só em partitura nova.

Scripts: `t7b_tema.py <música> 20`, `t7c_pedacos.py <música>`, `t7d_rapida.py <música>`.

## 8. Sobreamostragem para FM

Energia fora dos harmônicos, até 20 kHz, em dB (quanto menor, melhor):

| Nota | Razão | Índice | 1x | 2x | 4x | 8x |
|---|---|---|---|---|---|---|
| 223 Hz | 14 | 10 | −7 | −157 | −229 | −231 |
| 881 Hz | 7 | 5 | −8 | −91 | −228 | −229 |
| 881 Hz | 14 | 5 | −1 | −17 | −105 | −224 |
| 881 Hz | 14 | 10 | −1 | −1 | **−28** | −215 |
| 1.759 Hz | 14 | 2 | −6 | −23 | −71 | −226 |
| 3.517 Hz | 1 | 10 | −4 | −108 | −229 | −233 |
| 3.517 Hz | 7 | 5 | −2 | −2 | **−16** | −115 |
| 3.517 Hz | 14 | 10 | 0 | 0 | −1 | −1 |

**Regra prática, tirada da tabela:** há folga quando `portadora + (índice + 8) × modulador` fica abaixo de `fator × 48.000 − 20.000` Hz. Se não couber em 8x, baixar o índice nas notas agudas, como os sintetizadores fazem. A regra foi deduzida destes casos.

Os números usam o filtro ideal na descida. Com o filtro curto que testei em 4x, casos de −200 dB ficam entre −106 e −177: ele também precisa de cuidado, mas não decide o resultado. Script: `t8_fm.py`.

## 9. Chromaprint

Som de 280 s; 20 buscas por linha. Lugar certo = erro menor que 0,3 s.

| Condição | 5 s | 10 s | 20 s | Bits errados |
|---|---|---|---|---|
| Limpo | 20 | 20 | 20 | 3 a 4% |
| AAC 96k e +6 dB | 20 | 20 | 20 | 3 a 4% |
| Voz 6 dB abaixo da música | 20 | 20 | 20 | 18 a 19% |
| Voz igual à música | 7 | 18 | 20 | 33 a 35% |
| Voz 6 dB acima | 2 | 1 | 4 | 35 a 43% |
| Voz igual e música com som de celular | 3 | 7 | 15 | 36 a 41% |

- **Não dá para afirmar presença com voz igual ou mais alta:** trechos que não estavam no som deram até 28 a 40% de bits errados, a mesma faixa dos certos.
- **Limiar sugerido:** abaixo de 15%, é a mesma gravação; de 15 a 28%, candidato para conferir com `sync.py`; acima, não afirmar.
- Posição com erro típico de 70 a 140 ms: precisa do ajuste fino. Calcular 280 s levou 0,3 s.

**Limite.** As músicas artificiais se parecem entre si, o que aproxima os falsos dos certos. Script: `t9_chromaprint.py 0123`; a condição é o número.

## 10. Achar o atraso

Erro típico, em ms, com 8 sorteios por linha. GCC-PHAT na janela de ±60 ms em volta do ponto do `sync.py`.

| Caso | `sync.py` | `sync.py` + GCC-PHAT |
|---|---|---|
| Microfones parecidos, 20 s, sem ruído até ruído 6 dB acima | 0,2 a 0,8 (pior 1,8) | menos de 0,01 |
| Celular com eco, 20 s, mesmo com ruído 12 dB acima | 11 a 19 (pior 26) | menos de 0,01 |
| Celular com eco, 4 s | 12 a 22 (pior 39) | menos de 0,01 |

- **O `sync.py` erra com eco porque segue a energia**, que o eco atrasa.
- **Correlação comum no lugar do GCC** falhou em 2 de 8 casos com eco (3 de 8 em 4 s): pegou outro ciclo da voz.
- **Onde o GCC falha:** se uma reflexão chega tão forte quanto o som direto, ele aponta para a reflexão. Erro de até 6,7 ms, o atraso que dei a ela; nesses casos o `sync.py` errou até 36 ms.

**Deriva em 3 min**, janelas de 6 s e reta que aguenta erro:

| Verdade | GCC, microfones bons | GCC, celular com eco e ruído | `sync.py`, bons | `sync.py`, celular |
|---|---|---|---|---|
| 0 ppm | 0,0 | 0,0 | +0,3 | +1,5 |
| +10 | +10,0 | +10,0 | +6,3 | +7,9 |
| +50 | +50,1 | +49,7 | +52,6 | **+33,7** |
| −120 | −120,1 | −117,7 | −120,2 | −128,1 |

**Um GCC só na tomada inteira não serve com deriva:** a 50 ppm o pico se espalha, e em 60 s ele já quase empata com o segundo. Use janelas de 4 a 10 s.

**Limite.** O eco é simulado e a fonte é a mesma nos dois lados; gravação real terá erro maior que 0,01 ms. Scripts: `t10_atraso.py 20 celular 0,-6`, `t10b_deriva.py`, `t10c_eco.py`.

---

## O que continua aberto
- **Só com gravação real:** estalo em vídeos já entregues, deriva dos aparelhos do usuário, fala com eco de verdade.
- **Só com ouvido:** se o PNS incomoda; `atempo` contra `rubberband` na voz; até onde a sujeira do `asendcmd` passa despercebida.
- **Só com outro programa:** laço do OGG no Godot.
- **Só com download autorizado:** o R3 do Rubber Band e o Signalsmith.

## Como repetir
Da pasta `artifacts/audio-modulo-2026-12/laboratorio`, com a `.venv` do repositório. `t1c_casa.py`, `t1e_is.py`, `t3_stems.py` e `t9_chromaprint.py` leem a música que `t7b_tema.py` grava em `tmp/`: rode antes para `cygana_assalto` e `irisac_orquestra`, com `20`. Apaguei esses arquivos grandes no fim. O `t10_atraso.py` lê três funções do `sync.py` sem importá-lo, porque ele abre o agendador.
