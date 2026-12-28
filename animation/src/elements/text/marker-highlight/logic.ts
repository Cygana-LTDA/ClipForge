/** Pure layout and timing of text.marker-highlight (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { paragraphs, type PlacedLine } from '../shared/glyphs.ts';

export interface MarkedText {
  words: string[];
  /** Word indexes inside [[ ]]. */
  marked: Set<number>;
}

/** Splits the validated rich text in words and remembers which ones are marked; punctuation glued to the mark goes with it. */
export function markedWords(text: string): MarkedText {
  const words: string[] = [];
  const marked = new Set<number>();
  let inside = false;
  for (const raw of text.split(/\s+/).filter((word) => word.length > 0)) {
    if (raw.includes('[[')) inside = true;
    const word = raw.replace('[[', '').replace(']]', '');
    if (inside) marked.add(words.length);
    words.push(word);
    if (raw.includes(']]')) inside = false;
  }
  return { words, marked };
}

/** markedWords() of v2: in the paragraphs the author wrote, with the spaces that do not break. */
export function markedParagraphs(text: string): { texts: string[][]; marked: Set<number> } {
  const marked = new Set<number>();
  let inside = false;
  let index = 0;
  const texts = paragraphs(text).map((words) => words.map((raw) => {
    if (raw.includes('[[')) inside = true;
    if (inside) marked.add(index);
    if (raw.includes(']]')) inside = false;
    index++;
    return raw.replace('[[', '').replace(']]', '');
  }));
  return { texts, marked };
}

export interface Band {
  line: number;
  x: number;
  width: number;
}

/** One band per line that has marked words. */
export function bandsOf(lines: readonly PlacedLine[], marked: ReadonlySet<number>): Band[] {
  return lines.flatMap((line, index) => {
    const own = line.words.filter((word) => marked.has(word.index));
    if (own.length === 0) return [];
    const last = own[own.length - 1];
    return [{ line: index, x: own[0].x, width: last.x + last.width - own[0].x }];
  });
}

/** Width drawn of each band: the marker runs through the lines as one stroke, at the brand's curve. */
export function bandWidths(bands: readonly Band[], frame: number, start: number, frames: number, curve: readonly [number, number, number, number]): number[] {
  const total = bands.reduce((sum, band) => sum + band.width, 0);
  let left = total * interpolate(frame, [start, start + frames], [0, 1], { easing: cubicBezier(...curve) });
  return bands.map((band) => {
    const width = Math.max(0, Math.min(band.width, left));
    left -= band.width;
    return width;
  });
}
