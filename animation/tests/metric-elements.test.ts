// Metric elements (phase B): the value that counts, the ring, the bars and the timeline. Pixels belong to the golden
// suite `metrics`.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import type { ResolvedComposition, ResolvedDataSeries } from '../src/composition/types.ts';
import { barShares } from '../src/elements/data/bar-reveal/logic.ts';
import { countedValue, countProgress } from '../src/elements/data/count.ts';
import { ringSteps, stepArc } from '../src/elements/data/progress-ring/logic.ts';
import { cameraAt } from '../src/elements/data/timeline-scroll/logic.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const CURVE = [0.2, 0, 0, 1] as const;
const series = (...values: number[]) => ({ id: 's', points: values.map((y, x) => [x, y]) }) as unknown as ResolvedDataSeries;

describe('count', () => {
  test('it stops on the exact number of the data, on the frame of the line', () => {
    assert.equal(countProgress(24, 0, 24, CURVE), 1);
    assert.equal(countedValue(0.1 + 0.2, 1), 0.1 + 0.2);
    assert.ok(countProgress(23, 0, 24, CURVE) < 1);
  });
});

describe('data.progress-ring', () => {
  test('number and step change on the same frame, one item at a time', () => {
    assert.deepEqual(ringSteps(9, [10, 40], 8, CURVE), { done: 0, steps: [0, 0] });
    const first = ringSteps(10, [10, 40], 8, CURVE);
    assert.ok(first.done === 1 && first.steps[0] > 0 && first.steps[1] === 0);
    assert.deepEqual(ringSteps(47, [10, 40], 8, CURVE), { done: 2, steps: [1, 1] });
  });

  test('the arcs and their gaps close the circle', () => {
    const arcs = [0, 1, 2, 3].map((index) => stepArc(index, 4, 0.2));
    assert.ok(Math.abs(arcs.reduce((sum, arc) => sum + arc.sweep + 0.2, 0) - Math.PI * 2) < 1e-9);
    assert.ok(Math.abs(arcs[1].start - (arcs[0].start + arcs[0].sweep + 0.2)) < 1e-9);
  });
});

describe('data.bar-reveal', () => {
  test('the length is the value from zero; a missing point or a negative value fails instead of lying', () => {
    assert.deepEqual(barShares(series(24, 12, 6), ['a', 'b', 'c']).shares, [1, 0.5, 0.25]);
    assert.deepEqual(barShares(series(0, 0), ['a', 'b']).shares, [0, 0]);
    assert.throws(() => barShares(series(24, 12), ['a']), /2 ponto\(s\) para 1 rótulo/);
    assert.throws(() => barShares(series(24, -1), ['a', 'b']), /valor negativo/);
  });
});

describe('data.timeline-scroll', () => {
  test('it leaves for a step on its cue, arrives and stays', () => {
    const cues = [0, 40, 80];
    assert.deepEqual(cameraAt(39, cues, 9, CURVE), { position: 0, current: 0 });
    const leaving = cameraAt(40, cues, 9, CURVE);
    assert.ok(leaving.current === 1 && leaving.position > 0 && leaving.position < 1);
    assert.equal(cameraAt(48, cues, 9, CURVE).position, 1);
    assert.equal(cameraAt(79, cues, 9, CURVE).position, 1);
    assert.equal(cameraAt(200, cues, 9, CURVE).position, 2);
  });
});

describe('metrics example', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  test('validates and draws the same in any seek order, in every brand', () => {
    const { composition, issues } = validateExample(manifest, 'metrics-demo.json');
    assert.deepEqual(issues.filter((issue) => issue.severity === 'error'), []);
    const frames = [0, 12, 59, 75, 134, 150, 209, 230, 359, 405, 549];
    for (const { id } of brands) {
      const own = { ...composition!, brand: id };
      const forward = frames.map((frame) => render.renderFrame(own, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(own, frame)).reverse(), forward);
    }
  });

  test('a whole number of the data never gets decimals, not even while it counts', () => {
    const { composition } = validateExample(manifest, 'metrics-demo.json');
    for (const frame of [0, 5, 11, 23, 59]) {
      const text = render.renderFrame(composition!, frame).replace(/<style[\s\S]*?<\/style>/g, '').replace(/<[^>]+>/g, '');
      assert.ok(!/\d,\d/.test(text), `quadro ${frame}: ${text}`);
    }
  });
});
