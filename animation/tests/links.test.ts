// What a link follows (docs/index.html#animacao-vinculo): where a layer is through everything that carries it, the clocks, and
// the two elements made for links. The numbers of a link are in curves.test.ts (shared fixture), the refusals in the shared
// document fixtures, and the pixels in the golden suites `link` and `link-wide`.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { graphHtml, layerGraph } from '../scripts/lib/curve-graph.ts';
import { sampleFrames } from '../scripts/lint-example.ts';
import type { ResolvedComposition, ResolvedLayer } from '../src/composition/types.ts';
import { followArrow } from '../src/elements/diagram/follow-arrow/geometry.ts';
import { layerTrack, type ScenePlace } from '../src/elements/shared/scene-tracks.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { trackAt } from '../src/time/track.ts';
import { validateDocument } from '../src/validate/document.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';
import { fixturesRoot, loadContext } from './helpers/fixtures.ts';

const REST = { x: { value: 0 }, y: { value: 0 }, scale: { value: 1 }, rotation: { value: 0 }, opacity: { value: 1 } };
const layer = (id: string, element: string, props: object, startFrame = 0, endFrame = 100) =>
  ({ id, path: `/${id}`, element: { id: element, version: 1 }, startFrame, endFrame, z: 0, props }) as unknown as ResolvedLayer;
const move = (id: string, content: string[], props: object, ...frames: number[]) => layer(id, 'motion.move', { ...REST, content, pivotX: 500, pivotY: 500, ...props }, ...frames);
const line = (at: number, to: number, last = 99) => ({ points: [{ frame: 0, value: at, curve: 'linear' }, { frame: last, value: to }] });
const follow = (of: string, at: number[]) => {
  const link = (axis: string) => ({ link: `other.${axis}`, of, at, from: [-5000, 5000], to: [-5000, 5000] });
  return { x: link('x'), y: link('y') };
};

/** Where the layer «seta» sees what it follows, to the hundredth. */
function seen(layers: ResolvedLayer[], frame: number): number[] {
  const place = { scene: { kind: 'layers', layers, startFrame: 0, durationFrames: 100 }, words: null, videoFrames: 100, horizontal: false } as unknown as ScenePlace;
  const arrow = layers.find(({ id }) => id === 'seta')!;
  return ['x', 'y'].map((axis) => Math.round(trackAt(layerTrack(place, arrow, axis), frame - arrow.startFrame) * 100) / 100 + 0);
}

describe('where a followed layer is', () => {
  const dot = layer('ponto', 'basic.solid', {});
  const arrow = (of: string, at: number[], startFrame = 0) => layer('seta', 'basic.solid', follow(of, at), startFrame);

  test('a loose layer is where it draws the point', () => {
    assert.deepEqual(seen([dot, arrow('ponto', [120, 80])], 40), [120, 80]);
  });

  test('a group moves, turns and grows the point about its pivot, and a group in a group does it twice', () => {
    // 100 to the right of the pivot, turned a quarter to the right, is 100 below it; at double size, 200.
    const inside = move('dentro', ['ponto'], { rotation: { value: 90 }, scale: { value: 2 } });
    assert.deepEqual(seen([dot, inside, arrow('ponto', [600, 500])], 0), [500, 700]);
    const outside = move('fora', ['dentro'], { x: line(0, 99), rotation: { value: 90 } });
    // 200 below, turned again: 200 to the left, plus the frames walked.
    assert.deepEqual(seen([dot, inside, outside, arrow('ponto', [600, 500])], 30), [330, 500]);
  });

  test('a group followed by itself tells its own movement', () => {
    assert.deepEqual(seen([move('grupo', ['ponto'], { x: line(0, 99) }), dot, arrow('grupo', [500, 500])], 30), [530, 500]);
  });

  test('what carries both changes nothing between them, and the rest is undone for the one inside', () => {
    const turned = { rotation: { value: 90 }, x: { value: 300 } };
    assert.deepEqual(seen([dot, move('grupo', ['ponto', 'seta'], turned), arrow('ponto', [120, 80])], 0), [120, 80]);
    // The arrow is in a group that walks 300 and grows to the double: outside is (120 − 500 − 300) / 2 from its pivot.
    assert.deepEqual(seen([dot, move('grupo', ['seta'], { x: { value: 300 }, scale: { value: 2 } }), arrow('ponto', [120, 500])], 0), [160, 500]);
  });

  test('a layer that walks a line is at its place in the queue', () => {
    const path = { nodes: [{ x: 0, y: 200, corner: true }, { x: 990, y: 200, corner: true }] };
    const walker = (content: string) => ({ content, anchorX: 500, anchorY: 500, facing: 0 });
    const walk = layer('fila', 'motion.path', { path, progress: line(0, 1), layers: [walker('outro'), walker('ponto')], spacing: 100, spacingIn: 'px', direction: 'none', turnReach: 10 });
    assert.deepEqual(seen([dot, layer('outro', 'basic.solid', {}), walk, arrow('ponto', [500, 450])], 50), [400, 150]);
  });

  test('outside the time of the group the layer is loose, and outside its own time it stays where it was', () => {
    const group = move('grupo', ['ponto'], { x: { value: 50 } }, 20, 60);
    assert.deepEqual([10, 30, 70].map((frame) => seen([dot, group, arrow('ponto', [0, 0])], frame)[0]), [0, 50, 0]);
    const brief = layer('ponto', 'basic.solid', {}, 20, 60);
    const walking = move('grupo', ['ponto'], { x: line(0, 39, 39) }, 20, 60);
    assert.deepEqual([0, 20, 59, 90].map((frame) => seen([brief, walking, arrow('ponto', [0, 0])], frame)[0]), [0, 0, 39, 39]);
  });

  test('a late follower repeats the other some frames later, on the clock of the scene', () => {
    const late = layer('seta', 'basic.solid', { x: { ...follow('grupo', [500, 500]).x, offsetFrames: 10 }, y: { value: 0 } }, 25);
    assert.equal(seen([dot, move('grupo', ['ponto'], { x: line(0, 99) }), late], 40)[0], 530);
  });
});

// The same frames as Sample_frames_include_the_points_and_turns_of_animated_values, in C#.
test('the layout lint measures the ends of a link to a clock, on the frames of the document', () => {
  const file = join(fixturesRoot, 'documents', 'valid', 'links.json');
  const { composition } = validateDocument(readFileSync(file, 'utf8'), loadContext(join(fixturesRoot, 'context', 'templates.context.json')));
  const plain = structuredClone(composition!);
  for (const scene of plain.scenes) if (scene.kind === 'layers') for (const layer of scene.layers) layer.props = {};
  const before = sampleFrames(plain);
  // A fifth of 90 frames is 17.8, in a layer that begins at 10.
  assert.deepEqual(sampleFrames(composition!).filter((frame) => !before.includes(frame)), [17, 18]);
});

describe('the elements made for links', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  for (const name of ['link-demo.json', 'link-wide-demo.json', 'group-demo.json', 'group-wide-demo.json']) {
    test(`${name}: valid and the same in any order of frames`, () => {
      const { issues, composition } = validateExample(manifest, name);
      assert.deepEqual(issues, []);
      const frames = [0, 50, composition!.durationFrames - 1];
      const forward = frames.map((frame) => render.renderFrame(composition!, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(composition!, frame)).reverse(), forward);
      for (const html of forward) assert.doesNotMatch(html, /will-change|NaN/);
    });
  }

  test('a bar of the video is empty on the first frame, full on the last, and goes on over the cut', () => {
    const { composition } = validateExample(manifest, 'link-wide-demo.json');
    // Where the full part begins: the bar is 1600 wide at 160, and an empty one is not drawn.
    const begins = (frame: number) => /<g clip-path[^>]*><rect x="([^"]+)" y="960.00"/.exec(render.renderFrame(composition!, frame))?.[1] ?? null;
    assert.deepEqual([0, 1, 99, 100, 148, 149].map(begins), [null, '-1429.26', '-376.91', '-366.17', '149.26', '160.00']);
  });

  test('the graph of a link shows where the other layer went, not all that the link could reach', () => {
    const { composition } = validateExample(manifest, 'link-demo.json');
    const graph = layerGraph(composition!, manifest, '0/7');
    assert.deepEqual(graph.tracks.map(({ prop }) => prop), ['x', 'y', 'side', 'away']);
    const html = graphHtml([graph], manifest, 30);
    assert.equal(html.split('Acompanha outra camada').length - 1, 3);
    assert.doesNotMatch(html, /3840/);
  });

  test('the tip of the arrow keeps the gap on every side, with its round corner', () => {
    for (const side of [0, 90, 180, 37]) {
      const { head, shaft, outline } = followArrow(300, 400, side, 12, 200, 16);
      const away = ([x, y]: readonly [number, number]) => Math.hypot(x - 300, y - 400);
      assert.ok(Math.abs(away(head[0]) - outline / 2 - 12) < 1e-9);
      assert.ok(Math.abs(away(shaft[1]) + 16 / 2 - 212) < 1e-9);
    }
    assert.deepEqual(followArrow(300, 400, 90, 12, 200, 16).head[0].map(Math.round), [300, 414]);
  });
});
