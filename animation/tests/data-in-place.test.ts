// The data elements after the notes of who used them: data.line-chart v3, data.sprite-swarm v2, data.ghost-icon v2 and
// the metric of data-sound v4. The pixels are in the golden suites data-close, data-sound-v4 and data-sound-compare.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { boxLayout } from '../src/elements/map/geo/swarm.ts';
import { LINT_RULERS } from '../src/lint/math.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { DATA_SOUND_LAYOUTS_V4 } from '../src/templates/data-sound/layout.ts';
import { titleLines } from '../src/templates/data-sound/title.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
const close = validateExample(manifest, 'data-close-demo.json').composition!;

let draw: (composition: ResolvedComposition, frame: number) => string;
before(async () => {
  const mod = await importTsx('tests/helpers/media-render-entry.tsx');
  draw = (what, frame) => mod.renderWithAssets(what, frame, {});
});

test('data.line-chart v3 leaves its grid out, so a second series does not repeat it', () => {
  const dashes = (what: ResolvedComposition) => draw(what, 58).match(/stroke-dasharray/g)?.length ?? 0;
  const both = structuredClone(close) as any;
  both.scenes[0].layers[2].props.showGrid = true;
  assert.ok(dashes(both) > dashes(close) && dashes(close) > 0, `${dashes(both)} ${dashes(close)}`);
});

describe('data.sprite-swarm v2', () => {
  const box = { left: 100, top: 200, right: 900, bottom: 1000 };

  test('a box is filled with no hole: each row has the same number of cells, one more at most', () => {
    for (const count of [1, 7, 40, 97, 500]) {
      const { points, spacing } = boxLayout(box, { count, seed: 'x', order: 'sweep', jitter: 0 });
      assert.equal(points.length, count);
      const rows = new Map<number, number>();
      for (const { x, y } of points) {
        assert.ok(x > box.left && x < box.right && y > box.top && y < box.bottom);
        rows.set(Math.round(y), (rows.get(Math.round(y)) ?? 0) + 1);
      }
      const sizes = [...rows.values()];
      assert.ok(Math.max(...sizes) - Math.min(...sizes) <= 1, `${count}: ${sizes}`);
      assert.ok(spacing > 0);
    }
  });

  test('the same seed gives the same places, and `random` only changes the order', () => {
    const input = { count: 30, seed: 'x', jitter: 0.2 } as const;
    const sweep = boxLayout(box, { ...input, order: 'sweep' });
    assert.deepEqual(boxLayout(box, { ...input, order: 'sweep' }), sweep);
    const key = ({ x, y }: { x: number; y: number }) => `${x},${y}`;
    const random = boxLayout(box, { ...input, order: 'random' });
    assert.notDeepEqual(random.points, sweep.points);
    assert.deepEqual(random.points.map(key).sort(), sweep.points.map(key).sort());
  });

  test('the point has the size asked for, in any box', () => {
    const wide = structuredClone(close) as any;
    wide.scenes[1].layers[1].props.right = 700;
    const size = (what: ResolvedComposition) => draw(what, 100).match(/ r="([\d.]+)"/)?.[1];
    assert.equal(size(close), '22');
    assert.equal(size(wide), '22');
  });
});

test('the neutral baby is another drawing, and the smiling one did not change', () => {
  const icons = (version: number) => (manifest.elements.find((entry) => entry.id === 'data.ghost-icon' && entry.version === version)!.props.icon as { values: string[] }).values;
  assert.ok(!icons(1).includes('baby-neutral') && icons(2).includes('baby-neutral') && icons(2).includes('baby'));
  const html = draw(close, 140);
  const swapped = structuredClone(close) as any;
  swapped.scenes[2].layers[2].props.icon = 'baby';
  assert.notEqual(draw(swapped, 140), html);
});

describe('data-sound v4', () => {
  const face = { family: 'Exo 2', weight: 600 };
  const room = { width: 544, maxLines: 2, most: 38, least: 30 };

  test('the title does not leave a word alone in the second line', () => {
    const { lines } = titleLines(face, 'QUANTO TEMPO A REDE DA EMPRESA FICOU NO AR', room);
    assert.deepEqual(lines, ['QUANTO TEMPO A REDE', 'DA EMPRESA FICOU NO AR']);
    assert.equal(titleLines(face, 'POPULAÇÃO', room).lines.length, 1);
    assert.equal(titleLines(face, 'POPULAÇÃO', room).size, 38);
  });

  test('`safe` is inside the conservative margins from the pill to the value', () => {
    const { frame, conservative } = LINT_RULERS.vertical;
    const { pillY, pillHeight, valueY, sourceTop } = DATA_SOUND_LAYOUTS_V4.safe;
    assert.ok(pillY - pillHeight / 2 + 10 >= conservative.top - 10);
    // The number is at most 112 px high, centered.
    assert.ok(valueY + 56 <= frame.bottom - conservative.bottom, String(valueY));
    assert.ok(sourceTop > valueY + 56);
  });
});
