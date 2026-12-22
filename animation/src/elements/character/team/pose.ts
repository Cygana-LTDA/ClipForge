/** The stance of a main character at a frame (pure): the state it is in, the way from the one before, speech, gaze and hand. */
import { clamp, lerp } from '../client/cast/canvas.ts';
import type { Pt } from '../../diagram/path.ts';
import type { FootAt, Staged } from '../client/place.ts';
import { trunkBone, trunkFrom, type Stance, type Steps, type Trunk } from './figure.ts';
import type { ArmPose, Face, Leg, MemberLook, Pose, TeamMood } from './look.ts';
import { around, lens, plus, RAD, turnX, type V3 } from './space.ts';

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
  reach?: Pt & { amount: number; near?: number };
  /** The scene moves it: it says where the figure faces, looks and steps. */
  staged?: Staged;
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
export function elbowOf(shoulder: V3, hand: V3, upper: number, lower: number, side: 1 | -1, pole: V3 = [side * 0.8, 1, -0.2]): V3 {
  const to = minus(hand, shoulder);
  const d = clamp(length(to), Math.abs(upper - lower) + 0.5, upper + lower - 0.5);
  const u = to.map((v) => v / (length(to) || 1)) as unknown as V3;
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

const HIPS = 150;
/** Seconds on one leg before the weight goes to the other, and how far the hips go with it, units. */
const WEIGHT = { every: 3.4, takes: 0.9, aside: 7, up: 5 } as const;
/** -1 to 1: over which leg the body is. */
function weightAt(t: number): number {
  const at = t / WEIGHT.every;
  const side = Math.floor(at) % 2 === 0 ? 1 : -1;
  const into = clamp(((at % 1) * WEIGHT.every) / WEIGHT.takes);
  return side * (-1 + 2 * into * into * (3 - 2 * into));
}

/** Hips, knees and ankles over two feet: the hips go down as the feet part, so the body bobs by itself. */
function stepsOf(look: MemberLook, { turn, bend, walk, feet }: Staged, weight: number): Steps {
  const grown = 1 + look.taller / HIPS;
  const own = look.legs.right;
  const [hipY, kneeY, ankleY] = [own.hip[1] * grown, own.knee[1] * grown, own.foot[1] - 12];
  const [upper, lower] = [Math.abs(hipY - kneeY) * 1.01, Math.abs(kneeY - ankleY) * 1.01];
  const aside = Math.abs(own.hip[0]);
  const still = 1 - walk;
  // Over the foot that is down, and a little of it while it walks.
  const down = clamp((feet[1].up - feet[0].up) / 8, -1, 1) * -1;
  const x = weight * WEIGHT.aside * still + down * 5 * walk + (feet[0].x + feet[1].x) * 0.5 * still;
  const hipOf = (i: 0 | 1, drop: number): V3 => [x + (i ? aside : -aside), hipY + drop + (i ? -1 : 1) * weight * WEIGHT.up * 0.5 * still, 0];
  const ankle = ({ x: fx, z, up, heel }: FootAt): V3 => [fx, ankleY - up - heel, z];
  let drop = 1.5;
  ([0, 1] as const).forEach((i) => {
    const [a, b] = [ankle(feet[i]), hipOf(i, 0)];
    const flat = Math.hypot(a[0] - b[0], a[2] - b[2]);
    const reach = Math.sqrt(Math.max(400, (upper + lower - 1.5) ** 2 - flat * flat));
    // A foot in the air bends its knee instead.
    if (feet[i].up < 1) drop = Math.max(drop, a[1] - reach - b[1]);
  });
  const legs = ([0, 1] as const).map((i): Leg => {
    const foot = feet[i];
    const [hip, end] = [hipOf(i, drop), ankle(foot)];
    const side = i ? 1 : -1;
    return { hip, knee: elbowOf(hip, end, upper, lower, side, [side * 0.18, 0, 1]), foot: [foot.x, own.foot[1], foot.z], toe: foot.toe, heel: foot.heel, up: foot.up, toes: foot.toes };
  }) as unknown as [Leg, Leg];
  return { heading: turn, hips: [x, drop, 0], bend, legs };
}

/** An arm that hangs and swings from the shoulder, `ahead` in radians. */
function swinging({ shoulders: [sx, sy] }: MemberLook, side: 1 | -1, ahead: number): ArmPose {
  const elbow: V3 = plus([side * (sx + 22), sy, 0], turnX([0, 76, 0], ahead));
  return { elbow, hand: plus([elbow[0] - side * 5, elbow[1], elbow[2]], turnX([0, 60, 0], ahead + 0.24 + Math.max(0, ahead) * 0.45)), shape: 'loose', angle: 90 };
}

interface Rest extends Pick<Stance, 'breath' | 'shift' | 'tilt' | 'nod' | 'lean' | 'left' | 'right'> {
  t: number;
  phase: number;
  /** The side its poses were thought for. */
  facing: 1 | -1;
}

/** Someone the scene moves: any side of the body, on feet that stay where they step. */
function moving(look: MemberLook, staged: Staged, rest: Rest, expression: Stance['expression'], reach: TeamMoment['reach']): Stance {
  const { walk, feet } = staged;
  const { t, phase, facing } = rest;
  const steps = stepsOf(look, staged, weightAt(t + phase));
  // The shoulders go against the hips.
  const stride = clamp((feet[1].z - feet[0].z) / 110, -1, 1) * walk;
  const side = clamp(Math.sin(staged.turn * RAD) * 2.6, -1, 1);
  const base: Trunk = { turn: staged.turn - stride * -7, lean: rest.lean * facing * (1 - walk) - weightAt(t + phase) * 1.8 * (1 - walk), breath: rest.breath, steps };
  const bone = trunkBone(look, base);
  // The turn of a hand on the drawing was given for one side of the body: what holds is its angle to the forearm.
  const thought = trunkBone(look, { turn: TURN.body * facing, lean: 0, breath: 0 });
  const forearm = (at: (p: V3) => V3, { elbow, hand }: ArmPose) => {
    const [[x0, y0], [x1, y1]] = [lens(at(elbow)), lens(at(hand))];
    return { x: x1 - x0, y: y1 - y0 };
  };
  const seen = (arm: ArmPose): ArmPose => {
    const [was, is] = [forearm(thought, arm), forearm(bone, arm)];
    const own = around((arm.angle ?? 0) - Math.atan2(was.y, was.x) / RAD);
    const flips = was.x * is.x < 0 ? -1 : 1;
    return { ...arm, angle: around(Math.atan2(is.y, is.x) / RAD + own * flips) };
  };
  // A hand ahead of the chest was placed for a body almost from the front; on one turned to us it would cover the neck.
  const low = ({ elbow, hand, ...rest }: ArmPose): ArmPose => ({ ...rest, elbow: [elbow[0], elbow[1] + Math.max(0, hand[2]) * 0.08, elbow[2]], hand: [hand[0], hand[1] + Math.max(0, hand[2]) * 0.3, hand[2]] });
  const mixed = (one: ArmPose, i: 0 | 1): ArmPose => {
    const own = seen(low(one));
    if (walk <= 0) return own;
    const swing = swinging(look, i ? 1 : -1, stride * (i ? -0.46 : 0.46));
    const { x, y } = forearm(bone, swing);
    const free = { ...swing, angle: Math.atan2(y, x) / RAD };
    const n = armBetween([...own.elbow, ...own.hand, own.angle ?? 0], [...free.elbow, ...free.hand, free.angle], [walk, walk], 0);
    return { ...(walk > 0.4 && !own.tool ? free : own), elbow: [n[0], n[1], n[2]], hand: [n[3], n[4], n[5]], angle: n[6], ...(own.tool ? { shape: own.shape } : {}) };
  };
  const arms: [ArmPose, ArmPose] = [mixed(rest.left, 0), mixed(rest.right, 1)];
  const amount = reach?.amount ?? 0;
  if (reach && amount > 0) {
    // The hand on the side of the object, or the other one when that carries something.
    const [first, second] = facing > 0 ? ([1, 0] as const) : ([0, 1] as const);
    const i = arms[first].tool ? second : first;
    const sideOf = i ? 1 : -1;
    const [sx, sy] = look.shoulders;
    const shoulder: V3 = [sideOf * sx, sy, 0];
    const { elbow, hand } = look.poses.talking.near;
    const [upper, lower] = [length(minus(elbow, [-sx, sy, 0])) * STRETCH, length(minus(hand, elbow)) * STRETCH];
    // The point at that depth that the lens puts on the target.
    let p: V3 = [reach.x, reach.y, reach.near ?? AHEAD];
    for (let n = 0; n < 8; n++) {
      const [x, y, k] = lens(p);
      p = [p[0] + (reach.x - x) / k, p[1] + (reach.y - y) / k, p[2]];
    }
    const way = minus(trunkFrom(look, base)(p), shoulder);
    const cut = Math.min(upper + lower - 1, Math.max(0, length(way) - FINGER * 0.7)) / (length(way) || 1);
    const end = plus(shoulder, [way[0] * cut, way[1] * cut, way[2] * cut]);
    const own = arms[i];
    const [[x0, y0], [x1, y1]] = [lens(bone(elbowOf(shoulder, end, upper, lower, sideOf))), lens(bone(end))];
    const n = armBetween([...own.elbow, ...own.hand, own.angle ?? 0], [...elbowOf(shoulder, end, upper, lower, sideOf), ...end, Math.atan2(y1 - y0, x1 - x0) / RAD], [amount, amount], 0);
    arms[i] = { elbow: [n[0], n[1], n[2]], hand: [n[3], n[4], n[5] + Math.sin(Math.PI * amount) * 18], shape: amount < 0.3 ? own.shape : 'point', angle: n[6] };
  }
  return {
    ...base,
    look: staged.look + sway(t, phase) * look.motion.sway,
    shift: rest.shift * side * (1 - walk),
    tilt: rest.tilt * facing * Math.cos(staged.look * RAD) * (1 - walk * 0.7),
    nod: rest.nod * Math.max(0, Math.cos(staged.look * RAD)) + staged.nod,
    expression,
    left: arms[0],
    right: arms[1],
  };
}

export function stanceOf(look: MemberLook, { moods, frame, fps, mouth, beat, left, tool, reach, staged }: TeamMoment): Stance {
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
  if (reach && amount > 0 && !staged) {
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
  if (staged) return moving(look, staged, { ...held, shift, tilt, nod: nod + yes + speaks * 0.025, lean, t, phase, facing, left: leftArm, right: rightArm }, { face, mouth: mood === 'talking' ? mouth : 0, shut: staged.blink || (t + phase) % BLINK.every > BLINK.every - BLINK.lasts || (k < 1 && before !== mood && Math.abs(middle(way) - 0.35) < 0.12), gaze: staged.gaze }, reach);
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
