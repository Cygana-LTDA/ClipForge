/** Thick cable laid on a flat place, with 45° elbows, filled up to a point of its way (pure). */
import { pointOnPolyline, polylineLength, type Pt } from '../../diagram/path.ts';
import { prism, type Body, type Material, type Plane } from './body.ts';

type Piece = Omit<Body, 'id'>;

const LONG = 0.5;

/** The part of a way between two lengths of it. */
export function stretch(points: readonly Pt[], from: number, to: number): Pt[] {
  const [a, b] = [Math.max(0, from), Math.min(polylineLength(points), to)];
  if (b - a < LONG) return [];
  const out: Pt[] = [pointOnPolyline(points, a)];
  let walked = 0;
  for (let i = 1; i < points.length - 1; i += 1) {
    walked += Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y);
    if (walked > a + LONG && walked < b - LONG) out.push(points[i]);
  }
  out.push(pointOnPolyline(points, b));
  return out.map(({ x, y }) => ({ x, y }));
}

/** Both edges of a ribbon this wide. At an elbow they meet on the line that cuts the angle in two. */
function edges(points: readonly Pt[], width: number): { left: Pt[]; right: Pt[] } {
  const ways = points.slice(1).map((p, i) => {
    const length = Math.hypot(p.x - points[i].x, p.y - points[i].y);
    return { x: (p.x - points[i].x) / length, y: (p.y - points[i].y) / length };
  });
  const across = points.map((_, i) => {
    const [a, b] = [ways[Math.max(0, i - 1)], ways[Math.min(ways.length - 1, i)]];
    const normal = { x: -(a.y + b.y) / 2, y: (a.x + b.x) / 2 };
    const square = normal.x * normal.x + normal.y * normal.y;
    return { x: normal.x / square, y: normal.y / square };
  });
  const side = (by: number) => points.map((p, i) => ({ x: p.x + across[i].x * by, y: p.y + across[i].y * by }));
  return { left: side(-width / 2), right: side(width / 2) };
}

/** A strip of one material on a plane, from `from` px out of it. A way without length draws nothing. */
export function strip(plane: Plane, points: readonly Pt[], width: number, depth: number, material: Material, from = 0): Piece {
  if (points.length < 2) return { hulls: [], paint: [] };
  const { left, right } = edges(points, width);
  return prism(plane, [...left, ...[...right].reverse()], depth, material, { from, convex: left.slice(1).map((p, i) => [left[i], p, right[i + 1], right[i]]) });
}

export interface CableLook {
  /** The outline of the cable, always there: the red never touches the wall. */
  jacket: Material;
  off: Material;
  lit: Material;
  /** The first px of the light. */
  tip: Material;
}

export const CABLE = { width: 40, core: 26, jacket: 9, depth: 15, tip: 54 } as const;

/** A cable on a plane, lit from its beginning up to `lit` px of its way. */
export function cable(plane: Plane, points: readonly Pt[], lit: number, look: CableLook, { tip = true } = {}): Piece {
  const total = polylineLength(points);
  const at = Math.max(0, Math.min(total, lit));
  // The tip leaves by the end of the cable instead of stopping on it.
  const head = tip && lit > 0 ? Math.max(0, Math.min(at, lit - CABLE.tip)) : at;
  const core = (from: number, to: number, material: Material) => strip(plane, stretch(points, from, to), CABLE.core, CABLE.depth, material, CABLE.jacket);
  const pieces = [strip(plane, points, CABLE.width, CABLE.jacket, look.jacket), core(at, total, look.off), core(0, head, look.lit), core(head, at, look.tip)];
  return { hulls: pieces.flatMap((p) => p.hulls), paint: pieces.flatMap((p) => p.paint) };
}
