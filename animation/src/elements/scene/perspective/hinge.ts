/** Leaves that fold on a hinge, and cut stones with flat faces (pure), as pieces of `body.ts`. */
import type { Pt } from '../../diagram/path.ts';
import { on, prism, type Body, type Hull, type Material, type Paint, type Plane } from './body.ts';
import type { V3 } from './camera.ts';
import type { Mark } from './marks.ts';

type Piece = Omit<Body, 'id'>;

const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const minus = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (v: V3): V3 => {
  const length = Math.hypot(...v);
  return [v[0] / length, v[1] / length, v[2] / length];
};

/**
 * The inner face of a leaf whose hinge goes from `a` to `b` on a table at height 0. `degrees` 0: folded over the table,
 * on the left of who goes from `a` to `b`, face down; 180: open to the other side, face up. The px start at `a`: along
 * the hinge, then away from it.
 */
export function hinged(a: Pt, b: Pt, degrees: number): Plane {
  const length = Math.hypot(b.x - a.x, b.y - a.y);
  const u: V3 = [(b.x - a.x) / length, (b.y - a.y) / length, 0];
  const [c, s] = [Math.cos((degrees * Math.PI) / 180), Math.sin((degrees * Math.PI) / 180)];
  const v: V3 = [u[1] * c, -u[0] * c, s];
  return { o: [a.x, a.y, 0], u, v, n: cross(u, v) };
}

/** A point of the world on a plane, in its px. */
export const onPlane = ({ o, u, v }: Plane, p: V3): Pt => ({ x: dot(minus(p, o), u), y: dot(minus(p, o), v) });

export interface Leaf {
  inner: string;
  outer: string;
  sides: Material;
  marks?: readonly Mark[];
  back?: readonly Mark[];
}

/** A plate with a color on each face; its thickness is behind the inner one. `bounds`: other planes it never crosses. */
export function leaf(plane: Plane, outline: readonly Pt[], thickness: number, { inner, outer, sides, marks = [], back = [] }: Leaf, bounds: Hull['planes'] = []): Piece {
  const { hulls, paint } = prism(plane, outline, thickness, sides, { from: -thickness });
  const behind: Plane = { ...plane, o: on(plane, { x: 0, y: 0 }, -thickness), n: [-plane.n[0], -plane.n[1], -plane.n[2]] };
  return {
    hulls: hulls.map((hull) => ({ ...hull, planes: [...hull.planes, ...bounds] })),
    paint: [
      ...paint.slice(0, -1).map((one): Paint => (one.kind === 'under' ? { ...one, fill: sides.front } : one)),
      { kind: 'marks', plane, marks: [{ kind: 'area', points: outline, fill: inner }, ...marks] },
      { kind: 'marks', plane: behind, marks: [{ kind: 'area', points: outline, fill: outer }, ...back] },
    ],
  };
}

/** A convex stone: its corners, and its faces as indexes of corners. `fill` gives the color of a face by the way it looks. */
export function stone(corners: readonly V3[], faces: readonly (readonly number[])[], fill: (normal: V3, face: number) => string): Piece {
  const middle = corners.reduce<V3>((sum, p) => [sum[0] + p[0] / corners.length, sum[1] + p[1] / corners.length, sum[2] + p[2] / corners.length], [0, 0, 0]);
  const cut = faces.map((face, i) => {
    const points = face.map((k) => corners[k]);
    const way = unit(cross(minus(points[1], points[0]), minus(points[2], points[0])));
    const normal: V3 = dot(way, minus(points[0], middle)) > 0 ? way : [-way[0], -way[1], -way[2]];
    return { points, normal, fill: fill(normal, i) };
  });
  return {
    hulls: [{ points: corners, planes: cut.map(({ points, normal }) => ({ at: points[0], normal })) }],
    paint: [{ kind: 'under', points: corners, fill: cut[0].fill }, ...cut.map((face): Paint => ({ kind: 'face', ...face }))],
  };
}
