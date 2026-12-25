# Pacote `animation/`: primitivas, runtime, templates e comandos

Conteúdo:

- [Comandos](#comandos)
- [Estrutura](#estrutura)
- [Primitivas de tempo (`src/time/`)](#primitivas-de-tempo-srctime)
- [Runtime (`src/runtime/`)](#runtime-srcruntime)
- [Como adicionar um template ou elemento](#como-adicionar-um-template-ou-elemento)
- [Lint de determinismo](#lint-de-determinismo)

Referência do pacote TypeScript + React do motor de animação. A especificação
normativa dos contratos está em `docs/index.html#motor-animacao` (leia a subseção da âncora);
as decisões e as regras de determinismo, em `docs/index.html#animacao-principios`
e `#animacao-pacote`. Este arquivo explica como usar e estender o código.

## Comandos

Rode tudo dentro de `animation/`.

| Comando | O que faz |
|---|---|
| `npm ci` | Instala as versões exatas do `package-lock.json`. |
| `npm run build` | `typecheck` + `build:runtime` + `build:manifest`. |
| `npm run typecheck` | `tsc` sobre `src/` (os scripts e testes rodam por type stripping do Node, sem checagem de tipos). |
| `npm run build:runtime` | Gera `dist/runtime/index.html`, `dist/runtime/runtime.js` (IIFE, React embutido) e `dist/runtime/build-info.json` (SHA-256 dos dois arquivos). |
| `npm run build:manifest` | Gera `dist/animation.manifest.json` e falha se uma fonte de marca faltar, tiver outro SHA-256 ou se o manifesto não validar. |
| `npm test` | `node --test "tests/**/*.test.ts"`: primitivas, fixtures, manifesto, lint, runtime e render estático. |
| `npm run lint:determinism` | Lint de determinismo sobre `src/`; sai com 1 e lista `arquivo:linha:coluna  regra  mensagem`. |
| `npm run new -- template\|element <grupo>.<nome> --format vertical\|horizontal\|both` | Scaffold de um template ou elemento novo no formato pedido: arquivos, exemplo, suíte golden e registro no catálogo (`--dry-run` só lista; sem `--format`, pergunta). Guia em [`new-template.md`](new-template.md). |
| `npm run lint:example -- examples/<arquivo>.json` | Lint de layout do exemplo pelo renderer real (perfil `lint`, GPU, na vez da fila da máquina; `--software` dispensa as duas; `--out <pasta>` guarda `lint.json`). Sai com 1 se houver erro. |
| `npm run sheet -- <doc>.json --out <folha>.jpg` | Quadros do documento lado a lado, antes de renderizar (nove, ou `--frames 0,30,60`). Com `--seeds 1,2,3,4,5,6`, a folha de variações de um `motion.pattern`: uma linha por semente. Usa a CPU: sem trava e sem fila. `--keep <pasta>` guarda os quadros inteiros. |
| `npm run preview -- --list` ou `--out <pasta> [--item <id>@<versão>]` | Uma imagem de cada item do catálogo, para a biblioteca (`python -m library previews`). Todo item precisa estar num exemplo de `animation/examples`; peça solta vai em `parts-demo.json`, e um teste cobra. |
| `npm run curves -- <doc>.json --layer <id\|cena/camada>[=<título>] --out <gráfico>.png` | Como uma camada se move: o lugar e a velocidade no tempo, com os pontos em segundos, quadros e palavras, e o que cada trecho faz, em frases. `cena/camada` conta do 0. Repita `--layer` para comparar duas na mesma escala. Usa a CPU, sem fila. |
| `npm run path:nodes -- --shape <forma> --box <x,y,largura,altura>` ou `--svg <arquivo>` | Escreve na tela os nós de uma forma pronta, ou da linha de um SVG, para colar no `path` de um documento. `--help` mostra as formas. |
| `npm run path -- <doc>.json --layer <id\|cena/camada>[=<título>] --out <trajeto>.png` | Por onde anda uma camada levada por `motion.path` ou `map.route`, sobre um quadro da peça: sentido, uma marca a cada 0,1 s, o tempo em cada nó e avisos. Mostre ao usuário antes do vídeo. Usa a CPU, sem fila. |
| `npm run moments -- <doc>.json` | Quando cada coisa acontece: o quadro de cada cena, frase da narração, estado de personagem e prop presa a uma palavra ou a um quadro. `--areas` mede por software a caixa que cada texto, objeto e personagem ocupa nesses quadros (ou nos de `--frames`), para escolher o lugar da legenda; `--json <arquivo>` guarda os mesmos dados. |
| `npm run import:example -- examples/<arquivo>.json --name <projeto>` | Salva um exemplo num projeto pela API aberta: importa os arquivos dele, troca os `assetId` e grava a revisão (`--project <id>` usa um projeto que existe; `--api` muda o endereço). Exemplo com narração ou música é recusado antes de criar o projeto: elas entram pela API ([`api.md`](api.md)). |
| `npm run poses -- <personagem> --out <folha>.jpg` | Todos os estados de um personagem numa folha: para a direita, para a esquerda e em silhueta. Serve para ver se duas poses se distinguem sem o rosto. Usa a CPU. Sem personagem, lista os que existem |
| `npm run render:example -- <doc>.json --out <v>.mp4` | MP4 de rascunho do exemplo, pela fila da máquina. `--full` faz em 1080 × 1920, ainda sem som. `--hashes <a>.json` guarda o hash de cada quadro; `--repeat 2` renderiza de novo e lista os quadros que mudaram, com o PSNR (sai com 1); `--replace` guarda o vídeo anterior como `<v>.anterior-1.mp4`. |
| `npm run compare:hashes -- a.json b.json` | Compara só os quadros de dois arquivos de `--hashes`. Sai com 0 se iguais, 1 se diferentes. |
| `npm run test:tilted-text` | Lint de texto girado e em perspectiva num Chromium real, por software: cantos, tamanho e contraste. |
| `npm run test:golden -- --suite <nome>` | Quadros dourados: determinismo em dois sentidos de seek e hashes gravados (`--update` grava, `--out <pasta>` guarda PNGs). Veja [`template-data-sound.md`](template-data-sound.md). |

`dist/` é saída de build e fica fora do Git (`animation/.gitignore`). O build é
determinístico: o mesmo commit gera os mesmos bytes e, portanto, o mesmo
`manifestSha256` e o mesmo `bundleSha256`.

Requisitos: Node 24 ou mais novo (o projeto usa o 26, que executa `.ts` com
type stripping). Dependências: `react` e `react-dom` em runtime; `typescript`,
`esbuild`, `@types/react` e `@types/react-dom` em desenvolvimento. Nenhuma
outra dependência entra sem aprovação do usuário.

## Estrutura

Dependências só para baixo, como em `docs/index.html#animacao-pacote`.

| Pasta | Conteúdo | Depende de |
|---|---|---|
| `src/time/` | `interpolate`, easings e `cubicBezier`, `spring`, `sequence`/`stagger`, `random(seed)` | nada |
| `src/brand/` | Tokens por marca (`pixel.ts`), lista `brands` | nada |
| `src/composition/` | Tipos da composição resolvida e a matemática inteira de µs → quadro | nada |
| `src/validate/` | Leitor JSON estrito, validador do documento e das props | `composition/`, `manifest/types` |
| `src/manifest/` | Tipos, montagem (`buildManifest`) e validador do manifesto | `validate/` |
| `src/runtime/` | `useFrame`, contexto de cena, `<Composition>`, seek, adaptadores, boot | `time/`, `composition/` |
| `src/elements/` | Elementos, um por pasta `<grupo>/<nome>/` (`basic`, `data`, `diagram`, `label`, `map`, `media`, `text`, `texture`, `ui`; veja as referências `elements-*.md`, `captions.md` e `template-tech-stage.md`) | `runtime/`, `time/`, `brand/` |
| `src/templates/` | Templates, um por pasta `<família>/<nome>/` (lista no manifesto e nas referências `template-*.md` e `narrative-structures.md`) | `runtime/`, `time/`, `brand/` |
| `src/catalog/` | `entries.ts` (manifestos, sem JSX) e `components.ts` (registro de componentes) | templates e elementos |
| `src/entry/runtime.tsx` | Entrada do bundle do renderer | tudo acima |
| `scripts/` | `build-runtime.ts`, `build-manifest.ts`, `lint-determinism.ts`, `new-template.ts` (scaffold), `lint-example.ts`, `lib/` | — |
| `tests/` | Testes `node:test`; `helpers/` lê as fixtures e empacota `.tsx` com esbuild; `golden/` tem o harness de quadros dourados | — |
| `fixtures/` | Fixtures compartilhadas com o validador em C#. **Nunca edite para passar um teste.** | — |
| `render/` | Renderer Node (documentado em `renderer-cli.md`) | só o bundle |

Pontos de entrada para o frontend (F3): `src/index.ts` e os subcaminhos
`./time`, `./validate`, `./manifest` e `./runtime` do `package.json`, apontando
para os fontes TypeScript. O pacote tem a própria cópia do React; ao importar
pelo alias do Vite, deduplique o React (`resolve.dedupe`) para não haver duas
instâncias.

## Primitivas de tempo (`src/time/`)

Tudo é função pura dos argumentos: dá para calcular qualquer quadro direto,
em qualquer ordem.

```ts
import { interpolate, progress, interpolateColor, Easing, cubicBezier, spring, springSettleFrame, sequence, activeSlot, stagger, random, randomRange, randomInt, createRandom } from '…/time/index.ts';

interpolate(frame, [0, 12], [28, 0]);                        // clamp nos dois lados por padrão
interpolate(frame, [0, 10, 20], [0, 1, 0], { easing: Easing.out(Easing.cubic) });
interpolate(frame, [0, 10], [0, 100], { extrapolateRight: 'extend' }); // ou 'identity'; clamp: false = extend
progress(frame, from, duration, easing?);                    // 0..1 com clamp
interpolateColor(t, '#000000', '#FFFFFF');

cubicBezier(0.16, 1, 0.3, 1);       // igual ao cubic-bezier() do CSS; x1 e x2 em [0, 1]
Easing.css.ease / easeIn / easeOut / easeInOut;
Easing.quad, cubic, quart, quint, sine, circle, expo, poly(n), back(s), in(fn), out(fn), inOut(fn)

spring({ frame, fps, from: 0.94, to: 1, config: { mass, stiffness, damping, overshootClamping }, delay, durationInFrames });
springSettleFrame(fps, config);     // primeiro quadro estável

sequence([30, 45, 15], { offset, gap });   // [{ index, from, durationInFrames, to }]
activeSlot(slots, frame);
stagger(count, { each, from, order: 'forward' | 'reverse' | 'center' | 'edges' });

random('grain-' + frame);           // [0, 1), igual em toda chamada com a mesma semente
randomRange(seed, min, max); randomInt(seed, min, max);
createRandom(seed).next();          // fluxo; crie dentro do render, nunca guarde entre quadros
```

O `spring` usa a solução fechada do oscilador amortecido, não integração passo a
passo. Por isso `seek(200)` direto dá o mesmo valor que tocar de 0 a 200.
O teste `stable reference values` congela os valores de `random`: se o algoritmo
mudar, todo render que usa `random` muda.

## Runtime (`src/runtime/`)

Contrato v1 (`docs/index.html#animacao-runtime`):

```ts
// Antes do bundle: o host define o boot.
window.__clipforgeBoot = {
  composition,                                      // composição resolvida (validador)
  fonts: [{ token: 'display', family: 'Exo 2', url: 'file:///…/Exo2-VF.ttf', weight: '100 900', style: 'normal' }],
  assets: { '<assetId>': { kind: 'image', url: 'file:///…' } },   // Lottie leva também `data`
};
// O bundle define, de forma síncrona:
window.__clipforge = { contractVersion: 1, durationFrames, ready, seek(frame) };
```

- `ready` resolve depois de `FontFace.load()` de cada fonte (faces iguais são
  carregadas uma vez), `decode()` de cada asset de imagem, montagem do quadro 0 e
  leitura de layout. Rejeita com `Error` cuja mensagem começa pelo código:
  `runtime.boot_missing`, `runtime.font_load_failed`, `runtime.asset_load_failed`,
  `runtime.composition_unsupported` (template, elemento, marca ou transição que
  este bundle não tem) ou `runtime.render_failed` (exceção ao desenhar).
- `seek(frame)` aceita inteiros de 0 a `durationFrames − 1`
  (`runtime.seek_out_of_range` fora disso) e rejeita `runtime.seek_concurrent`
  se chamado antes do anterior resolver. Um `seek` antes de `ready` espera o
  `ready`. Ordem: commit síncrono do React (`flushSync`) → adaptadores seekable →
  decodificação das `<img>` novas → leitura de layout. Só promises: rAF e timers
  não disparam com `beginFrame`.
- Só a cena ativa fica montada (chave = id da cena, então a troca de cena
  remonta tudo: corte seco). Enquanto uma cena entra com transição, a anterior
  fica montada com ela, no último quadro (`src/runtime/transitions.ts`). O template recebe `frame − scene.startFrame`; a
  camada recebe o quadro relativo ao próprio início e só aparece em
  `startFrame ≤ quadro da cena < endFrame`, em ordem crescente de `z` (empate
  segue o array).
- Cada wrapper de cena e camada tem `data-cf-local-frame`. O adaptador WAAPI
  pausa todas as animações de `document.getAnimations()` e põe `currentTime` no
  quadro local do wrapper que contém o alvo. Animação CSS por keyframes funciona
  assim; **transição CSS não** (depende do quadro anterior) e é bloqueada pelo
  lint. O adaptador Lottie confirma o quadro de cada player montado e decodifica
  as imagens embutidas ([`elements-lottie.md`](elements-lottie.md)).

### Como o renderer carrega o bundle

1. `npm run build` em `animation/`.
2. Entrada: `animation/dist/runtime/index.html` (é o `runtime.entry` da entrada do
   renderer); o HTML carrega `./runtime.js` como script clássico. ES module não
   serve: o Chromium recusa módulos em `file://`.
3. Antes de navegar, injete o boot com `Page.addScriptToEvaluateOnNewDocument`
   (`window.__clipforgeBoot = {…}`), com URLs `file://` das fontes e assets.
4. Viewport do tamanho do documento, 1080 × 1920 ou 1920 × 1080 (o rascunho só muda o `deviceScaleFactor`).
5. `await window.__clipforge.ready`; para cada quadro,
   `await window.__clipforge.seek(n)` e capture.
6. `bundleSha256` = SHA-256 de `runtime.js` (também em `build-info.json`).

O Player do Studio (F3) usa o mesmo `<Composition composition frame environment components>`
com `components` de `src/catalog/components.ts` e um `RenderEnvironment`
(cores da marca, família por token de fonte, URLs dos assets).

O próprio `<Composition>` envolve a cena com `DataSeriesProvider`
(`src/runtime/data.tsx`) e fornece `composition.data`. O renderer e o Player
resolvem `dataRef` do mesmo jeito; o host não precisa (nem deve) fornecer as
séries.

### Hooks para templates e elementos

```tsx
const frame = useFrame();                       // quadro relativo à cena/camada/Sequence
const { frame, fps, durationInFrames, absoluteFrame } = useFrameInfo();
const scene = useScene();                       // cena resolvida ativa
const { width, height, horizontal, textArea } = useScreen(); // tela do documento; nunca escreva 1080 ou 1920
const color = useColor(props.background);       // token da marca ou #RRGGBB → hex
const family = useFontFamily('display');        // família carregada, sem fallback
const url = useAssetUrl(props.image);           // URL do asset do boot
const series = useDataSeries(props.series);     // série de data[] de uma prop dataRef obrigatória
const maybe = useOptionalDataSeries(props.ref); // dataRef opcional: undefined quando a prop falta
const words = useNarrationWords();              // palavras da transcrição (composition.words), [] sem narração
<Sequence from={10} durationInFrames={20}>…</Sequence>  // desloca o quadro e desmonta fora da janela
```

`useDataSeries`, `useOptionalDataSeries` e `DataSeriesProvider` vêm de
`src/runtime/data.tsx` (exportados por `./runtime` e por `src/index.ts`). Os
hooks leem as séries que o `<Composition>` fornece; série ausente, ou hook fora
de uma `<Composition>`, lança `runtime.render_failed` em vez de desenhar um
gráfico vazio. `DataSeriesProvider` só é necessário para desenhar um elemento
fora de um `<Composition>` (por exemplo, num teste isolado).

## Como adicionar um template ou elemento

O passo a passo completo (quando criar ou reaproveitar, scaffold, manifesto,
regras de determinismo, lint, versões, quadros dourados, revisão no Git e
checklist de qualidade) está em [`new-template.md`](new-template.md). Resumo:

1. Pergunte a tela ao usuário, ou leia do projeto, e rode
   `npm run new -- template <família>.<nome> --format <vertical|horizontal|both>`
   (ou `element <grupo>.<nome>`). Ele cria o manifesto, o componente, a lógica pura, o teste, o exemplo e a suíte
   golden, e registra a entrada em `src/catalog/entries.ts`,
   `src/catalog/components.ts`, `tests/golden/run.ts` e (template)
   `tests/manifest.test.ts`. O teste `component registry` falha se as duas
   listas do catálogo divergirem.
2. Reescreva o esqueleto para a história real e rode `npm run build`,
   `npm test` e `npm run lint:determinism`.
3. `npm run lint:example -- examples/<slug>-demo.json` (0 erros) e
   `npm run test:golden -- --suite <slug> --update`.
4. Uma versão publicada é imutável: mudar props, regra de duração ou o visual
   de um quadro existente exige `version + 1`, com as duas no catálogo.

Se a entrada também existir no manifesto de fixtures (`basic.*`), o teste exige
que as duas sejam idênticas; mudar a fixture é mudar a especificação (C# e TS
juntos).

Para uma marca nova: `src/brand/<id>.ts` com cores (`bg`, `fg`, `accent`, `muted`
obrigatórios), fontes `display` e `body` com arquivo local do kit, licença livre
e `sha256` (o build confere com o arquivo) e tokens de movimento; inclua em
`brands` (`src/brand/index.ts`). Nunca baixe fonte; sem fonte local livre, pare e
peça ao usuário.

## Lint de determinismo

`npm run lint:determinism` varre todo `src/` (não só `elements/` e `templates/`):

| Regra | Bloqueia |
|---|---|
| `no-date` | `Date` (`Date.now()`, `new Date()`) |
| `no-math-random` | `Math.random` (use `random(seed)`) |
| `no-performance-now` | `performance.now` |
| `no-set-timeout`, `no-set-interval`, `no-set-immediate` | timers |
| `no-request-animation-frame` | `requestAnimationFrame`, `cancelAnimationFrame`, `requestIdleCallback` |
| `no-fetch`, `no-network-api` | `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon` |
| `no-css-transition` | `transition:` (e variantes) em `elements/` e `templates/`, inclusive dentro de strings de CSS |
| `no-resting-transform` | `transform` calculado que continua escrito depois da entrada: o quadro parado sai diferente conforme a ordem dos quadros. Escreva-o só enquanto a peça se move (`...(dy !== 0 && { transform })`). Os já publicados estão numa lista que só diminui. |

Comentários e conteúdo de strings são ignorados (exceto na regra de CSS). Exceção
pontual, revisada no Git, na linha anterior ou na mesma linha:

```ts
// determinism-allow no-date: <motivo concreto>
```
