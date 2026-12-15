/** Pure geometry and timing of diagram.pen-cursor (no React). */

import { interpolate } from '../../../time/interpolate.ts';
import type { Pt } from '../path.ts';

export type PencilPart = 'lead' | 'wood' | 'band' | 'body' | 'eraser';

export interface PencilShape {
  part: PencilPart;
  points: Pt[];
}

/** Default tilt: the pencil points down-left at its tip and leans up-right, like a hand writing left to right. */
export const PENCIL_ANGLE_DEG = -58;

/**
 * The pencil as five filled polygons with its TIP at `tip`. Built in a local
 * frame (`a` along the axis from the tip, `c` across) and rotated into the
 * frame with plain trigonometry: no SVG or CSS transform, so every frame is
 * rasterized the same whatever frame was drawn before it.
 *
 * @param size length of the pencil in px
 * @param angleDeg direction of the axis from the tip toward the eraser, degrees (screen coordinates: -58 leans up and to the right)
 */
export function pencilShapes(tip: Pt, size: number, angleDeg: number): PencilShape[] {
  const angle = (angleDeg * Math.PI) / 180;
  const ax = Math.cos(angle);
  const ay = Math.sin(angle);
  const place = (a: number, c: number): Pt => ({ x: tip.x + ax * a * size - ay * c * size, y: tip.y + ay * a * size + ax * c * size });
  const half = 0.062;
  const poly = (part: PencilPart, coords: [number, number][]): PencilShape => ({ part, points: coords.map(([a, c]) => place(a, c)) });
  return [
    poly('body', [
      [0.34, -half],
      [0.93, -half],
      [0.93, half],
      [0.34, half],
    ]),
    poly('band', [
      [0.27, -half],
      [0.34, -half],
      [0.34, half],
      [0.27, half],
    ]),
    poly('eraser', [
      [0.93, -half],
      [1, -half],
      [1, half],
      [0.93, half],
    ]),
    poly('wood', [
      [0.1, -0.028],
      [0.27, -half],
      [0.27, half],
      [0.1, 0.028],
    ]),
    poly('lead', [
      [0, 0],
      [0.1, -0.028],
      [0.1, 0.028],
    ]),
  ];
}

/**
 * Opacity of the pencil of a stroke that draws for `drawFrames`: fully
 * visible while drawing and for `holdFrames` after, then it fades out over
 * `fadeFrames` (0 = it disappears at once). Before the stroke starts: hidden.
 */
export function penOpacity(frame: number, drawFrames: number, holdFrames: number, fadeFrames: number): number {
  if (frame < 0) return 0;
  const end = drawFrames + holdFrames;
  if (frame <= end) return 1;
  if (fadeFrames <= 0) return 0;
  return interpolate(frame, [end, end + fadeFrames], [1, 0]);
}
