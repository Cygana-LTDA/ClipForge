/** Pure geometry and timing of diagram.arrow (no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

export interface ArrowGeometry {
  /** Tip of the drawn part (the arrowhead point). */
  tipX: number;
  tipY: number;
  /** Where the shaft ends (the base of the head), so the shaft never pokes through the head's point. */
  shaftX: number;
  shaftY: number;
  /** Three corners of the head triangle, as an SVG points string. */
  head: string;
  /** Head scale (it pops in when the shaft arrives); the head corners already include it. */
  headScale: number;
}

/** Arrowhead length for a shaft of this thickness. */
export function headLength(thickness: number): number {
  return Math.round(thickness * 2.6);
}

/** Progress of the shaft (0–1, ease-out over `drawFrames`; 0 frames = fully drawn). */
export function arrowProgress(frame: number, drawFrames: number): number {
  if (drawFrames <= 0) return 1;
  return interpolate(frame, [0, drawFrames], [0, 1], { easing: Easing.out(Easing.cubic) });
}

/** Head pop: 0 until the shaft arrived, then grows to 1 over 5 frames with a small overshoot. */
export function headScaleAt(frame: number, drawFrames: number): number {
  if (drawFrames <= 0) return 1;
  return interpolate(frame, [drawFrames - 1, drawFrames + 4], [0, 1], { easing: Easing.out(Easing.back(2)) });
}

/**
 * Geometry of the arrow at `progress` of its length. A zero-length arrow
 * (tail = tip) points right so it still has a defined direction.
 */
export function arrowGeometry(x1: number, y1: number, x2: number, y2: number, thickness: number, progress: number, headScale: number): ArrowGeometry {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const length = Math.hypot(dx, dy);
  const ux = length === 0 ? 1 : dx / length;
  const uy = length === 0 ? 0 : dy / length;
  const drawn = length * progress;
  const tipX = x1 + ux * drawn;
  const tipY = y1 + uy * drawn;
  // The head never exceeds half of what is drawn, so a short arrow is all head instead of a stub.
  const hl = Math.min(headLength(thickness), Math.max(drawn * 0.5, thickness)) * headScale;
  const baseX = tipX - ux * hl;
  const baseY = tipY - uy * hl;
  const half = thickness * 1.5 * headScale;
  const nx = -uy;
  const ny = ux;
  const head = `${tipX.toFixed(2)},${tipY.toFixed(2)} ${(baseX + nx * half).toFixed(2)},${(baseY + ny * half).toFixed(2)} ${(baseX - nx * half).toFixed(2)},${(baseY - ny * half).toFixed(2)}`;
  return { tipX, tipY, shaftX: baseX + ux * (hl * 0.35), shaftY: baseY + uy * (hl * 0.35), head, headScale };
}
