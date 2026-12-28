// The dark gradient that the MP4 turns into bands (src/lint/dark-gradient.ts), on pictures drawn here. The numbers of the
// rule were measured on encoded frames; the pixels of the real grounds pass through animation-integration.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { brandGroundEntry } from '../src/elements/texture/brand-ground/manifest.ts';
import { kitGround } from '../src/lint/brand-glow.ts';
import { cellColors, DarkGradientLint, darkGradient, GRADIENT_CELL, GRADIENT_LEVELS, GRADIENT_SHARE, type CellColors } from '../src/lint/dark-gradient.ts';
import { resolveProps } from '../src/validate/props.ts';
import type { PixelImage } from '../src/lint/types.ts';

const SIZE = { width: 1080, height: 1920 };
function picture(color: (x: number, y: number) => [number, number, number]): PixelImage {
  const data = new Uint8Array(SIZE.width * SIZE.height * 3);
  for (let y = 0, at = 0; y < SIZE.height; y++) for (let x = 0; x < SIZE.width; x++, at += 3) data.set(color(x, y), at);
  return { ...SIZE, channels: 3, data } as PixelImage;
}
/** A glow of the corner, as texture.brand-ground draws: `radius` in px, `strength` in levels of red at its center. */
const glowColor = (radius: number, strength: number, noise = 0) => {
  let seed = 7;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5) * 2 * noise;
  return (x: number, y: number): [number, number, number] => {
    const near = Math.max(0, 1 - Math.hypot(x - 1000, y - 1740) / radius);
    const grain = random();
    return [10 + near * strength + grain, 10 + near * strength * 0.1 + grain, 10 + near * strength * 0.2 + grain];
  };
};
const glow = (...of: Parameters<typeof glowColor>) => picture(glowColor(...of));
/** The cells of such a picture from 16 of its pixels each, in 8 bits: enough where the picture has no noise. */
function cellsOf(color: (x: number, y: number) => readonly number[]): CellColors {
  const [cols, rows] = [SIZE.width / GRADIENT_CELL, SIZE.height / GRADIENT_CELL];
  const means = new Float64Array(cols * rows * 3);
  for (let y = 3; y < SIZE.height; y += 6) for (let x = 3; x < SIZE.width; x += 6) {
    const cell = Math.floor(y / GRADIENT_CELL) * cols + Math.floor(x / GRADIENT_CELL);
    color(x, y).forEach((value, c) => { means[cell * 3 + c] += Math.round(value) / 16; });
  }
  return { cols, rows, means };
}

describe('the dark gradient', () => {
  test('a wide glow counts, with grain over it too; a small or a weak one does not', () => {
    const counts = (image: PixelImage) => { const { share, levels } = darkGradient(cellColors(image)); return share >= GRADIENT_SHARE && levels >= GRADIENT_LEVELS; };
    assert.equal(counts(glow(1000, 50)), true);
    assert.equal(counts(glow(1000, 50, 5)), true, 'the grain does not take the bands away');
    assert.equal(counts(glow(400, 50)), false);
    assert.equal(counts(glow(1000, 10)), false);
  });

  test('a flat ground, a light gradient and a steep one have none', () => {
    assert.deepEqual(darkGradient(cellColors(picture(() => [10, 10, 10]))), { share: 0, levels: 0 });
    assert.equal(darkGradient(cellColors(picture((_, y) => { const v = 160 + y / 30; return [v, v, v]; }))).share, 0);
    assert.equal(darkGradient(cellColors(picture((x) => { const v = (x % 216) / 2; return [v, v, v]; }))).share, 0);
  });
});

describe('the ground of the brand', () => {
  type Ground = Record<string, unknown> | null;
  const composition = (grounds: Ground[]) => ({
    brand: 'lotus', ...SIZE,
    scenes: grounds.map((props, i) => ({
      startFrame: i * 60, endFrame: i * 60 + 60,
      layers: [
        { element: { id: 'basic.text', version: 1 }, startFrame: 0, endFrame: 60, z: 5, props: {} },
        ...(props ? [{ element: { id: 'texture.brand-ground', version: 1 }, startFrame: 0, endFrame: 60, z: 0, props: resolveProps(props, brandGroundEntry.props) }] : []),
      ],
    })),
  }) as unknown as ResolvedComposition;
  /** What the ground draws with those props, as the element does when its glow is up to the one of the kit. */
  const drawn = (props: Record<string, unknown>) => {
    const own = composition([props]);
    return cellsOf(kitGround(own, own.scenes[0], 1, 0)!);
  };
  const warn = (grounds: Ground[], pictures: CellColors[]) => {
    const lint = new DarkGradientLint(composition(grounds));
    pictures.forEach((cells, i) => lint.add(i * 60, cells));
    return lint.issues();
  };
  const wide = cellsOf(glowColor(1000, 50));

  test('its glow makes bands, and is not warned about: not the one of the kit, nor a smaller or a weaker one', () => {
    for (const props of [{}, { glowRadius: 700 }, { glowAlpha: 0.2 }, { glowCorner: 'top-left' }]) {
      const cells = drawn(props);
      assert.deepEqual(warn([props], [cells]), [], JSON.stringify(props));
      if (props.glowRadius === undefined) assert.ok(darkGradient(cells).share >= GRADIENT_SHARE, 'the same picture counts without the ground');
    }
  });

  test('a glow the document made larger or stronger is warned about, at the ground', () => {
    for (const props of [{ glowRadius: 1000 }, { glowAlpha: 0.3 }]) {
      const [issue, ...rest] = warn([props], [wide]);
      assert.equal(rest.length, 0, JSON.stringify(props));
      assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.gradient.banding', '/scenes/0/layers/1/props', 0]);
      assert.match(issue.hint!, /maior ou mais forte que o da marca/);
      assert.doesNotMatch(`${issue.message} ${issue.hint}`, /grain|grão/);
    }
  });

  test('another gradient over the ground of the kit, or without that ground, is warned about at the scene', () => {
    // The glow of Lotus is at the bottom right; this one comes from the top left.
    const { means, cols, rows } = drawn({});
    const other = { cols, rows, means: means.map((value, i) => { const cell = Math.floor(i / 3); return value + Math.max(0, 60 - 1.5 * Math.hypot(cell % cols, Math.floor(cell / cols))); }) };
    assert.equal(warn([{}], [other])[0].path, '/scenes/0');
    // As slow as the glow itself, and over all of the frame.
    assert.equal(warn([{}], [cellsOf((_, y) => [10 + y / 35, 10 + y / 35, 10 + y / 35])])[0].path, '/scenes/0');
    assert.equal(warn([null], [wide])[0].path, '/scenes/0');
  });

  test('one warning for the document, at the scene where it is the largest', () => {
    assert.deepEqual(warn([null], []), []);
    const [issue, ...rest] = warn([null, { glowRadius: 1200 }, {}], [cellsOf(glowColor(800, 50)), wide, drawn({})]);
    assert.equal(rest.length, 0);
    assert.deepEqual([issue.path, issue.frame], ['/scenes/1/layers/1/props', 60]);
    assert.match(issue.message, /em 2 cenas/);
  });
});
