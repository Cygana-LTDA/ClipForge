/** Pure helpers of label.chip (no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { ChipAlign } from './manifest.ts';

/** Chip text as drawn: trimmed, uppercase. */
export function chipText(text: string): string {
  return text.trim().toUpperCase();
}

/** Horizontal translate that puts the chip's left edge, center or right edge on the anchor x. */
export function chipTranslateX(align: ChipAlign): string {
  return align === 'left' ? '0%' : align === 'right' ? '-100%' : '-50%';
}

/** Entrance: fades in and rises 10 px over `enterFrames` (0 = static). */
export function chipEntrance(frame: number, enterFrames: number): { opacity: number; dy: number } {
  if (enterFrames <= 0) return { opacity: 1, dy: 0 };
  return {
    opacity: interpolate(frame, [0, enterFrames], [0, 1]),
    dy: interpolate(frame, [0, enterFrames], [10, 0], { easing: Easing.out(Easing.cubic) }),
  };
}
