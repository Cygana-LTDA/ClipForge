/** Pure layout of text.acronym-reveal (no React). */
import type { Pt } from '../../diagram/path.ts';
import { COLUMN } from '../shared/column.ts';
import { textWidth, type TypeFace } from '../shared/glyphs.ts';

const LINE = 1.12;
/** Room of the stroke between a letter and its word, with the air on both sides, em of the acronym. */
const LINK = { gap: 0.14, length: 0.5 } as const;

export interface AcronymLayout {
  size: number;
  height: number;
  wordSize: number;
  /** Middle of each letter while the acronym is closed and after it opens. */
  closed: Pt[];
  open: Pt[];
  /** Left edge of the strokes and of the words, the same for every line. */
  linkLeft: number;
  linkWidth: number;
  wordLeft: number;
  wordWidth: number;
  /** Only in the horizontal: how far the stroke and the word of each line are from the ones above, px. */
  shift?: number[];
}

/** The closed acronym is centered in the frame; the open one uses the whole column of text. */
export function acronymLayout(face: TypeFace, items: readonly { letter: string; word: string }[], y: number, maxSize: number): AcronymLayout {
  const units = items.map(({ letter }) => textWidth(face, letter, 1));
  const total = units.reduce((sum, unit) => sum + unit, 0);
  const size = Math.min(maxSize, Math.floor(COLUMN.center.width / total));
  const height = Math.round(size * LINE);
  let x = 540 - (total * size) / 2;
  const closed = units.map((unit) => {
    x += unit * size;
    return { x: x - (unit * size) / 2, y };
  });
  const widest = Math.max(...units) * size;
  const top = y - (height * items.length) / 2;
  const open = items.map((_, i) => ({ x: COLUMN.left.left + widest / 2, y: top + (i + 0.5) * height }));
  const linkLeft = COLUMN.left.left + widest + LINK.gap * size;
  const linkWidth = LINK.length * size;
  const wordLeft = linkLeft + linkWidth + LINK.gap * size;
  const wordWidth = COLUMN.left.left + COLUMN.left.width - wordLeft;
  const wordUnit = Math.max(...items.map(({ word }) => textWidth(face, word, 1)));
  return { size, height, wordSize: Math.min(Math.round(size * 0.6), Math.floor(wordWidth / wordUnit)), closed, open, linkLeft, linkWidth, wordLeft, wordWidth };
}

/** Room of the horizontal: the open lines keep this height and width, and leave the caption free. */
const WIDE = { width: 1600, height: 640, columnGap: 110 } as const;

/**
 * The same acronym on the wide screen: up to three lines in one column, more in two (down the first and then the second),
 * and the whole group in the middle of the frame, because six lines one above the other would be small there.
 */
export function wideAcronymLayout(face: TypeFace, items: readonly { letter: string; word: string }[], y: number, maxSize: number, center: number): AcronymLayout {
  const columns = items.length > 3 ? 2 : 1;
  const rows = Math.ceil(items.length / columns);
  const units = items.map(({ letter }) => textWidth(face, letter, 1));
  const total = units.reduce((sum, unit) => sum + unit, 0);
  const size = Math.min(maxSize, Math.floor(WIDE.width / total), Math.floor(WIDE.height / (rows * LINE)));
  const height = Math.round(size * LINE);
  let x = center - (total * size) / 2;
  const closed = units.map((unit) => {
    x += unit * size;
    return { x: x - (unit * size) / 2, y };
  });
  const widest = Math.max(...units) * size;
  const lead = widest + (2 * LINK.gap + LINK.length) * size;
  const wordUnits = items.map(({ word }) => textWidth(face, word, 1));
  const room = (WIDE.width - WIDE.columnGap * (columns - 1)) / columns - lead;
  const wordSize = Math.min(Math.round(size * 0.6), Math.floor(room / Math.max(...wordUnits)));
  const wordsOf = (column: number) => Math.max(...wordUnits.filter((_, i) => Math.floor(i / rows) === column)) * wordSize;
  const step = lead + wordsOf(0) + WIDE.columnGap;
  const left = center - (columns === 1 ? lead + wordsOf(0) : step + lead + wordsOf(1)) / 2;
  const shift = items.map((_, i) => Math.floor(i / rows) * step);
  const top = y - (height * rows) / 2;
  return {
    size,
    height,
    wordSize,
    closed,
    open: items.map((_, i) => ({ x: left + shift[i] + widest / 2, y: top + ((i % rows) + 0.5) * height })),
    linkLeft: left + widest + LINK.gap * size,
    linkWidth: LINK.length * size,
    wordLeft: left + lead,
    wordWidth: Math.ceil(Math.max(...wordUnits) * wordSize),
    shift,
  };
}
