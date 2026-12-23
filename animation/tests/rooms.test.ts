// Someone who walks in a closed room (perspective/walk.ts, perspective/room.ts) and the five rooms of the family
// (scene/rooms): every frame of the example of each one, in code and without a browser.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { atomx } from '../src/brand/atomx.ts';
import { irisac } from '../src/brand/irisac.ts';
import { lotus } from '../src/brand/lotus.ts';
import { pixel } from '../src/brand/pixel.ts';
import { shivaLabs } from '../src/brand/shiva-labs.ts';
import { TALLEST, TEAM } from '../src/elements/character/team/paint.ts';
import { stanceOf } from '../src/elements/character/team/pose.ts';
import { bodyOrder, box, facing, join, swung } from '../src/elements/scene/perspective/body.ts';
import { eye, project } from '../src/elements/scene/perspective/camera.ts';
import { bodyAt, feetAt, stagedAt, type Mark } from '../src/elements/scene/perspective/walk.ts';
import { labRoom } from '../src/elements/scene/rooms/lab.ts';
import { receptionRoomV2 as receptionRoom } from '../src/elements/scene/rooms/reception.ts';
import { serverRoomV2 as serverRoom } from '../src/elements/scene/rooms/servers.ts';
import { supportRoom } from '../src/elements/scene/rooms/support.ts';
import { teamRoom } from '../src/elements/scene/rooms/team.ts';
import { reachOf, shotAt, walkerOf, type RoomCues } from '../src/elements/scene/rooms/visit.ts';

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
      const { x, y } = bodyAt(walkerOf(visit, cues, frame).marks, frame);
      const from = eye(camera);
      const yaw = Math.atan2(from[0] - x, from[1] - y);
      const [c, s] = [Math.cos(yaw), Math.sin(yaw)];
      const figure = join('pessoa', box(swung(facing([x - 60 * c - 12 * s, y + 60 * s - 12 * c, floor + height]), (-yaw * 180) / Math.PI), { x: 0, y: 0, w: 120, h: height }, 24, none));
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

  test(`${name}: a foot that is down does not slide, and the body never leaves its feet behind`, () => {
    const { marks } = walkerOf(visit, cues, 0);
    let slides = 0;
    for (const frame of frames.slice(1)) {
      const [before, now] = [feetAt(marks, frame - 1, 1), feetAt(marks, frame, 1)];
      const body = bodyAt(marks, frame);
      now.forEach((foot, i) => {
        if (foot.step === 0 && before[i].step === 0 && Math.hypot(foot.at.x - before[i].at.x, foot.at.y - before[i].at.y) > 0.5) slides += 1;
        assert.ok(Math.hypot(foot.at.x - body.x, foot.at.y - body.y) < 230, `quadro ${frame}`);
      });
      assert.ok(now.some(({ step }) => step === 0), `quadro ${frame}: os dois pés no ar`);
    }
    assert.equal(slides, 0);
  });

  test(`${name}: every main character walks, turns all around and reaches the thing, on legs that never stretch`, () => {
    for (const [who, look] of Object.entries(TEAM)) {
      for (const frame of frames.filter((f) => f % 3 === 0)) {
        const { camera, person } = drawn(frame);
        if (!person) continue;
        const { x, y, ...staged } = stagedAt(walkerOf(visit, cues, frame), camera, frame, TALLEST);
        const { at: goal, amount } = reachOf(visit, cues, frame);
        const [feet, hand] = [project(camera, [x, y, visit.size.floor]), project(camera, goal)];
        const stance = stanceOf(look, { moods: [{ at: 0, mood: 'neutral' }], frame, fps: 30, mouth: 0, beat: 0, left: false, tool: false, staged, reach: { x: (hand.x - feet.x) / 2, y: (hand.y - feet.y) / 2, amount, near: 0 } });
        for (const value of [...stance.left.hand, ...stance.right.hand, stance.look, stance.tilt]) assert.ok(Number.isFinite(value), `${who} ${frame}`);
        const own = look.legs.right;
        const long = (Math.abs(own.hip[1] - own.foot[1] + 12) * 1.03 * (150 + look.taller)) / 150;
        for (const { hip, foot, up = 0, heel = 0 } of stance.steps!.legs) assert.ok(Math.hypot(hip[0] - foot[0], hip[1] - (foot[1] - 12 - up - heel), hip[2] - foot[2]) <= long + 6, `${who} ${frame}`);
      }
    }
  });
}

test('turning on the spot steps too; the eyes go first, then the head, then the body', () => {
  const marks: Mark[] = [{ arrives: -60, leaves: 40, x: 0, y: 0, faces: 0 }, { arrives: 56, leaves: 9999, x: 0, y: 0, faces: 90 }];
  assert.ok([42, 46, 50, 54, 58].some((frame) => feetAt(marks, frame, 1).some(({ step }) => step > 0)));
  assert.deepEqual([bodyAt(marks, 0).faces, bodyAt(marks, 80).faces], [0, 90]);
  const camera = rooms[0].drawn(0).camera;
  const seen = (frame: number) => stagedAt({ marks, attention: [{ at: -60, to: 'ahead' }, { at: 34, to: [2000, 0, 0] }], height: 900, floor: -620 }, camera, frame, TALLEST);
  const start = seen(20);
  const early = seen(37);
  assert.ok(Math.abs(early.gaze - start.gaze) > 1 && Math.abs(early.look - start.look) < 3);
  const later = seen(40);
  assert.ok(Math.abs(later.look - start.look) > 8 && Math.abs(later.turn - start.turn) < 8);
});
