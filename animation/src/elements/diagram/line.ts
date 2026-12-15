/**
 * One drawn line with style and arrowheads (pure). Shared by `diagram.line-draw`,
 * `diagram.curved-arrow`, the flowchart and tree connectors and the template.
 */

import { drawSequence, startArrow, styleStrokes, tipArrow, type LineStyle } from './draw.ts';
import { jitter, resample, type PointOn, type Pt } from './path.ts';

export const ARROW_MODES = ['none', 'end', 'both'] as const;
export type ArrowMode = (typeof ARROW_MODES)[number];

/** Peak sideways wobble of a hand-drawn line, px, and the spacing of the points it moves. */
const HAND_AMPLITUDE = 2.4;
const HAND_STEP = 26;

/** The polyline to draw: the given points, or a hand-wobbled copy of them (same seed, same wobble). */
export function linePath(points: readonly Pt[], hand: boolean, seed: string | number): Pt[] {
  return hand ? jitter(resample(points, HAND_STEP), HAND_AMPLITUDE, seed) : points.map((p) => ({ x: p.x, y: p.y }));
}

export interface LineLayers {
  /** Strokes of the line itself (dashed or dotted ones are cut into pieces). */
  lines: Pt[][];
  /** Arrowhead strokes (always solid). */
  heads: Pt[][];
  /** Pencil tip. */
  head: PointOn | null;
}

/** The line at `progress` (0..1): partially drawn, styled, with arrowheads riding its tip. */
export function lineLayers(path: readonly Pt[], style: LineStyle, width: number, arrow: 'none' | 'end' | 'both', progress: number): LineLayers {
  const drawn = drawSequence([path], progress);
  const heads: Pt[][] = [];
  if (arrow !== 'none') {
    const tip = tipArrow(path, progress, width);
    if (tip) heads.push(tip);
  }
  if (arrow === 'both') {
    const start = startArrow(path, progress, width);
    if (start) heads.push(start);
  }
  return { lines: styleStrokes(drawn.strokes, style, width), heads, head: drawn.head };
}
