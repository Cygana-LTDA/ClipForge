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

import { AD_FREE_AREA } from '../../../lint/math.ts';
import { placeWords, type PlacedLine, type TypeFace } from '../shared/glyphs.ts';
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

/**
 * From text.caption v5 on the highlight is the brand's: a yellow word on black is a choice of the document, not a default.
 * As a text color it is accentHi, because accent is too dark for a word over the black of every kit.
 */
export const KEYWORD_BRAND_COLOR: Record<CaptionMode, string> = { punch: 'accentHi', minimal: 'accentHi', pill: 'accent', progressive: 'accent' };

/**
 * Brand caption (text.caption v2): the column of AD_FREE_AREA, so the same piece serves organic and ad.
 * Two lines at BRAND_CAPTION_TWO_LINES_MAX, with the padding of the pill, still end above its bottom.
 */
export const BRAND_CAPTION = {
  x: (AD_FREE_AREA.left + AD_FREE_AREA.right) / 2,
  y: 1180,
  width: AD_FREE_AREA.right - AD_FREE_AREA.left,
  size: 64,
  lineHeight: 1.2,
  /** Room of the pill around the text, em. */
  padding: { x: 0.5, top: 0.16, bottom: 0.22 },
} as const;
/** Below this size one line becomes two. */
export const BRAND_CAPTION_ONE_LINE_MIN = 44;
export const BRAND_CAPTION_TWO_LINES_MAX = 48;
/** The lint warns below 32 px. */
export const BRAND_CAPTION_MIN = 32;

/** The window of `window`: as wide as the brand caption and ending where AD_FREE_AREA ends, always with room for two lines. */
export const WINDOW_CAPTION = { width: BRAND_CAPTION.width, height: 208, y: AD_FREE_AREA.bottom - 104, bar: 52, padding: 32, size: 56, lineHeight: 1.2 } as const;

/** Lines and size of the words in the window: up to two lines, smaller only when they do not fit. */
export function windowCaptionLines(face: TypeFace, words: readonly string[], maxSize: number): { size: number; lines: PlacedLine[] } {
  const room = WINDOW_CAPTION.width - 2 * WINDOW_CAPTION.padding;
  const tall = (WINDOW_CAPTION.height - WINDOW_CAPTION.bar - WINDOW_CAPTION.padding / 2) / WINDOW_CAPTION.lineHeight;
  for (let size = Math.min(maxSize, Math.floor(tall)); ; size -= 1) {
    const lines = placeWords(face, words, size, room);
    if (size <= BRAND_CAPTION_MIN || (lines.length * size <= tall && lines.every((line) => line.width <= room))) return { size, lines };
  }
}

/** Lines and size of a brand caption, from the measured advances of the title face: one line while it stays readable, then two. */
export function brandCaptionLines(face: TypeFace, words: readonly string[], maxSize: number, pill: boolean): { size: number; lines: PlacedLine[] } {
  const width = (size: number) => BRAND_CAPTION.width - (pill ? 2 * BRAND_CAPTION.padding.x * size : 0);
  const unit = placeWords(face, words, 1, Number.POSITIVE_INFINITY)[0]?.width ?? 0;
  const one = Math.min(maxSize, Math.floor(BRAND_CAPTION.width / (unit + (pill ? 2 * BRAND_CAPTION.padding.x : 0))));
  if (one >= Math.min(maxSize, BRAND_CAPTION_ONE_LINE_MIN)) return { size: one, lines: placeWords(face, words, one, Number.POSITIVE_INFINITY) };
  let size = Math.min(maxSize, BRAND_CAPTION_TWO_LINES_MAX);
  let lines = placeWords(face, words, size, width(size));
  while (size > BRAND_CAPTION_MIN && (lines.length > 2 || lines.some((line) => line.width > width(size)))) {
    size -= 1;
    lines = placeWords(face, words, size, width(size));
  }
  return { size, lines };
}
