# Pacote `animation/`: primitivas, runtime, templates e comandos

Referência do pacote TypeScript + React do motor de animação. A especificação
normativa dos contratos está em `docs/index.html` (seção "Motor de animação");
as decisões e as regras de determinismo, em `docs/motor-animacao.md` (§3, §6.2,
§6.4 e §6.5). Este arquivo explica como usar e estender o código.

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

`dist/` é saída de build e fica fora do Git (`animation/.gitignore`). O build é
determinístico: o mesmo commit gera os mesmos bytes e, portanto, o mesmo
`manifestSha256` e o mesmo `bundleSha256`.

Requisitos: Node 24 ou mais novo (o projeto usa o 26, que executa `.ts` com
type stripping). Dependências: `react` e `react-dom` em runtime; `typescript`,
`esbuild`, `@types/react` e `@types/react-dom` em desenvolvimento. Nenhuma
outra dependência entra sem aprovação do usuário.

## Estrutura

Dependências só para baixo, como em `docs/motor-animacao.md` §6.2.

| Pasta | Conteúdo | Depende de |
|---|---|---|
| `src/time/` | `interpolate`, easings e `cubicBezier`, `spring`, `sequence`/`stagger`, `random(seed)` | nada |
| `src/brand/` | Tokens por marca (`pixel.ts`), lista `brands` | nada |
| `src/composition/` | Tipos da composição resolvida e a matemática inteira de µs → quadro | nada |
| `src/validate/` | Leitor JSON estrito, validador do documento e das props | `composition/`, `manifest/types` |
| `src/manifest/` | Tipos, montagem (`buildManifest`) e validador do manifesto | `validate/` |
| `src/runtime/` | `useFrame`, contexto de cena, `<Composition>`, seek, adaptadores, boot | `time/`, `composition/` |
| `src/elements/` | Elementos (`basic.*`, `data.*`, `text.*`, `label.*`, `texture.*`, `ui.*`; os de dados estão em `elements-data.md`, a legenda e os elementos tech em `captions.md` e `template-tech-stage.md`) | `runtime/`, `time/`, `brand/` |
| `src/templates/` | Templates (`basic.title-card`, `data-sound.metric`, `data-sound.sequence`, `tech-stage.scene`; veja `template-data-sound.md` e `template-tech-stage.md`) | `runtime/`, `time/`, `brand/` |
| `src/catalog/` | `entries.ts` (manifestos, sem JSX) e `components.ts` (registro de componentes) | templates e elementos |
| `src/entry/runtime.tsx` | Entrada do bundle do renderer | tudo acima |
| `scripts/` | `build-runtime.ts`, `build-manifest.ts`, `lint-determinism.ts`, `lib/determinism.ts` | — |
| `tests/` | Testes `node:test`; `helpers/` lê as fixtures e empacota `.tsx` com esbuild | — |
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
  assets: { '<assetId>': { kind: 'image', url: 'file:///…' } },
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
  remonta tudo: corte seco). O template recebe `frame − scene.startFrame`; a
  camada recebe o quadro relativo ao próprio início e só aparece em
  `startFrame ≤ quadro da cena < endFrame`, em ordem crescente de `z` (empate
  segue o array).
- Cada wrapper de cena e camada tem `data-cf-local-frame`. O adaptador WAAPI
  pausa todas as animações de `document.getAnimations()` e põe `currentTime` no
  quadro local do wrapper que contém o alvo. Animação CSS por keyframes funciona
  assim; **transição CSS não** (depende do quadro anterior) e é bloqueada pelo
  lint.

### Como o renderer carrega o bundle

1. `npm run build` em `animation/`.
2. Entrada: `animation/dist/runtime/index.html` (é o `runtime.entry` da entrada do
   renderer); o HTML carrega `./runtime.js` como script clássico. ES module não
   serve: o Chromium recusa módulos em `file://`.
3. Antes de navegar, injete o boot com `Page.addScriptToEvaluateOnNewDocument`
   (`window.__clipforgeBoot = {…}`), com URLs `file://` das fontes e assets.
4. Viewport 1080 × 1920 (o rascunho só muda o `deviceScaleFactor`).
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

1. **Pasta:** `src/templates/<grupo>/<nome>/` ou `src/elements/<grupo>/<nome>/`.
2. **Manifesto (`manifest.ts`, sem JSX):** declare com `defineEntry({ id, version,
   name, description, category, durationRule, constraints, props })` e exporte a
   interface das props já com defaults aplicados. Regras:
   - `id` segue `^[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)*$`; o par
     `id` + `version` é único.
   - `constraints.sizes` inclui `{ width: 1080, height: 1920 }`.
   - Cada prop tem `type`, `required` e as restrições do tipo (`text { maxChars,
     maxLines, minChars? }`, `richText` com `maxKeywords?`, `number`/`integer
     { min, max }`, `boolean`, `enum { values }`, `color`, `asset { kinds }`,
     `dataRef`, `list { of, min, max }`, `object { fields }`).
   - Prop obrigatória não tem `default`; default de cor só hex ou token base
     (`bg`, `fg`, `accent`, `muted`); `asset` e `dataRef` não têm default;
     `list.of` não tem `required` nem `default`.
   - `durationRule`: `fixed { frames }`, `range { minFrames, maxFrames }`,
     `perItem { itemsProp, minFramesPerItem, maxFramesPerItem }` (com `itemsProp`
     apontando uma prop `list` de primeiro nível) ou `fromWords`.
3. **Componente (`.tsx`):** `function X({ props }: { props: XProps })`. Todo valor
   animado é função de `useFrame()` com as primitivas de `time/`. Sem estado de
   animação em `useState`/`useRef`/efeitos, sem medição de texto antes de
   `ready`, sem rede, sem fonte que não seja da marca. Texto visível no quadro 0
   quando for gancho. Respeite a área segura (`docs/motor-animacao.md` §6.10).
4. **Registro:** acrescente a entrada em `src/catalog/entries.ts` e o par
   `[entry, Componente]` em `src/catalog/components.ts`. O teste
   `component registry` falha se as listas divergirem.
5. **Versão:** uma versão publicada é imutável. Mudar props, regra de duração ou
   o visual de um quadro existente exige `version + 1` (as duas versões ficam no
   catálogo enquanto houver revisões que usam a antiga).
6. **Testes:** em `tests/render-static.test.ts`, renderize quadros-chave com
   `renderFrame(composition, n)` (react-dom/server) e confira o que é estrutural
   (cena ativa, camadas, textos, pureza: mesma saída em qualquer ordem de
   quadros). Teste de quadro dourado em pixel usa o renderer, via
   `window.__clipforge.seek(n)` e hash da captura.
7. **Manifesto:** `npm run build:manifest` e confira o diff de
   `dist/animation.manifest.json`. Se a entrada também existir no manifesto de
   fixtures (`basic.*`), o teste exige que as duas sejam idênticas; mudar a
   fixture é mudar a especificação (C# e TS juntos).
8. **Validação final:** `npm run build`, `npm test` e `npm run lint:determinism`.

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

Comentários e conteúdo de strings são ignorados (exceto na regra de CSS). Exceção
pontual, revisada no Git, na linha anterior ou na mesma linha:

```ts
// determinism-allow no-date: <motivo concreto>
```
