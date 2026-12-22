// Main characters (character.team): the stance of each frame, the hand that reaches and the place on the desk of Pixel.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { pixel } from '../src/brand/pixel.ts';
import { beatAt, moodTimeline } from '../src/elements/character/client/timeline.ts';
import { trunkBone } from '../src/elements/character/team/figure.ts';
import { linesOf, MEMBERS, TEAM_MOODS, type TeamProps } from '../src/elements/character/team/manifest.ts';
import { handsOnFrame, scaleOf, TEAM } from '../src/elements/character/team/paint.ts';
import { stanceOf, type TeamMoment } from '../src/elements/character/team/pose.ts';
import { lens } from '../src/elements/character/team/space.ts';
import { project } from '../src/elements/scene/perspective/camera.ts';
import { standing } from '../src/elements/scene/perspective/person.ts';
import { BESIDE_PERSON, deskCamera, personReach } from '../src/elements/scene/support-desk/logic.ts';
import { packageRoot } from './helpers/fixtures.ts';
import { captioned } from './helpers/person-caption.ts';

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

  test(`${who}: the hand touches a point in reach and shows the way to a far one, on both sides`, () => {
    for (const left of [false, true]) {
      const side = left ? -1 : 1;
      const [x, y] = [side * (look.shoulders[0] + 70), look.shoulders[1] - 40];
      const close = stanceOf(look, moment(0, { left, reach: { x, y, amount: 1 } }));
      const arm = left ? close.left : close.right;
      const [px, py] = lens(trunkBone(look, close)(arm.hand));
      near([px, py], [x, y], 0.5);
      assert.equal(arm.shape, 'closed');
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

test('the main character of Pixel stands on its desk in the room the scene gives, with both hands off the caption', () => {
  const { words, pills, frames } = captioned('support-desk-team-demo', 'support-desk');
  const { scenes } = JSON.parse(readFileSync(join(packageRoot, 'examples', 'support-desk-team-demo.json'), 'utf8')) as { scenes: { layers: { element: { id: string }; props: Record<string, never> }[] }[] };
  const propsOf = <T>(id: string) => scenes[0].layers.find(({ element }) => element.id === id)!.props as unknown as T;
  const team = propsOf<TeamProps>('character.team');
  const desk = propsOf<Record<'plugAtWord' | 'filesAtWord' | 'testAtWord' | 'doneAtWord', number>>('scene.support-desk');
  const word = (index: number) => words.find((candidate) => candidate.index === index)!;
  const start = (index: number) => word(index).startFrame;
  const cues = { plug: start(desk.plugAtWord), files: start(desk.filesAtWord), test: start(desk.testAtWord), done: start(desk.doneAtWord) };
  const lines = linesOf(team);
  const moods = moodTimeline([{ at: 0, mood: team.mood ?? 'neutral' }, ...team.moods!.map(({ atWord, mood }) => ({ at: start(atWord), mood }))], lines.map(({ from, to }) => ({ start: start(from), end: word(to).endFrame })));
  const { views, person } = BESIDE_PERSON[3];
  for (let frame = 0; frame < frames; frame += 1) {
    const camera = deskCamera(views.left, views.right, frame, frames);
    const { feet, scale } = standing(camera, { layer: 'p', ...person });
    const size = scaleOf(team.who, person.height * scale, person.room * scale);
    assert.ok(TEAM[team.who].tall * size <= person.room * scale + 1e-6);
    const reach = personReach(pixel, frame, cues);
    const goal = project(camera, reach.at);
    const at = { x: (goal.x - feet.x) / size, y: (goal.y - feet.y) / size, amount: reach.amount };
    const hands = handsOnFrame(team.who, { moods, frame, fps: 30, mouth: 0, beat: beatAt(words, lines, frame), left: false, tool: false, reach: at }, { ...feet, scale: size, light: -1 });
    for (const pill of pills.filter(({ from, until }) => frame >= from && frame < until)) for (const hand of hands) {
      const off = Math.hypot(Math.max(pill.left - hand.x, 0, hand.x - pill.right), Math.max(pill.top - hand.y, 0, hand.y - pill.bottom));
      assert.ok(off >= 36, `quadro ${frame}: a mão fica a ${off.toFixed(0)} px de «${pill.text}»`);
    }
  }
});
