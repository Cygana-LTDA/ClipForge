// The gesture of each brand (src/brand/gesture.ts, docs/planos/identidade-animacao-lotus.md) and the freeze of the motion
// the published entries were made with.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { generateLogosText } from '../scripts/build-brand-logos.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { brands } from '../src/brand/index.ts';
import { gesturePose, gestureRanks, gestureStart, trajectory } from '../src/brand/gesture.ts';
import { BRAND_LOGOS } from '../src/brand/logos.data.ts';
import { MOTION_V1 } from '../src/brand/motion-v1.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { GLYPH_ADVANCES } from '../src/elements/text/shared/advances.data.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';
import { packageRoot, repoRoot } from './helpers/fixtures.ts';

const byId = (id: string) => brands.find((brand) => brand.id === id)!;

let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
let manifest: AnimationManifest;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx('tests/helpers/render-entry.tsx');
});

describe('motion of the published entries', () => {
  test('is frozen at the values of the approved videos', () => {
    assert.deepEqual(MOTION_V1, { enterFrames: 12, enterCurve: [0.16, 1, 0.3, 1], spring: { mass: 1, stiffness: 180, damping: 18 } });
  });

  test('no element or template reads the motion of one fixed brand', () => {
    const offenders: string[] = [];
    for (const root of ['elements', 'templates']) {
      for (const file of readdirSync(join(packageRoot, 'src', root), { recursive: true, encoding: 'utf8' })) {
        if (/\.tsx?$/.test(file) && /brand\/(pixel|lotus|cygana|atomx|shiva-labs|irisac)\.ts/.test(readFileSync(join(packageRoot, 'src', root, file), 'utf8'))) offenders.push(file);
      }
    }
    assert.deepEqual(offenders, []);
  });
});

describe('brand gestures', () => {
  test('the parts rest exactly in place and are gone (or whole) at the cut', () => {
    for (const brand of brands) {
      for (let index = 0; index < 3; index++) {
        const resting = gesturePose(brand, { frame: 60, index, count: 3 });
        assert.ok(Math.hypot(resting.dx, resting.dy) < 0.05 && resting.reveal === null, `${brand.id}/${index}`);
        const last = gesturePose(brand, { frame: 74, index, count: 3, exitAt: 75 });
        if (brand.gesture.path === 'mask') assert.equal(last.hidden, true, brand.id);
        else assert.ok(Math.abs(Math.hypot(last.dx, last.dy)) > 0, brand.id);
        if (brand.gesture.exitFade) assert.equal(last.opacity, 0, brand.id);
      }
    }
  });

  test('a part is absent before its start and whole, never translucent, while it enters', () => {
    for (const brand of brands) {
      const ranks = gestureRanks(4, brand.gesture.order);
      assert.deepEqual([...ranks].sort(), [0, 1, 2, 3], brand.id);
      const late = ranks.indexOf(3);
      const start = gestureStart(brand, late, 4);
      assert.equal(start, 3 * brand.gesture.staggerFrames);
      assert.equal(gesturePose(brand, { frame: start - 1, index: late, count: 4 }).hidden, true);
      for (let frame = start; frame < start + 20; frame++) assert.equal(gesturePose(brand, { frame, index: late, count: 4 }).opacity, 1);
    }
  });

  test('each brand has its own trajectory: no two arms share a path', () => {
    assert.equal(new Set(brands.map((brand) => brand.gesture.path)).size, brands.length);
  });

  test('order: Lotus from the edges, Cygana from the focus, Shiva Labs in the three points of the trident', () => {
    assert.deepEqual(gestureRanks(5, 'outside-in'), [0, 2, 4, 3, 1]);
    assert.deepEqual(gestureRanks(5, 'inside-out'), [3, 1, 0, 2, 4]);
    assert.deepEqual(gestureRanks(3, 'trident'), [1, 0, 2]);
    assert.deepEqual(gestureRanks(3, 'reading'), [0, 1, 2]);
  });

  test('the elbow has the full length of the trajectory and turns only at 45°', () => {
    let length = 0;
    let previous = trajectory('elbow', 0, 260, 0, 1);
    for (let i = 1; i <= 2600; i++) {
      const point = trajectory('elbow', i / 2600, 260, 0, 1);
      length += Math.hypot(point.dx - previous.dx, point.dy - previous.dy);
      previous = point;
    }
    assert.ok(Math.abs(length - 260) < 0.5, String(length));
    assert.deepEqual([previous.dx, previous.dy].map(Math.abs), [0, 0]);
  });

  test('Pixel moves one cell and never passes the resting place; IRISAC breathes', () => {
    const over = (id: string) => Math.max(...Array.from({ length: 40 }, (_, frame) => gesturePose(byId(id), { frame, index: 0, count: 1, start: 0 }).dx));
    assert.ok(over('pixel') <= 0);
    assert.ok(over('irisac') > 0);
    assert.equal(gesturePose(byId('pixel'), { frame: 0, index: 0, count: 1 }).dx, -72);
  });

  test('the same document moves differently in every kit, in any seek order', () => {
    const composition = validateExample(manifest, 'gesture-demo.json').composition!;
    const frames = [2, 6, 11];
    const seen = brands.map((brand) => {
      const own = { ...composition, brand: brand.id };
      const forward = frames.map((frame) => render.renderFrame(own, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(own, frame)).reverse(), forward);
      return forward.join('');
    });
    assert.equal(new Set(seen).size, brands.length);
  });
});

describe('generated brand data', () => {
  test('the logos are the files of the kits, untouched', () => {
    assert.equal(readFileSync(join(packageRoot, 'src', 'brand', 'logos.data.ts'), 'utf8').replace(/\r\n/g, '\n'), generateLogosText());
  });

  test('the glyph table was measured on the display font each brand declares', () => {
    for (const brand of brands) {
      const font = brand.fonts.find((candidate) => candidate.token === 'display')!;
      const table = GLYPH_ADVANCES[`${font.family}@${brand.look.title.weight}`];
      assert.ok(table, `${brand.id}: rode node scripts/build-glyph-advances.ts`);
      assert.equal(table.sha256, createHash('sha256').update(readFileSync(join(repoRoot, font.file))).digest('hex'));
    }
  });
});

describe('brand.sign-off and texture.brand-ground', () => {
  test('the logo is there, whole and still, from the first frame; slogan and site come later', () => {
    const composition = validateExample(manifest, 'sign-off-demo.json').composition!;
    const logoAt = (frame: number) => /<svg[^>]*role="img"[\s\S]*?<\/svg>/.exec(render.renderFrame(composition, frame))?.[0];
    const first = logoAt(30);
    assert.ok(first?.includes(BRAND_LOGOS.pixel!.color!.primary.viewBox));
    for (const frame of [31, 36, 45, 89]) assert.equal(logoAt(frame), first);
    assert.ok(!/opacity|transform/.test(first!.slice(0, first!.indexOf('>'))));
    assert.ok(render.renderFrame(composition, 35).includes('visibility:hidden'));
    assert.ok(!render.renderFrame(composition, 60).includes('visibility:hidden'));
  });

  test('every arm has its vector; a kit without one fails instead of typing the name', () => {
    const composition = validateExample(manifest, 'sign-off-demo.json').composition!;
    for (const brand of brands) {
      const draw = () => render.renderFrame({ ...composition, brand: brand.id }, 60);
      if (brand.id === 'lotus') assert.throws(draw, /não tem logotipo em vetor/);
      else assert.ok(draw().includes(BRAND_LOGOS[brand.id]!.color!.primary.viewBox));
    }
  });

  test('the ground follows the kit', () => {
    const composition = validateExample(manifest, 'sign-off-demo.json').composition!;
    const ground = (id: string) => render.renderFrame({ ...composition, brand: id }, 10);
    assert.ok(ground('pixel').includes('background-size:72px 72px'));
    assert.ok(!ground('atomx').includes('background-size:72px 72px'));
    assert.ok(!ground('irisac').includes('background-size:72px 72px'));
    assert.ok(ground('shiva-labs').includes('linear-gradient(180deg, #FFFFFF0D'));
  });
});
