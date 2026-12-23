// Scene in perspective: the camera, what covers what, and the support desk of Pixel (scene.support-desk).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { between, eye, project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { roundedRect } from '../src/elements/scene/perspective/marks.ts';
import { cylinder, drawingOrder, place, shadows, sides, slab, type Solid, type Tones } from '../src/elements/scene/perspective/solid.ts';
import { DRIVE, LAPTOP } from '../src/elements/scene/objects/office.ts';
import { deskCamera, deskSolids, BESIDE_PERSON, personReach, TABLE, VIEWS } from '../src/elements/scene/support-desk/logic.ts';
import { DESK_VIEWS } from '../src/elements/scene/support-desk/manifest.ts';
import { pixel } from '../src/brand/pixel.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { assertHandOffCaption, assertInAdArea, assertThingsOffCaption, bodiesOffCaption, captioned, facesInAd, thingsOfSolids } from './helpers/person-caption.ts';
import { footprint, standing } from '../src/elements/scene/perspective/person.ts';

const camera: Camera = { target: { x: 0, y: 0 }, screen: { x: 540, y: 960 }, distance: 1700, focal: 1700, pitch: 50, yaw: 20 };
const tones: Tones = { top: '#ffffff', light: '#dddddd', mid: '#888888', dark: '#222222' };
const box = (id: string, x: number, y: number, h = 100, z = 0): Solid => ({ id, x, y, z, parts: [slab({ w: 100, d: 100, h }, tones)] });
const near = (a: number, b: number, by = 1e-6) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);

test('the target falls on its place of the frame, at focal / distance', () => {
  const at = project(camera, [0, 0, 0]);
  near(at.x, 540);
  near(at.y, 960);
  near(scaleAt(camera, [0, 0, 0]), 1);
  assert.ok(scaleAt(camera, [0, 400, 0]) > 1, 'nearer is bigger');
  assert.ok(project(camera, [0, 0, 100]).y < at.y, 'up is up');
});

test('the eye is where the camera says: a point on the way to it does not leave the target', () => {
  const [x, y, z] = eye(camera);
  near(Math.hypot(x, y, z), camera.distance, 1e-6);
  const half = project(camera, [x / 2, y / 2, z / 2]);
  near(half.x, 540, 1e-6);
  near(half.y, 960, 1e-6);
});

test('a point behind the eye fails the frame instead of appearing upside down', () => {
  const [x, y, z] = eye(camera);
  assert.throws(() => project(camera, [x * 1.1, y * 1.1, z * 1.1]), /atrás da câmera/);
});

test('between two cameras: the ends are the two cameras', () => {
  assert.deepEqual(between(VIEWS.left, VIEWS.right, 0), VIEWS.left);
  near(between(VIEWS.left, VIEWS.right, 1).yaw, VIEWS.right.yaw);
});

test('sides look out of the solid', () => {
  const solid = box('a', 0, 0);
  for (const { a, b, normal } of sides(solid, solid.parts[0])) {
    const out = { x: (a.x + b.x) / 2 + normal.x - 50, y: (a.y + b.y) / 2 + normal.y - 50 };
    assert.ok(Math.hypot(out.x, out.y) > 50);
  }
});

test('order: the near one after the far one, the upper one after the lower one, whatever the list says', () => {
  const ids = (solids: Solid[]) => drawingOrder(solids, camera).map((item) => item.solid.id);
  assert.deepEqual(ids([box('near', 0, 200), box('far', 0, 0)]), ['far', 'near']);
  assert.deepEqual(ids([box('upper', 10, 10, 50, 100), box('lower', 0, 0)]), ['lower', 'upper']);
  assert.deepEqual(ids([{ ...box('turned', 0, 160), turn: 40 }, box('far', 0, 0)]), ['far', 'turned']);
});

test('two solids that pass through each other fail the frame with both names', () => {
  assert.throws(() => drawingOrder([box('caixa', 0, 0), box('caneca', 60, 60)], camera), /"caixa" atravessa "caneca"/);
});

test('the shadow goes away from the light and gets longer with the height', () => {
  const [low] = shadows(box('a', 0, 0, 50));
  const [high] = shadows(box('a', 0, 0, 150));
  assert.ok(Math.max(...high.map((p) => p.x)) > Math.max(...low.map((p) => p.x)));
  assert.equal(Math.min(...low.map((p) => p.x)), 0);
});

test('a round solid has its box around its middle', () => {
  assert.deepEqual(cylinder({ x: 50, y: 60, r: 20, h: 5 }, tones).box, { x: 30, y: 40, w: 40, d: 40 });
});

// The desk, in every frame of every camera move it offers.
const CUES = { plug: 62, files: 107, test: 125, done: 169 };
const FRAMES = 262;
const LABEL = { text: 'BACKUP', size: 46 };
const accent = pixel.colors.accent;
const solidsAt = (frame: number) => deskSolids(pixel, frame, CUES, LABEL, accent);

test('desk: no object goes through another in any frame', () => {
  for (const view of DESK_VIEWS) for (let frame = 0; frame < FRAMES; frame += 1) drawingOrder(solidsAt(frame), VIEWS[view]);
});

test('desk: everything stays on the table', () => {
  const { box: table } = TABLE;
  for (const solid of solidsAt(20)) {
    for (const part of solid.parts) {
      for (const p of part.outline.map((v) => place(solid, v))) {
        assert.ok(p.x >= table.x && p.x <= table.x + table.w && p.y >= table.y && p.y <= table.y + table.d, `${solid.id} sai da mesa`);
      }
    }
  }
});

const moves = DESK_VIEWS.flatMap((from) => DESK_VIEWS.map((to) => [from, to] as const));
/** The band of the caption keeps out of the drive and of the screen: nothing to read behind it. */
const CAPTION_TOP = 1130;

test('desk: the label is readable and the drive and the screen are whole and over the caption, in every camera move', () => {
  for (const [from, to] of moves) {
    for (let frame = 14; frame < FRAMES; frame += 8) {
      const at = deskCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      const [hd, , notebook] = solidsAt(frame);
      const panel = DRIVE.label;
      const text: V3 = [hd.x + panel.x + 20, hd.y + panel.y + panel.h / 2, DRIVE.h];
      assert.ok(scaleAt(at, text) * LABEL.size * 0.8 >= 24, `${from} → ${to}, quadro ${frame}: etiqueta pequena`);
      const corners: V3[] = [
        ...roundedRect({ x: hd.x, y: hd.y, w: DRIVE.w, h: DRIVE.d }).map((p): V3 => [p.x, p.y, DRIVE.h]),
        ...[0, LAPTOP.w].flatMap((x) => [LAPTOP.h, LAPTOP.h + LAPTOP.screen].map((z): V3 => [notebook.x + x, notebook.y + LAPTOP.hinge, z])),
      ];
      for (const corner of corners) {
        const p = project(at, corner);
        assert.ok(p.x >= 8 && p.x <= 1072 && p.y >= 560 && p.y <= CAPTION_TOP, `${from} → ${to}, quadro ${frame}: (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
      }
    }
  }
});

test('desk with a person: nothing goes through it in any view, and it stands below the drive and left of the caption', () => {
  for (const [use, { views, notes, person: place }] of Object.entries(BESIDE_PERSON)) for (const view of DESK_VIEWS) {
    const at = views[view];
    const person = { layer: 'p', ...place };
    for (let frame = 0; frame < FRAMES; frame += 2) drawingOrder([...deskSolids(pixel, frame, CUES, LABEL, '#BE1622', true, notes), footprint(at, person)], at);
    // In an ad the caption is above it (the test of desk v4).
    if (use === 'ad') continue;
    const { feet, scale } = standing(at, person);
    assert.ok(feet.x > 150 && feet.x < 340 && feet.y > 1480 && feet.y < 1840, `${view}: (${feet.x.toFixed(0)}, ${feet.y.toFixed(0)})`);
    assert.ok(feet.y - person.height * scale > 560, `${view}: a cabeça entra no título`);
  }
});

test('desk with a person: the hand of every client stays off the caption beside its waist', () => {
  const example = captioned('support-desk-person-demo', 'support-desk');
  const { views: { left, right }, person } = BESIDE_PERSON[3];
  const at = (frame: number) => ({ camera: deskCamera(left, right, frame, FRAMES), person: { layer: 'p', ...person, reach: personReach(pixel, frame, CUES) } });
  for (const who of CLIENTS) assertHandOffCaption(example, at, who);
  assert.deepEqual(bodiesOffCaption(example, at), ['gecko', 'pen-sketch']);
});

test('desk with a person: nothing on the desk is under the caption, beside its waist or in an ad', () => {
  const { left, right } = BESIDE_PERSON[3].views;
  assertThingsOffCaption(captioned('support-desk-person-demo', 'support-desk'), (frame) => deskCamera(left, right, frame, FRAMES), (frame) => thingsOfSolids(deskSolids(pixel, frame, CUES, LABEL, accent, true)));
  const { views, notes, panel } = BESIDE_PERSON.ad;
  assertThingsOffCaption(captioned('support-desk-ad-demo', 'support-desk'), (frame) => deskCamera(views.left, views.screen, frame, FRAMES), (frame) => thingsOfSolids(deskSolids(pixel, frame, CUES, LABEL, accent, true, notes, panel)));
});

test('desk with a person, in an ad: title, caption, face and the label of the drive are where no app covers them', () => {
  const example = captioned('support-desk-person-ad-demo', 'support-desk');
  const { views: { left, screen }, person } = BESIDE_PERSON[3];
  const at = (frame: number) => ({ camera: deskCamera(left, screen, frame, FRAMES), person: { layer: 'p', ...person, reach: personReach(pixel, frame, CUES) } });
  const label = (frame: number) => {
    const drive = deskSolids(pixel, frame, CUES, LABEL, accent, true).find(({ id }) => id === 'hd')!;
    const { x, y, w, h } = DRIVE.label;
    return [[x, y], [x + w, y], [x, y + h], [x + w, y + h]].map(([px, py]): [number, number, number] => { const p = place(drive, { x: px, y: py }); return [p.x, p.y, DRIVE.h]; });
  };
  for (const who of CLIENTS) assertHandOffCaption(example, at, who);
  assertInAdArea(example, at, label);
  // The others have the face too low for an ad (references/elements-perspective.md).
  assert.deepEqual(facesInAd(example, at), ['gecko', 'pen-sketch', 'pixel-person', 'anteater']);
});

test('desk v4 in an ad: the drive and the notebook are whole in the free area, and so is every face', () => {
  const example = captioned('support-desk-ad-demo', 'support-desk');
  const { views, person, panel, notes } = BESIDE_PERSON.ad;
  for (const from of DESK_VIEWS) for (const to of DESK_VIEWS) {
    const at = (frame: number) => ({ camera: deskCamera(views[from], views[to], frame, FRAMES), person: { layer: 'p', ...person, reach: personReach(pixel, frame, CUES) } });
    const things = (frame: number) => deskSolids(pixel, frame, CUES, LABEL, accent, true, notes, panel)
      .filter(({ id }) => id === 'hd' || id === 'notebook')
      .flatMap((solid) => solid.parts.flatMap((part) => part.outline.flatMap((v) => [part.z, part.z + part.h].map((z): [number, number, number] => { const p = place(solid, v); return [p.x, p.y, (solid.z ?? 0) + z]; }))));
    assertInAdArea(example, at, things);
    assert.deepEqual(facesInAd(example, at), CLIENTS);
    for (const who of CLIENTS) assertHandOffCaption(example, at, who);
    assert.deepEqual(bodiesOffCaption(example, at), CLIENTS);
  }
});

test('desk with a person: the hand never jumps and does one thing at a time', () => {
  for (const cues of [CUES, { plug: 24, files: 30, test: 34, done: 60 }]) {
    let before = personReach(pixel, 0, cues);
    for (let frame = 1; frame < FRAMES; frame += 1) {
      const now = personReach(pixel, frame, cues);
      assert.ok(Math.abs(now.amount - before.amount) < 0.3, `quadro ${frame}`);
      if (now.at[1] !== before.at[1]) assert.ok(now.amount < 0.01 && before.amount < 0.2, `quadro ${frame}: troca de alvo com a mão no meio do caminho`);
      before = now;
    }
  }
});
