/** Pure camera of data.timeline-scroll (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

export interface Camera {
  /** Position along the line, in items: 1.5 is halfway between the second and the third. */
  position: number;
  /** Item that is current: it changes when the camera leaves for it, on its cue. */
  current: number;
}

/** `cues[i]` is the frame in which the camera leaves for item `i`; the first item is there from frame 0. */
export function cameraAt(frame: number, cues: readonly number[], scroll: number, curve: readonly [number, number, number, number]): Camera {
  let current = 0;
  for (let i = 1; i < cues.length; i++) if (frame >= cues[i]) current = i;
  if (current === 0) return { position: 0, current };
  return { current, position: interpolate(frame + 1, [cues[current], cues[current] + scroll], [current - 1, current], { easing: cubicBezier(...curve) }) };
}

/** Cards side by side on the horizontal. */
export const LANE_SLOTS = 3;

/**
 * Item at the first slot of the horizontal line. The current one stays in the middle while there are items on both
 * sides; at the ends the line stops and the highlight walks, so no part of the screen is left empty.
 */
export function laneStart(position: number, count: number): number {
  return Math.min(Math.max(0, count - LANE_SLOTS), Math.max(0, position - 1));
}

/** How far, in items, item `index` is outside the slots: 0 while it is on screen. */
export function laneOutside(index: number, start: number, count: number): number {
  return Math.max(0, start - index, index - (start + Math.min(LANE_SLOTS, count) - 1));
}
