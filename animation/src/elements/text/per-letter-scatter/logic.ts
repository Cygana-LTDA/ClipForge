/** Pure state of text.per-letter-scatter (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { random, randomRange } from '../../../time/random.ts';

export const GROUPS = 3;

export interface LetterPose {
  dx: number;
  dy: number;
  /** Degrees. */
  turn: number;
}

/**
 * Pose of a letter. The three groups start one third of the slack apart and all rest by `frames`; the
 * direction and the distance are a hash of the letter's position, never of the frame.
 */
export function letterPose(index: number, frame: number, props: { startAt: number; frames: number; spread: number; tilt: number }, curve: readonly [number, number, number, number], staggerFrames: number): LetterPose {
  const step = Math.min(staggerFrames, Math.floor(props.frames / (GROUPS + 1)));
  const start = props.startAt + (index % GROUPS) * step;
  const gone = 1 - interpolate(frame, [start, props.startAt + props.frames - (GROUPS - 1 - (index % GROUPS)) * step], [0, 1], { easing: cubicBezier(...curve) });
  const angle = random(`scatter-angle-${index}`) * Math.PI * 2;
  // At least 40% of the distance: a letter almost in place looks like a kerning error, not like a loose piece.
  const distance = props.spread * randomRange(`scatter-distance-${index}`, 0.4, 1) * gone;
  return { dx: Math.cos(angle) * distance, dy: Math.sin(angle) * distance, turn: randomRange(`scatter-turn-${index}`, -props.tilt, props.tilt) * gone };
}
