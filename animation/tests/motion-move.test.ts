// motion.move and what a point by word needs around it: the pose, the frames of the example and the frames the lint
// measures. The rules of the values are in curves.test.ts, the refusals in the shared document fixtures, and the pixels
// in the golden suites `move`, `group` and `group-wide` and in render/test/integration/moved-layer.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { sampleFrames } from '../scripts/lint-example.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { moveStyle, squashAt } from '../src/elements/motion/move/logic.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { GROUND_ELEMENTS } from '../src/validate/layer-hosting.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';
import { fixturesRoot, loadContext } from './helpers/fixtures.ts';
import { resolveTrack } from '../src/time/track.ts';
import { validateDocument } from '../src/validate/document.ts';

const REST = { x: 0, y: 0, scale: 1, rotation: 0, opacity: 1 };

describe('motion.move', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string; components: { elements: Record<string, { surface?: unknown }> } };
  let composition: ResolvedComposition;
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
    const result = validateExample(manifest, 'move-demo.json');
    assert.deepEqual(result.issues, []);
    composition = result.composition!;
  });

  test('a layer in its place gets no style, and the numbers have fixed decimals', () => {
    assert.deepEqual(moveStyle(REST), {});
    assert.deepEqual(moveStyle({ ...REST, x: -0.0001, rotation: -720, scale: 1.000001, opacity: 0.99999 }), {});
    assert.deepEqual(moveStyle({ x: 12.34567, y: -3, scale: 0.4, rotation: 45, opacity: 1 / 3 }, 480), {
      transform: 'translate(12.346px, -3.000px) rotate(45.000deg) scale(0.40000)', transformOrigin: '480px 50%', opacity: 0.3333,
    });
  });

  test('an icon squashes on every beat but the last, less each time, and rests whole', () => {
    // bounce(2,0.25) in 40 frames: it hits at 16, 32 and 40.
    const { track } = resolveTrack({ points: [{ frame: 5, value: -300, curve: 'bounce(2,0.25)' }, { frame: 45, value: 0 }] }, { durationFrames: 90 });
    const lost = Array.from({ length: 60 }, (_, frame) => squashAt(track!, frame, 0.2)).flatMap((share, frame) => (share > 0 ? [[frame, share]] : []));
    assert.deepEqual(lost, [[20, 0.1], [21, 0.2], [22, 0.1], [36, 0.05], [37, 0.1], [38, 0.05]]);
    assert.equal(squashAt(track!, 21, 0), 0);
    assert.equal(squashAt(resolveTrack({ points: [{ frame: 0, value: 0, curve: 'elastic(2,0.1)' }, { frame: 40, value: 9 }] }, { durationFrames: 90 }).track!, 10, 0.2), 0);
    assert.deepEqual(moveStyle({ ...REST, squash: 0.2 }, 540, 900), { transform: 'translate(0.000px, 0.000px) scale(1.25000, 0.80000) rotate(0.000deg) scale(1.00000)', transformOrigin: '540px 900px' });
    assert.deepEqual(moveStyle({ ...REST, squash: 0 }, 540, 900), {});
  });

  test('the points by word start on the frame the transcript says', () => {
    // «guia» is the word 2, said at 1.2 s: frame 36. The gear is in its place, with no style, until it turns.
    const turned = (frame: number) => render.renderFrame(composition, frame).includes('transform-origin:480px 960px');
    assert.deepEqual([19, 20, 36, 37, 89].map(turned), [true, false, false, true, true]);
  });

  test('any order of frames draws the same, the content once, and the guard is there at rest too', () => {
    const frames = [0, 9, 36, 60, 89];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse(), forward);
    const moves = composition.scenes.flatMap((scene) => (scene.kind === 'layers' ? scene.layers.filter((layer) => layer.element.id === 'motion.move') : []));
    for (const html of forward) {
      assert.ok(html.split('fill-opacity="0"').length > moves.length);
      for (const { props } of moves) assert.equal(html.split(`data-cf-layer="${props.content}"`).length, 2);
      assert.doesNotMatch(html, /will-change/);
    }
  });

  test('a group draws its layers once, in the order of the list, inside one movement, and a group in it moves with it', () => {
    const { composition: groups } = validateExample(manifest, 'group-demo.json');
    const layers = (groups!.scenes[0] as { layers: { id: string; element: { id: string }; props: { content?: string[] } }[] }).layers;
    const [inner, outer] = layers.filter(({ element }) => element.id === 'motion.move');
    assert.deepEqual(outer.props.content!.at(-1), inner.id);
    for (const [frame, transforms, shown] of [[20, 1, outer.props.content!.slice(0, -1)], [55, 1, [...outer.props.content!, ...inner.props.content!]], [105, 1, [...outer.props.content!, ...inner.props.content!]]] as const) {
      const html = render.renderFrame(groups!, frame);
      const moved = html.slice(html.indexOf(`data-cf-layer="${outer.id}"`));
      const places = shown.map((id) => moved.indexOf(`data-cf-layer="${id}"`));
      assert.ok(places.every((place, i) => place > (places[i - 1] ?? 0)), `quadro ${frame}: ${places}`);
      for (const id of shown) assert.equal(html.split(`data-cf-layer="${id}"`).length, 2);
      assert.equal(html.split('transform-origin:475px 900px').length - 1, frame === 55 ? 0 : transforms);
    }
  });

  test('every ground of the catalogue is in the list the validators refuse', () => {
    const grounds = Object.entries(render.components.elements).filter(([, component]) => component.surface).map(([key]) => key.split('@')[0]);
    assert.deepEqual([...new Set(grounds)].sort(), [...GROUND_ELEMENTS].sort());
  });

  // The same frames as Sample_frames_include_the_points_and_turns_of_animated_values, in C#.
  test('the layout lint measures the points and the turns of a value, on the frames of the words', () => {
    const file = join(fixturesRoot, 'documents', 'valid', 'track-word.json');
    const { composition: words } = validateDocument(readFileSync(file, 'utf8'), loadContext(join(fixturesRoot, 'context', 'templates.context.json')));
    const plain = structuredClone(words!);
    for (const scene of plain.scenes) {
      if (scene.kind === 'template') scene.props = {};
      else for (const layer of scene.layers) layer.props = {};
    }
    // 72, 80 and 101 are measured anyway. The curve turns between 80 and 81.
    const before = sampleFrames(plain);
    assert.deepEqual(sampleFrames(words!).filter((frame) => !before.includes(frame)), [9, 28, 51, 55, 81, 117, 213]);
  });
});
