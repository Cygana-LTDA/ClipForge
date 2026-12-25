/**
 * Repetition of the points of an animated value (docs/index.html#animacao-documento). The movement is written once and its
 * CLOCK is repeated: the frame gives the pass and the place in it by a division, never by adding, so any frame is computed
 * alone. Everything is whole numbers until the last division, in the order written here: the C# twin (`MotionRepeat`) must
 * give the same bits (animation/fixtures/curves).
 *
 * `{ "mode": "ping-pong", "passes": 5, "pauseFrames": 4 }`, or `"finish"` in the place of `passes`: exactly one of the two.
 * The turn of a pass shows the start of the next one, once; the last frame of all shows the end.
 */
import { has, isIndex, isNotFinite, isObject, MAX_INDEX, readNumber, reportNotFinite, unknownKeys, type Fields, type Report } from './fields.ts';

/** From the start again; there and back; or on from where it ended (`add`). */
export const REPEAT_MODES = ['restart', 'ping-pong', 'add'] as const;
/**
 * How it ends without a count of passes: cut where it is; the last whole lap that fits, then still; slow down and stop at
 * the end of a lap; stretch or shrink the laps a little so that a whole number of them ends on the last frame. A lap of
 * `ping-pong` is there and back.
 */
export const REPEAT_FINISHES = ['cut', 'lap', 'brake', 'fit'] as const;
export type RepeatMode = (typeof REPEAT_MODES)[number];
export type RepeatFinish = (typeof REPEAT_FINISHES)[number];

/** Shortest brake: half a second. Less looks like a stop. */
const MIN_BRAKE_FRAMES = 15;
/** `periodFrames` has 4 decimals, so it is a whole number of these in a frame. */
const PERIOD_UNITS = 10000;
const KEYS = ['mode', 'passes', 'finish', 'pauseFrames', 'periodFrames'];

export interface TrackRepeat {
  mode: RepeatMode;
  finish?: RepeatFinish;
  /** Frames from the first to the last point, as written. */
  written: number;
  /** Clock units in a frame: 1, or PERIOD_UNITS with a `periodFrames`. The three lengths below are in them. */
  unit: number;
  length: number;
  pause: number;
  /** Where the clock stops for good; null when it is cut. */
  stop: number | null;
  /** Passes that begin while the owner is on screen. */
  passes: number;
  /** The passes asked for do not fit in the time of the owner. */
  unfinished: boolean;
  /** `fit` and `brake`: frames until the end, and how many of them are the brake (0 in `fit`). */
  pace?: { frames: number; brake: number };
}

/**
 * `written`: frames from the first to the last point. `frames`: from the first point to the last frame of the owner, null
 * when it is not known; undefined comes back then, and after any problem.
 */
export function readRepeat(input: unknown, written: number, frames: number | null, report: Report): TrackRepeat | undefined {
  const path = '/repeat';
  if (!isObject(input)) {
    report('track.type', path, 'repeat é um objeto: { "mode": "ping-pong", "passes": 5 }.');
    return undefined;
  }
  let problems = 0;
  const note: Report = (code, at, message) => {
    problems++;
    report(code, at, message);
  };
  unknownKeys(input, KEYS, path, note);
  const mode = REPEAT_MODES.find((name) => name === input.mode);
  if (!mode) note('track.repeat', `${path}/mode`, `mode diz como repete: ${REPEAT_MODES.join(', ')}.`);
  if (has(input, 'passes') === has(input, 'finish')) {
    note('track.repeat', path, `Diga como termina com um só: passes (quantas vezes) ou finish (${REPEAT_FINISHES.join(', ')}).`);
  }
  const finish = REPEAT_FINISHES.find((name) => name === input.finish);
  if (has(input, 'finish') && !finish) note('track.repeat', `${path}/finish`, `finish aceita ${REPEAT_FINISHES.join(', ')}.`);
  const asked = has(input, 'passes')
    ? readNumber(input, 'passes', path, (value) => isIndex(value) && value >= 1, 'track.repeat', 'passes é um número inteiro a partir de 1. Em ping-pong, a ida é uma e a volta é outra.', note)
    : undefined;
  const wait = has(input, 'pauseFrames')
    ? readNumber(input, 'pauseFrames', path, isIndex, 'track.repeat', 'pauseFrames é um número inteiro de quadros, a partir de 0.', note)
    : 0;
  const units = readPeriod(input, finish, note);
  if (problems > 0 || !mode || wait === undefined) return undefined;

  const unit = units === undefined ? 1 : PERIOD_UNITS;
  const length = units ?? written;
  const pause = wait * unit;
  const half = length + pause;
  const lap = mode === 'ping-pong' ? 2 * half : half;
  const repeat = { mode, written, unit, length, pause, unfinished: false, ...(finish && { finish }) };
  if (asked !== undefined) {
    const stop = asked * half - pause;
    const begun = frames === null ? asked : Math.min(asked, Math.floor((frames * unit) / half) + 1);
    return { ...repeat, stop, passes: begun, unfinished: frames !== null && stop > frames * unit };
  }
  if (frames === null) return undefined;
  const end = frames * unit;
  if (finish === 'cut') return { ...repeat, stop: null, passes: Math.floor(end / half) + 1 };

  const brakeRoom = finish === 'brake' ? MIN_BRAKE_FRAMES * unit : 0;
  const laps = finish === 'fit'
    ? Math.max(1, Math.floor((2 * (end + pause) + lap) / (2 * lap)))
    : Math.floor((2 * (end + pause) - brakeRoom) / (2 * lap));
  const stop = laps * lap - pause;
  // Twice the way still to go, because a steady brake travels at half the speed.
  const brake = finish === 'brake' ? 2 * (end - stop) : 0;
  if (laps < 1 || brake > end) {
    report('track.repeat', `${path}/finish`, `Não cabe uma volta inteira${finish === 'brake' ? ' e o freio' : ''} nos ${frames} quadros que sobram. Alongue a camada, encurte os pontos ou use cut.`);
    return undefined;
  }
  const passes = laps * (mode === 'ping-pong' ? 2 : 1);
  return { ...repeat, stop, passes, ...(finish !== 'lap' && { pace: { frames, brake } }) };
}

/** In units. Absent: the pass lasts what the points say. */
function readPeriod(input: Fields, finish: RepeatFinish | undefined, report: Report): number | undefined {
  if (!has(input, 'periodFrames')) return undefined;
  const { periodFrames: period } = input;
  const at = '/repeat/periodFrames';
  if (isNotFinite(period)) {
    reportNotFinite(at, report);
    return undefined;
  }
  const units = typeof period === 'number' && period >= 1 && period <= MAX_INDEX ? Math.floor(period * PERIOD_UNITS + 0.5) : 0;
  if (units === 0 || units / PERIOD_UNITS !== period) {
    report('track.repeat', at, 'periodFrames é quantos quadros dura cada passada, de 1 em diante e com até 4 casas. Para acompanhar música: 1800 dividido pelas batidas por minuto.');
    return undefined;
  }
  if (finish === 'fit' || finish === 'brake') {
    report('track.repeat', at, `periodFrames segura o ritmo e finish ${finish} o muda. Use um dos dois.`);
    return undefined;
  }
  return units;
}

/** `k`: frames since the first point, never negative. `frame` is a place between the points, counted from the first. */
export function repeatAt(repeat: TrackRepeat, k: number): { frame: number; pass: number } {
  const { mode, written, unit, length, pause, stop, passes, pace } = repeat;
  // The clock is time / scale, in units.
  let time = k * unit;
  let scale = 1;
  if (pace && pace.brake === 0) {
    time = k * stop!;
    scale = pace.frames;
  } else if (pace) {
    const { frames, brake } = pace;
    const from = frames - brake;
    const slow = Math.min(k, frames) - from;
    scale = 2 * brake;
    time = slow <= 0 ? scale * k : scale * from + scale * slow - slow * slow;
  }
  if (stop !== null && time >= stop * scale) {
    return { frame: mode === 'ping-pong' && Math.floor((stop + pause) / (length + pause)) % 2 === 0 ? 0 : written, pass: passes - 1 };
  }
  const half = (length + pause) * scale;
  const pass = Math.floor(time / half);
  const whole = length * scale;
  let gone = Math.min(time - pass * half, whole);
  if (mode === 'ping-pong' && pass % 2 === 1) gone = whole - gone;
  return { frame: (gone * written) / whole, pass };
}
