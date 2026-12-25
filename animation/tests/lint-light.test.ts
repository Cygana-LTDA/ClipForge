/** Lights and patterns that bother without passing the flash limit (docs/index.html#animacao-lint): red, duration and stripes. */
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { LightLint, lightSample, stripesAlong } from '../src/lint/light.ts';
import { blockLuminance, MotionLint } from '../src/lint/motion.ts';
import type { PixelImage } from '../src/lint/types.ts';

type Color = [number, number, number];
const [BLACK, WHITE, RED, WINE]: Color[] = [[10, 10, 10], [240, 240, 240], [230, 10, 10], [70, 10, 14]];
// Smaller than the real capture, so that hundreds of frames take little: 16 × 20 blocks.
const [WIDTH, HEIGHT] = [160, 200];

function picture(color: (x: number, y: number) => Color): PixelImage {
  const data = new Uint8Array(WIDTH * HEIGHT * 3);
  for (let y = 0; y < HEIGHT; y++) for (let x = 0; x < WIDTH; x++) data.set(color(x, y), (y * WIDTH + x) * 3);
  return { width: WIDTH, height: HEIGHT, channels: 3, data };
}

/** What the light rules say about pictures shown one per frame; `flashes` also runs the general rule, as the renderer does. */
function warnings(frames: PixelImage[]) {
  const scenes = [{ startFrame: 0, endFrame: frames.length }];
  const [light, motion] = [new LightLint(30, scenes), new MotionLint(30, scenes)];
  frames.forEach((image, frame) => {
    light.add(frame, image);
    motion.add(frame, blockLuminance(image));
  });
  const issues = light.issues(motion.flashFrames);
  assert.ok(issues.every((issue) => issue.severity === 'warning' && issue.path === '/scenes/0'));
  return issues.map(({ code, frame, actual }) => `${code} ${frame} ${actual}`);
}

const show = (count: number, at: (frame: number) => PixelImage) => Array.from({ length: count }, (_, frame) => at(frame));
/** The first picture, then the other, each for `each` frames. */
const alternate = (a: PixelImage, b: PixelImage, each: number, count: number) => show(count, (frame) => (Math.floor(frame / each) % 2 === 0 ? a : b));

describe('vivid red that comes and goes', () => {
  const plain = (color: Color) => picture(() => color);

  test('twice a second warns; dark red, one time only and a small area do not', () => {
    assert.deepEqual(warnings(alternate(plain(WHITE), plain(RED), 8, 48)), ['lint.flash.red 8 2 por segundo']);
    assert.deepEqual(warnings(alternate(plain(BLACK), plain(WINE), 8, 48)), []);
    assert.deepEqual(warnings(alternate(plain(WHITE), plain(RED), 24, 48)), []);
    const dot = picture((x, y) => (x < 40 && y < 40 ? RED : WHITE));
    assert.deepEqual(warnings(alternate(plain(WHITE), dot, 8, 48)), []);
  });
});

test('what is read ahead of time says the same as the picture', () => {
  const stripes = (shift: number) => picture((x) => (Math.floor((x + shift) / 8) % 2 === 0 ? RED : WHITE));
  const frames = show(40, (frame) => stripes(frame % 3 === 0 ? 8 : 0));
  const scenes = [{ startFrame: 0, endFrame: frames.length }];
  const [direct, ahead] = [new LightLint(30, scenes), new LightLint(30, scenes)];
  const samples = frames.map(lightSample);
  frames.forEach((image, frame) => {
    direct.add(frame, image);
    ahead.add(frame, samples[frame]);
  });
  assert.ok(direct.issues([]).length > 0);
  assert.deepEqual(ahead.issues([]), direct.issues([]));
});

describe('flicker that goes on', () => {
  const [dark, bright] = [picture(() => BLACK), picture(() => WHITE)];

  test('two changes a second are within the limit, but not for more than 5 s', () => {
    assert.deepEqual(warnings(alternate(dark, bright, 15, 150)), []);
    assert.deepEqual(warnings(alternate(dark, bright, 15, 210)), ['lint.flash.sustained 15 6.0 s']);
  });

  test('cuts more than half a second apart are cuts, and a pause starts the count again', () => {
    assert.deepEqual(warnings(alternate(dark, bright, 20, 240)), []);
    assert.deepEqual(warnings([...alternate(dark, bright, 15, 120), ...show(30, () => bright), ...alternate(dark, bright, 15, 120)]), []);
  });
});

describe('stripes over a large area', () => {
  /** Vertical stripes, 16 px a pair; `cover` is how far down they go and `slope` tilts them. */
  const stripes = (shift: number, cover = HEIGHT, slope = 0) => picture((x, y) => (y < cover && (((x + y * slope - shift) % 16) + 16) % 16 < 8 ? WHITE : BLACK));
  const swing = (frame: number) => Math.abs(((frame + 20) % 40) - 20);

  test('swaying or flashing warns', () => {
    assert.deepEqual(warnings(show(80, (frame) => stripes(swing(frame)))), ['lint.flash.stripes 21 3 vezes']);
    assert.deepEqual(warnings(show(80, (frame) => stripes(swing(frame), HEIGHT, 0.5))), ['lint.flash.stripes 21 3 vezes']);
    assert.match(warnings(alternate(stripes(0), stripes(8), 10, 60))[0], /^lint\.flash\.stripes 10 5 vezes/);
    assert.match(warnings(alternate(stripes(0), picture(() => [120, 120, 120]), 10, 60)).join(), /lint\.flash\.stripes 10 5 vezes/);
  });

  test('still, running one way, small or few do not', () => {
    assert.deepEqual(warnings(show(60, () => stripes(0))), []);
    assert.deepEqual(warnings(show(80, (frame) => stripes(frame))), []);
    assert.deepEqual(warnings(show(80, (frame) => stripes(swing(frame), 40))), []);
    const four = (shift: number) => picture((x) => (x >= shift && x < 64 + shift && Math.floor((x - shift) / 8) % 2 === 0 ? WHITE : BLACK));
    assert.deepEqual(warnings(show(80, (frame) => four(swing(frame)))), []);
  });

  test('letters are not stripes: their spacing changes', () => {
    const line = (widths: number[]) => Float32Array.from(widths.flatMap((width, i) => Array.from({ length: width }, () => i % 2)));
    assert.equal(stripesAlong(line([10, 4, 3, 9, 12, 4, 6, 14, 3, 5, 14, 6, 20, 3, 5]))?.pair, undefined);
    assert.equal(stripesAlong(line(Array.from({ length: 14 }, () => 6)))!.pair, 12);
  });
});
