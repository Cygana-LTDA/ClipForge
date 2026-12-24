// What walks along a line (src/elements/shared/walk.ts) and motion.path: places, queue, direction and the line. The
// length of a path is in path.test.ts, the refusals in the shared document fixtures and the pixels in the golden suites.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { sampleFrames } from '../scripts/lint-example.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { drawnLength, lineStrokes, sideAt, walkerPose, walkOf, wayOf, type Queue } from '../src/elements/shared/walk.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { nodeShare, resolvePath, type MotionPath } from '../src/time/path.ts';
import { resolveTrack } from '../src/time/track.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const pathOf = (nodes: number[][], extra: object = {}): MotionPath => {
  const { path, issues } = resolvePath({ nodes: nodes.map(([x, y], i) => ({ id: `n${i}`, x, y, corner: true })), ...extra });
  assert.deepEqual(issues, []);
  return path!;
};
const trackOf = (value: object, path: MotionPath) => {
  const { track, issues } = resolveTrack(value, { durationFrames: 120, nodeAt: (id) => nodeShare(path, id) });
  assert.deepEqual(issues, []);
  return track!;
};
const queue = (more: Partial<Queue> = {}, count = 1, facing = 0): Queue =>
  ({ layers: Array.from({ length: count }, () => ({ content: 'a', anchorX: 0, anchorY: 0, facing })), spacing: 0, spacingIn: 'px', direction: 'none', turnReach: 10, ...more });

const RIGHT = pathOf([[0, 0], [1000, 0]]);
const there = { points: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 100, value: 1 }] };
const thereAndBack = { points: [{ frame: 0, value: 0, curve: 'linear' }, { frame: 50, value: 1 }], repeat: { mode: 'ping-pong', finish: 'cut' } };

describe('walking along a line', () => {
  const near = (actual: number, expected: number) => assert.ok(Math.abs(actual - expected) < 0.01, `${actual} ≠ ${expected}`);

  test('a queue keeps its distance in pixels, or repeats the leader some frames later', () => {
    const walk = walkOf(RIGHT, trackOf(there, RIGHT));
    const xs = (more: Partial<Queue>, frame: number) => [0, 1, 2].map((k) => Math.round(walkerPose(walk, queue(more, 3), k, frame).x));
    assert.deepEqual(xs({ spacing: 150 }, 50), [500, 350, 200]);
    // Before the start the queue waits on the extension of the line, never piled up on the first point.
    assert.deepEqual(xs({ spacing: 150 }, 0), [0, -150, -300]);
    assert.deepEqual(xs({ spacing: 20, spacingIn: 'frames' }, 50), [500, 300, 100]);
    assert.deepEqual(xs({ spacing: 20, spacingIn: 'frames' }, 0), [0, 0, 0]);
  });

  test('the way comes from the points, not from the little returns of the elastic', () => {
    const way = (value: object, frame: number) => wayOf(trackOf(value, RIGHT), frame);
    assert.deepEqual([0, 49, 51, 99, 101].map((frame) => way(thereAndBack, frame)), [1, 1, -1, -1, 1]);
    const elastic = { points: [{ frame: 0, value: 0, curve: 'elastic(3,0.2)' }, { frame: 60, value: 1 }] };
    assert.ok(Array.from({ length: 80 }, (_, frame) => way(elastic, frame)).every((sign) => sign === 1));
    // Standing between two stretches it keeps looking where it was going; before the first, where it will go.
    const stops = { points: [{ frame: 10, value: 1 }, { frame: 20, value: 1 }, { frame: 30, value: 0 }, { frame: 60, value: 0 }] };
    assert.deepEqual([0, 25, 50].map((frame) => way(stops, frame)), [-1, -1, -1]);
    assert.equal(way({ value: 0.5 }, 9), 1);
  });

  test('rotate looks where it goes, less where the drawing already points, and turns round on the way back', () => {
    const down = pathOf([[0, 0], [0, 800]]);
    const walk = walkOf(down, trackOf(thereAndBack, down));
    near(walkerPose(walk, queue({ direction: 'rotate' }), 0, 20).rotation, 90);
    near(walkerPose(walk, queue({ direction: 'rotate' }, 1, 90), 0, 20).rotation, 0);
    near(walkerPose(walk, queue({ direction: 'rotate' }), 0, 70).rotation, -90);
  });

  test('flip mirrors to the left only, and going straight up or down keeps the side it had', () => {
    const steps = pathOf([[0, 0], [300, 0], [300, 600], [0, 600]]);
    const side = (length: number, way: 1 | -1) => sideAt(steps, length, way, 10);
    assert.deepEqual([side(100, 1), side(600, 1), side(1100, 1)], [1, 1, -1]);
    // Back from the end: to the right, then up still to the right, then to the left.
    assert.deepEqual([side(1100, -1), side(600, -1), side(100, -1)], [1, 1, -1]);
    const up = pathOf([[0, 900], [0, 0]]);
    assert.equal(sideAt(up, 400, 1, 10), 1);
    const walk = walkOf(RIGHT, trackOf(thereAndBack, RIGHT));
    const mirrored = (frame: number, facing = 0) => walkerPose(walk, queue({ direction: 'flip' }, 1, facing), 0, frame).mirrored;
    assert.deepEqual([mirrored(20), mirrored(70), mirrored(20, 180), mirrored(70, 180)], [false, true, true, false]);
  });

  test('the line ends exactly under the first walker, on every frame', () => {
    const curve = resolvePath({ nodes: [{ x: 100, y: 900 }, { x: 500, y: 300 }, { x: 980, y: 1200 }] }).path!;
    const walk = walkOf(curve, trackOf({ points: [{ frame: 0, value: 0, curve: 'ease-in-out' }, { frame: 90, value: 1 }] }, curve));
    for (let frame = 1; frame <= 90; frame++) {
      const [stroke] = lineStrokes(curve, drawnLength(walk, 'follow', frame), 'solid', 8);
      const { x, y } = walkerPose(walk, queue(), 0, frame);
      assert.deepEqual(stroke.at(-1), { x, y }, `quadro ${frame}`);
    }
    assert.deepEqual(lineStrokes(curve, 0, 'solid', 8), []);
  });

  test('on the way back follow goes with the walker, stay leaves the line, and nothing passes the ends', () => {
    const walk = walkOf(RIGHT, trackOf(thereAndBack, RIGHT));
    const lengths = (line: 'follow' | 'stay' | 'whole' | 'none') => [25, 50, 75].map((frame) => Math.round(drawnLength(walk, line, frame)));
    assert.deepEqual(lengths('follow'), [500, 1000, 500]);
    assert.deepEqual(lengths('stay'), [500, 1000, 1000]);
    assert.deepEqual(lengths('whole'), [1000, 1000, 1000]);
    assert.deepEqual(lengths('none'), [0, 0, 0]);
    const beyond = walkOf(RIGHT, trackOf({ points: [{ frame: 0, value: -1 }, { frame: 10, value: 3 }] }, RIGHT));
    assert.deepEqual([0, 10].map((frame) => drawnLength(beyond, 'follow', frame)), [0, 1000]);
  });

  test('the dashes stay in their place while the line grows', () => {
    const [short, long] = [300, 700].map((length) => lineStrokes(RIGHT, length, 'dashed', 8));
    assert.ok(long.length > short.length);
    assert.deepEqual(long.slice(0, short.length - 1), short.slice(0, -1));
  });
});

describe('motion.path', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  for (const name of ['path-demo.json', 'path-wide-demo.json']) {
    test(`${name}: valid, each layer drawn once, the same in any order of frames`, () => {
      const { issues, composition } = validateExample(manifest, name);
      assert.deepEqual(issues, []);
      const frames = [0, 7, 46, 70, 119];
      const forward = frames.map((frame) => render.renderFrame(composition!, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(composition!, frame)).reverse(), forward);
      const ids = composition!.scenes.flatMap((scene) => (scene.kind === 'layers' ? scene.layers.map(({ id }) => id) : []));
      for (const html of forward) {
        for (const id of ids) assert.equal(html.split(`data-cf-layer="${id}"`).length, 2);
        assert.doesNotMatch(html, /will-change|NaN/);
      }
    });
  }

  test('the lint measures the frame of a point by node', () => {
    const { composition } = validateExample(manifest, 'path-demo.json');
    assert.ok([6, 46].every((frame) => sampleFrames(composition!).includes(frame)));
  });
});
