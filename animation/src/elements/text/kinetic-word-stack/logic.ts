/** Pure layout of text.kinetic-word-stack (no React). */
import type { BrandGesture } from '../../../brand/types.ts';
import type { Margins } from '../../../lint/math.ts';

/**
 * How far a gesture may go without a word passing the side margins: `left` and `right` are the edges of the widest line
 * at rest. Only the paths that come from a side need room, and only two of them ever use the right one.
 */
export function travelWithin(path: BrandGesture['path'], travelPx: number, { left, right }: { left: number; right: number }, margins: Pick<Margins, 'left' | 'right'>, width: number): number {
  if (path === 'mask' || path === 'drop') return travelPx;
  const before = left - margins.left;
  const after = path === 'arc' || path === 'radial' ? width - margins.right - right : travelPx;
  return Math.min(travelPx, Math.max(0, before), Math.max(0, after));
}
