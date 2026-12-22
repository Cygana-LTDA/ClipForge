/** What the main characters share: skulls, colors of the clothes and the way from one pose to another. */
import { clamp, ease } from '../../client/cast/canvas.ts';
import type { ArmPose } from '../look.ts';
import type { Rings } from '../space.ts';

export const WIDE: Rings = [[-64, 5, 4, 12], [-60, 17, 16, 28], [-50, 30, 27, 44], [-36, 38, 34, 51], [-16, 40, 37, 52], [4, 40, 38, 47], [20, 38, 38, 36], [32, 33, 37, 22], [42, 25, 34, 8], [50, 13, 28, -6], [54, 3, 22, -14]];
export const LONG: Rings = [[-66, 5, 4, 12], [-62, 17, 16, 28], [-52, 30, 27, 44], [-36, 37, 33, 50], [-14, 38, 36, 50], [6, 37.5, 37, 45], [24, 35, 37, 33], [40, 30, 36, 18], [52, 22, 33, 4], [61, 11, 27, -8], [65, 3, 20, -14]];
export const JAW: Rings = [[-4, 42, 40, 48], [16, 41, 41, 37], [30, 37, 41, 24], [42, 30, 39, 10], [54, 19, 34, -4], [62, 8, 28, -12], [67, 2, 22, -16]];
export const JAW_PLANE = 'M4 65C16 64 28 55 34 44L42 16L37 18C36 30 30 40 22 46C16 51 10 54 4 55Z';

export const CLOTH = { black: '#1F1F23', graphite: '#3A3A41', light: '#DDDDDD', gray: '#B4B4B8', metal: '#8E9096', red: '#BE1622', rose: '#DA4A61', white: '#FFFFFF' } as const;

/** The arms of the speech on the nearer side, `out` being half of the shoulders: an open gesture off the chest, the arm loose, the hand in the pocket. */
export const wide = (out: number): ArmPose => ({ elbow: [-out - 36, -198, 26], hand: [-out - 48, -218, 92], shape: 'open', angle: -112 });
export const loose = (out: number): ArmPose => ({ elbow: [-out - 34, -188, 2], hand: [-out - 26, -132, 22], shape: 'loose', angle: 96 });
export const pocket = (out: number): ArmPose => ({ elbow: [-out - 32, -190, -4], hand: [-out + 4, -149, 22], shape: 'hidden' });

type Way = (k: number) => readonly [number, number];
const both = (at: (k: number) => number): Way => (k) => [at(k), at(k)];
export const WAYS = {
  /** Slow, and settles. */
  settle: both(ease.smooth),
  /** Up and then to the side, at one speed, and stops at once: everything in 90°. */
  square: (k) => [clamp(k * 2 - 1), clamp(k * 2)],
  /** One speed, without a start or a stop. */
  steady: both((k) => k),
  /** Three short strokes, still between them. */
  strokes: both((k) => (k >= 1 ? 1 : (Math.floor(k * 3) + ease.smooth(clamp(((k * 3) % 1) * 1.6))) / 3)),
  /** Soft, a little past the place and back. */
  breathe: both((k) => (k >= 1 ? 1 : 1 + 1.9 * (k - 1) ** 3 + 0.9 * (k - 1) ** 2)),
} satisfies Record<string, Way>;
