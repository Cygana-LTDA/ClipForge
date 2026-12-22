/** Objects of a table scene (`solid.ts`) in a room scene (`body.ts`), at another size (pure). */
import type { Body, Paint, Plane } from './body.ts';
import type { Camera, V3 } from './camera.ts';
import type { Mark } from './marks.ts';
import { drawingOrder, hull, place, sides, sideTone, type At, type Solid } from './solid.ts';

/** The same plane with px of another size: what is drawn on it, and what comes out of it, follows. */
export function sized({ o, u, v, n }: Plane, scale: number): Plane {
  const by = ([x, y, z]: V3): V3 => [x * scale, y * scale, z * scale];
  return { o, u: by(u), v: by(v), n: by(n) };
}

const unit = (a: V3): V3 => a.map((value) => value / Math.hypot(...a)) as unknown as V3;

/** A plane on the way from one to the other, for something carried from place to place: its sides stay square. */
export function between(from: Plane, to: Plane, t: number): Plane {
  const at = (key: keyof Plane) => from[key].map((value, i) => value + (to[key][i] - value) * t) as unknown as V3;
  const u = unit(at('u'));
  const down = at('v');
  const off = down.reduce((sum, value, i) => sum + value * u[i], 0);
  const v = unit(down.map((value, i) => value - off * u[i]) as unknown as V3);
  return { o: at('o'), u, v, n: [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]] };
}

export interface Spot {
  x: number;
  y: number;
  z?: number;
  turn?: number;
  scale: number;
}

const resized = (marks: readonly Mark[] | undefined, scale: number): Mark[] => (marks ?? []).map((mark) => (mark.kind === 'line' ? { ...mark, width: mark.width * scale } : mark));

/**
 * A solid as a body: `make` builds it in its own px, with the camera as seen from there. (x, y, z) is where its corner
 * goes, before the turn.
 */
export function carried(make: (at: At, camera: Camera) => Solid, { x, y, z = 0, turn = 0, scale }: Spot, camera: Camera): Body {
  const near: Camera = { ...camera, target: { x: (camera.target.x - x) / scale, y: (camera.target.y - y) / scale }, distance: camera.distance / scale };
  const solid = make({ x: 0, y: 0, z: z / scale, turn }, near);
  const to = (p: { x: number; y: number }, height: number): V3 => [x + p.x * scale, y + p.y * scale, height * scale];
  const parts = drawingOrder([solid], near).map(({ part, low, high }) => {
    const all = sides(solid, part);
    const outline = hull(part.outline.map((p) => place(solid, p)));
    const ends = [low, high].flatMap((height) => outline.map((p) => to(p, height)));
    const { x: bx, y: by, w, d } = part.box;
    const [o, right, down] = [place(solid, { x: bx, y: by }), place(solid, { x: bx + 1, y: by }), place(solid, { x: bx, y: by + 1 })];
    const u: V3 = [(right.x - o.x) * scale, (right.y - o.y) * scale, 0];
    const v: V3 = [(down.x - o.x) * scale, (down.y - o.y) * scale, 0];
    const deep: V3 = [0, 0, -scale];
    const drawn: { marks: readonly Mark[] | undefined; plane: Plane }[] = [
      { marks: part.top, plane: { o: to(o, high), u, v, n: [0, 0, scale] } },
      { marks: part.front, plane: { o: to(place(solid, { x: bx, y: by + d }), high), u, v: deep, n: v } },
      { marks: part.right, plane: { o: to(place(solid, { x: bx + w, y: by + d }), high), u: [-v[0], -v[1], 0], v: deep, n: u } },
    ];
    return {
      hulls: [{
        points: ends,
        planes: [{ at: to(o, high), normal: [0, 0, 1] as V3 }, { at: to(o, low), normal: [0, 0, -1] as V3 }, ...all.map(({ a, normal }) => ({ at: to(a, low), normal: [normal.x, normal.y, 0] as V3 }))],
      }],
      paint: [
        { kind: 'under', points: ends, fill: part.tones.mid },
        ...all.map(({ a, b, normal }): Paint => ({ kind: 'face', points: [to(a, low), to(b, low), to(b, high), to(a, high)], normal: [normal.x, normal.y, 0], fill: sideTone(part.tones, normal) })),
        { kind: 'face', points: part.outline.map((p) => to(place(solid, p), high)), normal: [0, 0, 1], fill: part.tones.top },
        ...drawn.filter(({ marks }) => marks !== undefined && marks.length > 0).map(({ marks, plane }): Paint => ({ kind: 'marks', plane, marks: resized(marks, scale) })),
      ] satisfies Paint[],
    };
  });
  return { id: solid.id, hulls: parts.flatMap((part) => part.hulls), paint: parts.flatMap((part) => part.paint) };
}
