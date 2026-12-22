# Padrão visual e sonoro (aprovado no IRISAC 003)

## Referência e duração

- **Referência:** `ADS 01 - PARE DE PERDER CLIENTES - 9x16.mp4` (arquivo do usuário, fora do repositório), com 19,6 s.
- **Duração:** mire em 18–25 s. Corte qualquer tempo morto em vez de esticar até o tempo do roteiro.

## Estrutura

1. **Abertura (~4 s):**
   - cena criada que mostra o problema (no 003, o celular do cliente no sábado);
   - título de 2 linhas com a palavra-chave em pílula na cor `problem` do kit;
   - o quadro 0 já tem título e cena, porque ele serve de capa.
2. **Falas do apresentador:**
   - **ritmo:** um evento visual novo a cada ~1,5–3 s (corte, punch-in, B-roll ou elemento de interface; troca de legenda não conta), **só quando ele traz informação nova** e ilustra a frase daquele momento. Frase longa pede mais eventos; frase de impacto segura o plano. Todo corte, zoom ou elemento precisa de um motivo nomeável: informação nova, ênfase, prova ou virada (pesquisa de 02/12/2026; o "um elemento a cada 0,5–1 s" do 003 virou ruído);
   - os elementos ficam na coluna esquerda, longe do rosto: x 120–590 para valer em todos os destinos (o 003 usava x 40–590, que entra nas laterais do TikTok e dos anúncios da Meta).
3. **Momento da marca:** glitch (separação RGB, faixas e brilho rosa) com o logo, no instante em que a marca é dita. A virada da trilha cai nessa palavra. A partir daí a cor da fase passa para a cor da marca. O glitch é **assinatura rara**: no máximo 2 por vídeo, só nas viradas reais (problema → solução, entrada do CTA); no resto, corte seco. O `review.py` avisa acima de 2.
4. **CTA:** card do plano ou da oferta, com toggles acendendo nas palavras e o botão pulsando em "link".
5. **Tela final (~3,5 s, anúncio):**
   - fundo escuro da marca com brilho e logo vertical;
   - frase de valor com a palavra-chave na cor de destaque;
   - botão clicado pelo cursor, com anel de brilho e ripple;
   - "link na bio · domínio" e setas para baixo; botão e "link na bio" ficam acima de y 1248 (anúncios da Meta e Shorts).

## Variante orgânica (`"variant": "organic"`)

O padrão acima é a gramática de anúncio. No Reels orgânico, o envio acontece no pico e uma tela final longa derruba a conclusão:

- **Termine no pico:** o insight, a punchline ou a utilidade para alguém específico cai no fim, e o vídeo acaba logo depois.
- **Tela final curta:** 2,0 s por padrão (de 1,5 a 2,5 s), ou CTA falado sobre o último plano.
- **Loop (`"endCard": "none"`):** sem tela final; o último quadro é o último trecho. Escreva a última fala para desaguar no gancho: ela termina numa frase incompleta ou numa pergunta que o gancho responde (gancho "Quem responde no sábado?" ← última fala "...e é por isso que todo dono de loja pergunta:"). Feche o último trecho no mesmo enquadramento e no mesmo estado de interface do quadro 0, sem glitch nem fade no fim, para o corte do loop não aparecer.
- **Marca cedo e integrada:** logo discreto na interface ou a fala "aqui na <marca>" nos primeiros segundos, sem gastar o gancho.
- **Ganchos em teste:** 2 ou 3 aberturas sobre o mesmo miolo (`hooks[]`), publicadas como Trial Reels e comparadas entre si (envios, curtidas, tempo assistido).

## Imagem

- **HDR do iPhone:** o bruto é HLG/Dolby Vision. A conversão para SDR usa `zscale` + `tonemap=hable` (npl 100) e depois o tratamento `lotus-dark` (escuro, contrastado, pele quente, vinheta).
- **Reenquadramento:** escala de 1,2×, recorte x 0 e y 220. O apresentador fica a ~60% da largura e a cabeça a ~35% da altura.
- **Zoom por trecho:** só na troca de trecho (1,00 → 1,06 → 1,12 → 1,04), centralizado no rosto. Nunca use zoom no meio da frase.
- **Ajuste fino de cor no próprio `edit.json`:** em vez de FFmpeg avulso, use `grade` como objeto (`{"preset": "lotus-dark", "exposure": 0.2, "temperature": 10}`; faixas em [edit-json.md](edit-json.md)). O `review.py --summary` mede luma, pretos e brancos estourados, saturação e o **branco** (R−G e B−G das áreas claras não estouradas, 0 = neutro) por trecho; aponta o trecho que destoa da mediana e avisa quando o vídeo inteiro tem dominante (acima de 8 níveis), com a direção e o campo que corrige (`temperature` para quente/frio, `tint` para verde/magenta). O `grade` vale para o vídeo todo: se um trecho destoa por causa do bruto, não da cena, prefira outro take.
- **Branco neutro antes do look (02/12/2026):** imagem balanceada é branco neutro e mesma luz entre trechos. Bruto gravado com luz quente (Shiva Labs, IMG_0041) fica amarelo-avermelhado com o `lotus-dark`, cujo `colorbalance` puxa vermelho nos meios e altos; na reedição de 02/12 (versão 009, ainda sem aprovação) o balanço medido saiu com `{"preset": "neutral", "contrast": 0.95, "saturation": 0.85, "temperature": -40, "tint": 15, "vignette": 0.4}` (branco de −24 para −0,4 em B−G). Ajuste até o aviso de dominante sumir sem estourar os pretos.
- **Saltos e olhares:** cubra com UI contínua ou com uma transição em tela cheia, como a de tempo "SÁBADO 10:02 → SEGUNDA 09:00".

## Legenda

- **Grupos:** 1 a 3 palavras, montadas palavra a palavra (pop de 0,16 s), centradas em y 1180 (~61% da altura), para a pílula ficar acima de y 1248. Até 02/12/2026 a legenda ficava em y 1250 e entrava na faixa de baixo dos anúncios da Meta e do Shorts.
- **Largura:** no TikTok, a coluna de botões cobre x ≥ 780 a partir de y 840; um grupo com mais de ~480 px de largura sai da área segura. Prefira grupos curtos quando o TikTok for destino.
- **Tipo:** fonte da marca em ExtraBold, 64 px, branco com sombra.
- **Regras dos grupos:** um grupo nunca cruza o fim da frase nem a troca de trecho.
- **Palavra-chave:** vai em pílula, na cor `problem` do kit na fase do problema (desde 21/12/2026, o Rosa Destaque com texto preto em todos os kits: `#EB7B88` nos braços e `#F07A8D` no IRISAC) e na cor profunda da marca depois do glitch. Nunca laranja/âmbar com texto escuro, que lembra outra marca (reprovado em 02/12/2026; ver `brands/README.md`).
- **Texto:** segue a fala real do apresentador e a grafia da marca (por exemplo, "IRISAC" em caixa alta).

## Áreas seguras por destino

O `edit.json` declara `destinations` (padrão: os quatro). A prévia pinta as áreas cobertas de todos os destinos escolhidos e o `review.py` avisa quando legenda, card, botão de CTA ou texto da tela final ficam 0,2 s ou mais dentro delas. Em 1080×1920:

| Destino | Topo | Base | Laterais | Coluna de botões |
|---|---|---|---|---|
| `reels` (orgânico, padrão do 003) | 220 | a partir de y 1500 | — | x ≥ 940, y 1000–1500 |
| `meta-ads` (anúncio de Reels) | 269 | a partir de y 1248 (672 px) | 65 | — |
| `tiktok` | 240 | a partir de y 1260 (660 px) | 120 | x ≥ 780 a partir de y 840 |
| `shorts` | 288 | a partir de y 1248 (672 px) | esquerda 48, direita 192 | — |

- **Área segura comum:** x 120–780 × y 288–1248. Ponha ali o que precisa ser lido em todos os destinos.
- **Layout seguro do template:** com `destinations` declarado no `edit.json` (Meta, TikTok ou Shorts), o título de abertura vai para y 305, o flash do logo para x 130 e a tela final fica compacta (botão centrado em y 978; o `timeline.js` mira cursor e ripple em `END_BTN_Y`). Sem o campo, o vídeo usa o layout histórico do 003, que tem título e tela final em áreas cobertas.
- **O que pode ficar fora:** só o celular da abertura (`data-safe="decor"`) e decorações marcadas com `data-safe="ignore"` (cursor, ripple e as setas da tela final, que apontam para o CTA da própria plataforma).

## Áudio

- **Voz:** cada trecho igualado a −20 LUFS. Depois, passa-alta de 85 Hz, `afftdn`, EQ (−2 dB em 220 Hz, +2,5 dB em 3,2 kHz), gate suave, compressor e limitador.
- **Trilha:**
  - abaixa sozinha sob a voz (sidechain) e fica **18–25 dB abaixo da fala** enquanto a voz está ativa, mais presente na abertura e na tela final. O padrão `mix.musicDb` −11 dá ~19–21 dB (medido nas vozes aprovadas); o −5 dos vídeos de 30/11 dava 13–15 dB. O `review.py` mede essa distância e avisa abaixo de 18 dB;
  - a virada cai na palavra da marca;
  - o fim é uma emenda com o final real da faixa, alinhada ao compasso, em vez de um fade.
- **Efeitos sonoros:** sintetizados (pop, whoosh, glitch, impacto, clique, ding, tique, digitação), um para cada entrada de elemento.
- **Mixagem:** loudnorm em duas passagens para −14 LUFS e −1,5 dBTP. Depois do AAC, o pico máximo fica em torno de −1 dBFS.

## Dados e marca

- **Dados:** a interface usa só dados fictícios coerentes (loja, cliente e atendente inventados) e diz "Simulação · dados fictícios".
- **Kit de marca:** a interface usa só o kit do cliente (`brands/<marca>`). Botões em pílula na cor da marca e cards escuros com borda branca a 10%.
