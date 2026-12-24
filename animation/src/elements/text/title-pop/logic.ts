/** Pure layout and scale of text.title-pop (no React). */
import type { BrandMotion } from '../../../brand/types.ts';
import { spring } from '../../../time/spring.ts';
import { COLUMN, WIDE_COLUMN } from '../shared/column.ts';
import { balanced, fitLines, placeWords, type PlacedLine, type TypeFace } from '../shared/glyphs.ts';

export const POP_LINES = 3;
/** Room of the balloon around the text, em. */
export const POP_PADDING = { x: 0.5, y: 0.34 } as const;
/** A spring may pass its target; past this the text would leave the place kept for it. */
const MAX_OVERSHOOT = 0.03;

/** `from` on the first frame, exactly 1 once the spring has settled. */
export function popScale(frame: number, from: number, config: BrandMotion['spring'], fps: number): number {
  if (frame <= 0) return from;
  const scale = Math.min(1 + MAX_OVERSHOOT, from + (1 - from) * spring({ frame, fps, config }));
  return Math.abs(scale - 1) < 0.0005 ? 1 : scale;
}

/** The balloon keeps the room of the overshoot, so even at its largest the text stays in the column. */
export function popLayout(face: TypeFace, text: string, maxSize: number, balloon: boolean, horizontal = false): { size: number; lines: PlacedLine[]; width: number } {
  const words = text.split(/\s+/u).filter(Boolean);
  const room = (horizontal ? WIDE_COLUMN : COLUMN).center.width / (1 + MAX_OVERSHOOT);
  let size = maxSize;
  for (;;) {
    const inner = room - (balloon ? 2 * POP_PADDING.x * size : 0);
    const fitted = fitLines(face, words, inner, horizontal ? 2 : POP_LINES, size);
    if (fitted >= size || size <= 32) {
      const lines = horizontal ? balanced(inner, (width) => placeWords(face, words, size, width)) : placeWords(face, words, size, inner);
      return { size, lines, width: Math.max(...lines.map((line) => line.width)) };
    }
    size -= 2;
  }
}
