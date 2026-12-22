// The eye of Cygana (character.eye): the drawing in lines, what it does on each word, and the hand that reaches things.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bodyOf, drawEye, POSES, POSE_NAMES, shadowOf, TALL, type EyeMoment, type Shape } from '../src/elements/character/eye/drawing.ts';
import { blink, eyeAt, poseTimeline, voiceAt } from '../src/elements/character/eye/timeline.ts';
import type { ResolvedWord } from '../src/composition/types.ts';

const at = (pose: EyeMoment['pose'], more: Partial<EyeMoment> = {}): EyeMoment => ({ pose, t: 0, voice: 0, ...more });
const flat = (shapes: readonly Shape[]): Shape[] => shapes.flatMap((shape) => (shape.kind === 'group' ? flat(shape.shapes) : [shape]));
const words = ([['A', 10, 14], ['gente', 14, 24], ['desenha.', 24, 40], ['Funciona.', 70, 90]] as const).map(([text, startFrame, endFrame], index) => ({ index, text, startSeconds: startFrame / 30, endSeconds: endFrame / 30, startFrame, endFrame }) as ResolvedWord);

test('eye: only lines — the ring is a hollow stroke, and it has two arms and no more limbs, in every pose', () => {
  for (const name of POSE_NAMES) {
    const shapes = drawEye(at(POSES[name]));
    // Each arm ends in a group with its hand; the last group is the eye.
    assert.equal(shapes.filter(({ kind }) => kind === 'group').length, 3, name);
    const rings = flat(shapes).filter((shape) => shape.kind === 'ring');
    assert.equal(rings.length, name === 'satisfied' ? 0 : 1, name);
    for (const ring of rings) assert.ok(ring.kind === 'ring' && ring.width < ring.r, `${name}: anel sem centro vazado`);
    assert.ok(!JSON.stringify(shapes).includes('NaN') && !/#|white/iu.test(JSON.stringify(shapes)), name);
  }
});

test('eye: it floats, the shadow gets smaller when it goes up, and the same moment is the same drawing', () => {
  const rest = shadowOf(at(POSES.neutral));
  const up = shadowOf(at(POSES.neutral, { reach: { x: 200, y: -600, amount: 1 } }));
  assert.ok(up.rx < rest.rx && rest.rx > 80);
  for (const name of POSE_NAMES) assert.ok(-bodyOf(at(POSES[name])).middle[1] > 90, name);
  const moment = at(POSES.doubt, { t: 1.37, voice: 0.6 });
  assert.deepEqual(drawEye(moment), drawEye(moment));
});

test('eye: the finger is on what it reaches, near or far, and the way there has no jump', () => {
  for (const [x, y] of [[230, -150], [330, -60], [420, -520], [60, -700]] as const) {
    const [tx, ty] = bodyOf(at(POSES.neutral, { reach: { x, y, amount: 1 } })).tip;
    assert.ok(Math.hypot(tx - x, ty - y) < 1, `(${x}, ${y}): dedo em (${tx.toFixed(1)}, ${ty.toFixed(1)})`);
    let before = bodyOf(at(POSES.neutral));
    for (let i = 1; i <= 20; i += 1) {
      const now = bodyOf(at(POSES.neutral, { reach: { x, y, amount: i / 20 } }));
      assert.ok(Math.hypot(now.middle[0] - before.middle[0], now.middle[1] - before.middle[1]) < TALL / 5);
      before = now;
    }
  }
});

test('eye: a pose starts on its word; the one of a line comes first, and after it the one of that moment', () => {
  const poses = [{ at: 0, pose: 'neutral' }, { at: 20, pose: 'drawing' }, { at: 60, pose: 'satisfied' }] as const;
  assert.deepEqual(poseTimeline(poses, []), poses);
  assert.deepEqual(poseTimeline(poses, [{ start: 10, end: 40, pose: 'explaining' }]), [{ at: 0, pose: 'neutral' }, { at: 10, pose: 'explaining' }, { at: 40, pose: 'drawing' }, { at: 60, pose: 'satisfied' }]);
  assert.deepEqual(poseTimeline(poses, [{ start: 10, end: 40 }]), poses);
  const speech = { words, lines: [{ from: 0, to: 3 }], absolute: 0 };
  const lidAt = (frame: number) => eyeAt([...poses], frame, 30, { ...speech, absolute: frame }).pose.right.x;
  assert.equal(lidAt(19), POSES.neutral.right.x);
  assert.ok(Math.abs(lidAt(30) - POSES.drawing.right.x) < 1e-6);
});

test('eye: the ring talks only in its lines, stronger in long and last words, and it blinks from time to time', () => {
  const lines = [{ from: 0, to: 2 }];
  assert.equal(voiceAt(words, lines, 72, 30), 0);
  assert.ok(voiceAt(words, lines, 27, 30) > 0.9 && voiceAt(words, lines, 13, 30) < 0.5 && voiceAt(words, lines, 13, 30) > 0);
  const shut = Array.from({ length: 600 }, (_, frame) => blink(frame / 30) > 0.5);
  const blinks = shut.filter((now, i) => now && !shut[i - 1]).length;
  assert.ok(blinks >= 5 && blinks <= 9, `${blinks} piscadas em 20 s`);
  assert.ok(!shut.slice(0, 20).includes(true), 'pisca logo no começo');
});
