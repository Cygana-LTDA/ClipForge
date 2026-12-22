/** Pure geometry of texture.brand-ground (no React): any frame is computed directly, in any seek order. */
import type { GlowCorner } from '../../../brand/types.ts';
import { cubicPoints, type Pt } from '../../diagram/path.ts';

/** Step of the grid, px: 15 columns in 1080 (the manual does not set one). */
export const CELL = 72;

/** Center of the glow: just inside the corner, drifting toward the middle of the frame over the layer. */
export function glowCenter(corner: GlowCorner, drift: number, progress: number): Pt {
  const left = corner.endsWith('left');
  const top = corner.startsWith('top');
  const step = (drift * Math.max(0, Math.min(1, progress))) / Math.SQRT2;
  return { x: left ? 60 + step : 1020 - step, y: top ? 160 + step : 1760 - step };
}

/** Lines with 45° elbows that cross the frame (AtomX): routes of cable, never the X of the logo. */
export const PATH_ROUTES: readonly (readonly Pt[])[] = [
  [{ x: -20, y: 396 }, { x: 288, y: 396 }, { x: 432, y: 540 }, { x: 1100, y: 540 }],
  [{ x: 1100, y: 1116 }, { x: 792, y: 1116 }, { x: 576, y: 1332 }, { x: 576, y: 1940 }],
  [{ x: 144, y: 1940 }, { x: 144, y: 1548 }, { x: 288, y: 1404 }, { x: 288, y: 828 }, { x: -20, y: 520 }],
];

/** How far the two families of curves start from their crossing, px (IRISAC). */
export const CURVE_APPROACH = 80;

/** Fine curves from the two sides that cross below the middle and draw closer along the layer (IRISAC). */
export function convergingCurves(progress: number): Pt[][] {
  const apart = CURVE_APPROACH * (1 - Math.max(0, Math.min(1, progress)));
  const curves: Pt[][] = [];
  for (let i = 0; i < 3; i++) {
    const shift = i * 64;
    // Mirrored families: the left one arrives from above, the right one from below, and both pass by the crossing.
    curves.push(cubicPoints({ x: -40, y: 420 + shift - apart }, { x: 380, y: 500 + shift - apart }, { x: 560, y: 1240 + shift - apart }, { x: 1120, y: 1300 + shift - apart }, 48));
    curves.push(cubicPoints({ x: 1120, y: 420 + shift + apart }, { x: 700, y: 500 + shift + apart }, { x: 520, y: 1240 + shift + apart }, { x: -40, y: 1300 + shift + apart }, 48));
  }
  return curves;
}

/** Seams of the desk: tiles of three cells (216 px), the rows six cells apart. */
export const DESK = { seam: 4, columns: [216, 432, 648, 864], rows: [96, 528, 960, 1392, 1824] } as const;

/** Far edge of the bench, from left to right, and the two blades (a slant of 160 px in 1000). */
export const BENCH_EDGE: readonly Pt[] = [{ x: -20, y: 1500 }, { x: 1100, y: 960 }];
const blade = (x: number, width: number): Pt[] => [{ x: x + 160, y: 0 }, { x: x + width + 160, y: 0 }, { x: x + width, y: 1000 }, { x, y: 1000 }];
export const BENCH_BLADES: readonly (readonly Pt[])[] = [blade(880, 70), blade(972, 18)];
