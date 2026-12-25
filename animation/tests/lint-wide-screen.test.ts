/** The two warnings of the horizontal screen (src/lint/wide-screen.ts): an upright photo cut to a strip, and names that touch. */
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { MeasuredText } from '../src/lint/types.ts';
import { WideScreenLint, type MeasuredPicture } from '../src/lint/wide-screen.ts';

const composition = (id: string, props: Record<string, unknown> = {}, width = 1920, height = 1080) => ({
  width, height, fps: 30,
  scenes: [{ kind: 'layers', startFrame: 0, endFrame: 60, layers: [{ id: 'a', element: { id, version: 1 }, startFrame: 0, endFrame: 60, props }] }],
}) as unknown as ResolvedComposition;

describe('upright picture that fills a lying box', () => {
  const FULL = { fit: 'cover', x: 0, y: 0, width: 1920, height: 1080, focusX: 50, focusY: 50 };
  const issues = (props: Record<string, unknown>, size: Partial<MeasuredPicture> = {}, id = 'media.image', screen: [number, number] = [1920, 1080]) => {
    const lint = new WideScreenLint(composition(id, { ...FULL, ...props }, ...screen));
    for (const frame of [0, 30]) lint.add(frame, [], [{ layer: 'a', width: 1080, height: 1920, ...size }]);
    return lint.issues();
  };

  test('one warning per layer, with how much shows and the way out of that element', () => {
    const [issue, ...rest] = issues({});
    assert.equal(rest.length, 0);
    assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame, issue.actual], ['warning', 'lint.picture.cropped', '/scenes/0/layers/0/props/fit', 0, '32%']);
    assert.match(issue.hint!, /"whole"/);
    assert.doesNotMatch(issue.hint!, /travel/);
    assert.match(issues({}, {}, 'media.ken-burns')[0].hint!, /"travel"/);
    assert.match(issues({}, {}, 'media.video')[0].message, /O vídeo em pé/);
  });

  test('half of the photo is enough, and a crop someone chose is not a mistake', () => {
    assert.equal(issues({}, { width: 864, height: 1080 }).length, 1, '4:5');
    assert.deepEqual(issues({}, { width: 1080, height: 1200 }), []);
    assert.deepEqual(issues({}, { width: 1080, height: 1080 }), [], 'square');
    assert.deepEqual(issues({}, { width: 1920, height: 1080 }), []);
    assert.deepEqual(issues({ focusY: 20 }), []);
    assert.deepEqual(issues({ width: 720, height: 864 }), [], 'upright box');
    for (const fit of ['whole', 'contain', 'travel']) assert.deepEqual(issues({ fit }), [], fit);
  });

  test('says nothing in the vertical, before the file loads or in another element', () => {
    assert.deepEqual(issues({ width: 1080, height: 500 }, {}, 'media.image', [1080, 1920]), []);
    assert.deepEqual(issues({}, { width: 0, height: 0 }), []);
    assert.deepEqual(issues({}, {}, 'ui.device-mock'), []);
    assert.deepEqual(issues({}, { layer: 'outra' }), []);
  });
});

describe('neighbour names in data.scale-compare', () => {
  const name = (item: number, text: string, left: number, right: number, top = 700): MeasuredText => ({
    scene: 0, layer: 0, prop: `/items/${item}/label`, place: null, role: 'critical', maxLines: 2, ordinal: 0, text,
    lines: [{ left, right, top, bottom: top + 50 }], fontSize: 44, fontWeight: 700, color: [255, 255, 255, 1], opacity: 1, clip: null, strokeWidth: 0,
  });
  const issues = (frames: MeasuredText[][], id = 'data.scale-compare', screen: [number, number] = [1920, 1080]) => {
    const lint = new WideScreenLint(composition(id, {}, ...screen));
    frames.forEach((texts, frame) => lint.add(frame, texts, []));
    return lint.issues();
  };

  test('points at the wider name, in the frame where they are closest', () => {
    const [issue, ...rest] = issues([
      [name(0, 'Turcomenistão', 100, 480), name(1, 'Madagascar', 485, 785)],
      [name(0, 'Turcomenistão', 100, 480), name(1, 'Madagascar', 430, 730)],
    ]);
    assert.equal(rest.length, 0);
    assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame, issue.actual], ['warning', 'lint.text.touching', '/scenes/0/layers/0/props/items/0/label', 1, '-50 px']);
    assert.match(issue.message, /«Turcomenistão» passa por cima de «Madagascar»/);
  });

  test('from 12 px on they are two names; one above the other never touches', () => {
    assert.equal(issues([[name(0, 'Uzbequistão', 100, 400), name(1, 'Afeganistão', 411, 700)]]).length, 1);
    assert.deepEqual(issues([[name(0, 'Uzbequistão', 100, 400), name(1, 'Afeganistão', 412, 700)]]), []);
    assert.deepEqual(issues([[name(0, 'Uzbequistão', 100, 400), name(1, 'Afeganistão', 100, 400, 800)]]), []);
  });

  test('says nothing in the vertical or in another element', () => {
    const close = [[name(0, 'Uzbequistão', 100, 400), name(1, 'Afeganistão', 401, 700)]];
    assert.deepEqual(issues(close, 'data.scale-compare', [1080, 1920]), []);
    assert.deepEqual(issues(close, 'basic.text'), []);
  });
});
