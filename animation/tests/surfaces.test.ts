// Named surfaces of the brands (src/brand/surfaces.ts): what is written on each ground reads on it, the ground layer
// decides for the whole scene, and the dark ground, the default, changes nothing.
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import { resolveSurface } from '../src/brand/surfaces.ts';
import type { Brand, BrandSurface, SurfaceName } from '../src/brand/types.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { chartInk } from '../src/elements/data/line-chart/ink.ts';
import { contrastRatio, relativeLuminance } from '../src/lint/math.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const luminance = (hex: string) => relativeLuminance(...([1, 3, 5].map((at) => Number.parseInt(hex.slice(at, at + 2), 16)) as [number, number, number]));
const ratio = (a: string, b: string) => contrastRatio(luminance(a), luminance(b));

/** Invented for the test, not a proposal for any brand. */
const LIGHT: BrandSurface = {
  ground: '#DDDDDD',
  ink: '#0A0A0A',
  inkSoft: '#272727',
  accent: '#8A0F18',
  outline: '#BE1622',
  track: '#AAAAAA',
  card: { fill: '#FFFFFF', ink: '#0A0A0A', inkSoft: '#272727', accent: '#8A0F18', borderColor: '#0A0A0A', borderAlpha: 0.2 },
  plane: '#CFCFCF',
  shadow: '#B4B4B4',
  keyword: 'color',
  block: { fill: '#BE1622', ink: '#FFFFFF' },
  caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: '#BE1622', ink: '#FFFFFF', ring: { color: '#FFFFFF', width: 4 } } },
  texture: { color: '#0A0A0A', alpha: 0.05 },
  glow: { color: '#FFFFFF', alpha: 0.4 },
  topLight: 0,
  logo: 'color',
};

describe('surfaces of the kits', () => {
  test('everything written on a surface reads on it', () => {
    for (const brand of brands) {
      for (const name of Object.keys(brand.surfaces) as SurfaceName[]) {
        const s = resolveSurface(brand, name);
        const at = `${brand.id}/${name}`;
        for (const [where, on, inks] of [['fundo', s.ground, s], ['segundo tom', s.plane, s], ['card', s.card.fill, s.card]] as const) {
          for (const ink of ['ink', 'inkSoft', 'accent'] as const) {
            const minimum = where === 'segundo tom' && ink === 'accent' ? 3 : 4.5;
            assert.ok(ratio(inks[ink], on) >= minimum, `${at}: ${ink} no ${where} tem ${ratio(inks[ink], on).toFixed(2)}`);
          }
        }
        // Lines, not text.
        assert.ok(ratio(s.outline, s.ground) >= 3, `${at}: contorno`);
        assert.ok(ratio(s.block.ink, s.block.fill) >= 4.5, `${at}: bloco`);
        for (const [tone, pair] of Object.entries(s.caption)) {
          assert.ok(ratio(pair.ink, pair.fill) >= 4.5, `${at}: legenda ${tone}`);
          // A filled shape, whose text has the contrast above: the red pill on the black mat and blanket is 2.7 to 2.9.
          assert.ok(pair.ring || ratio(pair.fill, s.ground) >= 2.5, `${at}: a pílula ${tone} se separa do fundo`);
        }
      }
    }
  });

  test('the axis of a chart reads on every ground, and on dark keeps the ink of v1', () => {
    for (const brand of brands) {
      for (const name of Object.keys(brand.surfaces) as SurfaceName[]) {
        const surface = resolveSurface(brand, name);
        const ink = chartInk(surface);
        const ground = name === 'dark' ? '#000000' : surface.ground;
        for (const role of ['tickPassed', 'tickLabelFuture', 'scaleLabel', 'head'] as const) {
          assert.ok(ratio(ink[role], ground) >= 4.5, `${brand.id}/${name}: ${role} tem ${ratio(ink[role], ground).toFixed(2)}`);
        }
      }
    }
  });

  test('dark keeps every token of the kit, so no published document changes', () => {
    for (const brand of brands) {
      const { tokens } = resolveSurface(brand, 'dark');
      for (const [token, color] of Object.entries(tokens)) assert.equal(color, brand.colors[token], `${brand.id}/${token}`);
    }
  });

  test('another surface moves the neutral tokens and leaves the brand colors', () => {
    const kit: Brand = { ...brands.find((brand) => brand.id === 'pixel')!, surfaces: { dark: brands[0].surfaces.dark, light: LIGHT } };
    const { tokens } = resolveSurface(kit, 'light');
    assert.equal(tokens.bg, LIGHT.ground);
    assert.equal(tokens.fg, LIGHT.ink);
    assert.equal(tokens.muted, LIGHT.inkSoft);
    assert.equal(tokens.graphite, LIGHT.plane);
    assert.equal(tokens.accent, undefined);
  });
});

describe('the ground layer decides for the scene', () => {
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string; brands: readonly Brand[] };
  let demo: ResolvedComposition;
  let kit: Brand;
  before(async () => {
    render = await importTsx('tests/helpers/render-entry.tsx');
    demo = validateExample(JSON.parse(generateManifestText()) as AnimationManifest, 'sign-off-demo.json').composition!;
    kit = render.brands.find((brand) => brand.id === 'pixel')!;
  });
  after(() => delete kit.surfaces.teste);

  /** The same example with every ground on another surface. */
  const on = (surface: SurfaceName): ResolvedComposition => ({
    ...demo,
    scenes: demo.scenes.map((scene) =>
      scene.kind !== 'layers' ? scene : { ...scene, layers: scene.layers.map((layer) => (layer.element.id === 'texture.brand-ground' ? { ...layer, props: { ...layer.props, surface } } : layer)) },
    ),
  });

  test('a surface the kit does not have fails by name, never falls back to dark', () => {
    assert.throws(() => render.renderFrame(on('teste'), 60), /a marca pixel não tem a superfície "teste"; o kit tem dark, accent, mat, light/);
  });

  test('the layers above take the inks of the ground', () => {
    kit.surfaces.teste = LIGHT;
    const html = render.renderFrame(on('teste'), 60);
    assert.ok(html.includes(`background:${LIGHT.ground}`));
    assert.ok(html.includes(`color:${LIGHT.ink}`), 'the slogan is written in the ink of the surface');
    assert.ok(html.includes(`background:${LIGHT.block.fill};color:${LIGHT.block.ink}`), 'the pill too');
    // Each scene has its own: nothing leaks from one document to the next.
    assert.ok(render.renderFrame(demo, 60).includes('color:#FFFFFF'));
  });

  test('a surface may have any name, and an inherited key is not one', () => {
    kit.surfaces.gray = LIGHT;
    assert.ok(render.renderFrame(on('gray'), 60).includes(`background:${LIGHT.ground}`));
    delete kit.surfaces.gray;
    assert.throws(() => render.renderFrame(on('constructor'), 60), /não tem a superfície "constructor"/);
  });

  test('the phase caption takes the pair, and the ring, of the surface', () => {
    const captions = validateExample(JSON.parse(generateManifestText()) as AnimationManifest, 'caption-brand-demo.json').composition!;
    const irisac = render.brands.find((brand) => brand.id === 'irisac')!;
    // Frame 20 is in the problem scene and frame 80 in the solution one.
    assert.match(render.renderFrame(captions, 20), /color:#0A0A0A;background:#F07A8D/);
    assert.match(render.renderFrame(captions, 80), /color:#FFFFFF;background:#C63651/);
    assert.doesNotMatch(render.renderFrame(captions, 150), /background:#(F07A8D|C63651)/, 'phrase has no pill');
    const dark = irisac.surfaces.dark;
    irisac.surfaces.dark = { ...dark, caption: LIGHT.caption };
    try {
      assert.match(render.renderFrame(captions, 80), /background:#BE1622[^>]*box-shadow:0 0 0 4px #FFFFFF/);
    } finally {
      irisac.surfaces.dark = dark;
    }
  });

  test('the versions that follow the ground draw the same HTML as the old ones on dark', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const example = validateExample(manifest, 'surface-ink-demo.json').composition!;
    const [scene] = example.scenes;
    assert.ok(scene.kind === 'layers');
    const [ground, ...pieces] = scene.layers;
    assert.equal(pieces.length, 9);
    // What the old versions had as a default, or required, in the brand accent.
    const OLD: Record<string, Record<string, unknown>> = {
      'data.line-chart': { color: 'accent' },
      'label.chip': { textColor: 'fg' },
      'label.speed-badge': { background: 'accent' },
      'text.number-badge': { background: 'accent', textColor: 'fg' },
      'text.selection-box': { color: 'accent' },
      'ui.cta-end-card': { background: 'accent' },
      'ui.reaction-mascot': { color: 'accent', alertColor: 'fg' },
    };
    const draw = (layer: (typeof pieces)[number]) =>
      render.renderFrame({ ...example, scenes: [{ ...scene, layers: [{ ...ground, props: { ...ground.props, surface: 'dark' } }, layer] }] }, 55);
    for (const piece of pieces) {
      const { id, version } = piece.element;
      const old = draw({ ...piece, element: { ...piece.element, version: version - 1 }, props: { ...piece.props, ...OLD[id] } });
      assert.equal(draw(piece), old, `${id}@${version}`);
    }
  });

  test('a logo version the kit does not have fails instead of drawing the one of another ground', () => {
    kit.surfaces.teste = { ...LIGHT, logo: 'branca' };
    assert.throws(() => render.renderFrame(on('teste'), 60), /não tem logotipo em vetor para a superfície teste/);
  });
});
