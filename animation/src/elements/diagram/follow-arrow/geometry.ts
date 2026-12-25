/** Where the arrow is (pure). */
import { headLength } from '../arrow/geometry.ts';
import { MIN_STROKE } from '../draw.ts';

type Place = readonly [number, number];

/** The outline of the head has round corners: this much of the thickness sticks out of its three points. */
const ROUND = 0.25;

/** `far`: from the place to the tip, in pixels. `side`: degrees, 0 to the right of the place and 90 below it. */
export function followArrow(x: number, y: number, side: number, far: number, length: number, thickness: number): { shaft: [Place, Place]; head: [Place, Place, Place]; outline: number } {
  const [ux, uy] = [Math.cos((side * Math.PI) / 180), Math.sin((side * Math.PI) / 180)];
  const at = (along: number, across = 0): Place => [x + ux * along - uy * across, y + uy * along + ux * across];
  const outline = Math.max(MIN_STROKE, thickness * ROUND);
  const size = Math.min(headLength(thickness), length / 2);
  const base = far + size;
  return { shaft: [at(base - size * 0.35), at(far + length - thickness / 2)], head: [at(far + outline / 2), at(base, thickness * 1.5), at(base, -thickness * 1.5)], outline };
}
