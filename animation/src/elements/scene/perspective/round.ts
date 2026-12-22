/** Round and leaning shapes for bodies (pure): a plane that leans back, a shape cut by a line, a dome. */
import type { Pt } from '../../diagram/path.ts';
import { lying, on, type Body, type Paint, type Plane } from './body.ts';
import type { V3 } from './camera.ts';

type Piece = Omit<Body, 'id'>;

const RAD = Math.PI / 180;

/** The plane turned around its own horizontal: above 0 its face looks up, and the camera sees the side under it. */
export function leaned({ o, u, v, n }: Plane, degrees: number): Plane {
  const [c, s] = [Math.cos(degrees * RAD), Math.sin(degrees * RAD)];
  const turn = (a: V3, b: V3, by: number): V3 => [a[0] * c + b[0] * by, a[1] * c + b[1] * by, a[2] * c + b[2] * by];
  return { o, u, v: turn(v, n, s), n: turn(n, v, -s) };
}

export interface DomeLook {
  body: string;
  /** The side away from the light, and the line of light on the other one. */
  shade: string;
  shine: string;
}

const RINGS = 10;
const TURNS = 40;
/** Degrees from the front to the right: where the shade begins, and the place of the light. */
const SHADE = { from: 38, to: 128 } as const;
const SHINE = { from: -44, to: -35, low: 0.22, high: 0.74 } as const;

/** Half of a ball, flattened to height `h`, standing on `foot`. The shapes are the silhouettes of its rings, so no edge of a facet is seen. */
export function dome(foot: V3, r: number, h: number, look: DomeLook): Piece {
  const at = (up: number, degrees: number): V3 => {
    const angle = up * 90 * RAD;
    const out = Math.cos(angle) * r;
    return [foot[0] + Math.sin(degrees * RAD) * out, foot[1] + Math.cos(degrees * RAD) * out, foot[2] + Math.sin(angle) * h];
  };
  const ring = (up: number, from = 0, to = 360, count = TURNS) => Array.from({ length: count + 1 }, (_, i) => at(up, from + ((to - from) * i) / count));
  const all = Array.from({ length: RINGS + 1 }, (_, i) => ring(i / RINGS)).flat();
  const base = lying(foot);
  const meridian = (degrees: number) => Array.from({ length: 13 }, (_, i) => at(SHINE.low + ((SHINE.high - SHINE.low) * i) / 12, degrees));
  const shade = Array.from({ length: RINGS }, (_, i): Paint => ({ kind: 'under', points: [...ring(i / RINGS, SHADE.from, SHADE.to, 12), ...ring((i + 1) / RINGS, SHADE.from, SHADE.to, 12)], fill: look.shade }));
  return {
    // A box around it is enough to find what is in front of what.
    hulls: [{ points: all, planes: [{ at: foot, normal: [0, 0, -1] }, { at: on(base, { x: 0, y: 0 }, h), normal: [0, 0, 1] }, ...([[1, 0], [-1, 0], [0, 1], [0, -1]] as const).map(([x, y]) => ({ at: on(base, { x: x * r, y: y * r }), normal: [x, y, 0] as V3 }))] }],
    paint: [
      { kind: 'under', points: all, fill: look.body },
      ...shade,
      { kind: 'face', points: [...meridian(SHINE.from), ...meridian(SHINE.to).reverse()], normal: [0, 1, 0], fill: look.shine },
    ],
  };
}

/** The points of a quarter turn from `a` to `b`, by the corner `c`. */
export const bend = (a: Pt, c: Pt, b: Pt, count = 8): Pt[] =>
  Array.from({ length: count + 1 }, (_, i) => {
    const t = i / count;
    return { x: (1 - t) ** 2 * a.x + 2 * t * (1 - t) * c.x + t * t * b.x, y: (1 - t) ** 2 * a.y + 2 * t * (1 - t) * c.y + t * t * b.y };
  });
