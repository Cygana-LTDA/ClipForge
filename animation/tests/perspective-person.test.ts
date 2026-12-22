// A character in a scene in perspective: its place on the frame, its shadow and what covers it.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { project, scaleAt, type Camera } from '../src/elements/scene/perspective/camera.ts';
import { footprint, standing, type Person } from '../src/elements/scene/perspective/person.ts';
import { drawingOrder, SHADOW, slab, type Solid, type Tones } from '../src/elements/scene/perspective/solid.ts';

const camera: Camera = { target: { x: 0, y: 0 }, screen: { x: 540, y: 960 }, distance: 1700, focal: 1700, pitch: 50, yaw: 12 };
const tones: Tones = { top: '#ffffff', light: '#dddddd', mid: '#888888', dark: '#222222' };
const box = (id: string, x: number, y: number): Solid => ({ id, x, y, parts: [slab({ w: 100, d: 100, h: 60 }, tones)] });
const person: Person = { layer: 'p', x: 0, y: 200, height: 700 };
const near = (a: number, b: number, by = 0.5) => assert.ok(Math.abs(a - b) <= by, `${a} != ${b}`);

test('the feet stay on their point of the table while the camera turns, at the size of that point', () => {
  for (const yaw of [-15, 0, 15]) {
    const seen = { ...camera, yaw };
    const { feet, scale } = standing(seen, person);
    assert.deepEqual(feet, project(seen, [0, 200, 0]));
    near(scale, scaleAt(seen, [0, 200, 0]), 1e-9);
  }
});

test('the shadow follows the light of the scene: its tip is where the shadow of an object that high ends', () => {
  const { feet, scale, shadow } = standing(camera, person);
  const h = 60;
  const tip = { x: feet.x + shadow.up.x * h * scale, y: feet.y + shadow.up.y * h * scale };
  const real = project(camera, [SHADOW.x * h, 200 + SHADOW.y * h, 0]);
  near(tip.x, real.x, 1);
  near(tip.y, real.y, 1);
});

test('what is farther than the feet goes behind the person and what is nearer goes in front', () => {
  const order = drawingOrder([box('front', -50, 290), footprint(camera, person), box('back', -50, 20)], camera).map(({ solid }) => solid.id);
  assert.deepEqual(order, ['back', 'personagem p', 'front']);
});

test('an object where the figure stands fails the frame, and so does a person under the table', () => {
  assert.throws(() => drawingOrder([box('caneca', -50, 150), footprint(camera, person)], camera), /atravessa/);
  assert.throws(() => footprint(camera, { ...person, z: -100 }), /sobre o tampo/);
});
