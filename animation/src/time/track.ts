/**
 * Animated value: where a number is at each frame. Pure, and the same in every language (animation/fixtures/curves).
 * C# twin: `MotionTrack` (backend/src/ClipForge.Core/Motion/MotionTrack.cs).
 *
 * Written as an object whose KEY says what it is, so a new kind of source never changes an old document:
 * - `{ "value": 40 }`: fixed;
 * - `{ "points": [{ "frame": 0, "value": -300, "curve": "speed(0.2,0.4)" }, { "frame": 18, "value": 0 }] }`: points;
 * - `{ "link": … }` and `{ "formula": … }`: reserved, refused. So are the modifiers `repeat` and `wobble`.
 *
 * A point says when with one of: `frame`; `frame` with `"from": "end"` (0 is the last frame); `word`, the index of a
 * word of the transcript. The three become frames BEFORE order and duration are checked, because two words can start
 * on the same frame. Frames are local to whoever owns the value (a layer).
 */

import { fitCurve, parseCurve, type CurveErrorCode, type MotionCurve } from './curve.ts';

export const MAX_TRACK_POINTS = 64;
/** Far beyond any pixel, degree or factor; it keeps `b - a` finite. Each property has its own range on top of it. */
export const MAX_TRACK_VALUE = 1_000_000;
/** Frames and word indexes are Int32 in C#. */
const MAX_INDEX = 2147483647;
/** Rounding noise accepted in a comparison with a limit. */
const SLACK = 1e-9;
/** A shaped segment needs this many frames for the shape to be seen, and a ramp of `speed` this many to be one. */
const MIN_SHAPED_FRAMES = 4;
const MIN_RAMP_FRAMES = 2;
/** A hop of `bounce` or a swing of `elastic` shorter than this has no frame that shows it away from the end. */
const MIN_STRETCH_FRAMES = 2;

export interface TrackPoint {
  frame: number;
  value: number;
  /** Shape of the way to the NEXT point, fitted to its frames; unused in the last one. */
  curve: MotionCurve;
}

/** Ready to be read: every point on a frame, in order. */
export type Track = { kind: 'fixed'; value: number } | { kind: 'points'; points: readonly TrackPoint[] };

export type TrackErrorCode =
  | CurveErrorCode
  | 'number.not_finite'
  | 'track.type'
  | 'track.unknown_key'
  | 'track.reserved'
  | 'track.source'
  | 'track.count'
  | 'track.value'
  | 'track.time'
  | 'track.word'
  | 'track.duration'
  | 'track.order'
  | 'track.range';

/** Not mistakes: the video would not show what the text asks for. */
export type TrackWarningCode = 'track.segment_short' | 'track.ramp_short' | 'track.stretch_short';

export interface TrackIssue {
  code: TrackErrorCode | TrackWarningCode;
  /** JSON Pointer inside the value; '' is the value itself. */
  path: string;
  /** In Portuguese. */
  message: string;
}

export interface TrackTiming {
  /**
   * Frames of the owner of the value: points go from 0 to durationFrames - 1. null when a validator does not know it
   * because of another error: what depends on it is then not reported.
   */
  durationFrames: number | null;
  /**
   * First frame of a transcript word, local to the owner; undefined when the word does not exist. Absent when there is
   * no narration (a point by word is an error); null when it cannot be told now (it is not reported).
   */
  wordFrame?: ((word: number) => number | undefined) | null;
}

/**
 * `wordFrame` of an owner that starts at `ownerStart`, from the words of the transcript on document frames. The
 * transcript says when, for the validator, the runtime and the lint alike.
 */
export function wordFrameFrom(words: readonly { index: number; startFrame: number }[], ownerStart: number): (word: number) => number | undefined {
  return (index) => {
    const word = words.find((candidate) => candidate.index === index);
    return word && word.startFrame - ownerStart;
  };
}

export interface TrackResult {
  /** null when there is an issue, or when a point has no frame yet because the timing is not known. */
  track: Track | null;
  /** Errors only; the warnings of a good track come from `trackWarnings`. */
  issues: TrackIssue[];
}

const SOURCES = ['value', 'points', 'link', 'formula'];
const RESERVED: Record<string, string> = {
  link: 'Vínculo com outra propriedade ainda não existe: o nome está reservado. Use value ou points.',
  formula: 'Fórmula não é aceita: o lugar está reservado. Use value ou points.',
  repeat: 'Repetição ainda não existe: o nome está reservado para uma entrega futura. Escreva os pontos.',
  wobble: 'Tremor ainda não existe: o nome está reservado para uma entrega futura.',
};
const TRACK_KEYS = [...SOURCES, 'repeat', 'wobble'];
const POINT_KEYS = ['frame', 'from', 'word', 'value', 'curve'];

type Fields = Record<string, unknown>;

const isObject = (value: unknown): value is Fields => typeof value === 'object' && value !== null && !Array.isArray(value);
const has = (fields: Fields, key: string) => Object.hasOwn(fields, key);
const isValue = (value: unknown): value is number =>
  typeof value === 'number' && value >= -MAX_TRACK_VALUE && value <= MAX_TRACK_VALUE;
const isIndex = (value: unknown): value is number => Number.isInteger(value) && (value as number) >= 0 && (value as number) <= MAX_INDEX;

const VALUE_MESSAGE = `Falta um número em value, entre -${MAX_TRACK_VALUE} e ${MAX_TRACK_VALUE}.`;

/**
 * Reads an animated value from parsed JSON and turns `word` and `from: "end"` into frames. Reports every problem at
 * once; nothing is repaired, sorted or cut.
 */
export function resolveTrack(input: unknown, timing: TrackTiming): TrackResult {
  if (timing.durationFrames !== null && (!isIndex(timing.durationFrames) || timing.durationFrames < 1)) {
    throw new RangeError(`resolveTrack: durationFrames must be a positive integer (got ${timing.durationFrames})`);
  }
  const issues: TrackIssue[] = [];
  const report = (code: TrackErrorCode, path: string, message: string) => void issues.push({ code, path, message });

  if (!isObject(input)) {
    report('track.type', '', 'O valor animado é um objeto: { "value": 0 } ou { "points": [ … ] }.');
    return { track: null, issues };
  }
  unknownKeys(input, TRACK_KEYS, '', report);
  for (const key of Object.keys(RESERVED)) if (has(input, key)) report('track.reserved', `/${key}`, RESERVED[key]);
  const sources = SOURCES.filter((key) => has(input, key));
  if (sources.length !== 1) {
    report('track.source', '', sources.length === 0
      ? 'Falta dizer o valor: use value (fixo) ou points (pontos no tempo).'
      : `O valor só pode ter uma fonte, e tem ${sources.join(' e ')}. Escolha uma.`);
  }

  if (has(input, 'value')) checkValue(input.value, '/value', report);
  const points = has(input, 'points') ? readPoints(input.points, timing, report) : null;

  if (issues.length > 0) return { track: null, issues };
  if (has(input, 'value')) return { track: { kind: 'fixed', value: input.value as number }, issues };
  if (!points) return { track: null, issues };
  const fitted = points.map((point, i) => (i === points.length - 1 ? point : { ...point, curve: fitCurve(point.curve, points[i + 1].frame - point.frame) }));
  return { track: { kind: 'points', points: fitted }, issues };
}

type Report = (code: TrackErrorCode, path: string, message: string) => void;

const isNotFinite = (value: unknown) => typeof value === 'number' && !Number.isFinite(value);

/** A literal such as 1e400, where a number is read: the code every other field of a document gives. */
function reportNotFinite(path: string, report: Report): void {
  report('number.not_finite', path, 'O número não cabe num double finito.');
}

function checkValue(value: unknown, path: string, report: Report): void {
  if (isNotFinite(value)) reportNotFinite(path, report);
  else if (!isValue(value)) report('track.value', path, VALUE_MESSAGE);
}

function unknownKeys(fields: Fields, allowed: readonly string[], path: string, report: Report): void {
  for (const key of Object.keys(fields)) {
    if (allowed.includes(key)) continue;
    const pointer = key.replaceAll('~', '~0').replaceAll('/', '~1');
    report('track.unknown_key', `${path}/${pointer}`, `A propriedade «${key}» não existe aqui. Use ${allowed.join(', ')}.`);
  }
}

/** null when a point has no frame. The list is only meaningful when nothing was reported. */
function readPoints(input: unknown, timing: TrackTiming, report: Report): TrackPoint[] | null {
  if (!Array.isArray(input)) {
    report('track.type', '/points', 'points é uma lista de pontos: [{ "frame": 0, "value": 0 }, … ].');
    return null;
  }
  if (input.length < 1 || input.length > MAX_TRACK_POINTS) {
    report('track.count', '/points', `A lista tem ${input.length} pontos; o aceito é de 1 a ${MAX_TRACK_POINTS}.`);
    return null;
  }
  const points: TrackPoint[] = [];
  // The previous point, only when its frame is known: a broken point must not make its neighbour look out of order.
  let before: Moment | undefined;
  input.forEach((point: unknown, index) => {
    const path = `/points/${index}`;
    if (!isObject(point)) {
      report('track.type', path, 'Cada ponto é um objeto: { "frame": 0, "value": 0, "curve": "ease-out" }.');
      before = undefined;
      return;
    }
    unknownKeys(point, POINT_KEYS, path, report);
    checkValue(point.value, `${path}/value`, report);
    const written = has(point, 'curve') ? point.curve : 'linear';
    let curve: MotionCurve | undefined;
    if (typeof written !== 'string') {
      report('track.type', `${path}/curve`, 'A curva é um texto, como "ease-out" ou "speed(0.2,0.4)".');
    } else {
      const parsed = parseCurve(written);
      if (parsed.ok) curve = parsed.curve;
      else report(parsed.error.code, `${path}/curve`, parsed.error.message);
    }

    const moment = readMoment(point, path, timing, report);
    if (moment && before && moment.frame <= before.frame) {
      report('track.order', moment.path, moment.frame === before.frame
        ? `${moment.label} e ${before.label} caem no mesmo quadro (${moment.frame}). Junte os dois ou afaste um; para saltar de um valor a outro, use a curva hold no ponto anterior.`
        : `${moment.label} (quadro ${moment.frame}) vem depois de ${before.label} (quadro ${before.frame}). Escreva os pontos na ordem do tempo.`);
    }
    before = moment;
    if (moment && curve) points.push({ frame: moment.frame, value: point.value as number, curve });
  });
  return points.length === input.length ? points : null;
}

interface Moment {
  frame: number;
  /** Pointer of the field that says when. */
  path: string;
  /** How a message names the point. */
  label: string;
}

function readMoment(point: Fields, path: string, timing: TrackTiming, report: Report): Moment | undefined {
  const byWord = has(point, 'word');
  if (byWord === has(point, 'frame')) {
    report('track.time', path, 'Diga quando com um só: frame (quadro) ou word (palavra).');
    return undefined;
  }
  if (has(point, 'from') && (byWord || point.from !== 'end')) {
    report('track.time', `${path}/from`, 'from só aceita "end", junto com frame: conta a partir do último quadro.');
    return undefined;
  }
  const key = byWord ? 'word' : 'frame';
  const written = point[key];
  const at = `${path}/${key}`;
  if (isNotFinite(written)) {
    reportNotFinite(at, report);
    return undefined;
  }
  if (!isIndex(written)) {
    report(byWord ? 'track.word' : 'track.time', at, `${key} é um número inteiro a partir de 0.`);
    return undefined;
  }
  const last = timing.durationFrames === null ? null : timing.durationFrames - 1;
  let frame: number | undefined;
  let label: string;
  if (byWord) {
    if (timing.wordFrame === null) return undefined;
    frame = timing.wordFrame?.(written);
    label = `A palavra ${written}`;
    if (frame === undefined) {
      report('track.word', at, timing.wordFrame
        ? `A palavra ${written} não existe na transcrição.`
        : 'Um ponto por palavra precisa de narração transcrita. Use frame.');
      return undefined;
    }
  } else if (has(point, 'from')) {
    if (last === null) return undefined;
    frame = last - written;
    label = `O ponto a ${written} quadros do fim`;
  } else {
    frame = written;
    label = `O ponto do quadro ${written}`;
  }
  if (last !== null && (frame < 0 || frame > last)) {
    report('track.duration', at, `${label} cai no quadro ${frame}, fora da duração (0 a ${last}).`);
  }
  return { frame, path: at, label };
}

/**
 * Value at a frame, whole or not. The first and the last value are held outside the points. No memory between calls:
 * any frame can be asked first.
 */
export function trackAt(track: Track, frame: number): number {
  if (!Number.isFinite(frame)) throw new RangeError(`trackAt: frame must be finite (got ${frame})`);
  if (track.kind === 'fixed') return track.value;
  const { points } = track;
  if (frame <= points[0].frame) return points[0].value;
  if (frame >= points[points.length - 1].frame) return points[points.length - 1].value;
  // Greatest i with points[i].frame <= frame: the frame of a point is u = 0 of ITS segment, which gives its value
  // exactly. As u = 1 of the segment before, a + (b - a) can miss b by one bit.
  let i = 0;
  let above = points.length - 1;
  while (above - i > 1) {
    const middle = Math.floor((i + above) / 2);
    if (points[middle].frame <= frame) i = middle;
    else above = middle;
  }
  const from = points[i];
  const to = points[i + 1];
  const u = (frame - from.frame) / (to.frame - from.frame);
  return from.value + (to.value - from.value) * from.curve.at(u);
}

export interface TrackTurn {
  /** Usually between two frames. */
  frame: number;
  value: number;
}

/** Where the value turns back inside a segment, in time order: what a check that samples frames has to look at too. */
export function trackTurns(track: Track): TrackTurn[] {
  if (track.kind === 'fixed') return [];
  return track.points.slice(0, -1).flatMap((from, i) => {
    const to = track.points[i + 1];
    if (to.value === from.value) return [];
    return from.curve.turns.map((turn) => ({
      frame: from.frame + (to.frame - from.frame) * turn.u,
      value: from.value + (to.value - from.value) * turn.value,
    }));
  });
}

/** Whole frames where a check that samples has to look: every point, and the frames around each turn. */
export function trackFrames(track: Track): number[] {
  if (track.kind === 'fixed') return [];
  return [...track.points.map((point) => point.frame), ...trackTurns(track).flatMap(({ frame }) => [Math.floor(frame), Math.ceil(frame)])];
}

/** Lowest and highest value in continuous time. */
export function trackExtent(track: Track): { min: number; max: number } {
  const values = track.kind === 'fixed' ? [track.value] : [...track.points, ...trackTurns(track)].map((at) => at.value);
  let [min] = values;
  let max = min;
  for (const value of values) {
    if (value < min) min = value;
    if (value > max) max = value;
  }
  return { min, max };
}

/**
 * Real value outside the range of a property: refused with the number reached, never cut. A written value outside is
 * reported on the point; a curve that overshoots between two good values, on the curve, once.
 */
export function trackRangeIssues(track: Track, min: number, max: number): TrackIssue[] {
  const outside = (value: number, slack: number) => value < min - slack || value > max + slack;
  const written = (path: string, value: number): TrackIssue[] =>
    outside(value, 0) ? [{ code: 'track.range', path, message: `O valor ${value} está fora de ${min} a ${max}.` }] : [];
  if (track.kind === 'fixed') return written('/value', track.value);

  return track.points.flatMap((from, i) => {
    const issues = written(`/points/${i}/value`, from.value);
    const to = track.points[i + 1];
    if (!to || outside(from.value, 0) || outside(to.value, 0)) return issues;
    const worst = trackTurns({ kind: 'points', points: [from, to] }).filter((turn) => outside(turn.value, SLACK))
      .sort((a, b) => excess(b.value) - excess(a.value))[0];
    if (worst) {
      issues.push({
        code: 'track.range',
        path: `/points/${i}/curve`,
        message: `A curva ${from.curve.text} leva o valor a ${worst.value.toFixed(4)} perto do quadro ${worst.frame.toFixed(1)}, fora de ${min} a ${max}. Use uma curva que não passe do ponto ou afaste os valores do limite.`,
      });
    }
    return issues;
  });

  function excess(value: number): number {
    return Math.max(min - value, value - max);
  }
}

/**
 * What a good track asks for and the video does not show: a curve in a segment of 1 to 3 frames, or a ramp of `speed` or a
 * hop of `bounce` or `elastic` shorter than 2 frames, which looks like a jump. One per segment. A ramp of zero was asked
 * for, and a segment between equal values does not move: neither is reported.
 */
export function trackWarnings(track: Track): TrackIssue[] {
  if (track.kind === 'fixed') return [];
  return track.points.slice(0, -1).flatMap((from, i): TrackIssue[] => {
    const to = track.points[i + 1];
    const { curve } = from;
    if (to.value === from.value || curve.kind === 'linear' || curve.kind === 'hold') return [];
    const frames = to.frame - from.frame;
    const path = `/points/${i}/curve`;
    if (frames < MIN_SHAPED_FRAMES) {
      return [{ code: 'track.segment_short', path, message: `O trecho tem ${frames} quadro(s): a curva ${curve.text} não chega a ser vista. Alongue para ${MIN_SHAPED_FRAMES} ou mais, ou use linear.` }];
    }
    const { stretches = [] } = curve;
    const lengths = stretches.map((end, n) => (end - (n === 0 ? 0 : stretches[n - 1])) * frames);
    const least = Math.min(...lengths);
    if (least < MIN_STRETCH_FRAMES - SLACK) {
      return [{ code: 'track.stretch_short', path, message: `Em ${curve.text}, a parte ${lengths.indexOf(least) + 1} de ${lengths.length} dura ${least.toFixed(0)} quadro(s) dos ${frames} do trecho: não chega a ser vista. Alongue o trecho ou peça menos.` }];
    }
    const short = (curve.ramps ?? []).map((share) => share * frames).filter((ramp) => ramp > 0 && ramp < MIN_RAMP_FRAMES - SLACK);
    if (short.length === 0) return [];
    return [{ code: 'track.ramp_short', path, message: `Em ${curve.text}, uma rampa dura ${Math.min(...short).toFixed(1)} quadro(s) dos ${frames} do trecho: abaixo de ${MIN_RAMP_FRAMES}, parece um salto. Alongue o trecho ou a rampa.` }];
  });
}

/** Half goes up, for negatives too. The one rounding to a pixel, once, at the end: the built-in ones differ by language. */
export function roundHalfUp(value: number): number {
  return Math.floor(value + 0.5);
}
