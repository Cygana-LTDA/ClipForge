/**
 * Path: a line drawn by nodes, walked by LENGTH. Pure, and the same in every language (animation/fixtures/paths).
 * C# twin: `MotionPath` (backend/src/ClipForge.Core/Motion/MotionPath.cs).
 *
 *     { "closed": false, "nodes": [{ "x": 120, "y": 900 }, { "id": "ponte", "x": 540, "y": 700, "in": [-180, 0], "out": [180, 0] }, { "x": 960, "y": 900, "corner": true }] }
 *
 * In pixels of the document. The handles are relative to their node. A missing one comes from the neighbours (centripetal
 * Catmull-Rom, which never loops by itself); `corner` has none.
 *
 * Each stretch becomes 128 straight pieces with the distance added up, and everything reads that one table: who walks,
 * the line behind them and the queue. So the tip of the line is under the icon by construction. Only `+ - * /` and square
 * root: `Math.hypot` and the trigonometry differ from one engine to another. That, the samples and the centripetal rule
 * are part of the published version: changing them moves every video that has a path.
 */

import { has, isNotFinite, isObject, reportNotFinite, type Fields, type Report } from './fields.ts';
import type { TrackIssue } from './track.ts';

export const MAX_PATH_NODES = 32;
/** Straight pieces of one stretch. In a curve of 1600 px the place is off by 0.04 px. */
export const PATH_SAMPLES = 128;
/** Several screens away: whoever comes from outside starts there. */
export const MAX_PATH_COORDINATE = 10_000;
/** The id a point of `progress` names. */
const NODE_ID = /^[a-z][a-z0-9-]{0,47}$/;
const PATH_KEYS = ['closed', 'nodes'];
const NODE_KEYS = ['id', 'x', 'y', 'in', 'out', 'corner'];

export interface PathPoint {
  x: number;
  y: number;
}

export interface MotionPath {
  closed: boolean;
  /** Never two equal in a row. */
  points: readonly PathPoint[];
  /** Distance from the start to each point. */
  lengths: readonly number[];
  total: number;
  /** Distance from the start to each node, in the order written. */
  nodes: readonly { id?: string; length: number }[];
}

export interface PathResult {
  /** null when there is an issue. */
  path: MotionPath | null;
  issues: TrackIssue[];
}

interface Node {
  id?: string;
  at: PathPoint;
  /** Relative to the node; undefined comes from the neighbours. */
  in?: PathPoint;
  out?: PathPoint;
}

const NONE: PathPoint = { x: 0, y: 0 };
const isCoordinate = (value: unknown): value is number => typeof value === 'number' && value >= -MAX_PATH_COORDINATE && value <= MAX_PATH_COORDINATE;
const same = (a: PathPoint, b: PathPoint) => a.x === b.x && a.y === b.y;

export function distance(a: PathPoint, b: PathPoint): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  return Math.sqrt(dx * dx + dy * dy);
}

/** Reads a path from parsed JSON. Reports every problem at once; nothing is repaired. */
export function resolvePath(input: unknown): PathResult {
  const issues: TrackIssue[] = [];
  const report: Report = (code, path, message) => void issues.push({ code, path, message });
  if (!isObject(input)) {
    report('path.type', '', 'O caminho é um objeto: { "nodes": [{ "x": 120, "y": 900 }, … ] }.');
    return { path: null, issues };
  }
  unknown(input, PATH_KEYS, '', report);
  if (has(input, 'closed') && typeof input.closed !== 'boolean') report('path.type', '/closed', 'closed é true (volta ao começo) ou false.');
  const closed = input.closed === true;
  const nodes = readNodes(input.nodes, closed, report);
  return { path: nodes && issues.length === 0 ? table(nodes, closed) : null, issues };
}

function unknown(fields: Fields, allowed: readonly string[], path: string, report: Report): void {
  for (const key of Object.keys(fields)) {
    if (!allowed.includes(key)) report('path.unknown_key', `${path}/${key.replaceAll('~', '~0').replaceAll('/', '~1')}`, `A propriedade «${key}» não existe aqui. Use ${allowed.join(', ')}.`);
  }
}

function readNodes(input: unknown, closed: boolean, report: Report): Node[] | null {
  if (!Array.isArray(input)) {
    report('path.type', '/nodes', 'nodes é uma lista de nós: [{ "x": 120, "y": 900 }, … ].');
    return null;
  }
  const least = closed ? 3 : 2;
  if (input.length < least || input.length > MAX_PATH_NODES) {
    report('path.count', '/nodes', `O caminho ${closed ? 'fechado' : 'aberto'} tem ${input.length} nós; o aceito é de ${least} a ${MAX_PATH_NODES}.`);
    return null;
  }
  const nodes = input.map((node: unknown, i) => readNode(node, `/nodes/${i}`, report));
  const ids = new Set<string>();
  nodes.forEach((node, i) => {
    if (node?.id !== undefined) {
      if (ids.has(node.id)) report('path.id', `/nodes/${i}/id`, `O id "${node.id}" já é de outro nó deste caminho.`);
      ids.add(node.id);
    }
    const before = i > 0 ? nodes[i - 1] : closed ? nodes[nodes.length - 1] : undefined;
    if (node && before && same(node.at, before.at)) {
      report('path.same_point', `/nodes/${i}`, i > 0 ? 'Este nó está no mesmo lugar do anterior: tire um dos dois.' : 'O primeiro nó está no mesmo lugar do último: um caminho fechado já volta ao começo. Tire o último.');
    }
  });
  return nodes.every((node) => node !== null) ? (nodes as Node[]) : null;
}

/** null when it has no place. */
function readNode(input: unknown, path: string, report: Report): Node | null {
  if (!isObject(input)) {
    report('path.type', path, 'Cada nó é um objeto: { "x": 120, "y": 900 }.');
    return null;
  }
  unknown(input, NODE_KEYS, path, report);
  const { id, x, y, corner } = input;
  if (has(input, 'id') && (typeof id !== 'string' || !NODE_ID.test(id))) report('path.id', `${path}/id`, 'O id de um nó tem de 1 a 48 letras minúsculas, números e hífens, e começa por letra.');
  const goodX = coordinate(x, `${path}/x`, report);
  const goodY = coordinate(y, `${path}/y`, report);
  if (has(input, 'corner') && typeof corner !== 'boolean') report('path.type', `${path}/corner`, 'corner é true (canto) ou false.');
  const handles = ['in', 'out'].map((key) => {
    if (!has(input, key)) return corner === true ? NONE : undefined;
    if (corner === true) report('path.handle', `${path}/${key}`, `Um canto não tem puxador: tire ${key} ou corner.`);
    const pair = input[key];
    if (!Array.isArray(pair) || pair.length !== 2) {
      report('path.handle', `${path}/${key}`, `${key} é um par [x, y] em pixels, contado do nó.`);
      return undefined;
    }
    const [dx, dy] = pair.map((value: unknown, i) => coordinate(value, `${path}/${key}/${i}`, report));
    return dx && dy ? { x: pair[0], y: pair[1] } : undefined;
  });
  return goodX && goodY ? { ...(typeof id === 'string' && { id }), at: { x: x as number, y: y as number }, in: handles[0], out: handles[1] } : null;
}

function coordinate(value: unknown, path: string, report: Report): boolean {
  if (isCoordinate(value)) return true;
  if (isNotFinite(value)) reportNotFinite(path, report);
  else report('path.value', path, `Falta um número em pixels, entre -${MAX_PATH_COORDINATE} e ${MAX_PATH_COORDINATE}.`);
  return false;
}

/** The two points that pull a stretch, in pixels. */
function controls(nodes: readonly Node[], i: number, closed: boolean): [PathPoint, PathPoint] {
  const n = nodes.length;
  const from = nodes[i];
  const to = nodes[(i + 1) % n];
  const [p1, p2] = [from.at, to.at];
  const pull = (handle: PathPoint | undefined, node: PathPoint, automatic: () => PathPoint) => (handle ? { x: node.x + handle.x, y: node.y + handle.y } : automatic());
  // An open end has no neighbour: the mirror of the other side of its stretch.
  const p0 = i > 0 ? nodes[i - 1].at : closed ? nodes[n - 1].at : { x: 2 * p1.x - p2.x, y: 2 * p1.y - p2.y };
  const p3 = i + 2 < n ? nodes[i + 2].at : closed ? nodes[(i + 2) % n].at : { x: 2 * p2.x - p1.x, y: 2 * p2.y - p1.y };
  const d1 = Math.sqrt(distance(p0, p1));
  const d2 = Math.sqrt(distance(p1, p2));
  const d3 = Math.sqrt(distance(p2, p3));
  const mix = (near: number, a: number, b: number, c: number) => (near * near * a - d2 * d2 * b + (2 * near * near + 3 * near * d2 + d2 * d2) * c) / (3 * near * (near + d2));
  return [
    pull(from.out, p1, () => ({ x: mix(d1, p2.x, p0.x, p1.x), y: mix(d1, p2.y, p0.y, p1.y) })),
    pull(to.in, p2, () => ({ x: mix(d3, p1.x, p3.x, p2.x), y: mix(d3, p1.y, p3.y, p2.y) })),
  ];
}

/**
 * What pulls the line at each node, written or automatic, relative to it: for who draws the handles (the Studio). A side
 * with no stretch, at the end of an open path, has none. null when the path has an issue.
 */
export function pathHandles(input: unknown): { in?: PathPoint; out?: PathPoint }[] | null {
  const { path } = resolvePath(input);
  const nodes = path && readNodes((input as Fields).nodes, path.closed, () => {});
  if (!nodes) return null;
  const handles: { in?: PathPoint; out?: PathPoint }[] = nodes.map(() => ({}));
  for (let i = 0; i < (path.closed ? nodes.length : nodes.length - 1); i++) {
    const next = (i + 1) % nodes.length;
    const [out, back] = controls(nodes, i, path.closed);
    handles[i].out = { x: out.x - nodes[i].at.x, y: out.y - nodes[i].at.y };
    handles[next].in = { x: back.x - nodes[next].at.x, y: back.y - nodes[next].at.y };
  }
  return handles;
}

function table(nodes: readonly Node[], closed: boolean): MotionPath {
  const points: PathPoint[] = [nodes[0].at];
  const lengths = [0];
  const starts = [{ ...(nodes[0].id !== undefined && { id: nodes[0].id }), length: 0 }];
  const stretches = closed ? nodes.length : nodes.length - 1;
  for (let i = 0; i < stretches; i++) {
    const [c1, c2] = controls(nodes, i, closed);
    const [a, b] = [nodes[i].at, nodes[(i + 1) % nodes.length].at];
    for (let k = 1; k <= PATH_SAMPLES; k++) {
      const t = k / PATH_SAMPLES;
      const u = 1 - t;
      const along = (p0: number, p1: number, p2: number, p3: number) => u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
      push(points, lengths, { x: along(a.x, c1.x, c2.x, b.x), y: along(a.y, c1.y, c2.y, b.y) });
    }
    if (i + 1 < nodes.length) starts.push({ ...(nodes[i + 1].id !== undefined && { id: nodes[i + 1].id }), length: lengths[lengths.length - 1] });
  }
  return { closed, points, lengths, total: lengths[lengths.length - 1], nodes: starts };
}

/** A repeated point has no direction: it stays out. */
function push(points: PathPoint[], lengths: number[], point: PathPoint): void {
  const step = distance(points[points.length - 1], point);
  if (!(step > 0)) return;
  points.push(point);
  lengths.push(lengths[lengths.length - 1] + step);
}

/**
 * The same table over points somebody else drew (a route in the projection of a map). `nodes` are indexes of `points`, in
 * order. null when they do not leave the place.
 */
export function pathThrough(drawn: readonly PathPoint[], nodes: readonly number[]): MotionPath | null {
  const points: PathPoint[] = [drawn[0]];
  const lengths = [0];
  const starts: { length: number }[] = [];
  drawn.forEach((point, i) => {
    if (i > 0) push(points, lengths, point);
    if (nodes.includes(i)) starts.push({ length: lengths[lengths.length - 1] });
  });
  return points.length < 2 ? null : { closed: false, points, lengths, total: lengths[lengths.length - 1], nodes: starts };
}

/** Where a node is, from 0 to 1 of the length: what `node` means in a point of `progress`. */
export function nodeShare(path: MotionPath, id: string): number | undefined {
  const node = path.nodes.find((candidate) => candidate.id === id);
  return node && node.length / path.total;
}

/**
 * The place at `length` pixels from the start. A closed path goes round. An open one goes straight on beyond its ends: a
 * curve that passes the end and comes back (`elastic`) shows it.
 */
export function pathAt(path: MotionPath, length: number): PathPoint {
  const { points, lengths, total } = path;
  const s = path.closed ? length - total * Math.floor(length / total) : length;
  // The first and the last piece also serve what is beyond them.
  let i = 0;
  let above = points.length - 1;
  while (above - i > 1) {
    const middle = Math.floor((i + above) / 2);
    if (lengths[middle] <= s) i = middle;
    else above = middle;
  }
  const f = (s - lengths[i]) / (lengths[i + 1] - lengths[i]);
  return { x: points[i].x + f * (points[i + 1].x - points[i].x), y: points[i].y + f * (points[i + 1].y - points[i].y) };
}

/** Under this many pixels the two sides of a window are the same place. */
const SAME_PLACE = 0.001;

/**
 * Which way the path goes at `length`, as a vector: from `reach` pixels before to `reach` pixels after. The piece of the
 * table alone would turn 90 degrees at once in a corner, and in steps everywhere else.
 */
export function pathHeading(path: MotionPath, length: number, reach: number): PathPoint {
  const before = pathAt(path, length - reach);
  const after = pathAt(path, length + reach);
  if (distance(before, after) >= SAME_PLACE) return { x: after.x - before.x, y: after.y - before.y };
  // It goes and comes back over the same line, and this is the tip: the way it was going.
  const near = pathAt(path, length - Math.min(reach, 1));
  const here = pathAt(path, length);
  return { x: here.x - near.x, y: here.y - near.y };
}

/** The line from the start to `length`, ends included: its last point is the one `pathAt` gives. Empty at 0. */
export const pathUpTo = (path: MotionPath, length: number): PathPoint[] => (length > 0 ? pathBetween(path, 0, length) : []);

/** The line between two distances from the start, ends included. What is beyond the ends of the path is not line. */
export function pathBetween(path: MotionPath, from: number, to: number): PathPoint[] {
  const { points, lengths, total } = path;
  const first = lengths.findIndex((at) => at > from);
  const start = from <= 0 ? points[0] : pathAt(path, from);
  if (first < 0) return [start];
  if (to >= total) return [start, ...points.slice(first)];
  const after = lengths.findIndex((at) => at >= to);
  return [start, ...points.slice(first, after), pathAt(path, to)];
}
