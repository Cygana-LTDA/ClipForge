// Kinetic text elements (phase A): glyph layout from the measured table, the state of each effect and the example.
// Pixels belong to the golden suite `kinetic-text`.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { scrambledChar } from '../src/elements/text/char-scramble/logic.ts';
import { bandsOf, bandWidths, markedWords } from '../src/elements/text/marker-highlight/logic.ts';
import { letterPose } from '../src/elements/text/per-letter-scatter/logic.ts';
import { fitLines, fitSize, graphemes, placeWords, splitGlyphs, textWidth } from '../src/elements/text/shared/glyphs.ts';
import { swapAt, swapSlices } from '../src/elements/text/word-rotate/logic.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const EXO = { family: 'Exo 2', weight: 600 };
const brand = (id: string) => brands.find((candidate) => candidate.id === id)!;

let manifest: AnimationManifest;
let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx('tests/helpers/render-entry.tsx');
});

describe('glyph layout', () => {
  test('letters are graphemes: an accent, composed or not, and an emoji with modifiers are one piece', () => {
    assert.deepEqual(graphemes('ac\u0327a\u0303o'), ['a', 'ç', 'ã', 'o']);
    assert.equal(graphemes('👍🏽').length, 1);
    const words = splitGlyphs('  Você  sabe ');
    assert.deepEqual(words.map((word) => word.text), ['Você', 'sabe']);
    assert.deepEqual(words[1].glyphs.map((glyph) => glyph.index), [4, 5, 6, 7]);
  });

  test('sizes come from the measured advances and always fit', () => {
    assert.ok(textWidth(EXO, 'Wi-Fi', 100) > textWidth(EXO, 'iiiii', 100));
    const size = fitSize(EXO, 'adivinhações', 680, 200);
    assert.ok(size < 200 && textWidth(EXO, 'adivinhações', size) <= 680);
    const words = 'Antes de automatizar, desenhe a exceção'.split(' ');
    const fitted = fitLines(EXO, words, 810, 5, 160);
    const lines = placeWords(EXO, words, fitted, 810);
    assert.ok(lines.length <= 5 && lines.every((line) => line.width <= 810));
    assert.deepEqual(lines.flatMap((line) => line.words.map((word) => word.index)), words.map((_, i) => i));
  });

  test('a face without a measured table fails instead of guessing', () => {
    assert.throws(() => textWidth({ family: 'Caveat', weight: 700 }, 'a', 10), /sem larguras medidas/);
  });
});

describe('text.word-rotate', () => {
  test('the first word is whole on frame 0 and each cue moves on its own frame', () => {
    const pixel = brand('pixel');
    assert.deepEqual(swapAt(0, [0, 30, 60], pixel), { current: 0, progress: 1 });
    assert.deepEqual(swapAt(29, [0, 30, 60], pixel), { current: 0, progress: 1 });
    const first = swapAt(30, [0, 30, 60], pixel);
    assert.equal(first.current, 1);
    assert.ok(first.progress > 0 && first.progress < 1);
    assert.equal(swapAt(30 + pixel.gesture.swap.frames - 1, [0, 30, 60], pixel).progress, 1);
  });

  test('the two words split the line box without overlap or gap', () => {
    for (const progress of [0, 0.3, 0.8, 1]) {
      const { next, previous } = swapSlices(progress, 72, 140);
      assert.ok(Math.abs(140 - previous.bottom - next.top) < 1e-9);
    }
    assert.equal(swapSlices(1, 72, 140).next.dy, 0);
  });
});

describe('text.char-scramble', () => {
  const timing = { settleAt: 10, settleEvery: 2, changeEvery: 3 };
  test('settles in reading order, one letter at a time, and never shows the answer early', () => {
    for (let frame = 0; frame < 14; frame++) {
      const passing = scrambledChar(EXO, 'ç', 2, frame, timing);
      assert.equal(passing.settled, false);
      assert.notEqual(passing.char, 'c');
      assert.notEqual(passing.char, 'ç');
    }
    assert.deepEqual(scrambledChar(EXO, 'ç', 2, 14, timing), { char: 'ç', settled: true });
    assert.equal(scrambledChar(EXO, ',', 2, 0, timing).char, ',');
  });

  test('keeps the same letter for changeEvery frames, whatever the seek order', () => {
    const at = (frame: number) => scrambledChar(EXO, 'a', 5, frame, timing).char;
    assert.equal(at(3), at(5));
    assert.equal(new Set([0, 3, 6, 9, 12].map(at)).size > 1, true);
  });
});

describe('text.per-letter-scatter', () => {
  test('starts loose, within the limits, and every letter rests by the last frame', () => {
    const props = { startAt: 5, frames: 18, spread: 160, tilt: 25 };
    for (let index = 0; index < 24; index++) {
      const loose = letterPose(index, 0, props, [0.1, 0.9, 0.2, 1], 3);
      const distance = Math.hypot(loose.dx, loose.dy);
      assert.ok(distance >= 64 - 1e-9 && distance <= 160 && Math.abs(loose.turn) <= 25);
      const rest = letterPose(index, 23, props, [0.1, 0.9, 0.2, 1], 3);
      assert.ok(Math.hypot(rest.dx, rest.dy) < 1e-9);
    }
  });
});

describe('text.marker-highlight', () => {
  test('the band follows the marked words across lines, as one stroke', () => {
    const { words, marked } = markedWords('Antes de automatizar, [[desenhe a exceção]]');
    assert.deepEqual([...marked], [3, 4, 5]);
    assert.equal(words[5], 'exceção');
    const lines = placeWords(EXO, words, 104, 500);
    const bands = bandsOf(lines, marked);
    assert.ok(bands.length > 1);
    assert.deepEqual(bandWidths(bands, 0, 12, 12, [0.65, 0, 0.15, 1]), bands.map(() => 0));
    const half = bandWidths(bands, 18, 12, 12, [0.65, 0, 0.15, 1]);
    assert.ok(half.some((width) => width > 0) && half[half.length - 1] < bands[bands.length - 1].width);
    assert.deepEqual(bandWidths(bands, 24, 12, 12, [0.65, 0, 0.15, 1]).map(Math.round), bands.map((band) => Math.round(band.width)));
  });
});

describe('kinetic-text example', () => {
  test('validates, has text on the first frame of every scene and draws the same in any seek order, in every brand', () => {
    const { composition, issues } = validateExample(manifest, 'kinetic-text-demo.json');
    assert.deepEqual(issues.filter((issue) => issue.severity === 'error'), []);
    for (const scene of composition!.scenes) assert.ok(render.renderFrame(composition!, scene.startFrame).includes('data-cf-text='), scene.name);
    const frames = [0, 31, 33, 125, 185, 200, 262, 330, 374];
    for (const { id } of brands) {
      const own = { ...composition!, brand: id };
      const forward = frames.map((frame) => render.renderFrame(own, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(own, frame)).reverse(), forward);
    }
  });

  test('a list of cues of another length fails the frame instead of guessing a time', () => {
    const { composition } = validateExample(manifest, 'kinetic-text-demo.json');
    const broken = structuredClone(composition!) as any;
    broken.scenes[0].layers[1].props.cueWords = [1, 2];
    assert.throws(() => render.renderFrame(broken, 0), /2 palavra\(s\) da narração para 4 item/);
  });
});
