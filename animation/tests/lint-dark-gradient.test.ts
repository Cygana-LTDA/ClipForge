// The dark gradient that the MP4 turns into bands (src/lint/dark-gradient.ts), on pictures drawn here. The numbers of the
// rule were measured on encoded frames; the pixels of the real grounds pass through animation-integration.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { DarkGradientLint, darkGradient, GRADIENT_LEVELS, GRADIENT_SHARE } from '../src/lint/dark-gradient.ts';
import type { PixelImage } from '../src/lint/types.ts';

const SIZE = { width: 1080, height: 1920 };
function picture(color: (x: number, y: number) => [number, number, number]): PixelImage {
  const data = new Uint8Array(SIZE.width * SIZE.height * 3);
  for (let y = 0, at = 0; y < SIZE.height; y++) for (let x = 0; x < SIZE.width; x++, at += 3) data.set(color(x, y), at);
  return { ...SIZE, channels: 3, data } as PixelImage;
}
/** A glow of the corner, as texture.brand-ground draws: `radius` in px, `strength` in levels of red at its center. */
const glow = (radius: number, strength: number, noise = 0) => {
  let seed = 7;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5) * 2 * noise;
  return picture((x, y) => {
    const near = Math.max(0, 1 - Math.hypot(x - 1000, y - 1740) / radius);
    const grain = random();
    return [10 + near * strength + grain, 10 + near * strength * 0.1 + grain, 10 + near * strength * 0.2 + grain];
  });
};

describe('the dark gradient', () => {
  test('a wide glow counts, with grain over it too; a small or a weak one does not', () => {
    const counts = (image: PixelImage) => { const { share, levels } = darkGradient(image); return share >= GRADIENT_SHARE && levels >= GRADIENT_LEVELS; };
    assert.equal(counts(glow(1000, 50)), true);
    assert.equal(counts(glow(1000, 50, 5)), true, 'the grain does not take the bands away');
    assert.equal(counts(glow(400, 50)), false);
    assert.equal(counts(glow(1000, 10)), false);
  });

  test('a flat ground, a light gradient and a steep one have none', () => {
    assert.deepEqual(darkGradient(picture(() => [10, 10, 10])), { share: 0, levels: 0 });
    assert.equal(darkGradient(picture((_, y) => { const v = 160 + y / 30; return [v, v, v]; })).share, 0);
    assert.equal(darkGradient(picture((x) => { const v = (x % 216) / 2; return [v, v, v]; })).share, 0);
  });
});

test('one warning for the document, at the ground of the scene where it is the largest', () => {
  const scene = (startFrame: number, layers?: string[]) => ({ startFrame, endFrame: startFrame + 60, layers: layers?.map((id) => ({ element: { id, version: 1 } })) });
  const lint = new DarkGradientLint({ scenes: [scene(0), scene(60, ['basic.text', 'texture.brand-ground']), scene(120)] } as unknown as ResolvedComposition);
  assert.deepEqual(lint.issues(), []);
  lint.add(10, { share: 0.3, levels: 40 });
  lint.add(70, { share: 0.5, levels: 40 });
  lint.add(90, { share: 0.4, levels: 40 });
  lint.add(130, { share: 0.9, levels: GRADIENT_LEVELS - 1 });
  const [issue, ...rest] = lint.issues();
  assert.equal(rest.length, 0);
  assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.gradient.banding', '/scenes/1/layers/1/props', 70]);
  assert.match(issue.message, /em 2 cenas/);
  assert.doesNotMatch(`${issue.message} ${issue.hint}`, /grain|grão/);
});
