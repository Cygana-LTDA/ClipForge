/**
 * Wobble of an animated value (docs/index.html#animacao-documento): chance that anyone can repeat. Points drawn from a seed,
 * joined by a cubic B-spline, which is an average of them: it never goes past `amount`, has no beat and does not repeat.
 * Any frame is computed alone. The C# twin (`MotionWobble`) gives the same bits: whole numbers below 2^53 for the draw, then
 * only + - * / in the order written here (animation/fixtures/curves). Once a video used it, the arithmetic is frozen: that is
 * the `v1` of the key.
 *
 * `{ "amount": 6, "hz": 0.5, "smooth": 0.8, "seed": 7 }`. The seed is written in the document and never comes from the id of
 * the layer. Two layers with the same seed wobble together, which is how to ask for it.
 */
import { isIndex, isObject, readNumber, has, unknownKeys, type Report } from './fields.ts';
import { random } from './random.ts';

/** Frames per second of every document; `hz` is the only number here that is not in frames. */
const FPS = 30;
/** Above this, 30 frames a second show something else, slower. */
export const MAX_WOBBLE_HZ = 3.5;
const MIN_WOBBLE_HZ = 0.05;
/** Points drawn for each `hz`: the eye then counts about `hz` swings a second. */
const POINTS_PER_SWING = 4;
/** A quarter of a second to begin and to end, less in a short layer. */
const FADE_FRAMES = 8;
const MIN_LOOP_POINTS = 3;
const KEYS = ['amount', 'hz', 'smooth', 'seed', 'loopFrames'];

const PRIME = 67108859;
const STEP = 15485863;
const FIRST = 12345701;
const SECOND = 33554393;
const TWO_POW_32 = 4294967296;

export interface TrackWobble {
  amount: number;
  hz: number;
  smooth: number;
  seed: number;
  /** Start of the draw: the seed and the axis. */
  base: number;
  /** Points per thousand seconds, a whole number. */
  rate: number;
  /** Last frame of the owner: still at 0 there and at frame 0. */
  last: number;
  /** Closed in this many frames, with this many points, and then no stop at the ends. */
  loop?: { frames: number; points: number };
}

/** The letter of a property in the key of the draw, so that x, y and the angle of one seed are not the same movement. */
export function wobbleAxis(prop: string): string {
  return prop === 'rotation' ? 'r' : prop;
}

export function readWobble(input: unknown, prop: string, durationFrames: number | null, report: Report): TrackWobble | undefined {
  const path = '/wobble';
  if (!isObject(input)) {
    report('track.type', path, 'wobble é um objeto: { "amount": 6, "hz": 0.5, "smooth": 0.8, "seed": 7 }.');
    return undefined;
  }
  let problems = 0;
  const note: Report = (code, at, message) => {
    problems++;
    report(code, at, message);
  };
  unknownKeys(input, KEYS, path, note);
  const amount = readNumber(input, 'amount', path, (value) => value > 0 && value <= 1_000_000, 'track.wobble', 'amount é o máximo que o valor se afasta, para cada lado: um número maior que 0.', note);
  const hz = readNumber(input, 'hz', path, (value) => value >= MIN_WOBBLE_HZ && value <= MAX_WOBBLE_HZ, 'track.wobble', `hz é quantas vezes por segundo ele vai e volta, de ${MIN_WOBBLE_HZ} a ${MAX_WOBBLE_HZ}. Acima disso, 30 quadros por segundo não mostram.`, note);
  const smooth = readNumber(input, 'smooth', path, (value) => value >= 0 && value <= 1, 'track.wobble', 'smooth vai de 0 (seco) a 1 (macio).', note);
  const seed = readNumber(input, 'seed', path, isIndex, 'track.wobble', 'seed é um número inteiro a partir de 0. O mesmo número dá sempre o mesmo tremor; camadas diferentes pedem números diferentes.', note);
  const loopFrames = has(input, 'loopFrames')
    ? readNumber(input, 'loopFrames', path, (value) => isIndex(value) && value >= 1, 'track.wobble', 'loopFrames é em quantos quadros o tremor fecha a volta: um número inteiro a partir de 1.', note)
    : undefined;
  if (problems > 0 || amount === undefined || hz === undefined || smooth === undefined || seed === undefined) return undefined;

  const rate = Math.floor(POINTS_PER_SWING * hz * 1000 + 0.5);
  const base = (random(`wobble:v1:${seed}:${wobbleAxis(prop)}`) * TWO_POW_32) % PRIME;
  const wobble = { amount, hz, smooth, seed, base, rate };
  if (loopFrames !== undefined) {
    const points = Math.floor((rate * loopFrames) / (FPS * 1000) + 0.5);
    if (points < MIN_LOOP_POINTS) {
      report('track.wobble', `${path}/loopFrames`, `Em ${loopFrames} quadros a ${hz} vezes por segundo não cabe uma volta. Aumente loopFrames ou hz.`);
      return undefined;
    }
    return { ...wobble, last: 0, loop: { frames: loopFrames, points } };
  }
  return durationFrames === null ? undefined : { ...wobble, last: durationFrames - 1 };
}

/** The n-th point drawn, from -1 to 1. Whole numbers below 2^53 all the way, equal in double and in 64 bits. */
function point(base: number, n: number): number {
  let x = (base + n * STEP) % PRIME;
  x = (((x * x) % PRIME) * x + FIRST) % PRIME;
  x = (((x * x) % PRIME) * x + SECOND) % PRIME;
  return (x / PRIME) * 2 - 1;
}

/** The movement alone, from -1 to 1, without the stop at the ends. */
export function wobbleNoise({ base, rate, smooth, loop }: Pick<TrackWobble, 'base' | 'rate' | 'smooth' | 'loop'>, frame: number): number {
  const whole = loop ? loop.frames : FPS * 1000;
  const time = loop ? (frame - Math.floor(frame / whole) * whole) * loop.points : frame * rate;
  const i = Math.floor(time / whole);
  const u = (time - i * whole) / whole;
  const at = (n: number) => point(base, loop ? n % loop.points : n);
  const [p0, p1, p2, p3] = [at(i), at(i + 1), at(i + 2), at(i + 3)];
  const v = 1 - u;
  const soft = (v * v * v * p0 + (3 * u * u * u - 6 * u * u + 4) * p1 + (-3 * u * u * u + 3 * u * u + 3 * u + 1) * p2 + u * u * u * p3) / 6;
  const s = u * u * (3 - 2 * u);
  const dry = p1 * (1 - s) + p2 * s;
  return (1 - smooth) * dry + smooth * soft;
}

const ramp = (share: number): number => (share >= 1 ? 1 : share * share * (3 - 2 * share));

/** What the wobble adds to the value at a frame of the owner. */
export function wobbleAt(wobble: TrackWobble, frame: number): number {
  const { amount, last, loop } = wobble;
  if (loop) return amount * wobbleNoise(wobble, frame);
  if (frame <= 0 || frame >= last) return 0;
  const fade = Math.max(1, Math.min(FADE_FRAMES, Math.floor(last / 3)));
  return amount * (ramp(frame / fade) * ramp((last - frame) / fade)) * wobbleNoise(wobble, frame);
}
