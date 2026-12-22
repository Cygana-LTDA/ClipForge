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
