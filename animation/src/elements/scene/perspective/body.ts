/**
 * Solids that stand up, hang from a wall or lie in any direction (pure). `solid.ts` only makes prisms on a table, with
 * the drawing on top; here a prism comes out of any plane, so an object can have its face to the viewer and its
 * thickness behind. A body is a list of convex pieces, for who covers whom, and what to paint, in the order it is painted.
 */
import type { Pt } from '../../diagram/path.ts';
import { eye, project, type Camera, type V3 } from './camera.ts';
import { circle, roundedRect, type Mark } from './marks.ts';
import { hull, mix } from './solid.ts';

/** A plane with px of its own: a corner, one px to the right, one px down, one px out of it. */
export interface Plane {
  o: V3;
  u: V3;
  v: V3;
  n: V3;
}

const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const minus = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const along = (o: V3, ...steps: readonly (readonly [V3, number])[]): V3 =>
  steps.reduce<V3>((p, [d, by]) => [p[0] + d[0] * by, p[1] + d[1] * by, p[2] + d[2] * by], o);
const flip = (a: V3): V3 => [-a[0], -a[1], -a[2]];

export const on = ({ o, u, v, n }: Plane, p: Pt, out = 0): V3 => along(o, [u, p.x], [v, p.y], [n, out]);

/** Face to the viewer, as a wall. */
export const facing = (o: V3): Plane => ({ o, u: [1, 0, 0], v: [0, 0, -1], n: [0, 1, 0] });
/** Face up, as a floor. */
export const lying = (o: V3): Plane => ({ o, u: [1, 0, 0], v: [0, 1, 0], n: [0, 0, 1] });

/** The same plane from another point of it, turned by some degrees around that point. */
export function moved(plane: Plane, p: Pt, out = 0, degrees = 0): Plane {
  const [c, s] = [Math.cos((degrees * Math.PI) / 180), Math.sin((degrees * Math.PI) / 180)];
  const zero: V3 = [0, 0, 0];
  return { o: on(plane, p, out), u: along(zero, [plane.u, c], [plane.v, s]), v: along(zero, [plane.u, -s], [plane.v, c]), n: plane.n };
}

/** A plane turned around the vertical through its corner: above 0 it looks more to the left. */
export function swung(plane: Plane, degrees: number): Plane {
  const [c, s] = [Math.cos((degrees * Math.PI) / 180), Math.sin((degrees * Math.PI) / 180)];
  const turn = ([x, y, z]: V3): V3 => [x * c - y * s, x * s + y * c, z];
  return { o: plane.o, u: turn(plane.u), v: turn(plane.v), n: turn(plane.n) };
}

/** One material, by where the face looks to. `edge` is the light line around the main face. */
export interface Material {
  front: string;
  up: string;
  left: string;
  right: string;
  down: string;
  edge?: string;
}

/** A side between two directions is between the two colors: a round side goes through all of them. */
export function tone(material: Material, [x, y, z]: V3): string {
  const parts: [string, number][] = [
    [z > 0 ? material.up : material.down, z * z],
    [x > 0 ? material.right : material.left, x * x],
    [material.front, y * y],
  ];
  let color = parts[0][0];
  let weight = parts[0][1];
  for (const [other, more] of parts.slice(1)) {
    weight += more;
    if (more > 0) color = mix(color, other, more / weight);
  }
  return color;
}

export type Paint =
  /** Everything the piece covers, under its faces: no hairline between two of them. */
  | { kind: 'under'; points: readonly V3[]; fill: string }
  | { kind: 'face'; points: readonly V3[]; normal: V3; fill: string }
  | { kind: 'marks'; plane: Plane; marks: readonly Mark[] };

export interface Hull {
  points: readonly V3[];
  /** The planes of its faces, looking out. */
  planes: readonly { at: V3; normal: V3 }[];
}

export interface Body {
  id: string;
  hulls: readonly Hull[];
  paint: readonly Paint[];
}

export const join = (id: string, ...bodies: readonly Omit<Body, 'id'>[]): Body => ({ id, hulls: bodies.flatMap((b) => b.hulls), paint: bodies.flatMap((b) => b.paint) });

type Piece = Omit<Body, 'id'>;

/** Drawings of a box. Each one starts at the top left corner of its face, seen from outside. */
export interface BoxMarks {
  main?: readonly Mark[];
  right?: readonly Mark[];
  up?: readonly Mark[];
}

/** Clockwise as seen from outside, whatever the way it came. */
function clockwise(outline: readonly Pt[]): readonly Pt[] {
  const area = outline.reduce((sum, a, i) => {
    const b = outline[(i + 1) % outline.length];
    return sum + a.x * b.y - b.x * a.y;
  }, 0);
  return area >= 0 ? outline : [...outline].reverse();
}

/**
 * A prism coming out of a plane by `depth`, with its main face to where the plane looks. `convex` splits a hollow outline into
 * convex pieces for the order; the paint is one shape, because all of it has the same main face.
 */
export function prism(plane: Plane, shape: readonly Pt[], depth: number, material: Material, options: { from?: number; convex?: readonly (readonly Pt[])[]; fill?: string } = {}): Piece {
  const { from = 0 } = options;
  const outline = clockwise(shape);
  const to = from + depth;
  const pieces = (options.convex ?? [outline]).map(clockwise);
  const sidesOf = (points: readonly Pt[]) =>
    points.flatMap((a, i) => {
      const b = points[(i + 1) % points.length];
      const length = Math.hypot(b.x - a.x, b.y - a.y);
      if (length < 1e-6) return [];
      return [{ a, b, normal: along([0, 0, 0], [plane.u, (b.y - a.y) / length], [plane.v, -(b.x - a.x) / length]) }];
    });
  const ends = (points: readonly Pt[]) => [from, to].flatMap((out) => points.map((p) => on(plane, p, out)));
  return {
    hulls: pieces.map((points) => ({
      points: ends(points),
      planes: [
        { at: on(plane, points[0], to), normal: plane.n },
        { at: on(plane, points[0], from), normal: flip(plane.n) },
        ...sidesOf(points).map(({ a, normal }) => ({ at: on(plane, a, from), normal })),
      ],
    })),
    paint: [
      ...pieces.map((points): Paint => ({ kind: 'under', points: ends(points), fill: options.fill ?? tone(material, plane.n) })),
      ...sidesOf(outline).map(({ a, b, normal }): Paint => ({ kind: 'face', points: [on(plane, a, from), on(plane, b, from), on(plane, b, to), on(plane, a, to)], normal, fill: tone(material, normal) })),
      { kind: 'face', points: outline.map((p) => on(plane, p, to)), normal: plane.n, fill: options.fill ?? tone(material, plane.n) },
    ],
  };
}

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
  /** Round corner, or a corner cut at 45°. */
  r?: number;
  cut?: number;
}

export function cutRect({ x, y, w, h, cut = 0 }: Box): Pt[] {
  if (cut <= 0) return roundedRect({ x, y, w, h });
  const [r, b] = [x + w, y + h];
  return [[x + cut, y], [r - cut, y], [r, y + cut], [r, b - cut], [r - cut, b], [x + cut, b], [x, b - cut], [x, y + cut]].map(([px, py]) => ({ x: px, y: py }));
}

const outlineOf = (box: Box) => (box.cut ? cutRect(box) : roundedRect(box));
const EDGE = 4;

/** A box coming out of a plane, with a light line around its main face when the material has one. */
export function box(plane: Plane, size: Box, depth: number, material: Material, marks: BoxMarks = {}, from = 0): Piece {
  const { x, y, w, h, r = 0, cut = 0 } = size;
  const edged = material.edge !== undefined && Math.min(w, h) > EDGE * 6;
  const main = tone(material, plane.n);
  const inner: Mark[] = edged ? [{ kind: 'area', points: outlineOf({ x: EDGE, y: EDGE, w: w - 2 * EDGE, h: h - 2 * EDGE, r: Math.max(0, r - EDGE), cut: cut && Math.max(1, cut - EDGE * 0.6) }), fill: main }] : [];
  const piece = prism(plane, outlineOf(size), depth, material, { from, fill: edged ? material.edge : undefined });
  const to = from + depth;
  const drawn: Paint[] = [
    { kind: 'marks', plane: moved(plane, { x, y }, to), marks: [...inner, ...(marks.main ?? [])] },
    { kind: 'marks', plane: { o: on(plane, { x: x + w, y }, to), u: flip(plane.n), v: plane.v, n: plane.u }, marks: marks.right ?? [] },
    { kind: 'marks', plane: { o: on(plane, { x, y }, from), u: plane.u, v: plane.n, n: flip(plane.v) }, marks: marks.up ?? [] },
  ];
  return { hulls: piece.hulls, paint: [...piece.paint, ...drawn.filter((paint) => paint.kind === 'marks' && paint.marks.length > 0)] };
}

/** A round prism; (x, y) is its middle. */
export const disk = (plane: Plane, at: Pt, r: number, depth: number, material: Material, from = 0): Piece => prism(plane, circle(at.x, at.y, r), depth, material, { from });

/** Where the light of a scene goes to. */
export type Light = V3;

/** The hard shadow of the bodies on a flat place, as drawings of that place: `area` is the place, in its own px. */
export function shadowMarks(plane: Plane, area: readonly Pt[], bodies: readonly Body[], light: Light, fill: string): Mark[] {
  const away = dot(light, plane.n);
  if (away >= 0) return [];
  return bodies.flatMap((body) =>
    body.hulls.flatMap((piece): Mark[] => {
      const flat = piece.points.map((p) => {
        const out = Math.max(0, dot(minus(p, plane.o), plane.n));
        const q = minus(along(p, [light, out / -away]), plane.o);
        return { x: dot(q, plane.u), y: dot(q, plane.v) };
      });
      const points = clip(hull(flat), clockwise(area));
      return points.length < 3 ? [] : [{ kind: 'area', points, fill }];
    }),
  );
}

/** What of a shape is on the good side of a line: `side` is linear, and 0 or more there. */
export function cut(points: readonly Pt[], side: (p: Pt) => number): Pt[] {
  return points.flatMap((p, k) => {
    const q = points[(k + 1) % points.length];
    const [sp, sq] = [side(p), side(q)];
    const cross = sp >= 0 !== sq >= 0 ? [{ x: p.x + ((q.x - p.x) * sp) / (sp - sq), y: p.y + ((q.y - p.y) * sp) / (sp - sq) }] : [];
    return sp >= 0 ? [p, ...cross] : cross;
  });
}

/** What of a shape is inside a convex one. */
function clip(shape: readonly Pt[], inside: readonly Pt[]): Pt[] {
  return inside.reduce<Pt[]>((points, a, i) => {
    const b = inside[(i + 1) % inside.length];
    return cut(points, (p) => (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x));
  }, [...shape]);
}

/** How far in front of the eye a point is, along the way the camera looks. */
export function ahead(camera: Camera, p: V3): number {
  const from = eye(camera);
  const way = minus([camera.target.x, camera.target.y, 0], from);
  return dot(minus(p, from), way) / camera.distance;
}

/** Two bodies may touch by this much, px. */
const TOUCH = 1;

interface Seen {
  hull: Hull;
  left: number;
  right: number;
  top: number;
  bottom: number;
}

function onFrame(camera: Camera, piece: Hull): Seen {
  const points = piece.points.map((p) => project(camera, p));
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { hull: piece, left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
}

/**
 * Is `a` behind `b` (-1), in front of it (1), or does it not matter (0)? With a plane between two convex pieces, the one on
 * the side of the eye is never covered by the other. The planes tried are the faces of both; without any, one is inside the other.
 */
function order(a: Seen, b: Seen, from: V3): -1 | 0 | 1 | null {
  if (a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top) return 0;
  const answers = new Set<-1 | 1>();
  for (const [one, other, sign] of [[a, b, 1], [b, a, -1]] as const) {
    for (const { at, normal } of one.hull.planes) {
      const limit = dot(at, normal);
      if (!other.hull.points.every((p) => dot(p, normal) - limit >= -TOUCH)) continue;
      const otherInFront = dot(from, normal) > limit;
      answers.add(otherInFront === (sign === 1) ? -1 : 1);
    }
  }
  if (answers.size === 0) return null;
  return answers.size === 2 ? 0 : [...answers][0];
}

/** The bodies from the farthest to the nearest. Two that pass through each other, or that cover each other, fail the frame. */
export function bodyOrder(bodies: readonly Body[], camera: Camera): Body[] {
  const from = eye(camera);
  const seen = bodies.map((body) => body.hulls.map((piece) => onFrame(camera, piece)));
  const behind = bodies.map(() => new Set<number>());
  for (let i = 0; i < bodies.length; i += 1) {
    for (let j = i + 1; j < bodies.length; j += 1) {
      const answers = new Set<number>();
      for (const a of seen[i]) {
        for (const b of seen[j]) {
          const answer = order(a, b, from);
          if (answer === null) throw new Error(`runtime.render_failed: na cena em perspectiva, "${bodies[i].id}" atravessa "${bodies[j].id}"`);
          if (answer !== 0) answers.add(answer);
        }
      }
      if (answers.size === 2) throw new Error(`runtime.render_failed: na cena em perspectiva, "${bodies[i].id}" passa na frente e atrás de "${bodies[j].id}"; separe em dois`);
      if (answers.has(-1)) behind[j].add(i);
      if (answers.has(1)) behind[i].add(j);
    }
  }
  const left = new Set(bodies.keys());
  const out: Body[] = [];
  while (left.size > 0) {
    // Without a free one (three that cover each other in a ring) the order of the list decides.
    const next = [...left].find((i) => ![...behind[i]].some((j) => left.has(j))) ?? [...left][0];
    left.delete(next);
    out.push(bodies[next]);
  }
  return out;
}
