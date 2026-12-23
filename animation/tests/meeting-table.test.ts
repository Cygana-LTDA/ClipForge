// Leaves on a hinge and objects of one stage in the other (perspective/hinge.ts, carry.ts), and the meeting table of the
// Lotus Squad (scene.meeting-table).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { lotus } from '../src/brand/lotus.ts';
import { bodyOrder, lying, on, type Body } from '../src/elements/scene/perspective/body.ts';
import { project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { carried, sized } from '../src/elements/scene/perspective/carry.ts';
import { hinged, leaf, onPlane, stone } from '../src/elements/scene/perspective/hinge.ts';
import { standing } from '../src/elements/scene/perspective/person.ts';
import { slab } from '../src/elements/scene/perspective/solid.ts';
import { ARMS, HALF, leafPlane } from '../src/elements/scene/objects/meeting.ts';
import { beside, LAYOUTS, leafDegrees, meetingBodies, PERSON, personReach, VIEWS, type Layout, type MeetingCues } from '../src/elements/scene/meeting-table/logic.ts';
import { MEETING_VIEWS } from '../src/elements/scene/meeting-table/manifest.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { deskCamera as slowCamera } from '../src/elements/scene/support-desk/logic.ts';
import { assertHandOffCaption, assertThingsOffCaption, bodiesOffCaption, captioned, thingsOfBodies } from './helpers/person-caption.ts';

const near = (a: readonly number[], b: readonly number[], by = 1e-6) => a.forEach((value, i) => assert.ok(Math.abs(value - b[i]) <= by, `[${a}] != [${b}]`));
const box = (points: readonly V3[]) => [0, 1, 2].flatMap((axis) => [Math.min(...points.map((p) => p[axis])), Math.max(...points.map((p) => p[axis]))]);
const pointsOf = (body: Body) => body.hulls.flatMap((piece) => piece.points);

test('a hinge: folded over the table face down, straight up, and open on the other side face up', () => {
  const [a, b] = [{ x: 0, y: 0 }, { x: 10, y: 0 }];
  for (const [degrees, tip, n] of [[0, [5, -4, 0], [0, 0, -1]], [90, [5, 0, 4], [0, -1, 0]], [180, [5, 4, 0], [0, 0, 1]]] as const) {
    const plane = hinged(a, b, degrees);
    near(on(plane, { x: 5, y: 4 }), tip);
    near(plane.n, n);
  }
  const { x, y } = onPlane(hinged(a, b, 180), [3, 7, 0]);
  near([x, y], [3, 7]);
});

test('a leaf keeps its thickness on the table when folded and under its top when open', () => {
  const look = { inner: '#ffffff', outer: '#000000', sides: { front: '#111111', up: '#111111', left: '#111111', right: '#111111', down: '#111111' } };
  const at = (degrees: number) => box(leaf(hinged({ x: 0, y: 0 }, { x: 10, y: 0 }, degrees), [{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 5, y: 4 }], 2, look).hulls[0].points);
  near(at(0), [0, 10, -4, 0, 0, 2]);
  near(at(180), [0, 10, 0, 4, -2, 0]);
});

test('a stone has its faces looking out, whatever the order of their corners', () => {
  const corners: V3[] = [[0, 0, 0], [4, 0, 0], [0, 4, 0], [0, 0, 4]];
  const { hulls } = stone(corners, [[0, 1, 2], [0, 3, 1], [0, 2, 3], [3, 2, 1]], () => '#ffffff');
  for (const { at, normal } of hulls[0].planes) for (const p of corners) assert.ok(p.reduce((sum, value, i) => sum + (value - at[i]) * normal[i], 0) <= 1e-9);
});

test('a solid of a table goes to a room at its size, place and height, and sees the camera from there', () => {
  const tones = { top: '#222222', light: '#333333', mid: '#111111', dark: '#000000' };
  let seen: Camera | null = null;
  const body = carried((at, camera) => {
    seen = camera;
    return { id: 'caixa', ...at, parts: [slab({ w: 100, d: 60, h: 20 }, tones, { top: [{ kind: 'line', points: [{ x: 0, y: 0 }, { x: 9, y: 0 }], color: '#ffffff', width: 10 }] })] };
  }, { x: 30, y: -40, z: 8, scale: 0.5 }, VIEWS.wide);
  near(box(pointsOf(body)), [30, 80, -40, -10, 8, 18]);
  assert.equal(seen!.distance, VIEWS.wide.distance * 2);
  const marks = body.paint.flatMap((paint) => (paint.kind === 'marks' ? paint.marks : []));
  assert.deepEqual(marks.map((mark) => mark.kind === 'line' && mark.width), [5]);
  near(on(sized(lying([1, 2, 3]), 0.5), { x: 10, y: 20 }, 4), [6, 12, 5]);
});

const CUES: MeetingCues = { open: [3, 30, 52, 73], gather: 103, case: 123, owner: 160, start: 203, end: 221 };
const FRAMES = 264;
const LABEL = { text: 'caso aberto', done: 'caso resolvido', size: 47 };
const bodiesAt = (frame: number, camera: Camera = VIEWS.wide, cues = CUES, layout: Layout = LAYOUTS.alone) => meetingBodies(lotus, camera, { frame, cues, label: LABEL, accent: lotus.colors.accent, layout });
const things = (bodies: readonly Body[]) => bodies.filter(({ id }) => id !== 'mesa' && !id.startsWith('aba'));
const moves = MEETING_VIEWS.flatMap((from) => MEETING_VIEWS.map((to) => [from, to] as const));

const sizeOnFrame = (camera: Camera, body: Body) => {
  const points = pointsOf(body).map((p) => project(camera, p));
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
};

test('table: folded, the four leaves meet in the middle; open, they make a square around the diamond', () => {
  for (const arm of ARMS) {
    const tip = { x: HALF * Math.SQRT1_2, y: HALF * Math.SQRT1_2 };
    near(on(leafPlane(arm, 0), tip), [0, 0, 0], 1e-6);
    near(on(leafPlane(arm, 180), tip), [arm.sx * HALF, arm.sy * HALF, 0], 1e-6);
    assert.ok(leafPlane(arm, 180).n[2] > 0.999);
  }
});

test('table: no body goes through another in any frame and view, also with every step on the same word', () => {
  const together: MeetingCues = { open: [0, 0, 0, 0], gather: 0, case: 0, owner: 0, start: 0, end: 0 };
  for (const cues of [CUES, together]) for (const view of MEETING_VIEWS) for (let frame = 0; frame < FRAMES; frame += view === 'wide' ? 1 : 3) bodyOrder(bodiesAt(frame, VIEWS[view], cues), VIEWS[view]);
});

test('table: the first leaf is already turning on frame 0, and each word opens one and brings its object', () => {
  assert.ok(leafDegrees(0, CUES.open[0]) > 45 && leafDegrees(0, CUES.open[0]) < 135);
  CUES.open.forEach((at, i) => {
    assert.ok(leafDegrees(at - 10, at) === 0 && leafDegrees(at + 4, at) === 180);
    assert.deepEqual([things(bodiesAt(at)).length, things(bodiesAt(at + 6)).length], [i, i + 1]);
  });
});

test('table: every word after that changes the scene on its frame', () => {
  const state = (frame: number, id: string) => JSON.stringify(bodiesAt(frame).find((body) => body.id === id));
  for (const [id, cue] of [['notebook', CUES.gather], ['pasta', CUES.case], ['peça', CUES.owner], ['pasta', CUES.start], ['pasta', CUES.end]] as const) assert.notEqual(state(cue - 1, id), state(cue + 1, id), `${id} em ${cue}`);
  // The folder and the stone are down on their words.
  const low = (frame: number, id: string) => Math.min(...pointsOf(bodiesAt(frame).find((body) => body.id === id)!).map((p) => p[2]));
  near([low(CUES.case, 'pasta')], [0]);
  near([low(CUES.owner, 'peça')], [21]);
  assert.ok(low(CUES.case - 4, 'pasta') > 20);
  // Both come from out of the frame, never out of nothing.
  for (const [id, cue] of [['pasta', CUES.case], ['peça', CUES.owner]] as const) {
    const first = bodiesAt(cue - 17).find((body) => body.id === id)!;
    const { left, top } = sizeOnFrame(VIEWS.wide, first);
    assert.ok(left >= 1080 || top >= 1920, `${id} nasce em (${left.toFixed(0)}, ${top.toFixed(0)})`);
  }
});

/** Title of two lines above; caption below the folder. */
const [TITLE_BOTTOM, CAPTION_TOP] = [440, 1136];

test('table: the case is open until its last item is ticked, and closed from there on', () => {
  const texts = (frame: number) => bodiesAt(frame).flatMap((body) => body.paint.flatMap((paint) => (paint.kind === 'marks' ? paint.marks : []))).flatMap((mark) => (mark.kind === 'text' ? [mark.text] : []));
  assert.deepEqual([CUES.case, CUES.end - 1, CUES.end, FRAMES - 1].map((frame) => texts(frame)), [['caso aberto'], ['caso aberto'], ['caso resolvido'], ['caso resolvido']]);
});

test('table: the objects at rest are whole on the frame and off the title, and the folder is over the caption, in every camera move', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 6) {
      const camera = slowCamera(VIEWS[from], VIEWS[to], frame, FRAMES);
      const bodies = things(bodiesAt(frame, camera));
      bodies.slice(0, 4).forEach((body, i) => {
        if (frame < CUES.open[i] + 16) return;
        const { left, right, top, bottom } = sizeOnFrame(camera, body);
        assert.ok(left >= -4 && right <= 1084 && top >= TITLE_BOTTOM && bottom <= 1500, `${from} → ${to}, quadro ${frame}: ${body.id} em ${[left, right, top, bottom].map(Math.round)}`);
      });
      const folder = bodies.find(({ id }) => id === 'pasta');
      if (folder && frame >= CUES.case) {
        const { bottom } = sizeOnFrame(camera, folder);
        assert.ok(bottom <= CAPTION_TOP, `${from} → ${to}, quadro ${frame}: pasta até ${bottom.toFixed(0)}`);
        // Under 32 px the layout lint says it is small.
        assert.ok(scaleAt(camera, [0, 100, 20]) * LABEL.size >= 32);
      }
    }
  }
});

const demo = captioned('meeting-table-person-demo', 'meeting-table');
const cameraWith = (from: keyof typeof VIEWS, to: keyof typeof VIEWS, frame: number) => beside(slowCamera(VIEWS[from], VIEWS[to], frame, FRAMES));

test('table: with a character the table is whole between the title and its head, and its feet are free on the floor', () => {
  for (const [from, to] of moves) {
    for (let frame = 0; frame < FRAMES; frame += 12) {
      const camera = cameraWith(from, to, frame);
      const where = `${from} → ${to}, quadro ${frame}`;
      const { feet, scale } = standing(camera, { layer: 'p', ...PERSON });
      const head = feet.y - PERSON.room * scale;
      assert.ok(feet.x >= 150 && feet.x <= 400 && feet.y <= 1780, `${where}: pés em (${feet.x.toFixed(0)}, ${feet.y.toFixed(0)})`);
      const bodies = bodiesAt(frame, camera, CUES, LAYOUTS.person);
      const seen = bodies.map((body) => sizeOnFrame(camera, body));
      // Leaves and folder are never under the figure. An ear may pass a little of its place.
      assert.ok(Math.max(...seen.map(({ bottom }) => bottom)) <= head + 12, `${where}: a mesa passa da cabeça`);
      const resting = seen.filter((_, i) => frame >= CUES.owner || !['peça'].includes(bodies[i].id));
      assert.ok(frame < CUES.owner || Math.min(...resting.map(({ top }) => top)) >= TITLE_BOTTOM, `${where}: um objeto sobe até o título`);
      // The caption is at the belly: below the shoulders and above the belt.
      assert.ok(head < 1400 - 0.3 * PERSON.room * scale && feet.y - 0.4 * PERSON.room * scale > 1400, `${where}: cintura longe da legenda`);
      assert.ok(scaleAt(camera, [0, 100, 20]) * LABEL.size * LAYOUTS.person.scale >= 40);
    }
  }
  for (let frame = 0; frame < FRAMES; frame += 1) {
    const camera = cameraWith('left', 'right', frame);
    const all = bodiesAt(frame, camera, CUES, LAYOUTS.person);
    bodyOrder(all, camera);
    for (const body of all) assert.ok(sizeOnFrame(camera, body).bottom < 1355, `quadro ${frame}: ${body.id} passa por baixo da legenda`);
    for (const body of all) {
      const [left, , , front] = box(pointsOf(body));
      assert.ok(front < PERSON.y - 60 || left > PERSON.x + 160, `quadro ${frame}: ${body.id} no lugar do personagem`);
    }
  }
});

test('table: the hand goes to the folder and to the list on their words, one at a time, and never jumps', () => {
  const amount = (frame: number, cues = CUES) => personReach(frame, cues).amount;
  assert.deepEqual([0, CUES.case, CUES.case + 10, CUES.owner + 10, CUES.start, CUES.end, FRAMES].map((frame) => Math.round(amount(frame))), [0, 0, 1, 0, 1, 1, 0]);
  for (const cues of [CUES, { ...CUES, start: CUES.case + 6, end: CUES.case + 8 }]) {
    for (let frame = 1; frame < FRAMES; frame += 1) {
      const [a, b] = [personReach(frame - 1, cues), personReach(frame, cues)];
      assert.ok(Math.abs(a.amount - b.amount) < 0.3, `quadro ${frame}`);
      if (a.at.join() !== b.at.join()) assert.ok(a.amount < 0.2 && b.amount === 0, `troca de alvo no quadro ${frame}, com a mão em ${a.amount.toFixed(2)}`);
    }
  }
});

test('table: the caption is free and off the hand, with any of the eight clients', () => {
  const camera = (frame: number) => cameraWith('left', 'right', frame);
  const at = (frame: number) => ({ camera: camera(frame), person: { layer: 'p', ...PERSON, reach: personReach(frame, CUES) } });
  for (const who of CLIENTS) assertHandOffCaption(demo, at, who);
  assert.deepEqual(bodiesOffCaption(demo, at), ['gecko', 'pen-sketch', 'pixel-person', 'armadillo', 'multimeter']);
  assertThingsOffCaption(demo, camera, (frame) => thingsOfBodies(bodiesAt(frame, camera(frame), CUES, LAYOUTS.person)));
});
