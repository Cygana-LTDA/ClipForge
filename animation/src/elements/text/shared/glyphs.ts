/**
 * Text cut into words and graphemes, with measured advances (pure, no React and no DOM): what the
 * kinetic text elements use to place each letter. Sizes and positions come from the props and from
 * advances.data.ts, so a frame never waits for a measurement.
 *
 * Text placed with these numbers must be drawn with KERNING_OFF: the table has no kerning.
 */
import { GLYPH_ADVANCES } from './advances.data.ts';

/** Style of every text laid out with this table. */
export const KERNING_OFF = { fontKerning: 'none', fontVariantLigatures: 'none' } as const;

const segmenter = new Intl.Segmenter('pt-BR', { granularity: 'grapheme' });

/** User-perceived characters: «ã» written with a combining tilde and an emoji are one piece. */
export function graphemes(text: string): string[] {
  return Array.from(segmenter.segment(text.normalize('NFC')), (part) => part.segment);
}

export interface Glyph {
  char: string;
  /** Position among the drawn letters of the whole text (spaces do not count). */
  index: number;
  word: number;
}

export interface GlyphWord {
  text: string;
  glyphs: Glyph[];
}

/** Words (split on white space, empty ones dropped) and their letters. */
export function splitGlyphs(text: string): GlyphWord[] {
  let index = 0;
  return text
    .split(/\s+/u)
    .filter((word) => word.length > 0)
    .map((word, w) => ({ text: word, glyphs: graphemes(word).map((char) => ({ char, index: index++, word: w })) }));
}

export interface TypeFace {
  family: string;
  weight: number;
}

/** Advance of a letter in em. A letter outside the table counts as wide, so a line never overflows because of it. */
export function advance(face: TypeFace, char: string): number {
  const table = GLYPH_ADVANCES[`${face.family}@${face.weight}`];
  if (!table) throw new Error(`runtime.render_failed: sem larguras medidas de ${face.family} ${face.weight} (scripts/build-glyph-advances.ts)`);
  return (table.advances[char] ?? 1000) / 1000;
}

/** Width in px of one line. */
export function textWidth(face: TypeFace, text: string, size: number): number {
  return graphemes(text).reduce((sum, char) => sum + advance(face, char), 0) * size;
}

/** Letters of a word and the middle of each one, px from the start of the word. */
export function letters(face: TypeFace, text: string, size: number): { char: string; middle: number }[] {
  let x = 0;
  return graphemes(text).map((char) => {
    const width = advance(face, char) * size;
    x += width;
    return { char, middle: x - width / 2 };
  });
}

/** Largest size, up to `max`, at which the line fits `width`. */
export function fitSize(face: TypeFace, text: string, width: number, max: number): number {
  const unit = textWidth(face, text, 1);
  return unit === 0 ? max : Math.min(max, Math.floor(width / unit));
}

export interface PlacedWord {
  /** Index of the word in the input. */
  index: number;
  text: string;
  /** Left edge inside the line, px. */
  x: number;
  width: number;
}

export interface PlacedLine {
  words: PlacedWord[];
  width: number;
}

/** Greedy line breaking on spaces; a word wider than the line stays alone in it. */
export function placeWords(face: TypeFace, words: readonly string[], size: number, width: number): PlacedLine[] {
  const space = advance(face, ' ') * size;
  const lines: PlacedLine[] = [];
  let line: PlacedLine = { words: [], width: 0 };
  words.forEach((text, index) => {
    const wordWidth = textWidth(face, text, size);
    const x = line.words.length === 0 ? 0 : line.width + space;
    if (line.words.length > 0 && x + wordWidth > width) {
      lines.push(line);
      line = { words: [{ index, text, x: 0, width: wordWidth }], width: wordWidth };
      return;
    }
    line.words.push({ index, text, x, width: wordWidth });
    line.width = x + wordWidth;
  });
  if (line.words.length > 0) lines.push(line);
  return lines;
}

/** What breaks a line: any white space, except the ones an author writes so that it does not (U+00A0, U+202F). */
const BREAKING_SPACE = /[^\S\u00A0\u202F]+/u;

/** Words of a text as the author wrote it: line breaks start a paragraph, and a space that does not break stays in its word. */
export function paragraphs(text: string): string[][] {
  // Drawn and measured as a common space: what is never cut here cannot be cut by the browser either.
  return text.split('\n').map((line) => line.split(BREAKING_SPACE).filter((word) => word.length > 0).map((word) => word.replace(/[\u00A0\u202F]/gu, ' '))).filter((words) => words.length > 0);
}

/** placeWords() of each paragraph, one under the other; the words count through all of them. */
export function placeParagraphs(face: TypeFace, texts: readonly (readonly string[])[], size: number, width: number): PlacedLine[] {
  let first = 0;
  return texts.flatMap((words) => {
    const offset = first;
    first += words.length;
    return placeWords(face, words, size, width).map((line) => ({ ...line, words: line.words.map((word) => ({ ...word, index: word.index + offset })) }));
  });
}

/** fitLines() of a text with paragraphs. They never take fewer lines than they are, whatever `maxLines` says. */
export function fitParagraphs(face: TypeFace, texts: readonly (readonly string[])[], width: number, maxLines: number, max: number, min = 32): number {
  for (let size = max; size > min; size -= 2) {
    const lines = placeParagraphs(face, texts, size, width);
    if (lines.length <= Math.max(maxLines, texts.length) && lines.every((line) => line.width <= width)) return size;
  }
  return min;
}

/**
 * The lines `breakAt` gives at the narrowest width that keeps their number. For the wide screen, where a greedy break
 * leaves one word alone under a full line. `breakAt` never gives fewer lines for less width.
 */
export function balanced<Line>(width: number, breakAt: (width: number) => Line[]): Line[] {
  const { length } = breakAt(width);
  if (length < 2) return breakAt(width);
  let low = 0;
  let high = width;
  for (let step = 0; step < 14; step++) {
    const middle = (low + high) / 2;
    if (breakAt(middle).length > length) low = middle;
    else high = middle;
  }
  return breakAt(high);
}

/** Largest size at which the words fit `width` in at most `maxLines` lines, from `max` down to `min` in steps of 2 px. */
export function fitLines(face: TypeFace, words: readonly string[], width: number, maxLines: number, max: number, min = 32): number {
  for (let size = max; size > min; size -= 2) {
    const lines = placeWords(face, words, size, width);
    if (lines.length <= maxLines && lines.every((line) => line.width <= width)) return size;
  }
  return min;
}
