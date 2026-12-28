// text.formula-block: catalog registration, pure logic, example validation and the purity of the static render.
// The TeX grammar and the space between terms are in tex.test.ts; pixels belong to the golden suite `text-formula-block`.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import { MATH_FONTS } from '../src/brand/math-fonts.ts';
import { elementEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { KATEX_CSS } from '../src/elements/text/formula-block/katex-css.ts';
import { EMPHASIS_FRAMES, emphasisAmount, layoutTerms, termEntrance } from '../src/elements/text/formula-block/logic.ts';
import { TEX_PROPS } from '../src/validate/tex.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const DEMO = 'text-formula-block-demo.json';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

describe('text.formula-block', () => {
  test('is in the catalog, and the TeX prop of each version is under the grammar', () => {
    const entries = elementEntries.filter((entry) => entry.id === 'text.formula-block');
    assert.deepEqual(entries.map(({ version }) => version), [1, 2]);
    for (const { version } of entries) {
      assert.deepEqual(TEX_PROPS[`text.formula-block@${version}`], ['terms/*/tex']);
      const { terms } = manifest.elements.find((entry) => entry.id === 'text.formula-block' && entry.version === version)!.props;
      assert.ok(terms.type === 'list' && terms.of.type === 'object' && terms.of.fields.tex.type === 'text');
    }
  });

  test('every brand has the formula fonts, after the text fonts, and the stylesheet names no other family', () => {
    for (const brand of brands) {
      assert.equal(brand.fonts[0].token, 'display');
      for (const font of MATH_FONTS) assert.ok(brand.fonts.some((f) => f.token === font.token && f.sha256 === font.sha256), `${brand.id} sem ${font.token}`);
    }
    assert.ok(KATEX_CSS.includes('KaTeX_Main'));
    assert.ok(!/serif|url\(/.test(KATEX_CSS));
  });

  test('terms enter staggered from the previous one; `at` and `newLine` win', () => {
    const lines = layoutTerms([{ tex: 'a', newLine: false }, { tex: '=', newLine: false }, { tex: 'b', at: 50, newLine: true }, { tex: 'c', newLine: false }], 10);
    assert.deepEqual(lines.map((line) => line.map(({ index, at }) => [index, at])), [[[0, 0], [1, 10]], [[2, 50], [3, 60]]]);
    assert.equal(lines[0][1].tex, '{}=');
  });

  test('the entrance is visible on its first frame, settles and holds', () => {
    assert.equal(termEntrance(9, 10, 12, 96).opacity, 0);
    assert.ok(termEntrance(10, 10, 12, 96).opacity > 0.1);
    assert.deepEqual(termEntrance(22, 10, 12, 96), { opacity: 1, dy: 0 });
    assert.deepEqual(termEntrance(10, 10, 0, 96), { opacity: 1, dy: 0 });
  });

  test('the highlight goes on and, with an end, off', () => {
    assert.equal(emphasisAmount(500, {}), 0);
    assert.equal(emphasisAmount(20, { emphasisAt: 20 }), 0);
    assert.equal(emphasisAmount(20 + EMPHASIS_FRAMES, { emphasisAt: 20 }), 1);
    assert.equal(emphasisAmount(60 + EMPHASIS_FRAMES, { emphasisAt: 20, emphasisEnd: 60 }), 0);
  });

  test('the example validates without issues', () => {
    const result = validateExample(manifest, DEMO);
    assert.deepEqual(result.issues, []);
    assert.ok(result.composition);
  });

  test('every term carries its lint mark, and any seek order gives the same markup', () => {
    const composition = validateExample(manifest, DEMO).composition!;
    const first = render.renderFrame(composition, 0);
    for (let i = 0; i < 5; i++) assert.ok(first.includes(`data-cf-text="/terms/${i}/tex"`));
    assert.ok(!first.includes('katex-error'));
    const frames = [0, 6, 30, 99, 100, 199];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    const backward = [...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse();
    assert.deepEqual(forward, backward);
  });
});
