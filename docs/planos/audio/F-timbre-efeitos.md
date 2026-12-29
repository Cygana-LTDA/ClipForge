# F. Criar timbre, modular, tocar gravações, fazer efeitos e guardar sons

Pesquisa de 28/12/2026, 87 itens (F001 a F087). Só leitura: nada foi instalado, rodado nem medido. **Esforço é estimativa minha.** «Testar» marca o que só a máquina ou o ouvido responde; os testes estão na parte 5.

Correção do ponto de partida: o acervo do pixel art já tem **71 efeitos e 100 versões** (contados hoje pelo código), não 56 e 83. O vídeo do HD acrescentou os novos.

---

## 1. Resposta em 10 linhas

1. **Construa primeiro uma «receita de som»**: um arquivo JSON com fontes, camadas, envelopes, movimentos, matriz, macros e semente, tocado por um motor próprio em numpy. **Ela resolve 44 dos 87 itens**, e 49 com o corpo físico, a transformação e a busca de timbre parecido.
2. Não é começar do zero: `musicgen.py` e `pixelstudio/som` já têm onda limitada em banda, envelope, ruído com cor, corda, corpo batido, atrito, bolha, sala e chip. Falta tirar os valores do código e pô-los em dados.
3. Em cima da receita vêm sortear, variar, travar, herdar e gerar vinte de uma vez. É pouco código e muito uso.
4. Depois, **som que segue o movimento** (whoosh, porta, Doppler). É o que os geradores soltos não têm: aqui o motor conhece a posição em cada quadro.
5. **numpy basta para quase tudo**, inclusive granular, espectral e esticar ao extremo. **numba** só entra se o filtro com realimentação ou a corda ficarem lentos.
6. **Faust** é a melhor saída se um dia o usuário quiser girar botões e ouvir na hora: o mesmo código roda em arquivo e no navegador, e o som gerado é nosso.
7. **Gravações como instrumento: decisão do usuário.** Recomendo leitor próprio pequeno e gravações nossas. VCSL e VSCO 2 CE são CC0 de verdade. **Sonatina não serve: a licença proíbe uso em publicidade.**
8. **Não vale:** embutir Surge XT, DawDreamer, SuperCollider ou Pedalboard (GPL), piano com ressonância realista, motor de carro realista, tela de ligar fios.
9. **Onde a síntese perde, segundo testes com ouvintes:** gestos do dia a dia, trovão e passos realistas. Onde ela vai bem: laser, golpe, ar, foguete, sons de tela, de desenho e de 8 bits.
10. **Medida serve para barrar defeito, não para escolher.** Quem escolhe é o ouvido do usuário, com 3 a 5 opções no mesmo volume e sobre a imagem.

---

## 2. Blocos de construção

### Bloco 1. Receita de som e motor de timbre

**O que é.** Um documento pequeno descreve o som; um motor o transforma em WAV. O mesmo documento serve a uma nota de baixo, a um bipe e a uma moeda de jogo.

```json
{ "formato": "clipforge.sound-patch", "versao": 1, "motor": 1, "semente": 7,
  "camadas": [ { "fonte": {"tipo": "onda", "forma": "serra", "vozes": 7, "abre_cents": 18},
                 "teclas": [0, 59], "filtro": {"tipo": "grave", "hz": 900, "q": 1.2}, "volume_db": 0 } ],
  "movimentos": { "env1": {"tipo": "adsr", "a": 0.01, "d": 0.2, "s": 0.6, "r": 0.3},
                  "lfo1": {"tipo": "seno", "hz": 0.5}, "acaso1": {"tipo": "perlin", "hz": 2} },
  "matriz": [ {"de": "env1", "para": "camadas.0.filtro.hz", "oitavas": 3},
              {"de": "forca", "para": "camadas.0.filtro.hz", "oitavas": 1} ],
  "macros": { "tensao": [ {"para": "movimentos.lfo1.hz", "de": 0.5, "ate": 6} ] },
  "travados": ["movimentos.env1"], "herda": null }
```

`fonte.tipo` aceita: onda, tabela, parciais, FM, ruído, pulso de chip, corpo batido (bloco 2), grãos (bloco 3) e gravação (bloco 4). É isso que faz a mesma receita cobrir subtrativa, FM, wavetable, aditiva, ruído, anel e unison.

**Quantos itens resolve.** 44 sozinha: os 14 de timbre, os 11 de movimento, 5 de bateria, os 3 de camadas, 6 de gerador e os 5 de variação. Somando o corpo físico (F009, F010, F065), a transformação (F032) e a busca (F016), são **49**.

**Qualidade: o serrilhado digital (aliasing).** Som digital não guarda nada acima de 24 kHz; o que passa volta como apito desafinado.

| Caso | Solução | Por quê |
|---|---|---|
| Serra, quadrada, triângulo | Tabela limitada em banda, uma por faixa de altura | `musicgen.wavetable` já corta em 16 kHz. Falta trocar de tabela quando a altura anda |
| Aditiva | Somar só os harmônicos que cabem | `chip` e `_harmonicos` já apagam o harmônico quando ele passa do limite |
| FM, anel, onda torcida, saturação | Calcular em 4 vezes a taxa e reduzir por FFT | Criam frequências novas sem limite; a tabela não resolve |
| Onda reiniciada (hard sync) | O mesmo 4 vezes, ou polyBLEP | O polyBLEP suaviza o degrau por fórmula ([Välimäki e Huovilainen, 2007](https://doi.org/10.1109/MSP.2007.323276)). Foi feito para gastar pouco; fora do tempo real, sobreamostrar é mais simples e geral |

**Filtro que se move.** O filtro comum depende da amostra anterior, e laço de amostras em Python puro é lento. Três saídas, na ordem: (1) mudar o volume de cada harmônico no tempo, exato e já usado aqui; (2) filtrar em janelas, como `pecas.varre` e `musicgen.riser`; (3) filtro recursivo com numba, só para ressonância forte.

**Formas de fazer: o motor**

| Motor | Licença do código | Situação em 2026 | Windows, sem CUDA | Mesmo som duas vezes | Mesmo som no navegador | Para nós |
|---|---|---|---|---|---|---|
| **numpy próprio** ← recomendado | nossa; numpy é BSD | já em uso (2.5.4) | sim | sim na mesma máquina; já há teste | não; toca o WAV | Base pronta, sem dependência nova |
| **numpy + numba** | BSD; llvmlite BSD e Apache | 0.68.1, 27/10/2026; aceita numpy < 2.6 | sim, roda no 3.12; soma ~45 MB | sim se `fastmath` ficar desligado; testar | não | Só se o teste T1 pedir |
| **TypeScript próprio** | nossa | — | sim (Node) | bit a bit se usar seno próprio, como `sonify.ts` | **sim** | Bom se a prévia virar interativa; joga fora a base em Python |
| **Faust** | compilador LGPL 2.1; **código gerado é nosso** se as bibliotecas usadas permitirem | 2.95.5, 28/11/2026; muito ativo | instalador de 64 bits; `cyfaust` 0.3.1 (MIT, declarado em fase alfa) tem pacote para Python 3.12 | testar | **sim**: `@grame/faustwasm` 0.25.2 roda no navegador e no Node, inclusive fora do tempo real | Melhor plano B. É outra linguagem para aprender |
| **Csound 7** | LGPL 2.1 | 7.0.0, 21/10/2026 | zip de 31 MB | sim com semente fixa; `seed 0` usa o relógio | sim: `@csound/browser` 7.0.0 | Completo, mas linguagem antiga e enorme |
| **Pure Data / libpd** | BSD | Pd 0.57-1 e libpd 0.16.1, 2026 | sim | testar | WebPd ainda em alfa | Bom para **ler** as receitas de Farnell |
| **SignalFlow** | **dupla**: MIT só dentro do Python; fora dele, acordo com o autor | 0.6.1, 09/12/2026 | pacote para 3.12 | testar | não | A licença trava uso no C# ou em executável |
| **Cmajor** | GPL 3 ou comercial; C++ gerado é nosso | 1.0.3415, 12/2026 | instalador | testar | não confirmado | Sem vantagem sobre o Faust |
| **SuperCollider** (modo sem tempo real) | GPL 3 | 3.14.1, 11/2025 | zip | não confirmado | porte de terceiros em AGPL | Só como programa à parte |
| **DawDreamer** | GPL 3 | 0.9.0, 12/08/2026 | pacote para 3.12, 23 MB | testar | não | Hospeda plugins; não precisamos |
| **Surge XT em Python** | GPL 3 | 1.4.2, 28/12/2026 | **precisa compilar**; não há pacote no PyPI | testar | não | 3.500 sons prontos, mas alheios |

**O que muda se for GPL.** Para a FSF, programas que se falam por linha de comando e arquivo são normalmente programas separados; carregados no mesmo processo, quase com certeza viram um só. O áudio que sai não herda a licença, **salvo se copiar som que veio dentro do programa**. Na prática:
- Chamar como `.exe` à parte: pode. Se for distribuído junto, a licença e o código-fonte dele vão junto.
- `import` no nosso Python (DawDreamer, Pedalboard, surgepy): trate como parte do nosso código. Como o repositório é público, evite.
- Timbres e tabelas de fábrica têm licença própria. Usar os nossos resolve.

**Recomendada:** motor próprio em numpy, atrás de `python -m audio`, com `motor: 1` gravado na receita. O usuário já ouve arquivo renderizado, então a prévia continua igual ao final.

**O que já existe e serve de base:** `musicgen.py` (`wavetable`, `lookup`, `adsr`, `Drums`, `riser`), `instrumentos.py` (`curvas`, `_harmonicos`, `chip`), `pecas.py` (`varre`, `fecha`), `base.py` (`ruido`, `sala`, `curva`, `forca`, `cliques`).

**Riscos**
- **Atualizar o numpy pode mudar sons.** A política dele permite mudar a sequência sorteada por `default_rng` entre versões. Guarde o WAV aprovado com hash, além da receita, e a versão do numpy no recibo.
- **Outra máquina dá outro último bit.** A casa já registrou isso em `tests/test_sons.py`: seno e FFT arredondam diferente em cada processador e versão do numpy. O som é o mesmo ao ouvido; o hash, não. Por isso o teste compara uma «impressão» (volume por tempo e faixa, folga de 0,25 dB). Faça igual na receita e use hash só para o WAV pronto. Bit a bit entre máquinas pede seno próprio, como em `AnimationSonify`.
- **Receita com opções demais.** Comece com 6 fontes e 4 movimentos; cresça por pedido, como nos modelos de animação.
- Não migrar os 71 efeitos aprovados: `tests/sons.json` guarda a impressão deles, e a receita nova teria de repeti-la.

**Como provar que ficou bom:** varredura de 20 Hz a 16 kHz com energia fora dos harmônicos abaixo de −80 dB; duas rodadas iguais bit a bit; nenhum estalo em `cliques`; refazer 5 sons do anúncio só com receita e comparar às cegas.

#### Fluxo 1.1: criar um timbre
- `Caso de uso:` quero um som novo e não tenho gravação dele.
- `Itens:` F001, F002, F003, F004, F005, F007, F011, F012, F015, F017, F018, F035, F036, F077
- `P1. Vai girar botões e ouvir na hora? → sim: P5 / não: P2`
- `P2. O som tem altura definida (nota)? → sim: P3 / não: OPÇÃO A`
- `P3. A cor do som muda enquanto a nota dura? → sim: OPÇÃO B / não: P4`
- `P4. É metálico, de sino ou robótico? → sim: OPÇÃO C / não: OPÇÃO D`
- `P5. Aceita instalar um compilador de som? → sim: OPÇÃO E / não: OPÇÃO D`
- `OPÇÃO A: ruído com cor e filtro | numpy | nossa | P | roda | não faz melodia`
- `OPÇÃO B: tabela de ondas que anda | numpy | nossa | M | roda | precisa de boas tabelas`
- `OPÇÃO C: FM ou anel, em taxa 4x (8x no agudo) | numpy | nossa | M | roda | difícil prever o som`
- `OPÇÃO D (recomendada): onda rica e filtro | numpy | nossa | M | roda | ouve após gerar`
- `OPÇÃO E: motor ao vivo | Faust em Wasm | LGPL, som nosso | G | roda | outra linguagem`

#### Fluxo 1.2: dar movimento ao som
- `Caso de uso:` o timbre está bom, mas parado.
- `Itens:` F023, F024, F025, F026, F027, F028, F029, F030, F031, F033, F034
- `P1. O movimento vem de outro som (voz, música)? → sim: OPÇÃO A / não: P2`
- `P2. Ele se repete num ritmo? → sim: P3 / não: P4`
- `P3. Anda em degraus, no tempo da música? → sim: OPÇÃO B / não: OPÇÃO C`
- `P4. Precisa parecer imprevisível? → sim: OPÇÃO D / não: P5`
- `P5. Move vários ajustes de uma vez? → sim: OPÇÃO E / não: OPÇÃO F`
- `OPÇÃO A: seguir o volume do outro | envelope em numpy | nossa | P | roda | exige o outro pronto`
- `OPÇÃO B: fila de degraus | passos presos ao andamento | nossa | P | roda | soa mecânico`
- `OPÇÃO C: balanço lento (LFO) | seno, triângulo ou pulso | nossa | P | roda | padrão se nota`
- `OPÇÃO D: acaso com limite | ruído suave com semente | nossa | P | roda | pede escolher semente`
- `OPÇÃO E: macro com nome e estados | lista de destinos | nossa | P | roda | alguém calibra`
- `OPÇÃO F (recomendada): curva por pontos | ADSR ou desenho | nossa | P | roda | feita à mão`

#### Fluxo 1.3: montar a bateria
- `Caso de uso:` preciso de bateria e quero mexer em cada peça.
- `Itens:` F019, F020, F021, F022, F037, F049
- `P1. O problema é uma peça só? → sim: P2 / não: P3`
- `P2. Uma batida atropela a outra? → sim: OPÇÃO A / não: OPÇÃO B`
- `P3. Já tem as peças e quer mais peso? → sim: OPÇÃO C / não: P4`
- `P4. Quer som de bateria de verdade? → sim: OPÇÃO D / não: OPÇÃO E`
- `OPÇÃO A: grupos que se calam | regra na receita | nossa | P | roda | corte seco se curto demais`
- `OPÇÃO B (recomendada): kit com uma linha por peça | JSON | nossa | P | roda | mais ajustes`
- `OPÇÃO C: tratar as peças juntas | compressão e saturação | nossa | M | roda | perde nuance`
- `OPÇÃO D: peças gravadas | bloco 4 | nossa ou CC0 | M | roda | usuário decide`
- `OPÇÃO E: peças por conta | tom, ruído e quedas | nossa | P | roda | soa eletrônico`

#### Fluxo 1.4: juntar sons num só
- `Caso de uso:` um som sozinho está magro e quero guardar a combinação.
- `Itens:` F013, F014, F064
- `P1. É uma nota tocada (não um acontecimento)? → sim: P2 / não: P3`
- `P2. Graves e agudos usam sons diferentes? → sim: OPÇÃO A / não: OPÇÃO B`
- `P3. Vai tocar muitas vezes seguidas? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A: dividir o teclado | faixa de teclas por camada | nossa | P | roda | uso raro`
- `OPÇÃO B (recomendada): camadas com volume próprio | receita | nossa | P | roda | pode embolar`
- `OPÇÃO C: começo, corpo e fim sorteados | três listas | nossa | P | roda | nem toda mistura soa bem`
- `OPÇÃO D: somar na lista de efeitos | já existe | nossa | P | roda | a combinação não fica guardada`

---

### Bloco 2. Objetos que vibram: corda, tubo, placa e batida

**O que é.** Calcular o que bate e o que ressoa. Trocar só o material muda o som, como no mundo.

**Formas de fazer**

1. **Modos (síntese modal)** ← recomendada para batida, raspão, sino e lâmina. O objeto é uma lista de frequências, cada uma com queda e volume; a batida é um pulso curto. Batida macia dá pulso longo e som fechado. `base.modal` e `base.pulso` já fazem isso. Base: [van den Doel, Kry e Pai, 2001](https://www.cs.mcgill.ca/~kry/pubs/foleyautomatic/foleyautomatic.pdf), que também cobre raspar e rolar.
2. **Corda e tubo com eco curto (Karplus-Strong, guia de onda)** ← recomendada para corda. `instrumentos.corda` já é a versão completa, calculada em frequência: rigidez, ponto do ataque, corpo e duas vibrações. Base: [Smith, *Physical Audio Signal Processing*](https://ccrma.stanford.edu/~jos/pasp/). O estudo clássico de corda dedilhada é de 1983.
3. **Simulação completa (malha, ar em volta).** Melhor física, custo de semanas, ganho incerto em vídeo. Não recomendo.

**Raspar e rolar** pedem mais que ruído filtrado: [Agarwal e outros, 2021](https://arxiv.org/abs/2112.08984) limitam a força de contato, variam a pressão da mão e mudam a ressonância com a posição. Com isso os ouvintes acharam os raspões realistas. `pecas.atrito` é o começo.

**Tabela de materiais (o que falta).** Madeira: queda rápida, pouco agudo. Vidro: modos claros e espaçados. Metal: modos densos, queda longa. Cerâmica: curta e brilhante. Borracha: grave e abafada. O Bfxr2 (MIT) usa as mesmas cinco famílias com tamanho, oco, dureza e amortecimento. É ótimo **mapa de botões**; escreva a conta nossa.

**Riscos:** soar sintético quando os modos são perfeitos demais (o desvio por golpe já existe); piano solo exposto, que pede um modelo do nível do Pianoteq.

**Como provar:** o usuário ouve a mesma batida em 5 materiais e diz qual é qual. Acertar 4 de 5 aprova a tabela.

#### Fluxo 2: algo é batido, raspado ou dedilhado
- `Caso de uso:` um objeto da cena é tocado e precisa soar como o material dele.
- `Itens:` F009, F010, F050, F052, F065
- `P1. É um instrumento tocando nota? → sim: P2 / não: P4`
- `P2. É piano sozinho, sem nada por cima? → sim: OPÇÃO A / não: P3`
- `P3. A corda ou o tubo segue vibrando? → sim: OPÇÃO B / não: OPÇÃO C`
- `P4. O contato é contínuo (raspar, rolar)? → sim: OPÇÃO D / não: OPÇÃO C`
- `OPÇÃO A: piano gravado | bloco 4 | nossa ou CC0 | M | roda | usuário decide usar gravação`
- `OPÇÃO B: corda e tubo por conta | já existe, abrir ajustes | nossa | M | roda | arco é o mais difícil`
- `OPÇÃO C (recomendada): modos por material | numpy | nossa | M | roda | objeto complexo soa simples`
- `OPÇÃO D: atrito com força variável | artigo de 2021 | nossa | M | roda | pede calibrar de ouvido`

---

### Bloco 3. Transformar uma gravação em textura

**O que é.** Uma gravação nossa vira nuvem, congela, estica ou anda para outro som.

**numpy basta?** Sim. Tudo aqui é recortar, janelar, FFT e somar, em arrays inteiros.

| Forma | Como | Bom para | Ruim para |
|---|---|---|---|
| **Grãos** | 20 a 100 ms com janela, sorteados com semente, somados com `poe` | nuvem, textura, ambiente | fala inteligível |
| **Esticar ao extremo** ← a mais barata | janela grande, guarda a força e sorteia a fase (Paulstretch) | fundo etéreo, 8 vezes ou mais | ataques; encurtar |
| **Janelas com fase corrigida** (phase vocoder) | FFT curta, fase acompanhada | congelar, esticar até 2 vezes | ataque borra |
| **Harmônicos mais ruído** | acha a altura, separa parciais e chiado | mudar timbre de voz, passar de um som a outro | sons sem altura |

O código em Python do próprio autor do Paulstretch declara **domínio público** no arquivo. São poucas dezenas de linhas; reescreva em numpy, sem o scipy. Para esticar 10% a 30% com qualidade, o FFmpeg daqui já tem `rubberband` (assunto da frente B).

**Passar de um som a outro (F032).** Entre duas **receitas** da mesma estrutura é interpolar números. Entre **gravações**, alinhe no tempo e interpole o contorno do espectro em cada janela. Voz virando criatura funciona melhor com o contorno (formantes) do que com troca de volume.

**Riscos:** fase sorteada apaga batidas; grão curto demais zumbe. **Como provar:** sem estalo, volume estável em janelas de 0,5 s, e ouvido.

#### Fluxo 3: transformar um som gravado
- `Caso de uso:` tenho uma gravação e quero outra coisa a partir dela.
- `Itens:` F006, F008, F032, F055, F056
- `P1. Só quero tocar de trás para a frente? → sim: OPÇÃO A / não: P2`
- `P2. Quero que ela vire outro som aos poucos? → sim: OPÇÃO B / não: P3`
- `P3. Precisa durar muito mais (8 vezes ou mais)? → sim: OPÇÃO C / não: P4`
- `P4. Quer congelar um instante exato? → sim: OPÇÃO D / não: OPÇÃO E`
- `OPÇÃO A: inverter | uma linha de numpy | nossa | P | roda | nada`
- `OPÇÃO B: misturar contornos do espectro | numpy | nossa | G | roda | artefato em sons distantes`
- `OPÇÃO C (recomendada): fase sorteada | numpy | nossa | P | roda | some o ritmo original`
- `OPÇÃO D: janela congelada | FFT curta | nossa | M | roda | ataque borra`
- `OPÇÃO E: nuvem de grãos | numpy com semente | nossa | M | roda | perde a fala`

---

### Bloco 4. Gravações como instrumento (decisão do usuário)

Hoje a casa não usa nenhuma gravação de instrumento, e o usuário prefere material próprio. As opções, sem dar por decidido:

**De onde vêm as gravações**

| Via | Licença conferida na fonte | Tamanho e estado | Custo |
|---|---|---|---|
| **Gravar as nossas** ← recomendada para objetos e instrumentos pequenos | nossa | cresce aos poucos | tempo e silêncio do usuário |
| **VCSL** (Versilian) | **CC0**: uso comercial, sem crédito | repositório de 3,9 GB; parado desde 2019 | baixar (autorização) |
| **VSCO 2 Community Edition** | **CC0** | 2,3 GB; arquivado, última versão 1.1.0 | baixar (autorização) |
| **Univ. of Iowa MIS** | página diz qualquer projeto, sem restrição; não é CC0 formal | orquestra em 3 forças; sem mapa pronto | baixar e montar |
| Salamander Grand Piano | **CC BY 3.0** nesse repositório: exige crédito | 16 forças, uma nota a cada 3 semitons | crédito em todo vídeo |
| Philharmonia | gratuita, uso comercial livre; proibido redistribuir «como está» | — | serve em trilha; não em pacote de jogo nem sampler |
| **Sonatina (SSO)** ✗ | **CC Sampling Plus 1.0: exclui uso em publicidade**; o autor diz não saber a origem de parte dos arquivos | 1,3 GB | **não usar** |

**Com o que tocar**

| Forma | Licença | Situação | Windows | Prós e contras |
|---|---|---|---|---|
| **Leitor próprio mínimo em numpy** ← recomendada | nossa | — | sim | A gravação é só mais uma fonte da receita: filtro, LFO e macro valem para ela. Lê um subconjunto do SFZ. Perde bibliotecas complicadas |
| **sfizz** (`sfizz_render`) | BSD 2 | estável 1.2.3 é de **janeiro de 2024**; desenvolvimento ativo em 12/2026 | zip de 64 bits na versão diária | Lê quase todo o SFZ, por linha de comando: SFZ + MIDI = WAV. **A semente fixa (`--seed`) entrou hoje, 28/12/2026, só na versão diária**; na 1.2.3 ela não existe |
| **FluidSynth** | LGPL 2.1 | 2.6.4, 13/12/2026 | zip de 2 MB | O padrão para SoundFont. Traz eco e coro ligados: desligar. Não é para SFZ |
| **TinySoundFont** | MIT | ativo; pacote Python 0.3.7 (06/2025) para 3.12 | sim | Um arquivo só; menos recursos |
| **SpessaSynth** | Apache 2.0 | 4.4.16, 07/12/2026 | Node e navegador | SF2, SF3 e DLS, tempo real e arquivo. Melhor se a tela tocar SoundFont |

**O leitor próprio precisa de:** zonas por tecla e força, nota original, passagem suave entre camadas, alternância em ordem ou sorteio com semente, laço com emenda, som ao soltar, grupo que cala, ajuste fino. O sfizz marca todos esses como prontos na página de estado dele, então serve de **gabarito**: toque o mesmo SFZ nos dois e compare.

**Mudar a altura:** hoje `np.interp` (linha reta entre amostras) perde agudo e cria serrilhado ao subir. Use janela de seno com corte e no máximo 3 semitons para cada lado da nota gravada.

**Gravar as nossas: roteiro curto.** Uma nota a cada 3 semitons, 2 ou 3 forças, 3 repetições nas batidas, 1 s de sala vazia. Nome do arquivo com nota, força e repetição (padrão do VCSL). O programa corta, acha a nota, iguala o volume e propõe o laço; a pessoa confirma. Dez garrafas são uma boa primeira prova.

**Ligação real entre notas (F047):** com gravação, pede a passagem gravada em cada intervalo. Alternativa barata: cruzar as duas notas em 40 a 80 ms sem o ataque da segunda. Arco e sopro calculados já ligam de verdade; para melodia, prefira-os.

**Riscos:** peso fora do Git; laço audível; afinação errada em sons sem altura (a pessoa decide); mistura de licenças. Cada pasta leva ficha de origem, como as músicas.

#### Fluxo 4.1: tocar uma gravação como instrumento
- `Caso de uso:` quero o som de um instrumento ou objeto real tocando notas.
- `Itens:` F039, F040, F041, F042, F044, F045, F046, F047, F048, F051, F053
- `P1. Dá para gravar o objeto aqui? → sim: OPÇÃO A / não: P2`
- `P2. O instrumento calculado da casa já convence? → sim: OPÇÃO B / não: P3`
- `P3. O usuário autoriza baixar gravações CC0? → sim: P4 / não: OPÇÃO B`
- `P4. O instrumento usa só recursos simples do SFZ? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A (recomendada): gravações nossas | leitor próprio | nossa | M | roda | tempo de gravar`
- `OPÇÃO B: instrumento por conta | já existe | nossa | P | roda | menos natural de perto`
- `OPÇÃO C: VCSL ou VSCO 2 | leitor próprio | CC0 | M | roda | gigabytes, som de terceiros`
- `OPÇÃO D: programa à parte | sfizz_render diário | BSD | P | roda | versão ainda não estável`

#### Fluxo 4.2: montar e conferir o instrumento
- `Caso de uso:` tenho uma pasta de gravações e quero um instrumento.
- `Itens:` F043, F054, F087
- `P1. O instrumento já está montado? → sim: OPÇÃO A / não: P2`
- `P2. As gravações já existem em arquivo? → sim: P3 / não: OPÇÃO B`
- `P3. O nome do arquivo diz a nota? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A: conferir arquivos e hash | Python | nossa | P | roda | não julga o som`
- `OPÇÃO B: roteiro de gravação guiada | FFmpeg e corte | nossa | G | roda | precisa do aparelho`
- `OPÇÃO C: montar pelo nome | padrão do VCSL | nossa | P | roda | nome errado engana`
- `OPÇÃO D (recomendada): achar a nota | YIN em numpy | nossa | M | roda | pessoa confirma`

---

### Bloco 5. Fábrica de efeitos: sortear, variar, travar

**O que é.** Um gerador por categoria sorteia uma receita dentro de limites bons. Tudo o mais (parente, trava, lote, herança) é operação sobre a receita.

**Formas de fazer**

1. **Categorias nossas sobre a receita** ← recomendada. Cada categoria é uma lista de faixas. Exemplo: moeda = pulso, duas notas subindo, queda curta. A pessoa vê 4 sorteios, escolhe um e pede parentes.
2. **Copiar um gerador pronto e aberto.**

| Projeto | Licença | O que ensina |
|---|---|---|
| **Bfxr2** | MIT; partes em Apache 2.0 e ondas CC0 | **23 geradores**: passos, batida por material, whoosh, motor, quebra, papel e tecido, criaturas, glitch. Semente refaz igual; variação parte sempre do original; roda em Node sem navegador. Mono, 44,1 kHz. Ativo em 12/2026 |
| **jsfxr** | Unlicense | 10 categorias, receita em JSON e em texto curto |
| **ZzFX** | MIT | 21 números fazem o som; menos de 1 kB. O desvio usa `Math.random`: sem zerá-lo, não repete igual |

O Bfxr2 é o achado desta parte: ele já desenhou os botões de quase todos os F065 a F074. Usá-lo como dependência é possível (326 kB, sem rede), mas contraria o gosto por material próprio. **Use como mapa e escreva os nossos.** Os terrenos dele vêm dos exemplos de Farnell; a licença desses exemplos na página da MIT Press não foi confirmada, então não os copie.

**Operações**
- **Variar (F059):** soma acaso a cada número, em fração da faixa dele (5% a 10%). Sempre a partir do original, para não derivar. Nota, onda e curva ficam fixas.
- **Travar (F060):** lista de caminhos da receita que o sorteio não toca.
- **Lote (F061):** semente 1 a 24, **com teste de distância**: descarta o que saiu igual demais e o que fugiu. Isso responde ao teste antigo, em que mudar o sorteio do passo quase não mudou o som.
- **Herdar (F063):** `herda: "porta"` mais as diferenças. Corrigir a mãe corrige as filhas, mas filha aprovada fica presa à versão da mãe.
- **Família de tela (F075):** um timbre e uma escala; confirmar sobe, cancelar desce, passar é uma nota só.
- **Efeito escrito em notas (F081):** `compor.py` já toca partitura; falta aceitar uma curtinha fora de um vídeo.

**Criar parecido com uma gravação (F016).** Três formas: (a) medir altura, envelope e brilho e escolher a receita mais próxima do acervo, barata e útil; (b) busca por tentativa (CMA-ES) sobre 15 a 25 ajustes, comparando espectros; (c) rede neural treinada. Um estudo de março de 2026 achou (b) melhor que seguir gradiente, e notou que mais parâmetros nem sempre ajudam ([Instrumental](https://arxiv.org/abs/2603.15905)). **Aviso:** o Bfxr2 tentou (c) e publicou o resultado: nota média 1,55 de 5 em dez sons simples, e o refino piorou. Faça (a) e depois (b), prometendo «ponto de partida».

**Descrever em texto (F058, F082):** aqui a IA local é a melhor opção para sons orgânicos e raros (criatura, multidão, cena). É da frente H. Antes dela, um agente pode escrever a **receita** a partir do texto, sem modelo novo, para tudo que o gerador cobre.

**Riscos:** todo som com cara de 8 bits se só houver onda simples (por isso ruído, modos e sala entram na mesma receita). **Como provar:** 20 sorteios por categoria; o usuário marca os que usaria. Meta sugerida: 1 em 4.

#### Fluxo 5.1: preciso de um efeito novo agora
- `Caso de uso:` a cena pede um som e não sei fazer.
- `Itens:` F057, F058, F075, F076, F078, F081, F082, F086
- `P1. Já existe um parecido no acervo? → sim: OPÇÃO A / não: P2`
- `P2. É de tela, jogo, impacto ou tensão? → sim: P3 / não: P4`
- `P3. Deve combinar com a música? → sim: OPÇÃO B / não: OPÇÃO C`
- `P4. Um gerador da casa cobre (passo, vento)? → sim: OPÇÃO D / não: OPÇÃO E`
- `OPÇÃO A: variar o que existe | fluxo 5.2 | nossa | P | roda | fica na mesma família`
- `OPÇÃO B: efeito em notas | partitura curta | nossa | P | roda | não serve a ruído`
- `OPÇÃO C (recomendada): sorteio por categoria | receita | nossa | M | roda | muitos não servem`
- `OPÇÃO D: gerador da categoria | blocos 2 e 6 | nossa | M | roda | soa menos que gravação`
- `OPÇÃO E: IA por texto | frente H | código e pesos à parte | G | testar | baixar modelo`

#### Fluxo 5.2: gostei, quero outros parecidos
- `Caso de uso:` um som foi aprovado e preciso de irmãos dele.
- `Itens:` F059, F060, F061, F062, F063
- `P1. O som tem receita (não é só WAV)? → sim: P2 / não: OPÇÃO A`
- `P2. Quer escolher cada um de ouvido? → sim: P3 / não: OPÇÃO B`
- `P3. Alguma parte não pode mudar? → sim: OPÇÃO C / não: P4`
- `P4. As versões têm nome (madeira, ferro)? → sim: OPÇÃO D / não: OPÇÃO E`
- `OPÇÃO A: mexer no arquivo | altura, brilho e tempo | nossa | P | roda | pouca variação`
- `OPÇÃO B: lote com filtro de distância | sementes | nossa | M | roda | medida não é ouvido`
- `OPÇÃO C: travar e sortear o resto | lista de travas | nossa | P | roda | menos surpresa`
- `OPÇÃO D: herdar da receita-mãe | só diferenças | nossa | P | roda | mãe muda, filhas mudam`
- `OPÇÃO E (recomendada): variar de 5 a 10% | receita | nossa | P | roda | saltos grandes não saem`

#### Fluxo 5.3: quero parecido com uma referência
- `Caso de uso:` tenho uma gravação e quero o timbre em receita editável.
- `Itens:` F016
- `P1. Basta chegar perto e depois ajustar? → sim: P2 / não: OPÇÃO A`
- `P2. Há algo parecido no banco? → sim: OPÇÃO B / não: OPÇÃO C`
- `OPÇÃO A: tocar a própria gravação | bloco 4 | da gravação | M | roda | exige direito sobre ela`
- `OPÇÃO B (recomendada): vizinho mais próximo | medidas | nossa | P | roda | depende do banco`
- `OPÇÃO C: busca por tentativa | CMA-ES próprio | nossa | M | roda, testar tempo | acerto varia`

---

### Bloco 6. Passos, clima, máquinas e ambientes longos

**Formas de fazer: natureza e máquinas**

1. **Eventos sorteados mais ressonância (PhISEM)** ← recomendada. Muitos grãozinhos de ruído com ritmo e tamanho estatísticos, passando pela ressonância da superfície. É a base de cascalho, folha, gelo, chuva e fogo. `base.papel` já é exatamente isso.
2. **Física detalhada** (cada gota, chama por volume). Existe em artigos; cara e difícil de comandar.
3. **Textura a partir de uma gravação nossa** (grãos reembaralhados). Mais real, menos controlável.

| Som | Conta | Botões | Base |
|---|---|---|---|
| **Passo** | calcanhar + ponta (dois contatos) × piso em grãos × sola | piso, calçado, peso, ritmo, assimetria | [Cook, 2002](https://soundlab.cs.princeton.edu/publications/billsgait.pdf); [Turchet, 2016](https://www.eecs.qmul.ac.uk/~josh/documents/2016/turchet%20-%202016.pdf) |
| **Chuva** | impacto + bolha por gota, somados a um chiado estatístico | força, superfície, dentro ou fora | [Liu, Cheng e Tong, 2019](https://doi.org/10.1145/3306346.3323045) |
| **Vento** | ruído em faixas, com rajada lenta e assobio | força, rajada, fresta | Farnell, prática 18 |
| **Fogo** | chiado grave + estalos + sopro | tamanho, umidade | Farnell, prática 11 |
| **Trovão** | estouro + rolos atrasados + ecos | distância, violência | [Fineberg e outros, 2022](https://arxiv.org/abs/2204.08026) |
| **Motor** | pulsos na ordem dos cilindros → ressonador do escape | rotação, carga, cilindros | [modelo de pulsos, 2026](https://arxiv.org/abs/2603.09391) |

O livro de Andy Farnell, *Designing Sound* (MIT Press, 2010), tem 35 exercícios que cobrem quase esta lista inteira, de sirene a helicóptero. É o melhor manual para as nossas contas.

**Expectativa honesta.** Nenhum trovão calculado passou por real, nem no estudo com mais de 50 ouvintes. Passos calculados perderam para modelos treinados em gravações ([ProVE, 2023](https://arxiv.org/abs/2303.02396)). Em 2018, porém, um dos métodos (aditivo) empatou com gravação nas oito classes testadas ([Moffat e Reiss](https://doi.org/10.1145/3165287)). Em pixel art e desenho o estilo ajuda, mas um estudo de maio de 2026 achou os sons do dia a dia menos críveis também em cenas animadas. **Passo e trovão realistas são os primeiros candidatos a gravação própria.**

**Carro realista (F074):** ventilador, motor elétrico e drone são simples (M). Carro com troca de marcha convincente é outro projeto (G). Há código aberto para estudar: `engine-sim` (MIT, parado desde 2024). O Sound Design Toolkit é GPL 3.

**Formas de fazer: fundo longo que não repete**

1. **Gerar o tempo todo, sem laço** ← recomendada para vídeo. Leito de ruído calculado em blocos, rajadas lentas por ruído suave, e eventos (grilo, carro longe) sorteados com intervalo mínimo. `pista.Camada` já calcula fundo por trecho sem ocupar memória; hoje ela repete um laço.
2. **Laços de tamanhos diferentes** ← recomendada para jogo. Três laços de 11, 13 e 17 s só se repetem juntos após 40 minutos.
3. **Laço único comprido.** Simples e pesado; o ouvido acha a emenda ou o evento marcante.

**Copiar o fundo de outra gravação (F073).** O RX tem dois modos, e os dois dão para fazer: **parado** (mede o espectro nas pausas e gera ruído com ele) e **vivo** (reembaralha pedacinhos reais). Entra como camada nova, com transições de 50 a 200 ms; o original não muda. É o item deste grupo mais útil para a Edição hoje.

**Como provar:** o usuário ouve 3 minutos do fundo e aponta se algo voltou. Para F073, ele tenta achar o remendo de olhos fechados.

#### Fluxo 6.1: passos, clima e máquinas
- `Caso de uso:` a cena tem alguém andando, chuva ou um motor.
- `Itens:` F069, F071, F074
- `P1. A imagem é filmada, com som exposto? → sim: P2 / não: P3`
- `P2. Dá para gravar esse som aqui? → sim: OPÇÃO A / não: OPÇÃO B`
- `P3. É carro ou moto em destaque? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A: gravação nossa em pedaços | grãos ou alternância | nossa | M | roda | menos controle`
- `OPÇÃO B: conta com sala e outros sons | mistura | nossa | M | roda | sozinho não convence`
- `OPÇÃO C: pulsos e escape | motor por rotação | nossa | G | roda | realismo limitado`
- `OPÇÃO D (recomendada): eventos sorteados | piso, força, ritmo | nossa | M | roda | estilizado`

#### Fluxo 6.2: fundo de lugar
- `Caso de uso:` a cena está com silêncio vazio ou com um buraco no fundo.
- `Itens:` F072, F073
- `P1. Precisa casar com uma gravação existente? → sim: P2 / não: P3`
- `P2. O fundo dela é constante (ar, chiado)? → sim: OPÇÃO A / não: OPÇÃO B`
- `P3. Vai para vídeo de duração conhecida? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A (recomendada): ruído com o mesmo espectro | numpy | nossa | P | roda | não imita vida`
- `OPÇÃO B: pedaços reembaralhados | grãos da pausa | nossa | M | roda | precisa de pausa longa`
- `OPÇÃO C (recomendada): gerar inteiro, sem laço | blocos | nossa | M | roda | mais cálculo`
- `OPÇÃO D: laços de tamanhos diferentes | 11, 13, 17 s | nossa | P | roda | três arquivos`

---

### Bloco 7. Som guiado pelo movimento ou pela voz

**O que é.** O som lê posição e velocidade em vez de ser colocado à mão.

**Já temos quase tudo.** `pixelstudio/motor/curvas.py` dá a posição exata em qualquer instante. O motor de animação já transforma valor por quadro em tom, idêntico bit a bit em C# e TypeScript (`AnimationSonify`). No Cenário 3D, falta exportar a posição por quadro (não conferi se já existe).

**A conta comum.** Curva por quadro → interpolar para 48 kHz → velocidade e aceleração → matriz da receita. Vídeo tem 30 valores por segundo e som tem 48 mil, então o detalhe fino do contato precisa ser criado no lado do som; é a ideia central de van den Doel e colegas. No pixel art o desenho anda a 12 poses por segundo: use a **curva**, não as poses, ou o som treme.

| Uso | O que manda em quê |
|---|---|
| **Whoosh** (F066) | velocidade → volume e altura do sopro; pico no ponto mais rápido; tamanho → grave |
| **Porta, corda, gaveta** (F068) | velocidade angular → puxões por segundo em `atrito`; parou, calou |
| **Passagem** (F079) | distância → atraso variável, volume e lado. O Doppler sai do atraso, sem fórmula de altura |
| **Distância** (F080) | metros → queda de agudo (ISO 9613-1; o `pyfar`, MIT, tem a conta) e de volume. `espaco.longe` já faz para a voz |
| **Desenho à mão** (F067) | traço com tempo → a mesma curva |

Para o vento de objetos há modelo com física e teste: a maioria soou tão plausível quanto gravação, menos a espada ([Selfridge, Moffat e Reiss, 2017](https://doi.org/10.3390/app7111177)). No primeiro estudo do grupo, sobre a espada, **a versão com menos física pareceu mais autêntica**. Comece pelo sopro simples guiado por velocidade.

**Formas de receber a curva:** (1) ler do documento da animação ← recomendada, exata; (2) a pessoa desenha pontos num arquivo ou na tela; (3) medir o movimento no vídeo filmado por visão, sujeito a erro (G).

**Voz «tch tch» que vira efeito (F070)**

| Forma | Como | Licença | Avaliação |
|---|---|---|---|
| **Voz como controle** ← recomendada | acha cada ataque; mede força, duração e brilho; dispara a receita (folha, couro, armadura) | nossa | Nada da voz fica no som. Ritmo humano, timbre da casa |
| **Mosaico** | cada pedaço da voz é trocado pelo pedaço mais parecido de um banco nosso | «Let it Bee» tem código em Apache 2.0; o Concatenator é **não comercial** ✗ | Contínuo e rico; pede banco de gravações |
| **Modificar a voz** | grãos, filtro e altura | nossa | Rápido para criatura; ainda soa boca |
| **IA que imita** | frente H | — | Só com modelo autorizado |

**Riscos:** movimento com tranco vira som com tranco (suavize em 20 a 40 ms); som exato demais fica fraco, e às vezes adiantar 1 ou 2 quadros agrada mais (testar de ouvido). **Como provar:** mesmo clipe com som guiado e som colado, às cegas.

#### Fluxo 7.1: o som acompanha um movimento
- `Caso de uso:` algo se move na imagem e o som deve seguir.
- `Itens:` F066, F067, F068, F079, F080
- `P1. O movimento foi feito aqui (animação, 3D)? → sim: P2 / não: P4`
- `P2. O objeto cruza a tela ou se afasta? → sim: OPÇÃO A / não: P3`
- `P3. Há contato (range, arrasta, gira)? → sim: OPÇÃO B / não: OPÇÃO C`
- `P4. Quer indicar o caminho à mão? → sim: OPÇÃO D / não: OPÇÃO E`
- `OPÇÃO A: atraso, ar e lado pela distância | numpy | nossa | M | roda | um caminho por objeto`
- `OPÇÃO B: atrito pela velocidade | curva real | nossa | M | roda | calibrar por objeto`
- `OPÇÃO C (recomendada): sopro pela velocidade | curva real | nossa | M | roda | só ar`
- `OPÇÃO D: riscar a curva | pontos; tela depois | nossa | M | roda | tela é trabalho à parte`
- `OPÇÃO E: marcar início, pico e fim | três tempos | nossa | P | roda | menos preciso`

#### Fluxo 7.2: fazer o som com a boca
- `Caso de uso:` a pessoa grava «tch, tch» no ritmo da cena.
- `Itens:` F070
- `P1. Os sons são batidas separadas? → sim: OPÇÃO A / não: P2`
- `P2. Há um banco nosso com o som desejado? → sim: OPÇÃO B / não: P3`
- `P3. O alvo é criatura ou voz estranha? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A (recomendada): voz dispara a receita | numpy | nossa | M | roda | perde detalhe da boca`
- `OPÇÃO B: mosaico de pedaços | matriz (NMF) | nossa ou Apache | G | roda | pede banco`
- `OPÇÃO C: deformar a própria voz | grãos e formante | nossa | M | roda | ainda soa boca`
- `OPÇÃO D: voz guia ruído contínuo | volume e brilho | nossa | P | roda | textura simples`

---

### Bloco 8. Banco de timbres, busca e conferência

**Formas de fazer:** (1) **entrar na `library/` que já existe** ← recomendada: receita vira mais um tipo de peça, com ficha, dono e licença; (2) pasta só de presets, simples, mas cria um segundo acervo; (3) mapa por semelhança, bonito e raro no dia a dia.

- **Nomes para gente:** «piano íntimo», «sino de preço», clima, uso e duração. A pessoa procura pelo efeito que quer, não por «serra com filtro».
- **Filtro por duração e andamento:** a ficha dos sons já guarda `dura`, `ataque`, `volume_db` e `soa`; falta usá-los na busca.
- **Ouvir no andamento (F085):** gerar 8 segundos com a trilha por baixo e guardar pelo hash da receita. Troca instantânea só com tela nova.
- **Ver o som (F038):** imagem parada de onda e espectro. O FFmpeg já desenha (`showwavespic`, `showspectrumpic`). Ao vivo é tela à parte.

**Risco:** encher o banco de testes. Vale a regra da casa: só entra som usado e aprovado.

#### Fluxo 8: achar ou entender um som
- `Caso de uso:` quero escolher um som pronto ou entender um que falhou.
- `Itens:` F038, F083, F084, F085
- `P1. O som tem um defeito a descobrir? → sim: OPÇÃO A / não: P2`
- `P2. Sei descrever o que quero? → sim: P3 / não: OPÇÃO B`
- `P3. Precisa combinar com a trilha? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A: imagem de onda e espectro | FFmpeg | GPL, à parte | P | roda | parada`
- `OPÇÃO B: categorias com nome e escuta | acervo | nossa | P | roda | depende de boas fichas`
- `OPÇÃO C: prévia com a trilha por baixo | WAV guardado | nossa | P | roda | espera gerar`
- `OPÇÃO D (recomendada): busca com filtros | library | nossa | P | roda | só acha o que tem ficha`

---

### Como julgar qualidade sem ouvido

**Barreiras automáticas (reprovam, nunca aprovam)**

| Medida | Pega | Já existe? |
|---|---|---|
| Estalo, silêncio, pico, pontas | defeito grosseiro | sim: `base.cliques`, `fecha`, `true_peak` |
| Volume do instante mais forte | som que some ou assusta | sim: `base.forca` (melhor que LUFS para som curto) |
| Energia fora dos harmônicos | serrilhado | falta |
| Emenda do laço | salto de volume ou espectro na volta | falta |
| Soma em mono e corte de graves do celular | som que some no telefone | em parte: `pecas.caixinha` |
| Distância entre variações | vinte sons iguais, ou um intruso | base pronta: `impressao` em `test_sons.py`; falta usá-la com mais faixas |
| Aspereza e brilho (MoSQITo, Apache 2.0, parado desde 09/2024) | som que irrita | opcional |

**O limite.** A nota mais usada em pesquisa (FAD) depende do modelo por trás: com o original, a relação com o ouvido ficou **abaixo de 0,1**; com o melhor, pouco acima de 0,5 ([estudo de 2024](https://arxiv.org/abs/2403.17508)). Ela compara conjuntos grandes, não um som. Nenhuma medida diz se o som serve à cena.

**A escolha é do ouvido:** 3 a 5 opções no mesmo volume, sem nome, **sobre a imagem**, no fone e no celular. Guardar as palavras do usuário e a semente escolhida.

---

## 3. Tabela de cobertura

Esforço: P até 1 dia, M alguns dias, G semanas, X não recomendo. Conta a partir da receita pronta (bloco 1, M a G no total).

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| F001 | Subtrativa | Tabela limitada em banda + filtro por harmônico | Filtro recursivo com numba | 1 | M | Base em `musicgen.wavetable` |
| F002 | FM | 2 a 4 operadores por fase, em taxa 4x; 8x nas notas agudas | Faust | 1 | M | Sino com 2 operadores já resolve |
| F003 | Wavetable | Quadros interpolados, versão por faixa de altura | Aditiva com curvas | 1 | M | Nossas tabelas |
| F004 | Criar tabela | Cortar ciclos de gravação e refazer por FFT | Desenhar pontos | 1 | M | Palavra: usar a voz da casa |
| F005 | Torcer a onda | Mudar a fase antes da tabela, em 4x | polyBLEP no reinício | 1 | M | Largura do pulso já existe |
| F006 | Granular | Grãos com janela, sorteio com semente | Csound | 3 | M | numpy basta |
| F007 | Aditiva | Lista de parciais com queda própria | Tabela | 1 | P | `_harmonicos` já soma |
| F008 | Espectral | FFT curta: congelar, esticar, subir | rubberband para tempo | 3 | M | Ataque borra |
| F009 | Modelagem física | Abrir os ajustes de `corda`, arco e sopro | Faust (guias de onda) | 2 | M | Instrumentos prontos |
| F010 | Bater e ressoar | Pulso × modos por material | Resposta de objeto gravado | 2 | M | `modal` + tabela de materiais |
| F011 | Ruído com cor | FFT com inclinação: branco, rosa, marrom | `anoisesrc` do FFmpeg | 1 | P | `base.ruido` |
| F012 | Tom, varredura, DTMF | Seno com fase somada; pares DTMF | FFmpeg `sine` | 1 | P | Bipe de palavrão: frente B usa |
| F013 | Camadas | Lista `camadas` com volume e afinação | Somar na pista | 1 | P | |
| F014 | Dividir teclado | Faixa de teclas por camada | Dois instrumentos | 1 | P | Uso raro |
| F015 | Anel | Multiplicar duas fontes, em 4x; 8x no agudo | FM | 1 | P | |
| F016 | Imitar timbre | Vizinho mais próximo, depois CMA-ES | Rede neural | 5 | M | Acerto varia; prometer ponto de partida |
| F017 | Modular | Blocos em JSON com ligações conferidas | Faust | 1 | M | Tela de fios: X |
| F018 | Calor analógico | Ruído lento em altura e filtro por nota | Unison leve | 1 | P | `instrumentos._lento` |
| F019 | Bumbo | Queda de altura + corpo + clique | Gravação | 1 | P | `Drums` em dados |
| F020 | Caixa, chimbal, palma | Tom + ruído com quedas próprias | Gravação | 1 | P | Existe nos dois módulos |
| F021 | Kit por peça | JSON: volume, lado, efeito por peça | Faixas separadas | 1 | P | |
| F022 | Tratar a bateria | Compressão, ataque, tanh, reforço grave | `acompressor` do FFmpeg | 1 | M | Compressor é da frente C |
| F023 | ADSR | Generalizar `musicgen.adsr` | Curva por pontos | 1 | P | |
| F024 | Curva livre | Pontos com `curvas.py` do estúdio | `base.curva` | 1 | P | Mesma sintaxe da animação |
| F025 | LFO | Fontes periódicas em taxa de controle | — | 1 | P | Travar no andamento |
| F026 | Auto-pan | LFO no lado, força constante | Filtro `apulsator` | 1 | P | Celular é mono: some |
| F027 | Degraus | Lista por tempo, com 5 ms de passagem | Curva | 1 | P | |
| F028 | Acaso | Degrau sorteado ou ruído suave, com semente | — | 1 | P | |
| F029 | Matriz | Lista origem, destino, quantidade | — | 1 | M | Destino por caminho conferido |
| F030 | Macros | Um valor move vários destinos | — | 1 | P | Nomes de gente |
| F031 | Estados | Conjuntos de valores de macro | Receitas filhas | 1 | P | |
| F032 | Passar de um a outro | Interpolar receitas; contorno espectral em gravação | Troca de volume | 3 | G | Só receitas: P |
| F033 | Seguir volume | Envelope do outro som como origem | `sidechaincompress` | 1 | P | Outro som precisa vir antes |
| F034 | Filtro que anda | `varre` em janelas, ligado à matriz | Recursivo com numba | 1 | P | Abafar música: mesma conta |
| F035 | Filtros de caráter | Formante, pente e notch na resposta | Recursivo | 1 | M | Vogais por tabela |
| F036 | Unison | N cópias com fase sorteada e lado | Coro | 1 | P | Conferir em mono |
| F037 | Mono ou poli | Regra de corte na agenda de notas | — | 1 | P | 5 ms de saída |
| F038 | Ver o som | `showwavespic` e `showspectrumpic` | Tela com canvas | 8 | P | Ao vivo: G |
| F039 | Sampler | Fonte «gravação» com janela de seno | sfizz | 4 | M | Usuário decide |
| F040 | Zonas | Tabela tecla, nota original, arquivo | SFZ | 4 | P | ±3 semitons |
| F041 | SFZ, SF2, DLS | Leitor de SFZ simples; FluidSynth para SF2 | sfizz, SpessaSynth (DLS) | 4 | M | À parte, por processo |
| F042 | Orquestra livre | VCSL ou VSCO 2 CE (CC0) | Gravar; Iowa MIS | 4 | P | Só com autorização de baixar. Sonatina não |
| F043 | Montar sozinho | Nome do arquivo; senão YIN | pYIN (librosa, ISC) | 4 | M | Pessoa confirma a nota |
| F044 | Camadas de força | Faixa de força por zona | Filtro pela força | 4 | P | |
| F045 | Passagem suave | Cruzar vizinhas com força constante | Só filtro | 4 | P | Alinhar fase ou soa coro |
| F046 | Alternar gravações | Ordem ou sorteio sem repetir a última | Variar receita | 4 | P | Pista já alterna |
| F047 | Legato | Cruzar sem o segundo ataque | Passagem gravada | 4 | M | Calculados já ligam |
| F048 | Som ao soltar | Zona disparada no fim da nota | Ruído calculado | 4 | P | |
| F049 | Um cala o outro | Grupo na receita e na pista | `corta` | 1 | P | 5 a 10 ms de saída |
| F050 | Pedal e ressonância | Pedal: estender. Ressonância: banco de cordas leve | Piano gravado | 2 | G | Realismo: X |
| F051 | Perto e longe | Mesmo som em duas salas (`sala`) | Dois microfones gravados | 4 | P | |
| F052 | Estado e ruídos | Desafino por tecla + ruído de tecla | Gravação | 2 | M | |
| F053 | Laço | Achar volta por semelhança, cruzar 50 a 200 ms | Fase sorteada na cauda | 4 | M | Coro é o caso difícil |
| F054 | Gravar teclado | Roteiro guiado; cortar e montar | — | 4 | G | Precisa do aparelho |
| F055 | Inverter | Virar o array; alinhar o fim no corte | `areverse` | 3 | P | |
| F056 | Paulstretch | Janela longa, fase sorteada com semente | Csound | 3 | P | Código do autor em domínio público |
| F057 | Gerador por categoria | Faixas por categoria + sorteio | Bfxr2 (MIT) | 5 | M | 8 categorias no início |
| F058 | Texto vira efeito | **IA local: melhor opção** (frente H) | Agente escreve a receita | 5 | G | Pesos têm licença própria |
| F059 | Variar | Acaso de 5 a 10% a partir do original | Trocar semente | 5 | P | |
| F060 | Travar | Lista de caminhos fixos | — | 5 | P | |
| F061 | Lote | Sementes + filtro de distância | — | 5 | M | Resolve o passo que não variava |
| F062 | Receita em texto | `clipforge.sound-patch` v1 | Texto curto como jsfxr | 5 | P | O contrato central |
| F063 | Herança | `herda` + diferenças, versão presa | Copiar | 5 | P | |
| F064 | Começo, corpo e fim | Três listas e emenda curta | Pista | 1 | P | 3×4×3 = 36 |
| F065 | Batida entre materiais | Objeto × material × força | Gravações nossas | 2 | M | Raspar: artigo de 2021 |
| F066 | Whoosh | Sopro guiado pela velocidade | Sopro por duração | 7 | M | Física simples agradou mais |
| F067 | Desenhar | Curva em arquivo | Tela com canvas | 7 | M | Tela: decisão do usuário |
| F068 | Guiado por animação | Curva do motor → matriz | Marcas manuais | 7 | M | Vídeo filmado: G |
| F069 | Passos | Calcanhar, ponta, piso em grãos | Gravações alternadas | 6 | M | Realista perde para gravação |
| F070 | Voz vira efeito | Ataques disparam receita | Mosaico; IA | 7 | M | Voz não aparece no resultado |
| F071 | Clima | Gotas, rajadas e estalos sorteados | Gravação em grãos | 6 | M | Trovão nunca passou por real |
| F072 | Fundo longo | Gerar sem laço, em blocos | Laços 11, 13 e 17 s | 6 | M | |
| F073 | Copiar fundo | Espectro das pausas + fase sorteada | Pedaços reembaralhados | 6 | M | Útil para a Edição |
| F074 | Motor | Pulsos por cilindro + ressonador | Gravação por rotação | 6 | G | Ventilador: M. Carro real: X |
| F075 | Sons de tela | Um timbre, uma escala, gestos fixos | Sorteio | 5 | P | |
| F076 | Subida e queda | `riser` solto, fim no quadro pedido | Prato invertido | 5 | P | Já existe na trilha |
| F077 | Chiptune | `chip` como fonte + redução de bits | `acrusher` | 1 | P | |
| F078 | Repetir e arpejar | Repetição dentro da receita | Pista | 5 | P | |
| F079 | Doppler | Atraso variável pela distância | Curva de altura | 7 | M | Pico no quadro escolhido |
| F080 | Ar e distância | Queda por ISO 9613-1 + volume | `espaco.longe` | 7 | P | Exagerar ajuda |
| F081 | Efeito em notas | Partitura curta sem vídeo | Receita com arpejo | 5 | P | `compor.py` pede tempos |
| F082 | Vários num pedido | Agente escreve a lista da pista | **IA local** (frente H) | 5 | P | Cada som fica editável |
| F083 | Banco com nome | Tipo novo na `library/` | Pasta própria | 8 | P | Só aprovados |
| F084 | Busca | Filtro por duração, andamento, uso | Semelhança | 8 | P | Ficha já tem duração |
| F085 | Ouvir no andamento | Prévia de 8 s com a trilha | Tela ao vivo | 8 | P | Guardar por hash |
| F086 | Sortear partida | Sorteio nas faixas da categoria | Do banco | 5 | P | |
| F087 | Conferir instrumento | Arquivo, hash, taxa e buracos no mapa | — | 4 | P | Falha com mensagem clara |

---

## 4. O que este assunto diz sobre ter um módulo de áudio

**Reforça o módulo `audio/`, no desenho em degraus da frente A.** Criar som é a parte com menos casa hoje: metade no anúncio, metade no pixel art, nada para quem está na Edição.

**Compartilhar**
- **A receita (`clipforge.sound-patch`)**: compositor, bateria, efeitos e jogo usam o mesmo formato. É diferente da receita de tratamento que a frente A propõe (`audio-recipe`): uma cria, a outra transforma. Não juntar.
- **O tocador de notas**: a frente E entrega notas; este bloco devolve o som.
- **A base**: abrir, gravar, medir, limitar, sala, semente.
- **O recibo**: hash da receita, versão do motor e do numpy, hash do WAV. Aprovado = WAV guardado.
- **A `library/`**: sem segundo acervo.

**Deixar onde está:** os 71 efeitos e os instrumentos do pixel art. O módulo os chama por processo, como o anúncio já faz, e novas versões nascem em `audio/`. O som dos dados da animação também fica.

**Não precisa de motor em tempo real.** Se o usuário quiser girar botões ouvindo, o caminho é Faust em Wasm, e a tela passa a ser o centro do projeto. Atenção: os nós prontos do navegador dão resultados diferentes entre máquinas; só código próprio ou Wasm mantém prévia igual ao final. Mesmo no Faust, seno e potência em precisão simples vêm do motor de JavaScript, então o Node e o navegador precisam ser conferidos.

**Ordem sugerida:** receita + 6 fontes → bateria e camadas → sorteio, variação e trava → fundo copiado (F073) e fundo sem laço → som pelo movimento → materiais e passos → gravações, se autorizado.

---

## 5. Perguntas em aberto

**Só um teste responde**

| # | Pergunta | Teste curto |
|---|---|---|
| T1 | numpy puro é rápido o bastante? | Acorde de 4 notas × 7 cópias × 10 s com filtro andando. Se passar de 5 s, repetir com numba e somar o tempo da primeira compilação |
| T2 | A receita passa na «impressão» no desktop e no notebook? | 10 receitas nas duas máquinas, com folga de 0,25 dB |
| T3 | 4x de sobreamostragem basta para FM? | Varredura e medida da energia fora dos harmônicos em 2x, 4x e 8x |
| T4 | Faust dá o mesmo arquivo no Node e no Chrome? | Um som, dois hashes, com o Chrome fixado do projeto |
| T5 | O leitor próprio de SFZ é fiel? | Mesmo SFZ e notas no nosso e no sfizz; comparar volume e espectro |
| T6 | Som pelo movimento é melhor que som colado? | Um clipe, duas versões, escuta às cegas |
| T7 | A busca de timbre parecido termina em minutos? | 20 ajustes, som de 1 s, 2.000 tentativas |
| T8 | A distância entre variações concorda com o ouvido? | 24 passos; o usuário marca iguais e estranhos |

**Só o usuário responde**
1. **Gravações de instrumento entram?** Nossas (recomendo), CC0 de terceiros ou nenhuma.
2. Se CC0: autoriza baixar o VCSL ou parte dele?
3. **Quer girar botões ouvindo na hora**, ou escolher entre opções prontas basta? Muda o motor.
4. Os geradores abertos (Bfxr2) servem só de referência, como sugiro, ou podem entrar no projeto?
5. Quais 8 efeitos ele mais sentiu falta? Isso define as primeiras categorias.
6. Topa gravar passos e objetos em casa? É onde a conta perde mais para o real.

**Não confirmado:** conteúdo do pacote estável do sfizz (se traz o `sfizz_render`); termos da Philharmonia; licença dos exemplos de Farnell; semente no SuperCollider; se o Cmajor roda no navegador; texto completo do estudo geral de Reiss de 2023 (só a referência).

---

## 6. Fontes (acesso em 28/12/2026)

**Motores e licenças**
- [Faust, licença](https://github.com/grame-cncm/faust/blob/master-dev/COPYING.txt) (LGPL 2.1) e [perguntas frequentes](https://faustdoc.grame.fr/manual/faq/): código gerado depende só dos arquivos de entrada. [Versões](https://github.com/grame-cncm/faust/releases)
- [faustwasm](https://github.com/grame-cncm/faustwasm): Node, navegador e fora do tempo real; o arquivo `FaustWasmInstantiator.ts` mostra seno e potência vindos do JavaScript. [cyfaust](https://pypi.org/project/cyfaust/)
- [Csound, versões](https://github.com/csound/csound/releases), [seed](https://csound.com/docs/manual/seed.html), [@csound/browser](https://www.npmjs.com/package/@csound/browser)
- [SignalFlow, licença dupla](https://github.com/ideoforms/signalflow/blob/master/LICENSE.md) · [Cmajor, licença](https://github.com/cmajor-lang/cmajor/blob/main/LICENSE.md)
- [DawDreamer](https://pypi.org/project/dawdreamer/) · [Surge XT, compilar para Python](https://github.com/surge-synthesizer/surge#building-and-using-the-python-bindings) · [SuperCollider](https://github.com/supercollider/supercollider/releases) e [modo sem tempo real](https://docs.supercollider.online/Guides/Non-Realtime-Synthesis.html)
- [Pure Data](https://github.com/pure-data/pure-data) · [libpd](https://github.com/libpd/libpd) (licença BSD nos dois) · [Pedalboard](https://pypi.org/project/pedalboard/) (GPL 3)
- [numba](https://pypi.org/project/numba/), [llvmlite](https://pypi.org/project/llvmlite/), [precisão e fastmath](https://numba.readthedocs.io/en/stable/user/performance-tips.html)
- [numpy: mudança na sequência sorteada](https://numpy.org/doc/stable/reference/random/compatibility.html) e [escolha por processador](https://numpy.org/doc/stable/reference/simd/build-options.html)
- [FSF, perguntas sobre a GPL](https://www.gnu.org/licenses/gpl-faq.html) (aberta no navegador): programas separados e licença do que sai
- [WebAssembly, perfil determinístico](https://webassembly.github.io/spec/core/appendix/profiles.html) · [diferenças de áudio entre navegadores](https://fingerprint.com/blog/audio-fingerprinting/) (terceiro, lido só no trecho da busca)

**Gravações**
- [VCSL](https://github.com/sgossner/VCSL) e [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE): CC0, fim em 2019
- [Sonatina, licença](https://github.com/peastman/sso#license) e [texto legal da Sampling Plus](https://creativecommons.org/licenses/sampling+/1.0/legalcode): cláusula de publicidade
- [Iowa MIS](https://theremin.music.uiowa.edu/MIS.html) · [Salamander](https://github.com/sfzinstruments/SalamanderGrandPiano)
- [sfizz](https://github.com/sfztools/sfizz), [versões](https://github.com/sfztools/sfizz/releases), [recursos prontos](https://sfztools.github.io/sfizz/development/status/opcodes/); `clients/sfizz_render.cpp` na 1.2.3 e na versão em desenvolvimento
- [FluidSynth](https://github.com/FluidSynth/fluidsynth), [ajustes](https://www.fluidsynth.org/api/fluidsettings.xml) · [TinySoundFont](https://github.com/schellingb/TinySoundFont) · [spessasynth_core](https://github.com/spessasus/spessasynth_core)

**Geradores de efeito**
- [Bfxr2](https://github.com/increpare/bfxr2), [biblioteca](https://github.com/increpare/bfxr2/blob/master/lib/README.md), [gerador de batidas](https://github.com/increpare/bfxr2/blob/master/js/synths/Clonkr.js), [teste de imitação que falhou](https://github.com/increpare/bfxr2/blob/master/docs/superpowers/plans/2026-07-25-test-time-refine-results.md)
- [jsfxr](https://github.com/chr15m/jsfxr) · [ZzFX](https://github.com/KilledByAPixel/ZzFX) · [engine-sim](https://github.com/ange-yaghi/engine-sim) · [Sound Design Toolkit](https://github.com/SkAT-VG/SDT)
- [Farnell, exemplos do livro](https://mitp-content-server.mit.edu/books/content/sectbyfn/books_pres_0/8375/designing_sound.zip/index.html) (só o índice)
- [Let it Bee, código](https://github.com/ctralie/LetItBee) (Apache 2.0) e [artigo](https://www.audiolabs-erlangen.com/resources/MIR/2015-ISMIR-LetItBee) · [Concatenator, licença não comercial](https://github.com/ctralie/TheConcatenator)
- [Paulstretch em Python](https://github.com/paulnasca/paulstretch_python/blob/master/paulstretch_stereo.py) (cabeçalho) · [RX, os dois modos de copiar o fundo](https://www.izotope.com/en/learn/how-to-match-ambience-for-film-and-tv-with-rx.html)
- [pyfar, absorção do ar](https://pyfar.readthedocs.io/en/stable/modules/pyfar.constants.html) · [MoSQITo](https://github.com/Eomys/MoSQITo)

**Artigos.** Abri o texto ou o resumo: van den Doel 2001, Agarwal 2021, Cook 2002, ProVE 2023, Moffat e Reiss 2018, Fineberg 2022, FAD 2024, Instrumental 2026, motor por pulsos 2026 e [sons gravados e sintéticos em cena, 2026](https://arxiv.org/abs/2605.31082). Li só o trecho da busca: Välimäki 2007, Smith, Turchet 2016, Selfridge 2017, Liu 2019 e a comparação de trovões de 2021.
