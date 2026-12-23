// Bodies in any direction (perspective/body.ts, cable.ts) and the server room of AtomX (scene.network-room).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { atomx } from '../src/brand/atomx.ts';
import { polylineLength } from '../src/elements/diagram/path.ts';
import { cut } from '../src/elements/scene/perspective/clip.ts';
import { ahead, bodyOrder, box, disk, facing, join, lying, on, shadowMarks, swung, tone, type Body, type Material } from '../src/elements/scene/perspective/body.ts';
import { stretch, strip } from '../src/elements/scene/perspective/cable.ts';
import { project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { OUTLET, RACK_SIZE, TAG } from '../src/elements/scene/objects/network.ts';
import { ALONE, beside, FLOOR, layoutOf, OUTLET_AT, PERSON, personReach, RACK_AT, roomBodies, roomPlaces, TAG_AT, TOGETHER, VIEWS, WALL } from '../src/elements/scene/network-room/logic.ts';
import { ROOM_VIEWS } from '../src/elements/scene/network-room/manifest.ts';
import { deskCamera as slowCamera } from '../src/elements/scene/support-desk/logic.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { assertHandOffCaption, assertThingsOffCaption, bodiesOffCaption, captioned, thingsOfBodies } from './helpers/person-caption.ts';

const camera: Camera = { target: { x: 0, y: 0 }, screen: { x: 540, y: 900 }, distance: 2000, focal: 1900, pitch: 82, yaw: 15 };
const material: Material = { front: '#808080', up: '#ffffff', left: '#dddddd', right: '#333333', down: '#000000' };
const near = (a: number, b: number, by = 1e-6) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);
const cube = (id: string, o: V3): Body => join(id, box(facing(o), { x: 0, y: 0, w: 100, h: 100 }, 100, material));

test('a wall goes right and down, and a floor goes right and to the viewer', () => {
  assert.deepEqual(on(facing([1, 2, 3]), { x: 10, y: 20 }, 5), [11, 7, -17]);
  assert.deepEqual(on(lying([1, 2, 3]), { x: 10, y: 20 }, 5), [11, 22, 8]);
  const turned = swung(facing([0, 0, 0]), 90);
  near(turned.n[0], -1);
});

test('the sides of a box look out of it, whatever the way its outline came', () => {
  for (const { paint } of [box(facing([0, 0, 0]), { x: 0, y: 0, w: 100, h: 60, cut: 12 }, 40, material), disk(facing([50, 0, -30]), { x: 0, y: 0 }, 30, 40, material)]) {
    const middle: V3 = [50, 20, -30];
    for (const face of paint) {
      if (face.kind !== 'face') continue;
      const out = [0, 1, 2].reduce((sum, i) => sum + (face.points[0][i] - middle[i]) * face.normal[i], 0);
      assert.ok(out > 0, `${face.normal}`);
    }
  }
});

test('a side has the color of where it looks, and one in between is in between', () => {
  assert.equal(tone(material, [0, 0, 1]), '#ffffff');
  assert.equal(tone(material, [1, 0, 0]), '#333333');
  assert.equal(tone(material, [Math.SQRT1_2, 0, Math.SQRT1_2]), '#999999');
});

test('order: the one in front after the one behind, whatever the list says', () => {
  const ids = (bodies: Body[]) => bodyOrder(bodies, camera).map(({ id }) => id);
  assert.deepEqual(ids([cube('perto', [0, 200, 0]), cube('longe', [0, 0, 0])]), ['longe', 'perto']);
  assert.deepEqual(ids([cube('direita', [100, 0, 0]), cube('esquerda', [0, 0, 0])]), ['esquerda', 'direita']);
});

test('two bodies that pass through each other fail the frame with both names', () => {
  assert.throws(() => bodyOrder([cube('caixa', [0, 0, 0]), cube('cabo', [40, 40, 0])], camera), /"caixa" atravessa "cabo"/);
});

test('the shadow stays inside its place and goes away from the light', () => {
  const area = [[0, 0], [300, 0], [300, 300], [0, 300]].map(([x, y]) => ({ x, y }));
  const [shadow] = shadowMarks(facing([0, 0, 0]), area, [cube('a', [150, 0, -150])], [0.5, -1, -0.9], '#000000');
  assert.ok(shadow.kind === 'area');
  const [xs, ys] = [shadow.points.map((p) => p.x), shadow.points.map((p) => p.y)];
  near(Math.min(...xs), 150);
  near(Math.max(...xs), 300);
  near(Math.max(...ys), 300);
  assert.deepEqual(shadowMarks(facing([0, 0, 0]), area, [cube('a', [900, 0, 0])], [0.5, -1, -0.9], '#000000'), []);
});

test('cut keeps the good side of a line', () => {
  const square = [[0, 0], [10, 0], [10, 10], [0, 10]].map(([x, y]) => ({ x, y }));
  assert.equal(Math.max(...cut(square, (p) => 4 - p.x).map((p) => p.x)), 4);
  near(ahead(camera, [0, 0, 0]), camera.distance);
});

test('cable: a stretch keeps the elbows inside it, and a strip has the same width after an elbow of 45°', () => {
  const way = [{ x: 0, y: 0 }, { x: 100, y: 0 }, { x: 200, y: 100 }];
  assert.equal(stretch(way, 0, 1000).length, 3);
  assert.equal(stretch(way, 0, 60).length, 2);
  assert.deepEqual(stretch(way, 50, 50), []);
  near(polylineLength(stretch(way, 20, 150)), 130);
  const [piece] = [strip(facing([0, 0, 0]), way, 20, 5, material)];
  assert.equal(piece.hulls.length, 2, 'one convex piece for each straight part');
  const last = piece.hulls[1].points;
  const across = last.map(([x, , z]) => (x - -z - 100) / Math.SQRT2);
  near(Math.max(...across) - Math.min(...across), 20);
  assert.deepEqual(strip(facing([0, 0, 0]), [], 20, 5, material), { hulls: [], paint: [] });
});

// The room, in every frame of every camera move it offers.
const CUES = { plug: 72, link: 109, signal: 143, done: 176, tag: 231 };
const FRAMES = 267;
const LABEL = { text: 'MESA 04', size: 54 };
const accent = atomx.colors.accent;
const bodiesAt = (frame: number, person = false) => roomBodies(atomx, { layout: layoutOf(person), frame, cues: CUES, label: LABEL, accent, tip: atomx.colors.accentHi });
const viewOf = (name: (typeof ROOM_VIEWS)[number], person: boolean) => (person ? beside(VIEWS[name]) : VIEWS[name]);
const cameras = [false, true].flatMap((person) => ROOM_VIEWS.map((name) => viewOf(name, person)));

test('room: no body goes through another in any frame', () => {
  for (const person of [false, true]) for (const name of ROOM_VIEWS) for (let frame = 0; frame < FRAMES; frame += 1) bodyOrder(bodiesAt(frame, person), viewOf(name, person));
});

test('room: cues on the same frame, or on the first one, still draw', () => {
  for (const at of [0, 5]) {
    const cues = { plug: at, link: at, signal: at, done: at, tag: at };
    for (const person of [false, true]) for (let frame = 0; frame < 30; frame += 1) bodyOrder(roomBodies(atomx, { layout: layoutOf(person), frame, cues, label: LABEL, accent, tip: accent }), viewOf('wide', person));
  }
});

test('room: the cable moves from the first frame, stops short of the port and is in it on its cue', () => {
  for (const person of [false, true]) {
    const right = (frame: number) => Math.min(...bodiesAt(frame, person).find(({ id }) => id === 'cabo')!.hulls.flatMap((h) => h.points.map((p) => p[0])));
    const top = (frame: number) => Math.max(...bodiesAt(frame, person).find(({ id }) => id === 'cabo')!.hulls.flatMap((h) => h.points.map((p) => p[2])));
    assert.ok(top(3) > top(0) + 20);
    const port = OUTLET_AT.x + OUTLET.w;
    assert.ok(right(60) > port + 5);
    near(right(CUES.plug), port, 1);
  }
});

test('room: the light gets to the port on the frame of its cue, not before', () => {
  const red = (frame: number) => bodiesAt(frame).find(({ id }) => id === 'tomada')!.paint.some((p) => p.kind === 'marks' && p.marks.some((m) => m.kind === 'area' && m.fill === accent));
  assert.equal(red(CUES.done - 1), false);
  assert.equal(red(CUES.done), true);
});

test('room: the outlet and the label are whole between the title and the caption, and the cable goes round the caption', () => {
  for (const from of ROOM_VIEWS) {
    for (const to of ROOM_VIEWS) {
      for (const person of [false, true]) {
        for (let frame = 0; frame < FRAMES; frame += 12) {
          const at = slowCamera(viewOf(from, person), viewOf(to, person), frame, FRAMES);
          const where = `${from} → ${to}, quadro ${frame}`;
          const corners = (o: { x: number; y: number }, w: number, h: number, out: number) => [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y]) => project(at, on(WALL, { x: o.x + x, y: o.y + y }, out)));
          for (const p of [...corners(OUTLET_AT, OUTLET.w, OUTLET.h, 0), ...corners(OUTLET_AT, OUTLET.w, OUTLET.h, OUTLET.d), ...corners(TAG_AT, TAG.w, TAG.h, TAG.d)]) {
            assert.ok(p.x >= 70 && p.x <= 880 && p.y >= 590 && p.y <= 1120, `${where}: (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
          }
          assert.ok(scaleAt(at, on(WALL, TAG_AT)) * LABEL.size * 0.8 >= 24, `${where}: etiqueta pequena`);
          // Alone the caption is in the band of the brand; with a person, on the wall between the label and the rack, left of the cable.
          const up = person ? TOGETHER.way[1] : ALONE.way[3];
          const cable = project(at, on(WALL, { x: up.x - 20, y: 320 }));
          assert.ok(cable.x > (person ? 600 : 780), `${where}: cabo na legenda (${cable.x.toFixed(0)})`);
          assert.ok(project(at, [RACK_AT.x + RACK_SIZE.w, 0, -RACK_AT.top]).y > (person ? 1200 : 1230), `${where}: rack na legenda`);
          if (person) assert.ok(project(at, on(WALL, { x: TAG_AT.x, y: TAG_AT.y + TAG.h })).y < 1090, `${where}: etiqueta na legenda`);
        }
      }
    }
  }
});

test('room: the person has the right side: off the rack and the cable, with nothing on them', () => {
  assert.equal(TOGETHER.spool, false);
  const feet: V3 = [PERSON.x, PERSON.y, PERSON.z];
  const person = join('pessoa', box(facing([PERSON.x - 60, PERSON.y - 12, PERSON.z + PERSON.height]), { x: 0, y: 0, w: 120, h: PERSON.height }, 24, material));
  for (const name of ROOM_VIEWS) {
    const at = viewOf(name, true);
    const p = project(at, feet);
    assert.ok(Math.abs(p.x - 820) <= 30 && Math.abs(p.y - 1805) <= 30, `${name}: pés em (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
    // 130 px is half of the widest trunk of who fits here.
    const rack = project(at, [RACK_AT.x + RACK_SIZE.w, RACK_SIZE.d, -RACK_AT.top]);
    const cable = project(at, on(WALL, { x: TOGETHER.way[0].x + 14, y: 0 }));
    assert.ok(Math.max(rack.x, cable.x) <= p.x - 130, `${name}: rack em ${rack.x.toFixed(0)}, cabo em ${cable.x.toFixed(0)}`);
    for (let frame = 0; frame < FRAMES; frame += 20) {
      for (const body of bodiesAt(frame, true)) assert.equal(bodyOrder([body, person], at)[1].id, 'pessoa', `${name}, quadro ${frame}: ${body.id} na frente`);
    }
  }
});

test('room: the hand of the person is up when the outlet turns on, and down before and after', () => {
  assert.deepEqual([0, CUES.signal, CUES.done, FRAMES].map((frame) => personReach(frame, CUES).amount), [0, 0, 1, 0]);
});

test('room: wall and floor meet, and cover the frame', () => {
  const [wall, floor] = roomPlaces('#494949', '#2B2B2B');
  assert.equal(Math.max(...wall.area.map((p) => p.y)), FLOOR);
  assert.equal(floor.plane.o[2], -FLOOR);
  for (const view of cameras) {
    for (const x of [-2600, 2600]) {
      const p = project(view, [x, 0, 0]);
      assert.ok(x < 0 ? p.x < 0 : p.x > 1080);
    }
  }
});

test('room: the hand of the person of the example, every client and what is on the wall stay off the caption, from the first camera to the last', () => {
  const example = captioned('network-room-person-demo', 'network-room');
  const camera = (frame: number) => slowCamera(beside(VIEWS.side), beside(VIEWS.outlet), frame, example.frames);
  const at = (frame: number) => ({ camera: camera(frame), person: { layer: 'p', ...PERSON, reach: personReach(frame, CUES) } });
  assertHandOffCaption(example, at);
  // The tips of the wide ones come to the wall beside the rack.
  assert.deepEqual(bodiesOffCaption(example, at), CLIENTS.filter((who) => who !== 'multimeter' && who !== 'anteater'));
  assertThingsOffCaption(example, camera, (frame) => thingsOfBodies(bodiesAt(frame, true)));
});
