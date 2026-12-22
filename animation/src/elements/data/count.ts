/** Progress shared by a value that counts and the line or bar that goes with it (pure). */
import { cubicBezier } from '../../time/easing.ts';
import { interpolate } from '../../time/interpolate.ts';

/** 0..1 from `start`, exactly 1 from `start + frames` on: the number and the line stop on the same frame. */
export function countProgress(frame: number, start: number, frames: number, curve: readonly [number, number, number, number]): number {
  return interpolate(frame, [start, start + frames], [0, 1], { easing: cubicBezier(...curve) });
}

/** Value on screen; the last frame gives the number of the data, untouched by the multiplication. */
export function countedValue(value: number, progress: number): number {
  return progress >= 1 ? value : value * progress;
}
