/** Pure geometry of motion.clip-wipe (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { Pt } from '../../diagram/path.ts';

const W = 1080;
const H = 1920;

/** 0..1 of the reveal; the first frame already shows a piece, so the cue is visible on its own frame. */
export function wipeProgress(frame: number, start: number, frames: number, curve: readonly [number, number, number, number]): number {
  if (frame < start) return 0;
  return interpolate(frame + 1 - start, [0, frames], [0, 1], { easing: cubicBezier(...curve) });
}

/** Radius that reaches the farthest corner of the frame from the focus. */
export function fullRadius(x: number, y: number): number {
  return Math.hypot(Math.max(x, W - x), Math.max(y, H - y));
}

/**
 * Edge at 45° that enters by the top left corner and leaves by the bottom right one: the polygon already
 * revealed and the line of its front.
 */
export function bandFront(progress: number): { polygon: Pt[]; line: [Pt, Pt] } {
  const reach = progress * (W + H);
  const line: [Pt, Pt] = [{ x: reach, y: 0 }, { x: 0, y: reach }];
  return { polygon: [{ x: 0, y: 0 }, ...line], line };
}
