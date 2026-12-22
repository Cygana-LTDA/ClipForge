/**
 * What gives relief to the top of a solid (pure): a hole with its bottom, and the shadow other solids throw on it.
 * Both become marks of the face, so the stage draws them like any other drawing.
 */
import type { Pt } from '../../diagram/path.ts';
import { eye, type Camera, type V3 } from './camera.ts';
import type { Mark } from './marks.ts';
import { hull, place, SHADOW, type At, type Part, type Solid } from './solid.ts';

/** Shadow over a drawing: the drawing still shows through it. On the table, a shadow has the color of the surface. */
const SHADE = '#00000066';

const turnOf = (points: readonly Pt[]) => Math.sign(points.reduce((sum, p, i) => sum + p.x * points[(i + 1) % points.length].y - points[(i + 1) % points.length].x * p.y, 0));

/** The part of a shape inside a convex window. */
export function clip(shape: readonly Pt[], window: readonly Pt[]): Pt[] {
  const way = turnOf(window);
  return window.reduce<Pt[]>((left, p, i) => {
    const q = window[(i + 1) % window.length];
    const inside = (v: Pt) => way * ((q.x - p.x) * (v.y - p.y) - (q.y - p.y) * (v.x - p.x));
    return left.flatMap((to, k) => {
      const from = left[(k + left.length - 1) % left.length];
      const [a, b] = [inside(from), inside(to)];
      const cut = { x: from.x + ((to.x - from.x) * a) / (a - b), y: from.y + ((to.y - from.y) * a) / (a - b) };
      if (a >= 0) return b >= 0 ? [to] : [cut];
      return b >= 0 ? [cut, to] : [];
    });
  }, [...shape]);
}

/** The eye in the px of an object whose first part is centered at `middle`; the height is over the table. */
export function eyeOver(camera: Camera, at: At, middle: Pt): V3 {
  const [x, y, z] = eye(camera);
  const angle = (-(at.turn ?? 0) * Math.PI) / 180;
  const v = { x: x - at.x - middle.x, y: y - at.y - middle.y };
  return [middle.x + v.x * Math.cos(angle) - v.y * Math.sin(angle), middle.y + v.x * Math.sin(angle) + v.y * Math.cos(angle), z - (at.z ?? 0)];
}

/** Drawings below a hole of the top: `depth` px under the face, coordinates of the face. */
export interface Level {
  depth: number;
  marks: readonly Mark[];
}

/**
 * A hole in the top of a solid and what is seen inside it. Each point goes to where the line from the eye crosses the
 * face, so the bottom moves behind the edge when the camera moves. `from` is the eye in the px of the face, its height
 * over the face.
 */
export function well(from: V3, hole: readonly Pt[], wall: string, levels: readonly Level[]): Mark[] {
  return [
    { kind: 'area', points: hole, fill: wall },
    ...levels.flatMap(({ depth, marks }) => {
      const near = from[2] / (from[2] + depth);
      const up = (p: Pt): Pt => ({ x: from[0] + (p.x - from[0]) * near, y: from[1] + (p.y - from[1]) * near });
      return marks.flatMap((mark): Mark[] => {
        if (mark.kind === 'line') return [{ ...mark, points: mark.points.map(up), width: mark.width * near }];
        if (mark.kind !== 'area') throw new Error(`runtime.render_failed: "${mark.kind}" não se desenha dentro de um furo`);
        const points = clip(mark.points.map(up), hole);
        return points.length > 2 ? [{ ...mark, points }] : [];
      });
    }),
  ];
}

/** Where the light reaches the bottom of a hole. */
export const lit = (hole: readonly Pt[], depth: number): Pt[] => hole.map((p) => ({ x: p.x + SHADOW.x * depth, y: p.y + SHADOW.y * depth }));

/** From the table to the px of a face of the top. */
function toFace(solid: Solid, part: Part): (p: Pt) => Pt {
  const o = place(solid, { x: part.box.x, y: part.box.y });
  const angle = (-(solid.turn ?? 0) * Math.PI) / 180;
  return (p) => ({ x: (p.x - o.x) * Math.cos(angle) - (p.y - o.y) * Math.sin(angle), y: (p.x - o.x) * Math.sin(angle) + (p.y - o.y) * Math.cos(angle) });
}

interface Bounds {
  x: readonly [number, number];
  y: readonly [number, number];
}

function bounds(points: readonly Pt[]): Bounds {
  const [x, y] = [points.map((p) => p.x), points.map((p) => p.y)];
  return { x: [Math.min(...x), Math.max(...x)], y: [Math.min(...y), Math.max(...y)] };
}

/** The solids named in `on` with the shadow of everything that is over them on their tops. */
export function withShadows(solids: readonly Solid[], on: readonly string[]): Solid[] {
  const casters = solids.flatMap((solid) =>
    solid.parts.map((part) => {
      const outline = part.outline.map((p) => place(solid, p));
      return { part, low: (solid.z ?? 0) + part.z, outline, box: bounds(outline) };
    }),
  );
  return solids.map((solid) => {
    if (!on.includes(solid.id)) return solid;
    const parts = solid.parts.map((part) => {
      const { low: base, box } = casters.find((caster) => caster.part === part)!;
      const high = base + part.h;
      // Most shadows fall elsewhere: the box of the caster tells it without the outline.
      const falls = casters.filter(({ part: other, low, box: from }) => {
        const [near, far] = [low - high, low - high + other.h];
        return other !== part && near >= -1 && from.x[0] + SHADOW.x * near < box.x[1] && from.x[1] + SHADOW.x * far > box.x[0] && from.y[0] + SHADOW.y * near < box.y[1] && from.y[1] + SHADOW.y * far > box.y[0];
      });
      if (falls.length === 0) return part;
      const local = toFace(solid, part);
      const face = part.outline.map((p) => ({ x: p.x - part.box.x, y: p.y - part.box.y }));
      const shapes = falls
        .map(({ part: { h }, low, outline }) => clip(hull([low - high, low - high + h].flatMap((up) => outline.map((p) => ({ x: p.x + SHADOW.x * up, y: p.y + SHADOW.y * up })))).map(local), face))
        .filter((shape) => shape.length > 2);
      if (shapes.length === 0) return part;
      // One outline for all, from one shape to the next and back by the same line: where two shadows meet it is not darker.
      const start = shapes[0][0];
      return { ...part, top: [...(part.top ?? []), { kind: 'area' as const, points: shapes.flatMap((shape) => [...shape, shape[0], start]), fill: SHADE }] };
    });
    return { ...solid, parts };
  });
}
