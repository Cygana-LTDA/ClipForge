// The repair bench of Shiva Labs (scene.repair-bench) and the relief it uses: holes and shadows on the top of a solid.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { shivaLabs } from '../src/brand/shiva-labs.ts';
import { ahead } from '../src/elements/scene/perspective/ahead.ts';
import { project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { circle, disc, roundedRect } from '../src/elements/scene/perspective/marks.ts';
import { clip, eyeOver, well, withShadows } from '../src/elements/scene/perspective/relief.ts';
import { footprint } from '../src/elements/scene/perspective/person.ts';
import { drawingOrder, place, slab, type Solid, type Tones } from '../src/elements/scene/perspective/solid.ts';
import { BASE, COOLER, TAG } from '../src/elements/scene/objects/repair.ts';
import { benchCamera, benchSolids, NOTEBOOK, PERSON, SEAT, TABLE, VIEWS } from '../src/elements/scene/repair-bench/logic.ts';
import { BENCH_VIEWS } from '../src/elements/scene/repair-bench/manifest.ts';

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
const solidsAt = (frame: number, camera: Camera, cues = CUES) => benchSolids(shivaLabs, camera, frame, cues, LABEL, accent);

test('bench: no object goes through another in any frame, also with every step on the same word', () => {
  const together = { name: 0, seat: 0, screw: 0, plug: 0, spin: 0 };
  // Whether two solids cross does not depend on the camera.
  for (const cues of [CUES, together]) for (let frame = 0; frame < FRAMES; frame += 1) drawingOrder(solidsAt(frame, VIEWS.wide, cues), VIEWS.wide);
});

test('bench: everything stays on the table', () => {
  const { box: table } = TABLE;
  for (const solid of solidsAt(40, VIEWS.wide)) {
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

test('bench: the place of the character is free, on the frame, under the title and away from the cooler', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 12) {
      const camera = benchCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      // An object that touches the figure fails the order (perspective/person.ts).
      const order = drawingOrder([...solidsAt(frame, camera), footprint(camera, { layer: 'p', ...PERSON })], camera).map(({ solid }) => solid.id);
      assert.ok(order.lastIndexOf('base') < order.indexOf('personagem p'), 'o personagem fica na frente do notebook');
      const at: V3 = [PERSON.x, PERSON.y, 0];
      const feet = project(camera, at);
      const height = PERSON.height * scaleAt(camera, at);
      assert.ok(feet.x >= 120 && feet.x <= 330 && feet.y <= 1400 && feet.y - height >= TITLE_BOTTOM, `${from} → ${to}, quadro ${frame}: (${feet.x.toFixed(0)}, ${feet.y.toFixed(0)}), ${height.toFixed(0)}`);
      const fan = project(camera, [SEAT.x + COOLER.fins.x, SEAT.y + COOLER.d, SEAT.z]);
      assert.ok(fan.x - feet.x > 200, 'o cooler fica atrás do personagem');
    }
  }
});

test('bench: the notebook keeps its floor and four walls', () => {
  const [base] = solidsAt(80, VIEWS.wide);
  assert.equal(base.parts.length, 5);
  assert.deepEqual([base.x, base.y, base.parts[0].h], [NOTEBOOK.x, NOTEBOOK.y, BASE.floor]);
});
