/**
 * Everything the chart and its counters need at one frame, computed once.
 * Shared by the `data.line-chart` element and the DataSound templates so the
 * year/value counters follow exactly the head that the chart draws.
 */

import { drawProgress, headX, valueAt, visiblePolyline, yDomainAt, type Curve, type Point } from './math.ts';

/**
 * Look-ahead of the Y rescale for STEP curves, in frames (see
 * ScaleOptions.lookahead). A linear curve's running peak is continuous, so it
 * uses no look-ahead: the head sits exactly on the top while it sets a new
 * peak (with look-ahead, a steep line stayed visibly below the top in the
 * F2 previews). A step curve jumps, and the look-ahead turns the jump into a
 * short ramp. Part of the visual behaviour of data.line-chart v1 and
 * data-sound.* v1.
 */
export const SCALE_LOOKAHEAD_FRAMES = 8;

export function scaleLookahead(curve: Curve): number {
  return curve === 'step' ? SCALE_LOOKAHEAD_FRAMES : 0;
}

export interface ChartFrameState {
  progress: number;
  /** x of the head (data units). */
  head: number;
  /** Series value at the head. */
  value: number;
  domain: { min: number; max: number };
  xRange: { min: number; max: number };
  /** Drawn vertices in data units, head last. */
  vertices: [number, number][];
}

export function chartFrameState(
  points: readonly Point[],
  curve: Curve,
  frame: number,
  durationInFrames: number,
  holdFrames: number,
): ChartFrameState {
  const progress = drawProgress(frame, durationInFrames, holdFrames);
  const head = headX(points, progress);
  return {
    progress,
    head,
    value: valueAt(points, head, curve),
    domain: yDomainAt(points, frame, { curve, durationInFrames, holdFrames, lookahead: scaleLookahead(curve) }),
    xRange: { min: points[0][0], max: points[points.length - 1][0] },
    vertices: visiblePolyline(points, head, curve),
  };
}
