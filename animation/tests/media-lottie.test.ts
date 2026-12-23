// media.lottie: catalog registration, the frame rule, the example and the static render. The player needs a DOM, so
// the pixels (and the two seek orders) belong to the golden suite: npm run test:golden -- --suite media-lottie
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { elementEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import type { RenderEnvironment } from '../src/runtime/environment.tsx';
import { lottieFrame } from '../src/elements/media/lottie/logic.ts';
import { lottieEntry } from '../src/elements/media/lottie/manifest.ts';
import { validateLottie } from '../src/validate/lottie.ts';
import { importTsx } from './helpers/bundle.ts';
import { exampleAssets, exampleImagePath } from './helpers/example-assets.ts';
import { validateExample } from './helpers/example-context.ts';

type Render = (composition: ResolvedComposition, frame: number, assets: RenderEnvironment['assets']) => string;

const files = exampleAssets().filter((asset) => asset.kind === 'lottie');
let manifest: AnimationManifest;
let render: Render;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = (await importTsx<{ renderWithAssets: Render }>('tests/helpers/media-render-entry.tsx')).renderWithAssets;
});

const timing = { frameRate: 60, frames: 90 };
const once = { speed: 1, startSeconds: 0, loop: false };

describe('media.lottie', () => {
  test('is in the catalog once and only takes assets of kind lottie', () => {
    assert.equal(elementEntries.filter((entry) => entry.id === 'media.lottie' && entry.version === 1).length, 1);
    assert.deepEqual((lottieEntry.props.asset as { kinds: string[] }).kinds, ['lottie']);
    assert.ok(manifest.elements.some((entry) => entry.id === 'media.lottie'));
  });

  test('plays in real time whatever the rate of the file, and holds the last whole frame', () => {
    assert.equal(lottieFrame(0, timing, once), 0);
    assert.equal(lottieFrame(3, timing, once), 6);
    assert.equal(lottieFrame(44, timing, once), 88);
    assert.equal(lottieFrame(45, timing, once), 89);
    assert.equal(lottieFrame(5000, timing, once), 89);
    assert.equal(lottieFrame(1, { frameRate: 24, frames: 48 }, once), 0.8);
    assert.equal(lottieFrame(0, { frameRate: 30, frames: 1 }, { ...once, startSeconds: 9 }), 0);
  });

  test('speed, start and loop', () => {
    assert.equal(lottieFrame(10, timing, { ...once, speed: 0.5 }), 10);
    assert.equal(lottieFrame(10, timing, { ...once, startSeconds: 0.25 }), 35);
    const loop = { ...once, loop: true };
    assert.equal(lottieFrame(44, timing, loop), 88);
    assert.equal(lottieFrame(45, timing, loop), 0);
    // Seconds that a double cannot hold still restart exactly at frame 0.
    for (let k = 1; k < 40; k++) assert.equal(lottieFrame(9 * k, { frameRate: 30, frames: 9 }, loop), 0);
    for (let k = 1; k < 40; k++) assert.equal(lottieFrame(k, { frameRate: 30, frames: 3 }, { ...loop, speed: 0.3 / 0.1 }), 0);
  });

  test('the handwritten files of the example are accepted by the validator', () => {
    assert.equal(files.length, 2);
    for (const file of files) assert.deepEqual(validateLottie(readFileSync(exampleImagePath(file))).issues, [], file.file);
  });

  test('the example validates against the real manifest', () => {
    const result = validateExample(manifest, 'media-lottie-demo.json');
    assert.deepEqual(result.issues, []);
    assert.ok(result.composition);
  });

  test('React leaves the host of the player empty; a boot without the animation is an error', () => {
    const composition = validateExample(manifest, 'media-lottie-demo.json').composition!;
    const assets = Object.fromEntries(files.map((file) => [file.assetId, { kind: 'lottie' as const, url: 'file:///x.json', data: JSON.parse(readFileSync(exampleImagePath(file), 'utf8')) as unknown }]));
    assert.match(render(composition, 20, assets), /left:240px;top:560px;width:600px;height:600px;overflow:hidden[^>]*><div style="width:100%;height:100%"><\/div>/);
    // For the lint a picture in a box is an object; one that fills the frame is the ground.
    assert.match(render(composition, 20, assets), /data-cf-object="animação"/);
    const filled = structuredClone(composition);
    for (const scene of filled.scenes) if (scene.kind === 'layers') for (const { element, props } of scene.layers) if (element.id === 'media.lottie') Object.assign(props, { x: 0, y: 0, width: 1080, height: 1920 });
    assert.doesNotMatch(render(filled, 20, assets), /data-cf-object/);
    for (const asset of Object.values(assets)) delete (asset as { data?: unknown }).data;
    assert.throws(() => render(composition, 20, assets), /runtime\.render_failed: o Lottie f5a00000/);
  });
});
