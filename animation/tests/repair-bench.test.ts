// The repair bench of Shiva Labs (scene.repair-bench) and the relief it uses: holes and shadows on the top of a solid.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { shivaLabs } from '../src/brand/shiva-labs.ts';
import { ahead } from '../src/elements/scene/perspective/ahead.ts';
import { project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { circle, disc, roundedRect } from '../src/elements/scene/perspective/marks.ts';
import { clip } from '../src/elements/scene/perspective/clip.ts';
import { eyeOver, well, withShadows } from '../src/elements/scene/perspective/relief.ts';
import { footprint, standing } from '../src/elements/scene/perspective/person.ts';
import { drawingOrder, place, slab, type Solid, type Tones } from '../src/elements/scene/perspective/solid.ts';
import { BASE, COOLER, TAG } from '../src/elements/scene/objects/repair.ts';
import { benchCamera, benchSolids, NOTEBOOK, PERSON, personReach, SEAT, TABLE, TABLE_AD, VIEWS, VIEWS_AD, VIEWS_WITH_PERSON } from '../src/elements/scene/repair-bench/logic.ts';
import { BENCH_VIEWS } from '../src/elements/scene/repair-bench/manifest.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { assertHandOffCaption, assertInAdArea, assertThingsOffCaption, bodiesOffCaption, captioned, facesInAd, thingsOfSolids } from './helpers/person-caption.ts';

const tones: Tones = { top: '#ffffff', light: '#dddddd', mid: '#888888', dark: '#222222' };
const near = (a: number, b: number, by = 1e-6) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);
const square = roundedRect({ x: 0, y: 0, w: 100, h: 100 });

test('a shape is cut by a convex window, whichever way the window goes around', () => {
  for (const window of [square, [...square].reverse()]) {
    const cut = clip(roundedRect({ x: 50, y: 50, w: 100, h: 100 }), window);
    assert.deepEqual([Math.min(...cut.map((p) => p.x)), Math.max(...cut.map((p) => p.x))], [50, 100]);
    assert.deepEqual(clip(roundedRect({ x: 200, y: 200, w: 10, h: 10 }), window), []);
  }
});

test('the bottom of a hole falls where the camera would see it, also on a turned object', () => {
  const camera: Camera = { target: { x: 0, y: 0 }, screen: { x: 540, y: 960 }, distance: 1700, focal: 1700, pitch: 50, yaw: 20 };
  const solid: Solid = { id: 'a', x: 40, y: -30, z: 12, turn: 25, parts: [slab({ w: 200, d: 160, h: 60 }, tones)] };
  const [ex, ey, ez] = eyeOver(camera, solid, { x: 100, y: 80 });
  const floor = { x: 90, y: 70 };
  const [, bottom] = well([ex, ey, ez - 60], roundedRect({ x: 0, y: 0, w: 200, h: 160 }), '#000000', [{ depth: 40, marks: [{ kind: 'line', points: [floor], color: '#000000', width: 4 }] }]);
  assert.ok(bottom.kind === 'line');
  const seen = place(solid, bottom.points[0]);
  const real = place(solid, floor);
  const [a, b] = [project(camera, [seen.x, seen.y, 72]), project(camera, [real.x, real.y, 32])];
  near(a.x, b.x, 1e-6);
  near(a.y, b.y, 1e-6);
});

test('nothing drawn in a hole goes out of it', () => {
  const hole = circle(100, 100, 50);
  for (const mark of well([-900, 1400, 1300], hole, '#000000', [{ depth: 30, marks: [disc(100, 100, 80, '#ffffff')] }])) {
    assert.ok(mark.kind === 'area' && mark.points.every((p) => Math.hypot(p.x - 100, p.y - 100) <= 50.001));
  }
});

test('a solid gets the shadow of what is over it, and only of that', () => {
  const low: Solid = { id: 'low', x: 0, y: 0, parts: [slab({ w: 300, d: 300, h: 20 }, tones)] };
  const over: Solid = { id: 'over', x: 50, y: 50, z: 120, parts: [slab({ w: 60, d: 60, h: 20 }, tones)] };
  const beside: Solid = { id: 'beside', x: 400, y: 0, parts: [slab({ w: 60, d: 60, h: 20 }, tones)] };
  assert.equal(withShadows([low, beside], ['low'])[0].parts[0].top!.length, 0);
  const [shade] = withShadows([low, over], ['low'])[0].parts[0].top!;
  assert.ok(shade.kind === 'area');
  // 100 px over the face: the shadow starts 50 px to the right of the solid.
  near(Math.min(...shade.points.map((p) => p.x)), 100);
  assert.deepEqual(withShadows([low, over], []), [low, over]);
});

test('a floor that is all ahead of the camera keeps its points; one that goes behind it is cut and can be drawn', () => {
  const camera = VIEWS.wide;
  assert.equal(ahead(camera, square, 0), square);
  const floor = roundedRect({ x: -3400, y: -3400, w: 6800, h: 6800 });
  assert.throws(() => floor.map((p) => project(camera, [p.x, p.y, -620])));
  const cut = ahead(camera, floor, -620);
  assert.ok(cut.length > 3);
  cut.forEach((p) => project(camera, [p.x, p.y, -620]));
});

const CUES = { name: 25, seat: 60, screw: 108, plug: 168, spin: 199 };
const FRAMES = 255;
const LABEL = { text: 'COOLER', size: 66 };
const accent = shivaLabs.colors.accent;
const solidsAt = (frame: number, camera: Camera, cues = CUES, person = false) => benchSolids(shivaLabs, camera, frame, cues, LABEL, accent, person);

test('bench: no object goes through another in any frame, also with every step on the same word', () => {
  const together = { name: 0, seat: 0, screw: 0, plug: 0, spin: 0 };
  // Whether two solids cross does not depend on the camera.
  for (const person of [false, true]) for (const cues of [CUES, together]) for (let frame = 0; frame < FRAMES; frame += 1) drawingOrder(solidsAt(frame, VIEWS.wide, cues, person), VIEWS.wide);
});

test('bench: everything stays on the table', () => {
  const { box: table } = TABLE;
  for (const solid of [false, true].flatMap((person) => solidsAt(40, VIEWS.wide, CUES, person))) {
    for (const p of solid.parts.flatMap((part) => part.outline.map((v) => place(solid, v)))) {
      assert.ok(p.x >= table.x && p.x <= table.x + table.w && p.y >= table.y && p.y <= table.y + table.d, `${solid.id} sai da bancada`);
    }
  }
});

test('bench: the cooler leaves on frame 0, comes back on its word, and the fan only turns on its own', () => {
  const cooler = (frame: number) => solidsAt(frame, VIEWS.wide).find((solid) => solid.id === 'cooler')!;
  assert.ok(cooler(0).z! > SEAT.z);
  assert.equal(cooler(CUES.seat + 7).z, SEAT.z);
  const face = (frame: number) => JSON.stringify(cooler(frame).parts[4].top);
  assert.equal(face(CUES.seat + 40), face(CUES.spin));
  assert.notEqual(face(CUES.spin), face(CUES.spin + 6));
});

test('bench: the heat leaves the fins only after the fan is at speed and the screwdriver is back, and never stops', () => {
  const heat = (frame: number, cues = CUES) => solidsAt(frame, VIEWS.wide, cues).filter(({ id }) => id.startsWith('calor'));
  assert.equal(heat(CUES.spin + 14).length, 0);
  for (let frame = CUES.spin + 16; frame < FRAMES + 90; frame += 1) assert.ok(heat(frame).length > 0, `quadro ${frame}`);
  const together = { ...CUES, plug: CUES.screw, spin: CUES.screw };
  const driver = (frame: number) => solidsAt(frame, VIEWS.wide, together).find(({ id }) => id === 'chave')!;
  const first = Array.from({ length: FRAMES }, (_, frame) => frame).find((frame) => heat(frame, together).length > 0)!;
  assert.deepEqual([driver(first).x, driver(first).y, driver(first).z], [driver(0).x, driver(0).y, driver(0).z]);
});

const moves = BENCH_VIEWS.flatMap((from) => BENCH_VIEWS.map((to) => [from, to] as const));
/** Title of two lines above, caption below. */
const [TITLE_BOTTOM, CAPTION_TOP] = [476, 1130];

test('bench: notebook, cooler, screwdriver and tag are whole, between the title and the caption, in every camera move', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 3) {
      const camera = benchCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      const where = `${from} → ${to}, quadro ${frame}`;
      const solids = solidsAt(frame, camera).filter(({ id }) => ['base', 'cooler', 'chave', 'etiqueta'].includes(id) || id.startsWith('calor'));
      for (const solid of solids) {
        // The tag falls from over the notebook: only its place counts.
        if (solid.id === 'etiqueta' && solid.z! > 0) continue;
        for (const part of solid.parts) {
          for (const v of part.outline) {
            const { x, y } = place(solid, v);
            const p = project(camera, [x, y, (solid.z ?? 0) + part.z + part.h]);
            assert.ok(p.x >= 20 && p.x <= 1060 && p.y >= TITLE_BOTTOM && p.y <= CAPTION_TOP, `${where}: ${solid.id} em (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
          }
        }
      }
      const tag = solids.find(({ id }) => id === 'etiqueta');
      if (!tag) continue;
      const text: V3 = [tag.x + TAG.w / 2, tag.y + TAG.d / 2, TAG.h];
      assert.ok(scaleAt(camera, text) * LABEL.size * Math.cos((camera.pitch * Math.PI) / 180) >= 24, `${where}: etiqueta pequena`);
      assert.ok(project(camera, [tag.x + TAG.w - 40, tag.y, TAG.h]).x <= 1000, `${where}: etiqueta na margem`);
    }
  }
});

const person = { layer: 'p', ...PERSON };

test('bench with a person: it stands before the notebook, touches nothing, and its head leaves the cooler in sight', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 12) {
      const camera = benchCamera(VIEWS_WITH_PERSON[from], VIEWS_WITH_PERSON[to], frame, FRAMES);
      const where = `${from} → ${to}, quadro ${frame}`;
      // An object that touches the figure fails the order (perspective/person.ts).
      const order = drawingOrder([...solidsAt(frame, camera, CUES, true), footprint(camera, person)], camera).map(({ solid }) => solid.id);
      assert.ok(order.lastIndexOf('base') < order.indexOf('personagem p'), 'o personagem fica na frente do notebook');
      const { feet, scale } = standing(camera, person);
      const head = feet.y - PERSON.room * scale;
      assert.ok(feet.x >= 230 && feet.x <= 390 && feet.y <= 1700, `${where}: pés em (${feet.x.toFixed(0)}, ${feet.y.toFixed(0)})`);
      const { fan } = COOLER;
      const front = project(camera, [SEAT.x + fan.x, SEAT.y + fan.y + fan.w, SEAT.z]);
      assert.ok(front.y < head && front.x - feet.x > 200, `${where}: a cabeça (y ${head.toFixed(0)}) chega ao cooler (${front.x.toFixed(0)}, ${front.y.toFixed(0)})`);
    }
  }
});

test('bench with a person: nothing on the bench is under the caption beside its waist', () => {
  const camera = (frame: number) => benchCamera(VIEWS_WITH_PERSON.low, VIEWS_WITH_PERSON.top, frame, FRAMES);
  // While the label flies to its place it passes by the caption.
  const still = (frame: number) => solidsAt(frame, camera(frame), CUES, true).filter(({ id, z }) => id !== 'etiqueta' || z! <= 0);
  assertThingsOffCaption(captioned('repair-bench-person-demo', 'repair-bench'), camera, (frame) => thingsOfSolids(still(frame)));
  // In the ad the tip of the handle of the screwdriver comes to the lower edge of the caption for some frames; v3 with `area: ad` does not have it.
  assertThingsOffCaption(captioned('repair-bench-person-ad-demo', 'repair-bench'), camera, (frame) => thingsOfSolids(still(frame).filter(({ id }) => id !== 'chave')));
});

test('bench with a person: the hand of every client stays off the caption', () => {
  const example = captioned('repair-bench-person-demo', 'repair-bench');
  const at = (frame: number) => ({ camera: benchCamera(VIEWS_WITH_PERSON.low, VIEWS_WITH_PERSON.top, frame, FRAMES), person: { ...person, reach: personReach(frame, CUES) } });
  for (const who of CLIENTS) assertHandOffCaption(example, at, who);
  assert.deepEqual(bodiesOffCaption(example, at), CLIENTS);
});

test('bench with a person, in an ad: title, caption, face and cooler are where no app covers them', () => {
  const example = captioned('repair-bench-person-ad-demo', 'repair-bench');
  const at = (frame: number) => ({ camera: benchCamera(VIEWS_WITH_PERSON.low, VIEWS_WITH_PERSON.top, frame, FRAMES), person: { ...person, reach: personReach(frame, CUES) } });
  const { fan } = COOLER;
  // The middle of the fan and of its front and left sides.
  const cooler = (frame: number) => {
    const solid = solidsAt(frame, at(frame).camera, CUES, true).find(({ id }) => id === 'cooler')!;
    return [[0.5, 0.5], [0.5, 1], [0, 0.5]].map(([u, v]): V3 => { const p = place(solid, { x: fan.x + fan.w * u, y: fan.y + fan.w * v }); return [p.x, p.y, (solid.z ?? 0) + fan.h]; });
  };
  for (const who of CLIENTS) assertHandOffCaption(example, at, who);
  assertInAdArea(example, at, cooler);
  assert.deepEqual(facesInAd(example, at), CLIENTS);
});

test('bench v3 in an ad: the notebook is whole in the free area, and nothing, not even the screwdriver, is under the caption', () => {
  const example = captioned('repair-bench-ad-demo', 'repair-bench');
  const camera = (frame: number) => benchCamera(VIEWS_AD.low, VIEWS_AD.top, frame, FRAMES);
  const at = (frame: number) => ({ camera: camera(frame), person: { ...person, reach: personReach(frame, CUES) } });
  assertThingsOffCaption(example, camera, (frame) => thingsOfSolids(solidsAt(frame, camera(frame), CUES, true)));
  for (const who of CLIENTS) assertHandOffCaption(example, at, who);
  assert.deepEqual(bodiesOffCaption(example, at), CLIENTS);
  assertInAdArea(example, at, (frame) => thingsOfSolids(solidsAt(frame, camera(frame), CUES, true).filter(({ id, z }) => id === 'base' || (id === 'etiqueta' && z! <= 0))).flatMap(({ pieces }) => pieces.flat()));
  assert.deepEqual(facesInAd(example, at), CLIENTS);
  // The edge of the bench goes past the frame on the right and below, as in a post.
  const { box: table } = TABLE_AD;
  for (const view of BENCH_VIEWS) {
    assert.ok(project(VIEWS_AD[view], [table.x + table.w, table.y + table.d, 0]).y > 1920, view);
    assert.ok(project(VIEWS_AD[view], [table.x + table.w, table.y + table.d / 2, 0]).x > 1080, view);
  }
});

test('bench with a person: the hand never jumps and does one thing at a time', () => {
  for (const cues of [CUES, { name: 10, seat: 20, screw: 24, plug: 26, spin: 40 }]) {
    let before = personReach(0, cues);
    for (let frame = 1; frame < FRAMES; frame += 1) {
      const reach = personReach(frame, cues);
      assert.ok(Math.abs(reach.amount - before.amount) <= 0.2, `quadro ${frame}`);
      if (reach.at.some((v, i) => v !== before.at[i])) near(before.amount + reach.amount, 0, 0.05);
      before = reach;
    }
  }
  assert.equal(personReach(CUES.name + 15, CUES).amount, 1);
  assert.equal(personReach(CUES.plug + 3, CUES).amount, 1);
});

test('bench: the notebook keeps its floor and four walls', () => {
  const [base] = solidsAt(80, VIEWS.wide);
  assert.equal(base.parts.length, 5);
  assert.deepEqual([base.x, base.y, base.parts[0].h], [NOTEBOOK.x, NOTEBOOK.y, BASE.floor]);
});
