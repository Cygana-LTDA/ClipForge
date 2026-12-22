/** Dashed outline of a closed shape on a face (pure): one line for each dash, so the dashes follow the slant of the face. */
import type { Pt } from '../../diagram/path.ts';
import type { Mark } from './marks.ts';

export function dashed(points: readonly Pt[], color: string, width: number, on: number, off: number): Mark[] {
  const out: Mark[] = [];
  let left = on;
  let drawing = true;
  let piece: Pt[] = [points[0]];
  points.forEach((from, i) => {
    const to = points[(i + 1) % points.length];
    const length = Math.hypot(to.x - from.x, to.y - from.y);
    let done = 0;
    while (length - done > left) {
      done += left;
      const p = { x: from.x + ((to.x - from.x) * done) / length, y: from.y + ((to.y - from.y) * done) / length };
      if (drawing) out.push({ kind: 'line', points: [...piece, p], color, width });
      piece = [p];
      drawing = !drawing;
      left = drawing ? on : off;
    }
    left -= length - done;
    piece.push(to);
  });
  return out;
}
