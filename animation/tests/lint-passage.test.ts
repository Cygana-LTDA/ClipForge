// Text that a motion.move brings from outside the screen (src/lint/passage.ts). The cases are shared with C#, which
// picks the frames that are measured (AnimationLintTests).
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { sampleFrames } from '../scripts/lint-example.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { LayoutLint, VISIBLE_ALPHA } from '../src/lint/analyze.ts';
import { layerMotion } from '../src/lint/passage.ts';
import type { MeasuredText, Rect } from '../src/lint/types.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

interface Fixture {
  durationFrames: number;
  box: Rect;
  cases: { name: string; accepted: boolean; move: Record<string, unknown>; frames: number[] }[];
}
const { durationFrames, box, cases }: Fixture = JSON.parse(readFileSync(join(fixturesRoot, 'lint', 'passages.json'), 'utf8'));

const layer = (id: string, element: string, props: Record<string, unknown>) =>
  ({ id, element: { id: element, version: 1 }, startFrame: 0, endFrame: durationFrames, z: 0, props });

const composed = (move: Record<string, unknown>, host = 'motion.move') => ({
  fps: 30, durationFrames,
  scenes: [{ kind: 'layers', startFrame: 0, endFrame: durationFrames, durationFrames, transition: { kind: 'cut' },
    layers: [layer('a', 'basic.text', {}), layer('b', host, { content: 'A', ...move })] }],
}) as unknown as ResolvedComposition;

/** What the page would measure: the box carried by the same values. */
function lint(composition: ResolvedComposition, move: Record<string, unknown>, overrides: Partial<MeasuredText> = {}): string[] {
  const motion = layerMotion(composed(move), VISIBLE_ALPHA)({ scene: 0, layer: 0 })!;
  const layout = new LayoutLint(undefined, undefined, layerMotion(composition, VISIBLE_ALPHA));
  for (const frame of sampleFrames(composition)) {
    const { x, y, seen } = motion.at(frame);
    const line = { left: box.left + x, right: box.right + x, top: box.top + y, bottom: box.bottom + y };
    layout.add({ frame, strokes: [], texts: [{ scene: 0, layer: 0, prop: '/text', place: null, role: 'critical', maxLines: 1, ordinal: 0, text: 'Título',
      lines: [line], fontSize: 90, fontWeight: 700, color: [255, 255, 255, 1], opacity: seen ? 1 : 0, clip: null, strokeWidth: 0, ...overrides }] }, null);
  }
  return layout.issues().map((issue) => issue.code);
}

describe('text that crosses the edge of the safe area', () => {
  for (const { name, accepted, move, frames } of cases) {
    test(`${name}: ${accepted ? 'accepted' : 'refused'}`, () => {
      const composition = composed(move);
      assert.deepEqual(sampleFrames(composition), frames);
      const codes = lint(composition, move);
      assert.equal(codes.includes('lint.safe_area.minimum'), !accepted, codes.join());
      if (accepted) assert.deepEqual(codes, []);
    });
  }

  test('only for motion.move, and the other rules go on', () => {
    const [{ move }] = cases;
    assert.deepEqual(lint(composed(move, 'motion.other'), move), ['lint.safe_area.minimum']);
    assert.deepEqual(lint(composed(move), move, { fontSize: 20 }), ['lint.text.too_small']);
  });

  test('what its opacity hides is not on screen', () => {
    const x = { points: [{ frame: 12, value: -300, curve: 'ease-out' }, { frame: 30, value: 0 }] };
    const move = { x, opacity: { points: [{ frame: 12, value: 0 }, { frame: 16, value: 1 }] } };
    assert.deepEqual(lint(composed(move), move), []);
  });
});
