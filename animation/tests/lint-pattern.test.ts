// The lint of the copies of a motion.pattern: what is wrong in one copy only (src/lint/pattern.ts), and the rules of every
// text read in the time and in the place of its copy (passage.ts, text-wobble.ts, analyze.ts). What the page measures is
// checked in the browser (render/test/integration/moved-layer).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { LayoutLint, VISIBLE_ALPHA } from '../src/lint/analyze.ts';
import { layerMotion } from '../src/lint/passage.ts';
import { PatternLint } from '../src/lint/pattern.ts';
import { TextWobbleLint } from '../src/lint/text-wobble.ts';
import type { MeasuredText } from '../src/lint/types.ts';
import { repoRoot } from './helpers/fixtures.ts';

const FRAMES = 90;
const layer = (id: string, element: string, props: Record<string, unknown>) => ({ id, element: { id: element, version: 1 }, startFrame: 0, endFrame: FRAMES, z: 0, props });
/** A text at (540, 960), moved by `move` and repeated in a column: a copy each 200 px from y 500, ten frames after the one before. */
function column(move: Record<string, unknown>, rule: Record<string, unknown> = {}): ResolvedComposition {
  const place = { kind: 'line', from: { x: 540, y: 500 }, to: { x: 540, y: 1100 } };
  return { fps: 30, width: 1080, height: 1920, durationFrames: FRAMES, scenes: [{ kind: 'layers', startFrame: 0, endFrame: FRAMES, durationFrames: FRAMES, transition: { kind: 'cut' }, layers: [
    layer('a', 'basic.text', {}), layer('b', 'motion.move', { content: ['A'], pivotX: 540, pivotY: 960, ...move }),
    layer('c', 'motion.pattern', { content: 'B', anchorX: 540, anchorY: 960, rule: { count: 4, seed: 1, place, time: { kind: 'delay', frames: 30, order: 'forward' }, ...rule } })] }] } as unknown as ResolvedComposition;
}
const copyText = (index: number, box: [number, number, number, number], overrides: Partial<MeasuredText> = {}): MeasuredText => ({
  scene: 0, layer: 0, copy: { layer: 2, index }, prop: '/text', place: null, role: 'critical', maxLines: 1, ordinal: 0, text: 'Entrega', lines: [{ left: box[0], top: box[1], right: box[2], bottom: box[3] }],
  fontSize: 60, fontWeight: 700, color: [255, 255, 255, 1], opacity: 1, clip: null, strokeWidth: 0, ...overrides,
});

describe('copies of a pattern', () => {
  const lint = () => new PatternLint(column({}));
  const copy = (index: number, inside: boolean, share = 0) => ({ scene: 0, layer: 2, index, inside, ...(share > 0 && { covered: { text: 'Entrega', share } }) });

  test('covered text and copies nobody sees: one warning each, at the worst frame', () => {
    const wrong = lint();
    wrong.add(0, [copy(0, true, 0.3), copy(1, true, 0.2), copy(2, false), copy(3, false)]);
    wrong.add(10, [copy(0, true, 0.6), copy(1, true, 0.25), copy(2, true), copy(3, false)]);
    assert.deepEqual(wrong.issues().map(({ severity, code, path, frame, actual }) => [severity, code, path, frame, actual]), [
      ['warning', 'lint.pattern.text_covered', '/scenes/0/layers/2/props/rule', 10, '60% na cópia 0; 2 cópias com texto coberto'],
      ['warning', 'lint.pattern.copy_off_screen', '/scenes/0/layers/2/props/rule', 0, 'cópia 3'],
    ]);
  });

  test('a corner under another copy, a copy that passes by the screen, and no pattern at all: nothing to say', () => {
    const good = lint();
    good.add(0, [copy(0, true, 0.24), copy(1, false)]);
    good.add(10, [copy(1, true)]);
    good.add(20);
    assert.deepEqual(good.issues(), []);
  });
});

describe('the rules of every text, in a copy', () => {
  const slide = { x: { points: [{ frame: 0, value: -900, curve: 'ease-out' }, { frame: 18, value: 0 }] } };

  test('each copy plays in its own time and stands in its own place', () => {
    const composition = column(slide);
    const alone = layerMotion(composition, VISIBLE_ALPHA)({ scene: 0, layer: 0 })!;
    for (const index of [0, 1, 3]) {
      const motion = layerMotion(composition, VISIBLE_ALPHA)({ scene: 0, layer: 0, copy: { layer: 2, index } })!;
      if (index > 0) assert.equal(motion.at(10 * index - 1).seen, false);
      for (const frame of [0, 7, 18, 40]) {
        const [here, there] = [motion.at(10 * index + frame), alone.at(frame)];
        assert.deepEqual([here.x, here.y, here.seen], [540 + there.x, 500 + 200 * index + there.y, true], `cópia ${index}, quadro ${frame}`);
      }
    }
  });

  test('a copy that comes from outside only crosses the margin; one that stays there is refused, and the rule is what to change', () => {
    const codes = (composition: ResolvedComposition, shift: number) => {
      const layout = new LayoutLint(undefined, undefined, layerMotion(composition, VISIBLE_ALPHA));
      const motion = layerMotion(composition, VISIBLE_ALPHA)({ scene: 0, layer: 0, copy: { layer: 2, index: 1 } })!;
      for (let frame = 0; frame < FRAMES; frame += 5) {
        const { x, y, seen } = motion.at(frame);
        layout.add({ frame, strokes: [], texts: seen ? [copyText(1, [x - 150 + shift, y - 35, x + 150 + shift, y + 35])] : [] }, null);
      }
      return layout.issues().map(({ code, path }) => `${code} ${path}`);
    };
    assert.deepEqual(codes(column(slide), 0), []);
    assert.deepEqual(codes(column(slide), -400), ['lint.safe_area.minimum /scenes/0/layers/2/props/rule/place']);
  });

  test('the same text in two copies is two texts: a small copy does not hide behind a big one', () => {
    const layout = new LayoutLint();
    layout.add({ frame: 0, strokes: [], texts: [copyText(0, [400, 480, 680, 520]), copyText(1, [500, 690, 580, 710], { fontSize: 16 })] }, null);
    const [issue] = layout.issues();
    assert.deepEqual([issue.code, issue.path], ['lint.text.too_small', '/scenes/0/layers/0/props/text']);
    assert.match(issue.message, /da cópia 1/);
  });

  test('the wobble is measured around the turning point of the copy, in its size', () => {
    const shaken = (except: Record<string, unknown>[] = []) => {
      const lint = new TextWobbleLint(column({ rotation: { value: 0, wobble: { amount: 1, hz: 0.5, smooth: 0.8, seed: 7 } } }, except.length > 0 ? { except } : {}));
      lint.add(0, [copyText(0, [240, 450, 840, 550])]);
      return lint.issues().map(({ path }) => path);
    };
    assert.deepEqual(shaken(), []);
    // The same box, of a copy that is somewhere else: far from where it turns.
    assert.deepEqual(shaken([{ index: 0, y: 1400 }]), ['/scenes/0/layers/1/props']);
  });
});

test('the codes of a pattern are in the C# list, as warnings', () => {
  const source = readFileSync(join(repoRoot, 'backend', 'src', 'ClipForge.Core', 'Animation', 'AnimationLint.cs'), 'utf8');
  for (const code of ['lint.pattern.text_covered', 'lint.pattern.copy_off_screen']) assert.equal(source.split(`"${code}"`).length, 3, code);
});
