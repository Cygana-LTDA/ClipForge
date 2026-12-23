// Someone who goes through a closed room (perspective/walk.ts, perspective/room.ts) and the five rooms of the family
// (scene/rooms): every frame of the example of each one, in code and without a browser.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { atomx } from '../src/brand/atomx.ts';
import { irisac } from '../src/brand/irisac.ts';
import { lotus } from '../src/brand/lotus.ts';
import { pixel } from '../src/brand/pixel.ts';
import { shivaLabs } from '../src/brand/shiva-labs.ts';
import { bodyOrder, box, facing, join, swung } from '../src/elements/scene/perspective/body.ts';
import { eye, project } from '../src/elements/scene/perspective/camera.ts';
import { bodyAt } from '../src/elements/scene/perspective/walk.ts';
import { RACK } from '../src/elements/scene/objects/devices.ts';
import { labRoom } from '../src/elements/scene/rooms/lab.ts';
import { receptionRoomV2 as receptionRoom } from '../src/elements/scene/rooms/reception.ts';
import { serverRoomV2 as serverRoom, serverRoomV3 } from '../src/elements/scene/rooms/servers.ts';
import { supportRoom } from '../src/elements/scene/rooms/support.ts';
import { teamRoom } from '../src/elements/scene/rooms/team.ts';
import { reachOf, shotAt, wayOf, widthAt, type RoomCues } from '../src/elements/scene/rooms/visit.ts';

const read = (file: string) => JSON.parse(readFileSync(new URL(`../examples/${file}`, import.meta.url), 'utf8'));

const rooms = ([['team', teamRoom, lotus], ['support', supportRoom, pixel], ['server', serverRoom, atomx], ['lab', labRoom, shivaLabs], ['reception', receptionRoom, irisac]] as const).map(([name, room, brand]) => {
  const words: { startSeconds: number }[] = read(`transcripts/${name}-room.json`).transcript.words;
  const scene = read(`${name}-room-demo.json`).scenes[0];
  const props = scene.layers.find((layer: any) => layer.element.id === `scene.${name}-room`).props;
  const at = (word: number) => Math.round(words[word].startSeconds * 30);
  const cues: RoomCues = { shots: props.shots.map((s: any) => ({ at: at(s.atWord), shot: s.shot })), arrive: at(props.arriveAtWord), show: at(props.showAtWord), start: at(props.startAtWord), end: at(props.endAtWord) };
  const total: number = scene.timing.durationFrames;
  const { visit } = room;
  const drawn = (frame: number) => {
    const shot = shotAt(visit, cues, frame, total);
    return { ...shot, ...room.at(brand, shot.camera, { shot: shot.shot, frame, cues, label: { text: 'caso', done: 'fim', size: 50 }, ground: '#0A0A0A', accent: '#BE1622' }) };
  };
  return { name, visit, cues, total, frames: Array.from({ length: total }, (_, i) => i), drawn };
});

for (const { name, visit, cues, frames, drawn } of rooms) {
  test(`${name}: no piece of the room goes through another or through the person, on any frame`, () => {
    const none = { front: '#000000', up: '#000000', left: '#000000', right: '#000000', down: '#000000' };
    const { height, size: { floor } } = visit;
    for (const frame of frames) {
      const { camera, person, bodies } = drawn(frame);
      const { x, y } = bodyAt(wayOf(visit, cues), frame);
      const w = widthAt(visit, { x, y });
      const from = eye(camera);
      const yaw = Math.atan2(from[0] - x, from[1] - y);
      const [c, s] = [Math.cos(yaw), Math.sin(yaw)];
      const figure = join('pessoa', box(swung(facing([x - (w / 2) * c - 12 * s, y + (w / 2) * s - 12 * c, floor + height]), (-yaw * 180) / Math.PI), { x: 0, y: 0, w, h: height }, 24, none));
      bodyOrder(person ? [...bodies, figure] : bodies, camera);
    }
  });

  test(`${name}: a wall with its back to the camera is out, and the shots show all four`, () => {
    const planes = (frame: number) => drawn(frame).places.map(({ plane: { n } }) => n.map(Math.round).join());
    const shown = new Set(cues.shots.flatMap(({ at: first }) => planes(first)));
    for (const wall of ['0,1,0', '1,0,0', '-1,0,0', '0,-1,0']) assert.ok(shown.has(wall), wall);
    // A camera inside the room has the front of every wall; past one of them, that wall is out.
    const { left, right, back, front } = visit.size;
    for (const { at: first } of cues.shots) {
      const [x, y] = eye(drawn(first).camera);
      const out = { '0,1,0': y < back, '1,0,0': x < left, '-1,0,0': x > right, '0,-1,0': y > front };
      for (const [wall, past] of Object.entries(out)) assert.equal(planes(first).includes(wall), !past, `quadro ${first}: ${wall}`);
    }
  });

  test(`${name}: it comes in on frame 0, gets to its place on the word without a jump, and the hand goes to the thing and back`, () => {
    const way = wayOf(visit, cues);
    const step = (frame: number) => Math.hypot(bodyAt(way, frame).x - bodyAt(way, frame - 1).x, bodyAt(way, frame).y - bodyAt(way, frame - 1).y);
    assert.ok(step(1) > 1, 'parado no quadro 0');
    for (const frame of frames.slice(1)) assert.ok(step(frame) < 40, `quadro ${frame}: ${step(frame).toFixed(0)} px`);
    for (const frame of [cues.arrive, frames.length - 1]) assert.ok(Math.hypot(bodyAt(way, frame).x - visit.stands.x, bodyAt(way, frame).y - visit.stands.y) < 1e-6);
    assert.deepEqual([cues.arrive, cues.show, cues.show + 34].map((frame) => reachOf(visit, cues, frame).amount), [0, 1, 0]);
  });
}

test('server room v3: in the detail the ports of the racks begin below the title and the switch ends above the caption', () => {
  // The title of the example ends at 474 and its caption begins at 1500.
  const { shots, subject, size } = serverRoomV3.visit;
  for (const camera of shots.detail) {
    const [, face, chest] = subject;
    const corners = [250 - RACK.w / 2, 250 + RACK.w / 2].map((x) => ({ first: project(camera, [x, face, size.floor + RACK.h - RACK.first]).y, name: project(camera, [x, face, chest - RACK.unit]).y }));
    for (const { first, name } of corners) assert.ok(first > 490 && name < 1480, `${first.toFixed(0)} ${name.toFixed(0)}`);
  }
  assert.deepEqual({ ...shots, detail: 0 }, { ...serverRoom.visit.shots, detail: 0 });
});
