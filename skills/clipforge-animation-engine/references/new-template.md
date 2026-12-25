# Criar um template ou elemento novo

Conteúdo:

- [1. Criar ou reaproveitar](#1-criar-ou-reaproveitar)
- [2. Passo a passo](#2-passo-a-passo)
- [3. Manifesto](#3-manifesto)
- [4. Componente: regras que não mudam](#4-componente-regras-que-não-mudam)
- [5. Texto marcado e lint](#5-texto-marcado-e-lint)
- [6. Exemplo e lint de layout](#6-exemplo-e-lint-de-layout)
- [7. Overlay (alpha)](#7-overlay-alpha)
- [8. Versões](#8-versões)
- [9. Horizontal (1920 × 1080)](#9-horizontal-1920--1080)
- [10. Quadros dourados (golden)](#10-quadros-dourados-golden)
- [11. Revisão no Git](#11-revisão-no-git)
- [12. Checklist de qualidade (sem "cara de IA")](#12-checklist-de-qualidade-sem-cara-de-ia)

Guia para o Claude Code adicionar uma entrada ao catálogo do motor
(`animation/`): manifesto, componente, testes, exemplo, lint, quadros dourados
e revisão no Git. Templates e elementos são **código do repositório, revisado
no Git**; nenhum documento, pacote ou arquivo externo carrega código para o
runtime (`docs/index.html#animacao-principios`).

Comandos e estrutura do pacote: [`package-and-templates.md`](package-and-templates.md).
Regras de determinismo e lint: este guia e [`lint.md`](lint.md).
Tom, ritmo e uso de cada token de cor, fonte e movimento do kit: o guia de marca
(`animation/src/brand/<kit>.guide.ts`, publicado em
`GET /api/animation/brands/{marca}/guide`). Leia-o antes de desenhar; um template
novo entra na lista "quando usar" do guia do kit.

## 1. Criar ou reaproveitar

O catálogo cresce **sob demanda**: um template nasce quando uma história real
precisa dele, não por estoque. Qualidade antes de volume.

| Situação | O que fazer |
|---|---|
| A cena cabe num template existente mudando props (texto, cores, tempos, B-roll) | Reaproveite. Escreva só o documento. |
| Falta uma peça dentro de um template existente (um selo, uma seta, um contador) | Crie um **elemento** (`npm run new -- element`) e use-o em cena de camadas, ou acrescente-o ao template numa **versão nova**. |
| A estrutura da cena é nova (outro arranjo de zonas, outro ritmo, outra regra de duração) | Crie um **template**. |
| O pedido muda o visual de um template já usado em revisões | Não edite: crie `version: 2` (seção 8). |
| Só uma peça pontual, sem repetição prevista | Prefira cena de camadas com elementos existentes. |

Antes de criar, leia o catálogo (`GET /api/animation/manifest` ou
`animation/src/catalog/entries.ts`) e as referências `template-*.md` /
`elements-*.md` mais parecidas: copiar um padrão que já passou no lint e no
golden é mais seguro que inventar. Se o template depende de fonte, pacote npm,
dado externo ou ativo novo, **pare e peça ao usuário** (nada é baixado ou
instalado sem aprovação; fontes só locais, livres, com SHA-256).

## 2. Passo a passo

Tudo dentro de `animation/`.

**Antes, a tela da peça.** Leia o formato do projeto que vai usá-la; sem projeto, ou
com dúvida, pergunte ao usuário: vertical, horizontal ou as duas? Não escolha por ele.

```powershell
npm run new -- template weather.scene --format vertical     # template: <família>.<nome>
npm run new -- element  label.pulse-tag --format both       # elemento: <grupo>.<nome>
npm run new -- template weather.scene --format horizontal --dry-run   # só lista o que faria
```

`--format` aceita `vertical`, `horizontal` e `both`. Sem ele, o comando pergunta a quem
está no terminal; sem ninguém para responder (agente, teste), para e mostra as três
opções. Tamanhos, exemplo e suíte golden saem no formato pedido, e com `both`, nos dois.

`npm run new -- --help` lista as opções. O ponto de partida do elemento vem do grupo: `media` começa com uma imagem do
projeto; `background`, `character`, `diagram`, `layout`, `map`, `motion`, `scene` e `texture`, com uma forma sem texto; os
outros, com uma linha de texto. `--skeleton text|media|shape` escolhe outro.

O id é `<grupo>.<nome>`, minúsculas, letras/números/hífen, cada parte começando
por letra. O scaffold **recusa** id que já existe (qualquer versão, template ou
elemento), arquivo que já existe e nome de componente repetido; planeja tudo
antes e não grava nada se algo falhar. Ponto de inserção que não achar vira
instrução manual na saída (linha `MANUAL`), nunca um palpite.

O que ele cria (`<slug>` = `<grupo>-<nome>`):

| Arquivo | Para quê |
|---|---|
| `src/templates/<grupo>/<nome>/manifest.ts` (ou `src/elements/…`) | `defineEntry` com props, regra de duração e `constraints`, mais a interface das props. Sem JSX. |
| `…/<Componente>.tsx` | O componente: cores e fontes da marca, `useFrame()`, `textMark`. |
| `…/logic.ts` | Funções puras (tamanho da fonte, progresso, posições). É o que se testa sem navegador. |
| `tests/<slug>.test.ts` | Catálogo, lógica pura, exemplo contra o manifesto real, marca do lint e pureza do render estático (mesma saída em qualquer ordem de quadros). |
| `examples/<slug>-demo.json`, `examples/horizontal-<slug>-demo.json` | Documento de exemplo de cada formato pedido (90 quadros, `pixel`). Elemento: cena de camadas com `basic.solid` + a camada. |

E registra, inserindo uma linha acima das marcas `// scaffold:*`:
`src/catalog/entries.ts`, `src/catalog/components.ts`, a suíte em
`tests/golden/run.ts` (sem hashes ainda) e, para template, a lista de ids de
`tests/manifest.test.ts`. **Não apague nem mova as marcas `scaffold:*`.**

Depois do scaffold:

1. **Reescreva** o gerado para a história real. Tudo que é provisório está
   marcado `[scaffold]` (descrição do manifesto e comentários); o teste
   `no scaffold placeholder survives` falha enquanto sobrar algum, de propósito.
   O texto do exemplo também é provisório (troque-o pelo conteúdo real, com
   fonte). O esqueleto é só um ponto de partida (título + barra + subtítulo, ou
   uma pílula); o desenho de verdade vem da referência visual da história.
2. `npm run build` (typecheck, runtime, manifesto) → `npm test` →
   `npm run lint:determinism`.
3. `npm run lint:example -- examples/<slug>-demo.json` (seção 6): 0 erros.
4. `npm run test:golden -- --suite <slug> --update` (seção 10).
5. Confira os quadros (seção 10), escreva `references/template-<slug>.md` (ou
   `elements-<slug>.md`), ligue-o no `SKILL.md` e registre em `CHANGELOG.md`.

## 3. Manifesto

Campos de `defineEntry`: `id`, `version`, `name` e `description` (pt-BR, aparecem
no Studio), `category`, `durationRule`, `constraints`, `props`. O manifesto
descreve o código; o validador (C# e TypeScript) confere os documentos só por
ele. Uma prop que o componente lê e o manifesto não declara não chega ao
componente.

Convenções de props, as mesmas dos templates existentes:

- Tipos: `text { maxChars, maxLines, minChars? }`, `richText` (com `[[palavra]]`
  e `maxKeywords`), `number`/`integer { min, max }`, `boolean`, `enum { values }`,
  `color`, `asset { kinds }`, `dataRef`, `layerRef` (elemento com a estática `hosts`),
  `track { min, max, along? }` (valor animado, `docs/index.html#animacao-documento`), `path` (caminho por nós, que o
  `track` ao lado percorre quando o nomeia em `along`: `docs/index.html#animacao-caminho`), `pattern` (`docs/index.html#animacao-padrao`), `list { of, min, max }`,
  `object { fields }`. Todo texto tem `maxChars` e `maxLines` realistas: o lint
  compara as linhas desenhadas com `maxLines`.
- Prop obrigatória não tem `default`. Cor com default só em token base (`bg`,
  `fg`, `accent`, `muted`) ou hex; use token da marca, nunca hex solto no
  componente. `asset`, `dataRef` e `layerRef` não têm default; o de `track` é fixo, `{ value: n }`; `list.of` não tem `required`
  nem `default`. Valor de posição/tempo em inteiros com `min`/`max`.
- Elemento de fundo, o que declara `surface` no componente, entra em três listas iguais: `GROUND_ELEMENTS`
  (`src/validate/layer-hosting.ts`), `GroundElements` (`AnimationLayerHosting.cs`) e
  `fixtures/layer-hosting/cases.json`. Um teste de cada lado reprova enquanto faltar em alguma.
- `label` e `description` em pt-BR em tudo que o usuário ajusta: o Studio monta
  o formulário a partir deles.
- Reaproveite os campos compartilhados: `BROLL_FIELD`, `BACKGROUND_FIELD`,
  `captionField(...)` (`templates/shared/fields.ts`) e `CAPTION_FIELDS`.
- Prop de **quadro dentro da cena** (entrada, revelação, carimbo): contada do
  início da cena, `integer` com `min`/`max`. Registre-a em `SCENE_FRAME_PROPS`
  (`src/validate/scene-frames.ts`) **e** no espelho em C#
  (`AnimationSceneFrames.Props`), com fixture em `animation/fixtures/documents/`;
  sem isso, valor além da cena some em silêncio em vez de dar
  `template.frame_beyond_scene`. É mudança de contrato: rode também
  `run_tests.py core`.

`durationRule`:

| Regra | Quando |
|---|---|
| `range { minFrames, maxFrames }` | Padrão: a duração vem do documento (`durationFrames` ou palavras). |
| `fromWords` | Só faz sentido com narração (a cena dura o trecho das palavras). |
| `perItem { itemsProp, minFramesPerItem, maxFramesPerItem }` | Cada item de uma `list` ocupa um bloco (Top N, fatos em sequência). |
| `fixed { frames }` | Duração que o template impõe. |

Cena de template narrada usa `timing: { wordStart, wordEnd }` (índices da
transcrição, a autoridade temporal; veja [`document-contract.md`](document-contract.md));
sem narração, `durationFrames`. O lint avisa quando o quadro 0
sai vazio (`lint.hook.empty_first_frame`): permita começar com o elemento principal
já visível, e deixe a entrada vazia como escolha de quem compõe.

## 4. Componente: regras que não mudam

- Todo valor animado é **função pura** de `useFrame()` (quadro relativo à
  cena ou camada) com as primitivas de `src/time/`. Sem `useState`/`useRef`/
  efeito para animação, sem relógio, sem `Math.random` (use `random(seed)`), sem
  timer, sem rede, sem `transition:` CSS. `npm run lint:determinism` bloqueia.
- O `transform` calculado existe só enquanto a peça se move:
  `...(dy !== 0 && { transform: … })`. Deixado no estilo com a peça parada, o quadro sai diferente
  conforme a ordem dos quadros, e o lint o recusa (`no-resting-transform`).
- Durante uma transição, a mesma cena-tipo pode estar montada duas vezes. `id`
  de SVG (recorte, gradiente, máscara) sai de `useId()`, nunca fixo; e o que
  acompanha a narração, como uma legenda, não desenha quando `useSceneHeld()` é
  verdadeiro. `tests/transitions.test.ts` confere os dois nos exemplos.
- Cores só por `useColor(token)` e fontes só por `useFontFamily('display' |
  'body' | 'hand' | 'mono')`; movimento da marca do documento em `useGesture()` (partes que entram e
  saem) ou `useBrandMotion()`, nunca de uma marca fixa. Sem fonte
  fora da marca, sem web font. Qual token usar para quê está no guia do kit
  (`animation/src/brand/<kit>.guide.ts`): siga-o em vez de escolher cor pelo
  gosto.
- Cálculo que depende do comprimento do texto (tamanho da fonte, largura) sai
  **das props** (`logic.ts`), nunca de medição no DOM antes do `ready`.
- O vídeo de fundo nunca é `<video>`: entra pelos elementos `media.*` (quadros
  extraídos pelo FFmpeg).
- Respeite as áreas de [`lint.md`](lint.md): texto crítico dentro da área
  conservadora (topo 200, base y ≤ 1380, esquerda 70, direita x ≤ 880); a
  legenda pode descer até y 1460; nada fora da área mínima (topo 120, base
  y ≤ 1580, esquerda 48, direita x ≤ 950). Texto ≥ 24 px (erro) e ≥ 32 px no
  texto crítico e na legenda (aviso `lint.text.small`); traço ≥ 3 px.

### Armadilhas conhecidas (todas vieram do golden com render duplo)

O mesmo quadro precisa sair com o mesmo hash tocando em ordem crescente ou
decrescente. O Chromium sem GPU faz o raster parcial (só a região suja) e o
antialiasing muda com o quadro desenhado antes. O que já quebrou:

| Sintoma | Causa | Solução usada |
|---|---|---|
| Hash de um quadro muda com a ordem dos seeks em SVG (mapas, traços) | Raster só da região suja corta o antialiasing dos traços estáticos | Termine todo SVG de quadro inteiro com o retângulo invisível chaveado pelo quadro absoluto: `StrokeLayer`/`FullFrameGuard` (`elements/diagram/StrokeLayer.tsx`), `FullFrameSvg` nos mapas. Quadros que só mudam HTML: ponha um `FullFrameGuard`. Se a curva de uma caixa arredondada ainda mudar, dê a ela `key={absoluteFrame}`, como em `BrandCaption.tsx`. |
| Diferença de ±2 níveis na sombra de texto sobre B-roll em movimento | `text-shadow` translúcido sobre fundo que mexe | Camada própria para a legenda (`willChange: 'transform'`, `TemplateCaptionView`); nada de `text-shadow` borrado sobre B-roll. |
| Hash instável ao escurecer ou revelar texto | `opacity` de grupo ou cor `rgba` em texto ao lado de outra sombra translúcida | Escureça por cor **opaca** (`shade()` do keyword-pill) em vez de alfa; anime posição/escala, não opacidade de texto. |
| SVG transformado rasteriza diferente | `transform` em SVG | Calcule a geometria já transformada (trigonometria) e desenhe os pontos. |
| Perspectiva (`matrix3d`, `perspective`) varia na GPU de um render para outro | mais de uma cena em perspectiva no mesmo trecho do plano | Declare `constraints.perspective: true`: cada cena que usa o elemento ganha uma página própria no render. Sem declarar, projete em isométrico (transformação afim) ou calcule os pontos e desenhe sem `transform`; `tests/perspective.test.ts` acusa quem não declara. Por software a perspectiva repete. Medidas: `docs/index.html#animacao-determinismo`. |
| Progresso de traço dependente do quadro anterior | `stroke-dashoffset`/transição CSS | Trunque a polilinha por comprimento, função pura do quadro (`diagram/draw.ts`). |

Se o golden acusar `FALHA determinismo` no seu template, o culpado quase sempre
é um destes: isole o quadro com `--out`/`--frames`, desligue elementos até o hash
estabilizar e aplique a solução da tabela. **Nunca** regrave hashes para
esconder a falha de determinismo (ela aparece antes da comparação).

## 5. Texto marcado e lint

Marque **todo** texto com `textMark({ prop, place?, role?, maxLines? })`
(`runtime/text-marks.ts`) no elemento que o envolve direto: sem marca, o lint
aponta só as props da cena e o agente adivinha o campo. `prop` é o ponteiro da
prop do texto, `place` o da prop que o posiciona (issues de área segura),
`role` o papel (`critical` padrão, `caption`, `secondary` para apoio como
fonte e eixo, `decorative` para textura ou texto escurecido de propósito).

Se o template tem um erro de composição que só o conhecimento dele vê (ex.: o
lápis passando sobre texto), a checagem estática vai em
`src/templates/static-checks.ts` (aviso, sem captura) e o **código novo entra
nos dois lados** (`LintCodes` em TS e `AnimationLint.Codes`/`SeverityOf` em C#,
com teste de paridade). É contrato: só crie se o aviso for mesmo necessário.

## 6. Exemplo e lint de layout

O exemplo é o documento que prova o template: dado **real e com fonte** quando
há número ou afirmação (série em `data[]` com `source`), e B-roll de
`examples/assets` só como placeholder declarado. Com narração, copie o bloco
`audio.narration` de um exemplo narrado (o contexto de testes tem a transcrição
`fixtures/context/default.context.json`) e use `wordStart`/`wordEnd`.

```powershell
npm run lint:example -- examples/<slug>-demo.json            # GPU (espera a vez na fila)
npm run lint:example -- examples/<slug>-demo.json --software # sem GPU nem fila
npm run lint:example -- examples/<slug>-demo.json --out C:\temp\lint
```

Um exemplo novo, ou mudado, também passa por testes que o teste do elemento não mostra. Rode-os
antes de dar o exemplo por pronto, em `animation/`:

| O que mudou | Teste |
|---|---|
| Qualquer `examples/*.json` | `node --test tests/transitions.test.ts`: valida e desenha **todos** os exemplos da pasta |
| Uma transcrição em `examples/transcripts/` | O mesmo: todo exemplo carrega a pasta inteira, e um id repetido quebra os outros |
| Exemplo com personagem numa cena | `node --test tests/character-client.test.ts`, e o teste da cena: mão e rosto fora da legenda |

Monta a mesma entrada que a API monta para `POST …/lint` (perfil `lint` do
renderer: área segura, estouro, contraste, flash, trecho parado, gancho e as
checagens estáticas), roda `render/cli.mjs` e imprime as issues. Saída 0 =
sem erros; 1 = há erro (a entrega seria bloqueada); 2 = problema de ambiente
(runtime sem `npm run build`, navegador, FFmpeg). A meta é **0 erros**.
Avisos de área conservadora são aceitáveis quando a posição vem da referência
(legenda a ~72%), e devem ser conscientes; contraste `near` e trecho parado
merecem ajuste. Corrija pelo `path` da issue, que aponta a prop.

## 7. Overlay (alpha)

`constraints.alpha: true` só se o componente desenha **apenas as próprias
formas**, sem fundo de quadro inteiro, para poder ficar sobre um vídeo no modo
overlay ([`overlay.md`](overlay.md)). Elementos que só desenham caixa, texto ou
traço usam `true`; templates, `basic.*`, `texture.*` e `media.*` usam `false`.
Ampliar (`false` → `true`) só aceita mais documentos, e foi feito na F5 sem
versão nova nos elementos que só desenham as próprias formas; reduzir
(`true` → `false`) recusaria revisões já salvas e exige versão nova.

## 8. Versões

Uma versão publicada é **imutável**. Mudou props, regra de duração, `alpha` ou
qualquer pixel de um quadro de um documento existente? Crie `version: N + 1`:
um segundo `defineEntry` no mesmo `manifest.ts` (`xEntryV2`), o componente novo
(`XV2`) registrado ao lado, e as duas ficam no catálogo enquanto houver
revisões que usam a antiga (exemplos: `label.chip` v1/v2, `tech-stage.scene`
v1/v2). Acrescente a versão à lista de `tests/manifest.test.ts`, e
`SCENE_FRAME_PROPS` por versão (`'id@2'`). Teste que os quadros da v1 não
mudaram (a suíte golden da v1 continua passando com os hashes antigos).

Na dúvida entre corrigir no lugar e criar versão nova, crie a versão nova.

## 9. Horizontal (1920 × 1080)

Com `--format horizontal` ou `both`, o esqueleto já sai com os passos 1, 2 e 4 abaixo.
Eles servem também para dar a horizontal a uma entrada que só tem a vertical.

A horizontal é um **arranjo próprio** para a mesma
entrada e a mesma versão: nenhum documento vertical muda, então não é versão
nova. Depois de publicada, mudar a horizontal segue a seção 8. No manifesto, a base é
sempre a vertical, mesmo numa entrada que só aceita a horizontal.

1. **Manifesto.** `constraints.sizes: BOTH_SIZES` (`catalog/define.ts`) e, em
   `formats.horizontal`, só o que muda:

   ```ts
   formats: {
     horizontal: {
       durationRule: WHOLE_HORIZONTAL,                                // o que pode ficar a peça toda, como um fundo
       props: { x: { default: 960, max: 1920 }, y: { default: 540, max: 1080 } },
     },
   },
   ```

   Lista e objeto descem um nível: `{ points: { of: { fields: { x: { max: 1920 } } } } }`.
   Toda prop em pixels precisa de revisão: o meio da vertical (540, 960) é um
   canto da horizontal. Campo compartilhado com template (`fields.ts`) não muda;
   a mudança fica na entrada.
2. **Componente.** `useScreen()` no lugar de 1080 e 1920. `horizontal ? … : …`
   escolhe o arranjo: na tela deitada, o que ficava empilhado vai lado a lado.
   Não estique, não corte e não ponha a peça vertical no meio com barras. A
   vertical precisa sair com o mesmo HTML e os mesmos pixels: não regrave os
   quadros dela.
3. **Leitura.** Apoio com 40 px ou mais e legenda com 56 px ou mais: a tela
   deitada é vista menor. Texto dentro de `textArea`; a faixa da legenda fica livre.
4. **Quadros.** Um exemplo por família, `examples/horizontal-<família>-demo.json`,
   e uma suíte nova com o mesmo nome em `SUITES` (`tests/golden/run.ts`). A página
   segue o tamanho do documento. Modelo: `horizontal-base`.
5. **Teste.** `tests/horizontal.test.ts` já confere os padrões de `x` e `y` de
   toda entrada que aceita a horizontal.

## 10. Quadros dourados (golden)

A suíte guarda o SHA-256 de quadros-chave do exemplo (`tests/golden/<slug>.hashes.json`)
e, sempre, confere o **determinismo**: cada quadro é desenhado duas vezes em
ordens de seek opostas e os dois hashes precisam ser iguais.

```powershell
npm run test:golden -- --suite <slug> --update     # grava (primeira vez, ou depois de mudança aprovada) e
                                                   # a folha artifacts/golden/<slug>.png: olhe antes do commit
npm run test:golden -- --suite <slug>              # confere; --suite a,b,c confere (ou grava) só essas
npm run test:golden -- --suite <slug> --out C:\temp\quadros   # também grava os PNGs
npm run test:golden -- --suite <slug> --frames 0,45 --out …   # outros quadros, só para ver
```

- Escolha os quadros em `SUITES` (`tests/golden/run.ts`): o primeiro (gancho),
  as entradas, o meio e o último de cada cena, e os instantes em que algo
  muda (carimbo, revelação). O scaffold põe uma lista genérica; ajuste-a ao
  exemplo real. `npm run moments` lista esses instantes. Com personagem, um
  quadro por estado e por gesto basta: o quadro que repete os dois não pega
  nada novo.
- Os hashes valem para o ambiente em que foram gravados (versão do
  navegador, modo, plataforma); em outro ambiente só o determinismo é conferido.
- **Grave** ao criar a suíte e quando o visual muda **de propósito**
  (versão nova do template, ou ajuste de um template ainda não usado).
  **Nunca** regrave para fazer um teste passar: uma falha de golden em template
  publicado é regressão até prova em contrário. Olhe o PNG antes e depois (`--out`)
  e escreva no commit/relatório o que mudou e por quê.
- O arquivo de hashes guarda **um** ambiente: grave só na máquina de
  referência (`docs/index.html#animacao-principios`), para não trocar o ambiente
  gravado por outro e perder a comparação.
- `FALHA decodificação` quer dizer que o quadro depende de a imagem ter sido
  decodificada antes de ser desenhada pela primeira vez (típico de JPEG
  desenhado abaixo de ½ do tamanho natural: o Chromium reduz a partir da
  decodificação inteira ou decodifica direto reduzido, e os pixels diferem em
  alguns níveis). A suíte recaptura cada quadro em dois contextos novos do
  navegador (raster antes do `decode()` e `decode()` antes do raster); os dois
  têm de bater com o passe normal. Corrija o caminho da página ou do runtime;
  nunca regrave para esconder. A página de teste decodifica as imagens antes do
  primeiro seek, como o `ready` do runtime.
- O golden desenha pela CPU e não pega a trava da GPU. `lint:example` sem `--software` espera a vez na fila da máquina.
- Superfície nova num kit já entra na suíte `surfaces-<marca>`: grave-a de novo. Para cobrir a versão nova de um
  template ou elemento com o exemplo da antiga, use `templateVersion` ou `elementVersion` em `SUITES`.

## 11. Revisão no Git

1. `git status` antes de editar: arquivos já modificados são do usuário. Só
   toque no que é da tarefa.
2. Depois do trabalho, revise o `git diff` completo: o scaffold edita linhas
   em 3–4 arquivos compartilhados; confira que só acrescentou as linhas da
   entrada nova.
3. Veja o resultado, não só os testes: `--out` do golden gera PNGs; pela API,
   `GET …/revisions/{rev}/frames/{n}` e `…/contact-sheet?samples=6`
   ([`api.md`](api.md)); no Studio, o Player. Olhe no **tamanho de celular**.
4. Nenhum `[scaffold]`, `TODO` genérico ou hash de suíte inventado fica (o teste `no scaffold placeholder survives` confere o primeiro).
5. Rode a validação do `AGENTS.md` para `animation/`: `npm run build`,
   `npm test`, `npm run lint:determinism`, o golden da suíte e, se o
   renderer ou o runtime mudaram, `npm test` em `animation/render` (e o
   `test:integration` com GPU).
6. **Só faça commit se o usuário pedir.** Quando pedir, um commit por mudança
   (o template e seus testes, exemplo, golden, referência e changelog juntos),
   sem arquivos de outras tarefas.

## 12. Checklist de qualidade (sem "cara de IA")

- [ ] A história pediu este template, e há uma referência visual ou um uso real
      em vez de um enfeite genérico.
- [ ] Dá para começar com o conteúdo já legível no quadro 0.
- [ ] Legível no tamanho de celular (texto ≥ 24 px, crítico e legenda ≥ 32 px;
      título bem maior), com
      contraste real no fundo real (B-roll incluído).
- [ ] Áreas seguras respeitadas; avisos de área conservadora só por escolha
      consciente da referência.
- [ ] Texto na tela dentro de 5–10 palavras por segundo
      (`text.reading_speed` avisa acima de 10).
- [ ] Número e afirmação com **dado real e fonte** (`data[]` com `source`);
      sem estatística inventada, sem logos ou marcas de terceiros sem direito.
- [ ] Movimento com propósito e sem flash; entrada e ritmo por prop, para o estilo
      do canal escolher (6–12 quadros é a entrada curta de hoje).
- [ ] Cores e fontes só da marca; sem emoji como ícone (use SVG próprio).
- [ ] Sem texto genérico de exemplo no que for entregue; o exemplo do
      repositório é placeholder declarado.
- [ ] Lint 0 erros; golden com determinismo nos dois sentidos; `npm test`
      verde; documentação (referência, `SKILL.md`, `CHANGELOG.md`) atualizada.
