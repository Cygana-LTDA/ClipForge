# Identidade de animação da Lotus e dos braços

Como cada marca se move no motor de animação: Lotus Squad, Pixel, Cygana, AtomX, Shiva Labs e
IRISAC. Serve de entrada para os kits de `animation/src/brand/` e é a «história real» que o motor
pede para cada elemento novo (`skills/clipforge-animation-engine/references/new-template.md`). Formato fixo: 1080 × 1920, 30 fps, sem blur de sombra
ou brilho, nada baixado. Nesta página, «q» é quadro (33,3 ms).

**De onde vem cada regra.** Toda linha leva uma destas marcas:

| Marca | Significado |
|---|---|
| **[M]** | Manual da marca 2027 (p. 2 de cada um, salvo indicação), lido pela transcrição do lotus-brain (commit `14116ea`, 21/12/2026): `wiki/marca/lotus-squad.md`, seção «Marca» de `wiki/servicos/<braço>.md` e «Estilo visual dos manuais (2027)» de `wiki/marketing/motion-de-carrosseis.md`. |
| **[D]** | Decisão do usuário já registrada (lotus-brain ou `skills/clipforge-vertical-ad/brands/`). |
| **[C]** | Medido ou exigido pelo ClipForge (lint, fonte, contraste calculado). |
| **[P]** | Proposta deste documento. **Não é regra da marca** e o usuário pode mudar. |

Os PDFs originais não estão nesta máquina: valor marcado [M] foi conferido na transcrição e nos kits, não no
PDF. **Nenhum manual fala de animação.** Tudo que é movimento, som ou tempo aqui é [P], [D] ou [C].

**Decisão de 21/12/2026, sobre os ambientes.** Depois de ver as pranchas das seis marcas, o usuário respondeu: «Eu gostei
bastante, eu acho que agora é só a gente conseguir dar uma personalidade e uma aparência para os personagens ali das
animações de cada braço.» Vale como [D] para a seção [Ambientes](#ambientes). **Nas animações, o fundo e a proporção de
cor fogem do manual**, que pede fundo escuro e preto 60%, cinzas 25%, vermelho 15%. Logotipo, fonte e paleta continuam
os do manual, e a exceção não vale para outras peças. Os gestos continuam propostos [P].

## Parte comum

### A ideia: mesma família, lugares diferentes

Pelo manual, a Lotus e os quatro braços têm a mesma paleta, a mesma fonte e o mesmo fundo; só mudam símbolo,
slogan e tom [M]. O IRISAC tem identidade própria [M]. Na animação, cada marca se reconhece já no quadro parado, pelo
**ambiente**: a superfície que domina, os objetos do ofício e a câmera [D] (seção [Ambientes](#ambientes)). O
**gesto** reforça: de onde as coisas vêm, em que curva, e como param. Cada gesto sai do símbolo e do slogan [P]:

| Marca | Gesto | Trajetória | Como para |
|---|---|---|---|
| Lotus | **Reunir** | das bordas para um centro | assenta com calma |
| Pixel | **Encaixar** | horizontal ou vertical, uma célula por vez | trava seco, sem passar |
| Cygana | **Abrir o olho** | não anda: é revelada por uma máscara que abre | a abertura desacelera |
| AtomX | **Percorrer** | por um caminho com cotovelos de 45° | chega ao ponto na hora exata |
| Shiva Labs | **Golpe preciso** | vertical, curta, em três tempos | quase imediata, depois imóvel |
| IRISAC | **Convergir** | dos dois lados, em curva, para o meio | macia, com um leve respiro |

O que mantém a família [P]: a mesma paleta e a mesma fonte, cena em perspectiva com cores chapadas e sombra dura, um movimento principal por
vez, corte seco entre cenas, legenda no mesmo lugar, conteúdo já legível no quadro 0 e logotipo parado.

**Teste de aceite [P].** Anime os mesmos três retângulos cinza, sem cor, texto nem logotipo, com o gesto de cada
marca. O usuário precisa acertar de quem é cada um. Se dois se confundirem, muda-se a trajetória antes da curva.

### Movimento em números

Valores para `BrandMotion` [P]. Overshoot e tempos calculados com `animation/src/time/` [C].

| Marca | `enterFrames` | `enterCurve` | 50% / 90% em | `spring` (massa, rigidez, amortecimento) | Overshoot | Assenta (1%) |
|---|---|---|---|---|---|---|
| Lotus | 12 | `[0.16, 1, 0.3, 1]` | 2 / 4 q | 1, 180, 18 | 5,7% | 15 q |
| Pixel | 9 | `[0.2, 0, 0, 1]` | 2 / 5 q | 1, 210, 29 | nenhum | 14 q |
| Cygana | 16 | `[0.65, 0, 0.15, 1]` | 7 / 11 q | 1, 190, 19 | 4,9% | 15 q |
| AtomX | 20 | `[0.4, 0, 0.4, 1]` | 9 / 15 q | 1.2, 170, 29 | nenhum | 18 q |
| Shiva Labs | 7 | `[0.1, 0.9, 0.2, 1]` | 1 / 3 q | 1, 320, 30 | 0,8% | 8 q |
| IRISAC | 14 | `[0.22, 0.8, 0.3, 1]` | 3 / 7 q | 1, 130, 16 | 4,5% | 18 q |

A Lotus fica com os valores que o motor usa hoje. Os três campos não bastam para o gesto. Campos novos sugeridos
(só código, fora do contrato do manifesto) [P]:

| Marca | `staggerFrames` | `travelPx` | `exitFrames` | Ordem de entrada |
|---|---|---|---|---|
| Lotus | 4 | 120, em direção ao centro | 8 | de fora para dentro |
| Pixel | 3 | 72 (uma célula) | 6 | leitura: linha por linha, da esquerda |
| Cygana | 5 | 0 (máscara) | 10 | do foco para fora |
| AtomX | 4 | o próprio caminho | 12 | ao longo da linha, nó a nó |
| Shiva Labs | 3 | 48, de cima para baixo | 4 | centro, esquerda, direita (como o tridente) |
| IRISAC | 4 | 96, alternando esquerda e direita | 9 | alternada, a estrela por último |

Regras de movimento:

- Entrada desacelera e saída acelera (`[0.4, 0, 1, 1]`). Linear só em aproximação lenta de foto (1,00 → 1,04 na
  cena), em linha a velocidade constante e em fade de saída [P].
- Uma mola por cena, só no elemento que merece ênfase. Texto corrido nunca usa mola [P].
- Quadro 0 com gancho ou ação visível; cartão de título sobre preto antes da fala é vetado [D].
- Um evento visual novo a cada 45 a 90 q, só com informação nova [D]. Acima de 90 q parado, o lint avisa [C].
- Corte seco entre cenas. Efeito dentro da cena só o que está na seção da marca, com motivo que dê para nomear [D/P].
- O carrossel (`/motion`) continua com a coreografia única de `motion-de-carrosseis.md`. Os gestos valem para o
  motor de animação [P].

### Cor

Paleta da Lotus e dos quatro braços [M]; o IRISAC está na seção dele. A proporção do manual (preto 60%, cinzas 25%,
vermelho 15% [M]) não vale nas animações: quem manda é a superfície do ambiente [D]. As cores são as mesmas.

| Token | Cor | Papel |
|---|---|---|
| `bg` | `#0A0A0A` Preto | Superfície escura, a padrão do motor |
| `fg` | `#FFFFFF` Branco | Título e texto sobre vermelho |
| `lightGray` | `#DDDDDD` Cinza Claro | Texto corrido, ícone de traço, símbolo |
| `muted` | `#AAAAAA` Cinza 300 | Fonte, aviso, rodapé |
| `gray600` | `#494949` Cinza 600 | Trilho, divisória, estado inativo |
| `graphite` | `#272727` Grafite | Superfície opaca e etiqueta neutra |
| `accent` | `#BE1622` Vermelho | Assinatura: botão, preenchimento, linha, título grande |
| `accentDeep` | `#AC151F` Vermelho Faceta | Fundo de texto branco menor |
| `accentHi` | `#EB7B88` Rosa Destaque | Palavra-chave, número, link, sobretítulo |
| `problem` / `problemInk` | `#EB7B88` / `#0A0A0A` | Fase do problema [D 21/12] |

Pares conferidos (razão WCAG calculada para este documento) [C]:

| Par | Razão | Uso |
|---|---|---|
| `#FFFFFF` sobre `#0A0A0A` | 19,8 | Qualquer texto |
| `#DDDDDD` sobre `#0A0A0A` | 14,6 | Qualquer texto |
| `#AAAAAA` sobre `#0A0A0A` | 8,5 | Qualquer texto |
| `#EB7B88` sobre `#0A0A0A` / card / `#272727` | 7,3 / 6,9 / 5,5 | Qualquer texto |
| `#0A0A0A` sobre `#EB7B88` | 7,3 | Pílula da fase do problema |
| `#FFFFFF` sobre `#BE1622` / `#AC151F` | 6,3 / 7,3 | Pílula de ação e da solução |
| `#FFFFFF` sobre `#494949` | 9,0 | Etiqueta neutra |
| `#BE1622` sobre `#0A0A0A` | 3,1 | **Só** título de 66 px ou mais (o lint ainda avisa), linha e forma |
| `#FFFFFF` sobre `#EB7B88` | 2,7 | **Proibido** |
| `#BE1622` sobre `#272727`; `#494949` ou `#AC151F` sobre `#0A0A0A` | 2,4; 2,2; 2,7 | Só decoração, nunca texto nem dado |

Gráfico usa **uma** série em `accentHi` ou `accent` e as outras em cinza [P]. As cores `data.*` do DataSound não são da
marca: não entram em peça dos braços [P]. Pílula laranja ou âmbar com texto escuro é vetada [D].

### Tipografia

Exo 2 nas cinco marcas da Lotus e Urbanist no IRISAC [M]. As duas são locais, com OFL, e **não falta download**:
`skills/clipforge-vertical-ad/brands/<marca>/fonts/` (é de lá que o motor lê a Exo 2 da Pixel; o arquivo é o mesmo
nos quatro kits [C]). `animation/fonts/` só tem Caveat e JetBrains Mono.

| Nível | Manual, peça de 1080 px [M] | No motor [P, pelo lint] |
|---|---|---|
| Título | Exo 2 SemiBold 600, 72 a 120 px | 600, 88 a 120 px, até 3 linhas |
| Texto cinético | não prevê | 600, até 200 px, até 12 caracteres por linha |
| Subtítulo | 600, 40 a 56 px, palavra de destaque em rosa | 600, 48 a 56 px |
| Sobretítulo | 600, caixa alta espaçada, 16 a 20 px, traço curto em rosa antes | 600, **32 px**, espaço 0,12 em, traço de 48 × 4 px |
| Texto corrido | Regular 400, 24 a 32 px, cinza claro a 65% | 500, **44 a 48 px**, cinza claro cheio |

- Os tamanhos pequenos do manual somem no celular: abaixo de 24 px o lint bloqueia e abaixo de 32 px avisa [C].
- Peso do título: 600, o do manual [D 14/12, dado para o carrossel]. O anúncio com apresentador usa 800.
- Título em degradê de branco para rosa é opcional no manual [M]. Fica de fora até o lint medir texto em degradê [P].
- A Exo 2 não tem `→`, `↑`, `✓` nem `✦`; a Urbanist não tem `✦`, `✓` nem algarismos de largura fixa, e desenha `º` e
  `ª` como letras comuns [C]. Seta, visto e estrela são SVG; contador em Urbanist usa uma caixa fixa por algarismo.
- O manual pede Exo 2 em todo texto. Mono só **dentro** de terminal, código ou endereço IP desenhado; Caveat não
  entra em peça dos braços [P].

### Fundo e textura

- Esta lista descreve a superfície escura (`dark`). As outras, com cor chapada, estão em [Ambientes](#ambientes).
- Preto `#0A0A0A` com grade de linhas finas a 3% e brilho radial suave na cor da marca, fora do texto [M]. Passo da
  grade: 72 px, o do ClipForge (o manual não define) [C].
- Brilho é gradiente radial, nunca blur nem círculos empilhados com anel visível [D/C]. Raio de 900 px, alfa até 0,3, no
  canto. Deriva de até 60 px por cena [P]. `texture.grain` fraco evita faixas [P].
- Card translúcido: branco a 3%, borda branca a 10%, cantos de 18 a 28 px [M]. No lint, borda de 3 px ou mais [C].
- Foto real, com cantos de 24 px. Imagem gerada por IA e cena sem sentido técnico foram reprovadas [D].

### Texto cinético e legenda

- Tempo sempre por índice de palavra da transcrição [C]. Uma palavra-chave por frase [P].
- Texto cinético só em gancho, virada e fecho; no miolo, a legenda basta [P].
- **A legenda não tem gesto próprio**: lugar, tamanho e forma são iguais em todas as marcas, para a leitura não mudar.
  Só a cor segue a superfície [D]. Pílula, 1 a 3 palavras, y ≈ 1180 [D], 600 (700 no IRISAC), 64 px, dentro de x 120 a 780 [D].
- Essa posição é a **régua de anúncio**: a área livre ao mesmo tempo em Reels, Meta Ads, TikTok e Shorts (x 120 a 780,
  y 288 a 1248, de `verticalad/scripts/comum/zones.py`) [C]. O lint do motor usa a **régua orgânica**, mais
  larga (x 70 a 880, legenda até y 1460) [C]. As duas valem; a legenda das marcas segue a de anúncio, que cabe nas duas.
  Detalhe em [`docs/index.html#animacao-legendas`](../index.html#animacao-legendas).
- A cor da pílula depende da superfície e da fase da história [D]. Contraste entre parênteses [C]:

| Superfície | Fase do problema | Fase da solução |
|---|---|---|
| Preta ou quase preta | `problem` com `problemInk` (7,3) | `accent` com branco (6,3) |
| Vermelha (Pixel) | Preta com branco (19,8) | Preta com branco (19,8) |
| Cinza `#494949` (AtomX) | `problem` com `problemInk` (7,3) | Branca com preto (19,8) |
| Clara ou branca | Preta com branco (19,8) | `accent` com branco (6,3) |
| Várias juntas (Lotus) | Preta com branco e anel branco de 4 px | Igual |
| IRISAC preta | `#F07A8D` com preto (7,4) | `#C63651` com branco (5,2) |
| IRISAC branca | Preta com branco (19,8) | `#C63651` com branco (5,2) |
| IRISAC rosa | Preta com branco (19,8) | Preta com branco (19,8) |

### Números, ícones e ilustração

- Número só com fonte em `data[]`. Os valores de «Em números» dos manuais não têm fonte verificável: não use [D].
  Exemplo inventado leva «Situação ilustrativa» na tela [D].
- Contador termina no quadro em que a barra ou a linha para, com o valor exato do dado [P].
- Ícone de traço de 5 px (mínimo de 3 px [C]), sem preenchimento, em `lightGray`, com um só detalhe na cor da marca [P].

### Logotipo e encerramento

- Só arquivo aprovado. Não distorcer, trocar cor, girar, aplicar efeito nem reduzir opacidade [M].
- Em fundo escuro, os braços preferem a versão **horizontal toda vermelha** [M]. Colorida e cinza-claro também valem
  [D 21/12]. O brilho sai de trás do logotipo todo vermelho [D].
- **Por superfície [D].** O arquivo oficial entra inteiro, na versão que se lê ali. Se nenhuma se lê, ganha um suporte
  da própria cena (placa, círculo de luz, prancheta); nunca uma cor nova:

| Marca | Vai em | Não vai em |
|---|---|---|
| Lotus | Preto | As outras |
| Pixel | Vermelho (cinza-claro), branco (vermelha) | Rosa |
| Cygana | Branco ou claro (vermelha) | Vermelho, cinza |
| AtomX | Placa branca ou superfície clara (vermelha) | Direto no cinza |
| Shiva Labs | Claro (vermelha), preto (cinza-claro) | Cinza |
| IRISAC | Preto (branca), branco (preta) | Rosa: a estrela some |

- Mínimos: 80 px de altura na vertical, 32 px na horizontal, 24 px no símbolo [M]. Em vídeo: 160 a 220 px, 72 px e 64 px [P].
- O símbolo de um braço nunca se mistura ao de outro. Endosso «Braço | Lotus Squad», com traço vertical, só em peça
  institucional [M].
- **Animação permitida [P]:** entra por corte seco, inteiro e a 100% de opacidade, e fica parado. O gesto da cena
  termina no lugar onde o logotipo vai aparecer, a cena sai, e o logotipo corta. Sem fade, escala, traço que se
  desenha, brilho que varre ou glitch. Montar o símbolo por partes depende do OK do usuário.
- Fecho [P]: q 0 logotipo; q 6 slogan; q 10 site em pílula; slogan e site com o gesto da marca. Dura 45 a 75 q no
  orgânico e cerca de 105 q no anúncio [D]. O orgânico pode terminar no auge, sem fecho [D].
- Site: `lotussquad.com/<braço>`, confirmado pelo usuário em 24/12/2026; só o IRISAC usa domínio próprio [D].

### Som

Os manuais não definem som. Mix em −14 LUFS e pico de −1 dBTP, trilha 18 a 25 dB abaixo da voz, com energia e virada no
corte da marca [D]. O usuário escolhe a trilha de ouvido [D]. Os andamentos por braço saem das trilhas do lote de
30/11, ainda não aplicados ao motor [P]. A batida `n` cai no quadro `round(n × 1800 / BPM)`.

O documento de animação só tem narração, música e `sonify`; **não tem faixa de efeitos** [C]. O efeito sugerido em
cada marca entra embutido na trilha ou espera esse recurso.

### Nunca, em nenhuma marca

Glitch como enfeite, mais de 3 trocas bruscas de luminância por segundo, sombra ou brilho com blur, laranja ou âmbar em
pílula, emoji em texto, pop em toda palavra, partícula sem sentido na história, tela real de cliente, promessa sem
processo, exclamação em série e gesto de outro braço.

## Ambientes

Cada marca tem um lugar, uma superfície que domina e objetos do seu ofício [D 21/12]. A superfície do motor é a prop
`surface` de `texture.brand-ground` ([`docs/index.html#animacao-catalogo`](../index.html#animacao-catalogo)). «Descanso» é a
superfície que alterna com a principal, para o olho não cansar. Todos os ambientes são cenas **em perspectiva**: objetos
sólidos sobre um plano, vistos por uma câmera que se move devagar. A perspectiva é [D 22/12: «Perspectiva»]; o ângulo e o
movimento de cada câmera, na tabela, são [P]. A mesa da Pixel (`scene.support-desk`), a bancada da Shiva Labs
(`scene.repair-bench`), a sala da AtomX (`scene.network-room`), o estúdio da Cygana (`scene.light-studio`), o balcão do
IRISAC (`scene.reception-counter`) e a mesa da Lotus (`scene.meeting-table`) estão no motor; como montar outra cena está em
[`elements-perspective.md`](../../skills/clipforge-animation-engine/references/elements-perspective.md).

| Marca | Lugar | Superfície que domina | Descanso | Câmera | Palavra-chave |
|---|---|---|---|---|---|
| Lotus | Mesa de encontro em losango | Quatro abas (vermelha, branca, cinza e clara) em volta do preto | Mesa preta inteira | Do alto, com giro lento em volta do centro | Rosa no preto |
| Pixel | Mesa do suporte | Vermelho `#BE1622`, com emendas a cada 216 px | Tapete `#141414` ou prancheta branca | Do alto, inclinada uns 45 a 55°; passa devagar de um lado ao outro | Bloco branco, letra vermelha |
| Cygana | Estúdio com um círculo de luz | Preto `#0A0A0A` | Dentro da luz: branco | Quase de frente, com as telas em pé no espaço; chega perto | Rosa no preto, vermelho no branco |
| AtomX | Sala técnica com rack | Cinza `#494949`, com canaletas em 45° | Rack quase preto ou planta `#DDDDDD` | De frente e um pouco de lado, para o rack mostrar a lateral; segue o cabo | Etiqueta de cabo branca |
| Shiva Labs | Bancada do laboratório | Cinza-claro `#DDDDDD`, tampo `#CFCFCF` | Manta `#1B1B1B`, peça bem de perto | Do alto e em diagonal; sobe e desce | Bloco preto de corte inclinado |
| IRISAC | Balcão de atendimento em curva | Três salas: preta, branca e rosa `#DA4A61` | A cor troca de sala em sala | Pouco acima do balcão, com o tampo à vista | Rosa no preto, pílula preta no rosa |

### Regras de todos os ambientes [D]

- **Desenho:** objeto com volume em perspectiva: a face de cima, a da frente e a do lado em três tons, um filete claro na
  borda de cima e sombra dura de uma cor só, que se afasta quando o objeto sobe. Cor chapada em cada face, sem degradê, sem
  brilho e sem foto. Objeto só de frente ou só de cima, sem espessura, não entra [P].
- **Câmera [P]:** um movimento lento por cena, com começo e fim suaves, sem tremer. O objeto do assunto fica inteiro no quadro o
  tempo todo.
- **Zonas:** título em x 70 a 880 e y 200 a 640; objeto principal de y 640 a 1110; legenda de y 1130 a 1230, sem texto por
  baixo. Abaixo de y 1380, só cenário.
- **Troca de superfície:** na troca de cena, por corte ou pelo gesto da marca. Nunca no meio da frase.
- **Texto num objeto:** segue a inclinação da face e tem 24 px no mínimo no quadro em que está mais longe; menor que isso,
  vira barra.
- **Vermelho da Pixel:** em peso no gancho e no fecho; no máximo duas cenas seguidas com mais da metade da tela vermelha [P].

### Objetos, luz e proibições [D]

| Marca | Objetos | Traço comum | Luz e sombra | Onde vai o vermelho (ou o rosa) | Proibido |
|---|---|---|---|---|---|
| Lotus | Mesa em losango, peça facetada, pasta do caso, faixa dobrada e um objeto emprestado de cada braço | Faceta e dobra | De cima; as bordas mudam de tom | Peça do centro e aba da Pixel | Superfície de um braço sozinha no quadro inteiro |
| Pixel | Teclado, HD de backup, mouse, caneca, headset, notebook, folha, crachá, bloco, pendrive, caneta, prancheta | Tudo em 90°, canto de 18 px | De cima e da esquerda; sombra `#8E0F18` | É a mesa; no descanso, só o item resolvido | Objeto torto, curva, rack, cabo comprido, tela como protagonista, azul |
| Cygana | Janela, celular, folha de rascunho, painel de código, recado, refletor, cursor, círculo de luz | Cada tela em dois estados: tracejada e pronta | Um refletor, borda dura | Botão da tela pronta e exceção no papel | Balão de conversa, peça física, cabo |
| AtomX | Patch panel, switch, organizador, plugue, tomada, ponto de Wi-Fi, câmera, testador, bobina, trena, planta, etiqueta | Canto em 45°, cabo grosso com cotovelo | De teto; sombra `#2B2B2B` | Um cabo só, com contorno branco | Mesa, teclado, tela de sistema, curva solta, segundo cabo vermelho |
| Shiva Labs | Cooler, bateria, memória, base do notebook, chave de fenda, pinça, espátula, pincel, lupa, bandeja de parafusos, pasta térmica, multímetro | Ferramenta em pé, peça com espessura, corte inclinado | Branca, de cima; sombra `#B4B4B4` | A peça do assunto; a ferramenta em uso pode acompanhar | Aparelho sem abrir, tela ligada, cabo de rede, símbolo religioso, tridente solto |
| IRISAC | Balão, balcão, campainha, cadeira, placa de porta, senha, relógio, calendário | Tudo redondo, com espessura embaixo | Geral e suave | Rosa no balcão ou na parede, nunca nos dois | Vermelho da Lotus, janela de sistema, celular, objeto de T.I. |

- **IRISAC fora da mesa da Lotus [P]:** as quatro abas são os braços da mesma família visual. Citado, ele entra pelo nome.
- **Tela real do IRISAC:** só em gravação, com «Demonstração • dados fictícios».
- **Para não misturar:** tela é da Cygana, balão é do IRISAC. Na AtomX o cabo faz cotovelo; na Pixel é curto e reto, entre
  dois aparelhos. Notebook na Pixel é inteiro e ligado; na Shiva, aberto para conserto e em diagonal.

### Contraste nas superfícies [C]

Mínimo de 4,5 para texto e 3 para texto grande e desenho.

| Par | Razão | Uso |
|---|---|---|
| Branco no vermelho; vermelho no branco | 6,3 | Título e palavra-chave da Pixel, logotipo |
| Cinza-claro no vermelho; vermelho no cinza-claro | 4,7 | Logotipo da Pixel e da Shiva |
| Preto no vermelho | 3,1 | Só pílula e objeto, nunca texto pequeno |
| Vermelho no tapete `#141414` | 2,9 | Só bloco com texto branco dentro |
| Branco no cinza `#494949` | 9,0 | Título da AtomX |
| Vermelho no cinza `#494949` | **1,4** | **Proibido** sem contorno branco (7 px de cada lado no cabo) |
| Preto no cinza-claro | 14,6 | Título da Shiva |
| Rosa `#EB7B88` no cinza-claro | **2,0** | **Proibido**, inclusive como pílula |
| Preto no rosa `#DA4A61` | 4,8 | Título na sala rosa do IRISAC |
| Branco no rosa `#DA4A61` | 4,1 | Só letra grande |

### Lugar do personagem [D]

O topo da cabeça fica em y 600, com título de até duas linhas. A legenda cruza o tronco: a mão que importa fica acima de
y 1110 ou abaixo de y 1250. O objeto na mão é maior que o real, para se ler no celular.
Na AtomX o personagem divide o quadro com o rack: a cabeça fica em y 900 e a legenda, na parede, entre a etiqueta e o rack.

| Marca | Centro (x) | Chão (y) | Na frente do corpo | Mão no objeto (x, y) | Área livre |
|---|---|---|---|---|---|
| Lotus | 620 | 1790 | Nada | Pasta do caso (372, 1010) | x 70 a 480, y 640 a 1100 |
| Pixel | 220 a 330 | 1670 a 1770 | Nada; em pé na mesa, abaixo do HD | Cabo do HD e, depois, a tela | Legenda ao lado da cintura, y 1380 |
| Cygana | 720 | 1716 | Nada | Borda do círculo (430, 1010) | x 70 a 560, y 600 a 1100 |
| AtomX | 820 | 1805 | Nada | Plugue (372, 850) | x 70 a 420, y 690 a 1010 |
| Shiva Labs | 250 a 350 | 1530 a 1580 | Nada; em pé na bancada, abaixo do notebook | Etiqueta da peça (527, 1177) e, depois, aponta a bateria | Legenda ao lado da cintura, y 1400 |
| IRISAC | 600 | 1700 | Balcão, a partir de y 1400 | Campainha (330, 1286) | x 70 a 440, y 640 a 1100 |

- **Personagem na cena:** é uma camada plana, sempre de frente para a câmera, com luz de borda, pés num ponto do chão e o
  tamanho que a perspectiva dá àquele ponto [P].
- **Legenda no post:** ao lado da cintura, y 1400 (1380 na mesa da Pixel) e tamanho 46 [D].
- **Legenda no anúncio:** logo abaixo do título, que cai para uns 74 [D]. Os dois alinhados em x 120, e o rosto acima de y 1248 [P].
- **Pixel e Shiva Labs:** o personagem fica pequeno, em pé no tampo, e a câmera da mesa só gira menos [D].
- **Lotus muda de câmera com personagem:** o losango fica em pé, atrás.
- **Personagem principal:** cada marca tem o seu [D].
- **Roupa:** nunca da cor da parede, senão a silhueta some. Um tom claro e um escuro acima da cintura, porque a mesa ou o
  balcão cobre as pernas [P].
- **Quando usar:** personagem quando há dúvida, reação ou conversa. Objeto sozinho quando o assunto é a peça, o cabo ou a tela [P].

## Lotus Squad: reunir

**Do manual.** «Tecnologia com propósito». Elegante, segura e próxima. Flor de lótus facetada em três vermelhos;
logotipo vertical é o principal; «LOTUS» em `#DDDDDD` e «SQUAD» em vermelho no fundo escuro. Título até 120 px. [M]

**Proposta.**

- **Gesto:** partes que chegam das bordas e formam um conjunto. Nunca mostre a flor se montando.
- **Ritmo:** o mais calmo da família; de 60 a 90 q por ideia. Saída: as partes recuam 40 px e somem em 8 q.
- **Na superfície escura:** brilho no canto inferior direito, que chega mais perto do centro na cena da solução.
- **Texto cinético:** pilha de palavras que se alinha pelo meio. **Números:** só datas da trajetória, que estão no manual.
- **Ícones:** um por braço, do mesmo tamanho (não use os símbolos como ícones soltos). Cantos dos cards: 24 px.
- **Fecho:** logotipo vertical, assinatura e `lotussquad.com`. **Som:** pad quente, 96 a 104 BPM.
- **Nunca:** falar por um braço só, usar o azul `problem` antigo, competir com o gesto de um braço.

## Pixel: encaixar

**Do manual.** «Pequenos detalhes, grandes soluções». Clara, prestativa, organizada; mostra o próximo passo, com
processo, prazo e registro. «P» em bloco que serve de ícone. Só existe logotipo horizontal. Sobretítulo do exemplo:
«SUPORTE DE T.I.». [M]

**Proposta.**

- **Gesto:** tudo mora na grade de 72 px e se move uma célula, na horizontal ou na vertical. Para em cheio, sem passar.
- **Ritmo:** regular, em passos iguais de 45 a 60 q; o quadro fica mais arrumado a cada passo. Saída: 6 q, uma célula.
- **Na superfície escura:** a grade é visível e uma célula por vez acende (branco a 6%) onde o próximo item vai entrar.
- **Texto cinético:** a palavra troca na vertical, como um painel que vira. **Números:** cards iguais, em colunas.
- **Vermelho:** bloco cheio que marca o passo atual. **Ícones:** cantos retos; cards com canto de 18 px.
- **Fecho:** logotipo horizontal todo vermelho, 72 px. **Som:** 108 BPM, com clique curto no encaixe.
- **Nunca:** diagonal, curva, rotação, mola com overshoot, tela azul como cor, tecniquês.

## Cygana: abrir o olho

**Do manual.** «Chega de adivinhações». Criativa, direta, segura; ideia com imagem e exemplo; dor, solução e prazo.
Olho estilizado: visão e clareza. Área de proteção: o círculo central do olho. Sobretítulo: «SOFTWARE HOUSE». [M]

**Proposta.**

- **Gesto:** revelar. Uma máscara circular ou em amêndoa abre a partir do ponto que importa e mostra o que já
  estava lá. O conteúdo não anda.
- **Ritmo:** espera e abertura: 20 a 30 q de dúvida, 16 q abrindo, 45 q ou mais para olhar. Saída: a máscara fecha em 10 q.
- **Na superfície escura:** brilho atrás do foco, fora do texto. **Vermelho:** contorno do foco (5 px) e botão da interface desenhada.
- **Texto cinético:** letras embaralhadas que assentam na resposta (a adivinhação que acaba). Uma vez por vídeo.
- **Números:** poucos; prefira antes e depois da mesma tela de demonstração. **Ícones:** pontas redondas; cards com 28 px.
- **Fecho:** logotipo todo vermelho. **Som:** cerca de 90 BPM com piano elétrico, sem ficar apagado.
- **Nunca:** animar o logotipo, usar o símbolo como máscara, deslizar blocos em grade, prometer prazo ou conversão.

## AtomX: percorrer

**Do manual.** «O X da questão». Precisa, caprichosa, confiável; metros, pontos e velocidades reais; acabamento também
é entrega. «X» de duas órbitas entrelaçadas: conexão e movimento. Sobretítulo: «INFRAESTRUTURA DE T.I.». [M]

**Proposta.**

- **Gesto:** uma linha sai de um ponto, faz cotovelos de 45° e chega a outro; o que ela toca acende. A linha guia o
  olho de uma informação para a próxima.
- **Ritmo:** contínuo. Linha a 36 px/q, velocidade constante; elementos ligados a ela em 20 q; o texto entra em 10 q,
  já legível. Saída: a linha recolhe pela origem em 12 q.
- **Na superfície escura:** grade comum mais 2 ou 3 trajetos de linha a 6%. Nunca desenhe o X das órbitas como textura.
- **Vermelho:** é a linha ativa (6 px) e o nó de chegada. Linha inativa em `gray600`. **Números:** com unidade, medidos,
  e o contador para quando a linha chega.
- **Texto cinético:** sigla que abre no termo por extenso. **Ícones:** traço com nós redondos; cards com 20 px.
- **Fecho:** a linha termina no lugar do logotipo, some, e o logotipo corta. **Som:** 116 BPM, minimalista; um toque por nó.
- **Nunca:** cabo solto ou embolado na solução, curva orgânica (é do IRISAC), número estimado, tremor.

## Shiva Labs: golpe preciso

**Do manual.** «Cuidado dos deuses». Transparente, ágil, cuidadosa; diz o que tem, quanto custa e quanto leva; explica
o defeito sem assustar. Tridente: força e precisão. Sobretítulo: «LABORATÓRIO DE REPAROS». [M]

**Proposta.**

- **Gesto:** movimento vertical curto, em 7 q, seguido de imobilidade. O que vem em grupo vem em três tempos (0, 3 e 6 q).
  Peças se separam e voltam ao lugar certo.
- **Ritmo:** contraste de rápido e parado: golpe, depois 40 q ou mais sem nada mexer além da foto. Saída: 4 q.
- **Na superfície escura:** o mais escuro da família, com brilho pequeno e uma luz de bancada: gradiente branco a 5% vindo do alto.
- **Vermelho:** etiqueta da peça e o anel no ponto do defeito. **Texto cinético:** letras soltas que se montam.
- **Números:** valor, prazo e temperatura só com medida ou orçamento real. **Ícones:** pontas em ângulo; cards com 18 px.
- **Fecho:** `logo-vertical-red.svg`, 200 px. **Som:** 102 BPM com groove; impacto seco e baixo no golpe.
- **Nunca:** tremor de câmera, faísca, raio, caveira ou susto; tridente como arma ou cursor; nada ligado a pirataria [D].

## IRISAC: convergir

**Do manual.** «Conecte você ao seu cliente.» Direto, prático, humano; frases curtas, resultado antes da tecnologia. Duas
linhas que se cruzam e formam uma íris, com a estrela de quatro pontas, o cliente, no centro. Não usa o vermelho nem os
cinzas da Lotus. Nome em caixa alta e no masculino. [M]

| Token | Cor [M] | Papel | Contraste [C] |
|---|---|---|---|
| `bg` / `fg` | `#0A0A0A` / `#FFFFFF` | Fundo e título | 19,8 |
| `lightGray` | `#D6D6DA` | Texto corrido | 13,7 |
| `muted` | `#A3A3A8` | Rodapé, aviso | 7,9 |
| `gray600` | `#6E6E74` | Linha e inativo, não texto (`#8C8C92`, 5,9, serve) | 3,9 |
| `graphite` | `#131314` | Superfície | — |
| `accent` | `#DA4A61` Rosa IRISAC | Botão, brilho. Branco em cima só em título ou botão | 4,8; branco 4,1 |
| `accentDeep` | `#C63651` Rosa Profundo | Pílula da legenda na solução, com branco | branco 5,2 |
| `accentHi`, `problem` | `#F07A8D` Rosa Destaque | Palavra-chave; pílula do problema com `#0A0A0A` | 7,4 |
| `accentLight` | `#FF8FA3` Rosa Claro | Fim do degradê | 9,2 |
| `online` | `#4FD18B` Verde Online | Só status, botão do WhatsApp e confirmação desenhados | 10,2 |

- **Tipografia [M]:** Urbanist; título Bold 700, 72 a 120 px, sem degradê, só a palavra-chave em rosa; sobretítulo Bold em
  caixa alta marcado pela estrela, não por traço. No motor, os mínimos da parte comum.
- **Fundo [M]:** curvas finas que se cruzam, em branco a 6 a 8%, **no lugar da grade**; brilho rosa longe do texto.
- **Degradê [M]:** `#DA4A61` → `#FF8FA3`, da esquerda para a direita, só na estrela e em detalhe pequeno.
- **Cards [M]:** borda branca a 10%, cantos de 10 a 22 px. **Logotipo [M]:** branco no fundo escuro, vertical é o principal;
  mínimos de 72 px na vertical, 28 px na horizontal e 24 px no símbolo; proteção igual à altura da estrela.

**Proposta.**

- **Gesto:** duas coisas vêm de lados opostos, em curva suave, e se encontram no meio: cliente e empresa, mensagem e
  resposta, canais e um painel.
- **Ritmo:** de conversa: um lado, 8 a 12 q, o outro. 45 a 75 q por ideia. Saída: 9 q, cada lado volta para o seu.
- **Curvas do fundo:** aproximam-se até 80 px do cruzamento ao longo da cena. A estrela marca só o item atual.
- **Texto cinético:** frase fixa com uma palavra que troca. **Números:** tempo de espera e fila, com «Demonstração • dados
  fictícios» quando for o caso. **Ícones:** redondos, balão de conversa; cards com 22 px.
- **Fecho:** logotipo vertical branco, 200 px, `irisac.com.br`. **Som:** 100 a 110 BPM, leve; dois tons, pergunta e resposta.
- **Nunca:** vermelho, flor ou grade da Lotus; verde como cor de marca; estrela girando ou em chuva; jargão.

## Ligação com o motor

### Antes dos elementos (fase 0)

1. **Gesto por marca no runtime.** `flow.handoff`, `ui.cta-end-card`, `text.number-badge` e `label.speed-badge` importam
   `pixel.motion` direto; o runtime não entrega o movimento da marca. Copie os valores de hoje para uma constante
   desses elementos publicados (os quadros não mudam) e crie o acesso ao `motion` da marca do documento. Só então
   mude `pixel.motion`. Sem isso, todos os braços se movem igual.
2. **Kits `cygana`, `atomx`, `shiva-labs` e `irisac`**, com guia, a partir dos `brand.json`. Não publique `data.*` neles:
   um template de dados que peça esses tokens falha de forma clara.
3. **Pixel e Lotus sem mudar peça aprovada.** `accentDeep`, `accentLight` e `problem` têm valores fora do manual, mas
   peças aprovadas e documentos já salvos podem usá-los. Mantenha os três e acrescente `facet` (`#AC151F`) e
   `problemInk`; peça nova usa `facet` e `accentHi`. Separe `lotus.motion` de `pixel.motion`.
4. **Fundo da marca** (`texture.brand-ground`, novo): `pattern` `grid`, `paths` ou `curves`; brilho com canto, raio, alfa e
   deriva. Substitui o PNG de fundo e o `MeshGradient`, que nenhum manual comporta.
5. **Logotipo e fecho** (`brand.sign-off`, novo): o projeto não aceita SVG como asset, só JPEG, PNG e WebP. O elemento
   desenha o vetor do kit, sem prop de cor, opacidade ou rotação.

### Elementos por marca

Os nomes de prop são da frente do motor; aqui ficam os valores.

| Marca | Elemento (fase) | Peça típica | Parâmetros |
|---|---|---|---|
| Lotus | `KineticWordStack` (A) | «Um parceiro só» | 3 palavras, das bordas, 120 px de percurso, stagger 4 |
| Lotus | `TimelineScroll` (B) | Trajetória 2020, 2022, 2024, 2026 | 4 marcos, parada de 60 q, rolagem de 15 q, manual como fonte |
| Pixel | `WordRotate` (A) | «A gente cuida do seu ___» | 4 palavras, 30 q cada, troca vertical de 72 px em 6 q |
| Pixel | `StatCard` (B) | Chamado aberto e registrado, na prancheta | canto 18, entra uma célula, 9 q; até 3 cards iguais, stagger 3 |
| Pixel | `TimelineScroll` (B) | Do chamado ao relatório | 4 etapas, parada de 45 q, rolagem de 9 q, etapa atual em bloco `accent` |
| Pixel | `ProgressRing` (B) | «Você já testou seu backup?» | anel de 12 px, em passos por item conferido, não contínuo |
| Cygana | `CharScramble` (A) | Gancho «Chega de adivinhações» | até 14 caracteres por linha, troca a cada 3 q, assenta uma letra a cada 2 q |
| Cygana | `ClipWipe` circular (E) | Site antigo e novo | do ponto de foco, 16 q, borda nítida, contorno `accent` de 5 px |
| Cygana | `MarkerHighlight` (A) | «Antes de automatizar, desenhe a exceção» | faixa `accent` com texto branco, 12 q, uma por cena |
| Cygana | `SplitScreen`, `WindowFrame` (D) | Antes e depois da demonstração | divisa de 6 px que anda em 16 q; navegador, canto 28 |
| Cygana | legenda `window` (G) | Explicação de sistema | palavra-chave em `accentHi` |
| AtomX | `ClipWipe` em faixa (E) | «Mudou o layout?», planta antes e depois | faixa a 45°, 20 q, atrás da linha |
| AtomX | `CounterWithMetric` (B) | Metros de cabo, pontos, Mb/s | 24 q, para com a linha, unidade a 60% do tamanho |
| AtomX | `BarReveal` (B) | Sinal medido por ambiente | barras horizontais, 24 q, stagger 4, uma em `accentHi` |
| AtomX | `ProgressRing` (B) | Pontos certificados | um arco por ponto, stagger 4 |
| AtomX | `AcronymReveal` (A) | CFTV: circuito fechado de televisão | sigla 160 px, 20 q, letras ligadas por linha |
| Shiva | `PerLetterScatter` (A) | «Você sabe o nome dessa peça?» | até 160 px e 25°, monta em 18 q, três grupos |
| Shiva | `KineticWordStack` (A) | Tela, teclado, bateria | uma palavra por golpe: 0, 3 e 6 q |
| Shiva | `ZoomPulse` (E) | Aproximar do defeito | 1,00 → 1,08 → 1,00 em 8 q, no máximo dois por vídeo |
| Shiva | `PaperCutout` (D) | Nome e função de cada peça | borda branca de 8 px, sombra dura de 10 px; PNG com alfa aprovado |
| Shiva | `CounterWithMetric` (B) | «O notebook esquenta só na cama?» | temperatura medida, 12 q |
| Shiva | `Particles` (F) | Higienização | até 60, `lightGray` a 35%, do cooler para fora; some na limpeza |
| IRISAC | `SplitScreen` (D) | Cliente e equipe na mesma conversa | 50/50; a divisa some em 14 q no encontro |
| IRISAC | `StatCard` (B) | «Quem responde no sábado?», fila e espera, em balões | canto 22, dados fictícios identificados |
| IRISAC | `WordRotate` (A) | «Um só painel para ___» | 3 palavras, 36 q cada, troca de 48 px em 8 q, palavra em `accentHi` |
| IRISAC | `TitlePopScale` (A) | Primeiro «oi» do cliente | 0,9 → 1 com a mola da marca, balão inteiro |
| IRISAC | legenda `phrase` (G) | Esquete e diálogo | 2 a 4 palavras, branco, sem pílula |

Já existem e servem hoje: `diagram.line-draw` e `diagram.flowchart` (AtomX), `ui.device-mock` (Cygana),
`diagram.hand-annotation` e `label.leader-line` (Shiva), `flow.handoff` (Lotus). Cuidado com o amarelo `#FFD60A`: é
o padrão de `ui.cta-end-card` (com texto preto, a pílula âmbar vetada) e das legendas `punch` e `minimal`, onde se troca
pela cor da marca; em `curiosity.scene` v1 ele está fixo no código do selo e do CTA, então não use esses dois nos braços.

### Ordem de implementação

1. **Fase 0** (acima) e o teste de aceite dos retângulos. Sem ela todos se movem igual.
2. **A:** `splitGlyphs`, `WordRotate`, `KineticWordStack`, `CharScramble`, `PerLetterScatter`, `MarkerHighlight`.
3. **E:** `ClipWipe` (círculo e faixa) e `ZoomPulse`. Com A e E, Cygana, AtomX e Shiva já têm gesto próprio.
4. **D:** `WindowFrame` (Cygana) e `SplitScreen`.
5. **B:** `CounterWithMetric`, `StatCard`, `ProgressRing`, `BarReveal`, `TimelineScroll`.
6. **G:** `phrase` e `window`.
7. **Restante:** `AcronymReveal`, `TitlePopScale`, `PaperCutout` (espera PNG aprovado), `Particles`.
8. **H**, um por peça aprovada: tipografia cinética (todas), palavras até a sigla (AtomX), produto com tipografia
   cinética (Cygana, IRISAC), tela dividida com contador (AtomX), corte anotado (Shiva).

Peça de demonstração sugerida por marca, 10 a 15 s cada: Lotus, trajetória; Pixel, do chamado ao relatório; Cygana,
«Chega de adivinhações»; AtomX, da sala ao rack; Shiva, nome da peça; IRISAC, cliente e equipe.

### Elementos que nenhuma marca usa

| Elemento (fase) | Por quê |
|---|---|
| `BarChartRace`, `MirroredRankBars` (B) | Nenhum braço tem série de ranking com fonte |
| `FormulaBlock` (C) e demonstração matemática (H) | Fora da pauta e do tom «sem tecniquês» |
| `Letterbox` (D), `FilmDamage` (F) | Linguagem de cinema e de filme velho; o manual é limpo e preciso |
| `ZoomBlurPunch` (E) | Rastro sem informação; o `ZoomPulse` resolve |
| `MeshGradient` (F) e flat (H) | A superfície é chapada, com grade, trajetos ou curvas; degradê do IRISAC só em detalhe |
| Faixa de manchete (H) | O `TitleBand` atual basta |
| `LottieLayer` (I) | Tudo que as marcas pedem é desenhado em SVG |
| Transições entre cenas (J) | Corte seco é o padrão; `ClipWipe` cobre o resto |
| `Globe` (K) | Nenhuma pauta global |
| `SeamlessLoop` (L) | Só depois: serve ao orgânico sem fecho, quando uma peça pedir |
| Tipografia 3D (M) | Efeito fora do estilo dos manuais |

## Divergências entre o manual e o ClipForge

| Onde | Hoje | Manual ou decisão | O que fazer |
|---|---|---|---|
| Fundo e proporção de cor nas animações | Vermelho, cinza, claro e rosa como superfície | Fundo escuro, 60/25/15 [M]; exceção decidida em 21/12 [D] | Só nas animações; o manual vale no resto |
| `animation/src/brand/pixel.ts` (e `lotus.ts`) | `accentDeep` `#A2131D`, `accentLight` `#F1A3AC`, `problem` `#0078D7` | `#AC151F` e `#EB7B88` [M/D 21/12] | Item 3 da fase 0 |
| `pixel.guide.ts` | «O manual da Pixel não define tom de voz» | Define: clara, prestativa, organizada [M] | Corrigir o guia |
| `lotus.guide.ts` | Fase do problema em `gray600` com branco | Rosa Destaque com preto nos kits [D 21/12] | Usuário confirma se vale para a Lotus |
| Guias `pixel` e `lotus` | Caveat e JetBrains Mono como fontes do kit | Exo 2 em todo texto [M] | Só dentro de interface desenhada |
| `ui.cta-end-card`, `curiosity.scene` | `#FFD60A` com texto preto (na cena, fixo no código) | Âmbar com texto escuro vetado [D] | Cor da marca na peça; token da marca na v2 dos dois |
| `brands/atomx`, `brands/cygana` | Só a vertical colorida | Horizontal toda vermelha é a preferida [M] | Extrair do manual |
| `brands/shiva-labs`, `brands/irisac` | Sem a horizontal | Existe no manual [M] | Extrair do manual |
| Lotus Squad | Sem pasta de kit nem logotipo no repositório | «LOGO LOTUS SQUAD VETOR 2027» [M] | Usuário fornece o arquivo |
| Anúncio com apresentador | Logotipo com glitch no momento da marca | Manual proíbe efeito no logotipo; padrão aprovado em vídeo [D] | Fica no anúncio; não entra no motor |
| Anúncio com apresentador | Título em Exo 2 800 | SemiBold 600 [M] | Usuário decide se unifica |
| `padrao-lotus.md` (carrossel) | Inclui o IRISAC em traço, pílula vermelha e grade | Estrela, rosa e curvas [M] | Abrir exceção para o IRISAC |
| Kits do anúncio | Rosa com preto: 7,6 em AtomX e Shiva Labs, 7,3 em Cygana e Pixel | 7,28 calculado [C] | Usar 7,3 |
