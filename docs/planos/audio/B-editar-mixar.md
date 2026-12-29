# B. Editar e mixar áudio (seção 17) e o motor de áudio

Pesquisa de 28/12/2026. Só leitura: nada foi instalado, renderizado nem ouvido. **[C]** = conta feita por mim. **[I]** = inferência minha a partir das fontes. **[NC]** = não confirmado. Os números entre colchetes, como [3], apontam para as fontes da parte 6.

## 1. Resposta em 10 linhas

1. **Motor:** um documento de mixagem só, com dois jeitos de tocar. O FFmpeg faz a prévia oficial e o vídeo final. O navegador (Web Audio) só deixa **ouvir na hora** enquanto a pessoa mexe.
2. **Dá para mexer no volume e ouvir sem renderizar tudo.** O FFmpeg entrega cada faixa já tratada; o navegador aplica ganho, balanço, mudo e solo. É exato enquanto depois do volume só houver contas lineares.
3. **Não prometer «igual» quando há compressor ou limitador depois do volume.** Aí a escuta na hora é rascunho, e a prévia renderizada é a verdade.
4. **Automação:** gerar a curva no Core, um número por amostra, e multiplicar no FFmpeg. A música sob a fala já faz isso (`music.f32` com `amultiply`). Vale para volume, balanço, envio e passagem.
5. **Construir primeiro:** curva de ganho comum, passagem entre sons com J/L, e canais/polaridade. São pequenos e resolvem oito itens.
6. **Depois:** barramentos com envio e retorno. Em seguida, sincronizar pelo som na Edição, reaproveitando o `sync.py` do anúncio.
7. **Tempo e tom:** o `rubberband` do FFmpeg usa o motor antigo (R2) e pode perder o começo do som. Para voz, usar o programa oficial (R3) ou o Signalsmith Stretch (MIT).
8. **Narração criada por IA:** gerar de novo em outra velocidade antes de esticar o som pronto.
9. **Gravar narração:** AudioWorklet em PCM, com calibração do atraso. O MediaRecorder não garante o instante em que começa.
10. **Não vale agora:** trocar tudo por pedalboard, DawDreamer ou motor .NET; reescrever os efeitos em Wasm antes de alguém pedir efeito ao vivo.

## 2. Motor de áudio: a pergunta central

### 2.1 Comparação

| Motor | A favor | Contra | Licença e manutenção | Papel aqui |
|---|---|---|---|---|
| **FFmpeg, só grafo** | Já é o motor; lê tudo; filtros prontos; render por arquivo | Nada ao vivo; automação de filtro anda em degraus; `rubberband` limitado | Build GPL, usado como programa à parte | **Motor final** |
| **Python: numpy, scipy, soxr** | Controle por amostra; `soxr` aceita taxas com casas decimais [12]; já existe no ambiente da narração | Laço por amostra é lento sem numba; mais uma passagem | soxr 1.2.0, LGPL-2.1+; scipy, BSD | **Oficina:** sincronia, deriva, análise |
| **pedalboard** 0.9.26 (07/10/2026) | Efeitos prontos, VST3, Rubber Band R3 | Página não mostra automação de parâmetro no tempo | **GPLv3**; embute JUCE, VST3 e Rubber Band [5] | Alternativa isolada, por processo |
| **DawDreamer** 0.9.0 (12/08/2026) | Grafo, Faust e automação por amostra | Pesado para o que falta | **GPLv3** [6] | Não agora |
| **Faust** 2.98.5 | Um código vira C++, Wasm e outros | Outra linguagem para manter | Compilador LGPL-2.1; código gerado segue a licença dos arquivos de entrada [7] | Opção se houver DSP próprio |
| **Web Audio** | Ouvir na hora; curva por amostra; sem instalar | Compressor próprio, diferente do FFmpeg; resultado pode mudar entre navegadores | Parte do navegador | **Escuta ao vivo** |
| **NAudio** 3.5.0-preview.1 (26/12/2026) | MIT, ativo; mistura, grava e toca pelo Windows | Toca na máquina, não na tela do navegador; poucos efeitos | MIT [8] | Reserva: gravar por WASAPI/ASIO |
| **SoundFlow** 1.4.2 (22/10/2026) | Linha do tempo, efeitos, mixer | **Mantenedor em pausa de jan/2026 a fev/2027** [9] | MIT | Não |
| **CSCore** | Parecido com o NAudio | Último pacote de 22/10/2017 | Licença própria no repositório; conferir [NC] | Não |
| **DSP próprio em Wasm** | O mesmo binário no navegador e no Node | Escrever e provar cada efeito | A nossa | **Terceiro degrau**, se pedirem efeito ao vivo |
| **Elementary Audio** | Mesmo grafo no navegador e no Node | Último envio ao repositório em 19/01/2026; pacote web de 21/12/2024 | MIT [10] | Referência de desenho |

**GPL na prática.** A FSF trata programas que conversam por linha de comando e canais (pipes) como separados, em geral, e bibliotecas no mesmo processo como um programa só. O arquivo de som que sai de um programa GPL não herda a licença [11]. Portanto: chamar `ffmpeg.exe` ou `rubberband.exe` por processo é o caminho seguro; `import pedalboard` dentro do nosso código muda a situação **se o ClipForge for distribuído**. Isto não é parecer jurídico.

### 2.2 A prévia ao vivo bate com o render final?

| Operação | Bate? | Por quê |
|---|---|---|
| Ganho, mudo, solo, polaridade, soma | Sim, salvo arredondamento [I] | É multiplicar e somar nos dois lados |
| Automação de ganho e balanço | Sim, com a **mesma curva** | Parâmetro *a-rate* é lido a cada amostra [1]; um nó de áudio pode dirigir um parâmetro [2] |
| Passagem entre sons | Sim, se a curva for a nossa | Não usar as curvas prontas de cada lado |
| Eco por resposta gravada (convolução) | Quase [I] | No navegador, desligar `normalize`, que vem ligado [1]; no FFmpeg, conferir o ganho do `afir` |
| Compressor e limitador | **Não** | O nó do navegador tem algoritmo próprio; não é o `acompressor` |
| Redução de ruído, de-esser, esticar tempo | **Não ao vivo** | Vêm prontos na faixa renderizada |

Resultado de Web Audio não é garantia de bytes iguais: há relatos de diferença por navegador, processador e biblioteca matemática, principalmente com o compressor [3, terceiro]. Já o WebAssembly limita o que pode variar: em números, sobram os bits de NaN e as instruções «relaxed SIMD» [4]. **Um mesmo `.wasm`, sem relaxed SIMD, é o caminho para prévia e final idênticos com efeito ao vivo** [I].

### 2.3 Como outros editores resolvem

- **Clipchamp:** o mesmo tipo de grafo Web Audio toca ao vivo e exporta fora do tempo real. O ponto fraco era memória: a exportação alocava o som inteiro. O texto dos autores cita projeto de 2 horas [13]. A saída em pedaços consta como disponível no Chrome e no Edge desde a versão 158, e não no Firefox nem no Safari [14].
- **OpenCut (versão clássica, MIT):** dois caminhos. A prévia agenda pedaços e usa nós de ganho. A exportação soma as amostras num laço próprio [15]. É o risco a evitar: duas contas para a mesma coisa.
- **Remotion:** no componente de áudio antigo, a mudança de tom só existe no render do servidor, não na prévia [16]. Mostra que a diferença precisa ser dita na tela.
- **Kdenlive:** a tela é a frente do MLT, e o render chama o `melt`, do mesmo projeto [17]. Mesmo assim, há relato de 2016 de efeito ouvido na tela e ausente no vídeo [18]. **Motor igual não dispensa teste.**
- **Audacity 4:** efeito em tempo real não altera o som gravado e entra na exportação. Dos efeitos que vêm com ele, só compressor, limitador e reverberação funcionam assim; os outros reescrevem o áudio [19]. Mesmo um editor de som escolhe poucos efeitos ao vivo.

### 2.4 Mexer num volume e ouvir sem renderizar

1. O FFmpeg grava uma faixa (stem) por fonte, **depois do tratamento e antes do volume**, em WAV de 48 kHz, com hash da receita.
2. O navegador abre um `AudioContext` em 48 kHz. Assim não há conversão ao decodificar, porque ela só ocorre quando as taxas diferem [1].
3. Todas as faixas começam no mesmo instante do relógio de áudio. O vídeo segue esse relógio, não o contrário.
4. Ao mexer, muda só o ganho. Nada volta ao servidor.
5. Ao soltar, salva o documento. O FFmpeg refaz a prévia oficial na fila.

**Regra de validade.** A faixa pronta serve enquanto tudo depois dela for linear. Compressor no grupo depois do volume quebra a regra: mexer no volume muda quanto ele comprime. Nesse caso a tela mostra «aproximado até renderizar».

**Memória [C].** Estéreo de 48 kHz em ponto flutuante ocupa 384 kB por segundo, ou 23 MB por minuto. Seis faixas de 1 minuto: 138 MB, cabe. Seis faixas de 10 minutos: 1,4 GB, não cabe. Para vídeo longo, tocar em pedaços de 10 s, dois por faixa: cerca de 46 MB.

**Latência.** Para mexer em volume, o bloco padrão é de 128 amostras [1], 2,7 ms a 48 kHz **[C]**, mais a saída do Windows. Não atrapalha. Latência só vira problema ao gravar (bloco 7).

### 2.5 O documento de mixagem

| Formato | O que ensina | O que falta |
|---|---|---|
| **DAWproject 1.0** (MIT) | Canal com volume, balanço, mudo, destino e papel (`regular`, `submix`, `effect`, `master`, `vca`); envio com nível, balanço e `pre`/`post`; automação como pontos ligados a um alvo; interpolação `hold` ou `linear` [20] | Suavização por curva; som por palavra |
| **OpenTimelineIO** 0.18.1 (Apache-2.0) | Boa troca de cortes: trilha, clipe, transição e efeito [21] | No esquema lido, não há canal, envio nem automação |
| **Reaper (RPP)** | Envio diz o ponto de saída: depois do volume, antes dos efeitos ou entre os dois; tem volume, balanço, mudo e polaridade [22] | Formato do produto; documentação lida é da comunidade |
| **Audacity e Audition** | — | `.aup3`/`.aup4` são SQLite com código público; `.sesx` é XML sem esquema publicado. Continua sem importar |

**Recomendação:** guardar no `clipforge.sequence-document` uma versão pequena das ideias do DAWproject, em português da casa. Não adotar o arquivo XML. Exportar para DAWproject só se o usuário pedir para abrir o projeto em outro programa.

```json
{
  "mix": {
    "buses": [
      { "id": "falas",  "to": "saida", "gainDb": 0,  "chain": [{ "type": "compress", "amount": 40 }] },
      { "id": "musica", "to": "saida", "gainDb": -6 },
      { "id": "sala",   "role": "return", "to": "saida", "gainDb": -12, "chain": [{ "type": "room", "preset": "pequena" }] },
      { "id": "saida",  "role": "master" }
    ],
    "routes": [
      { "track": "audio", "to": "falas", "sends": [{ "to": "sala", "db": -18, "point": "post" }] }
    ],
    "automation": [
      { "target": "bus:musica.gainDb", "points": [{ "at": 0, "value": 0, "curve": "linear" }, { "at": 48000, "value": -9 }] }
    ]
  }
}
```

Regras: `at` em amostras de 48 kHz; o grafo não pode ter ciclo; sem `mix`, o som é idêntico ao de hoje; alvo desconhecido é recusado.

**Do documento para o FFmpeg.** Ordenar os barramentos da fonte à saída. Cada envio vira `asplit`, ganho e entrada no retorno. Cada barramento vira `amix` com `normalize=0`, cadeia e ganho. **Compensar atraso é obrigatório:** o `afftdn` atrasa 1.200 amostras aqui. Se um caminho paralelo não for atrasado igual, a soma muda o timbre.

### 2.6 Automação no FFmpeg: limites reais

| Caminho | Resolução | Limite | Uso |
|---|---|---|---|
| Curva em arquivo + `amultiply` | Cada amostra | Só ganho | **Padrão para tudo o que é volume** |
| `aeval` | Cada amostra | Conta interpretada, em 64 bits; expressão com até 100 níveis [23] | Manter nos documentos atuais |
| `volume` com `eval=frame` | Um valor por bloco [23] | Degraus | Evitar |
| `asendcmd` | Um comando por bloco [23] | Só opções que aceitam comando; valor calculado sai com 6 algarismos | Filtros, com bloco fixo |
| Dois sons prontos e mistura entre eles | Cada amostra | Os dois precisam do mesmo atraso | Ligar e desligar efeito sem salto |

Conferido no FFmpeg 9.0 da máquina, na ajuda de cada filtro:
- **Aceitam comando:** `equalizer`, `highpass`, `lowpass`, `acompressor`, `sidechaincompress`, `alimiter`, `agate`, `stereotools`, `adynamicequalizer`, `afir` (seco e molhado), `atempo`, `rubberband`, `adelay`, `amix` (pesos).
- **Não aceitam:** `aecho`, `deesser`, `pan`, `aphaser`, `chorus`.

Para um filtro automatizado: `asetnsamples=64` antes do `asendcmd` dá um degrau a cada 1,33 ms **[C]**. O filtro precisa de nome próprio (`equalizer@voz`). A janela da prévia precisa começar na mesma grade de blocos do vídeo, ou os degraus caem em lugares diferentes. **Logo, o FFmpeg não automatiza qualquer parâmetro.** O que ele não cobre vai para a mistura entre dois sons ou para DSP próprio.

### 2.7 Degraus do motor

1. **Agora:** FFmpeg com curvas por amostra e barramentos. Prévia por arquivo, como hoje.
2. **Se o usuário quiser ouvir na hora:** faixas prontas mais Web Audio, só com contas lineares.
3. **Se ele quiser equalizador e compressor ao vivo:** esses efeitos em Wasm, no navegador e no Node do render.

#### Fluxo

`Caso de uso:` a pessoa mexe no volume das faixas e quer ouvir o resultado.
`Itens:` B001

- `P1. Quer ouvir enquanto mexe? → sim: P2 / não: OPÇÃO A`
- `P2. Só mexe em volume, balanço, mudo ou solo? → sim: P3 / não: OPÇÃO C`
- `P3. Há compressor depois desse volume? → sim: OPÇÃO D / não: OPÇÃO B`

- `OPÇÃO A: Renderizar a prévia | FFmpeg, como hoje | GPL à parte | P | sim | espera a cada ajuste`
- `OPÇÃO B (recomendada): Faixas prontas ao vivo | Web Audio | navegador | M | sim | render confirma no fim`
- `OPÇÃO C: Efeitos ao vivo | DSP próprio em Wasm | nossa | G | sim | reescrever cada efeito`
- `OPÇÃO D: Ao vivo aproximado | Web Audio + aviso | navegador | M | sim | difere até renderizar`

## 3. Blocos de construção

### Bloco 1. Mesa com grupos, submix e envio

**O que é.** Juntar faixas em grupos, tratar o grupo inteiro e mandar parte de vários sons para um só efeito.

**Formas de fazer**

| Forma | Prós | Contras |
|---|---|---|
| **A. Grafo do FFmpeg a partir do documento** ← recomendada | Mesmo motor; uma passagem; fácil de testar pelo texto do comando | Grafo grande; atrasos a compensar |
| B. Um WAV por grupo, em etapas | Reaproveita o que não mudou; serve à escuta ao vivo | Mais disco e mais passos |
| C. numpy soma tudo | Controle total | Repete filtros que o FFmpeg já tem |

**Por quê.** A Edição já soma ramos com `amix` sem normalizar. Barramento é mais um nível da mesma soma. A forma B entra depois, como cache, quando houver escuta ao vivo.

**Base aqui.** `SequenceRenderSound.cs` (`SoundSum`), `TrackMix` (ganho, balanço, mudo, voz) e a música como ramo separado.

**Riscos.** Mudar o som de documentos antigos: sem barramento, o comando precisa sair igual ao dos testes gravados. Ciclo entre barramentos. Envio antes ou depois do volume precisa ser escolha explícita.

**Como provar.** Grupo com ganho 0 e sem cadeia, subtraído da soma direta, deve dar silêncio (abaixo de −120 dBFS). Pulso em cada faixa deve chegar na mesma amostra. Um retorno com três envios deve ser igual a três efeitos separados, porque a sala é linear.

#### Fluxo

`Caso de uso:` há vários sons e a pessoa quer controlar conjuntos.
`Itens:` B018, B019, B020

- `P1. Vários sons devem dividir o mesmo efeito? → sim: P2 / não: P3`
- `P2. O efeito é eco, sala ou outro de ambiente? → sim: OPÇÃO A / não: OPÇÃO B`
- `P3. O conjunto muda junto, como um só som? → sim: OPÇÃO B / não: OPÇÃO C`

- `OPÇÃO A (recomendada p/ ambiente): Envio e retorno | asplit + amix | GPL à parte | M | sim | exige acertar atraso`
- `OPÇÃO B (recomendada p/ conjunto): Grupo com cadeia | amix + filtros | GPL à parte | M | sim | efeito vale p/ todos`
- `OPÇÃO C: Ajuste por faixa | mix-track atual | já existe | P | sim | sem controle em conjunto`

### Bloco 2. Automação por curva

**O que é.** Pontos no tempo que mudam um valor. Um ponto guarda posição, valor e forma até o próximo.

**Formas de fazer**

| Forma | Serve para | Limite |
|---|---|---|
| **A. Curva por amostra em arquivo** ← recomendada | Volume, balanço, envio, passagem | Um arquivo por curva; mono em `f32` ocupa 11,5 MB por minuto **[C]** |
| B. `asendcmd` com bloco de 64 | Equalizador, compressor, filtro de corte | Degrau de 1,33 ms; só filtros da lista |
| C. Mistura entre som com e sem efeito | Ligar efeito aos poucos | Dois renders alinhados |

**Registrar ao vivo** (mexer no controle e gravar o gesto) depende da escuta na hora. Guardar os pontos do gesto e simplificá-los antes de salvar. Os pontos, não o gesto bruto, são o documento.

**Base aqui.** `SequenceMusic.Gain` já calcula um fator por amostra em blocos de 10 s. As chaves de `finish-audio` já têm cinco curvas e até 12 pontos.

**Riscos.** Interpolar em dB ou em ganho dá resultados diferentes: fixar dB para volume. Curva salva em quadros e som em amostras: converter uma vez só, no Core.

**Como provar.** Janela da prévia igual ao mesmo pedaço do vídeo inteiro. Tom contínuo com curva não pode criar estalo. Curva constante deve dar o mesmo som que o ganho fixo.

#### Fluxo

`Caso de uso:` um ajuste precisa mudar ao longo da cena.
`Itens:` B005

- `P1. O que muda é volume, balanço ou envio? → sim: P2 / não: P3`
- `P2. A mudança deve seguir a fala sozinha? → sim: OPÇÃO B / não: OPÇÃO A`
- `P3. Basta ligar e desligar o efeito aos poucos? → sim: OPÇÃO D / não: OPÇÃO C`

- `OPÇÃO A (recomendada): Curva desenhada | f32 + amultiply | GPL à parte | P | sim | só ganho`
- `OPÇÃO B: Redução pelas palavras | regra atual da música | já existe | P | sim | exige transcrição`
- `OPÇÃO C: Filtro em passos curtos | asendcmd, 64 amostras | GPL à parte | M | sim | só alguns filtros`
- `OPÇÃO D: Mistura com e sem efeito | dois sons + curva | GPL à parte | M | sim | dois renders alinhados`

### Bloco 3. Canais e polaridade

**O que é.** Escolher qual microfone vai para qual lado, separar, juntar em mono e inverter o sinal.

**Formas de fazer**

| Forma | Prós | Contras |
|---|---|---|
| **A. Matriz única com `pan`** ← recomendada | Resolve os quatro itens com uma tabela de coeficientes | Não automatiza |
| B. `channelsplit`, `channelmap`, `join` | Nomes claros | Vários filtros para o mesmo fim |
| C. `stereotools` | Aceita comando | Só estéreo; muitos botões |

Receitas: mono seguro `pan=mono|c0=0.5*c0+0.5*c1`; só o microfone esquerdo `pan=stereo|c0=c0|c1=c0`; inverter `pan=mono|c0=-1*c0`; separar com duas saídas, `c0` e `c1`.

**Base aqui.** A música já copia um canal para os dois lados com `pan`. O programa registra em comentário que a conversão comum tira 3 dB. A Edição converte tudo para estéreo cedo: **o mapa precisa entrar antes disso**.

**Riscos.** Mono de dois microfones distantes pode apagar frequências. Inverter não corrige atraso: se os sons chegam em tempos diferentes, alinhar primeiro.

**Como provar.** Tom diferente em cada canal, conferido na saída. Um som somado ao seu inverso deve dar silêncio. Antes de juntar em mono, medir a correlação com `aphasemeter` ou `axcorrelate`: perto de −1 pede inversão [23].

#### Fluxo

`Caso de uso:` o arquivo tem canais errados, separados ou opostos.
`Itens:` B002, B003, B016, B017

- `P1. Cada lado tem um microfone diferente? → sim: P2 / não: P3`
- `P2. Cada voz precisa de ajuste próprio? → sim: OPÇÃO B / não: OPÇÃO A`
- `P3. O som some ou afina ao juntar os lados? → sim: P4 / não: OPÇÃO C`
- `P4. Os dois lados estão alinhados no tempo? → sim: OPÇÃO D / não: OPÇÃO E`

- `OPÇÃO A (recomendada): Mapa de canais | pan | GPL à parte | P | sim | pessoa confirma quem é quem`
- `OPÇÃO B (recomendada): Separar em duas faixas | pan duas vezes | GPL à parte | P | sim | vazamento continua`
- `OPÇÃO C (recomendada): Juntar em mono | pan, metade de cada | GPL à parte | P | sim | perde o estéreo`
- `OPÇÃO D (recomendada): Inverter um lado | pan com −1 | GPL à parte | P | sim | não corrige atraso`
- `OPÇÃO E: Alinhar antes de juntar | bloco de sincronia | nossa | M | sim | sala pode impedir`

### Bloco 4. Emendas: passagem suave, J e L

**O que é.** O som de um trecho entra antes da imagem (J), continua depois dela (L) ou se cruza com o outro.

**Igual ganho ou igual potência?** Se os dois sons são parecidos e alinhados, usar igual ganho, para o volume não subir. Se são diferentes, usar igual potência, para não haver buraco no meio [24]. Duas partes da mesma sala com fundo parecido, mas não alinhado, contam como sons diferentes **[I]**.

| Forma | Prós | Contras |
|---|---|---|
| **A. Dois ramos com curva própria** ← recomendada | Usa o lugar absoluto do som; aceita J/L; não mexe na duração | Escrever a curva no Core |
| B. `acrossfade` | Pronto, com 23 curvas; igual ganho `tri`, igual potência `qsin` | Encadeia e **encurta** o total; atrapalha a linha do tempo |
| C. Só entrada e saída de 5 ms | Já existe | Evita estalo, não esconde mudança |

**Base aqui.** Pendência 160 já descreve os campos: quanto entra antes, quanto continua, quanto cruza. `adelay` já põe cada som na amostra certa. A pendência 106 (uma amostra pulada em alguns cortes) deve ser decidida junto.

**Riscos.** Faltar material antes ou depois do corte: recusar com mensagem. Repetir uma palavra na sobra: conferir pelas palavras da transcrição. O tratamento da voz precisa ler a sobra também.

**Como provar.** O mesmo tom cruzado consigo em igual ganho mantém o nível. Dois ruídos independentes em igual potência ficam dentro de 0,5 dB. J e L de 0,3 s e 0,6 s caem no quadro certo.

#### Fluxo

`Caso de uso:` dois trechos de som se encontram num corte.
`Itens:` B004

- `P1. O som deve trocar junto com a imagem? → sim: P2 / não: OPÇÃO C`
- `P2. A mudança entre os sons é percebida? → sim: P3 / não: OPÇÃO D`
- `P3. É o mesmo som, alinhado, dos dois lados? → sim: OPÇÃO B / não: OPÇÃO A`

- `OPÇÃO A (recomendada): Cruzar em igual potência | curva no Core | nossa | M | sim | exige sobra gravada`
- `OPÇÃO B: Cruzar em igual ganho | curva no Core | nossa | M | sim | exige sobra gravada`
- `OPÇÃO C (recomendada p/ J e L): Som antes ou depois | dois campos por corte | nossa | M | sim | cuidar da fala`
- `OPÇÃO D: Entrada e saída curtas | afade, já existe | GPL à parte | P | sim | não esconde mudança`

### Bloco 5. Nível: pico e ganho automático

**O que é.** Normalizar pelo pico é medir o maior valor e aplicar um ganho. Ganho automático é acompanhar a voz e corrigir devagar.

| Forma para voz irregular | Prós | Contras |
|---|---|---|
| **A. Ganho por palavras** ← recomendada | Mede só a fala; respeita pausas; gera curva editável | Exige transcrição e código próprio |
| B. `dynaudnorm` | Pronto; olha blocos de 500 ms e suaviza [23] | Pode levantar o fundo nas pausas |
| C. `speechnorm` | Pronto para fala | Trabalha em cada meia onda, muito rápido [23] |
| D. Compressor | Já existe na voz | Muda a dinâmica, não o volume médio de cada frase |

**Como fazer a A.** Medir o volume de cada frase, escolher o alvo da própria gravação, limitar a correção (por exemplo ±6 dB) e suavizar em 200 a 400 ms. O resultado é a mesma curva do bloco 2: a pessoa vê e corrige. Os números são ponto de partida meu, não norma.

**Pico.** Medir com `astats` ou `ebur128` com pico verdadeiro e aplicar `volume`. Dizer na tela que pico igual não é volume igual.

**Base aqui.** Medição por faixa em `SequenceVoiceLevel.cs`, revisão de nível do MP4 e curva da música.

**Como provar.** Na leitura por frase, a diferença entre a mais alta e a mais baixa cai, e o ruído nas pausas não sobe mais de 1 dB. O pico pedido sai com erro menor que 0,1 dB.

#### Fluxo

`Caso de uso:` um som está baixo, alto ou irregular.
`Itens:` B006, B007

- `P1. O volume varia dentro da gravação? → sim: P2 / não: P4`
- `P2. É fala com transcrição? → sim: OPÇÃO B / não: P3`
- `P3. As pausas têm ruído audível? → sim: OPÇÃO E / não: OPÇÃO C`
- `P4. Quer só um teto para o pico? → sim: OPÇÃO A / não: OPÇÃO D`

- `OPÇÃO A (recomendada p/ pico): Normalizar pico | astats + volume | GPL à parte | P | sim | não iguala o que se ouve`
- `OPÇÃO B (recomendada p/ voz): Ganho por frase | medida + curva | nossa | M | sim | exige transcrição`
- `OPÇÃO C: Nivelador pronto | dynaudnorm | GPL à parte | P | sim | menos controle`
- `OPÇÃO D: Ajustar pelo volume ouvido | LUFS, já existe | GPL à parte | P | sim | pico pode limitar`
- `OPÇÃO E: Corrigir à mão | curva desenhada | GPL à parte | P | sim | leva tempo da pessoa`

### Bloco 6. Sincronizar gravações e trocar o som

**O que é.** Achar quanto deslocar uma gravação para casar com outra, corrigir relógios que andam em ritmos diferentes e usar o som melhor.

**Achar o deslocamento**

| Método | Bom para | Limite |
|---|---|---|
| **Envelope em dB, já existe** (`sync.py`) | Microfones e volumes diferentes; pausas e pedaços | Passo de 10 ms, refinado por parábola |
| **GCC-PHAT**, ajuste fino em numpy | Chegar abaixo de 1 ms em volta do ponto achado **[I]** | Pico falso com ruído ou pouco conteúdo |
| audio-offset-finder 0.5.5 (Apache-2.0) | Referência pronta, com nota de confiança | Passo padrão de 16 ms; devolve um deslocamento só [25] |
| audalign 1.3.2 (MIT, 11/11/2026) | Muitos arquivos; impressão digital e correlação | Dependência grande; deriva não citada [26] |
| `axcorrelate` do FFmpeg | Medir semelhança e polaridade já alinhado | Não procura o deslocamento |
| Chromaprint | Dizer se é a mesma gravação | Não é feito para acertar milissegundos **[I]** |
| Aurio e AudioAlign (.NET) | Mesma linguagem da API | **AGPL**: não embutir [27] |
| Panako e Olaf | Impressão digital acústica | **AGPL-3.0** |

**Recomendação:** `sync.py` acha o lugar; GCC-PHAT refina numa janela de ±60 ms (medido em L); o sinal da correlação comum avisa se a polaridade está invertida. Só numpy.

**Relógios diferentes (deriva).** Artigos relatam de −40 a 416 ppm em celulares e outros aparelhos de um conjunto [28], e de −500 a 400 ppm em aparelhos de mão, com mudança de alguns ppm em minutos pela temperatura [29].

| Diferença **[C]** | Em 10 s | Em 10 min | Em 1 h |
|---|---|---|---|
| 10 ppm | 0,1 ms | 6 ms | 36 ms |
| 50 ppm | 0,5 ms | 30 ms | 180 ms |
| 400 ppm | 4 ms | 240 ms | 1,4 s |

- **Vídeo cortado em trechos curtos:** calcular o deslocamento em cada trecho. Não precisa mudar a taxa.
- **Tomada longa sem corte:** medir em várias janelas, ajustar uma reta resistente a erros e converter com `soxr`, que aceita taxa com casas decimais [12].
- **Armadilha:** `asetrate` do FFmpeg só aceita taxa inteira. A 48 kHz, cada passo vale 20,8 ppm; a sobra pode chegar a 10,4 ppm, ou 37 ms por hora **[C]**.
- **Não é deriva:** se os pontos fazem degrau em vez de reta, houve pausa ou perda. Dividir em pedaços, como o `sync.py` já faz.
- **Distância também atrasa:** 3 m de ar são cerca de 9 ms **[C]**.

**Timecode**

| Fonte | Como ler | Limite |
|---|---|---|
| WAV de gravador (BWF) | FFmpeg entrega `time_reference`, em amostras desde a meia-noite [30] | Dividir pela taxa certa |
| iXML | Ler o bloco do WAV; traz quadros por segundo e taxa do carimbo [31] | Não achei leitura no `wavdec.c`; exige leitor próprio pequeno |
| MOV/MP4 | FFmpeg entrega `timecode` da trilha `tmcd` [30] | Aparelho precisa gravar |
| LTC (apito num canal) | Decodificador próprio em numpy ou `libltc` | `libltc` é LGPLv3 [32]; FFmpeg 9.0 não tem filtro para LTC |

Timecode diz o quadro, não a amostra: a 30 quadros por segundo, um quadro dura 33 ms. **Usar timecode para achar o lugar e o som para refinar.** Conferir se o dia virou e se é «drop frame».

**Trocar o som.** Guardar no trecho uma fonte de som diferente da fonte de imagem, com deslocamento e deriva. O som antigo continua no projeto, mudo. A transcrição precisa vir do som escolhido ou ser conferida contra ele: os índices de palavras são a autoridade do tempo.

**Base aqui.** `sync.py` (397 linhas, com teste) e o contrato `clipforge.vertical-ad-sync` v1. `soxr` 1.2.0 já está no ambiente da narração.

**Como provar.** Pegar uma gravação, aplicar deslocamento e deriva conhecidos, ruído e outro equalizador, e recuperar com erro menor que 1 ms e 2 ppm. Depois, um par real de celular e microfone com palma no começo e no fim.

#### Fluxo

`Caso de uso:` a câmera e o microfone gravaram a mesma cena.
`Itens:` B008, B009, B010, B012

- `P1. Os arquivos trazem timecode confiável? → sim: OPÇÃO B / não: P2`
- `P2. Os dois gravaram o mesmo som ambiente? → sim: P3 / não: OPÇÃO D`
- `P3. A tomada usada é longa e sem corte? → sim: P4 / não: OPÇÃO A`
- `P4. A diferença cresce em linha reta? → sim: OPÇÃO C / não: OPÇÃO A`

- `OPÇÃO A (recomendada): Alinhar cada trecho | sync.py + GCC-PHAT | nossa | M | sim | exige som em comum`
- `OPÇÃO B: Timecode e ajuste pelo som | BWF, tmcd ou LTC | nossa | M | sim | exige aparelho que grave`
- `OPÇÃO C: Alinhar e corrigir o relógio | reta + soxr | LGPL-2.1+ | M | sim | gera um WAV novo`
- `OPÇÃO D: Marcar à mão | palma ou ponto na tela | nossa | P | sim | depende do olho da pessoa`

`Troca do som (B012):` depois de qualquer opção, a voz passa a vir da gravação melhor, e a imagem não muda.

### Bloco 7. Gravar narração na linha do tempo

**O que é.** Tocar a montagem, gravar o microfone e pôr a tomada no ponto certo.

| Forma | Prós | Contras |
|---|---|---|
| **A. AudioWorklet em PCM** ← recomendada | Controle do instante de cada bloco [33]; WAV sem perda | Mais código; enviar blocos ao servidor |
| B. MediaRecorder | Simples | Sem garantia de começar na hora [33]; em geral Opus; PCM existe no Chromium [34] |
| C. Gravar pela API, com NAudio | WASAPI e ASIO; MIT | Permissão e aparelho fora do navegador; sincronizar com a tela |
| D. Importar gravação do celular | Nada novo a gravar | Alinhar depois |

**Permissão.** O microfone só abre em contexto seguro [35]. `127.0.0.0/8` e `localhost` contam como confiáveis pela norma [36], então a tela local serve sem HTTPS. A tela aberta pelo IP da rede, no celular, não serve sem HTTPS. A permissão vale por endereço: `localhost` e `127.0.0.1` são endereços diferentes.

**Pedir o som cru.** Desligar cancelamento de eco, redução de ruído e ganho automático do navegador. Usar fone, porque sem cancelamento o som da montagem entra no microfone.

**Atraso.**
1. O `outputLatency` estima a saída, e só ficou amplo em março de 2025 [37]. O valor informado para a entrada pode estar errado [33].
2. Calibrar uma vez por par de aparelhos: tocar um sinal curto, gravar pelo microfone e achar a diferença com a correlação do bloco 6.
3. Guardar a medida com o nome dos aparelhos. Mudou o fone, medir de novo. Bluetooth pede aviso.
4. Deixar um ajuste fino em milissegundos.

**Tomadas.** Cada gravação é um arquivo imutável com hash, horário, aparelho, ponto de início e atraso usado. Contagem regressiva antes; gravar também 1 s antes e depois. Repetir em laço cria várias tomadas, e a pessoa escolhe. Enviar em blocos numerados, para uma queda do navegador não perder tudo.

**Base aqui.** A tela de tomadas da narração e a importação de áudio com hash. Não existe nenhuma gravação pelo aplicativo.

**Como provar.** Dez gravações com o sinal da montagem voltando ao microfone: a sobra depois da compensação fica em até 10 ms. Contagem de amostras sem buraco em 10 minutos.

#### Fluxo

`Caso de uso:` a pessoa quer narrar vendo a montagem.
`Itens:` B011

- `P1. Quer gravar com a voz da própria pessoa? → sim: P2 / não: OPÇÃO D`
- `P2. O microfone está ligado neste computador? → sim: P3 / não: OPÇÃO C`
- `P3. O navegador abre esse microfone? → sim: OPÇÃO A / não: OPÇÃO B`

- `OPÇÃO A (recomendada): Gravar na tela | AudioWorklet em PCM | navegador | M | sim | calibrar o atraso uma vez`
- `OPÇÃO B: Gravar pelo programa | NAudio, WASAPI/ASIO | MIT | G | sim | mais peças para manter`
- `OPÇÃO C: Importar do celular | arquivo + sincronia | nossa | P | sim | não grava vendo a tela`
- `OPÇÃO D: Narração criada | VoxCPM2 ou Kokoro | já existe | P | sim | não é gravação`

### Bloco 8. Tempo, altura e formante

**O que é.** Mudar a duração sem mudar o tom, o tom sem mudar a duração, ou só a cor da voz.

| Ferramenta | Tempo | Tom | Formante | Licença | Observação |
|---|---|---|---|---|---|
| **Kokoro, velocidade na criação** | Sim | — | — | já em uso | Melhor caminho para narração do Kokoro **[I]** |
| `atempo` (FFmpeg) | Sim | Não | — | GPL à parte | De 0,5 a 100; som 16 a 30 ms mais curto e cliques 9 a 23 ms fora (medido em L): só em fala solta |
| `rubberband` (FFmpeg) | Sim | Sim | Só preserva | GPL à parte | **R2, sem escolha de R3; sem compensar o começo** [38] |
| **Rubber Band 4.0.0, programa** | Sim | Sim | Preserva | GPL ou comercial | R3; mapa de tempo; executável Windows oficial [39] |
| **Signalsmith Stretch** 1.3.2 | Sim | Sim | **Muda** | **MIT** | C++ e Web Audio [40] |
| python-stretch 0.3.1 | Sim | Sim | Não (lido no código; semente há) | MIT | Pacote de 14/02/2025 |
| Bungee | Sim | Sim | [NC] | MPL-2.0 | Ativo; muda a velocidade de forma contínua [41] |
| SoundTouch | Sim | Sim | Não | LGPL-2.1 | Leve; método no tempo |
| **WORLD / pyworld** 0.3.6 | Sim | Sim | **Muda** | BSD / MIT | Só voz limpa; recria a voz, pode soar artificial **[I]** |
| Praat (parselmouth 0.4.7) | Sim | Sim | **Muda** | GPLv3 | «Change gender»: sobreposição e reamostragem [42] |

**WSOLA e PSOLA.** WSOLA repete e cola pedaços do som; é simples e bom para fala em mudança pequena. PSOLA corta por ciclo da voz; muda tom com menos defeito numa voz só, mas erra com mistura, ruído ou voz rouca **[I]**.

**Rubber Band comercial.** Preço único, em libras e sem imposto: £590 com crédito visível; £1.490 sem crédito, para empresa com menos de dez pessoas; £9.320 para maiores. Só é preciso para embutir em produto fechado [39]. Como programa à parte, a licença GPL basta para uso interno **[I]**.

**Determinismo do Signalsmith.** O construtor padrão usa semente aleatória do sistema, e a sorte só entra quando o som fica **mais de duas vezes mais longo**. Existe construtor com semente fixa [40]. A versão web usa o padrão. Regra: limitar a 2 vezes ou fixar a semente.

**Faixas de uso.** O autor do Signalsmith indica de 0,75 a 1,5 vez para esticar [40]. Para fala que precise soar natural, sugiro avisar acima de ±10% e pedir escuta **[I]**.

**Qualidade.** O comparativo mais atual que achei, de dezembro de 2026, é do autor do Bungee, com medidas e exemplos de cada programa, e ele não declara vencedor [41]. Não achei teste neutro com voz em português. Só a escuta decide.

**Transcrição.** Som esticado muda o tempo das palavras. Guardar a razão ou o mapa e projetar as palavras por ele. O original e a transcrição não mudam.

**Base aqui.** `narrate.py` já passa `speed` ao Kokoro. O FFmpeg já tem `atempo` e `rubberband`.

**Como provar.** Duração exata em amostras. Marcas de clique no lugar previsto. Afinação de um tom com erro menor que 5 centésimos de semitom. Escuta às cegas com voz real em −10%, +10% e +20%.

#### Fluxo

`Caso de uso:` o som não cabe no tempo ou precisa de outra voz.
`Itens:` B013, B014, B015

- `P1. Quer mudar a duração? → sim: P2 / não: P4`
- `P2. É narração criada aqui por IA? → sim: OPÇÃO A / não: P3`
- `P3. A mudança passa de 10%? → sim: OPÇÃO C / não: OPÇÃO B`
- `P4. Quer mudar a cor da voz, não só o tom? → sim: OPÇÃO D / não: OPÇÃO C`

- `OPÇÃO A (recomendada): Criar de novo mais rápida | voz local | já existe | P | sim | entonação muda`
- `OPÇÃO B (recomendada): Ajuste pequeno | rubberband do FFmpeg, com atraso compensado | GPL à parte | P | sim | pôr silêncio antes; sobra até 1 ms`
- `OPÇÃO C (recomendada): Esticar ou afinar | Rubber Band R3 | GPL à parte | M | sim | baixar o programa`
- `OPÇÃO D (recomendada): Mudar a ressonância | Signalsmith | MIT | M | sim | compilar; ouvir antes`

## 4. Tabela de cobertura

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| B001 | Audio Mixer | Tela de mixagem sobre o documento; som final no FFmpeg; escuta com faixas prontas e Web Audio | Só prévia renderizada | Motor | M | Efeito ao vivo seria G |
| B002 | Mono Conversion | `pan=mono` com metade de cada canal | Usar só o melhor canal | 3 | P | Medir correlação antes |
| B003 | Channel Mapping | Matriz de coeficientes em `pan`, antes de virar estéreo | `channelmap` | 3 | P | Guardar o mapa na fonte |
| B004 | Audio Crossfade | Dois ramos com curva do Core, igual potência; J e L | `acrossfade` | 4 | M | Pendências 160 e 106 |
| B005 | Audio Automation | Curva `f32` por amostra e `amultiply` | `asendcmd` em blocos de 64 | 2 | P | P para ganho; M para filtros |
| B006 | Peak Normalization | Medir com `astats` ou `ebur128`, aplicar `volume` | Limitador | 5 | P | Não iguala volume ouvido |
| B007 | Automatic Gain Control | Ganho por frase, com curva editável | `dynaudnorm` | 5 | M | Usa a transcrição |
| B008 | Audio Synchronization | `sync.py` na Edição, por trecho, e correção de deriva com `soxr` | Marcar à mão | 6 | M | Com eco de sala, pede o ajuste fino GCC-PHAT: sozinho erra 11 a 22 ms |
| B009 | Waveform Synchronization | Envelope em dB e ajuste fino GCC-PHAT, em numpy | audalign (MIT) | 6 | M | Metade já existe; medido: erro de 0,1 amostra, ou até 6,7 ms com eco muito forte |
| B010 | Timecode Synchronization | `time_reference` e `tmcd` pelo FFmpeg; refino pelo som | LTC próprio ou `libltc` | 6 | M | Só vale com aparelho que grave timecode |
| B011 | Voice-over Recording | AudioWorklet em PCM, calibração e tomadas imutáveis | NAudio pela API | 7 | M | Decisão do usuário |
| B012 | Audio Replacement | Fonte de som separada da imagem, com deslocamento | Novo arquivo com som trocado | 6 | M | Palavras seguem o som escolhido |
| B013 | Audio Time Stretch | IA: criar de novo; até 10%: `rubberband` do FFmpeg com atraso compensado; acima: Rubber Band R3 | Signalsmith (MIT) | 8 | M | `atempo` só em fala solta: desloca de 9 a 23 ms |
| B014 | Pitch Shift | Rubber Band R3, com formante preservado para voz | Signalsmith (MIT) | 8 | M | `rubberband` do FFmpeg é R2 |
| B015 | Formant Shift | Signalsmith com fator de formante | pyworld, só voz limpa | 8 | M | Exige compilar ou usar a versão web |
| B016 | Phase Inversion | `pan` com coeficiente −1 | `aeval` | 3 | P | Não corrige atraso |
| B017 | Channel Separation | Duas faixas da mesma fonte, cada uma com um canal | `channelsplit` | 3 | P | Vazamento continua |
| B018 | Audio Bussing | Barramentos no documento; `amix` sem normalizar e cadeia comum | Um WAV por grupo | 1 | M | Compensar atrasos |
| B019 | Submix | Barramento que aponta para outro barramento | Um WAV por grupo | 1 | M | Sai junto com B018 |
| B020 | Send/Return | `asplit`, ganho e retorno, com ponto antes ou depois do volume | Efeito em cada faixa | 1 | M | Depende de B018 |

Nenhum item é X. Os esforços são estimativas para um agente com testes. B008, B011 e B013 podem mudar depois dos testes da parte 6.

## 5. O que isto diz sobre ter um módulo de áudio

**Sim, um módulo pequeno, que cria arquivos e curvas. Não um motor que substitua o da Edição.** Concorda com o desenho em degraus do relatório A.

| Vai para o módulo comum | Fica onde está |
|---|---|
| Sincronizar, deriva e timecode | Documento da sequência e montagem do grafo (C#) |
| Esticar, afinar e mudar formante | Tratamento de voz aprovado |
| Medidas por frase, pico e correlação | Mistura da animação e do anúncio |
| Calibração do atraso de gravação | Escuta ao vivo e gravação: tela em React |

**O que precisa ser combinado entre todos**
- **Formato:** WAV `f32`, 48 kHz, posição em amostras. Entrada e saída por SHA-256.
- **Curva:** a mesma definição de pontos e formas no Core, no FFmpeg e na tela, com teste de paridade.
- **Cache:** chave com hash da fonte, receita, versão das ferramentas e semente.
- **Atraso:** toda ferramenta informa quantas amostras atrasa.
- **Recibo:** nada muda o original; todo resultado é arquivo novo.

**O que o módulo não deve ter:** outra linha do tempo, outra fila, outro acervo.

**Ordem sugerida:** curva comum e B005 → B002, B003, B016, B017 → B004 com J/L → B006 e B007 → B018, B019, B020 → B008, B009, B012 → B013 → B001 ao vivo e B011, se o usuário quiser → B010, B014, B015.

## 6. Perguntas em aberto

### Só um teste responde
1. **O ao vivo bate com o FFmpeg?** Três faixas de 30 s com curvas, renderizadas nos dois lados e subtraídas. Aceitar diferença abaixo de −90 dBFS.
2. **Quanto o `rubberband` do FFmpeg perde no começo?** Cliques a cada segundo, razões 0,9 e 1,1; medir posição e duração.
3. **`atempo`, R3 ou Signalsmith para a voz do usuário?** A mesma frase em −10%, +10% e +20%, escuta às cegas.
4. **Qual a deriva real dos aparelhos do usuário?** Dez minutos juntos, palma no começo e no fim.
5. **Qual o atraso de gravação nesta máquina?** Dez medidas com sinal curto, no Chrome, com cada microfone.
6. **`afir` e o eco do navegador dão o mesmo volume?** Um pulso pela mesma resposta gravada.
7. **`asendcmd` em blocos de 64 faz ruído?** Tom contínuo com equalizador variando; olhar o espectro.
8. **O python-stretch expõe formante e semente?** Ler a lista de funções do pacote instalado. O exemplo publicado mostra só tempo e tom.

### Só o usuário responde
1. Quer **ouvir na hora** enquanto mexe, ou basta a prévia renderizada?
2. Se quiser, bastam volume e balanço, ou precisa de equalizador e compressor ao vivo?
3. Quer **gravar a voz dentro do ClipForge**? Com qual microfone?
4. Grava com câmera e microfone separados? Algum deles grava timecode?
5. Autoriza baixar o programa oficial do Rubber Band ou preparar o Signalsmith?
6. Mudar formante é para personagem, para esconder identidade ou só curiosidade?
7. O ClipForge será distribuído a outras pessoas? Isso muda a conta da GPL.

## 7. Fontes (acesso em 28/12/2026)

| Nº | Fonte | O que sustenta |
|---|---|---|
| 1 | https://webaudio.github.io/web-audio-api/ | Bloco de 128; leitura por amostra; conversão ao decodificar; `normalize` ligado |
| 2 | https://developer.mozilla.org/en-US/docs/Web/API/AudioNode/connect | Nó de áudio dirige um parâmetro |
| 3 | https://fingerprint.com/blog/audio-fingerprinting/ e https://privacycheck.sec.lrz.de/active/fp_ac/fp_audiocontext.html | Diferença entre máquinas. Terceiros; lidos pelo resumo da busca |
| 4 | https://github.com/WebAssembly/design/blob/main/Nondeterminism.md | O que pode variar no Wasm |
| 5 | https://github.com/spotify/pedalboard e https://pypi.org/project/pedalboard/ | Licença, componentes, versão; R3 em `TimeStretch.h` |
| 6 | https://github.com/DBraun/DawDreamer e https://pypi.org/project/dawdreamer/ | Licença, automação, versão |
| 7 | https://faustdoc.grame.fr/manual/faq e `COPYING.txt` do repositório | Licença do compilador e do código gerado |
| 8 | https://github.com/naudio/NAudio e NuGet | Recursos, licença, versão |
| 9 | https://github.com/LSXPrime/SoundFlow e NuGet | Recursos e pausa do mantenedor |
| 10 | https://github.com/elemaudio/elementary e npm | Mesmo grafo em vários lugares, datas |
| 11 | https://www.gnu.org/licenses/gpl-faq.html | Programas separados e saída de programa GPL (aberta no navegador) |
| 12 | https://github.com/dofuuz/python-soxr | Taxas em ponto flutuante |
| 13 | https://microsoftedge.github.io/MSEdgeExplainers/OfflineAudioContext/explainer.html | Clipchamp e memória na exportação |
| 14 | https://caniuse.com/wf-offline-audio-context-incremental-rendering | Versões com saída em pedaços |
| 15 | https://github.com/OpenCut-app/opencut-classic (`audio-manager.ts`, `media/audio.ts`) | Dois caminhos, prévia e exportação |
| 16 | https://www.remotion.dev/docs/html5-audio | Tom só no render do servidor |
| 17 | https://docs.kdenlive.org/en/troubleshooting/faq.html | MLT e `melt` |
| 18 | https://bugs.kde.org/show_bug.cgi?id=367576 | Efeito ausente no vídeo final |
| 19 | https://www.audacityteam.org/manual/effects/realtime-effects | Efeitos em tempo real, página de 31/08/2026 |
| 20 | https://github.com/bitwig/dawproject (`Channel`, `Send`, `Points`, `MixerRole`, `Interpolation`) | Modelo de canal, envio e automação |
| 21 | https://opentimelineio.readthedocs.io/en/latest/tutorials/otio-serialized-schema-only-fields.html | Campos do esquema |
| 22 | https://github.com/ReaTeam/Doc (State Chunk Definitions) | Campos do envio no Reaper; documentação da comunidade |
| 23 | https://ffmpeg.org/ffmpeg-filters.html, código `release/9.0` (`f_sendcmd.c`, `af_volume.c`, `aeval.c`, `eval.c`) e `ffmpeg -h filter=…` local | Automação, comandos, limites, `dynaudnorm`, `speechnorm`, `axcorrelate` |
| 24 | https://signalsmith-audio.co.uk/writing/2021/cheap-energy-crossfade/ | Igual ganho e igual potência |
| 25 | https://github.com/bbc/audio-offset-finder | Método, precisão, licença |
| 26 | https://github.com/benfmiller/audalign e PyPI | Métodos, licença, versão |
| 27 | https://github.com/protyposis/Aurio e https://github.com/protyposis/AudioAlign | AGPL |
| 28 | https://ar5iv.labs.arxiv.org/html/2308.10682 | Deriva de −40 a 416 ppm |
| 29 | https://ar5iv.labs.arxiv.org/html/2110.12820 | Deriva de −500 a 400 ppm e temperatura |
| 30 | FFmpeg `release/9.0`, `wavdec.c` e `mov.c` | `time_reference` e `timecode` |
| 31 | https://www.gallery.co.uk/ixml/object_Details.html | Campos do iXML 3.10 |
| 32 | https://x42.github.io/libltc/ | Licença da `libltc` |
| 33 | https://www.w3.org/2021/03/media-production-workshop/talks/ulf-hammarqvist-audio-latency.html | Atraso ao gravar, MediaRecorder e AudioWorklet (palestra de 2021) |
| 34 | Chromium, `media_recorder_handler.cc` | PCM e Opus no MediaRecorder |
| 35 | https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia | Contexto seguro e permissão |
| 36 | https://w3c.github.io/webappsec-secure-contexts/ | `127.0.0.0/8` e `localhost` |
| 37 | https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/outputLatency | Estimativa e disponibilidade |
| 38 | FFmpeg `af_rubberband.c` e `RubberBandStretcher.h` | Modo em tempo real, R2 por padrão, começo sem compensação |
| 39 | https://breakfastquay.com/rubberband/ e https://breakfastquay.com/technology/license.html | Versão, executável, preços |
| 40 | https://github.com/Signalsmith-Audio/signalsmith-stretch e https://www.npmjs.com/package/signalsmith-stretch | Licença, faixas, formante, semente |
| 41 | https://bungee.parabolaresearch.com/compare-audio-stretch-tempo-pitch-change e https://github.com/bungee-audio-stretch/bungee | Comparativo do próprio autor, dezembro de 2026; licença |
| 42 | https://www.fon.hum.uva.nl/praat/manual/Sound__Change_gender___.html | Como o Praat muda formante |

Outras versões e licenças (pyworld, parselmouth, SoundTouch, CSCore, Panako, Olaf) vieram do PyPI, do NuGet, do site do SoundTouch e da API do GitHub, no mesmo dia. No ClipForge, foram lidos `docs/index.html` (`#tratamento-voz-sequencia`, `#tratamento-voz-som`, `#musica-sequencia`, `#api-nivel-audio-sequencia`), `SequenceRenderSound.cs`, `SequenceMusicSound.cs`, parte de `SequenceVoiceLevel.cs`, parte de `sync.py`, `docs/pendencias.md` e o relatório A.
