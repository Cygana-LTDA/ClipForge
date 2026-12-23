// Round and leaning shapes (perspective/round.ts) and the reception of IRISAC (scene.reception-counter).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { irisac } from '../src/brand/irisac.ts';
import { bodyOrder, box, facing, join, on, type Body, type Material } from '../src/elements/scene/perspective/body.ts';
import { project, scaleAt, type Camera, type V3 } from '../src/elements/scene/perspective/camera.ts';
import { dome, leaned } from '../src/elements/scene/perspective/round.ts';
import { BELL, BELL_HEIGHT, COUNTER, SIGN } from '../src/elements/scene/objects/reception.ts';
import { arrivals, beside, isBalloon, layoutOf, PERSON, personReach, receptionBodies, VIEWS, type CounterCues, type Label } from '../src/elements/scene/reception-counter/logic.ts';
import { COUNTER_VIEWS } from '../src/elements/scene/reception-counter/manifest.ts';
import { CLIENTS } from '../src/elements/character/client/manifest.ts';
import { deskCamera as slowCamera } from '../src/elements/scene/support-desk/logic.ts';
import { assertHandOffCaption, assertThingsOffCaption, bodiesOffCaption, captioned, thingsOfBodies } from './helpers/person-caption.ts';

const near = (a: number, b: number, by = 1e-6) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);
const material: Material = { front: '#808080', up: '#ffffff', left: '#dddddd', right: '#333333', down: '#000000' };
const FRAMES = 276;
/** The cues of the example. */
const CUES: CounterCues = { channels: [81, 100, 123], gather: 176, ticket: 198, open: 225, reply: 237 };
const label = (width: number): Label => ({ text: 'x', size: 64, width, prop: '/x' });
const colors = { accent: irisac.colors.accent, light: irisac.colors.accentLight, gray: irisac.colors.lightGray };
const bodiesAt = (frame: number, person = false, cues = CUES, width = 400) =>
  receptionBodies(irisac, { frame, cues, layout: layoutOf(person), colors, labels: { channels: cues.channels.map(() => label(width)), signs: [label(200), label(200)], hello: label(width), answer: label(width) } });
const viewOf = (name: (typeof COUNTER_VIEWS)[number], person: boolean) => (person ? beside(VIEWS[name]) : VIEWS[name]);
const four = { ...CUES, channels: [20, 50, 80, 123] };

test('a plane that leans back looks up, and is still as large', () => {
  const plane = leaned(facing([0, 0, 0]), 30);
  near(plane.n[2], 0.5);
  near(Math.hypot(...plane.v), 1);
  near(plane.v[0] * plane.n[0] + plane.v[1] * plane.n[1] + plane.v[2] * plane.n[2], 0);
  assert.ok(on(plane, { x: 0, y: 100 })[1] > 0, 'its foot comes to the viewer');
});

test('a dome stands on its foot and does not leave its box', () => {
  const { hulls } = dome([10, 20, 30], 50, 40, { body: '#fff', shade: '#000', shine: '#fff' });
  for (const p of hulls[0].points) for (const { at, normal } of hulls[0].planes) assert.ok(normal.reduce((sum, n, i) => sum + n * (p[i] - at[i]), 0) <= 1e-6);
});

test('reception: no body goes through another in any frame, with the longest texts, alone and with a person', () => {
  for (const person of [false, true]) {
    for (const cues of [CUES, four]) {
      for (let frame = 0; frame < FRAMES; frame += 1) {
        const bodies = bodiesAt(frame, person, cues);
        for (const name of COUNTER_VIEWS) bodyOrder(bodies, viewOf(name, person));
      }
    }
  }
});

test('reception: the conversations come one at a time and are gone at the bell, the lowest first', () => {
  const ids = (frame: number) => bodiesAt(frame).map(({ id }) => id).filter((id) => id.startsWith('conversa'));
  assert.deepEqual(ids(0), ['conversa 1'], 'the first one is already coming');
  assert.deepEqual(ids(CUES.channels[1]), ['conversa 1', 'conversa 2']);
  assert.deepEqual(ids(CUES.gather), ['conversa 1', 'conversa 2']);
  assert.deepEqual(arrivals(CUES), [188, 182, 176]);
  assert.deepEqual(ids(188), []);
});

test('reception: a text is only there while its balloon is in its place', () => {
  const written = (frame: number) => bodiesAt(frame).filter(({ id }) => id === 'conversa 2').some(({ paint }) => paint.some((p) => p.kind === 'marks' && p.marks.some((m) => m.kind === 'text')));
  assert.deepEqual([CUES.channels[1] - 1, CUES.channels[1], CUES.gather + 5].map(written), [false, true, false]);
});

test('reception: the sign shows its other side after its word, and a balloon has no shadow on the wall', () => {
  const shown = (frame: number) => bodiesAt(frame).find(({ id }) => id === 'placa')!.paint.flatMap((p) => (p.kind === 'marks' ? p.marks : [])).filter((m) => m.kind === 'text').length;
  assert.equal(shown(CUES.open - 7), 1);
  assert.equal(shown(CUES.open + 12), 1);
  assert.deepEqual(bodiesAt(130).filter(isBalloon).map(({ id }) => id), ['conversa 1', 'conversa 2', 'conversa 3']);
});

const spread = (body: Body, camera: Camera) => {
  const points = body.hulls.flatMap((h) => h.points.map((p) => project(camera, p)));
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
};

test('reception: at rest the balloons are between the title and the caption, and the bell is under the caption', () => {
  for (const from of COUNTER_VIEWS) {
    for (const to of COUNTER_VIEWS) {
      for (const person of [false, true]) {
        const camera = (frame: number) => slowCamera(viewOf(from, person), viewOf(to, person), frame, FRAMES);
        for (const frame of [140, 155, 262, 275]) {
          for (const body of bodiesAt(frame, person, four)) {
            const where = `${from} → ${to}, ${person ? 'com' : 'sem'} personagem, quadro ${frame}, ${body.id}`;
            const at = spread(body, camera(frame));
            const text = `${where}: ${Object.values(at).map(Math.round)}`;
            if (isBalloon(body)) assert.ok(at.left >= 40 && at.right <= 900 && at.top >= 600 && at.bottom <= 1160, text);
            if (person && isBalloon(body)) assert.ok(at.right <= 470, text);
            if (body.id === 'placa') assert.ok(at.left >= 40 && at.top >= 480, text);
            if (body.id === 'campainha') assert.ok(at.top >= 1225, text);
          }
        }
      }
    }
  }
});

test('reception: the place of the person is the one of the identity, behind the lower part, with the hand on the bell', () => {
  const layout = layoutOf(true);
  assert.ok(COUNTER.low < COUNTER.high && PERSON.x + 160 < COUNTER.split + 10, 'the lower part is in front of the person');
  for (const name of COUNTER_VIEWS) {
    const at = viewOf(name, true);
    const feet: V3 = [PERSON.x, PERSON.y, PERSON.z];
    const p = project(at, feet);
    const height = PERSON.height * scaleAt(at, feet);
    assert.ok(Math.abs(p.x - 600) <= 40 && Math.abs(p.y - 1700) <= 40, `${name}: pés em (${p.x.toFixed(0)}, ${p.y.toFixed(0)})`);
    assert.ok(Math.abs(p.y - height - 600) <= 40, `${name}: cabeça em ${(p.y - height).toFixed(0)}`);
    const hand = project(at, personReach(CUES.gather, CUES, layout).at);
    assert.ok(Math.abs(hand.x - 350) <= 50 && Math.abs(hand.y - 1270) <= 50, `${name}: mão em (${hand.x.toFixed(0)}, ${hand.y.toFixed(0)})`);
    // The caption with a person: at the height of the waist, right of the bell.
    assert.ok(project(at, [layout.bell[0] + BELL.base, layout.bell[1], COUNTER.low + BELL_HEIGHT / 2]).x < 480, name);
    const person = join('pessoa', box(facing([PERSON.x - 60, PERSON.y - 12, PERSON.z + PERSON.height]), { x: 0, y: 0, w: 120, h: PERSON.height }, 24, material));
    for (let frame = 0; frame < FRAMES; frame += 9) {
      const order = bodyOrder([...bodiesAt(frame, true), person], at).map(({ id }) => id);
      assert.ok(order.indexOf('pessoa') < order.indexOf('balcão'), `${name}, quadro ${frame}`);
      assert.ok(order.indexOf('pessoa') > order.indexOf('relógio'), `${name}, quadro ${frame}`);
    }
  }
  assert.deepEqual([0, CUES.gather, FRAMES].map((frame) => personReach(frame, CUES, layout).amount), [0, 1, 0]);
});

test('reception: with every step on the first frames nothing goes through anything', () => {
  for (const at of [0, 4]) {
    const cues = { channels: [at, at, at], gather: at, ticket: at, open: at, reply: at };
    for (const person of [false, true]) for (let frame = 0; frame < 40; frame += 1) bodyOrder(bodiesAt(frame, person, cues), viewOf('side', person));
  }
});

test('reception: with a person no balloon crosses them', () => {
  for (const cues of [CUES, four]) {
    for (let frame = 0; frame < FRAMES; frame += 1) {
      for (const body of bodiesAt(frame, true, cues, 150).filter(isBalloon)) assert.ok(spread(body, viewOf('front', true)).right <= 480, `quadro ${frame}, ${body.id}`);
    }
  }
});

test('reception: the sign does not enter the wall while it turns', () => {
  for (let frame = CUES.open - 8; frame < CUES.open + 30; frame += 1) {
    const plate = bodiesAt(frame).find(({ id }) => id === 'placa')!;
    assert.ok(Math.min(...plate.hulls.flatMap((h) => h.points.map((p) => p[1]))) >= -0.5, `quadro ${frame}`);
  }
  assert.ok(SIGN.d > 0);
});

test('reception: beside the example\'s person the caption is off the hand and off the bell', () => {
  const example = captioned('reception-counter-person-demo', 'reception-counter');
  const layout = layoutOf(true);
  const cameraAt = (frame: number) => slowCamera(viewOf('side', true), viewOf('front', true), frame, FRAMES);
  const at = (frame: number) => ({ camera: cameraAt(frame), person: { layer: 'p', ...PERSON, reach: personReach(frame, CUES, layout) } });
  assertHandOffCaption(example, at);
  // The far edge of the lower top: what is below it is behind the counter.
  const free = bodiesOffCaption(example, at, (frame) => project(cameraAt(frame), [PERSON.x, COUNTER.y - COUNTER.b, COUNTER.low]).y);
  assert.deepEqual(free, CLIENTS);
  // The furniture is where the caption goes: the counter is below it on purpose.
  assertThingsOffCaption(example, cameraAt, (frame) => thingsOfBodies(bodiesAt(frame, true)).filter(({ id }) => id !== 'balcão'));
  const [x, y, z] = layout.bell;
  for (const pill of example.pills) {
    for (const frame of [pill.from, pill.until - 1]) {
      const { x: right } = project(cameraAt(frame), [x + BELL.base, y, z]);
      assert.ok(right <= pill.left, `quadro ${frame}: a campainha chega a x ${right.toFixed(0)} e «${pill.text}» começa em ${pill.left.toFixed(0)}`);
    }
  }
});
