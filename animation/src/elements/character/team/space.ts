/**
 * Volumes of the main characters (pure): each part is a stack of ellipses that really turns, and the drawing of the face
 * and of the clothes lies on that surface, so the far side gets narrower and the parts move at different speeds.
 * x to the right, y down, z to who looks; the origin is on the floor, between the feet.
 */
import { clamp, lerp } from '../client/cast/canvas.ts';

export type V3 = readonly [number, number, number];
/** A point of the drawing: x, y and, when it comes from a surface, its size there. */
export interface Dot {
  x: number;
  y: number;
  k: number;
  /** The surface faces us there. */
  seen: boolean;
}
export type Flat = readonly (readonly [number, number])[];
/** A drawing in the units of the part, seen from the front: an SVG path (absolute M L H V C Q Z) or one polygon. */
export type Shape = string | Flat;
/** Height, half width, front and back of each ellipse. */
export type Rings = readonly (readonly [number, number, number, number])[];
export type Bone = (p: V3) => V3;

const { sin, cos, asin, atan2, abs, min, max, PI } = Math;
export const RAD = PI / 180;

const LENS = { distance: 640, pitch: 0.13 } as const;
/** From the space of the figure to the drawing: x, y, size and depth. */
export function lens([x, y, z]: V3): readonly [number, number, number, number] {
  const down = y * cos(LENS.pitch) + z * sin(LENS.pitch);
  const depth = z * cos(LENS.pitch) - y * sin(LENS.pitch) - 30;
  const k = (0.95 * LENS.distance) / (LENS.distance - depth);
  return [x * k, down * k, k, depth];
}
const dot = (p: V3, seen = true): Dot => {
  const [x, y, k] = lens(p);
  return { x, y, k, seen };
};

export const turnX = ([x, y, z]: V3, a: number): V3 => [x, y * cos(a) - z * sin(a), z * cos(a) + y * sin(a)];
export const turnY = ([x, y, z]: V3, a: number): V3 => [x * cos(a) + z * sin(a), y, z * cos(a) - x * sin(a)];
export const turnZ = ([x, y, z]: V3, a: number): V3 => [x * cos(a) - y * sin(a), x * sin(a) + y * cos(a), z];
export const plus = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];

/** Distance between two points of a flattened path, units. */
const STEP = 2.6;
const known = new Map<string, Flat[]>();
/** Points of each part of a path, evenly spaced along it. */
export function points(d: string): Flat[] {
  const kept = known.get(d);
  if (kept) return kept;
  const out = d.split(/(?=M)/u).filter((part) => part.trim()).map((part) => even(flatten(part)));
  // The mouth changes with the words and goes through here too: the memory of a long render stays bounded.
  if (known.size > 600) known.clear();
  known.set(d, out);
  return out;
}

function flatten(d: string): Flat {
  const out: [number, number][] = [];
  let [x, y] = [0, 0];
  const to = (a: number, b: number) => out.push([(x = a), (y = b)]);
  const curve = (at: (t: number) => [number, number]) => {
    const all = Array.from({ length: 24 }, (_, i) => at((i + 1) / 24));
    for (const p of all) to(...p);
  };
  for (const [, command, rest] of d.matchAll(/([A-Za-z])([^A-Za-z]*)/gu)) {
    const n = (rest.match(/-?\d*\.?\d+/gu) ?? []).map(Number);
    if (command === 'M' || command === 'L') for (let i = 0; i < n.length; i += 2) to(n[i], n[i + 1]);
    else if (command === 'H') for (const v of n) to(v, y);
    else if (command === 'V') for (const v of n) to(x, v);
    else if (command === 'Q') {
      for (let i = 0; i < n.length; i += 4) {
        const [x0, y0, ax, ay, bx, by] = [x, y, ...n.slice(i, i + 4)];
        curve((t) => [(1 - t) ** 2 * x0 + 2 * t * (1 - t) * ax + t * t * bx, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * ay + t * t * by]);
      }
    } else if (command === 'C') {
      for (let i = 0; i < n.length; i += 6) {
        const [x0, y0, ax, ay, bx, by, cx, cy] = [x, y, ...n.slice(i, i + 6)];
        curve((t) => {
          const [a, b, c, e] = [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3];
          return [a * x0 + b * ax + c * bx + e * cx, a * y0 + b * ay + c * by + e * cy];
        });
      }
    } else if (command === 'Z') to(...out[0]);
    else throw new Error(`runtime.render_failed: comando ${command} no desenho de um personagem`);
  }
  return out;
}

function even(line: Flat): Flat {
  const along = [0];
  for (let i = 1; i < line.length; i++) along.push(along[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  const total = along[along.length - 1];
  const n = max(2, Math.ceil(total / STEP));
  let i = 1;
  return Array.from({ length: n + 1 }, (_, j) => {
    const at = (total * j) / n;
    while (i < line.length - 1 && along[i] < at) i++;
    const t = clamp((at - along[i - 1]) / (along[i] - along[i - 1] || 1));
    return [lerp(line[i - 1][0], line[i][0], t), lerp(line[i - 1][1], line[i][1], t)] as const;
  });
}

export const ellipse = (x: number, y: number, a: number, b: number, n = 28): Flat => Array.from({ length: n }, (_, i) => [x + a * cos((i / n) * 2 * PI), y + b * sin((i / n) * 2 * PI)] as const);

/** The outline around some points. */
export function hull<T extends { x: number; y: number }>(all: readonly T[]): T[] {
  const sorted = [...all].sort((a, b) => a.x - b.x || a.y - b.y);
  const half = (line: readonly T[]) => {
    const out: T[] = [];
    for (const p of line) {
      while (out.length > 1) {
        const [o, a] = [out[out.length - 2], out[out.length - 1]];
        if ((a.x - o.x) * (p.y - o.y) - (a.y - o.y) * (p.x - o.x) > 0) break;
        out.pop();
      }
      out.push(p);
    }
    out.pop();
    return out;
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

interface Ring {
  y: number;
  w: number;
  /** Middle and half of the depth. */
  c: number;
  d: number;
}
/** How much of the width, from the left edge (0) to the right one (1), at each height (0 to 1). */
type Along = number | ((t: number) => number);

/** Past this turn a figure is in profile or from behind, radians. */
const SIDEWAYS = 0.9;
/** An angle between -180 and 180. */
export const around = (degrees: number) => ((((degrees + 180) % 360) + 360) % 360) - 180;

export type Volume = ReturnType<typeof volume>;
/** The same volume seen as its back: a drawing laid on it goes on the side opposite to the face, x to the right of who sees that side. */
export const behindOf = (rings: Rings, bone: Bone, turn: number) => volume(rings.map(([y, w, front, back]) => [y, w, back, front] as const), (p) => bone(turnY(p, PI)), around((turn + PI) / RAD) * RAD);
/** `bone` takes a point of the part to the figure; `turn` is the whole angle, to know what faces us. */
export function volume(rings: Rings, bone: Bone, turn: number) {
  const n = rings.length;
  const slopes = rings.map((_, i) => [1, 2, 3].map((k) => {
    const [a, b] = [rings[max(0, i - 1)], rings[min(n - 1, i + 1)]];
    return (b[k] - a[k]) / (b[0] - a[0] || 1);
  }));
  const [top, bottom] = [rings[0][0], rings[n - 1][0]];
  // In profile a shape that only touches the edge would be a sliver along the outline: it has to come this far into sight.
  const slack = abs(turn) > SIDEWAYS ? -0.09 : 0.02;

  const ringAt = (height: number): Ring => {
    const y = clamp(height, top, bottom);
    let i = 0;
    while (i < n - 2 && y > rings[i + 1][0]) i++;
    const [A, B] = [rings[i], rings[i + 1]];
    const h = B[0] - A[0];
    const t = (y - A[0]) / h;
    const [t2, t3] = [t * t, t * t * t];
    const [w, front, back] = [1, 2, 3].map((k, j) => (2 * t3 - 3 * t2 + 1) * A[k] + (t3 - 2 * t2 + t) * h * slopes[i][j] + (3 * t2 - 2 * t3) * B[k] + (t3 - t2) * h * slopes[i + 1][j]);
    return { y, w: max(0.5, w), c: (front - back) / 2, d: max(0.5, (front + back) / 2) };
  };
  /** Angles around the ring where it stops facing us: left and right edges. */
  const edges = (s: Ring) => {
    const right = atan2(s.w * cos(turn), s.d * sin(turn));
    return [right - PI, right] as const;
  };
  const on = (s: Ring, angle: number, out = 0, seen = true) => dot(bone([(s.w + out) * sin(angle), s.y, s.c + (s.d + out) * cos(angle)]), seen);
  const angleOf = (s: Ring, x: number) => (abs(x) <= s.w ? asin(x / s.w) : (x > 0 ? 1 : -1) * (PI / 2 + (abs(x) - s.w) / s.d));

  /** A point of the drawing on the surface; `out`, how far from it. Past an edge it stays on the edge. */
  const point = (x: number, y: number, out = 0): Dot => {
    const s = ringAt(y);
    const angle = angleOf(s, x);
    const [left, right] = edges(s);
    const at = on(s, clamp(angle, left, right), out, angle > left - slack && angle < right + slack);
    return { ...at, y: at.y + y - s.y };
  };
  const laid = (shape: Shape, out = 0, dx = 0, dy = 0) => (typeof shape === 'string' ? points(shape) : [shape]).map((part) => part.map(([x, y]) => point(x + dx, y + dy, out)));

  return {
    top,
    bottom,
    bone,
    turn,
    ringAt,
    edges,
    on,
    point,
    laid,
    /** A point ahead of the surface, by its middle. */
    ahead: (x: number, y: number, dz: number) => {
      const s = ringAt(y);
      return dot(bone([x, y, s.c + s.d + dz]));
    },
    loose: (x: number, y: number, z: number) => dot(bone([x, y, z])),
    /** Outline of the rings between two heights: closes the top, that the camera sees from a little above. */
    lid: (y0: number, y1: number, out = 0) =>
      hull(Array.from({ length: 13 }, (_, i) => ringAt(lerp(y0, y1, i / 12))).flatMap((s) => Array.from({ length: 28 }, (_, j) => on(s, (j / 28) * 2 * PI, out)))),
    /** Outline between two heights, or only a strip of its width; whole, its base closes on the front, in a curve. */
    shell: (y0 = top, y1 = bottom, out = 0, from: Along = 0, to: Along = 1): Dot[] => {
      const N = 34;
      const value = (v: Along, t: number) => (typeof v === 'function' ? v(t) : v);
      const [a, b]: [Dot[], Dot[]] = [[], []];
      for (let i = 0; i <= N; i++) {
        const t = i / N;
        const s = ringAt(lerp(y0, y1, (1 - cos(t * PI)) / 2));
        const [left, right] = edges(s);
        const [p, q] = [on(s, left, out), on(s, right, out)];
        const at = (k: number): Dot => ({ ...p, x: lerp(p.x, q.x, k), y: lerp(p.y, q.y, k) });
        a.push(at(value(from, t)));
        b.push(at(value(to, t)));
      }
      const s = ringAt(y1);
      const [left, right] = edges(s);
      const base = from === 0 && to === 1 ? Array.from({ length: 11 }, (_, i) => on(s, lerp(left, right, (i + 1) / 12), out)) : [];
      return [...a, ...base, ...b.reverse()];
    },
  };
}
