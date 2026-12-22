/** Pure scale of motion.zoom-pulse (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

/** Up in the first third with the brand's curve, back in the rest with the same curve; exactly 1 outside the pulse. */
export function pulseScale(frame: number, starts: readonly number[], frames: number, peak: number, curve: readonly [number, number, number, number]): number {
  const easing = cubicBezier(...curve);
  const up = Math.max(1, Math.round(frames / 3));
  // The latest pulse that began wins: two close beats restart, they do not add up.
  const start = starts.filter((candidate) => candidate <= frame).reduce((last, candidate) => Math.max(last, candidate), -Infinity);
  const t = frame - start;
  if (t >= frames) return 1;
  return t < up ? interpolate(t + 1, [0, up], [1, peak], { easing }) : interpolate(t + 1, [up, frames], [peak, 1], { easing });
}
