/**
 * Caption placement and type by mode (pure, no React), in 1080 × 1920 px.
 *
 * Positions (docs/motor-animacao.md §8.1 and §6.10):
 * - progressive sits at the top (~19%): its block center is 370, so two lines
 *   of 64 px still start below the conservative top margin (290).
 * - punch, pill and minimal: the references put them at 69–78% of the height,
 *   which is below y 1300, where the caption role of the layout lint starts
 *   to warn (lint.safe_area.conservative). The defaults keep the block above
 *   1300 (centers 1220–1250, ~64–65%); `y` moves a caption to the reference
 *   height at the cost of that warning. Never past 1580 (minimum margin,
 *   blocking).
 * - The block is centered horizontally between 200 px insets, the
 *   conservative right margin (platform buttons), mirrored on the left.
 */

import type { CaptionMode } from './chunks.ts';

export interface CaptionModeStyle {
  /** Block center, px from the top. */
  y: number;
  /** Font size in px (punch: the maximum; it shrinks to fit). */
  size: number;
  weight: number;
  lineHeight: number;
}

export const CAPTION_MODE_STYLE: Record<CaptionMode, CaptionModeStyle> = {
  punch: { y: 1220, size: 124, weight: 900, lineHeight: 1.05 },
  progressive: { y: 370, size: 64, weight: 800, lineHeight: 1.12 },
  pill: { y: 1220, size: 60, weight: 800, lineHeight: 1.3 },
  minimal: { y: 1250, size: 68, weight: 300, lineHeight: 1.1 },
};

export const CAPTION_SIDE_INSET = 200;
export const CAPTION_WIDTH = 1080 - 2 * CAPTION_SIDE_INSET;
/** Minimum px of a punch word after shrinking (the lint floor is 24). */
export const PUNCH_MIN_SIZE = 56;
/**
 * Advance of an uppercase Exo 2 Black glyph, in em, rounded up (measured on
 * the kit's variable font: ~0.66 em on average). Overestimating keeps a long
 * word inside the insets; the layout lint still measures the real line.
 */
export const PUNCH_EM_PER_CHAR = 0.72;

/** Font size of a punch chunk: the mode size, shrunk so the text fits one line of CAPTION_WIDTH. */
export function punchFontSize(text: string, maxSize: number): number {
  const length = Math.max(1, [...text].length);
  const fit = Math.floor(CAPTION_WIDTH / (length * PUNCH_EM_PER_CHAR));
  return Math.max(Math.min(PUNCH_MIN_SIZE, maxSize), Math.min(maxSize, fit));
}

/** Default color of the keyword highlight by mode (punch/minimal: text color; pill: pill fill; progressive: SelectionBox). */
export const KEYWORD_DEFAULT_COLOR: Record<CaptionMode, string> = {
  punch: '#FFD60A',
  minimal: '#FFD60A',
  pill: 'accent',
  progressive: 'accent',
};
