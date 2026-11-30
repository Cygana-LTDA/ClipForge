# Padrão visual e sonoro (aprovado no IRISAC 003)

## Referência e duração

- **Referência:** `C:\Users\user\Downloads\Exemplo\ADS 01 - PARE DE PERDER CLIENTES - 9x16.mp4`, com 19,6 s.
- **Duração:** mire em 18–25 s. Corte qualquer tempo morto em vez de esticar até o tempo do roteiro.

## Estrutura

1. **Abertura (~4 s):**
   - cena criada que mostra o problema (no 003, o celular do cliente no sábado);
   - título de 2 linhas com a palavra-chave em pílula verde;
   - o quadro 0 já tem título e cena, porque ele serve de capa.
2. **Falas do apresentador:**
   - um elemento de interface novo a cada 0,5–1 s, sempre ilustrando a frase daquele momento;
   - os elementos ficam na coluna esquerda (x 40–590), longe do rosto.
3. **Momento da marca:** glitch (separação RGB, faixas e brilho rosa) com o logo, no instante em que a marca é dita. A virada da trilha cai nessa palavra. A partir daí a cor da fase passa para a cor da marca.
4. **CTA:** card do plano ou da oferta, com toggles acendendo nas palavras e o botão pulsando em "link".
5. **Tela final (~3,5 s):**
   - fundo escuro da marca com brilho e logo vertical;
   - frase de valor com a palavra-chave na cor de destaque;
   - botão clicado pelo cursor, com anel de brilho e ripple;
   - "link na bio · domínio" e setas para baixo.

## Imagem

- **HDR do iPhone:** o bruto é HLG/Dolby Vision. A conversão para SDR usa `zscale` + `tonemap=hable` (npl 100) e depois o tratamento `lotus-dark` (escuro, contrastado, pele quente, vinheta).
- **Reenquadramento:** escala de 1,2×, recorte x 0 e y 220. O apresentador fica a ~60% da largura e a cabeça a ~35% da altura.
- **Zoom por trecho:** só na troca de trecho (1,00 → 1,06 → 1,12 → 1,04), centralizado no rosto. Nunca use zoom no meio da frase.
- **Saltos e olhares:** cubra com UI contínua ou com uma transição em tela cheia, como a de tempo "SÁBADO 10:02 → SEGUNDA 09:00".

## Legenda

- **Grupos:** 1 a 3 palavras, montadas palavra a palavra (pop de 0,16 s), em y 1250 (65% da altura).
- **Tipo:** fonte da marca em ExtraBold, 64 px, branco com sombra.
- **Regras dos grupos:** um grupo nunca cruza o fim da frase nem a troca de trecho.
- **Palavra-chave:** vai em pílula, verde (`problem`) na fase do problema e na cor profunda da marca depois do glitch.
- **Texto:** segue a fala real do apresentador e a grafia da marca (por exemplo, "IRISAC" em caixa alta).

## Áreas que o Reels cobre

- **Faixas:** topo de 220 px, base a partir de y 1500 e a coluna de botões à direita (x 940+, y 1000–1500).
- **O que pode ficar ali:** só a barra de digitação do celular na abertura. Legenda, cards e o conteúdo da tela final ficam fora.

## Áudio

- **Voz:** cada trecho igualado a −20 LUFS. Depois, passa-alta de 85 Hz, `afftdn`, EQ (−2 dB em 220 Hz, +2,5 dB em 3,2 kHz), gate suave, compressor e limitador.
- **Trilha:**
  - abaixa sozinha sob a voz (sidechain), ficando cerca de 15–18 dB abaixo da fala e mais presente na abertura e na tela final;
  - a virada cai na palavra da marca;
  - o fim é uma emenda com o final real da faixa, alinhada ao compasso, em vez de um fade.
- **Efeitos sonoros:** sintetizados (pop, whoosh, glitch, impacto, clique, ding, tique, digitação), um para cada entrada de elemento.
- **Mixagem:** loudnorm em duas passagens para −14 LUFS e −1,5 dBTP. Depois do AAC, o pico máximo fica em torno de −1 dBFS.

## Dados e marca

- **Dados:** a interface usa só dados fictícios coerentes (loja, cliente e atendente inventados) e diz "Simulação · dados fictícios".
- **Kit de marca:** a interface usa só o kit do cliente (`brands/<marca>`). Botões em pílula na cor da marca e cards escuros com borda branca a 10%.
