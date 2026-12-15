/** Pure helpers of label.chip (no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { ChipAlign } from './manifest.ts';

/**
 * Typeface of a chip. v1 (published in F2/F4) uses the brand's `display` font
 * with wide tracking because the kit had no monospaced font; v2 (F5, approved
 * by the user on 14/12/2026) uses the brand's `mono` token (JetBrains Mono),
 * which is already wide, so the tracking drops. v1 must keep drawing exactly
 * as before: revisions that use it render the same frames.
 */
export interface ChipFace {
  font: 'display' | 'mono';
  /** Letter spacing in em. */
  tracking: number;
}

export const CHIP_FACE_V1: ChipFace = { font: 'display', tracking: 0.16 };
export const CHIP_FACE_V2: ChipFace = { font: 'mono', tracking: 0.04 };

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
