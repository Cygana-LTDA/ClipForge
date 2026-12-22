/** The stance of a main character at a frame (pure): the state it is in, the way from the one before, speech, gaze and hand. */
import { clamp, lerp } from '../client/cast/canvas.ts';
import type { Pt } from '../../diagram/path.ts';
import { trunkBone, type Stance } from './figure.ts';
import type { ArmPose, Face, MemberLook, Pose, TeamMood } from './look.ts';
import { lens, RAD, type V3 } from './space.ts';

/** Turn of the body to the side it faces, degrees; the head goes a third further. */
const TURN = { body: 22, head: 1.35 } as const;
/** Opening of the eyes to the side it faces, units. */
const GAZE = 2.2;

/** A state from a frame on. While it talks, `turn` is the sentence, which picks the arms (`speech` of its look). */
export interface MoodTurn {
  at: number;
  mood: TeamMood;
  turn?: number;
}

export interface TeamMoment {
  moods: readonly MoodTurn[];
  /** Frame of the layer. */
  frame: number;
  fps: number;
  mouth: number;
  beat: number;
  /** It faces the left of the frame. */
  left: boolean;
  /** Each hand with the tool of its trade. */
  tool: boolean;
  /** Where the hand on the side it faces goes, in units of the drawing (0, 0 between the feet), and how much of the way it has gone. */
  reach?: Pt & { amount: number };
}

/** The numbers of a state: the ones that go from one to another. */
interface Numbers {
  head: number[];
  near: number[];
  far: number[];
}
const numbersOf = ({ shift = 0, tilt = 0, nod = 0, turn = 0, lean = 0, near, far }: Pose): Numbers => ({ head: [shift, tilt, nod, turn, lean], near: [...near.elbow, ...near.hand, near.angle ?? 0], far: [...far.elbow, ...far.hand, far.angle ?? 0] });
const poseOf = (look: MemberLook, { mood, turn }: MoodTurn, tool: boolean): Pose => ({ ...look.poses[mood], ...(turn === undefined ? {} : look.speech[turn % look.speech.length]), ...(tool ? look.carries : {}) });

/**
 * The speech cut where a sentence begins, so the hands change with it. A change with no time to end before the next one is
 * left out: the hand would jump.
 */
export function bySentence(look: MemberLook, moods: readonly MoodTurn[], sentences: readonly number[], fps: number): MoodTurn[] {
  const takes = look.motion.seconds * fps;
  let turn = 0;
  return moods.flatMap((state, i) => {
    if (state.mood !== 'talking') return [state];
    const until = moods[i + 1]?.at ?? Number.POSITIVE_INFINITY;
    const out: MoodTurn[] = [{ ...state, turn: turn++ }];
    for (const at of [...sentences].sort((a, b) => a - b)) if (at >= out[out.length - 1].at + takes && at + takes <= until) out.push({ ...state, at, turn: turn++ });
    return out;
  });
}

const middle = ([a, b]: readonly [number, number]) => (a + b) / 2;
function armBetween(a: readonly number[], b: readonly number[], way: readonly [number, number], bulge: number): number[] {
  const m = middle(way);
  const angle = ((((b[6] - a[6]) % 360) + 540) % 360) - 180;
  // A hand that has nowhere to go takes no curve.
  const far = Math.hypot(b[3] - a[3], b[4] - a[4], b[5] - a[5]);
  return [lerp(a[0], b[0], m), lerp(a[1], b[1], m), lerp(a[2], b[2], m), lerp(a[3], b[3], way[0]) + bulge * Math.min(1, far / 40), lerp(a[4], b[4], way[1]), lerp(a[5], b[5], m), a[6] + angle * m];
}

const sway = (t: number, phase: number) => Math.sin(t * 0.9 + phase) * 0.6 + Math.sin(t * 1.7 + phase * 2) * 0.4;
/** Seconds from one blink to the next, and how long the eyelids stay down. */
const BLINK = { every: 2.9, lasts: 0.1 } as const;

const length = ([x, y, z]: V3) => Math.hypot(x, y, z);
const minus = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];

/** The two bones of an arm to a hand, elbow down and out. */
export function elbowOf(shoulder: V3, hand: V3, upper: number, lower: number, side: 1 | -1): V3 {
  const to = minus(hand, shoulder);
  const d = clamp(length(to), Math.abs(upper - lower) + 0.5, upper + lower - 0.5);
  const u = to.map((v) => v / (length(to) || 1)) as unknown as V3;
  const pole: V3 = [side * 0.8, 1, -0.2];
  const along = pole[0] * u[0] + pole[1] * u[1] + pole[2] * u[2];
  const out = minus(pole, [u[0] * along, u[1] * along, u[2] * along]);
  const a = (upper * upper + d * d - lower * lower) / (2 * d);
  const h = Math.sqrt(Math.max(0, upper * upper - a * a)) / (length(out) || 1);
  return [shoulder[0] + u[0] * a + out[0] * h, shoulder[1] + u[1] * a + out[1] * h, shoulder[2] + u[2] * a + out[2] * h];
}

/** How far a cartoon arm stretches past its bones. */
const STRETCH = 1.12;
/** Depth of a hand that reaches, ahead of the trunk: the arm crosses nothing. */
const AHEAD = 46;

/** From the hand to the tip of its index, units. */
const FINGER = 34;

/** The arm that takes the tip of the index to a point of the drawing. A point too far is shown, not touched. */
function reaching(look: MemberLook, side: 1 | -1, target: Pt, stance: Pick<Stance, 'turn' | 'lean' | 'breath'>): ArmPose {
  const bone = trunkBone(look, stance);
  const [sx, sy] = look.shoulders;
  const shoulder: V3 = [side * sx, sy, 0];
  const { elbow, hand } = look.poses.talking.near;
  const own: V3 = [-sx, sy, 0];
  const [upper, lower] = [length(minus(elbow, own)) * STRETCH, length(minus(hand, elbow)) * STRETCH];
  // The point of the trunk that the lens puts on the target: a few steps are enough, the lens is almost flat here.
  let p: V3 = [shoulder[0], shoulder[1], AHEAD];
  for (let i = 0; i < 8; i++) {
    const [x, y, k] = lens(bone(p));
    p = [p[0] + (target.x - x) / k / Math.max(0.5, Math.cos(stance.turn * RAD)), p[1] + (target.y - y) / k, AHEAD];
  }
  const way = minus(p, shoulder);
  const cut = Math.min(upper + lower - 1, Math.max(0, length(way) - FINGER)) / (length(way) || 1);
  const end: V3 = [shoulder[0] + way[0] * cut, shoulder[1] + way[1] * cut, shoulder[2] + way[2] * cut];
  const [[x0, y0], [x1, y1]] = [lens(bone(shoulder)), lens(bone(end))];
  return { elbow: elbowOf(shoulder, end, upper, lower, side), hand: end, shape: 'point', angle: Math.atan2(y1 - y0, x1 - x0) / RAD };
}

export function stanceOf(look: MemberLook, { moods, frame, fps, mouth, beat, left, tool, reach }: TeamMoment): Stance {
  const t = Math.max(0, frame / fps);
  // The same tolerance both ways: a state that begins on this frame has begun.
  let i = moods.length - 1;
  while (i > 0 && frame + 1e-3 < moods[i].at) i--;
  const { mood, at } = moods[i];
  const previous = moods[Math.max(0, i - 1)];
  const before = previous.mood;
  // The first state has always been there: frame 0 already reads.
  const k = i === 0 ? 1 : clamp((frame - at) / fps / look.motion.seconds);
  const way = look.motion.way(k);
  const [from, to] = [poseOf(look, previous, tool), poseOf(look, moods[i], tool)];
  const [a, b] = [numbersOf(from), numbersOf(to)];
  const bulge = Math.sin(Math.PI * k) * (look.motion.arc ?? 0);
  const [shift, tilt, nod, turn, lean] = a.head.map((v, j) => lerp(v, b.head[j], middle(way)));
  const arms = { near: armBetween(a.near, b.near, way, -bulge), far: armBetween(a.far, b.far, way, bulge) };
  const shown = middle(way) >= 0.35;
  const kept = shown ? to : from;
  const now = shown ? mood : before;
  const face: Face = now === 'listening' ? 'neutral' : now;

  const phase = look.motion.phase;
  const breath = Math.sin(t * 2.4) * 1.1;
  const speaks = mood === 'talking' ? beat : 0;
  // It says yes with the head, now and then, while somebody else talks.
  const yes = mood === 'listening' ? Math.max(0, Math.sin(((t - at / fps) * 2 * Math.PI) / 2.2 - 1.2)) ** 6 * 0.07 : 0;
  const amount = reach?.amount ?? 0;
  const facing = left ? -1 : 1;
  const held = { turn: TURN.body * facing, lean: lean * facing, breath };

  const pose = (n: readonly number[], kind: ArmPose, lift: number): ArmPose => ({ ...kind, elbow: [n[0], n[1] - lift * 0.4, n[2]], hand: [n[3], n[4] - lift, n[5]], angle: n[6] });
  // A hand at rest by the body hardly marks the words: the lift grows with how far ahead of the trunk it is.
  let near = pose(arms.near, kept.near, speaks * 9 * clamp(arms.near[5] / 80));
  let far = pose(arms.far, kept.far, speaks * 4);
  let up = 0;
  if (reach && amount > 0) {
    // Everything was thought facing right; the target comes to the same side.
    const goal = { x: reach.x * facing, y: reach.y };
    const free = far.tool ? 'near' : 'far';
    const one = reaching(look, free === 'far' ? 1 : -1, goal, { turn: TURN.body, lean, breath });
    const rest = free === 'far' ? far : near;
    const blend = (p: V3, q: V3): V3 => [lerp(p[0], q[0], amount), lerp(p[1], q[1], amount), lerp(p[2], q[2], amount)];
    const [angle] = [armBetween([0, 0, 0, 0, 0, 0, rest.angle ?? 0], [0, 0, 0, 0, 0, 0, one.angle ?? 0], [amount, amount], 0)[6]];
    // The hand goes ahead of the trunk in the middle of the way, never through it.
    const hand = blend(rest.hand, one.hand);
    const gone: ArmPose = { elbow: blend(rest.elbow, one.elbow), hand: [hand[0], hand[1], hand[2] + Math.sin(Math.PI * amount) * 30], shape: rest.tool || amount < 0.3 ? rest.shape : one.shape, angle, ...(rest.tool ? { tool: rest.tool, toolSize: rest.toolSize ?? 1 } : {}) };
    if (free === 'far') far = gone;
    else near = gone;
    // The head follows the hand.
    up = clamp((-goal.y - look.tall * 0.7) / look.tall, -0.4, 0.5) * amount;
  }

  // Facing left is the same pose on the other side; the person is never mirrored.
  const other = ({ elbow, hand, angle = 0, ...rest }: ArmPose): ArmPose => ({ ...rest, elbow: [-elbow[0], elbow[1], elbow[2]], hand: [-hand[0], hand[1], hand[2]], angle: ((((180 - angle) % 360) + 540) % 360) - 180 });
  const [leftArm, rightArm] = left ? [other(far), other(near)] : [near, far];
  return {
    ...held,
    look: (TURN.body * TURN.head + turn + sway(t, phase) * look.motion.sway) * facing,
    shift: shift * facing,
    tilt: (tilt + sway(t, phase + 2) * look.motion.sway * 0.4 - speaks * 1.4 - up * 8) * facing,
    nod: nod + yes + speaks * 0.025 - up * 0.22,
    expression: {
      face,
      mouth: mood === 'talking' ? mouth : 0,
      // The eyelids also come down while the face changes.
      shut: (t + phase) % BLINK.every > BLINK.every - BLINK.lasts || (k < 1 && before !== mood && Math.abs(middle(way) - 0.35) < 0.12),
      gaze: (GAZE + (mood === 'listening' ? 0.9 : 0) + amount * 0.8) * facing,
    },
    left: leftArm,
    right: rightArm,
  };
}
