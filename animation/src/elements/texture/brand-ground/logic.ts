/** Pure geometry of texture.brand-ground (no React): any frame is computed directly, in any seek order. */
import type { GlowCorner } from '../../../brand/types.ts';
import { frameFormat, type FrameFormatName } from '../../../frame-formats.ts';
import { cubicPoints, type Pt } from '../../diagram/path.ts';

/** Step of the grid, px: 15 columns in 1080 (the manual does not set one). */
export const CELL = 72;
/** Where column 0 starts, px. In the horizontal, 24: a line falls on each edge of the text area (96 and 1824) and the two sides end alike. */
export const GRID_LEFT: Readonly<Record<FrameFormatName, number>> = { vertical: 0, horizontal: 24 };
/** Height of the light from above, px: the same share of the frame on both screens. */
export const TOP_LIGHT: Readonly<Record<FrameFormatName, number>> = { vertical: 760, horizontal: 428 };
/** From the edge of the frame to the center of the glow, px: along the short side and along the long one. */
const GLOW_INSET = { short: 60, long: 160 };

/** Center of the glow: just inside the corner, drifting toward the middle of the frame over the layer. */
export function glowCenter(corner: GlowCorner, drift: number, progress: number, format: FrameFormatName = 'vertical'): Pt {
  const { width, height } = frameFormat(format);
  const [insetX, insetY] = width < height ? [GLOW_INSET.short, GLOW_INSET.long] : [GLOW_INSET.long, GLOW_INSET.short];
  const left = corner.endsWith('left');
  const top = corner.startsWith('top');
  const step = (drift * Math.max(0, Math.min(1, progress))) / Math.SQRT2;
  return { x: left ? insetX + step : width - insetX - step, y: top ? insetY + step : height - insetY - step };
}

/** Lines with 45° elbows that cross the frame (AtomX): routes of cable, never the X of the logo. */
export const PATH_ROUTES: Readonly<Record<FrameFormatName, readonly (readonly Pt[])[]>> = {
  vertical: [
    [{ x: -20, y: 396 }, { x: 288, y: 396 }, { x: 432, y: 540 }, { x: 1100, y: 540 }],
    [{ x: 1100, y: 1116 }, { x: 792, y: 1116 }, { x: 576, y: 1332 }, { x: 576, y: 1940 }],
    [{ x: 144, y: 1940 }, { x: 144, y: 1548 }, { x: 288, y: 1404 }, { x: 288, y: 828 }, { x: -20, y: 520 }],
  ],
  // They run along the edges: the middle, where a horizontal scene puts its text, stays clean.
  horizontal: [
    [{ x: -20, y: 324 }, { x: 384, y: 324 }, { x: 600, y: 108 }, { x: 1248, y: 108 }, { x: 1376, y: -20 }],
    [{ x: 1940, y: 396 }, { x: 1680, y: 396 }, { x: 1536, y: 252 }, { x: 1536, y: -20 }],
    [{ x: 1940, y: 756 }, { x: 1752, y: 756 }, { x: 1536, y: 972 }, { x: 960, y: 972 }, { x: 832, y: 1100 }],
    [{ x: -20, y: 684 }, { x: 168, y: 684 }, { x: 312, y: 828 }, { x: 312, y: 1100 }],
  ],
};

/** How far the two families of curves start from their crossing, px (IRISAC). */
export const CURVE_APPROACH = 80;

/** Fine curves from the two sides that cross below the middle and draw closer along the layer (IRISAC). */
export function convergingCurves(progress: number, format: FrameFormatName = 'vertical'): Pt[][] {
  const apart = CURVE_APPROACH * (1 - Math.max(0, Math.min(1, progress)));
  const curves: Pt[][] = [];
  for (let i = 0; i < 3; i++) {
    const shift = i * 64;
    if (format === 'horizontal') {
      // The same crossing lying down: long and shallow, so that each curve goes from side to side inside the frame.
      curves.push(cubicPoints({ x: -40, y: 150 + shift - apart }, { x: 720, y: 190 + shift - apart }, { x: 1000, y: 780 + shift - apart }, { x: 1960, y: 820 + shift - apart }, 64));
      curves.push(cubicPoints({ x: 1960, y: 150 + shift + apart }, { x: 1200, y: 190 + shift + apart }, { x: 920, y: 780 + shift + apart }, { x: -40, y: 820 + shift + apart }, 64));
      continue;
    }
    // Mirrored families: the left one arrives from above, the right one from below, and both pass by the crossing.
    curves.push(cubicPoints({ x: -40, y: 420 + shift - apart }, { x: 380, y: 500 + shift - apart }, { x: 560, y: 1240 + shift - apart }, { x: 1120, y: 1300 + shift - apart }, 48));
    curves.push(cubicPoints({ x: 1120, y: 420 + shift + apart }, { x: 700, y: 500 + shift + apart }, { x: 520, y: 1240 + shift + apart }, { x: -40, y: 1300 + shift + apart }, 48));
  }
  return curves;
}

/** Seams of the desk, 4 px: tiles of 216 × 432, with the long side along the long side of the frame. */
export const DESK_SEAM = 4;
export const DESK: Readonly<Record<FrameFormatName, { columns: readonly number[]; rows: readonly number[] }>> = {
  vertical: { columns: [216, 432, 648, 864], rows: [96, 528, 960, 1392, 1824] },
  horizontal: { columns: [96, 528, 960, 1392, 1824], rows: [216, 432, 648, 864] },
};

/** A slant of 160 px in 1000. */
const blade = (x: number, width: number, height = 1000): Pt[] => [{ x: x + height * 0.16, y: 0 }, { x: x + width + height * 0.16, y: 0 }, { x: x + width, y: height }, { x, y: height }];
/** Far edge of the bench, from left to right, and the two blades. */
export const BENCH: Readonly<Record<FrameFormatName, { edge: readonly Pt[]; blades: readonly (readonly Pt[])[] }>> = {
  vertical: { edge: [{ x: -20, y: 1500 }, { x: 1100, y: 960 }], blades: [blade(880, 70), blade(972, 18)] },
  horizontal: { edge: [{ x: -20, y: 960 }, { x: 1940, y: 600 }], blades: [blade(1610, 70, 640), blade(1702, 18, 640)] },
};
