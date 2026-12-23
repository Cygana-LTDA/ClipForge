/**
 * The eye of Cygana, as lines (pure): the arc, the way back and the ring of the symbol, with nothing inside, and two arms
 * of the same line. No white, no legs, no mouth: it floats, and talks with the ring, the lid and the hands. The drawing
 * is the one approved on 22/12/2026; the logo itself is another file and does not change.
 *
 * Units: the middle of the ring is (0, 0) of the eye, and the floor is (0, 0) of what `drawEye` gives back, y down.
 */
export type V = readonly [number, number];

export const HANDS = ['open', 'loose', 'point', 'fist', 'thumb', 'explain'] as const;
export type Hand = (typeof HANDS)[number];

export interface Arm {
  /** Wrist, from the middle of the ring. */
  x: number;
  y: number;
  /** Where the fingers point, degrees. */
  angle: number;
  hand: Hand;
  /** Side the elbow bends to: 1 or -1. */
  bend: number;
}

export interface EyePose {
  /** The lid: 0 open, 1 shut. */
  lid: number;
  tilt: number;
  /** 1 is a smile: the ring goes up behind the arc and only the arc is left. */
  smile: number;
  /** Where the ring looks. */
  x: number;
  y: number;
  /** The arc goes up with a negative number. */
  arc: number;
  /** Lean of the body, radians, and its place. */
  lean: number;
  dx: number;
  dy: number;
  sx: number;
  sy: number;
  lashes: number;
  left: Arm;
  right: Arm;
}

const arm = (x: number, y: number, angle: number, hand: Hand, bend: number): Arm => ({ x, y, angle, hand, bend });
const BASE: EyePose = { lid: 0, tilt: 0, smile: 0, x: 0, y: 0, arc: 0, lean: 0, dx: 0, dy: 0, sx: 1, sy: 1, lashes: 0, left: arm(-168, 62, 100, 'loose', 1), right: arm(160, 62, 78, 'loose', -1) };

export const POSES = {
  neutral: { ...BASE, lid: 0.1, x: 5, lean: -0.03 },
  listening: { ...BASE, lid: 0.16, x: -18, y: 2, lean: -0.09, left: arm(-158, 66, 95, 'loose', 1), right: arm(178, -52, -100, 'open', 1) },
  explaining: { ...BASE, x: -10, lean: -0.04, left: arm(-212, -34, 196, 'explain', -1), right: arm(206, -22, -14, 'explain', -1) },
  pointing: { ...BASE, arc: -12, x: 20, y: -8, lean: 0.06, right: arm(206, -84, -40, 'point', 1) },
  doubt: { ...BASE, lid: 0.34, tilt: 0.5, x: 18, y: -6, lean: -0.13, left: arm(-164, 64, 100, 'loose', 1), right: arm(204, -10, -22, 'open', -1) },
  discovery: { ...BASE, arc: -34, y: -4, dy: -16, lean: 0.02, lashes: -0.2, left: arm(-196, -96, 236, 'open', -1), right: arm(192, -96, -56, 'open', 1) },
  satisfied: { ...BASE, smile: 1, arc: -26, dy: 14, lean: 0.07, left: arm(-164, 62, 100, 'loose', 1), right: arm(196, -52, -8, 'thumb', -1) },
  drawing: { ...BASE, lid: 0.26, x: 18, y: 8, lean: 0.07, right: arm(186, 60, 60, 'point', -1) },
  tired: { ...BASE, lid: 0.52, y: 12, dy: 12, lean: 0.07, sy: 0.97, left: arm(-150, 84, 95, 'loose', 1), right: arm(138, 84, 85, 'loose', -1) },
} satisfies Record<string, EyePose>;
export type PoseName = keyof typeof POSES;
export const POSE_NAMES = Object.keys(POSES) as PoseName[];

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const smooth = (v: number) => clamp(v) ** 2 * (3 - 2 * clamp(v));
/** Noise of the hand that drew it: depends only on its argument. */
export const noise = (n: number) => {
  const s = Math.sin(n * 91.7 + 47.3) * 43758.5453;
  return s - Math.floor(s);
};

function mixArm(a: Arm, b: Arm, k: number): Arm {
  const near = k < 0.5 ? a : b;
  return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), angle: lerp(a.angle, b.angle, k), bend: lerp(a.bend, b.bend, k), hand: near.hand };
}

export function mixPose(a: EyePose, b: EyePose, k: number): EyePose {
  const numbers = Object.fromEntries(Object.entries(b).flatMap(([key, to]) => (typeof to === 'number' ? [[key, lerp(a[key as 'lid'], to, k)]] : [])));
  return { ...b, ...numbers, left: mixArm(a.left, b.left, k), right: mixArm(a.right, b.right, k) };
}

/** What to draw, in order. `move` is an SVG transform, `clip` the outline the shapes are cut by. */
export type Shape =
  | { kind: 'fill'; d: string }
  | { kind: 'dot'; x: number; y: number; rx: number; ry: number }
  | { kind: 'line'; d: string; width: number }
  | { kind: 'ring'; x: number; y: number; r: number; width: number }
  | { kind: 'group'; move?: string; clip?: string; shapes: Shape[] };

const f = (n: number) => Math.round(n * 100) / 100;
const path = (points: readonly V[]) => `M${points.map(([x, y]) => `${f(x)} ${f(y)}`).join('L')}`;
const curve = (a: V, b: V, c: V, d: V, n = 18): V[] =>
  Array.from({ length: n + 1 }, (_, i) => {
    const [t, u] = [i / n, 1 - i / n];
    const at = (k: 0 | 1) => u * u * u * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t * t * t * d[k];
    return [at(0), at(1)];
  });

interface Brush {
  from: number;
  to: number;
  middle?: number;
  seed: number;
  tremble: number;
}

/** A stroke of a brush: an outline of changing width, with the slow tremble of a hand, and round ends. */
function stroke(points: readonly V[], { from, to, middle, seed, tremble }: Brush): Shape[] {
  const n = points.length - 1;
  const wave = (i: number, q: number) => {
    const x = i / 4.5 + q;
    const a = Math.floor(x);
    return lerp(noise(seed * 13 + a + q * 99), noise(seed * 13 + a + 1 + q * 99), smooth(x - a)) - 0.5;
  };
  const [left, right]: [V[], V[]] = [[], []];
  points.forEach(([x, y], i) => {
    const [a, b] = [points[Math.max(0, i - 1)], points[Math.min(n, i + 1)]];
    const h = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const [nx, ny] = [-(b[1] - a[1]) / h, (b[0] - a[0]) / h];
    const k = i / n;
    const w = (middle === undefined ? lerp(from, to, k) : lerp(lerp(from, middle, smooth(k * 2)), to, smooth(k * 2 - 1))) / 2;
    const off = i === 0 || i === n ? 0 : wave(i, 1) * tremble;
    const wide = wave(i, 2) * tremble * 0.7;
    left.push([x + nx * (w + wide + off), y + ny * (w + wide + off)]);
    right.push([x - nx * (w - wide - off), y - ny * (w - wide - off)]);
  });
  const end = ([x, y]: V, width: number): Shape => ({ kind: 'dot', x: f(x), y: f(y), rx: f(width / 2), ry: f(width / 2) });
  return [{ kind: 'fill', d: `${path([...left, ...right.reverse()])}Z` }, end(points[0], from), end(points[n], to)];
}

/** Length of each half of an arm, and from the wrist to the tip of the finger that points. */
const BONE = 56;
const REACH = 2 * BONE - 1;
const FINGER = 54;

/** Two bones with a soft elbow. A wrist too far stays on the way. */
function bones(from: V, to: V, bend: number): { points: V[]; wrist: V } {
  const [dx, dy] = [to[0] - from[0], to[1] - from[1]];
  const far = Math.hypot(dx, dy) || 1;
  const d = Math.min(far, REACH);
  const [ux, uy] = [dx / far, dy / far];
  const wrist: V = [from[0] + ux * d, from[1] + uy * d];
  const half = d / 2;
  const out = Math.sqrt(Math.max(0, BONE * BONE - half * half)) * bend;
  const elbow: V = [from[0] + ux * half - uy * out, from[1] + uy * half + ux * out];
  const pull = 0.84;
  const toward = (p: V): V => [lerp(p[0], elbow[0], pull), lerp(p[1], elbow[1], pull)];
  return { points: curve(from, toward(from), toward(wrist), wrist, 16), wrist };
}

/** Fingers from the wrist, the hand pointing to +x: angle, length and curl of each. */
const FINGERS: Record<Hand, readonly (readonly [number, number, number])[]> = {
  open: [[-58, 21, -0.25], [-20, 25, -0.1], [16, 24, 0.12], [70, 17, 0.5]],
  loose: [[4, 20, 0.35], [24, 21, 0.3], [44, 18, 0.25], [86, 12, -0.4]],
  point: [[0, 34, 0], [58, 13, 1.1], [86, 10, 0.8]],
  fist: [[-30, 11, 1.3], [8, 13, 1.2], [44, 11, 1.1]],
  thumb: [[-96, 24, -0.1], [-6, 14, 0.8], [26, 12, 0.9]],
  explain: [[-34, 23, -0.3], [-8, 25, -0.1], [14, 22, 0.1], [-84, 16, 0.4]],
};
const PALMS: readonly Hand[] = ['thumb', 'fist', 'point'];

function fingers(hand: Hand, w: number, seed: number): Shape[] {
  const palm: Shape[] = PALMS.includes(hand) ? [{ kind: 'dot', x: 7, y: 2, rx: f(w * 1.25), ry: f(w * 1.1) }] : [];
  return [
    ...palm,
    ...FINGERS[hand].flatMap(([angle, length, curl], i) => {
      const r = (angle * Math.PI) / 180;
      const g = length * 1.36;
      const [x, y] = [Math.cos(r) * g, Math.sin(r) * g];
      const [nx, ny] = [-Math.sin(r) * g * 0.5 * curl, Math.cos(r) * g * 0.5 * curl];
      return stroke(curve([0, 0], [x * 0.35 - nx * 0.4, y * 0.35 - ny * 0.4], [x * 0.8 - nx * 0.2, y * 0.8 - ny * 0.2], [x + nx, y + ny], 7), { from: w, to: w * 0.72, seed: seed + i, tremble: 0.4 });
    }),
  ];
}

/** Lashes: place along the arc, length and angle. */
const LASHES = [[0.6, 25, -1], [0.74, 28, -0.74], [0.88, 25, -0.46]] as const;

/** The eye alone, around the middle of its ring. `voice` (0 to 1) makes the ring grow. */
function lines(p: EyePose, voice: number, seed: number): Shape[] {
  const [lid, smile] = [clamp(p.lid), clamp(p.smile)];
  const [r, width] = [40 + voice * 5, 21 + voice * 3];
  const tilt = p.tilt * 30;
  const top = lerp(-90 + p.arc, 50, lid);
  const [a, b]: [V, V] = [[-126, lerp(-12, -4, lid)], [110, lerp(-13, -6, lid)]];
  const arc = curve(a, [-66, top - tilt], [50, top + 2 + tilt], b, 28);
  const back = curve(b, [82, 20], [lerp(48, 48 + p.x, 0.6), p.y + r - 3], [p.x + 2, p.y + r], 18);
  // The ring exists only below the lid, and gets flat as it shuts.
  const open = (1 - 0.86 * lid ** 3) * (1 - smile);
  const below = `${path(arc)}L170 180H-170Z`;
  const lashes = LASHES.flatMap(([k, length, angle], i) => {
    const q = arc[Math.round(k * 28)];
    const turn = angle + p.lashes + smooth((lid - 0.45) / 0.5) * (1.55 - angle * 0.35);
    const [x, y] = [Math.cos(turn) * length, Math.sin(turn) * length];
    return stroke(curve(q, [q[0] + x * 0.4, q[1] + y * 0.4 + 2], [q[0] + x * 0.8, q[1] + y * 0.8 + 1], [q[0] + x * 1.15, q[1] + y * 1.15 - 3], 7), { from: 11, to: 5, seed: seed + 40 + i, tremble: 0.4 });
  });
  const ring: Shape[] =
    lid > 0.93 || smile > 0.93
      ? []
      : [{ kind: 'group', move: `translate(0 ${f((smile > 0 ? -62 : 30) * (1 - open))}) scale(1 ${f(open)})`, shapes: [{ kind: 'ring', x: f(p.x), y: f(p.y), r: f(r), width: f(width) }, ...stroke(back, { from: 21, to: 20, seed: seed + 3, tremble: 0.9 })] }];
  // The corner where the arc turns back is sharp, as in the symbol.
  const corner: Shape[] = lid < 0.5 && smile < 0.4 ? [{ kind: 'line', d: path([...arc.slice(-4), ...back.slice(1, 4)]), width: 20.4 }] : [];
  return [...lashes, { kind: 'group', clip: below, shapes: ring }, ...stroke(arc, { from: 17, to: 21, middle: 21, seed, tremble: 1.2 }), ...corner];
}

export interface EyeMoment {
  pose: EyePose;
  /** Seconds. */
  t: number;
  voice: number;
  /** Where the right hand goes, from the floor, and how much of the way it has gone. The eye flies to what is far. */
  reach?: { x: number; y: number; amount: number };
}

/** Middle of the ring over the floor when it floats at rest, and thickness of the arms. */
export const FLOATS = 128;
const ARM = 12;
/** From the floor to the top of the lashes of the neutral pose. */
export const TALL = 246;

export interface Body {
  middle: V;
  shoulders: readonly [V, V];
  hands: readonly [Arm, Arm];
  /** The tip of what the right hand touches with. */
  tip: V;
}

/** Where the body, the shoulders and the wrists are, from the floor. */
export function bodyOf({ pose: p, t, reach }: EyeMoment): Body {
  const [cos, sin] = [Math.cos(p.lean), Math.sin(p.lean)];
  const lid = clamp(p.lid);
  const place = (middle: V) => ([x, y]: V): V => [middle[0] + x * cos - y * sin, middle[1] + x * sin + y * cos];
  const shoulders = (middle: V): [V, V] => [place(middle)([-119, lerp(-17 + p.arc * 0.06, -1, lid)]), place(middle)([109, lerp(-12, -5, lid)])];
  const rest: V = [p.dx, -FLOATS + p.dy + Math.sin(t * 2.1) * 5];
  const wrist = (middle: V, a: Arm): Arm => {
    const [x, y] = place(middle)([a.x, a.y]);
    return { ...a, x, y };
  };
  const tipOf = ({ x, y, angle }: Arm): V => [x + Math.cos((angle * Math.PI) / 180) * FINGER, y + Math.sin((angle * Math.PI) / 180) * FINGER];
  if (!reach || reach.amount <= 0) {
    const right = wrist(rest, p.right);
    return { middle: rest, shoulders: shoulders(rest), hands: [wrist(rest, p.left), right], tip: tipOf(right) };
  }
  const { x, y, amount } = reach;
  const [sx, sy] = shoulders(rest)[1];
  const far = Math.hypot(x - sx, y - sy) || 1;
  const [ux, uy] = [(x - sx) / far, (y - sy) / far];
  // The arm stays a little bent: what is left of the way, the body flies.
  const flies = Math.max(0, far - (REACH - 9 + FINGER)) * amount;
  const middle: V = [rest[0] + ux * flies, rest[1] + uy * flies];
  const own = wrist(middle, p.right);
  const turn = (Math.atan2(uy, ux) * 180) / Math.PI;
  const right: Arm = { x: lerp(own.x, x - ux * FINGER, amount), y: lerp(own.y, y - uy * FINGER, amount), angle: lerp(own.angle, turn, amount), bend: lerp(own.bend, 1, amount), hand: amount > 0.35 ? 'point' : own.hand };
  return { middle, shoulders: shoulders(middle), hands: [wrist(middle, p.left), right], tip: tipOf(right) };
}

/** The whole figure, from the floor below it. */
export function drawEye(moment: EyeMoment): Shape[] {
  const { pose: p, t, voice } = moment;
  // The line is alive: three drawings of the same thing, seven times a second.
  const seed = 1 + (Math.floor(t * 7) % 3) * 17;
  const { middle, shoulders, hands } = bodyOf(moment);
  const limb = (i: 0 | 1): Shape[] => {
    const { x, y, angle, hand, bend } = hands[i];
    const { points, wrist } = bones(shoulders[i], [x, y], bend);
    return [...stroke(points, { from: ARM * 1.12, to: ARM * 0.86, seed: seed + 7, tremble: 0.7 }), { kind: 'group', move: `translate(${f(wrist[0])} ${f(wrist[1])}) rotate(${f(angle)}) scale(1.18 ${i ? 1.18 : -1.18})`, shapes: fingers(hand, ARM * 0.82, seed) }];
  };
  return [...limb(0), ...limb(1), { kind: 'group', move: `translate(${f(middle[0])} ${f(middle[1])}) rotate(${f((p.lean * 180) / Math.PI)}) scale(${f(p.sx)} ${f(p.sy)})`, shapes: lines(p, voice, seed) }];
}

/** What is the face of it, without the arms: middle of the width, top and size. */
export function eyeBox(moment: EyeMoment): { x: number; y: number; width: number; height: number } {
  const [x, y] = bodyOf(moment).middle;
  return { x, y: y - 74, width: 210, height: 136 };
}

/** Its shadow on the floor: smaller when it is higher. */
export function shadowOf(moment: EyeMoment): { x: number; rx: number; ry: number } {
  const [x, y] = bodyOf(moment).middle;
  const h = 1 - clamp((-y - 100) / 160) * 0.5;
  return { x, rx: 92 * h, ry: 8 * h };
}
