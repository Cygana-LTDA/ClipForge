/** Pure layout of text.scene-title (no React). */
import type { KeywordShape } from '../../../brand/types.ts';
import { advance, balanced, textWidth, type TypeFace } from '../shared/glyphs.ts';

export const TITLE_LINES = 3;
/** On the wide screen two long lines read better than three short ones, and leave the middle of the frame free. */
const WIDE_TITLE_LINES = 2;
const MIN_SIZE = 52;

/** Room of each shape around the word, em. */
export const SHAPE_PADDING: Readonly<Record<KeywordShape, { left: number; right: number }>> = {
  color: { left: 0, right: 0 },
  key: { left: 0.2, right: 0.2 },
  cut: { left: 0.22, right: 0.24 },
  tag: { left: 0.74, right: 0.26 },
  pill: { left: 0.34, right: 0.34 },
};
/** Height of a shape, and how far its middle is under the middle of the line, em: the tail of a `ç` stays inside. */
export const SHAPE_HEIGHT = 1.24;
export const SHAPE_DROP = 0.1;
/** Height of a line, em. A colored word needs no room between the lines. */
export const lineHeightOf = (shape: KeywordShape): number => (shape === 'color' ? 1.1 : 1.34);

export interface TitlePart {
  text: string;
  keyword: boolean;
}

/** Text of the validated prop in words; the marked words are one part, never broken between lines. */
export function titleParts(text: string): TitlePart[] {
  return text
    .split(/(\[\[.*?\]\]\S*)/)
    .flatMap((piece): TitlePart[] =>
      piece.startsWith('[[') ? [{ text: piece.replace('[[', '').replace(']]', ''), keyword: true }] : piece.split(/\s+/).filter((word) => word.length > 0).map((word) => ({ text: word, keyword: false })),
    );
}

export interface PlacedPart extends TitlePart {
  /** Left edge in the line, px, shape included. */
  x: number;
  width: number;
}

export interface TitleLine {
  parts: PlacedPart[];
  width: number;
}

function breakLines(face: TypeFace, parts: readonly TitlePart[], size: number, width: number, shape: KeywordShape): TitleLine[] {
  const pad = SHAPE_PADDING[shape];
  const lines: TitleLine[] = [];
  for (const part of parts) {
    const own = textWidth(face, part.text, size) + (part.keyword ? (pad.left + pad.right) * size : 0);
    const line = lines[lines.length - 1];
    const x = line ? line.width + advance(face, ' ') * size : 0;
    if (line && x + own <= width) {
      line.parts.push({ ...part, x, width: own });
      line.width = x + own;
    } else lines.push({ parts: [{ ...part, x: 0, width: own }], width: own });
  }
  return lines;
}

/** Largest size, down from `max`, at which the title fits the column in three lines; in the horizontal, in two of about the same length. */
export function titleLayout(face: TypeFace, text: string, width: number, max: number, shape: KeywordShape, horizontal = false): { size: number; lines: TitleLine[] } {
  const most = horizontal ? WIDE_TITLE_LINES : TITLE_LINES;
  const parts = titleParts(text);
  for (let size = max; ; size -= 2) {
    const lines = breakLines(face, parts, size, width, shape);
    if (size <= MIN_SIZE || (lines.length <= most && lines.every((line) => line.width <= width))) {
      return { size, lines: horizontal ? balanced(width, (room) => breakLines(face, parts, size, room, shape)) : lines };
    }
  }
}
