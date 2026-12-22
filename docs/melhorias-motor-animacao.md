# Melhorias do Motor de animação

Plano de implementação a partir da pesquisa sobre as duas pendências do motor que não dependem
do usuário (`docs/pendencias.md`, seção «Motor de animação», «Sem depender do usuário»): o
catálogo sob demanda (fases A a H) e os extras (fases I a M). O contrato e as regras de hoje
estão em `docs/index.html#motor-animacao` (e nas `#animacao-*`); o uso, nas Skills
`clipforge-animation-engine` e `clipforge-animation-composer`.
As decisões que ainda faltam estão no fim.

## O que a pesquisa concluiu

O motor já tem o que o catálogo restante precisa:

- `random(seed)` puro (`time/random.ts`), `spring`, `interpolate`, `sequence`;
- o `seek` que posiciona tudo pelo quadro e o adaptador WAAPI;
- canvas 2D desenhado em `useLayoutEffect` como função pura de `(seed, quadro)` (o `Grain`);
- vídeo em quadros pré-extraídos pelo FFmpeg, sem decodificar no Chromium;
- `d3-geo` e `world-atlas` no pacote (mapas);
- fontes locais com SHA-256 na entrada do renderer;
- `npm run new` (scaffold), a suíte dourada (cada quadro em duas ordens de seek, mais a ordem de
  decodificação das imagens), o lint de determinismo e o lint de layout.

Por isso **quase tudo do catálogo é trabalho de elemento**: manifesto novo na versão 1, sem mexer
em contrato. As três coisas que de fato mexem em contrato ou no renderer são:

| Item | Por que mexe |
|---|---|
| `LottieLayer` | O documento só conhece assets `image` e `video`; um asset `lottie` é um tipo novo (documento, entrada do renderer, validadores TS e C#). |
| Transição entre cenas | `transition.kind` só aceita `cut`; qualquer outra exige sobreposição de cenas, que o plano de quadros (`render/lib/plan.mjs`) não tem. |
| WebGL | A suíte dourada roda em software (SwiftShader) e o render real na RX: o hash de um quadro WebGL não é comparável entre as duas. |

### Regras que valem para todas as fases

- **Um quadro é função pura de `(composição, quadro)`.** Nada de simulação quadro a quadro:
  partículas, dispersão e embaralhado usam posição em forma fechada, `p(i, t) = f(random(seed, i), t)`.
- **Sem blur de sombra ou brilho** (a regra do `#animacao-pacote`: a rasterização depende do
  histórico). Efeito que parece blur sai de camadas empilhadas ou de canvas 2D por pixel.
- **Nada baixado em runtime.** Dependência nova entra no `package.json` com versão exata, no
  bundle, com licença em `THIRD_PARTY_NOTICES.md` e pesos ou fontes com SHA-256. Instalar é
  decisão do usuário (ver «Decisões»); a pesquisa não instalou nada.
- **Cada elemento nasce de uma história real** (regra do `#animacao-catalogo`). A fase descreve
  a máquina comum e o desenho de cada elemento; a implementação de um elemento só começa
  quando uma peça o pede, e o exemplo da fase vira a peça de demonstração dela.
- **Checklist de todo elemento novo:** `npm run new -- element <grupo>.<nome>`; manifesto v1 com
  `maxChars`/`maxLines` nas props de texto; marcas `textMark()` para o lint; exemplo em
  `examples/`; suíte dourada nova; `npm run lint:determinism`; teste do elemento no seek fora de
  ordem; passada do lint de layout no exemplo; uma linha em `#animacao-catalogo`; referência da
  Skill (`elements-*.md`); `CHANGELOG` e versão da Skill; `scripts/check_skills.py`.

## Fases

### Fase A: texto cinético

Elementos: `KineticWordStack`, `WordRotate`, `CharScramble`, `PerLetterScatter`, `TitlePopScale`,
`AcronymReveal` e `MarkerHighlight`.

**Solução escolhida.** Uma função comum `splitGlyphs(text)` em `elements/text/shared/` que
divide em palavras e grafemas (`Intl.Segmenter`, para acentos e emoji de pt-BR), e cada elemento
compõe `interpolate`/`spring` por peça:

| Elemento | Como é feito |
|---|---|
| `CharScramble` | O caractere mostrado no quadro `f` é `charset[floor(random(seed+i+f_passo) * n)]`, onde `f_passo` é o quadro quantizado (troca a cada 2 ou 3 quadros, para ler como efeito e não como ruído); cada letra «assenta» no seu quadro. Sem espaço, os caracteres embaralhados são medidos com largura fixa (fonte mono ou `font-variant-numeric`), para o texto não balançar. |
| `PerLetterScatter` | Cada letra parte de um deslocamento e rotação vindos de `random(seed, i)` e chega por `spring`. Posição em forma fechada. |
| `KineticWordStack` | Palavras empilhadas, cada uma no tamanho que enche a largura (cálculo no `layout.ts`, medido uma vez com a fonte carregada). Entrada por palavra da narração (índices de `words[]`), como a legenda `punch`. |
| `WordRotate` | Troca a palavra de uma frase fixa («isso é ___») com `interpolate` de opacidade e y; a largura da caixa é a da maior palavra, para o resto da frase não andar. |
| `TitlePopScale` | `spring` de escala com overshoot limitado e texto sem blur. |
| `AcronymReveal` | Letras da sigla em destaque que sobem e se acoplam às palavras por extenso; usa a mesma medição do `KineticWordStack`. |
| `MarkerHighlight` | Faixa de marca-texto desenhada em SVG (`stroke-dashoffset`, como o `LineDraw`) atrás da palavra; o desenho tem leve irregularidade fixa, vinda de `random(seed)`. |

**Por que não** um motor de texto por canvas ou uma biblioteca de animação de texto: o texto
em DOM é o que o lint mede (área segura, contraste, estouro), e uma biblioteca com relógio
próprio (GSAP `SplitText`) precisaria de adaptador seekable e de uma licença revista.

- Arquivos: `animation/src/elements/text/`, `catalog/entries.ts`, `catalog/components.ts`,
  `examples/`, `tests/`, `tests/golden/run.ts`, `references/elements-media.md` ou um
  `elements-text.md` novo da Skill, `#animacao-catalogo`.
- Testes: puros (a sequência de `CharScramble` para uma semente e um quadro; o assentamento no
  quadro certo), dourado em duas ordens de seek, lint de layout (nenhuma largura que estoure a
  área segura com 20 caracteres a mais).
- Contrato: não muda.
- Dependências: nenhuma.
- Esforço: 1 a 1,5 dia a máquina comum e dois elementos; meio dia por elemento depois.

### Fase B: gráficos de dados

Elementos: `BarReveal`, `BarChartRace`, `ProgressRing`, `StatCard`, `CounterWithMetric`,
`MirroredRankBars` e `TimelineScroll`.

**Solução escolhida.** Reaproveitar `data[]` (séries com fonte), `NumberTicker`, `format.ts` e
`SourceFootnote`; nenhum número solto na prop, como já vale para o DataSound e os Mapas.

- `BarChartRace`: o rank de cada barra é **interpolado**, não ordenado a cada quadro. Calcula-se
  a posição discreta por passo da série e a barra desliza com `spring` ou `interpolate` entre as
  posições, com uma pequena janela de quadros para o cruzamento. Assim a posição no quadro `f`
  depende só de `f` e dos dados, e a ordem não pula.
- `BarReveal`, `ProgressRing` e `MirroredRankBars` são geometria SVG com `interpolate`; o anel usa
  `stroke-dasharray` (sem blur).
- `StatCard` e `CounterWithMetric` compõem `NumberTicker` com rótulo e unidade; o formato (milhar,
  porcentagem, moeda) vem do `format.ts` em pt-BR e em inglês.
- `TimelineScroll`: câmera que rola uma linha do tempo; o deslocamento é `interpolate` sobre o
  quadro.

- Arquivos: `animation/src/elements/data/`, `elements-data.md` da Skill, exemplo com série real
  com fonte (a peça DataSound com dados reais, que depende do usuário, serve de primeiro caso).
- Testes: ordem de ranking nos pontos de cruzamento, número arredondado no último quadro igual
  ao dado, dourado, lint de contraste com a paleta de cada marca.
- Contrato: não muda.
- Dependências: nenhuma de código; a série real depende do usuário.
- Esforço: 2 dias (`BarChartRace` é o difícil; os outros, meio dia cada).

### Fase C: `FormulaBlock` (fórmula com KaTeX local)

**O que as pessoas fazem.** O KaTeX gera HTML idêntico em qualquer ambiente
(`renderToString`, sem JavaScript no cliente), mas precisa do CSS e das fontes dele; o Remotion
e o Manim fazem o mesmo para fórmulas animadas.

| Opção | Trade-off |
|---|---|
| 1. `katex.renderToString` dentro do runtime, no bundle, com as fontes KaTeX como fontes locais com SHA-256 | Determinístico, o lint mede o texto como DOM, o bundle cresce algumas centenas de KB. É a recomendada. |
| 2. Renderizar a fórmula antes, em Node, e guardar o HTML no documento | Bundle menor, mas o HTML entra no documento (tamanho, validação de conteúdo, `trust`). |
| 3. MathJax em SVG | Pesado, com ciclo de vida assíncrono; descartado. |

**Solução escolhida.** Opção 1, com `trust: false`, `throwOnError: true` (erro de TeX é erro de
validação, não texto vermelho no vídeo) e uma **lista fechada de macros**. A animação passo a
passo (destacar um termo, revelar a igualdade por partes) usa `\htmlClass` com `trust` restrito a
essa macro, ou separa a fórmula em `terms[]` renderizados em sequência; o segundo é mais simples
de validar e é o recomendado.

- Arquivos: `animation/src/elements/text/formula/`, `animation/fonts/katex/` com `OFL.txt` e
  SHA-256, `package.json`, `THIRD_PARTY_NOTICES.md`, o carregamento de fontes do runtime, o
  `#animacao-pacote` (dependência nova).
- Testes: `terms[]` renderizados iguais em duas ordens; TeX inválido recusado na validação;
  nenhuma requisição fora de `allowedRoots` (o guarda do renderer já falha em qualquer uma).
- Contrato: não muda (fontes entram pelo mesmo `fonts[]`).
- Dependências: `katex` e as fontes, **com o OK do usuário** (instalar e baixar).
- Esforço: 1 a 1,5 dia.

### Fase D: molduras e layouts

Elementos: `WindowFrame`, `SplitScreen`, `Letterbox`, `PaperCutout`.

**Solução escolhida.** São contêineres de camada: recebem `children` (outras camadas ou uma
cena de template) e desenham moldura, divisão ou máscara.

- `WindowFrame`: moldura de janela de desktop (a que a legenda `window` da fase G usa); o
  `DeviceMock` já cobre celular e notebook, então reaproveita os mesmos tokens de traço e raio.
- `SplitScreen`: divide o quadro em duas áreas com `clip-path` (borda nítida, sem blur); a divisão
  anima por `interpolate`. A faixa entre as áreas conta como «margem» para o lint de área segura.
- `Letterbox`: barras que entram e saem; a área útil que ela deixa é lida pelo lint.
- `PaperCutout`: recorte com borda branca irregular e sombra **dura** (blur 0, a regra do pacote)
  sobre uma imagem recortada; o recorte vem de um PNG com alfa que o usuário aprovou (nunca o
  contorno calculado em runtime).

**Atenção.** Contêiner de camada pede que o documento aceite camada dentro de camada (hoje a
camada é plana, a conferir em `validate/document.ts` antes de começar). Se não aceitar, a
moldura vira uma prop `content` que aponta para um id de camada, que não muda o contrato.

- Arquivos: `animation/src/elements/ui/` e `layout/`, o validador se a camada não aninhar.
- Testes: dourado, lint com o conteúdo dentro da moldura (a área segura é do quadro, não da
  moldura).
- Contrato: não muda, **a menos** que o aninhamento exija (ver «Decisões»).
- Dependências: nenhuma.
- Esforço: 1,5 dia.

### Fase E: câmera e cortes dentro da cena

Elementos: `ClipWipe`, `ZoomBlurPunch` e `ZoomPulse`.

**O problema.** São o que as pessoas chamam de «transição», mas dentro de uma cena ou de uma
camada, sem sobreposição de cenas, e por isso não mexem no contrato (isso fica para a fase J).

| Elemento | Solução |
|---|---|
| `ClipWipe` | `clip-path` animado que revela uma camada (círculo, faixa diagonal); borda nítida, anti-serrilhado do próprio Chromium. |
| `ZoomPulse` | Escala do conteúdo por `spring` curto, com retorno; uma camada que envolve outra. |
| `ZoomBlurPunch` | Zoom rápido com rastro. **Sem `filter: blur`** (histórico de quadro): o rastro é a média de `N` cópias (6 a 8) do conteúdo em escalas entre `s0` e `s1`, cada uma com opacidade `1/N`, em camadas empilhadas. É determinístico e o custo é `N` vezes o desenho do trecho, que dura 6 a 10 quadros. |

A primeira coisa a fazer é **medir** se `filter: blur()` do Chromium, sem sombra, repete o hash
em duas ordens de seek: se repetir, o rastro por cópias é desnecessário. A suíte dourada dá a
resposta em minutos.

- Arquivos: `animation/src/elements/motion/` (grupo novo), exemplo sobre B-roll.
- Testes: dourado nas duas ordens; o lint de flash (WCAG 2.3.1) no soco de zoom, que muda a luminância
  rápido.
- Contrato: não muda.
- Dependências: nenhuma.
- Esforço: 1 dia.

### Fase F: fundos e textura (`MeshGradient`, `Particles`, `FilmDamage`)

| Elemento | Solução escolhida | Alternativa descartada |
|---|---|---|
| `MeshGradient` | Canvas 2D de baixa resolução (por exemplo 54 × 96) onde cada pixel é a soma ponderada de `k` pontos de cor que se movem em órbitas de `sin/cos` do quadro; a tela é ampliada com suavização. Determinístico, barato, sem WebGL. | CSS com vários `radial-gradient` em camadas (também serve para 3 ou 4 pontos; ruim com mais); WebGL (fase J). |
| `Particles` | Posição em forma fechada: `x = x0 + v·t`, com `x0`, `v` e fase de `random(seed, i)`, e volta por módulo para o campo (sem simulação). Desenhadas num canvas 2D, como o `Grain`. | Simulação por passos: o quadro dependeria do histórico. |
| `FilmDamage` | Poeira, riscos e flicker de luminância sorteados por `random(seed, quadro)` num canvas 2D, com `mix-blend-mode` fixo. A frequência do flicker é limitada para o lint de flash passar. | Vídeo de textura de terceiros (licença e peso). |

- Arquivos: `animation/src/elements/texture/` (o `Grain` é o modelo).
- Testes: dourado nas duas ordens; o `MeshGradient` e as partículas sem banda visível (checar a
  amostra do quadro); lint de contraste do texto sobre o fundo.
- Contrato: não muda.
- Dependências: nenhuma.
- Esforço: 1,5 dia.

### Fase G: legendas `phrase` e `window`

**Solução escolhida.** Dois modos novos no `Caption` já existente. Os dois usam as palavras da
transcrição, as palavras-chave por índice e o agrupamento em `chunks.ts`.

- `phrase`: blocos de 2 a 4 palavras em branco, sem destaque; a regra de troca de bloco já está
  em `chunks.ts` (pausa, pontuação, limite de caracteres).
- `window`: o bloco dentro de um `WindowFrame` (fase D), com palavras-chave coloridas; por isso
  vem **depois da D**.

Uma versão publicada de elemento é imutável (`#animacao-catalogo`): como o enum `mode` do
`text.caption` ganha valores, a regra pede `version + 1`.

- Arquivos: `elements/text/caption/` (`manifest.ts`, `layout.ts`, `CaptionView.tsx`),
  `captions.md` da Skill, a tabela de modos de `#animacao-legendas`.
- Testes: `caption-modes` ganha dois modos nos quadros dourados; uma peça já aprovada que usa
  `text.caption` v1 não muda de hash (o teste de compatibilidade fica).
- Contrato: o manifesto muda de versão do elemento; o documento, não.
- Dependências: D para o `window`.
- Esforço: 1 dia.

### Fase H: templates de segunda prioridade

São oito: tipografia cinética, flat, demonstração matemática, tela dividida com contador, faixa
de manchete, palavras empilhadas até a sigla, produto com tipografia cinética e corte anotado.

**Solução escolhida.** Não há fase de código «dos oito»: cada um é um template montado com os
elementos das fases A a G, e nasce na peça que o pede. O que a fase entrega é a ordem e o que
cada um exige:

| Template | Elementos de que depende |
|---|---|
| Tipografia cinética | A |
| Palavras empilhadas até a sigla | A (`KineticWordStack`, `AcronymReveal`) |
| Produto com tipografia cinética | A, `DeviceMock` (já existe) |
| Demonstração matemática | C, B (`ProgressRing`/contador) |
| Tela dividida com contador | D (`SplitScreen`), B (`CounterWithMetric`) |
| Faixa de manchete | `TitleBand` (já existe) e A (`MarkerHighlight`) |
| Corte anotado | `HandAnnotation` e `SelectionBox` (já existem) e E |
| Flat | G (`minimal`), F (`MeshGradient`) e tokens de marca |

Cada template segue `skills/clipforge-animation-engine/references/new-template.md` (scaffold `npm run new -- template`), com
`durationRule`, `constraints` e a peça real aprovada pelo usuário como exemplo.

- Esforço: 1 a 2 dias cada, depois dos elementos.

### Fase I: `LottieLayer` (sem expressões)

**O que as pessoas fazem.** O Remotion posiciona o `lottie-web` com `goToAndStop` a cada quadro
e avisa que expressões do After Effects podem não ser determinísticas e causar flicker. Outros
renderizadores por quadro (rendiv, HyperFrames) usam o mesmo `goToAndStop(quadro, true)`; o
adaptador seekable do ClipForge já prevê esse caso (`runtime/adapters.ts`).

| Opção | Trade-off |
|---|---|
| 1. `lottie-web`, renderer SVG, build `light`, `goToAndStop(f, true)` por um adaptador seekable | Mantém o texto e o traço como DOM (o lint mede o que vê); usa o relógio de quadros do próprio motor. Projeto com manutenção lenta: fixar a versão e testar. É a recomendada. |
| 2. `dotlottie-web` (canvas e WASM do ThorVG) | Render por software fechado, sem DOM; o WASM entra como arquivo local com SHA-256; a conformidade com a especificação é diferente da do `lottie-web`, e o lint não vê o texto. |
| 3. Pré-renderizar o Lottie em PNGs com a ferramenta de linha de comando e entrar como vídeo | Sem dependência no navegador; perde a edição por `props` e pesa em disco. Serve de plano B. |

**Solução escolhida.** Opção 1, com um **validador de Lottie** na entrada, antes do asset valer:
recusa expressões (`x` nas propriedades), efeitos não suportados, imagens externas (`u`/`p`
fora do próprio arquivo, que seria rede), fontes não embutidas e a lista de recursos que o
renderer SVG não faz; o arquivo entra com `sha256` como os outros assets. Tudo que o validador
recusar volta como erro com o caminho (`/assets/…`), sem consertar em silêncio.

- Arquivos: `animation/src/elements/media/lottie/`, `runtime/adapters.ts` (o adaptador),
  validador de Lottie em `animation/src/validate/`, `validate/document.ts` (o `kind: 'lottie'`),
  `render/lib/validate.mjs`, `render/lib/lint.mjs`, o validador de C#
  (`backend/src/ClipForge.Core/Animation/`) e `#animacao-assets`.
- Testes: dois renders do mesmo quadro com a ordem invertida (a suíte dourada); Lottie com
  expressão recusado; Lottie com imagem externa recusado; versão do `lottie-web` na chave do cache.
- Contrato: **muda** (`kind` de asset; ver «Decisões» para aditivo na v2 ou v3).
- Dependências: `lottie-web` **com o OK do usuário**; a fonte dos Lottie é um asset aprovado
  (licença conferida; nenhum baixado em runtime).
- Esforço: 2 a 3 dias.

### Fase J: transições entre cenas e GLTransition

**O problema.** O contrato só tem `cut`, e cada cena é renderizada sozinha na sua faixa de quadros.
Uma transição de verdade pede **os dois lados desenhados no mesmo quadro**.

**O que as pessoas fazem.** O `gl-transitions` é uma coleção de transições em GLSL (quase todas
MIT, algumas BSD; cada uma traz a própria licença), em que cada uma é uma função de `(uv, progress)`
sobre duas imagens. O mesmo desenho existe no `xfade` do FFmpeg, que roda em CPU.

| Opção | Trade-off |
|---|---|
| 1. Compor no renderer: capturar o quadro de A e o de B nos quadros de sobreposição e misturar por **função de pixel em JavaScript** (portar de 5 a 8 transições simples: fade, wipe, slide, push, zoom) | Exato em qualquer máquina (aritmética de CPU), sem WebGL, sem GPU. Custa duas capturas por quadro durante a transição (10 a 15 quadros) e um mixer em `render/lib/`. Era a recomendada; veja a solução escolhida. |
| 2. Passar as duas capturas pelo `xfade` do FFmpeg | Sem código de mistura, mas as transições do `xfade` são menos do que as do `gl-transitions` e o filtro roda depois da codificação por faixa; o corte em chunks do renderer (GOP fechado) atrapalha. |
| 3. WebGL no navegador, com o shader do `gl-transitions` e as capturas como textura | Máximo repertório; o resultado varia por GPU (compiladores reordenam operações; `invariant` ajuda só em parte) e a suíte dourada em SwiftShader não compara com a RX. Só com GPU e com um critério de aceite próprio. |
| 4. Montar as duas cenas no DOM e misturar com CSS (opacidade, recorte, transformação) | Uma implementação só para o Player e o render, sem captura dupla nem plano de quadros novo. A garantia por máquina é a mesma dos outros quadros. É a escolhida. |

**Solução escolhida.** Opção 4 (mudança de 21/12/2026; o plano original era a opção 1).

- **Por que mudou.** A opção 1 pede duas implementações: o Player do Studio desenha DOM e não
  tem como capturar quadros, então a prévia precisaria de outro mixer, e a prévia e o render
  consomem o mesmo documento por invariante do projeto. No DOM, os dois usam o mesmo
  `<Composition>`, e a repetição por máquina é a que os quadros já têm.
- **Contrato.** `transition: { kind, durationFrames, curve, direction }`, aditivo na v2, com
  `kind` em `cut`, `fade`, `wipe`, `slide`, `push` e `zoom`.
- **Tempo.** A cena B não começa antes: a transição ocupa os primeiros quadros dela, e a A fica
  parada no último. Sobrepor as cenas mudaria a duração total e a narração, e o índice de palavra
  é a autoridade.
- A especificação está em `docs/index.html#animacao-transicoes`.

Uma transição em WebGL (opção 3) só vale como extra, atrás de um perfil de GPU e de um teste de
paridade próprio: a mesma revisão na RX duas vezes tem de repetir o hash, e a comparação com o
software é só por PSNR.

- Arquivos: `animation/src/composition/types.ts`, `validate/document.ts`, `runtime/composition.tsx`,
  `runtime/transitions.ts`, `lint/transition.ts`, `render/lib/video-frames.mjs`, o Core em C#
  (validação, overlay, quadros de vídeo), `#animacao-documento`, `#animacao-transicoes`.
- Testes: igualdade do quadro do meio da transição em dois renders; quadro antes e depois dela
  iguais aos do corte seco; soma exata do `fade`, também com alfa.
- Contrato: **muda** (só o documento; ver «Decisões»).
- Dependências: nenhuma de pacote; as fases A a I não dependem desta.
- Esforço: 3 a 4 dias, a maior das fases. Só vale se uma peça pedir transição que `ClipWipe` e
  `ZoomPulse` (fase E) não resolvem.

### Fase K: `Globe`

**Solução escolhida.** `d3-geo` já está no pacote: `geoOrthographic()` com `rotate([λ(f), φ, 0])`
função do quadro, desenhado em SVG ou canvas 2D, com o mesmo `world-atlas` dos mapas. O brilho
da borda do planeta é um gradiente radial, sem blur; destaques de países usam o `MapReveal`.

**Por que não** `three.js` ou WebGL: pede GPU, bundle grande e a fase J, para um efeito que a
projeção ortográfica faz em 2D.

- Arquivos: `animation/src/elements/map/globe/`, `elements-map.md` da Skill.
- Testes: dourado; hemisfério de trás recortado (o `d3-geo` já faz com `clipAngle(90)`).
- Contrato: não muda.
- Dependências: nenhuma.
- Esforço: 1 dia.

### Fase L: `SeamlessLoop`

**O que as pessoas fazem.** Duas técnicas: construir a animação de forma periódica (a fase é
`f / N`, e tudo é função periódica dela) ou cortar e fundir (a cena dura `N + k` quadros e os `k`
finais fazem fade para os `k` iniciais). No vídeo gravado, só a segunda é possível.

**Solução escolhida.** Os dois, com um guarda:

- `loopPhase(frame, period)` em `time/`, e os elementos de fundo (fases F e K) aceitam
  `loop: true`, que faz as órbitas e rotações fecharem em `N` quadros;
- o lint ganha `lint.loop_seam` (aviso): quando o documento declara `loop: true`, o quadro 0 e
  o quadro `N` têm de ficar com PSNR acima do limite;
- áudio: o loop de trilha tem o mesmo cuidado (a música com `fade` nas pontas; narração não
  fecha loop, o `SeamlessLoop` é para peças sem fala ou com a última frase ligada à primeira).

- Arquivos: `time/`, `lint/`, `validate/document.ts` (campo `loop`, aditivo), `#animacao-lint`.
- Testes: PSNR do quadro 0 contra o quadro `N` em cada elemento com `loop`.
- Contrato: campo opcional novo no documento (aditivo).
- Dependências: F e K.
- Esforço: 1 dia, só se um caso pedir.

### Fase M: tipografia 3D em CSS

**Solução escolhida.** Extrusão por **camadas deslocadas** (`N` cópias do texto, cada uma `d` px
mais fundo e mais escura), que é geometria 2D e passa nos lints de texto; a versão com
`transform-style: preserve-3d` e perspectiva fica para depois de medir, porque o lint mede as
caixas por `getBoundingClientRect` e a perspectiva pode quebrar as marcas de texto. Se a
extrusão por camadas bastar, não há dependência nem risco de determinismo.

- Arquivos: `animation/src/elements/text/extruded/`, medida das marcas no lint.
- Testes: dourado; o lint de área segura com o texto inclinado.
- Contrato: não muda.
- Dependências: nenhuma.
- Esforço: 1 dia, só se um caso pedir.

## Ordem e paralelismo

- **A, B, C, D, F, K** são elementos independentes, cada um numa pasta própria de
  `animation/src/elements/`. Podem ir em paralelo, **mas** todos tocam `catalog/entries.ts`,
  `catalog/components.ts`, `tests/golden/run.ts` (as linhas acima dos marcadores `scaffold:`),
  `fixtures/manifest/` e a tabela de `#animacao-catalogo`: cada um faz `git rebase` antes do
  commit e regenera o manifesto (`npm run build:manifest`) depois do rebase, nunca à mão.
- **E** depende só do que já existe; pode ir junto das anteriores.
- **G** (`window`) depois de **D**; o `phrase` pode sair antes.
- **H** depois dos elementos de cada template.
- **I** e **J** mexem em contrato e no renderer: cada uma sozinha, nunca junta com a outra, e
  fora de qualquer janela em que outra frente esteja no mesmo arquivo (`validate/document.ts`,
  `render/lib/plan.mjs`, os validadores de C#).
- **L** depois de F e K; **M** a qualquer hora.
- O trabalho em andamento do usuário no motor (`motor-animacao-cfabe0`) toca esses mesmos
  arquivos: nenhuma fase começa antes de ver o estado dessa branch.
- Cada fase atualiza a sua seção de `docs/index.html`, a Skill `clipforge-animation-engine`
  (versão e `CHANGELOG`) e os testes; `scripts/check_skills.py` e `npm run lint:determinism`
  precisam passar. Mudança de renderer ou de runtime pede também `npm run test:integration` em
  `animation/render` e o teste de API com `CLIPFORGE_ANIMATION_E2E=1`.

## O que fica de fora

- **60 fps e outros formatos de quadro** (1:1, 16:9). O `#animacao-principios` fixa 30 fps e
  1080 × 1920, e a extração de vídeo, as palavras em quadros, o lint e os hashes dependem disso.
  O caminho mínimo, se um caso justificar: um `fps` no documento, quadro fracionário no
  `useFrame` e `sizes[]` por entrada do manifesto. Não vale como fase sem uma plataforma que o
  peça.
- Shaders WebGL próprios e `GLTransition` em GPU (ver a opção 3 da fase J).
- `lottie-web` com expressões, e qualquer Lottie de origem sem licença conferida.
- Simulação de partículas ou física por passos.
- Blur de sombra ou brilho em qualquer elemento.
- Bibliotecas de animação com relógio próprio (GSAP, anime.js) sem adaptador seekable.

## Decisões do usuário antes de começar

1. Autorizar a instalação (e o download) das dependências novas, uma a uma, com nome, versão e
   tamanho na hora do pedido: `katex` e as fontes KaTeX (fase C) e `lottie-web` (fase I).
2. Contrato de `LottieLayer` (I): asset `kind: 'lottie'` aditivo na v2 do documento (recomendado,
   com o validador de C# atualizado na mesma entrega) ou uma v3.
3. Contrato de transição (J): decidido, aditivo na v2; a fase J entrou na rodada de
   21/12/2026.
4. Camada dentro de camada (D): se o documento passa a aceitar camada aninhada (contrato) ou se a
   moldura aponta para uma camada por id (sem mudar o contrato, recomendado).
5. Qual elemento de A a G vira o primeiro: a ordem de uso depende das histórias que vêm a
   seguir. Sem uma peça, nenhum entra (regra de qualidade antes de volume).
