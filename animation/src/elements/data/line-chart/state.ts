/**
 * Everything the chart and its counters need at one frame, computed once.
 * Shared by the `data.line-chart` element and the DataSound templates so the
 * year/value counters follow exactly the head that the chart draws.
 */

import type { YScale } from '../shared-props.ts';
import { drawProgress, headX, valueAt, visiblePolyline, yDomainAt, type Curve, type Point } from './math.ts';

/**
 * Look-ahead of the Y rescale (yScale `rescale`) for STEP curves, in frames (see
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

/**
 * Domain of the `fixed` scale: the rescale domain of the LAST frame, i.e.
 * [min(0, series min), series max] (flat series get a unit of height). It is
 * computed through yDomainAt on purpose: the Sonify `series` scale (and its C#
 * twin AnimationSonify) normalizes by exactly this value, so the pitch follows
 * the drawn head height bit for bit. No headroom is added: the top dashed
 * guide sits at the peak, and the head glow is not clipped because the chart
 * SVG covers the whole frame.
 */
export function fixedYDomain(points: readonly Point[], curve: Curve, durationInFrames: number, holdFrames: number): { min: number; max: number } {
  return yDomainAt(points, durationInFrames - 1, { curve, durationInFrames, holdFrames, lookahead: scaleLookahead(curve) });
}

export type { YScale };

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
  yScale: YScale,
): ChartFrameState {
  const progress = drawProgress(frame, durationInFrames, holdFrames);
  const head = headX(points, progress);
  return {
    progress,
    head,
    value: valueAt(points, head, curve),
    // Fixed: constant for every frame of the layer, so neither the line nor the head can jitter from a rescale.
    domain:
      yScale === 'fixed'
        ? fixedYDomain(points, curve, durationInFrames, holdFrames)
        : yDomainAt(points, frame, { curve, durationInFrames, holdFrames, lookahead: scaleLookahead(curve) }),
    xRange: { min: points[0][0], max: points[points.length - 1][0] },
    vertices: visiblePolyline(points, head, curve),
  };
}
