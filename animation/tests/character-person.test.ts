// character.person and the character rig (elements/character/rig): catalog registration, pure geometry, IK, the
// action timeline (blend, blink, lip flap), looks, the example and the purity of the static render.
// Pixels belong to the golden suite `character-person` (npm run test:golden -- --suite character-person).
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { elementEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { personEntry } from '../src/elements/character/person/manifest.ts';
import { enterX, speechSpans } from '../src/elements/character/person/logic.ts';
import { ACTIONS, BLEND, blinkOpen, lipFlap, poseAt } from '../src/elements/character/rig/actions.ts';
import { drawCharacter } from '../src/elements/character/rig/body.ts';
import { apply, capsule, compose, ellipse, pathD, rotate, translate } from '../src/elements/character/rig/geom.ts';
import { LOOK_PRESET_NAMES, lookOf } from '../src/elements/character/rig/looks.ts';
import { limbDir, reach, SKELETON } from '../src/elements/character/rig/pose.ts';
import { pixel } from '../src/brand/pixel.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

const color = (token: string) => (token.startsWith('#') ? token.toUpperCase() : pixel.colors[token].toUpperCase());
const light = { rim: '#D24A55', dark: '#1A0A0B', shade: 1, highlight: '#FFFFFF' };
const close = (a: number, b: number, eps = 1e-6) => Math.abs(a - b) < eps;

describe('character.person', () => {
  test('is in the catalog once, vertical 1080 x 1920, alpha (draws only the person)', () => {
    assert.equal(elementEntries.filter((entry) => entry.id === 'character.person' && entry.version === 1).length, 1);
    assert.deepEqual(personEntry.constraints.sizes, [{ width: 1080, height: 1920 }]);
    assert.equal(personEntry.constraints.alpha, true);
    assert.ok(manifest.elements.some((entry) => entry.id === 'character.person'));
  });

  test('geometry: compose applies the child first; paths serialize without -0', () => {
    const m = compose(translate(10, 0), rotate(Math.PI / 2));
    const p = apply(m, { x: 1, y: 0 });
    assert.ok(close(p.x, 10) && close(p.y, 1));
    const d = pathD(ellipse(0, 0, 2, 1));
    assert.ok(d.startsWith('M2 0C') && d.endsWith('Z'));
    assert.ok(!d.includes('-0 ') && !d.includes('-0C'));
    assert.ok(pathD(capsule({ x: 0, y: 0 }, { x: 0, y: 10 }, 2, 1)).endsWith('Z'));
  });

  test('two-bone IK puts the hand on the target, with the elbow on either side', () => {
    const target = { x: -8.6, y: -37 };
    for (const side of [1, -1] as const) {
      const arm = reach(SKELETON.shoulderNear, target, side);
      const u = limbDir(arm.raise);
      const elbow = { x: SKELETON.shoulderNear.x + u.x * SKELETON.upperArm, y: SKELETON.shoulderNear.y + u.y * SKELETON.upperArm };
      const f = limbDir(arm.raise + arm.bend);
      const hand = { x: elbow.x + f.x * SKELETON.forearm, y: elbow.y + f.y * SKELETON.forearm };
      assert.ok(close(hand.x, target.x, 1e-6) && close(hand.y, target.y, 1e-6), `lado ${side}`);
    }
  });

  test('blink: deterministic, a few closed frames per 3–5 s, different per character', () => {
    const a = Array.from({ length: 300 }, (_, f) => blinkOpen(f, 'a'));
    assert.deepEqual(a, Array.from({ length: 300 }, (_, f) => blinkOpen(f, 'a')));
    const closed = a.filter((v) => v < 0.1).length;
    assert.ok(closed >= 2 && closed <= 8, `quadros fechados: ${closed}`);
    assert.notDeepEqual(a, Array.from({ length: 300 }, (_, f) => blinkOpen(f, 'b')));
  });

  test('lip flap opens only inside spoken words', () => {
    const spans = [{ start: 10, end: 20, letters: 7 }];
    assert.equal(lipFlap(5, spans), 0);
    assert.equal(lipFlap(20, spans), 0);
    assert.ok(lipFlap(12, spans) > 0.2);
    assert.deepEqual(
      speechSpans([{ index: 3, text: 'sistema,', startFrame: 100, endFrame: 110 }, { index: 4, text: 'x', startFrame: 111, endFrame: 112 }], 3, 3, 90),
      [{ start: 10, end: 20, letters: 7 }],
    );
  });

  test('timeline: an action fades in over BLEND frames and then is exactly its own pose; any frame order agrees', () => {
    const timeline = [{ action: 'shrug' as const, from: 0 }, { action: 'point' as const, from: 30 }];
    const solo = [{ action: 'point' as const, from: 30 }];
    const after = poseAt(timeline, 30 + BLEND + 3, 'k');
    assert.deepEqual(after, poseAt(solo, 30 + BLEND + 3, 'k'));
    const mid = poseAt(timeline, 30 + Math.floor(BLEND / 2), 'k');
    assert.notDeepEqual(mid, poseAt(solo, 30 + Math.floor(BLEND / 2), 'k'));
    const frames = [0, 31, 33, 60, 12];
    assert.deepEqual(frames.map((f) => poseAt(timeline, f, 'k')), [...frames].reverse().map((f) => poseAt(timeline, f, 'k')).reverse());
  });

  test('every action and look draws a closed display list, without strokes and with unique clip ids', () => {
    for (const look of LOOK_PRESET_NAMES) {
      for (const action of ACTIONS) {
        const shapes = drawCharacter({ look: lookOf(look), pose: poseAt([{ action, from: 0 }], 20, look), x: 540, y: 1300, height: 600, facing: 1, color, light, key: `${look}-${action}` });
        assert.ok(shapes.length > 20, `${look}/${action}`);
        const ids = shapes.flatMap((s) => (s.kind === 'lit' ? [s.id] : []));
        assert.equal(new Set(ids).size, ids.length);
        for (const s of shapes) if (s.kind !== 'shadow') assert.ok(!s.d.includes('NaN'), `${look}/${action}`);
      }
    }
  });

  test('a mirrored character keeps the light on the same screen side', () => {
    const shapes = (facing: 1 | -1) => drawCharacter({ look: lookOf('owner'), pose: poseAt([], 0, 'm'), x: 540, y: 1300, height: 600, facing, color, light, key: 'm' });
    const firstLit = (facing: 1 | -1) => shapes(facing).find((s) => s.kind === 'lit')!;
    // Rim layer = outline; shade layer = outline shifted LEFT (toward −x) in screen space, whichever way it faces.
    for (const facing of [1, -1] as const) {
      const lit = firstLit(facing);
      assert.ok(lit.kind === 'lit');
      const x0 = Number(lit.layers[0].d.slice(1).split(' ')[0]);
      const x1 = Number(lit.layers[1].d.slice(1).split(' ')[0]);
      assert.ok(x1 < x0, `facing ${facing}`);
    }
  });

  test('the walk-in slides from outside the frame to x and stops there', () => {
    const props = { x: 700, enter: 'walk-right' as const, enterFrames: 30, height: 600 };
    assert.ok(enterX(props, 0) > 1080);
    assert.equal(enterX(props, 30), 700);
    assert.equal(enterX({ ...props, enter: 'none' }, 0), 700);
  });

  test('the example validates against the real manifest', () => {
    const result = validateExample(manifest, 'character-person-demo.json');
    assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), []);
    assert.ok(result.composition);
  });

  test('draws people on frame 0 and any seek order gives the same markup', () => {
    const composition = validateExample(manifest, 'character-person-demo.json').composition!;
    assert.ok(render.renderFrame(composition, 0).includes('clipPath'));
    const frames = [0, 6, 30, 45, 89];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    const backward = [...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse();
    assert.deepEqual(forward, backward);
  });
});
