// Main characters (character.team): the stance of each frame, the hand that reaches and the place on the desk of Pixel.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { atomx } from '../src/brand/atomx.ts';
import { lotus } from '../src/brand/lotus.ts';
import { pixel } from '../src/brand/pixel.ts';
import { shivaLabs } from '../src/brand/shiva-labs.ts';
import { trunkBone } from '../src/elements/character/team/figure.ts';
import { MEMBERS, TEAM_MOODS } from '../src/elements/character/team/manifest.ts';
import { TEAM } from '../src/elements/character/team/paint.ts';
import { bySentence, stanceOf, type TeamMoment } from '../src/elements/character/team/pose.ts';
import { lens } from '../src/elements/character/team/space.ts';
import { project } from '../src/elements/scene/perspective/camera.ts';
import { beside as besideTable, LAYOUTS, meetingBodies, PERSON as TABLE_PERSON, personReach as tableReach, VIEWS as TABLE } from '../src/elements/scene/meeting-table/logic.ts';
import { beside as besideRack, layoutOf as rackLayout, roomBodies, PERSON as ROOM_PERSON, personReach as roomReach, VIEWS as ROOM } from '../src/elements/scene/network-room/logic.ts';
import { COUNTER } from '../src/elements/scene/objects/reception.ts';
import { layoutOf, PERSON as COUNTER_PERSON, personReach as counterReach, beside as besideCounter, VIEWS as COUNTER_VIEWS } from '../src/elements/scene/reception-counter/logic.ts';
import { benchCamera, benchSolids, PERSON as BENCH_PERSON, personReach as benchReach, VIEWS_WITH_PERSON as BENCH } from '../src/elements/scene/repair-bench/logic.ts';
import { BESIDE_PERSON, deskCamera, deskSolids, personReach } from '../src/elements/scene/support-desk/logic.ts';
import { packageRoot } from './helpers/fixtures.ts';
import { assertTeamOffCaption, assertThingsOffCaption, captioned, thingsOfBodies, thingsOfSolids } from './helpers/person-caption.ts';

const moment = (frame: number, extra: Partial<TeamMoment> = {}): TeamMoment => ({ moods: [{ at: 0, mood: 'doubt' }, { at: 30, mood: 'smile' }], frame, fps: 30, mouth: 0, beat: 0, left: false, tool: false, ...extra });
const near = (a: readonly number[], b: readonly number[], by = 1e-9) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) <= by, `[${a}] != [${b}]`));

for (const who of MEMBERS) {
  const look = TEAM[who];

  test(`${who}: frame 0 is a settled pose, a change ends in the new one, and the same frame is the same stance`, () => {
    const first = stanceOf(look, moment(0));
    assert.equal(first.expression.face, 'doubt');
    near(first.left.hand, look.poses.doubt.near.hand);
    const last = stanceOf(look, moment(90));
    assert.equal(last.expression.face, 'smile');
    near(last.left.hand, look.poses.smile.near.hand);
    near(last.right.elbow, look.poses.smile.far.elbow);
    assert.deepEqual(stanceOf(look, moment(37)), stanceOf(look, moment(37)));
  });

  test(`${who}: a hand never jumps to its place, in any change of state`, () => {
    const states = [...TEAM_MOODS, 'talking' as const];
    for (const from of states) for (const to of states) {
      const moods = [{ at: 0, mood: from }, { at: 30, mood: to }];
      const hands = Array.from({ length: 34 }, (_, i) => stanceOf(look, moment(29 + i, { moods })));
      for (const side of ['left', 'right'] as const) {
        const gap = (a: number, b: number) => Math.hypot(...hands[a][side].hand.map((v, i) => v - hands[b][side].hand[i]));
        const whole = gap(0, 33);
        // Even the shortest way takes more than two frames.
        for (let i = 1; i < hands.length; i += 1) assert.ok(gap(i - 1, i) <= 12 + whole * 0.5, `${from} → ${to}, quadro ${29 + i}: ${gap(i - 1, i).toFixed(0)} de ${whole.toFixed(0)}`);
      }
    }
  });

  test(`${who}: facing left is the same pose on the other side`, () => {
    const [right, left] = [stanceOf(look, moment(12)), stanceOf(look, moment(12, { left: true }))];
    near([left.turn, left.look, left.shift, left.expression.gaze], [-right.turn, -right.look, -right.shift, -right.expression.gaze]);
    near(left.right.hand, [-right.left.hand[0], right.left.hand[1], right.left.hand[2]]);
  });

  test(`${who}: every sentence changes the hands, without a jump, and a change with no time to end is left out`, () => {
    const takes = Math.ceil(look.motion.seconds * 30);
    const starts = [1, 2, 3, 4].map((n) => 10 + n * (takes + 20));
    const moods = bySentence(look, [{ at: 0, mood: 'neutral' }, { at: 10, mood: 'talking' }, { at: 400, mood: 'smile' }], [...starts, starts[3] + 2, 398], 30);
    assert.deepEqual(moods.map(({ at }) => at), [0, 10, ...starts, 400]);
    const hands = moods.slice(1, 6).map(({ at }) => stanceOf(look, moment(at + takes, { moods })).left.hand);
    for (let i = 1; i < 5; i += 1) assert.ok(Math.hypot(...hands[i].map((v, j) => v - hands[i - 1][j])) > 30, `frase ${i}: a mão fica onde estava`);
    // Slow changes only: the longest way, over the whole change, is what one frame may take.
    const all = Array.from({ length: 460 }, (_, frame) => stanceOf(look, moment(frame, { moods })));
    for (const side of ['left', 'right'] as const) for (let f = 1; f < all.length; f += 1) {
      const step = Math.hypot(...all[f][side].hand.map((v, j) => v - all[f - 1][side].hand[j]));
      assert.ok(step <= 70, `quadro ${f}: a mão anda ${step.toFixed(0)}`);
    }
  });

  test(`${who}: the index touches a point in reach and shows the way to a far one, on both sides`, () => {
    for (const left of [false, true]) {
      const side = left ? -1 : 1;
      const [x, y] = [side * (look.shoulders[0] + 70), look.shoulders[1] - 40];
      const close = stanceOf(look, moment(0, { left, reach: { x, y, amount: 1 } }));
      const arm = left ? close.left : close.right;
      assert.equal(arm.shape, 'point');
      const tip = lens(trunkBone(look, close)(arm.hand));
      const angle = (arm.angle! * Math.PI) / 180;
      near([tip[0] + Math.cos(angle) * 34, tip[1] + Math.sin(angle) * 34], [x, y], 5);
      const still = stanceOf(look, moment(0, { left }));
      assert.deepEqual(left ? close.right : close.left, left ? still.right : still.left, 'a outra mão não se mexe');
      const far = stanceOf(look, moment(0, { left, reach: { x: side * 900, y, amount: 1 } }));
      assert.equal((left ? far.left : far.right).shape, 'point');
    }
  });

  test(`${who}: the eyes are open most of the time and the mouth opens only in its own speech`, () => {
    const shut = Array.from({ length: 300 }, (_, frame) => stanceOf(look, moment(frame, { moods: [{ at: 0, mood: 'neutral' }] })).expression.shut).filter(Boolean).length;
    assert.ok(shut >= 6 && shut <= 20, `${shut} quadros de olho fechado em 10 s`);
    assert.equal(stanceOf(look, moment(5, { mouth: 0.9 })).expression.mouth, 0);
  });
}

/** The cues of a scene, from the words of the example. */
function example(scene: string, name: string) {
  const read = captioned(`${name}-team-demo`, name);
  const { scenes } = JSON.parse(readFileSync(join(packageRoot, 'examples', `${name}-team-demo.json`), 'utf8')) as { scenes: { layers: { element: { id: string }; props: Record<string, number> }[] }[] };
  const props = scenes[0].layers.find(({ element }) => element.id === scene)!.props;
  return { ...read, cue: (prop: string) => read.words.find(({ index }) => index === props[prop])!.startFrame };
}

test('Pixel: the caption is off the hand, the body and the desk', () => {
  const desk = example('scene.support-desk', 'support-desk');
  const cues = { plug: desk.cue('plugAtWord'), files: desk.cue('filesAtWord'), test: desk.cue('testAtWord'), done: desk.cue('doneAtWord') };
  const { views, person } = BESIDE_PERSON[3];
  assertTeamOffCaption(desk, (frame) => ({ camera: deskCamera(views.left, views.right, frame, desk.frames), person: { layer: 'p', ...person, reach: personReach(pixel, frame, cues) } }));
  assertThingsOffCaption(desk, (frame) => deskCamera(views.left, views.right, frame, desk.frames), (frame) => thingsOfSolids(deskSolids(pixel, frame, cues, { text: 'BACKUP', size: 46 }, pixel.colors.accent, true)));
});

test('Shiva Labs: the caption is off the hand, the body and the bench', () => {
  const bench = example('scene.repair-bench', 'repair-bench');
  const cues = { name: bench.cue('nameAtWord'), seat: bench.cue('seatAtWord'), screw: bench.cue('screwAtWord'), plug: bench.cue('plugAtWord'), spin: bench.cue('spinAtWord') };
  assertTeamOffCaption(bench, (frame) => ({ camera: benchCamera(BENCH.low, BENCH.top, frame, bench.frames), person: { layer: 'p', ...BENCH_PERSON, reach: benchReach(frame, cues) } }));
  const camera = (frame: number) => benchCamera(BENCH.low, BENCH.top, frame, bench.frames);
  // While the label flies to its place it passes by the caption.
  assertThingsOffCaption(bench, camera, (frame) => thingsOfSolids(benchSolids(shivaLabs, camera(frame), frame, cues, { text: 'COOLER', size: 66 }, shivaLabs.colors.accent, true).filter(({ id, z }) => id !== 'etiqueta' || z! <= 0)));
});

test('AtomX: the caption is off the hand, the body and what is on the wall', () => {
  const room = example('scene.network-room', 'network-room');
  const cues = { plug: room.cue('plugAtWord'), link: room.cue('linkAtWord'), signal: room.cue('signalAtWord'), done: room.cue('doneAtWord'), tag: room.cue('tagAtWord') };
  assertTeamOffCaption(room, (frame) => ({ camera: deskCamera(besideRack(ROOM.side), besideRack(ROOM.outlet), frame, room.frames), person: { layer: 'p', ...ROOM_PERSON, reach: roomReach(frame, cues) } }));
  assertThingsOffCaption(room, (frame) => deskCamera(besideRack(ROOM.side), besideRack(ROOM.outlet), frame, room.frames), (frame) => thingsOfBodies(roomBodies(atomx, { layout: rackLayout(true), frame, cues, label: { text: 'MESA 04', size: 54 }, accent: atomx.colors.accent, tip: atomx.colors.accentHi })));
});

test('IRISAC: the caption is off the hand and off what the counter leaves in sight', () => {
  const desk = example('scene.reception-counter', 'reception-counter');
  const gather = desk.cue('gatherAtWord');
  const layout = layoutOf(true);
  const camera = (frame: number) => deskCamera(besideCounter(COUNTER_VIEWS.side), besideCounter(COUNTER_VIEWS.front), frame, desk.frames);
  assertTeamOffCaption(
    desk,
    (frame) => ({ camera: camera(frame), person: { layer: 'p', ...COUNTER_PERSON, reach: counterReach(frame, { channels: [], gather, ticket: 0, open: 0, reply: 0 }, layout) } }),
    // The far edge of the lower top: what is below it is behind the counter.
    (frame) => project(camera(frame), [COUNTER_PERSON.x, COUNTER.y - COUNTER.b, COUNTER.low]).y,
  );
});

test('Lotus Squad: the caption is off the hand, the body and the table', () => {
  const table = example('scene.meeting-table', 'meeting-table');
  const cues = { open: [], gather: table.cue('gatherAtWord'), case: table.cue('caseAtWord'), owner: table.cue('ownerAtWord'), start: table.cue('startAtWord'), end: table.cue('endAtWord') };
  assertTeamOffCaption(table, (frame) => ({ camera: besideTable(deskCamera(TABLE.left, TABLE.right, frame, table.frames)), person: { layer: 'p', ...TABLE_PERSON, reach: tableReach(frame, cues) } }));
  const camera = (frame: number) => besideTable(deskCamera(TABLE.left, TABLE.right, frame, table.frames));
  const open = [0, 1, 2, 4].map((index) => table.words.find((word) => word.index === index)!.startFrame);
  assertThingsOffCaption(table, camera, (frame) => thingsOfBodies(meetingBodies(lotus, camera(frame), { frame, cues: { ...cues, open }, label: { text: 'caso aberto', done: 'caso resolvido', size: 47 }, accent: lotus.colors.accent, layout: LAYOUTS.person })));
});
