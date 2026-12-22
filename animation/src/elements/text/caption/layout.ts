/**
 * Caption placement and type by mode (pure, no React), in 1080 × 1920 px.
 *
 * Positions (docs/index.html#animacao-legendas and #animacao-lint):
 * - progressive sits at the top (~19%): its block center is 370, so two lines
 *   of 64 px still start below the conservative top margin (200; 290 before
 *   15/12/2026).
 * - punch, pill and minimal: the references put them at 69–78% of the height
 *   (y 1325–1500). The caption role of the layout lint warns below y 1460
 *   (lint.safe_area.conservative; y 1300 before 15/12/2026). The defaults keep
 *   the block above 1300 (centers 1220–1250, ~64–65%), unchanged so saved
 *   revisions keep their frames; `y` moves a caption to the reference height,
 *   warning-free down to 1460. Never past 1580 (minimum margin, blocking).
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

/** Smallest size a brand caption shrinks to; past it, the block takes a second line. */
export const BRAND_CAPTION_MIN_SIZE = 44;
/** Average advance of a lowercase letter of the kits' title weights, in em, rounded up. */
const BRAND_EM_PER_CHAR = 0.58;

/** Font size of a brand caption (text.caption v2) that keeps the text in one line of CAPTION_WIDTH. */
export function brandCaptionSize(text: string, maxSize: number, paddingEm: number): number {
  const fit = Math.floor(CAPTION_WIDTH / ([...text].length * BRAND_EM_PER_CHAR + 2 * paddingEm));
  return Math.max(Math.min(BRAND_CAPTION_MIN_SIZE, maxSize), Math.min(maxSize, fit));
}
