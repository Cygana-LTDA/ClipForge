/**
 * A lamp with a hard edge (pure): where its cone falls on any plane, and a face that shows one drawing in the dark and
 * another one where the light is. The light is a shape and not a glow: no gradient and no blur.
 */
import type { Pt } from '../../diagram/path.ts';
import { on, type Plane } from './body.ts';
import type { V3 } from './camera.ts';
import type { Mark } from './marks.ts';
import { clip } from './clip.ts';
import { hull } from './solid.ts';

export interface Lamp {
  at: V3;
  /** Point in the middle of the light. */
  to: V3;
  /** Half of the opening, degrees. */
  half: number;
}

const RAD = Math.PI / 180;
const RAYS = 96;
/** A ray that never reaches the plane stops here, px: far beyond any face or floor. */
const FAR = 60000;

const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const minus = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (v: V3): V3 => {
  const length = Math.hypot(...v);
  return [v[0] / length, v[1] / length, v[2] / length];
};

/** Outline of the light on a plane, in the px of the plane. */
export function pool({ at, to, half }: Lamp, plane: Plane): Pt[] {
  const way = unit(minus(to, at));
  const side = unit(cross(way, [0, 0, 1]));
  const up = cross(side, way);
  const open = Math.tan(half * RAD);
  const height = dot(minus(at, plane.o), plane.n);
  return hull(
    Array.from({ length: RAYS }, (_, i) => {
      const [c, s] = [Math.cos((i * 2 * Math.PI) / RAYS) * open, Math.sin((i * 2 * Math.PI) / RAYS) * open];
      const ray: V3 = [way[0] + side[0] * c + up[0] * s, way[1] + side[1] * c + up[1] * s, way[2] + side[2] * c + up[2] * s];
      const falls = -dot(ray, plane.n);
      const t = Math.min(FAR, falls > 1e-6 ? height / falls : FAR);
      const p = minus([at[0] + ray[0] * t, at[1] + ray[1] * t, at[2] + ray[2] * t], plane.o);
      return { x: dot(p, plane.u), y: dot(p, plane.v) };
    }),
  );
}

/** Is all of a face, from its corner, in the light? */
export function isLit({ at, to, half }: Lamp, plane: Plane, w: number, h: number): boolean {
  const way = unit(minus(to, at));
  return [[0, 0], [w, 0], [w, h], [0, h]].every(([x, y]) => dot(unit(minus(on(plane, { x, y }), at)), way) >= Math.cos(half * RAD));
}

function bounds(points: readonly Pt[]) {
  const [x, y] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { left: Math.min(...x), right: Math.max(...x), top: Math.min(...y), bottom: Math.max(...y) };
}

/** Areas of a drawing, cut by a convex shape. */
export function within(window: readonly Pt[], marks: readonly Mark[]): Mark[] {
  if (window.length < 3) return [];
  const view = bounds(window);
  return marks.flatMap((mark): Mark[] => {
    if (mark.kind !== 'area') throw new Error(`runtime.render_failed: a luz não corta um desenho do tipo "${mark.kind}"`);
    const box = bounds(mark.points);
    if (box.right <= view.left || box.left >= view.right || box.bottom <= view.top || box.top >= view.bottom) return [];
    const points = clip(mark.points, window, 'crossing');
    return points.length > 2 ? [{ ...mark, points }] : [];
  });
}

/** What a face shows: `dark` where there is no light, `ready` where it is. */
export function inTwoStates(face: readonly Pt[], light: readonly Pt[], lit: boolean, dark: readonly Mark[], ready: readonly Mark[]): Mark[] {
  return lit ? [...ready] : [...dark, ...within(clip(face, light, 'crossing'), ready)];
}
