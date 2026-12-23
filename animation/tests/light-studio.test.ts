// The lamp with a hard edge (perspective/spotlight.ts) and the light studio of Cygana (scene.light-studio).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { cygana } from '../src/brand/cygana.ts';
import type { Pt } from '../src/elements/diagram/path.ts';
import { bodyOrder, facing, lying, moved, on, type Body } from '../src/elements/scene/perspective/body.ts';
import { project, scaleAt, type Camera } from '../src/elements/scene/perspective/camera.ts';
import { rect, type Mark } from '../src/elements/scene/perspective/marks.ts';
import { standing } from '../src/elements/scene/perspective/person.ts';
import { onPlane } from '../src/elements/scene/perspective/hinge.ts';
import { inTwoStates, isLit, pool, within, type Lamp } from '../src/elements/scene/perspective/spotlight.ts';
import { DRAG, HANDSET, NOTE, SHEET, WINDOW } from '../src/elements/scene/objects/studio.ts';
import { beside, cursorAt, lampAt, LAYOUTS, notePlane, PERSON, personReach, PHONE_AT, SHEET_AT, studioBodies, studioFloor, VIEWS, WINDOW_AT } from '../src/elements/scene/light-studio/logic.ts';
import { STUDIO_VIEWS } from '../src/elements/scene/light-studio/manifest.ts';
import { deskCamera as slowCamera } from '../src/elements/scene/support-desk/logic.ts';
import { bodyOf, TALL } from '../src/elements/character/eye/drawing.ts';
import type { EyeProps } from '../src/elements/character/eye/manifest.ts';
import { eyeAt, poseTimeline } from '../src/elements/character/eye/timeline.ts';
import { CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS } from '../src/lint/math.ts';
import { packageRoot } from './helpers/fixtures.ts';
import { assertThingsOffCaption, captioned, thingsOfBodies } from './helpers/person-caption.ts';

const near = (a: number, b: number, by: number) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);
const lamp: Lamp = { at: [0, 1000, 0], to: [0, 0, 0], half: 10 };
const wall = facing([0, 0, 0]);

test('a lamp in front of a wall makes a circle, and one that looks aside makes a longer shape', () => {
  const r = 1000 * Math.tan((10 * Math.PI) / 180);
  for (const p of pool(lamp, wall)) near(Math.hypot(p.x, p.y), r, 1e-6);
  const aside = pool({ ...lamp, at: [900, 1000, 0] }, wall);
  const size = (list: number[]) => Math.max(...list) - Math.min(...list);
  assert.ok(size(aside.map((p) => p.x)) > size(aside.map((p) => p.y)) * 1.2);
});

test('light that never reaches a floor still has an outline, far away', () => {
  const light = pool({ at: [0, 1000, 300], to: [0, 0, 300], half: 12 }, lying([0, 0, 0]));
  assert.ok(light.length > 2 && light.every((p) => Number.isFinite(p.x) && Number.isFinite(p.y)));
});

test('a face is lit when its four corners are, and then it has only the ready drawing', () => {
  assert.equal(isLit(lamp, facing([-50, 0, 50]), 100, 100), true);
  assert.equal(isLit(lamp, facing([-50, 0, 50]), 400, 100), false);
  const face = [[0, 0], [100, 0], [100, 100], [0, 100]].map(([x, y]) => ({ x, y }));
  const [dark, ready] = [rect(0, 0, 100, 100, '#111111'), rect(0, 0, 100, 100, '#ffffff')];
  assert.deepEqual(inTwoStates(face, face, true, [dark], [ready]), [ready]);
  const half = [[50, -10], [200, -10], [200, 110], [50, 110]].map(([x, y]) => ({ x, y }));
  const [first, cut] = inTwoStates(face, half, false, [dark], [ready]) as Extract<Mark, { kind: 'area' }>[];
  assert.equal(first, dark);
  assert.deepEqual([Math.min(...cut.points.map((p) => p.x)), Math.max(...cut.points.map((p) => p.x))], [50, 100]);
  assert.deepEqual(within(half, [rect(0, 0, 20, 20, '#ffffff')]), []);
  assert.throws(() => within(face, [{ kind: 'line', points: face, color: '#ffffff', width: 4 }]), /a luz não corta/);
});

const CUES = { draw: 44, ready: 81, phone: 109, click: 149, note: 233 };
const FRAMES = 261;
const LABEL = { text: 'AJUSTE', size: 52 };
const colors = { accent: cygana.colors.accent, note: cygana.colors.accentHi };
const bodiesAt = (frame: number, cues = CUES) => studioBodies(cygana, frame, cues, LABEL, colors);
const FRONT = moved(WINDOW_AT, { x: 0, y: 0 }, WINDOW.d);
const PHONE_FRONT = moved(PHONE_AT, { x: 0, y: 0 }, HANDSET.d);

test('studio: no body goes through another in any frame, also with every step on the same word', () => {
  const together = { draw: 0, ready: 0, phone: 0, click: 0, note: 0 };
  for (const cues of [CUES, together]) for (let frame = 0; frame < FRAMES; frame += 1) bodyOrder(bodiesAt(frame, cues), VIEWS.wide);
});

test('studio: the light is on the window on frame 0 and moves in the first second; the screens are ready on their words', () => {
  const at = (frame: number) => lampAt(cygana, frame, CUES);
  const circle = pool(at(0), FRONT);
  assert.ok(circle.every((p) => p.x > 0 && p.x < WINDOW.w && p.y < WINDOW.h));
  const middle = (points: readonly Pt[]) => points.reduce((sum, p) => sum + p.x, 0) / points.length;
  // It goes to the other side of the window, and is back on the button before it opens.
  assert.ok(middle(pool(at(12), FRONT)) - middle(circle) > 150);
  assert.ok(middle(pool(at(CUES.draw - 8), FRONT)) > WINDOW.w * 0.65);
  assert.ok(middle(pool(at(CUES.ready - 4), FRONT)) < WINDOW.w * 0.35);
  const [windowLit, phoneLit] = [(frame: number) => isLit(at(frame), FRONT, WINDOW.w, WINDOW.h), (frame: number) => isLit(at(frame), PHONE_FRONT, HANDSET.w, HANDSET.h)];
  assert.deepEqual([windowLit(CUES.ready - 4), windowLit(CUES.ready + 12)], [false, true]);
  assert.deepEqual([phoneLit(CUES.phone - 4), phoneLit(CUES.phone + 12)], [false, true]);
  // Between the two words the edge of the light crosses the phone: both states at once.
  const edge = pool(at(CUES.phone - 6), PHONE_FRONT).map((p) => p.x);
  assert.ok(Math.max(...edge) > 10 && Math.max(...edge) < HANDSET.w - 10);
  assert.ok(isLit(at(CUES.phone + 12), SHEET_AT, SHEET.w, SHEET.h));
});

test('studio: the floor is dark until the light opens, and the cursor and the note throw no shadow on it', () => {
  const floor = (frame: number, bodies = bodiesAt(frame)) => studioFloor(cygana, frame, CUES, bodies, { ground: '#0A0A0A', lit: '#E9E9E9', seam: '#CECECE' })[0].marks;
  const lit = (marks: readonly Mark[]) => marks.filter((mark) => mark.kind === 'area' && mark.fill === '#E9E9E9').length;
  assert.deepEqual([lit(floor(40)), lit(floor(CUES.ready + 12))], [0, 1]);
  const without = bodiesAt(240).filter(({ id }) => id !== 'cursor' && id !== 'recado');
  assert.equal(without.length, bodiesAt(240).length - 2);
  assert.deepEqual(floor(240), floor(240, without));
});

test('studio: the plan is drawn from its word until the light opens, and the cursor drags the picture', () => {
  const lines = (frame: number, id = 'janela') => JSON.stringify(bodiesAt(frame).find((body) => body.id === id)).split('"line"').length - 1;
  assert.equal(lines(CUES.draw), 0);
  for (let frame = CUES.draw; frame < CUES.ready - 4; frame += 4) assert.ok(lines(frame + 4) >= lines(frame), `quadro ${frame}`);
  assert.ok(lines(CUES.draw + 10) > 10 && lines(CUES.draw + 33) > lines(CUES.draw + 20));
  assert.ok(lines(CUES.ready - 1, 'celular') > 20);
  const { x, y, w, h } = WINDOW.image;
  assert.deepEqual([cursorAt(CUES.draw, CUES), cursorAt(CUES.draw + DRAG, CUES)], [{ x, y }, { x: x + w, y: y + h }]);
});

test('studio: the note sticks on its word and the button answers the click', () => {
  const has = (frame: number, id: string) => bodiesAt(frame).some((body) => body.id === id);
  assert.deepEqual([has(CUES.note - 9, 'recado'), has(CUES.note - 8, 'recado')], [false, true]);
  const paper = (frame: number) => JSON.stringify(bodiesAt(frame).find(({ id }) => id === 'recado'));
  assert.equal(paper(CUES.note + 1), paper(CUES.note + 20));
  const page = (frame: number) => JSON.stringify(bodiesAt(frame).find(({ id }) => id === 'janela'));
  assert.notEqual(page(CUES.click - 1), page(CUES.click));
});

test('studio: the cursor is on the button at the click, never stops for a second, and does not jump', () => {
  const { button } = WINDOW;
  const tip = cursorAt(CUES.click, CUES);
  assert.ok(tip.x > button.x && tip.x < button.x + button.w && tip.y > button.y && tip.y < button.y + button.h);
  const step = (a: number, b: number) => Math.hypot(cursorAt(a, CUES).x - cursorAt(b, CUES).x, cursorAt(a, CUES).y - cursorAt(b, CUES).y);
  for (let frame = 1; frame < FRAMES; frame += 1) assert.ok(step(frame, frame - 1) < 60, `quadro ${frame}`);
  for (let frame = 0; frame < FRAMES - 30; frame += 1) assert.ok(Math.max(...[10, 20, 30].map((by) => step(frame, frame + by))) > 3, `parado em ${frame}`);
});

const moves = STUDIO_VIEWS.flatMap((from) => STUDIO_VIEWS.map((to) => [from, to] as const));
/** Title of two lines above, caption below. */
const [TITLE_BOTTOM, CAPTION_TOP, CAPTION_BOTTOM] = [440, 1130, 1212];

test('studio: the screens are whole between the title and the caption, and the sheet is below it, in every camera move', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 6) {
      const camera = slowCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      const where = `${from} → ${to}, quadro ${frame}`;
      const corners = (plane: typeof FRONT, w: number, h: number) => [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y]) => project(camera, on(plane, { x, y })));
      for (const [name, points] of [['janela', corners(FRONT, WINDOW.w, WINDOW.h)], ['celular', corners(PHONE_FRONT, HANDSET.w, HANDSET.h)]] as const) {
        for (const p of points) assert.ok(p.x >= 20 && p.x <= 1060 && p.y >= TITLE_BOTTOM && p.y <= CAPTION_TOP, `${where}: ${name} em (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
      }
      for (const p of corners(SHEET_AT, SHEET.w, SHEET.h)) assert.ok(p.x >= 20 && p.y >= CAPTION_BOTTOM && p.y <= 1800, `${where}: folha em (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
      const text = on(FRONT, { x: 556 + NOTE.w / 2, y: 206 + NOTE.h / 2 });
      assert.ok(scaleAt(camera, text) * LABEL.size >= 24, `${where}: recado pequeno`);
    }
  }
});

// The studio with the eye of Cygana.
const demo = captioned('light-studio-person-demo', 'light-studio');
const cameraWith = (from: keyof typeof VIEWS, to: keyof typeof VIEWS, frame: number) => beside(slowCamera(VIEWS[from], VIEWS[to], frame, FRAMES));
const seen = (camera: Camera, { hulls }: Body) => {
  const points = hulls.flatMap((piece) => piece.points).map((p) => project(camera, p));
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
};
/** Pill of one line at the waist: y 1400, size 46. */
const PILL = { top: 1355, bottom: 1445 };

for (const [version, layout] of [[2, LAYOUTS.person], [3, LAYOUTS.personV3]] as const) {
  const PAD_AT = layout.pad!;
  const withPerson = (frame: number, cues = CUES) => studioBodies(cygana, frame, cues, LABEL, colors, layout);

  test(`studio with a character (v${version}): no body goes through another, and its place on the floor is free`, () => {
    const together = { draw: 0, ready: 0, phone: 0, click: 0, note: 0 };
    for (const cues of [CUES, together]) for (let frame = 0; frame < FRAMES; frame += 1) bodyOrder(withPerson(frame, cues), beside(VIEWS.wide));
    for (let frame = 0; frame < FRAMES; frame += 1) {
      for (const { id, hulls } of withPerson(frame)) {
        const ys = hulls.flatMap((piece) => piece.points).map((p) => p[1]);
        assert.ok(Math.max(...ys) < PERSON.y - 12 || Math.min(...ys) > PERSON.y + 12, `quadro ${frame}: ${id} no lugar do personagem`);
      }
    }
  });

  test(`studio with a character (v${version}): the screens are under the title, the pad over the caption and the plan below it, in every camera move`, () => {
    for (const [from, to] of moves) {
      for (let frame = 0; frame < FRAMES; frame += 12) {
        const camera = cameraWith(from, to, frame);
        const where = `${from} → ${to}, quadro ${frame}`;
        const of = (id: string) => seen(camera, withPerson(frame).find((body) => body.id === id)!);
        for (const id of ['janela', 'celular', 'bloco', 'rascunho']) {
          const { left, right, top, bottom } = of(id);
          assert.ok(left >= 20 && right <= 1070 && top >= TITLE_BOTTOM && bottom <= 1880, `${where}: ${id} em ${[left, right, top, bottom].map(Math.round)}`);
          assert.ok(bottom < PILL.top || top > PILL.bottom, `${where}: ${id} passa por baixo da legenda`);
        }
        const { feet, scale } = standing(camera, { layer: 'p', ...PERSON });
        assert.ok(feet.y + 9 * (PERSON.height * scale) / TALL < PILL.top && feet.y - PERSON.height * scale > 800, `${where}: chão em ${feet.y.toFixed(0)}`);
      }
    }
  });

  test(`studio with a character (v${version}): its finger takes the note from the pad and has it on the window on the word`, () => {
    const still = (frame: number) => notePlane(frame, CUES, PAD_AT);
    assert.deepEqual(still(0), still(CUES.note - 15));
    const stuck = still(CUES.note);
    assert.ok(Math.abs(onPlane(FRONT, stuck.o).x - 556) < 1 && Math.abs(onPlane(FRONT, stuck.o).y - 206) < 1);
    for (let frame = 0; frame < FRAMES; frame += 1) {
      const { amount, at } = personReach(frame, CUES, PAD_AT);
      // While the note moves the hand is on it.
      if (JSON.stringify(still(frame)) !== JSON.stringify(still(frame + 1))) assert.equal(amount, 1, `quadro ${frame}: o recado anda sem a mão`);
      near(onPlane(still(frame), at).x, 40, 1e-6);
    }
    assert.equal(personReach(CUES.click, CUES, PAD_AT).amount, 0);
    assert.equal(personReach(FRAMES, CUES, PAD_AT).amount, 0);
  });

  test(`studio with a character (v${version}): both hands stay off the caption and on the frame`, () => {
    const { left: from, right: to } = CONSERVATIVE_MARGINS;
    assertThingsOffCaption(demo, (frame) => cameraWith('left', 'near', frame), (frame) => thingsOfBodies(studioBodies(cygana, frame, CUES, LABEL, colors, LAYOUTS.personV3)));
  for (const pill of demo.pills) assert.ok(pill.left >= from && pill.right <= 1080 - to && pill.bottom <= CAPTION_LIMIT_Y, pill.text);
    const eye = JSON.parse(readFileSync(join(packageRoot, 'examples', 'light-studio-person-demo.json'), 'utf8')).scenes[0].layers.find((layer: { element: { id: string } }) => layer.element.id === 'character.eye').props as EyeProps;
    const start = (index: number) => demo.words.find((word) => word.index === index)!.startFrame;
    const timeline = poseTimeline([{ at: 0, pose: eye.pose }, ...eye.poses!.map(({ atWord, pose }) => ({ at: start(atWord), pose }))], []);
    const lines = eye.lines!.map(({ fromWord, toWord }) => ({ from: fromWord, to: toWord }));
    for (let frame = 0; frame < FRAMES; frame += 1) {
      const camera = cameraWith('left', 'near', frame);
      const { feet, scale } = standing(camera, { layer: 'p', ...PERSON });
      const k = (PERSON.height * scale) / TALL;
      const { at, amount } = personReach(frame, CUES, PAD_AT);
      const goal = project(camera, at);
      const { hands, tip } = bodyOf({ ...eyeAt(timeline, frame, 30, { words: demo.words, lines, absolute: frame }), reach: { x: (goal.x - feet.x) / k, y: (goal.y - feet.y) / k, amount } });
      for (const [x, y] of [[hands[0].x, hands[0].y], [hands[1].x, hands[1].y], tip].map(([hx, hy]) => [feet.x + hx * k, feet.y + hy * k])) {
        assert.ok(x > 30 && x < 1050, `quadro ${frame}: mão em x ${x.toFixed(0)}`);
        // The whole hand is 40 units around the wrist.
        assert.ok(y + 40 < PILL.top - 20, `quadro ${frame}: mão em y ${y.toFixed(0)}, sobre a legenda`);
      }
    }
  });
}
