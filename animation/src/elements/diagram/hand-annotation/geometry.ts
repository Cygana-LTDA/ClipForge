/** Pure geometry of diagram.hand-annotation (no React): hand-drawn circle, underline and scribble around a target box. */

import { random } from '../../../time/random.ts';
import { drawSequence, type Sequence } from '../draw.ts';
import { ellipsePoints, jitter, quadraticPoints, type Pt } from '../path.ts';

export const ANNOTATION_KINDS = ['circle', 'underline', 'scribble'] as const;
export type AnnotationKind = (typeof ANNOTATION_KINDS)[number];

export interface TargetBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

/**
 * Strokes of the annotation, in drawing order, for a target box `pad` px
 * away. The shapes are deliberately imperfect (a circle that overshoots its
 * start, an underline that drifts, a scribble that wanders) and the
 * imperfection comes from `random(seed)`, so it is the same on every frame
 * and every render.
 */
export function annotationStrokes(kind: AnnotationKind, box: TargetBox, pad: number, seed: number): Pt[][] {
  const left = box.x - pad;
  const right = box.x + box.width + pad;
  const top = box.y - pad;
  const bottom = box.y + box.height + pad;
  const r = (key: string) => random(`annotation:${seed}:${key}`);
  switch (kind) {
    case 'circle': {
      const cx = box.x + box.width / 2;
      const cy = box.y + box.height / 2;
      // The ellipse clears the box corners: radii scaled by sqrt(2), so text in the corners is inside.
      const rx = (box.width / 2 + pad) * 1.18;
      const ry = (box.height / 2 + pad) * 1.22;
      const start = -Math.PI * (0.62 + r('start') * 0.2);
      const sweep = Math.PI * 2 * 1.1;
      const phase = r('phase') * Math.PI * 2;
      const points = ellipsePoints(cx, cy, rx, ry, start, sweep, 72).map((p, i) => {
        // Radius drifts outward along the turn (the second pass lands outside the start) with a slow wobble.
        const t = i / 72;
        const scale = 0.97 + 0.07 * t + 0.014 * Math.sin(3 * (start + sweep * t) + phase);
        return { x: cx + (p.x - cx) * scale, y: cy + (p.y - cy) * scale };
      });
      return [points];
    }
    case 'underline': {
      const drift = (r('drift') - 0.5) * 14;
      const firstY = bottom + 4;
      const first = quadraticPoints({ x: left, y: firstY }, { x: (left + right) / 2, y: firstY + drift * 0.6 + 4 }, { x: right, y: firstY + drift }, 24);
      const secondY = firstY + 14;
      const second = quadraticPoints({ x: right - (right - left) * 0.12, y: secondY + drift * 0.4 }, { x: (left + right) / 2, y: secondY - 3 }, { x: left + (right - left) * 0.2, y: secondY }, 24);
      return [first, second];
    }
    case 'scribble': {
      const rows = Math.max(3, Math.min(9, Math.round((bottom - top) / 26)));
      const zigzag: Pt[] = [];
      for (let k = 0; k < rows; k++) {
        const y = top + ((bottom - top) * (k + 0.5)) / rows;
        const leftToRight = k % 2 === 0;
        zigzag.push({ x: leftToRight ? left : right, y }, { x: leftToRight ? right : left, y: y + (bottom - top) / rows / 3 });
      }
      return [jitter(zigzag, 5, `annotation:${seed}:scribble`)];
    }
  }
}

/** The annotation drawn up to `progress` (0..1), with the pencil tip. */
export function annotationDrawing(kind: AnnotationKind, box: TargetBox, pad: number, seed: number, progress: number): Sequence {
  return drawSequence(annotationStrokes(kind, box, pad, seed), progress);
}
