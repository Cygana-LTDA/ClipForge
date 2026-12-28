// Two texts a dissolve adds over each other (src/lint/transition-texts.ts), from what the layout pass measures: the last
// frame of the scene that leaves and the first of the other one alone.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedComposition, Transition } from '../src/composition/types.ts';
import { TransitionTextsLint } from '../src/lint/transition-texts.ts';
import type { MeasuredText } from '../src/lint/types.ts';

const text = (scene: number, content: string, top: number, overrides: Partial<MeasuredText> = {}): MeasuredText => ({
  scene, layer: 0, prop: '/text', place: '/y', role: 'critical', maxLines: null, ordinal: 0, text: content, lines: [{ left: 200, top, right: 800, bottom: top + 80 }],
  fontSize: 60, fontWeight: 700, color: [255, 255, 255, 1], opacity: 1, clip: null, strokeWidth: 0, ...overrides,
});
const FADE: Transition = { kind: 'fade', durationFrames: 10, curve: 'linear' };

function issues(before: MeasuredText[], after: MeasuredText[], transition: Transition = FADE) {
  const scenes = [{ startFrame: 0, endFrame: 60, transition: { kind: 'cut' } }, { startFrame: 60, endFrame: 120, transition }];
  const lint = new TransitionTextsLint({ scenes } as unknown as ResolvedComposition);
  for (const frame of [0, 50, 59]) lint.add(frame, before);
  lint.add(60, []);
  for (const frame of [70, 119]) lint.add(frame, after);
  return lint.issues();
}

test('two texts in the same place are named, with where the second one is written', () => {
  const [issue, ...rest] = issues([text(0, 'Antes', 700), text(0, 'Fonte', 1500)], [text(1, 'Depois', 720)]);
  assert.equal(rest.length, 0);
  assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.transition.texts_mixed', '/scenes/1/layers/0/props/text', 60]);
  assert.match(issue.message, /«Antes», que sai, com «Depois», que entra/);
  assert.equal(issues([text(0, 'Antes', 700)], [text(1, 'Depois', 720)], { ...FADE, kind: 'zoom' }).length, 1, 'zoom dissolves too');
});

test('the caption of the scene that leaves is gone before the dissolve; the one that enters is not', () => {
  const caption = { role: 'caption', prop: '/mode' } as const;
  assert.deepEqual(issues([text(0, 'fala de antes', 1400, caption)], [text(1, 'Depois', 1400)]), []);
  assert.deepEqual(issues([text(0, 'fala de antes', 1400, caption)], [text(1, 'fala de depois', 1400, caption)]), []);
  const [issue, ...rest] = issues([text(0, 'fala de antes', 1400, caption), text(0, 'Fonte', 1400)], [text(1, 'fala de depois', 1400, caption)]);
  assert.equal(rest.length, 0);
  assert.match(issue.message, /«Fonte», que sai, com «fala de depois», que entra/);
});

test('what does not mix is not warned about', () => {
  const none = (before: MeasuredText, after: MeasuredText, transition?: Transition) => assert.deepEqual(issues([before], [after], transition), []);
  none(text(0, 'Antes', 700), text(1, 'Depois', 770));
  none(text(0, 'Igual', 700), text(1, 'Igual', 700));
  none(text(0, 'Antes', 700), text(1, 'Depois', 700, { opacity: 0.05 }));
  none(text(0, 'Antes', 700), text(1, 'Depois', 700, { role: 'decorative' }));
  none(text(0, 'Antes', 700), text(1, 'Depois', 700), { kind: 'wipe', durationFrames: 10, curve: 'linear', direction: 'left' });
});
