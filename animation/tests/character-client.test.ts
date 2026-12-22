// Client characters (character.client): state, mouth and hand from the words, and the pose of each frame.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ResolvedWord } from '../src/composition/types.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { CAST, poseOf, type Moment } from '../src/elements/character/client/paint.ts';
import { beatAt, moodTimeline, mouthAt, syllables, type Line } from '../src/elements/character/client/timeline.ts';

const word = (index: number, text: string, startFrame: number, endFrame: number) => ({ index, text, startFrame, endFrame }) as ResolvedWord;
const words = [word(0, 'Ligue', 10, 20), word(1, 'o', 20, 22), word(2, 'computador', 26, 50), word(3, 'agora', 60, 72)];
const line: Line[] = [{ from: 0, to: 2 }];

test('it talks from the first to the last word of its line, then goes back to the mood of that moment', () => {
  const timeline = moodTimeline([{ at: 0, mood: 'worried' }, { at: 30, mood: 'listening' }, { at: 80, mood: 'relieved' }], [{ start: 10, end: 50 }]);
  assert.deepEqual(timeline, [
    { at: 0, mood: 'worried' },
    { at: 10, mood: 'talking' },
    { at: 50, mood: 'listening' },
    { at: 80, mood: 'relieved' },
  ]);
});

test('the mouth is shut before, between and after the words, and in the words of somebody else', () => {
  for (const frame of [0, 9, 23, 25, 50, 65]) assert.equal(mouthAt(words, line, frame), 0, `frame ${frame}`);
  assert.ok(mouthAt(words, line, 15) > 0.2);
});

test('the mouth opens once per syllable', () => {
  assert.equal(syllables('computador'), 4);
  const open = Array.from({ length: 24 }, (_, i) => mouthAt(words, line, 26 + i));
  const tops = open.filter((v, i) => v > (open[i - 1] ?? 0) && v >= (open[i + 1] ?? 0));
  assert.equal(tops.length, 4);
});

test('the hand marks the start of its words only', () => {
  assert.equal(beatAt(words, line, 26), 1);
  assert.equal(beatAt(words, line, 40), 0);
  assert.equal(beatAt(words, line, 60), 0);
});

const moment = (frame: number, extra: Partial<Moment> = {}): Moment => ({ moods: [{ at: 0, mood: 'worried' }, { at: 30, mood: 'relieved' }], frame, fps: 30, mouth: 0, beat: 0, graphite: false, ...extra });

for (const who of CLIENTS) {
  const { look } = CAST[who];
  test(`${who}: frame 0 is a settled pose, a change ends in the new one, and the same frame is the same pose`, () => {
    const key = Object.keys(look.poses.worried)[0];
    const first = poseOf(look, moment(0));
    assert.equal(first.face, 'worried');
    assert.equal(first[key], look.poses.worried[key]);
    const last = poseOf(look, moment(90));
    assert.equal(last.face, 'relieved');
    assert.ok(Math.abs(last[key] - look.poses.relieved[key]) < 1e-9);
    assert.deepEqual(poseOf(look, moment(37)), poseOf(look, moment(37)));
  });

  test(`${who}: the hand reaches a point in reach and stops on the way to a far one`, () => {
    const { x, y, length } = look.arm!;
    const cell = look.cell ?? 1;
    const close = poseOf(look, moment(0, { reach: { x: (x + length / 2) * cell, y: y * cell, amount: 1 } }));
    assert.ok(Math.abs(close.mx - (x + length / 2)) < 1e-9 && Math.abs(close.my - y) < 1e-9);
    const still = poseOf(look, moment(0));
    const arm = ['mx', 'my', 'ma', 'reach', ...(look.arm!.elbow ? ['cx', 'cy'] : [])];
    for (const key of Object.keys(still)) if (!arm.includes(key)) assert.equal(close[key], still[key], `a mão mexeu em ${key}`);
    const far = poseOf(look, moment(0, { reach: { x: (x + length * 9) * cell, y: y * cell, amount: 1 } }));
    assert.ok(Math.abs(far.mx - (x + length)) < 1e-9);
  });
}
