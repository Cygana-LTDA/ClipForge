// What the author now decides in the pieces that used to decide alone: media.image and media.ken-burns v2, basic.block
// v2, diagram.curved-arrow v2, diagram.tree v2, data.timeline-scroll v2 and the rooms with shots by frame. The pixels are
// in the golden suites media-cutout, pieces-by-hand, tree-by-words and rooms-by-frame.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { radialSide } from '../src/brand/gesture.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { cornerRadius, groupOf } from '../src/elements/basic/block/logic.ts';
import { cameraAt } from '../src/elements/data/timeline-scroll/logic.ts';
import { drawProgress } from '../src/elements/diagram/draw.ts';
import { shotStarts } from '../src/elements/scene/rooms/visit.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { exampleAssets } from './helpers/example-assets.ts';
import { validateExample } from './helpers/example-context.ts';

const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
const example = (name: string) => validateExample(manifest, `${name}-demo.json`).composition!;
const assets = Object.fromEntries(exampleAssets().map(({ assetId }) => [assetId, { kind: 'image' as const, url: `${assetId}.jpg` }]));

let draw: (composition: ResolvedComposition, frame: number) => string;
before(async () => {
  const mod = await importTsx('tests/helpers/media-render-entry.tsx');
  draw = (what, frame) => mod.renderWithAssets(what, frame, assets);
});
/** The same document with one layer in another version. */
const inVersion = (composition: ResolvedComposition, scene: number, layer: number, version: number, props: Record<string, unknown> = {}) => {
  const copy = structuredClone(composition) as any;
  const { element, props: own } = copy.scenes[scene].layers[layer];
  element.version = version;
  Object.assign(own, props);
  return copy as ResolvedComposition;
};

describe('media', () => {
  const cutout = example('media-cutout');

  test('nothing is painted behind a cut-out picture, unless the author asks', () => {
    const boxOf = (html: string) => html.match(/<div data-cf-object="imagem"[^>]*>/)![0];
    assert.ok(!/background/.test(boxOf(draw(cutout, 20))), boxOf(draw(cutout, 20)));
    assert.match(boxOf(draw(inVersion(cutout, 0, 1, 1, { background: 'bg' }), 20)), /background/);
  });

  test('the camera slides at zoom 1; v1 stood still', () => {
    const picture = (html: string) => html.match(/<img[^>]*>/)![0];
    assert.notEqual(picture(draw(cutout, 45)), picture(draw(cutout, 90)));
    const v1 = inVersion(cutout, 1, 0, 1, { background: 'bg' });
    assert.equal(picture(draw(v1, 45)), picture(draw(v1, 90)));
  });
});

describe('basic.block v2', () => {
  const pieces = example('pieces-by-hand');

  test('a block comes from the side of the group it is on, whatever its index', () => {
    const group = [{ x: 540, y: 700 }, { x: 360, y: 880 }, { x: 540, y: 880 }, { x: 720, y: 880 }, { x: 540, y: 1060 }];
    assert.deepEqual(group.map((own) => Math.round(radialSide(own, group))), [-90, 180, 90, 0, 90]);
    assert.equal(radialSide(group[0], [group[0]]), 90, 'alone, from below');
  });

  test('the group is the blocks that say the same total and move', () => {
    const own = (pieces.scenes[0] as any).layers[1].props;
    const { group } = groupOf(pieces.scenes[0], own);
    assert.equal(group.length, 5);
    const parted = structuredClone(pieces.scenes[0]) as any;
    parted.layers[2].props.still = true;
    parted.layers[3].props.count = 3;
    assert.equal(groupOf(parted, own).group.length, 3);
  });

  test('two still blocks side by side make one bar: no gesture, and round corners only outside', () => {
    assert.deepEqual([cornerRadius('all', 8), cornerRadius('left', 8), cornerRadius('none', 8)], ['8px 8px 8px 8px', '8px 0 0 8px', '0 0 0 0']);
    const { startFrame } = pieces.scenes[1];
    const still = (frame: number) => draw(pieces, startFrame + frame).replaceAll(/data-cf-local-frame="\d+"/g, '').replace(/^[\s\S]*?48px/, '48px');
    assert.equal(still(0), still(30));
    assert.match(still(0), /48px 0 0 48px[\s\S]*0 48px 48px 0/);
  });
});

test('diagram.curved-arrow v2 draws at the pace of the author, with the number in its size', () => {
  assert.equal(drawProgress(15, 30, 'linear'), 0.5);
  assert.ok(drawProgress(15, 30) > 0.5, 'the default slows down at the end, as v1');
  assert.ok(Math.abs(drawProgress(15, 30, 'ease-in-out') - 0.5) < 1e-9);
  assert.ok(drawProgress(4, 30, 'ease-in-out') < drawProgress(4, 30, 'linear'));
  const pieces = example('pieces-by-hand');
  const { startFrame } = pieces.scenes[2];
  assert.match(draw(pieces, startFrame + 55), /font-size:60px[^>]*>3</);
});

test('diagram.tree v2 opens each node on its word, and a child waits for its parent', () => {
  const tree = example('tree-by-words');
  const words = new Map(tree.words!.map(({ index, startFrame }) => [index, startFrame]));
  const labels = ['empresa', 'time só', 'mesa', 'parte', 'problema'];
  const seen = (frame: number) => labels.filter((label) => new RegExp(`opacity:(?!0[;"])[^>]*>${label}<`).test(draw(tree, frame)));
  assert.deepEqual(seen(words.get(5)! - 1), []);
  assert.deepEqual(seen(words.get(10)! - 1), ['empresa']);
  assert.deepEqual(seen(words.get(27)! - 1), ['empresa', 'time só', 'mesa']);
  assert.deepEqual(seen(371), labels);
  // The leaf is said before its parent.
  const early = inVersion(tree, 0, 1, 2, { cueWords: [5, 27, 16, 10, 30] });
  assert.ok(!draw(early, words.get(27)! - 1).match(/opacity:(?!0[;"])[^>]*>parte</));
});

test('data.timeline-scroll v2 begins resting on the item of the author', () => {
  const curve = [0, 0, 1, 1] as const;
  assert.deepEqual(cameraAt(0, [0, 30, 60, 90], 10, curve, 2), { position: 2, current: 2 });
  assert.deepEqual(cameraAt(59, [0, 30, 60, 90], 10, curve, 2), { position: 2, current: 2 });
  assert.deepEqual(cameraAt(99, [0, 30, 60, 90], 10, curve, 2), { position: 3, current: 3 });
  assert.deepEqual(cameraAt(35, [0, 30, 60, 90], 10, curve), { position: 0.6, current: 1 }, 'without it, from the first one');
  const pieces = example('pieces-by-hand');
  assert.match(draw(pieces, pieces.scenes[3].startFrame), /Conserto/);
});

describe('rooms without narration', () => {
  test('a shot starts on a frame or on a word, and one that says neither is refused by name', () => {
    assert.deepEqual(shotStarts([{}, { at: 80 }, { atWord: 4 }, { at: 200 }], [120]), [0, 80, 120, 200]);
    assert.throws(() => shotStarts([{ at: 0 }, {}], []), /tomada 2 da sala não diz quando começa/);
  });

  test('the folder of the team room may have no name, and has it only in the close shot', () => {
    const rooms = example('rooms-by-frame');
    const [team, support] = rooms.scenes;
    const says = (what: ResolvedComposition, frame: number, first: string, second: string) => new RegExp(`>${first}<[^]*>${second}<`).test(draw(what, frame));
    assert.ok(!says(rooms, team.startFrame + 82, 'caso', 'aberto'), 'the author asked for none');
    const named = structuredClone(rooms) as any;
    named.scenes[0].layers[2].props.showLabel = true;
    assert.ok(says(named, team.startFrame + 82, 'caso', 'aberto'));
    assert.ok(!says(named, team.startFrame + 40, 'caso', 'aberto'), 'from far it was too small to read');
    assert.ok(says(rooms, support.startFrame + 60, 'sem', 'teste'), 'the drive of the support room is readable from far');
  });
});
