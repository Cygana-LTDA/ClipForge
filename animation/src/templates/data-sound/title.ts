/** Lines and size of the title of a DataSound metric, from v4 on (pure). */
import { balanced, fitLines, placeWords, type TypeFace } from '../../elements/text/shared/glyphs.ts';

export interface TitleRoom {
  /** px, without what the letter spacing takes. */
  width: number;
  maxLines: number;
  most: number;
  least: number;
}

/**
 * One line when the title fits in it, a little smaller at most; otherwise lines of about the same length, so no word is
 * left alone in the last one. The versions before v4 chose the size by the number of letters.
 */
export function titleLines(face: TypeFace, title: string, { width, maxLines, most, least }: TitleRoom): { size: number; lines: string[] } {
  const words = title.split(/\s+/u).filter((word) => word !== '');
  const single = Math.round(most * 0.9);
  for (let size = most; size >= single; size -= 1) {
    const [line, ...rest] = placeWords(face, words, size, width);
    if (line !== undefined && rest.length === 0 && line.width <= width) return { size, lines: [words.join(' ')] };
  }
  const size = fitLines(face, words, width, maxLines, most, least);
  const lines = balanced(width, (room) => placeWords(face, words, size, room));
  return { size, lines: lines.map((line) => line.words.map(({ text }) => text).join(' ')) };
}
