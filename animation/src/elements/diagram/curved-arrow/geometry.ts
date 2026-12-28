/** Pure geometry of diagram.curved-arrow (no React). */

import { pointOnPolyline, polylineLength, quadraticPoints, type Pt } from '../path.ts';

export interface CurveEnds {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

/**
 * The arrow's path: a quadratic Bezier whose control point sits `bend` px to
 * the right of the chord's midpoint, for someone facing the way the arrow
 * goes (screen coordinates: for an arrow pointing east, positive bends it
 * south). The curve itself bulges `bend / 2` from the chord. 0 is a straight
 * arrow. A zero-length chord has no direction: it stays a point.
 */
export function curvePath({ x1, y1, x2, y2 }: CurveEnds, bend: number): Pt[] {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const length = Math.hypot(dx, dy);
  const mid = { x: (x1 + x2) / 2, y: (y1 + y2) / 2 };
  if (length === 0) return [{ x: x1, y: y1 }];
  const control = { x: mid.x + (-dy / length) * bend, y: mid.y + (dx / length) * bend };
  return quadraticPoints({ x: x1, y: y1 }, control, { x: x2, y: y2 }, 48);
}

/** Where the counter badge sits: the middle of the curve. */
export function curveMiddle(path: readonly Pt[]): Pt {
  const mid = pointOnPolyline(path, polylineLength(path) / 2);
  return { x: mid.x, y: mid.y };
}

/** Progress at which the counter badge starts to appear: once the tip passed the middle. */
export const COUNTER_AT = 0.5;
export const COUNTER_RADIUS = 26;
/** Radius of the badge from the size of the number, of the versions where the author chooses it. */
export const COUNTER_ROOM = 0.93;
