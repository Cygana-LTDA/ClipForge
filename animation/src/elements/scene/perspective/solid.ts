/** Solids of a scene in perspective (pure): straight prisms on the table, their sides, shadows and drawing order. */
import type { Pt } from '../../diagram/path.ts';
import { eye, type Camera, type V3 } from './camera.ts';
import { circle, rect, roundedRect, type Mark } from './marks.ts';

/** One material under the light of the scene. `edge` is the light line around the top. */
export interface Tones {
  top: string;
  light: string;
  mid: string;
  dark: string;
  edge?: string;
}

/** A straight prism: an outline in the px of the object, from `z` up to `z + h`. */
export interface Part {
  outline: readonly Pt[];
  /** Box around the outline; the drawings of the faces start at its corners. */
  box: { x: number; y: number; w: number; d: number };
  z: number;
  h: number;
  tones: Tones;
  /** Drawings: on the top, on the side to the viewer and on the one to the right. */
  top?: readonly Mark[];
  front?: readonly Mark[];
  right?: readonly Mark[];
}

export interface Solid {
  id: string;
  x: number;
  y: number;
  /** Height over the table: a lifted object leaves its shadow behind. */
  z?: number;
  /** Degrees around the middle of the first part. */
  turn?: number;
  parts: readonly Part[];
}

export type At = Pick<Solid, 'x' | 'y' | 'z' | 'turn'>;
type Faces = Pick<Part, 'top' | 'front' | 'right'>;

const EDGE = 4;

/** A box with rounded corners. */
export function slab(size: { x?: number; y?: number; z?: number; w: number; d: number; h: number; r?: number }, tones: Tones, faces: Faces = {}): Part {
  const { x = 0, y = 0, z = 0, w, d, h, r = 0 } = size;
  const edged = tones.edge !== undefined && Math.min(w, d) > EDGE * 6;
  return {
    outline: roundedRect({ x, y, w, h: d, r }),
    box: { x, y, w, d },
    z,
    h,
    tones: edged ? { ...tones, top: tones.edge! } : tones,
    ...faces,
    top: [...(edged ? [rect(EDGE, EDGE, w - 2 * EDGE, d - 2 * EDGE, tones.top, Math.max(0, r - EDGE))] : []), ...(faces.top ?? [])],
  };
}

/** A round one; (x, y) is its middle. */
export function cylinder(size: { x: number; y: number; z?: number; r: number; h: number }, tones: Tones, top?: readonly Mark[]): Part {
  const { x, y, z = 0, r, h } = size;
  return { outline: circle(x, y, r), box: { x: x - r, y: y - r, w: 2 * r, d: 2 * r }, z, h, tones, top };
}

/** Where the shadow of a point goes on the table, per px of height: one light, from the back left. */
export const SHADOW = { x: 0.5, y: 0.36 } as const;

const channels = (hex: string) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));

export function mix(a: string, b: string, t: number): string {
  const [from, to] = [channels(a), channels(b)];
  return `#${from.map((v, i) => Math.round(v + (to[i] - v) * t).toString(16).padStart(2, '0')).join('')}`;
}

/** Color of a side by the way it faces: right dark, front middle, left light; a round corner goes through all of them. */
export function sideTone(tones: Tones, normal: Pt): string {
  const length = Math.hypot(SHADOW.x, SHADOW.y);
  const facing = -(normal.x * SHADOW.x + normal.y * SHADOW.y) / length;
  const right = -SHADOW.x / length;
  const front = -SHADOW.y / length;
  if (facing <= right) return tones.dark;
  return facing <= front ? mix(tones.dark, tones.mid, (facing - right) / (front - right)) : mix(tones.mid, tones.light, Math.min(1, (facing - front) / (-right - front)));
}

function spin(solid: Solid, v: Pt): Pt {
  const angle = ((solid.turn ?? 0) * Math.PI) / 180;
  return { x: v.x * Math.cos(angle) - v.y * Math.sin(angle), y: v.x * Math.sin(angle) + v.y * Math.cos(angle) };
}

/** A point of an object, on the table. */
export function place(solid: Solid, p: Pt): Pt {
  const { box } = solid.parts[0];
  const c = { x: box.x + box.w / 2, y: box.y + box.d / 2 };
  const v = spin(solid, { x: p.x - c.x, y: p.y - c.y });
  return { x: solid.x + c.x + v.x, y: solid.y + c.y + v.y };
}

export interface Side {
  a: Pt;
  b: Pt;
  normal: Pt;
}

/** Sides of an outline that is clockwise on screen, on the table, with the way each one faces. */
export function sides(solid: Solid, part: Part): Side[] {
  return part.outline.map((from, i) => {
    const [a, b] = [place(solid, from), place(solid, part.outline[(i + 1) % part.outline.length])];
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    return { a, b, normal: { x: (b.y - a.y) / length, y: -(b.x - a.x) / length } };
  });
}

/** True when the camera is on the side a face looks to. */
export function seen(from: V3, point: V3, normal: V3): boolean {
  return (from[0] - point[0]) * normal[0] + (from[1] - point[1]) * normal[1] + (from[2] - point[2]) * normal[2] > 0;
}

export function hull(points: readonly Pt[]): Pt[] {
  const sorted = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
  const half = (list: readonly Pt[]) => {
    const out: Pt[] = [];
    for (const p of list) {
      while (out.length > 1 && (out[out.length - 1].x - out[out.length - 2].x) * (p.y - out[out.length - 2].y) - (out[out.length - 1].y - out[out.length - 2].y) * (p.x - out[out.length - 2].x) <= 0) out.pop();
      out.push(p);
    }
    return out.slice(0, -1);
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

/** Hard shadow of an object on the table: what is higher throws it farther. */
export function shadows(solid: Solid): Pt[][] {
  return solid.parts.map((part) => {
    const outline = part.outline.map((p) => place(solid, p));
    const low = (solid.z ?? 0) + part.z;
    return hull([low, low + part.h].flatMap((h) => outline.map((p) => ({ x: p.x + SHADOW.x * h, y: p.y + SHADOW.y * h }))));
  });
}

export interface Placed {
  solid: Solid;
  part: Part;
  low: number;
  high: number;
  corners: Pt[];
}

/** Two solids may touch by this much, px: a plug in its socket. */
const TOUCH = 1;

/**
 * Does `a` go before `b` (it is behind), after it, or does it not matter? With a plane between two solids, the one on the
 * side of the eye is never covered by the other. The planes tried are the horizontal ones and the sides of the two
 * boxes; without any, the solids are one inside the other.
 */
function order(a: Placed, b: Placed, from: V3): -1 | 0 | 1 | null {
  const answers = new Set<-1 | 1>();
  // A horizontal plane: from above, the upper one is in front.
  if (a.high <= b.low + TOUCH) answers.add(from[2] > a.high ? -1 : 1);
  if (b.high <= a.low + TOUCH) answers.add(from[2] > b.high ? 1 : -1);
  for (const [one, other, sign] of [[a, b, 1], [b, a, -1]] as const) {
    one.corners.forEach((p, i) => {
      const q = one.corners[(i + 1) % one.corners.length];
      const length = Math.hypot(q.x - p.x, q.y - p.y);
      const out = (v: { x: number; y: number }) => ((v.x - p.x) * (q.y - p.y) - (v.y - p.y) * (q.x - p.x)) / length;
      if (!other.corners.every((corner) => out(corner) >= -TOUCH)) return;
      // `other` is outside this side of `one`: whoever shares the side with the eye is in front.
      const otherInFront = out({ x: from[0], y: from[1] }) > 0;
      answers.add(otherInFront === (sign === 1) ? -1 : 1);
    });
  }
  if (answers.size === 0) return null;
  // Two planes that disagree: neither covers the other.
  return answers.size === 2 ? 0 : [...answers][0];
}

/** Every part of every solid, from the farthest to the nearest. Solids that pass through each other fail the frame. */
export function drawingOrder(solids: readonly Solid[], camera: Camera): Placed[] {
  const from = eye(camera);
  const parts: Placed[] = solids.flatMap((solid) =>
    solid.parts.map((part) => {
      const { x, y, w, d } = part.box;
      const low = (solid.z ?? 0) + part.z;
      return { solid, part, low, high: low + part.h, corners: roundedRect({ x, y, w, h: d }).map((p) => place(solid, p)) };
    }),
  );
  const behind = parts.map(() => new Set<number>());
  for (let i = 0; i < parts.length; i += 1) {
    for (let j = i + 1; j < parts.length; j += 1) {
      const answer = order(parts[i], parts[j], from);
      if (answer === null) throw new Error(`runtime.render_failed: na cena em perspectiva, "${parts[i].solid.id}" atravessa "${parts[j].solid.id}"`);
      if (answer === -1) behind[j].add(i);
      if (answer === 1) behind[i].add(j);
    }
  }
  const out: Placed[] = [];
  const left = new Set(parts.keys());
  while (left.size > 0) {
    // Without a free one (three that cover each other in a ring) the order of the list decides.
    const next = [...left].find((i) => ![...behind[i]].some((j) => left.has(j))) ?? [...left][0];
    left.delete(next);
    out.push(parts[next]);
  }
  return out;
}
