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
 *
 * In the horizontal every mode sits in the caption area every module shares (docs/index.html#formato-video): one line or
 * two, never under WIDE_CAPTION_MIN, because the lying screen is seen smaller.
 */

import { frameFormat } from '../../../frame-formats.ts';
import { AD_FREE_AREA } from '../../../lint/math.ts';
import { balanced, placeWords, textWidth, type PlacedLine, type TypeFace } from '../shared/glyphs.ts';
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
 * Colors of a caption (tokens or hex): what the document chose, or, from v7 on, the brand color that reads over the
 * ground it says is behind. That one comes from the palette itself: on a light surface the tokens `bg` and `fg` trade places.
 */
export function captionColors(mode: CaptionMode, props: { color?: string; keywordColor?: string; keywordTextColor?: string; over?: string }, version: number, palette: Readonly<Record<string, string>> = {}): { text: string; keyword: string; keywordText: string; outline: string } {
  const { over } = props;
  const [ink, paper] = over === undefined ? ['fg', '#000000'] : over === 'light' ? [palette.bg, palette.fg] : [palette.fg, '#000000'];
  const byMode = (version >= 5 ? KEYWORD_BRAND_COLOR : KEYWORD_DEFAULT_COLOR)[mode];
  const text = props.color ?? ink;
  return {
    text,
    keyword: props.keywordColor ?? (over === undefined ? byMode : palette[over === 'light' ? 'accent' : byMode]),
    // The pill of a keyword is as dark over a light picture, so its letters stay light.
    keywordText: props.keywordTextColor ?? (over === 'light' ? paper : text),
    outline: paper,
  };
}

/** Room of the band around the words, em. */
export const CAPTION_BAND = { x: 0.42, y: 0.14 } as const;

/**
 * Brand caption (text.caption v2): the column of AD_FREE_AREA, so the same piece serves organic and ad.
 * Two lines at BRAND_CAPTION_TWO_LINES_MAX, with the padding of the pill, still end above its bottom.
 */
export interface BrandCaptionBox {
  x: number;
  y: number;
  width: number;
  size: number;
  lineHeight: number;
  padding: { x: number; top: number; bottom: number };
  /** Below this size one line becomes two. */
  oneLineMin: number;
  twoLinesMax: number;
  min: number;
  /** Two lines of about the same length. */
  balance?: boolean;
}
export const BRAND_CAPTION = {
  x: (AD_FREE_AREA.left + AD_FREE_AREA.right) / 2,
  y: 1180,
  width: AD_FREE_AREA.right - AD_FREE_AREA.left,
  size: 64,
  lineHeight: 1.2,
  /** Room of the pill around the text, em. */
  padding: { x: 0.5, top: 0.16, bottom: 0.22 },
  oneLineMin: 44,
  twoLinesMax: 48,
  /** The lint warns below 32 px. */
  min: 32,
} as const satisfies BrandCaptionBox;

const WIDE_AREA = frameFormat('horizontal').captionArea!;
export const WIDE_CAPTION_MIN = 56;
/** The same caption in the horizontal: two lines in the pill, with its padding, end inside the caption area. */
export const WIDE_BRAND_CAPTION = {
  ...BRAND_CAPTION,
  x: (WIDE_AREA.left + WIDE_AREA.right) / 2,
  y: (WIDE_AREA.top + WIDE_AREA.bottom) / 2,
  width: WIDE_AREA.right - WIDE_AREA.left,
  size: 68,
  oneLineMin: 64,
  twoLinesMax: 70,
  min: WIDE_CAPTION_MIN,
  balance: true,
} as const satisfies BrandCaptionBox;
export const brandCaptionBox = (horizontal: boolean): BrandCaptionBox => (horizontal ? WIDE_BRAND_CAPTION : BRAND_CAPTION);

/** The window of `window`: as wide as the brand caption and ending where AD_FREE_AREA ends, always with room for two lines. */
export const WINDOW_CAPTION = { width: BRAND_CAPTION.width, height: 208, y: AD_FREE_AREA.bottom - 104, bar: 52, padding: 32, size: 56, lineHeight: 1.2, min: BRAND_CAPTION.min } as const;
export type WindowCaptionBox = { [key in keyof typeof WINDOW_CAPTION]: number };
/** In the horizontal, as tall as the caption area. Narrower than it: a short phrase alone in a window of its whole width looks lost. */
export const WIDE_WINDOW_CAPTION: WindowCaptionBox = { width: 1000, height: WIDE_AREA.bottom - WIDE_AREA.top, y: WIDE_BRAND_CAPTION.y, bar: 44, padding: 36, size: 64, lineHeight: 1.18, min: WIDE_CAPTION_MIN };

/** Lines and size of the words in the window: up to two lines, smaller only when they do not fit. */
export function windowCaptionLines(face: TypeFace, words: readonly string[], maxSize: number, box: WindowCaptionBox = WINDOW_CAPTION): { size: number; lines: PlacedLine[] } {
  const room = box.width - 2 * box.padding;
  const tall = (box.height - box.bar - box.padding / 2) / box.lineHeight;
  for (let size = Math.min(maxSize, Math.floor(tall)); ; size -= 1) {
    const lines = placeWords(face, words, size, room);
    if (size <= box.min || (lines.length * size <= tall && lines.every((line) => line.width <= room))) return { size, lines };
  }
}

/** Lines and size of a brand caption, from the measured advances of the title face: one line while it stays readable, then two. */
export function brandCaptionLines(face: TypeFace, words: readonly string[], maxSize: number, pill: boolean, box: BrandCaptionBox = BRAND_CAPTION): { size: number; lines: PlacedLine[] } {
  const width = (size: number) => box.width - (pill ? 2 * box.padding.x * size : 0);
  const unit = placeWords(face, words, 1, Number.POSITIVE_INFINITY)[0]?.width ?? 0;
  const one = Math.min(maxSize, Math.floor(box.width / (unit + (pill ? 2 * box.padding.x : 0))));
  if (one >= Math.min(maxSize, box.oneLineMin)) return { size: one, lines: placeWords(face, words, one, Number.POSITIVE_INFINITY) };
  let size = Math.min(maxSize, box.twoLinesMax);
  let lines = placeWords(face, words, size, width(size));
  while (size > box.min && (lines.length > 2 || lines.some((line) => line.width > width(size)))) {
    size -= 1;
    lines = placeWords(face, words, size, width(size));
  }
  if (box.balance) lines = balanced(width(size), (room) => placeWords(face, words, size, room));
  return { size, lines };
}

/** Block center of the modes without a brand box, in the horizontal, and the largest size of each one. */
export const WIDE_CAPTION = { x: WIDE_BRAND_CAPTION.x, y: WIDE_BRAND_CAPTION.y, width: WIDE_BRAND_CAPTION.width, height: WIDE_AREA.bottom - WIDE_AREA.top } as const;
export const WIDE_CAPTION_SIZE: Record<CaptionMode, number> = { punch: 124, progressive: 68, pill: 68, minimal: 72 };
/** What the table of advances, measured in the title weight, misses in the weight of each mode. Rounded up: a line may only be shorter than expected. */
const WEIGHT_GROWTH: Record<CaptionMode, number> = { punch: 1.16, progressive: 1.1, pill: 1.1, minimal: 1 };
/** Space between words of CaptionView, em. */
export const CAPTION_WORD_GAP = 0.26;
/** Room of the box around a spoken word (SelectionOutline and its handles), px on each side. */
const BOX_ROOM = 20;
/** Padding of the pill of a keyword, em, the two sides together. */
const KEYWORD_PILL_ROOM = 0.6;

/** Size and lines (indexes of `texts`) of a caption without a brand box in the horizontal: as large as two lines in the caption area take. */
export function wideCaptionLines(face: TypeFace, mode: CaptionMode, texts: readonly string[], keywords: ReadonlySet<number>, maxSize: number, band = false): { size: number; lines: number[][] } {
  const units = texts.map((text, i) => textWidth(face, text, 1) * WEIGHT_GROWTH[mode] + (mode === 'pill' && keywords.has(i) ? KEYWORD_PILL_ROOM : 0));
  const breakAt = (room: number) => {
    const lines: number[][] = [];
    let width = 0;
    units.forEach((unit, i) => {
      const x = width + CAPTION_WORD_GAP;
      if (lines.length > 0 && x + unit <= room) {
        lines[lines.length - 1].push(i);
        width = x + unit;
      } else {
        lines.push([i]);
        width = unit;
      }
    });
    return lines;
  };
  const { lineHeight } = CAPTION_MODE_STYLE[mode];
  for (let size = maxSize; ; size -= 2) {
    const room = (WIDE_CAPTION.width - 2 * BOX_ROOM) / size - (band ? 2 * CAPTION_BAND.x : 0);
    const lines = breakAt(room);
    const fits = lines.length <= 2 && (lines.length * lineHeight + (band ? 2 * CAPTION_BAND.y : 0)) * size + BOX_ROOM <= WIDE_CAPTION.height && units.every((unit) => unit <= room);
    if (fits || size <= Math.min(maxSize, WIDE_CAPTION_MIN)) return { size, lines: balanced(room, breakAt) };
  }
}
