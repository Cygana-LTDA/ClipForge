// Elements that draw other layers (phases E and D): the wipe, the pulse, the split screen and the window. The pure
// geometry of each one, and the hosting rules on the example documents. Pixels belong to the suites `reveal` and `frames`.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { splitAt } from '../src/elements/layout/split-screen/logic.ts';
import { bandFront, fullRadius, wipeProgress } from '../src/elements/motion/clip-wipe/logic.ts';
import { pulseScale } from '../src/elements/motion/zoom-pulse/logic.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const CURVE = [0.2, 0, 0, 1] as const;

describe('motion.clip-wipe', () => {
  test('it shows a piece on the frame of its cue and everything on the last one', () => {
    assert.equal(wipeProgress(29, 30, 16, CURVE), 0);
    assert.ok(wipeProgress(30, 30, 16, CURVE) > 0);
    assert.equal(wipeProgress(45, 30, 16, CURVE), 1);
  });

  test('the circle reaches the farthest corner and the front leaves by the opposite one', () => {
    assert.equal(fullRadius(0, 0), Math.hypot(1080, 1920));
    assert.equal(fullRadius(540, 960), Math.hypot(540, 960));
    const [top, side] = bandFront(1).line;
    assert.deepEqual([top, side], [{ x: 3000, y: 0 }, { x: 0, y: 3000 }]);
  });
});

describe('motion.zoom-pulse', () => {
  test('it reaches the peak, comes back to exactly 1 and never adds two pulses', () => {
    const scales = Array.from({ length: 24 }, (_, frame) => pulseScale(frame, [4, 10], 8, 1.08, CURVE));
    assert.equal(scales[3], 1);
    assert.equal(Math.max(...scales), 1.08);
    assert.ok(scales.every((scale) => scale >= 1));
    assert.equal(scales[18], 1);
  });
});

describe('layout.split-screen', () => {
  const props = { axis: 'vertical', from: 1, to: 0.5, frames: 16, dividerWidth: 6, joinAt: 60 } as const;

  test('the sides always fill the frame, on whole pixels', () => {
    for (let frame = 0; frame < 90; frame++) {
      const { first, second } = splitAt(frame, 10, props, CURVE);
      assert.equal(first.width + second.width, 1080);
      assert.ok(Number.isInteger(first.width) && second.x === first.width);
    }
  });

  test('there is no line with one side only, nor after the sides join', () => {
    assert.equal(splitAt(0, 10, props, CURVE).divider, null);
    assert.equal(splitAt(40, 10, props, CURVE).divider?.height, 1920);
    const joining = splitAt(63, 10, props, CURVE).divider!;
    assert.ok(joining.height < 1920 && joining.y > 0);
    assert.equal(splitAt(76, 10, props, CURVE).divider, null);
  });
});

describe('layers drawn by another layer', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  const example = (name: string) => {
    const { composition, issues } = validateExample(manifest, name);
    assert.deepEqual(issues.filter((issue) => issue.severity === 'error'), [], name);
    return composition!;
  };
  /** Layer of an element in a scene, open for changes. */
  const layerOf = (composition: ResolvedComposition, element: string) =>
    (composition.scenes as any[]).flatMap((scene) => scene.layers.map((layer: any) => ({ layer, start: scene.startFrame }))).find(({ layer }) => layer.element.id === element)!;

  test('the examples draw every scene, the same in any seek order', () => {
    for (const name of ['reveal-demo.json', 'frames-demo.json']) {
      const composition = example(name);
      const frames = composition.scenes.flatMap((scene) => [scene.startFrame, scene.startFrame + 33, scene.endFrame - 1]);
      const forward = frames.map((frame) => render.renderFrame(composition, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse(), forward);
    }
  });

  for (const [name, element, prop] of [
    ['reveal-demo.json', 'motion.clip-wipe', 'content'],
    ['reveal-demo.json', 'motion.zoom-pulse', 'content'],
    ['frames-demo.json', 'ui.window-frame', 'content'],
    ['frames-demo.json', 'layout.split-screen', 'second'],
  ] as const) {
    test(`${element}: the layer is drawn once, inside; an id out of the scene or its own fails the frame`, () => {
      const composition = structuredClone(example(name));
      const { layer, start } = layerOf(composition, element);
      const at = start + layer.startFrame + 50;
      const html = render.renderFrame(composition, at);
      assert.equal(html.split(`data-cf-layer="${layer.props[prop]}"`).length, 2);
      layer.props[prop] = '00000000-0000-4000-8000-000000000001';
      assert.throws(() => render.renderFrame(composition, at), /não está na cena/);
      layer.props[prop] = layer.id;
      assert.throws(() => render.renderFrame(composition, at), /hospeda a si mesma/);
    });
  }
});
