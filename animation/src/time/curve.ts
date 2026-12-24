/**
 * Motion curves written as text: `bezier(.16,1,.3,1)`, `speed(0.1,0.3)`, `elastic(1,0.08)`, `bounce(2,0.25)`, `ease-out`.
 *
 * The same numbers must come out of TypeScript, C# and Python, compared by equality (animation/fixtures/curves), so:
 * - only + - * / and sqrt, which IEEE 754 rounds the same way everywhere; no pow, hypot, round or fused multiply-add;
 * - the ORDER of the operations below is part of the contract. An equivalent formula in another order changes the last
 *   bit, and with it the video. Copy the expressions as they are: they are evaluated left to right;
 * - fixed iteration counts: never stop "when it is good enough".
 *
 * Separate from easing.ts on purpose: its cubicBezier stops early (up to 5e-5 away from this one) and published
 * elements depend on those exact numbers. Once a video used a curve of this file, its arithmetic is frozen too.
 */

/** Curves without numbers. The arithmetic is the engine's (`Easing.*(cubic)`); Edição keeps its own `ease-in-out`. */
export const SIMPLE_CURVES = ['linear', 'hold', 'ease-in', 'ease-out', 'ease-in-out'] as const;
/** Curves with numbers, and how each is written. */
const SHAPES = { bezier: 'bezier(x1,y1,x2,y2)', speed: 'speed(a,b)', elastic: 'elastic(n,força)', bounce: 'bounce(n,altura)' } as const;
type Shape = keyof typeof SHAPES;

export type SimpleCurve = (typeof SIMPLE_CURVES)[number];

/** A place inside the segment where the value turns back: `u` is the share of the time, `value` the progress there. */
export interface CurveTurn {
  u: number;
  value: number;
}

export interface MotionCurve {
  /** As written. Never normalized: the document keeps its bytes. */
  text: string;
  kind: SimpleCurve | Shape;
  /** Progress at `u`, the share of the segment's time: exactly 0 up to u = 0 and exactly 1 from u = 1 on. */
  at(u: number): number;
  /** Extremes of the progress in continuous time, so the answer does not depend on which frames exist. */
  min: number;
  max: number;
  /** In time order. Empty for a curve that never turns back. */
  turns: readonly CurveTurn[];
  /** `speed` only: shares of the time spent speeding up and braking. */
  ramps?: readonly [up: number, down: number];
  /** `elastic` and `bounce` only: where each of their stretches ends, as shares of the time. The last one is 1. */
  stretches?: readonly number[];
  /** `elastic` and `bounce` only: see fitCurve. */
  fit?(frames: number): MotionCurve;
}

export type CurveErrorCode =
  | 'curve.unknown'
  | 'curve.space'
  | 'curve.syntax'
  | 'curve.arguments'
  | 'curve.number'
  | 'curve.range';

export interface CurveError {
  code: CurveErrorCode;
  /** In Portuguese: what is wrong and what to write instead. */
  message: string;
}

export type CurveParse = { ok: true; curve: MotionCurve } | { ok: false; error: CurveError };

const BISECTIONS = 30;
/** A root this close to an end is the end itself, moved by rounding. */
const END_NOISE = 1e-9;

// ASCII digits only, up to 4 decimals, no exponent and no plus sign. `.16` and `0.16` are both accepted.
// Twins: anchor with \A…\z (C#) or fullmatch (Python), because their `$` also matches before a final line break.
const NUMBER = /^-?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]{1,4})?|\.[0-9]{1,4})$/;
// Only these four: each language has its own idea of what else is a space.
const SPACE = /[ \t\r\n]/;

const EXAMPLES = 'linear, hold, ease-in, ease-out, ease-in-out, bezier(0.16,1,0.3,1), speed(0.2,0.4), elastic(1,0.08) ou bounce(2,0.25)';

/** Holds the ends for every curve, as the CSS does not (it extends by a tangent): a track holds its first and last value. */
function between(inside: (u: number) => number): (u: number) => number {
  return (u) => (u <= 0 ? 0 : u >= 1 ? 1 : inside(u));
}

const SIMPLE: Record<SimpleCurve, (u: number) => number> = {
  linear: (u) => u,
  hold: () => 0,
  'ease-in': (u) => u * u * u,
  'ease-out': (u) => {
    const w = 1 - u;
    return 1 - w * w * w;
  },
  'ease-in-out': (u) => {
    if (u < 0.5) {
      const d = u * 2;
      return (d * d * d) / 2;
    }
    const d = (1 - u) * 2;
    return 1 - (d * d * d) / 2;
  },
};

type Axis = readonly [a: number, b: number, c: number];

function axis(p1: number, p2: number): Axis {
  const c = 3 * p1;
  const b = 3 * (p2 - p1) - c;
  const a = 1 - c - b;
  return [a, b, c];
}

const along = ([a, b, c]: Axis, s: number): number => ((a * s + b) * s + c) * s;

/** Halving in s, not Newton: it needs no derivative, so a vertical tangent costs no precision (s within 2^-31). */
function bezierAt(x: Axis, y: Axis, u: number): number {
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < BISECTIONS; i++) {
    const middle = (lo + hi) / 2;
    if (along(x, middle) < u) lo = middle;
    else hi = middle;
  }
  return along(y, (lo + hi) / 2);
}

/**
 * Roots of y'(s) = 3a·s² + 2b·s + c inside (0, 1). A double root is a pause, not a turn. `a` is never zero: that takes
 * y2 - y1 = 1/3, which 4 decimals cannot write.
 */
function bezierTurns(x: Axis, y: Axis): CurveTurn[] {
  const qa = 3 * y[0];
  const qb = 2 * y[1];
  const qc = y[2];
  const square = qb * qb - 4 * qa * qc;
  if (!(square > 0)) return [];
  const root = Math.sqrt(square);
  return [(-qb - root) / (2 * qa), (-qb + root) / (2 * qa)]
    .filter((s) => s > END_NOISE && s < 1 - END_NOISE)
    .sort((a, b) => a - b)
    .map((s) => ({ u: along(x, s), value: along(y, s) }));
}

/**
 * Speed graph with named moments: speeds up until `a`, keeps the top speed until `b`, brakes until the end. The ramps
 * are S-shaped (3z² - 2z³). `top` is the top speed in multiples of the average one, at most 2. The strict comparisons
 * keep a = 0 and b = 1 away from their divisions by zero.
 */
function speedAt(a: number, b: number, u: number): number {
  const top = 2 / (1 + b - a);
  if (u < a) {
    const z = u / a;
    return top * a * (z * z * z * (1 - z / 2));
  }
  if (u > b) {
    const w = (1 - u) / (1 - b);
    return 1 - top * (1 - b) * (w * w * w * (1 - w / 2));
  }
  return top * (u - a / 2);
}

/** Each swing of `elastic` has this much of the one before. */
const ELASTIC_DECAY = 0.4;
/** The first stretch of `elastic`, which covers the whole way, in lengths of the others. */
const ELASTIC_FIRST = 1.5;

/**
 * Where the stretches end, from their lengths added up. With the frames of the segment each end falls on a whole frame:
 * without it the frame nearest to a hit would show the drawing before it touches.
 */
function endsOf(sums: readonly number[], frames: number | undefined): number[] {
  const total = sums[sums.length - 1];
  return sums.map((sum) => (frames === undefined ? sum / total : Math.floor((frames * sum) / total + 0.5) / frames));
}

/** The stretch of `u` and the share of it already gone. One that got no frame is never chosen. */
function stretchAt(ends: readonly number[], u: number): [index: number, v: number] {
  let i = 0;
  while (u >= ends[i]) i++;
  const start = i === 0 ? 0 : ends[i - 1];
  return [i, (u - start) / (ends[i] - start)];
}

/** Passes the end by `strength`, comes back past it by less, `count` times in all. It stops at each extreme: no corner. */
function elastic(text: string, count: number, strength: number, frames?: number): MotionCurve {
  const extremes = [0];
  const sums = [ELASTIC_FIRST];
  let swing = strength;
  for (let k = 1; k <= count; k++) {
    extremes.push(k % 2 === 1 ? 1 + swing : 1 - swing);
    sums.push(sums[k - 1] + 1);
    swing = swing * ELASTIC_DECAY;
  }
  extremes.push(1);
  const ends = endsOf(sums, frames);
  const at = (u: number) => {
    const [i, v] = stretchAt(ends, u);
    const w = 1 - v;
    const share = i === 0 ? 1 - w * w * w : v * v * (3 - 2 * v);
    return extremes[i] + (extremes[i + 1] - extremes[i]) * share;
  };
  const turns = strength === 0 ? [] : ends.slice(0, -1).map((u, i) => ({ u, value: extremes[i + 1] }));
  return { ...shaped(text, 'elastic', at, turns), stretches: ends, fit: (length) => elastic(text, count, strength, length) };
}

/** Falls on the end and leaves it `count` times, each hop `height` of the one before. The corner of a hit is wanted. */
function bounce(text: string, count: number, height: number, frames?: number): MotionCurve {
  const rebound = Math.sqrt(height);
  const heights = [1];
  const sums = [1];
  let half = rebound;
  for (let i = 1; i <= count; i++) {
    heights.push(heights[i - 1] * height);
    sums.push(sums[i - 1] + 2 * half);
    half = half * rebound;
  }
  const ends = endsOf(sums, frames);
  const at = (u: number) => {
    const [i, v] = stretchAt(ends, u);
    return i === 0 ? v * v : 1 - heights[i] * 4 * v * (1 - v);
  };
  const turns = heights.slice(1).flatMap((top, i) =>
    ends[i + 1] > ends[i] ? [{ u: ends[i], value: 1 }, { u: (ends[i] + ends[i + 1]) / 2, value: 1 - top }] : []);
  return { ...shaped(text, 'bounce', at, turns), stretches: ends, fit: (length) => bounce(text, count, height, length) };
}

/**
 * The curve for a segment of this many frames. Only `elastic` and `bounce` change: their hits and extremes fall on whole
 * frames. Whoever draws a segment must ask for it; without it the curve is the ideal one.
 */
export function fitCurve(curve: MotionCurve, frames: number): MotionCurve {
  return curve.fit ? curve.fit(frames) : curve;
}

function shaped(text: string, kind: MotionCurve['kind'], inside: (u: number) => number, turns: readonly CurveTurn[] = []): MotionCurve {
  let min = 0;
  let max = 1;
  for (const turn of turns) {
    if (turn.value < min) min = turn.value;
    if (turn.value > max) max = turn.value;
  }
  return { text, kind, at: between(inside), min, max, turns };
}

const accept = (curve: MotionCurve): CurveParse => ({ ok: true, curve });

function refuse(code: CurveErrorCode, message: string): CurveParse {
  return { ok: false, error: { code, message } };
}

const quoted = (text: string) => `«${text.length > 60 ? `${text.slice(0, 60)}…` : text}»`;

/**
 * Reads a curve. Closed grammar: a known name, numbers with a decimal point and up to 4 decimals, commas, no spaces.
 * Anything else is refused, never repaired. The checks run in this order in every language, so a text with two
 * mistakes gets the same code: name, parentheses, spaces, how many numbers, each number, ranges.
 */
export function parseCurve(text: string): CurveParse {
  if ((SIMPLE_CURVES as readonly string[]).includes(text)) return accept(shaped(text, text as SimpleCurve, SIMPLE[text as SimpleCurve]));

  const open = text.indexOf('(');
  const name = open < 0 ? text : text.slice(0, open);
  if (name === 'cubic-bezier') {
    return refuse('curve.unknown', 'A forma do CSS não é aceita. Escreva bezier(x1,y1,x2,y2), sem espaços e com até 4 casas: bezier(0.16,1,0.3,1).');
  }
  if (!Object.hasOwn(SHAPES, name)) {
    if (SPACE.test(name)) return refuse('curve.space', `A curva ${quoted(text)} tem espaço. Escreva sem espaços: ${EXAMPLES}.`);
    if ((SIMPLE_CURVES as readonly string[]).includes(name)) {
      return refuse('curve.arguments', `A curva «${name}» não leva números nem parênteses: escreva só ${name}.`);
    }
    return refuse('curve.unknown', `Curva desconhecida: ${quoted(text)}. Use ${EXAMPLES}, em minúsculas.`);
  }

  const shape = SHAPES[name as Shape];
  if (open < 0) return refuse('curve.arguments', `Faltam os números de «${name}». Escreva ${shape}.`);
  const close = text.indexOf(')', open);
  if (close !== text.length - 1) {
    return refuse('curve.syntax', `A curva ${quoted(text)} precisa abrir e fechar um parêntese só, no fim do texto: ${shape}.`);
  }
  const body = text.slice(open + 1, close);
  if (SPACE.test(body)) return refuse('curve.space', `A curva ${quoted(text)} tem espaço. Escreva sem espaços: ${shape}.`);
  const parts = body.split(',');
  const count = name === 'bezier' ? 4 : 2;
  if (parts.length !== count) {
    return refuse('curve.arguments', `«${name}» leva ${count} números e recebeu ${body === '' ? 0 : parts.length}: ${shape}. A vírgula separa os números; a casa decimal é com ponto.`);
  }
  for (const part of parts) {
    if (!NUMBER.test(part)) {
      return refuse('curve.number', `${quoted(part)} não é um número aceito em ${quoted(text)}. Use ponto decimal e até 4 casas, como 0.25.`);
    }
  }
  const numbers = parts.map(Number);

  if (name === 'elastic' || name === 'bounce') {
    const [count, strength] = numbers;
    if (!(Number.isInteger(count) && count >= 1 && count <= 4)) {
      return refuse('curve.range', `Em ${quoted(text)}, o primeiro número é quantas vezes ${name === 'elastic' ? 'passa do ponto e volta' : 'pula depois de bater'}: 1, 2, 3 ou 4.`);
    }
    if (!(strength >= 0 && strength <= 0.5)) {
      return refuse('curve.range', `Em ${quoted(text)}, ${name === 'elastic' ? 'a força (quanto passa do ponto)' : 'a altura do primeiro pulo'} vai de 0 a 0.5 do caminho.`);
    }
    return accept((name === 'elastic' ? elastic : bounce)(text, count, strength));
  }
  if (name === 'speed') {
    const [a, b] = numbers;
    if (!(a >= 0 && a <= b && b <= 1)) {
      return refuse('curve.range', `Em ${quoted(text)}, vale 0 ≤ a ≤ b ≤ 1: a é onde chega à velocidade máxima e b, onde começa a frear.`);
    }
    return accept({ ...shaped(text, 'speed', (u) => speedAt(a, b, u)), ramps: [a, 1 - b] });
  }
  const [x1, y1, x2, y2] = numbers;
  if (!(x1 >= 0 && x1 <= 1 && x2 >= 0 && x2 <= 1)) {
    return refuse('curve.range', `Em ${quoted(text)}, x1 e x2 vão de 0 a 1: são o tempo, que não volta.`);
  }
  if (!(y1 >= -1 && y1 <= 2 && y2 >= -1 && y2 <= 2)) {
    return refuse('curve.range', `Em ${quoted(text)}, y1 e y2 vão de -1 a 2.`);
  }
  const x = axis(x1, x2);
  const y = axis(y1, y2);
  // With both y in [0, 1] the curve never leaves its ends nor turns back: exactly 0 and 1, with no rounding noise that
  // would refuse a full opacity.
  const inside = y1 >= 0 && y1 <= 1 && y2 >= 0 && y2 <= 1;
  return accept(shaped(text, 'bezier', (u) => bezierAt(x, y, u), inside ? [] : bezierTurns(x, y)));
}
