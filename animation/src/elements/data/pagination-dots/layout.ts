/**
 * Layout of PaginationDots (pure). The active dot grows from a circle into a
 * pill during the first frames of its segment; the row stays centered on
 * `centerX` while it grows, so the other dots slide apart a little.
 */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

export interface DotsGeometry {
  /** Dot diameter. */
  dot: number;
  gap: number;
  /** Width of the active pill once grown. */
  activeWidth: number;
  /** Frames the active dot takes to grow. */
  growFrames: number;
}

export const DEFAULT_DOTS: DotsGeometry = { dot: 14, gap: 16, activeWidth: 44, growFrames: 8 };
/** The horizontal is seen smaller: a dot of 14 px goes away. */
export const WIDE_DOTS: DotsGeometry = { dot: 20, gap: 22, activeWidth: 62, growFrames: 8 };

export interface DotBox {
  left: number;
  width: number;
  active: boolean;
}

/**
 * Boxes of `count` dots centered on `centerX`. `active` is 0-based; a value
 * outside 0..count-1 highlights none.
 */
export function paginationLayout(count: number, active: number, frame: number, centerX: number, geometry: DotsGeometry = DEFAULT_DOTS): DotBox[] {
  if (count < 1) return [];
  const grow = interpolate(frame, [0, Math.max(1, geometry.growFrames)], [geometry.dot, geometry.activeWidth], {
    easing: Easing.out(Easing.cubic),
  });
  const widths = Array.from({ length: count }, (_, i) => (i === active ? grow : geometry.dot));
  const total = widths.reduce((sum, w) => sum + w, 0) + geometry.gap * (count - 1);
  let left = centerX - total / 2;
  return widths.map((width, i) => {
    const box = { left, width, active: i === active };
    left += width + geometry.gap;
    return box;
  });
}
