/**
 * Animated value: where a number is at each frame. Pure, and the same in every language (animation/fixtures/curves).
 * C# twin: `MotionTrack` (backend/src/ClipForge.Core/Motion/MotionTrack.cs).
 *
 * Written as an object whose KEY says what it is, so a new kind of source never changes an old document:
 * - `{ "value": 40 }`: fixed;
 * - `{ "points": [{ "frame": 0, "value": -300, "curve": "speed(0.2,0.4)" }, { "frame": 18, "value": 0 }] }`: points;
 * - `{ "link": "scene.progress", "to": [0, 880] }`: a source it follows (link.ts), in a document of the animation only;
 * - `{ "formula": … }`: reserved, refused.
 * Two modifiers go beside them: `repeat`, which repeats the points (repeat.ts), and `wobble`, which adds chance to the
 * value, fixed or not (wobble.ts). Without them nothing here changes.
 *
 * A point says when with one of: `frame`; `frame` with `"from": "end"` (0 is the last frame); `word`, the index of a
 * word of the transcript. The three become frames BEFORE order and duration are checked, because two words can start
 * on the same frame. Frames are local to whoever owns the value (a layer).
 *
 * A point says how much with `value`, or, in the progress along a path, with `node`: the id of a node of it (path.ts). «Be
 * at the bridge on this word» then survives a change of the drawing.
 */

import { fitCurve, parseCurve, type CurveErrorCode, type MotionCurve } from './curve.ts';
import { has, isIndex, isNotFinite, isObject, reportNotFinite, unknownKeys, type Fields, type Report } from './fields.ts';
import { clockFrame, LINK_KEYS, readLink, type LinkTiming, type OtherSource } from './link.ts';
import type { PatternErrorCode } from './pattern.ts';
import { readRepeat, repeatAt, type TrackRepeat } from './repeat.ts';
import { readWobble, wobbleAt, wobbleAxis, type TrackWobble } from './wobble.ts';

export const MAX_TRACK_POINTS = 64;
/** Far beyond any pixel, degree or factor; it keeps `b - a` finite. Each property has its own range on top of it. */
export const MAX_TRACK_VALUE = 1_000_000;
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
export type Track = (
  | { kind: 'fixed'; value: number }
  /** `linked`: the two points of a link to a clock, which may fall between frames and outside the time of the owner. */
  | { kind: 'points'; points: readonly TrackPoint[]; repeat?: TrackRepeat; linked?: true }
  /** Two points whose `frame` is a value of the source. */
  | { kind: 'link'; points: readonly TrackPoint[]; source?: OtherSource; follow?: { at(frame: number): number; way(frame: number): 1 | -1 } }
) & { wobble?: TrackWobble };

export type TrackErrorCode =
  | CurveErrorCode
  | 'number.not_finite'
  | 'track.type'
  | 'track.unknown_key'
  | 'track.reserved'
  | 'track.source'
  | 'track.count'
  | 'track.value'
  | 'track.node'
  | 'track.time'
  | 'track.word'
  | 'track.duration'
  | 'track.order'
  | 'track.repeat'
  | 'track.wobble'
  | 'track.link'
  | 'track.link_circle'
  | 'track.range'
  | PathErrorCode
  | PatternErrorCode;

/** Of a path (path.ts), which reports like a value does. */
export type PathErrorCode = 'path.type' | 'path.unknown_key' | 'path.count' | 'path.value' | 'path.handle' | 'path.id' | 'path.same_point';

/** Not mistakes: the video would not show what the text asks for. */
export type TrackWarningCode =
  | 'track.segment_short'
  | 'track.ramp_short'
  | 'track.stretch_short'
  | 'track.repeat_seam'
  | 'track.repeat_curve'
  | 'track.repeat_cut'
  | 'track.wobble_same_seed';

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
  /**
   * Value of a node, by id, for the progress along a path (path.ts); undefined when the path has no such node. Absent in
   * any other value (a point by node is an error); null when the path has an error of its own (it is not reported).
   */
  nodeAt?: ((id: string) => number | undefined) | null;
  /** Name of the property: x, y and the angle of one seed wobble each in its own way. Whoever reads values must say it. */
  prop?: string;
  /** Absent where nothing can be followed (Edição): a link is then refused. */
  link?: LinkTiming;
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
  link: 'Vínculo só existe num elemento da animação. Aqui use value ou points.',
  formula: 'Fórmula não é aceita: o lugar está reservado. Use value ou points.',
};
const TRACK_KEYS = [...SOURCES, 'repeat', 'wobble'];
const POINT_KEYS = ['frame', 'from', 'word', 'value', 'node', 'curve'];

const isValue = (value: unknown): value is number =>
  typeof value === 'number' && value >= -MAX_TRACK_VALUE && value <= MAX_TRACK_VALUE;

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
  const linked = has(input, 'link') && timing.link !== undefined;
  unknownKeys(input, linked ? [...TRACK_KEYS, ...LINK_KEYS] : TRACK_KEYS, '', report);
  for (const key of Object.keys(RESERVED)) if (has(input, key) && !(linked && key === 'link')) report('track.reserved', `/${key}`, RESERVED[key]);
  const sources = SOURCES.filter((key) => has(input, key));
  if (sources.length !== 1) {
    report('track.source', '', sources.length === 0
      ? 'Falta dizer o valor: use value (fixo), points (pontos no tempo) ou link (vínculo).'
      : `O valor só pode ter uma fonte, e tem ${sources.join(' e ')}. Escolha uma.`);
  }

  if (has(input, 'value')) checkValue(input.value, '/value', report);
  const link = linked ? readLink(input, report) : undefined;
  const points = has(input, 'points') ? readPoints(input.points, timing, report) : null;

  const wobble = has(input, 'wobble') ? readWobble(input.wobble, timing.prop ?? 'x', timing.durationFrames, report) : undefined;
  // A repetition is read only over good points: their frames are its length.
  const repeat = has(input, 'repeat') && issues.length === 0 ? readRepetition(input.repeat, points, sources[0], timing, report) : undefined;

  if (issues.length > 0) return { track: null, issues };
  // Good, but it needs the duration.
  if ((has(input, 'wobble') && !wobble) || (has(input, 'repeat') && !repeat)) return { track: null, issues };
  if (has(input, 'value')) return { track: { kind: 'fixed', value: input.value as number, ...(wobble && { wobble }) }, issues };
  if (link) {
    const { from, to, offset, curve, source } = link;
    const ends = (at: (value: number) => number): TrackPoint[] => [0, 1].map((i) => ({ frame: at(from[i]), value: to[i], curve }));
    if ('of' in source) {
      const other = timing.link!.other?.(source);
      const follow = other && { at: (frame: number) => other.at(frame - offset), way: (frame: number) => other.way(frame - offset) };
      return { track: { kind: 'link', points: ends((value) => value), source, ...(follow && { follow }), ...(wobble && { wobble }) }, issues };
    }
    const clock = timing.link!.clock?.(source.kind);
    return { track: { ...(clock ? { kind: 'points', linked: true, points: ends((share) => clockFrame(clock, share) + offset) } : { kind: 'link', points: ends((share) => share) }), ...(wobble && { wobble }) }, issues };
  }
  if (!points) return { track: null, issues };
  const fitted = points.map((point, i) => (i === points.length - 1 ? point : { ...point, curve: fitCurve(point.curve, points[i + 1].frame - point.frame) }));
  return { track: { kind: 'points', points: fitted, ...(repeat && { repeat }), ...(wobble && { wobble }) }, issues };
}

function readRepetition(input: unknown, points: readonly TrackPoint[] | null, source: string, timing: TrackTiming, report: Report): TrackRepeat | undefined {
  if (source !== 'points' || (points && points.length < 2)) {
    report('track.repeat', '/repeat', 'Só se repete um movimento: escreva dois pontos ou mais em points.');
    return undefined;
  }
  if (!points) return undefined;
  const [first, last] = [points[0], points[points.length - 1]];
  const repeat = readRepeat(input, last.frame - first.frame, timing.durationFrames === null ? null : timing.durationFrames - 1 - first.frame, report);
  if (!isObject(input)) return undefined;
  points.slice(0, -1).forEach(({ curve }, i) => {
    if (curve.kind === 'hold' && input.mode === 'ping-pong') {
      report('track.repeat', `/points/${i}/curve`, 'Em ping-pong a volta mostraria o salto de hold por um quadro só. Use restart, ou outra curva.');
    }
    if (curve.stretches && has(input, 'periodFrames')) {
      report('track.repeat', `/points/${i}/curve`, `As batidas de ${curve.text} caem em quadros inteiros, e periodFrames as tira de lá. Tire periodFrames e escreva os pontos no tempo certo.`);
    }
  });
  return repeat;
}

function checkValue(value: unknown, path: string, report: Report): void {
  if (isNotFinite(value)) reportNotFinite(path, report);
  else if (!isValue(value)) report('track.value', path, VALUE_MESSAGE);
}

/** null when a point has no frame, or no value because it cannot be told now. The list is only meaningful when nothing was reported. */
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
    const value = readAmount(point, path, timing, report);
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
    if (moment && curve && value !== undefined) points.push({ frame: moment.frame, value, curve });
  });
  return points.length === input.length ? points : null;
}

/** How much a point asks for; undefined after reporting, or when the path of its node is broken. */
function readAmount(point: Fields, path: string, timing: TrackTiming, report: Report): number | undefined {
  if (!has(point, 'node')) {
    checkValue(point.value, `${path}/value`, report);
    return isValue(point.value) ? point.value : undefined;
  }
  const { node } = point;
  const at = `${path}/node`;
  if (has(point, 'value')) report('track.node', at, 'Diga quanto com um só: value ou node.');
  else if (timing.nodeAt === undefined) report('track.node', at, 'node só existe no andamento de um caminho. Use value.');
  else if (typeof node !== 'string') report('track.node', at, 'node é o id de um nó do caminho.');
  else if (timing.nodeAt) {
    const value = timing.nodeAt(node);
    if (value !== undefined) return value;
    report('track.node', at, `O caminho não tem um nó com o id "${node}".`);
  }
  return undefined;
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
  const value = steadyAt(track, frame);
  return track.wobble ? value + wobbleAt(track.wobble, frame) : value;
}

/** Without the wobble. */
function steadyAt(track: Track, frame: number): number {
  if (track.kind === 'fixed') return track.value;
  if (track.kind === 'link') {
    if (!track.follow) throw new RangeError('trackAt: a link read without what it follows (TrackTiming.link)');
    return pointsAt(track.points, track.follow.at(frame));
  }
  const { points, repeat } = track;
  if (!repeat || frame <= points[0].frame) return pointsAt(points, frame);
  const { frame: place, pass } = repeatAt(repeat, frame - points[0].frame);
  const value = pointsAt(points, points[0].frame + place);
  return repeat.mode === 'add' ? value + pass * lapGain(points) : value;
}

/** How much farther each pass of `add` ends. */
const lapGain = (points: readonly TrackPoint[]) => points[points.length - 1].value - points[0].value;

function pointsAt(points: readonly TrackPoint[], frame: number): number {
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

/** Where the value turns back inside a segment, in time order, in the points as written: repeat and wobble are apart. */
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

/**
 * Whole frames where a check that samples has to look: every point, and the frames around each turn. A repeated or wobbling
 * value has too many of them: the two frames where it is lowest and highest while its owner is on screen. A link to another
 * layer has none of its own: it turns where that layer does.
 */
export function trackFrames(track: Track, durationFrames: number): number[] {
  if (track.kind === 'link') return [];
  if (track.wobble || (track.kind === 'points' && track.repeat)) {
    let [low, high] = [0, 0];
    let [min, max] = [trackAt(track, 0), trackAt(track, 0)];
    for (let frame = 1; frame < durationFrames; frame++) {
      const value = trackAt(track, frame);
      if (value < min) [low, min] = [frame, value];
      if (value > max) [high, max] = [frame, value];
    }
    return [low, high];
  }
  if (track.kind === 'fixed') return [];
  return [...track.points.flatMap(({ frame }) => (track.linked ? [Math.floor(frame), Math.ceil(frame)] : [frame])), ...trackTurns(track).flatMap(({ frame }) => [Math.floor(frame), Math.ceil(frame)])];
}

/** Lowest and highest value in continuous time. A wobble counts whole, although it seldom gets there. */
export function trackExtent(track: Track): { min: number; max: number } {
  let { min, max } = steadyExtent(track);
  if (track.wobble) {
    min = min - track.wobble.amount;
    max = max + track.wobble.amount;
  }
  return { min, max };
}

function steadyExtent(track: Track): { min: number; max: number } {
  const values = track.kind === 'fixed' ? [track.value] : [...track.points, ...trackTurns(track)].map((at) => at.value);
  let [min] = values;
  let max = min;
  for (const value of values) {
    if (value < min) min = value;
    if (value > max) max = value;
  }
  if (track.kind === 'points' && track.repeat?.mode === 'add') {
    const far = (track.repeat.passes - 1) * lapGain(track.points);
    if (far < 0) min = min + far;
    else max = max + far;
  }
  return { min, max };
}

/**
 * Real value outside the range of a property: refused with the number reached, never cut. A written value outside is
 * reported on the point; a curve that overshoots between two good values, on the curve, once; and what only the
 * repetition or the wobble takes out, on it.
 */
export function trackRangeIssues(track: Track, min: number, max: number): TrackIssue[] {
  const issues = pointRangeIssues(track, min, max);
  if (issues.length > 0) return issues;
  const farther = (path: string, what: string, reached: { min: number; max: number }, advice: string): TrackIssue[] =>
    reached.min < min - SLACK || reached.max > max + SLACK
      ? [{ code: 'track.range', path, message: `${what} leva o valor de ${reached.min.toFixed(4)} a ${reached.max.toFixed(4)}, fora de ${min} a ${max}. ${advice}` }]
      : [];
  if (track.kind === 'points' && track.repeat) {
    const added = farther('/repeat/mode', 'A soma das repetições', steadyExtent(track), 'Repita menos vezes; para girar sem parar, use restart de 0 a 360.');
    if (added.length > 0) return added;
  }
  return track.wobble ? farther('/wobble/amount', 'O tremor', trackExtent(track), 'Diminua amount ou afaste o valor do limite.') : [];
}

function pointRangeIssues(track: Track, min: number, max: number): TrackIssue[] {
  const outside = (value: number, slack: number) => value < min - slack || value > max + slack;
  const written = (path: string, value: number): TrackIssue[] =>
    outside(value, 0) ? [{ code: 'track.range', path, message: `O valor ${value} está fora de ${min} a ${max}.` }] : [];
  if (track.kind === 'fixed') return written('/value', track.value);

  const linked = track.kind === 'link' || track.linked;
  return track.points.flatMap((from, i) => {
    const issues = written(linked ? `/to/${i}` : `/points/${i}/value`, from.value);
    const to = track.points[i + 1];
    if (!to || outside(from.value, 0) || outside(to.value, 0)) return issues;
    const worst = trackTurns({ kind: 'points', points: [from, to] }).filter((turn) => outside(turn.value, SLACK))
      .sort((a, b) => excess(b.value) - excess(a.value))[0];
    if (worst) {
      issues.push({
        code: 'track.range',
        path: linked ? '/curve' : `/points/${i}/curve`,
        message: `A curva ${from.curve.text} leva o valor a ${worst.value.toFixed(4)}${linked ? '' : ` perto do quadro ${worst.frame.toFixed(1)}`}, fora de ${min} a ${max}. Use uma curva que não passe do ponto ou afaste os valores do limite.`,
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
 * for, and a segment between equal values does not move: neither is reported. Then what a repetition does badly.
 */
export function trackWarnings(track: Track): TrackIssue[] {
  if (track.kind !== 'points' || track.linked) return [];
  return [...segmentWarnings(track.points), ...(track.repeat ? repeatWarnings(track.points, track.repeat) : [])];
}

function repeatWarnings(points: readonly TrackPoint[], repeat: TrackRepeat): TrackIssue[] {
  const { mode, finish, pause } = repeat;
  const [first, last] = [points[0].value, points[points.length - 1].value];
  const warnings: TrackIssue[] = [];
  if (repeat.unfinished) {
    warnings.push({ code: 'track.repeat_cut', path: '/repeat/passes', message: 'As passadas pedidas não cabem no tempo da camada: a última é cortada. Alongue a camada ou peça menos.' });
  }
  if (mode === 'restart' && pause === 0 && repeat.passes > 1 && first !== last) {
    warnings.push({ code: 'track.repeat_seam', path: '/repeat/mode', message: `A cada volta o valor salta de ${last} para ${first}. Se o salto não se vê (giro de 360 graus, ou fora da tela), está certo; senão use ping-pong, uma pausa, ou termine no valor em que começou.` });
  }
  const mirrored = mode === 'ping-pong';
  if (mirrored || finish === 'fit' || finish === 'brake') {
    points.slice(0, -1).forEach(({ curve }, i) => {
      if (!curve.stretches || points[i + 1].value === points[i].value) return;
      warnings.push({ code: 'track.repeat_curve', path: `/points/${i}/curve`, message: mirrored
        ? `Na volta, ${curve.text} toca de trás para a frente: o balanço vem antes do movimento. Use restart, ou uma curva que não quica.`
        : `finish ${finish} estica a passada, e as batidas de ${curve.text} saem dos quadros inteiros. Use lap.` });
    });
  }
  return warnings;
}

function segmentWarnings(points: readonly TrackPoint[]): TrackIssue[] {
  return points.slice(0, -1).flatMap((from, i): TrackIssue[] => {
    const to = points[i + 1];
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

/** A wobbling value of a document: where it is written, and when its layer is on screen. */
export interface PlacedWobble {
  path: string;
  /** Who moves: two properties of one layer may share the seed. */
  owner: string;
  prop: string;
  start: number;
  /** Exclusive. */
  end: number;
  wobble: TrackWobble;
}

/** Layers on screen at the same time that wobble exactly alike: seldom wanted, and what a copied layer does. */
export function sameWobbles(values: readonly PlacedWobble[]): TrackIssue[] {
  return values.flatMap((one, i): TrackIssue[] => {
    const twin = values.slice(0, i).find((other) => other.owner !== one.owner && wobbleAxis(other.prop) === wobbleAxis(one.prop)
      && other.start < one.end && one.start < other.end
      && other.wobble.seed === one.wobble.seed && other.wobble.hz === one.wobble.hz && other.wobble.smooth === one.wobble.smooth);
    return twin ? [{ code: 'track.wobble_same_seed', path: `${one.path}/wobble/seed`, message: `Esta camada treme igual a ${twin.path}: as duas têm seed ${one.wobble.seed}. Se não é para tremerem juntas, use outro número.` }] : [];
  });
}

/** Half goes up, for negatives too. The one rounding to a pixel, once, at the end: the built-in ones differ by language. */
export function roundHalfUp(value: number): number {
  return Math.floor(value + 0.5);
}
