// Text that a motion.move, or its own element, brings from outside the screen (src/lint/passage.ts). The cases are shared with C#, which
// picks the frames that are measured (AnimationLintTests).
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { sampleFrames } from '../scripts/lint-example.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { LayoutLint, VISIBLE_ALPHA } from '../src/lint/analyze.ts';
import { layerMotion, MovedTexts } from '../src/lint/passage.ts';
import type { MeasuredText, Rect } from '../src/lint/types.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

interface Fixture {
  durationFrames: number;
  box: Rect;
  walks: { name: string; accepted: boolean; walk: Record<string, unknown>; frames: number[] }[];
  cases: { name: string; accepted: boolean; carried?: false; move: Record<string, unknown>; frames: number[] }[];
}
const { durationFrames, box, cases, walks }: Fixture = JSON.parse(readFileSync(join(fixturesRoot, 'lint', 'passages.json'), 'utf8'));

const layer = (id: string, element: string, props: Record<string, unknown>) =>
  ({ id, element: { id: element, version: 1 }, startFrame: 0, endFrame: durationFrames, z: 0, props });

const composed = (move: Record<string, unknown>, host = 'motion.move') => ({
  fps: 30, durationFrames,
  scenes: [{ kind: 'layers', startFrame: 0, endFrame: durationFrames, durationFrames, transition: { kind: 'cut' },
    layers: [layer('a', 'basic.text', {}), layer('b', host, { content: 'A', ...move })] }],
}) as unknown as ResolvedComposition;

/** What the page would measure: the box carried by the same values. */
function lint(composition: ResolvedComposition, move: Record<string, unknown>, overrides: Partial<MeasuredText> = {}, host?: string): string[] {
  const motion = layerMotion(composed(move, host), VISIBLE_ALPHA)({ scene: 0, layer: 0 })!;
  const layout = new LayoutLint(undefined, undefined, layerMotion(composition, VISIBLE_ALPHA));
  for (const frame of sampleFrames(composition)) {
    const { x, y, seen } = motion.at(frame);
    const line = { left: box.left + x, right: box.right + x, top: box.top + y, bottom: box.bottom + y };
    layout.add({ frame, strokes: [], texts: [{ scene: 0, layer: 0, prop: '/text', place: null, role: 'critical', maxLines: 1, ordinal: 0, text: 'Título',
      lines: [line], fontSize: 90, fontWeight: 700, color: [255, 255, 255, 1], opacity: seen ? 1 : 0, clip: null, strokeWidth: 0, ...overrides }] }, null);
  }
  return layout.issues().map((issue) => issue.code);
}

/** The same text without a motion.move: its element carries it, and the page is measured at every frame. */
function lintCarried(move: Record<string, unknown>, { mark = '/scroll' as string | null, followed = true } = {}) {
  const composition = composed(move, 'data.some');
  const motion = layerMotion(composed(move), VISIBLE_ALPHA)({ scene: 0, layer: 0 })!;
  const moved = new MovedTexts(composition, VISIBLE_ALPHA);
  const layout = new LayoutLint(undefined, undefined, (text) => moved.motionOf(text));
  const textsAt = (frame: number): MeasuredText[] => {
    const { x, y, seen } = motion.at(frame);
    return [{ scene: 0, layer: 0, prop: '/text', place: '/y', role: 'critical', maxLines: 1, ...(mark ? { moves: mark } : {}), ordinal: 0, text: 'Título',
      lines: [{ left: box.left + x, right: box.right + x, top: box.top + y, bottom: box.bottom + y }], fontSize: 90, fontWeight: 700,
      color: [255, 255, 255, 1], opacity: seen ? 1 : 0, clip: null, strokeWidth: 0 }];
  };
  for (const frame of sampleFrames(composed(move))) {
    moved.expect(textsAt(frame));
    layout.add({ frame, strokes: [], texts: textsAt(frame) }, null);
  }
  for (let frame = 0; followed && frame < durationFrames; frame++) if (moved.needs(frame)) moved.add(frame, textsAt(frame));
  return layout.issues();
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

  for (const { name, accepted, walk, frames } of walks) {
    test(`${name}: ${accepted ? 'accepted' : 'refused'}`, () => {
      const composition = composed(walk, 'motion.path');
      assert.deepEqual(sampleFrames(composition), frames);
      const codes = lint(composition, walk, {}, 'motion.path');
      assert.equal(codes.includes('lint.safe_area.minimum'), !accepted, codes.join());
      if (accepted) assert.deepEqual(codes, []);
    });
  }

  test('a layer drawn twice by a queue is not followed', () => {
    const [{ walk }] = walks;
    const [walker] = walk.layers as object[];
    assert.equal(layerMotion(composed({ ...walk, layers: [walker, walker] }, 'motion.path'), VISIBLE_ALPHA)({ scene: 0, layer: 0 }), null);
  });

  test('only for what carries it, and the other rules go on', () => {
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

describe('text in a group', () => {
  const { x } = cases[0].move;
  const scene = (...holders: Record<string, unknown>[]) => {
    const made = composed({}) as unknown as { scenes: { layers: unknown[] }[] };
    made.scenes[0].layers = [layer('a', 'basic.text', {}), ...holders];
    return made as unknown as ResolvedComposition;
  };
  const motionOf = (composition: ResolvedComposition) => layerMotion(composition, VISIBLE_ALPHA)({ scene: 0, layer: 0 });

  test('it goes with the group, and with the group of the group, also from inside a window', () => {
    const alone = motionOf(composed({ x }))!;
    for (const composition of [scene(layer('b', 'motion.move', { content: ['z', 'A'], x })), scene(layer('b', 'ui.window', { content: { layer: 'A' } }), layer('c', 'motion.move', { content: ['B'], x }))]) {
      for (const frame of [0, 10, 20, 50]) assert.deepEqual(motionOf(composition)!.at(frame), alone.at(frame));
    }
  });

  test('a group that turns and grows takes the movement inside it along; opacities multiply', () => {
    const half = { opacity: { value: 0.5 } };
    const composition = scene(layer('b', 'motion.move', { content: ['a'], x: { points: [{ frame: 0, value: 100, curve: 'linear' }, { frame: 10, value: 200 }] }, ...half }),
      layer('c', 'motion.move', { content: ['b'], y: { value: 7 }, rotation: { value: 90 }, scale: { value: 2 }, ...half }));
    const { x: right, y: down, seen } = motionOf(composition)!.at(10);
    assert.deepEqual([Math.round(right), Math.round(down), seen], [0, 407, true]);
    assert.equal(layerMotion(composition, 0.3)({ scene: 0, layer: 0 })!.at(10).seen, false);
  });
});

describe('text that its own element carries across the edge', () => {
  for (const { name, accepted, move } of cases.filter(({ carried }) => carried !== false)) {
    test(`${name}: ${accepted ? 'accepted' : 'refused'}`, () => {
      const codes = lintCarried(move).map((issue) => issue.code);
      assert.equal(codes.includes('lint.safe_area.minimum'), !accepted, codes.join());
      if (accepted) assert.deepEqual(codes, []);
    });
  }

  test('without the mark, or without the frames in between, nothing is excused', () => {
    const [{ move }] = cases;
    for (const options of [{ mark: null }, { followed: false }]) assert.equal(lintCarried(move, options)[0]?.code, 'lint.safe_area.minimum');
  });

  test('the error names the prop to change: the duration when it is slow, the place when it stops outside', () => {
    const issueOf = (name: string) => lintCarried(cases.find((item) => item.name === name)!.move)[0];
    const slow = issueOf('passes too slowly');
    assert.equal(slow.path, '/scenes/0/layers/0/props/scroll');
    assert.match(slow.hint!, /até 24 quadros .* Diminua \/scenes\/0\/layers\/0\/props\/scroll/);
    const stopped = lintCarried({ x: { points: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 10, value: 700 }] } })[0];
    assert.equal(stopped.path, '/scenes/0/layers/0/props/y');
  });
});
