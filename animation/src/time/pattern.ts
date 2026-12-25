/**
 * Pattern: one drawing repeated by a rule (docs/index.html#animacao-padrao). Pure, and the same in every language
 * (animation/fixtures/patterns). C# twin: `MotionPattern` (backend/src/ClipForge.Core/Motion/MotionPattern.cs).
 *
 *     { "count": 12, "seed": 7,
 *       "place": { "kind": "grid", "columns": 4, "gapX": 200, "gapY": 200, "center": { "x": 540, "y": 960 } },
 *       "time": { "kind": "delay", "frames": 24, "order": "center" },
 *       "vary": { "x": 10, "y": 10, "scale": 0.1, "rotation": 8, "delay": 3 },
 *       "except": [{ "index": 4, "hidden": true }] }
 *
 * Any copy at any frame is computed alone. Chance is drawn by a key (seed, index, what varies), never from a queue: one
 * more copy changes no draw of the others. The seed is written in the document and never comes from the id of the layer.
 *
 * Copies are painted in the order of their index. Once a video used it the arithmetic is frozen: that is the `v1` of the key.
 */

import { has, isIndex, isNotFinite, isObject, reportNotFinite, type Fields, type Report } from './fields.ts';
import { distance, MAX_PATH_COORDINATE, pathAt, pathHeading, resolvePath, type MotionPath, type PathPoint } from './path.ts';
import { random } from './random.ts';
import type { PathErrorCode, TrackIssue } from './track.ts';

export const PLACE_KINDS = ['line', 'grid', 'circle', 'scatter', 'path'] as const;
/** `delay`: a copy has not come in yet. `phase`: all of them are there, each at another point of a cycle. */
export const TIME_KINDS = ['together', 'delay', 'phase'] as const;
export const PATTERN_ORDERS = ['forward', 'reverse', 'center', 'edges', 'random'] as const;
export type PatternOrder = (typeof PATTERN_ORDERS)[number];

/** Copies of one rule. A technical limit, measured (docs/index.html#animacao-padrao). */
export const MAX_COPIES = 120;
const MAX_FRAMES = 5400;
export const MIN_COPY_SCALE = 0.05;
export const MAX_COPY_SCALE = 4;
/** With more, two neighbours of the scatter could swap places and pile up. */
const MAX_JITTER = 0.25;
/** The R2 sequence: every new point falls in the emptiest place, and the ones before it stay. */
const SCATTER_X = 0.7548776662466927;
const SCATTER_Y = 0.5698402909980532;
/** Copies closer than this to the same distance come in together: below it is only the last bit of a square root. */
const SAME_DISTANCE = 0.000001;
/** Pixels before and after a copy from which a path says where it goes. */
const TURN_REACH = 30;

const KEYS = ['count', 'seed', 'place', 'time', 'vary', 'except'];
const VARY_KEYS = ['x', 'y', 'scale', 'rotation', 'delay'] as const;
const EXCEPT_KEYS = ['index', 'x', 'y', 'scale', 'rotation', 'delay', 'hidden'];
const PLACE_KEYS = {
  line: ['kind', 'from', 'to'],
  grid: ['kind', 'columns', 'gapX', 'gapY', 'center'],
  circle: ['kind', 'center', 'radius', 'start', 'arc', 'turn'],
  scatter: ['kind', 'area', 'jitter'],
  path: ['kind', 'path', 'turn'],
} as const;
const TIME_KEYS = { together: ['kind'], delay: ['kind', 'frames', 'order'], phase: ['kind', 'cycle', 'from', 'frames', 'order'] } as const;

export type PatternErrorCode = 'pattern.type' | 'pattern.unknown_key' | 'pattern.count' | 'pattern.value' | 'pattern.place' | 'pattern.time' | 'pattern.except';

type Place =
  | { kind: 'line'; from: PathPoint; to: PathPoint }
  | { kind: 'grid'; columns: number; gapX: number; gapY: number; center: PathPoint }
  | { kind: 'circle'; center: PathPoint; radius: number; start: number; arc: number; turn: boolean }
  | { kind: 'scatter'; area: { x: number; y: number; width: number; height: number }; jitter: number }
  | { kind: 'path'; path: MotionPath; turn: boolean };
type Time = { kind: 'together' } | { kind: 'delay'; frames: number; order: PatternOrder } | { kind: 'phase'; cycle: number; from: number; frames: number; order: PatternOrder };
type Vary = Record<(typeof VARY_KEYS)[number], number>;

/** Where and how one copy is drawn. */
export interface PatternCopy {
  index: number;
  /** Of the point of the drawing that is put there, in pixels of the document. */
  x: number;
  y: number;
  scale: number;
  /** Degrees, clockwise. */
  rotation: number;
  /** Frames behind the drawing. */
  delay: number;
  hidden: boolean;
}

export interface MotionPattern {
  copies: readonly PatternCopy[];
  /** The frames of the drawing that `phase` repeats: `frames` of them, starting at `from`. */
  cycle?: { from: number; frames: number };
}

export interface PatternResult {
  /** null when there is an issue. */
  pattern: MotionPattern | null;
  issues: TrackIssue[];
}

/** Reads a rule from parsed JSON. Reports every problem at once; nothing is repaired. */
export function resolvePattern(input: unknown): PatternResult {
  const issues: TrackIssue[] = [];
  const report: Report = (code, path, message) => void issues.push({ code, path, message });
  if (!isObject(input)) {
    report('pattern.type', '', 'A regra é um objeto: { "count": 12, "seed": 7, "place": { … }, "time": { … } }.');
    return { pattern: null, issues };
  }
  unknown(input, KEYS, '', report);
  const count = number(input, 'count', '', (value) => isIndex(value) && value >= 1 && value <= MAX_COPIES, `count é quantas cópias: um número inteiro de 1 a ${MAX_COPIES}.`, report, 'pattern.count');
  const seed = number(input, 'seed', '', isIndex, 'seed é um número inteiro a partir de 0. O mesmo número dá sempre o mesmo desenho.', report);
  const place = readPlace(input.place, count, report);
  const time = readTime(input.time, place, report);
  const vary = readVary(input.vary, has(input, 'vary'), report);
  const except = readExcept(input.except, has(input, 'except'), count, report);
  if (issues.length > 0 || count === undefined || seed === undefined || !place || !time) return { pattern: null, issues };
  return { pattern: { copies: copies(count, seed, place, time, vary, except), ...(time.kind === 'phase' && { cycle: { from: time.from, frames: time.cycle } }) }, issues };
}

/**
 * The frame of the drawing that a copy shows at a frame of it; null while the copy has not come in. A phase goes round the
 * cycle from the first frame.
 */
export function copyFrame({ cycle }: Pick<MotionPattern, 'cycle'>, copy: Pick<PatternCopy, 'delay'>, frame: number): number | null {
  const own = frame - copy.delay;
  if (cycle) return frame < 0 ? null : cycle.from + own - cycle.frames * Math.floor(own / cycle.frames);
  return own < 0 ? null : own;
}

/** Whole frames and copies: half always goes up, in every language. */
const round = (value: number) => Math.floor(value + 0.5);
const fraction = (value: number) => value - Math.floor(value);

function copies(count: number, seed: number, place: Place, time: Time, vary: Vary, except: ReadonlyMap<number, Partial<PatternCopy>>): PatternCopy[] {
  const draw = (i: number, what: string) => random(`pattern:v1:${seed}:${i}:${what}`);
  /** From -1 to 1. */
  const either = (i: number, what: string) => 2 * draw(i, what) - 1;
  const places = Array.from({ length: count }, (_, i) => placeAt(place, i, count, seed));
  const ranks = time.kind === 'together' ? places.map(() => 0) : ranksOf(time.order, place, places, (i) => draw(i, 'order'));
  // In a phase the last copy stops one step before the first one, or both would show the same frame of the cycle.
  const reach = time.kind === 'together' ? 0 : time.kind === 'delay' ? time.frames : (time.frames * (count - 1)) / count;
  return places.map(({ x, y, rotation }, i) => {
    const late = round(reach * ranks[i]) + round(vary.delay * either(i, 'delay'));
    return {
      index: i,
      x: x + vary.x * either(i, 'x'),
      y: y + vary.y * either(i, 'y'),
      scale: 1 + vary.scale * either(i, 'scale'),
      rotation: rotation + vary.rotation * either(i, 'rotation'),
      delay: Math.max(0, late),
      hidden: false,
      ...except.get(i),
    };
  });
}

function placeAt(place: Place, i: number, count: number, seed: number): PathPoint & { rotation: number } {
  /** The first at 0 and the last at 1; one alone in the middle. */
  const along = count === 1 ? 0.5 : i / (count - 1);
  switch (place.kind) {
    case 'line':
      return { x: place.from.x + (place.to.x - place.from.x) * along, y: place.from.y + (place.to.y - place.from.y) * along, rotation: 0 };
    case 'grid': {
      const { columns, gapX, gapY, center } = place;
      const row = Math.floor(i / columns);
      const rows = Math.floor((count - 1) / columns) + 1;
      return { x: center.x + (i - row * columns - (columns - 1) / 2) * gapX, y: center.y + (row - (rows - 1) / 2) * gapY, rotation: 0 };
    }
    case 'circle': {
      // In a whole turn the last copy would fall on the first one.
      const share = place.arc === 360 || place.arc === -360 ? i / count : count === 1 ? 0 : along;
      const turned = place.arc * share;
      const angle = ((place.start + turned) * Math.PI) / 180;
      return { x: place.center.x + place.radius * Math.cos(angle), y: place.center.y + place.radius * Math.sin(angle), rotation: place.turn ? turned : 0 };
    }
    case 'scatter': {
      const { area, jitter } = place;
      const at = (what: 'x' | 'y', step: number) => fraction(random(`pattern:v1:${seed}:${what}`) + i * step + jitter * (random(`pattern:v1:${seed}:${i}:scatter-${what}`) - 0.5));
      return { x: area.x + area.width * at('x', SCATTER_X), y: area.y + area.height * at('y', SCATTER_Y), rotation: 0 };
    }
    case 'path': {
      const { path, turn } = place;
      const length = path.total * (path.closed ? i / count : along);
      const heading = turn ? pathHeading(path, length, TURN_REACH) : { x: 1, y: 0 };
      return { ...pathAt(path, length), rotation: (Math.atan2(heading.y, heading.x) * 180) / Math.PI };
    }
  }
}

/** When each copy comes, from 0 (first) to 1 (last). */
function ranksOf(order: PatternOrder, place: Place, places: readonly PathPoint[], draw: (i: number) => number): number[] {
  const last = places.length - 1;
  if (last === 0) return [0];
  if (order === 'random') {
    const line = places.map((_, i) => ({ i, at: draw(i) })).sort((a, b) => a.at - b.at || a.i - b.i);
    const ranks = places.map(() => 0);
    line.forEach(({ i }, k) => void (ranks[i] = k / last));
    return ranks;
  }
  if (order === 'forward' || order === 'reverse') return places.map((_, i) => (order === 'forward' ? i : last - i) / last);
  const middle = place.kind === 'grid' ? place.center : place.kind === 'scatter' ? { x: place.area.x + place.area.width / 2, y: place.area.y + place.area.height / 2 } : null;
  // In a row, how many copies away from the middle one: the length of the row does not count.
  const away = places.map((at, i) => (middle ? distance(at, middle) : Math.abs(i - last / 2)));
  const [near, far] = [Math.min(...away), Math.max(...away)];
  if (far - near < SAME_DISTANCE) return places.map(() => 0);
  return away.map((value) => (order === 'center' ? (value - near) / (far - near) : 1 - (value - near) / (far - near)));
}

function readPlace(input: unknown, count: number | undefined, report: Report): Place | undefined {
  const path = '/place';
  const kind = kindOf(input, PLACE_KINDS, path, 'pattern.place', 'place diz onde ficam as cópias', report);
  if (!kind) return undefined;
  const place = input as Fields;
  unknown(place, PLACE_KEYS[kind], path, report);
  const size = (key: string, what: string) => number(place, key, path, (value) => value >= -MAX_PATH_COORDINATE && value <= MAX_PATH_COORDINATE, `${key} é ${what}, em pixels: um número de -${MAX_PATH_COORDINATE} a ${MAX_PATH_COORDINATE}.`, report);
  switch (kind) {
    case 'line': {
      const [from, to] = [point(place.from, `${path}/from`, report), point(place.to, `${path}/to`, report)];
      return from && to && { kind, from, to };
    }
    case 'grid': {
      const columns = number(place, 'columns', path, (value) => isIndex(value) && value >= 1 && value <= (count ?? MAX_COPIES), 'columns é quantas cópias por linha: um número inteiro de 1 até count.', report, 'pattern.place');
      const [gapX, gapY] = [size('gapX', 'a distância entre duas colunas'), size('gapY', 'a distância entre duas linhas')];
      const center = point(place.center, `${path}/center`, report);
      return columns === undefined || gapX === undefined || gapY === undefined || !center ? undefined : { kind, columns, gapX, gapY, center };
    }
    case 'circle': {
      const center = point(place.center, `${path}/center`, report);
      const radius = number(place, 'radius', path, (value) => value > 0 && value <= MAX_PATH_COORDINATE, `radius é o raio, em pixels: um número acima de 0 e até ${MAX_PATH_COORDINATE}.`, report);
      const degrees = (key: string, what: string) => number(place, key, path, (value) => value >= -360 && value <= 360, `${key} é ${what}, em graus: de -360 a 360.`, report);
      const start = degrees('start', 'onde fica a primeira cópia (0 à direita, 90 embaixo, -90 no alto)');
      const arc = has(place, 'arc') ? degrees('arc', 'quanto do círculo as cópias ocupam') : 360;
      if (arc === 0) report('pattern.place', `${path}/arc`, 'Com arc 0 todas as cópias ficam no mesmo lugar.');
      const turn = flag(place, 'turn', path, 'turn é true (cada cópia vira junto com o círculo) ou false.', report);
      return !center || radius === undefined || start === undefined || arc === undefined ? undefined : { kind, center, radius, start, arc, turn };
    }
    case 'scatter': {
      const at = `${path}/area`;
      if (!isObject(place.area)) report('pattern.type', at, 'area é a parte da tela onde elas se espalham: { "x": 90, "y": 300, "width": 900, "height": 1200 }.');
      const area = isObject(place.area) ? place.area : null;
      if (area) unknown(area, ['x', 'y', 'width', 'height'], at, report);
      const corner = area && point(area, at, report);
      const side = (key: string) => area && number(area, key, at, (value) => value > 0 && value <= MAX_PATH_COORDINATE, `${key} é uma medida em pixels, acima de 0 e até ${MAX_PATH_COORDINATE}.`, report);
      const [width, height] = [side('width'), side('height')];
      const jitter = number(place, 'jitter', path, (value) => value >= 0 && value <= MAX_JITTER, `jitter é quanto cada cópia foge do lugar certo, em partes da área: de 0 a ${MAX_JITTER}. Comum: 0.05.`, report);
      return corner && width && height && jitter !== undefined ? { kind, area: { ...corner, width, height }, jitter } : undefined;
    }
    case 'path': {
      const { path: line, issues } = resolvePath(place.path);
      for (const issue of issues) report(issue.code as PathErrorCode, `${path}/path${issue.path}`, issue.message);
      const turn = flag(place, 'turn', path, 'turn é true (cada cópia aponta para onde a linha vai) ou false.', report);
      return line ? { kind, path: line, turn } : undefined;
    }
  }
}

function readTime(input: unknown, place: Place | undefined, report: Report): Time | undefined {
  const path = '/time';
  const kind = kindOf(input, TIME_KINDS, path, 'pattern.time', 'time diz quando cada cópia se mexe', report);
  if (!kind) return undefined;
  const time = input as Fields;
  unknown(time, TIME_KEYS[kind], path, report);
  if (kind === 'together') return { kind };
  const order = PATTERN_ORDERS.find((name) => name === time.order);
  if (!order) report('pattern.time', `${path}/order`, `order diz quem vem primeiro: ${PATTERN_ORDERS.join(', ')}.`);
  if (place?.kind === 'circle' && Math.abs(place.arc) === 360 && (order === 'center' || order === 'edges')) {
    report('pattern.time', `${path}/order`, `No círculo inteiro todas as cópias estão à mesma distância do centro: ${order} não diz quem vem primeiro. Use forward, reverse ou random.`);
  }
  const frames = number(time, 'frames', path, (value) => isIndex(value) && value <= MAX_FRAMES, `frames é quantos quadros vão da primeira à última cópia: um número inteiro de 0 a ${MAX_FRAMES}.`, report, 'pattern.time');
  if (kind === 'delay') return order && frames !== undefined ? { kind, frames, order } : undefined;
  const cycle = number(time, 'cycle', path, (value) => isIndex(value) && value >= 2 && value <= MAX_FRAMES, `cycle é quantos quadros dura uma volta do movimento da camada: um número inteiro de 2 a ${MAX_FRAMES}.`, report, 'pattern.time');
  // So that a cycle may leave out the entrance of the drawing.
  const from = has(time, 'from') ? number(time, 'from', path, (value) => isIndex(value) && value <= MAX_FRAMES, `from é o quadro da camada onde a volta começa: um número inteiro de 0 a ${MAX_FRAMES}.`, report, 'pattern.time') : 0;
  return order && frames !== undefined && cycle !== undefined && from !== undefined ? { kind, cycle, from, frames, order } : undefined;
}

function readVary(input: unknown, written: boolean, report: Report): Vary {
  const none: Vary = { x: 0, y: 0, scale: 0, rotation: 0, delay: 0 };
  if (!written) return none;
  if (!isObject(input)) {
    report('pattern.type', '/vary', 'vary é quanto cada cópia foge da regra, para cada lado: { "x": 10, "scale": 0.1 }.');
    return none;
  }
  unknown(input, VARY_KEYS, '/vary', report);
  const most: Vary = { x: MAX_PATH_COORDINATE, y: MAX_PATH_COORDINATE, scale: 0.9, rotation: 180, delay: MAX_FRAMES };
  for (const key of VARY_KEYS) {
    if (!has(input, key)) continue;
    const whole = key === 'delay';
    none[key] = number(input, key, '/vary', (value) => value >= 0 && value <= most[key] && (!whole || isIndex(value)), `${key} é o máximo que a cópia foge, para cada lado: ${whole ? 'um número inteiro ' : ''}de 0 a ${most[key]}.`, report) ?? 0;
  }
  return none;
}

/** By index; what the document writes wins over the rule. */
function readExcept(input: unknown, written: boolean, count: number | undefined, report: Report): ReadonlyMap<number, Partial<PatternCopy>> {
  const found = new Map<number, Partial<PatternCopy>>();
  if (!written) return found;
  if (!Array.isArray(input)) {
    report('pattern.type', '/except', 'except é uma lista de cópias diferentes: [{ "index": 4, "hidden": true }].');
    return found;
  }
  input.forEach((item: unknown, k) => {
    const path = `/except/${k}`;
    if (!isObject(item)) {
      report('pattern.type', path, 'Cada exceção é um objeto: { "index": 4, "hidden": true }.');
      return;
    }
    unknown(item, EXCEPT_KEYS, path, report);
    const index = number(item, 'index', path, (value) => isIndex(value) && value < (count ?? MAX_COPIES), 'index é a cópia que muda: um número inteiro, de 0 até count menos 1.', report, 'pattern.except');
    if (index !== undefined && found.has(index)) report('pattern.except', `${path}/index`, `A cópia ${index} já tem uma exceção: junte as duas.`);
    if (Object.keys(item).length < 2) report('pattern.except', path, 'Esta exceção não muda nada: diga o que a cópia tem de diferente.');
    const change: Record<string, number | boolean> = {};
    const take = (key: string, good: (value: number) => boolean, message: string) => {
      const value = has(item, key) ? number(item, key, path, good, message, report) : undefined;
      if (value !== undefined) change[key] = value;
    };
    for (const key of ['x', 'y']) take(key, (value) => value >= -MAX_PATH_COORDINATE && value <= MAX_PATH_COORDINATE, `${key} é o lugar da cópia na tela, em pixels: de -${MAX_PATH_COORDINATE} a ${MAX_PATH_COORDINATE}.`);
    take('scale', (value) => value >= MIN_COPY_SCALE && value <= MAX_COPY_SCALE, `scale é o tamanho da cópia: de ${MIN_COPY_SCALE} a ${MAX_COPY_SCALE}.`);
    take('rotation', (value) => value >= -3600 && value <= 3600, 'rotation é o giro da cópia, em graus: de -3600 a 3600.');
    take('delay', (value) => isIndex(value) && value <= MAX_FRAMES, `delay é o atraso da cópia: um número inteiro de quadros, de 0 a ${MAX_FRAMES}.`);
    if (has(item, 'hidden')) change.hidden = flag(item, 'hidden', path, 'hidden é true (a cópia não aparece) ou false.', report);
    if (index !== undefined) found.set(index, change);
  });
  return found;
}

function kindOf<K extends string>(input: unknown, kinds: readonly K[], path: string, code: PatternErrorCode, what: string, report: Report): K | undefined {
  if (!isObject(input)) {
    report('pattern.type', path, `${what}: um objeto com kind (${kinds.join(', ')}).`);
    return undefined;
  }
  const kind = kinds.find((name) => name === input.kind);
  if (!kind) report(code, `${path}/kind`, `${what}: ${kinds.join(', ')}.`);
  return kind;
}

function point(input: unknown, path: string, report: Report): PathPoint | undefined {
  if (!isObject(input)) {
    report('pattern.type', path, 'Falta um lugar da tela: { "x": 540, "y": 960 }.');
    return undefined;
  }
  // The area of a scatter has two more fields, which it reads itself.
  if (!path.endsWith('/area')) unknown(input, ['x', 'y'], path, report);
  const [x, y] = ['x', 'y'].map((key) => number(input, key, path, (value) => value >= -MAX_PATH_COORDINATE && value <= MAX_PATH_COORDINATE, `Falta ${key}, em pixels: um número de -${MAX_PATH_COORDINATE} a ${MAX_PATH_COORDINATE}.`, report));
  return x === undefined || y === undefined ? undefined : { x, y };
}

function flag(fields: Fields, key: string, path: string, message: string, report: Report): boolean {
  if (has(fields, key) && typeof fields[key] !== 'boolean') report('pattern.type', `${path}/${key}`, message);
  return fields[key] === true;
}

function number(fields: Fields, key: string, path: string, good: (value: number) => boolean, message: string, report: Report, code: PatternErrorCode = 'pattern.value'): number | undefined {
  const value = fields[key];
  if (isNotFinite(value)) reportNotFinite(`${path}/${key}`, report);
  else if (typeof value === 'number' && good(value)) return value;
  else report(code, `${path}/${key}`, message);
  return undefined;
}

function unknown(fields: Fields, allowed: readonly string[], path: string, report: Report): void {
  for (const key of Object.keys(fields)) {
    if (!allowed.includes(key)) report('pattern.unknown_key', `${path}/${key.replaceAll('~', '~0').replaceAll('/', '~1')}`, `A propriedade «${key}» não existe aqui. Use ${allowed.join(', ')}.`);
  }
}
