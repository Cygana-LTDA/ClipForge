/** Pure pulse of the speed-badge chevrons (no React). */

/** Frames of one pulse cycle of a chevron, and the delay between neighbours. */
const PULSE_FRAMES = 18;
const PULSE_STAGGER = 4;

/** Opacity of chevron `index` at `frame`: a triangle wave from 0.3 to 1, each chevron a few frames behind the previous. Pure. */
export function chevronOpacity(frame: number, index: number): number {
  const phase = ((((frame - index * PULSE_STAGGER) % PULSE_FRAMES) + PULSE_FRAMES) % PULSE_FRAMES) / PULSE_FRAMES;
  return 0.3 + 0.7 * (1 - Math.abs(2 * phase - 1));
}
