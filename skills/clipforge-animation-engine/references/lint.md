# Lint de layout

Conteúdo:

- [Como rodar](#como-rodar)
- [Como ler uma issue](#como-ler-uma-issue)
- [Códigos](#códigos)
- [Papéis de texto e marcas](#papéis-de-texto-e-marcas)
- [DataSound](#datasound)
- [Como o lint funciona](#como-o-lint-funciona)

Os limites desta página são os da vertical. Na horizontal as áreas são as do
formato, e o resto é igual (`docs/index.html#animacao-lint-horizontal`).

O lint mede a revisão **renderizada**: onde cada texto caiu, de que tamanho,
sobre que fundo, se foi cortado, e como os quadros mudam no tempo. Ele
complementa a validação do documento (que não vê pixels) e decide se o render
de entrega pode sair. Referência normativa: `docs/index.html#animacao-lint`.

## Como rodar

```http
POST /api/animation/projects/{id}/revisions/{rev}/lint
```

Resposta:

```json
{
  "projectId": "…", "revisionId": "…", "documentSha256": "…",
  "blocking": true, "errors": 3, "warnings": 4,
  "layoutFrames": 81, "motionFrames": 720, "captureMethod": "beginFrame",
  "lintedAt": "…", "cached": true,
  "issues": [
    { "severity": "error", "code": "lint.safe_area.minimum", "path": "/scenes/0/props/layout",
      "message": "Texto \"1950\" fora da área segura mínima: passa 72 px da margem.",
      "frame": 119, "expected": "topo 120, base 340, esquerda 48, direita 130 px ou mais",
      "actual": "topo 1597, base 268, esquerda 466, direita 466 px", "hint": "Altere /scenes/0/props/layout …" }
  ],
  "next": "…"
}
```

- Na primeira vez, a resposta é 202 com um job: o lint espera a vez na fila da
  máquina e mede duas passadas no navegador (uma peça de 25 s tem ~80 quadros
  inteiros e 750 reduzidos). Espere com `GET /api/animation/renders/{job}/wait` e
  peça o lint de novo. O resultado fica em cache até mudar a revisão, o bundle, o
  manifesto ou as regras do lint. O `composer.py lint` faz isso sozinho.
- `blocking: true` quer dizer que um render `delivery` é recusado com
  **`animation.lint_blocking`** e estas issues: 422 se o lint já é conhecido, ou
  falha do job quando é ele que roda o lint. O `draft` sempre sai; a
  resposta dele traz `lint` quando já existe um lint em cache.
- Avisos nunca bloqueiam. Aprovar a peça continua sendo decisão humana.

## Como ler uma issue

- `path`: JSON Pointer no documento. Texto marcado pelo elemento aponta a prop
  (`/scenes/0/props/metrics/2/title`); issues de área segura apontam a prop que
  **posiciona** o texto, quando o elemento a declara (`/scenes/0/props/layout`).
  Texto sem marca e traços apontam as props da cena ou da camada
  (`/scenes/1/layers/0/props`). Flash, trecho parado e gancho apontam a cena
  (`/scenes/i`). O ponteiro pode nomear uma prop opcional ausente (é onde ela
  entraria).
- `frame`: o quadro da **pior** ocorrência. Veja-o com
  `GET …/revisions/{rev}/frames/{frame}` antes de mudar o documento.
- `actual`: o que foi medido (margens que sobraram, px, contraste, linhas).
- Uma issue por código e caminho, a do texto em pior situação. Vários textos
  com a mesma prop (rótulos do eixo; ano, valor e fonte posicionados por
  `layout`) viram uma issue só: corrija a prop e rode o lint de novo.

## Códigos

| Código | Nível | O que mede | Limite | Como corrigir |
|---|---|---|---|---|
| `lint.safe_area.minimum` | erro | Caixas de linha do texto (ascendente a descendente da fonte) em todo quadro amostrado em que o texto aparece | topo 120, base 340 (y ≤ 1580), esquerda 48, direita 130 (x ≤ 950); tolerância de 1 px (arredondamento sub-pixel). Exceções: a entrada que encolhe e o texto que só passa (veja abaixo) | Mude a prop do `path` (no DataSound, `layout: "safe"`, o padrão da v2); mova `x`/`y` de um `basic.text`; encurte o texto se ele cresce para a borda. |
| `lint.safe_area.conservative` | aviso | O mesmo para texto `critical` e `caption`; zona orgânica de Reels/TikTok/Shorts (15/12/2026; antes, a de anúncio: topo 290, y ≤ 1240, legenda y ≤ 1300) | topo 200, base 540 (y ≤ 1380; legenda: base 460, y ≤ 1460), esquerda 70, direita 200 (x ≤ 880) | Opcional. Suba o texto se ele for o principal; rótulos de apoio podem ser marcados como `secondary` no elemento. |
| `lint.safe_area.ad` | aviso | Entra no lugar do anterior quando o documento tem `"destination": "ad"`: texto `critical` ou `caption` fora da área livre ao mesmo tempo em Reels, Meta Ads, TikTok e Shorts | x 120 a 780, y 288 a 1248 (de `verticalad/scripts/comum/zones.py`) | Suba ou estreite o texto. Nas cenas e legendas com `area: ad` ele já nasce ali |
| `lint.text.too_small` | erro | `font-size` × escala das transformações, no maior tamanho que o texto atinge | < 24 px | Aumente `size`; encurte o texto (templates diminuem a fonte de textos longos). |
| `lint.text.small` | aviso | O mesmo tamanho, só para texto `critical` e `caption` | 24 a < 32 px (≈ 11,6 pt no celular) | Opcional. Aumente o tamanho; rótulo de apoio pode ser `secondary` (24–30 px é legítimo em eixo, chip e fonte). |
| `lint.stroke.too_thin` | erro | Traço SVG, borda CSS ou contorno de texto, no quadro mais largo | < 3 px | Engrosse o traço no elemento (o valor medido já inclui a escala; uma diferença de até 0,5 px entre a altura desenhada e o `offsetHeight`, que é arredondado, não conta como escala). |
| `lint.text.overflow` | erro | Linha cortada pela caixa do elemento, ou mais linhas desenhadas (depois da quebra automática) que o `maxLines` da prop | > 1 px cortado; linhas > `maxLines` | Encurte o texto do `path`. A validação conta `\n`; o lint conta as linhas que a largura da caixa produziu. |
| `lint.contrast.low` | erro | Contraste WCAG do texto sobre o fundo real atrás dele (capturado sem os glifos), percentil 10 dos pixels | < 4,5:1 (normal); < 3:1 (grande: ≥ 66 px, ou ≥ 52 px com peso ≥ 700) | Mude a cor do texto ou do fundo (`color`, `background`, tokens da marca); afaste o texto de áreas claras/escuras do fundo. |
| `lint.contrast.near` | aviso | O mesmo | abaixo de 5:1 ou 3,5:1 | Opcional; prefira folga quando o vídeo for comprimido. |
| `lint.flash` | erro | WCAG 2.3.1 flash geral: variações de ≥ 0,1 de luminância (lado escuro < 0,8) cobrindo 25% de uma janela de 864 × 864 px | > 3 flashes em 1 s | Espace cortes entre cenas claras e escuras, reduza a diferença de brilho ou a área que pisca. |
| `lint.flash.red` | aviso | Vermelho vivo que aparece e some em área grande | > 1 vez em 1 s | Troque por um vermelho mais escuro, deixe a troca suave ou diminua a área. |
| `lint.flash.sustained` | aviso | Claro e escuro se alternando sem parar, mesmo dentro do limite por segundo | > 5 s | Pare de piscar antes, ou diminua a área ou a diferença. |
| `lint.flash.stripes` | aviso | 5 pares ou mais de listras regulares que piscam ou vão e voltam; correndo num sentido só, passam | 25% da tela; 2 vezes em 5 s | Deixe as listras paradas ou correndo, ou diminua o contraste. |
| `lint.text.wobble` | aviso | Texto que um `motion.move` faz tremer, por si ou por vínculo, na ponta que mais anda | > 6 px para cada lado | Diminua `amount` ou ponha o ponto de giro no meio do texto. |
| `lint.pattern.text_covered` | aviso | Num `motion.pattern`, texto de uma cópia debaixo de outra cópia | 25% do texto | Aumente a distância entre as cópias, ou diminua `vary` ou o desenho. |
| `lint.pattern.copy_off_screen` | aviso | Cópia que ninguém vê, fora da tela em todos os quadros medidos | — | Diminua `count` ou a área. Se for de propósito, ignore. |
| `lint.static_segment` | aviso | Nenhum bloco de 40 × 40 px variou ≥ 0,02 de luminância | > 3 s | Encurte a cena ou acrescente movimento (contador, linha, zoom lento). |
| `lint.hook.empty_first_frame` | aviso | Quadro 0 sem texto visível e quase uniforme | — | Faça o título ou o valor aparecer já no quadro 0. |
| `lint.transition.reading_time` | aviso | Checagem estática: sem os quadros da transição, o texto novo da cena não dá tempo de ler, ou um bloco da legenda passa quase todo durante ela | > 10 palavras por segundo no que sobra; bloco com < 9 quadros | Encurte a transição, alongue a cena ou faça o texto entrar depois dela. |
| `lint.transition.event_covered` | aviso | Checagem estática: um evento marcado por palavra ou por quadro da cena começa com a cena ainda entrando | — | Encurte a transição, comece a cena antes ou marque o evento numa palavra depois dela. |
| `lint.transition.texts_mixed` | aviso | Numa entrada `fade` ou `zoom`, um texto da cena que sai e outro, diferente, da que entra ficam no mesmo lugar e se leem um por dentro do outro. A legenda da cena que sai não conta: ela some quando a entrada começa | 20% da menor das duas caixas | Mude um dos dois de lugar, ou use corte seco, `slide` ou `wipe`. |
| `lint.gradient.banding` | aviso | Degradê escuro e largo, que o MP4 mostra em faixas. O brilho padrão de `texture.brand-ground` também faz faixas e não gera aviso: mudá-lo é decisão do usuário. Avisa quando o documento o deixou maior ou mais forte que o da marca, e nos outros degradês | 25% do quadro num degradê só, com 15 níveis de 255 ou mais | Olhe o rascunho renderizado. No `texture.brand-ground`, `glowAlpha` até 0,06, `glowRadius` até 400 ou `glowCorner: "none"`. |
| `lint.caption.object_overlap` | aviso | A legenda sobre o rosto de um personagem ou sobre outro texto, ou um objeto da cena que se move por baixo dela | 20% da menor das duas caixas; 10% da legenda para o que passa | Olhe o quadro. Se atrapalhar, mude o lugar da legenda ou do objeto. |
| `lint.caption.tone_mid_sentence` | aviso | Duas legendas `pill` seguidas trocam de `tone` no meio da frase | — | Se não for de propósito, passe o corte para o fim da frase. |
| `lint.caption.keyword_contrast` | aviso | Legenda `pill` sem `tone`, com `keywords`: letra contra o destaque, pelas cores do documento | < 3:1 (texto grande) ou 4,5:1 | `keywordTextColor` (v6), `over` (v7) ou outro `keywordColor`. |
| `lint.picture.cropped` | aviso | Só na horizontal: foto ou vídeo em pé com `fit: cover`, no `focusY` padrão, em `media.image`, `media.ken-burns` ou `media.video` | menos de 50% da altura aparece | Use `fit: whole` (ou `travel` no `media.ken-burns`), escolha a faixa com `focusY`, ou estreite a caixa. |
| `lint.text.touching` | aviso | Só na horizontal: dois nomes vizinhos de `data.scale-compare` colados ou um sobre o outro | menos de 12 px entre eles | Encurte o nome do `path`, ou compare menos países. |
| `lint.lottie.text_unmeasured` | aviso | A camada mostra um Lottie com camada de texto, que o lint não consegue medir | — | Confira o texto nos quadros, ou tire-o do arquivo e use um elemento de texto por cima. |
| `template.dev_board.pen_over_text` | aviso | Checagem estática (sem captura) da Lousa dev: o lápis (`pen: true`) escrevendo ou desenhando toca a área de outro passo com texto já visível; anotações `circle`, `underline` e `scribble` não contam (marcam o texto de propósito) | qualquer quadro da cena | Afaste os passos, mude o quadro do traço ou desligue `pen` (veja [`template-dev-board.md`](template-dev-board.md)). |

**Entrada que encolhe.** A área segura vale em toda amostra em que o texto
aparece, com uma exceção (F6, 15/12/2026): uma amostra até 12 quadros depois da
primeira em que o texto aparece, seguida em até 15 quadros por uma amostra do
mesmo texto desenhada mais de 2% menor, é uma entrada que encolhe (o carimbo do
`story.myth-truth` entra a 2,4× e assenta em 6 quadros) e não conta; a amostra
assentada conta. Texto que fica grande mais tempo, cresce ou só se move é
medido em toda amostra, menos na passagem abaixo. Não é mais preciso mexer em `stampAt` para escapar do
lint.

**Texto que vem de fora da tela.** Com [`motion.move`](elements-frames.md), `motion.path` ou `map.route`, o texto pode cruzar as margens
enquanto se move, na entrada e na saída (decisão do usuário, 24/12/2026). A passagem é aceita quando:

- o texto se move em todo quadro em que aparece fora da área (menos de 0,5 px de um quadro para o outro é parado);
- ele fica fora da área, à vista, por até 24 quadros (0,8 s);
- de um lado dessa passagem ele está dentro da área e fica parado ali por 9 quadros (0,3 s) ou mais; do outro,
  não aparece: está fora da tela, com `opacity` em 0, ou a camada ainda não começou ou já acabou.

Texto parado fora da área, que passa devagar demais, que atravessa a tela sem parar ou que sai e volta continua com
o erro. Vale do mesmo jeito para o aviso da área conservadora ou de anúncio. As outras regras não mudam.

A regra vale também para o texto que o próprio elemento traz de fora, marcado com `data-cf-moves` (tabela de marcas, abaixo).
O que passa devagar demais recebe o erro na prop da duração; o que para fora, na prop de posição.

**Cópias.** Num `motion.pattern`, cada cópia é um texto à parte, com o lugar e o tempo dela, e a mensagem diz qual («da cópia 3», a
partir de 0). O erro de lugar aponta `rule/place`. Muitas cópias piscando juntas contam no `lint.flash`: troque `together` por `phase`.

**Texto inclinado.** Texto girado, inclinado ou em perspectiva tem o contraste, o
tamanho e o contorno medidos pelos quatro cantos reais da linha. A área segura
e o corte usam a caixa reta em volta dele. A espessura de borda e de traço SVG
também sai dos cantos reais. No traço em perspectiva é a escala média no meio da
forma: com o plano muito deitado, confira no quadro os traços que correm de lado
a lado, que ficam mais finos do que a média.

Fora do lint de layout (são regras estáticas da validação): velocidade de
leitura (`text.reading_speed`, que só conta texto novo: o que já estava, idêntico,
na cena anterior não conta de novo) e duração acima de 90 s
(`document.duration_over_reels`) e narração que não cabe na cena
(`scene.narration.does_not_fit`, erro; veja
[`document-contract.md`](document-contract.md)). O código
`lint.narration.does_not_fit`, antes reservado, não é usado. O flash vermelho
da WCAG não é medido.

## Papéis de texto e marcas

Cada elemento marca a caixa do texto com `textMark()`
(`animation/src/runtime/text-marks.ts`); as marcas não mudam pixels.

| Atributo | Para quê |
|---|---|
| `data-cf-text` | Ponteiro da prop do texto, relativo às props da cena ou da camada. |
| `data-cf-place` | Ponteiro da prop que posiciona o texto (issues de área segura). |
| `data-cf-role` | `critical` (padrão), `caption`, `secondary` ou `decorative`. |
| `data-cf-max-lines` | `maxLines` da prop no manifesto, comparado com as linhas desenhadas. |
| `data-cf-moves` | Ponteiro da prop com a duração, quando o elemento move o texto pela borda da tela (`textMark({ moves: '/scroll' })`; hoje só `data.timeline-scroll` deitado). |

- `critical`: conteúdo que precisa ser lido (título, valor, pílula). Texto
  sem marca é tratado assim.
- `caption`: legendas; a margem conservadora de baixo vai até y 1460.
- `secondary`: rótulos de apoio (eixo, escala, fonte); sem aviso de área
  conservadora.
- `decorative`: texto como textura; sem contraste nem área conservadora.

Objeto que a legenda não pode cobrir, ou que se move, leva `objectMark()` (`docs/index.html#animacao-lint`, «Marcas de
objeto»). A marca não muda pixels. Já têm marca as cenas em perspectiva, o mascote, o logotipo do fecho, o bloco, o
aparelho, o cursor e imagem, vídeo ou Lottie numa caixa.

Ao criar um elemento ou template novo, marque todo texto. Sem marca, as
issues apontam só as props da cena, e o agente precisa adivinhar o campo.

## DataSound

No layout `reference` (padrão da v1 dos templates), ano, valor e fonte ficam
abaixo de y 1580 e geram `lint.safe_area.minimum` em `/scenes/i/props/layout`:
a entrega fica bloqueada. O layout `safe` (padrão da v2, decisão do usuário de
15/12/2026) traz tudo para dentro da área mínima; o que sobrar de aviso de área
conservadora é posição real a conferir na prévia.

Os rótulos de ano ainda não alcançados pela linha
(`/scenes/i/props/xFormat`) usam `CHART_INK.tickLabelFuture` = `#858585`
(~5,3:1 sobre o fundo medido, sem erro nem aviso). Até 11/12/2026 eram
`#5C5C5C` (2,93:1) e davam `lint.contrast.low` nos dois layouts. O traço do
tique continua `#5C5C5C` (não é texto). Não escureça o rótulo abaixo de
`#858585` sem rodar o lint.

## Como o lint funciona

1. A API calcula as amostras (`AnimationLint.SampleFrames`: quadro 0, um a
   cada 10, último, início/meio/fim de cada cena, início/fim de cada
   camada, pontos e extremos de cada valor animado) e
   chama o renderer no perfil `lint` (`docs/index.html#animacao-render-input`).
2. Passada de layout, escala 1: em cada amostra, `seek`,
   `window.__clipforgeLint.measure()` e uma captura PNG com os glifos
   transparentes (o fundo atrás do texto).
3. Passada de movimento, escala 0,25 (270 × 480): todos os quadros, reduzidos
   a blocos de luminância para flash, trecho parado e gancho.
4. Os analisadores (`animation/src/lint/analyze.ts` e `motion.ts`) produzem as
   issues; o Core valida o arquivo (`AnimationLint.ParseResult`) antes de a API
   usá-lo.
