// The lamp with a hard edge (perspective/spotlight.ts) and the light studio of Cygana (scene.light-studio).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cygana } from '../src/brand/cygana.ts';
import type { Pt } from '../src/elements/diagram/path.ts';
import { bodyOrder, facing, lying, moved, on, type Body } from '../src/elements/scene/perspective/body.ts';
import { project, scaleAt, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { rect, type Mark } from '../src/elements/scene/perspective/marks.ts';
import { standing } from '../src/elements/scene/perspective/person.ts';
import { inTwoStates, isLit, pool, within, type Lamp } from '../src/elements/scene/perspective/spotlight.ts';
import { DRAG, HANDSET, NOTE, SHEET, WINDOW } from '../src/elements/scene/objects/studio.ts';
import { cursorAt, FLOOR, lampAt, PERSON, PHONE_AT, SHEET_AT, studioBodies, studioFloor, VIEWS, WINDOW_AT } from '../src/elements/scene/light-studio/logic.ts';
import { STUDIO_VIEWS } from '../src/elements/scene/light-studio/manifest.ts';
import { deskCamera as slowCamera } from '../src/elements/scene/support-desk/logic.ts';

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

test('studio: the place of the character is free, in the light, on the frame and below the caption', () => {
  const [wide, deep] = [220, 90];
  const inPlace = ({ hulls }: Body) => {
    const points = hulls.flatMap((piece) => piece.points);
    const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])];
    return Math.max(...xs) > PERSON.x - wide && Math.min(...xs) < PERSON.x + wide && Math.max(...ys) > PERSON.y - deep && Math.min(...ys) < PERSON.y + deep;
  };
  for (const frame of [0, CUES.ready, CUES.click, CUES.note, FRAMES]) for (const body of bodiesAt(frame)) assert.ok(!inPlace(body), `${body.id} no lugar do personagem`);
  const floor = lying([0, 0, FLOOR]);
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 12) {
      const camera = slowCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      const { feet, scale } = standing(camera, { layer: 'p', ...PERSON });
      const top = feet.y - PERSON.height * scale;
      assert.ok(top >= CAPTION_BOTTOM && feet.y <= 1700, `${from} → ${to}, quadro ${frame}: de ${top.toFixed(0)} a ${feet.y.toFixed(0)}`);
      const sides = [-wide, wide].map((x) => project(camera, on(floor, { x: PERSON.x + x, y: PERSON.y }) as V3).x);
      assert.ok(sides[0] >= 300 && sides[1] <= 1080, `${from} → ${to}, quadro ${frame}: ${sides.map(Math.round)}`);
    }
  }
});
