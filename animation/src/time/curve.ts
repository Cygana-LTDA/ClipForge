/**
 * Motion curves written as text: `bezier(.16,1,.3,1)`, `speed(0.1,0.3)`, `ease-out`.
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
/** Names kept for `elastic(n,strength)` and `bounce(n,height)`: refused until their arithmetic exists. */
export const RESERVED_CURVES = ['elastic', 'bounce'] as const;

export type SimpleCurve = (typeof SIMPLE_CURVES)[number];

/** A place inside the segment where the value turns back: `u` is the share of the time, `value` the progress there. */
export interface CurveTurn {
  u: number;
  value: number;
}

export interface MotionCurve {
  /** As written. Never normalized: the document keeps its bytes. */
  text: string;
  kind: SimpleCurve | 'bezier' | 'speed';
  /** Progress at `u`, the share of the segment's time: exactly 0 up to u = 0 and exactly 1 from u = 1 on. */
  at(u: number): number;
  /** Extremes of the progress in continuous time, so the answer does not depend on which frames exist. */
  min: number;
  max: number;
  /** In time order. Empty for a curve that never turns back. */
  turns: readonly CurveTurn[];
  /** `speed` only: shares of the time spent speeding up and braking. */
  ramps?: readonly [up: number, down: number];
}

export type CurveErrorCode =
  | 'curve.unknown'
  | 'curve.reserved'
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

const EXAMPLES = 'linear, hold, ease-in, ease-out, ease-in-out, bezier(0.16,1,0.3,1) ou speed(0.2,0.4)';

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

function curve(text: string, kind: MotionCurve['kind'], inside: (u: number) => number, turns: readonly CurveTurn[] = []): CurveParse {
  let min = 0;
  let max = 1;
  for (const turn of turns) {
    if (turn.value < min) min = turn.value;
    if (turn.value > max) max = turn.value;
  }
  return { ok: true, curve: { text, kind, at: between(inside), min, max, turns } };
}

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
  if ((SIMPLE_CURVES as readonly string[]).includes(text)) return curve(text, text as SimpleCurve, SIMPLE[text as SimpleCurve]);

  const open = text.indexOf('(');
  const name = open < 0 ? text : text.slice(0, open);
  if ((RESERVED_CURVES as readonly string[]).includes(name)) {
    return refuse('curve.reserved', `A curva «${name}» ainda não existe: o nome está reservado para uma entrega futura. Por enquanto, use ${EXAMPLES}.`);
  }
  if (name === 'cubic-bezier') {
    return refuse('curve.unknown', 'A forma do CSS não é aceita. Escreva bezier(x1,y1,x2,y2), sem espaços e com até 4 casas: bezier(0.16,1,0.3,1).');
  }
  if (name !== 'bezier' && name !== 'speed') {
    if (SPACE.test(name)) return refuse('curve.space', `A curva ${quoted(text)} tem espaço. Escreva sem espaços: ${EXAMPLES}.`);
    if ((SIMPLE_CURVES as readonly string[]).includes(name)) {
      return refuse('curve.arguments', `A curva «${name}» não leva números nem parênteses: escreva só ${name}.`);
    }
    return refuse('curve.unknown', `Curva desconhecida: ${quoted(text)}. Use ${EXAMPLES}, em minúsculas.`);
  }

  const shape = name === 'bezier' ? 'bezier(x1,y1,x2,y2)' : 'speed(a,b)';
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

  if (name === 'speed') {
    const [a, b] = numbers;
    if (!(a >= 0 && a <= b && b <= 1)) {
      return refuse('curve.range', `Em ${quoted(text)}, vale 0 ≤ a ≤ b ≤ 1: a é onde chega à velocidade máxima e b, onde começa a frear.`);
    }
    const parsed = curve(text, 'speed', (u) => speedAt(a, b, u));
    if (parsed.ok) parsed.curve.ramps = [a, 1 - b];
    return parsed;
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
  return curve(text, 'bezier', (u) => bezierAt(x, y, u), inside ? [] : bezierTurns(x, y));
}
