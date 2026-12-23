/** Cutting a flat shape by a line and by a convex window (pure). Every scene in perspective cuts with these two. */
import type { Pt } from '../../diagram/path.ts';

/**
 * Which point a cut shape begins with when the line crosses its last side: the next corner, or the crossing. The shape
 * is the same, but the browser smooths the edge of a path a little differently for each beginning, so a scene keeps
 * the one it was approved with (its golden frames tell).
 */
export type Beginning = 'corner' | 'crossing';

/**
 * What of a shape is on the good side of a line: `side` is linear, and 0 or more there. A shape that is all on that side
 * comes back with the same points.
 */
export function cut(points: readonly Pt[], side: (p: Pt) => number, begin: Beginning = 'corner'): Pt[] {
  const crossing = (p: Pt, q: Pt): Pt[] => {
    const [a, b] = [side(p), side(q)];
    return a >= 0 === b >= 0 ? [] : [{ x: p.x + ((q.x - p.x) * a) / (a - b), y: p.y + ((q.y - p.y) * a) / (a - b) }];
  };
  const at = (k: number) => points[(k + points.length) % points.length];
  return points.flatMap((p, k) => {
    const corner = side(p) >= 0 ? [p] : [];
    return begin === 'corner' ? [...corner, ...crossing(p, at(k + 1))] : [...crossing(at(k - 1), p), ...corner];
  });
}

const turnOf = (points: readonly Pt[]) => Math.sign(points.reduce((sum, p, i) => sum + p.x * points[(i + 1) % points.length].y - points[(i + 1) % points.length].x * p.y, 0));

/** The part of a shape inside a convex window, whose points may go around either way. */
export function clip(shape: readonly Pt[], window: readonly Pt[], begin: Beginning = 'corner'): Pt[] {
  const way = turnOf(window);
  return window.reduce<Pt[]>((left, a, i) => {
    const b = window[(i + 1) % window.length];
    return cut(left, (p) => way * ((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)), begin);
  }, [...shape]);
}
