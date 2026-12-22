/** Flat inks of the main characters: every shape is one color, with a darker strip and a lighter one by the side of the light. */
import { clipTo, fill, line, oval, poly, type Ctx } from '../client/cast/canvas.ts';
import { points, type Dot, type Flat, type Shape, type Volume } from './space.ts';

export type Ink = (c: Ctx) => void;
/** Side of the light: 1 is the right of the drawing, -1 the left, as in the scenes in perspective. */
export type Light = 1 | -1;
export type XY = Pick<Dot, 'x' | 'y'>;

export const inks = (list: readonly Ink[]): Ink => (c) => list.forEach((ink) => ink(c));
const pairs = (all: readonly XY[]) => all.map(({ x, y }) => [x, y] as const);
export const outline = (all: readonly XY[]) => poly(pairs(all));

const faint = (alpha: number, ink: Ink): Ink => (c) => {
  c.globalAlpha = alpha;
  ink(c);
  c.globalAlpha = 1;
};
export const area = (all: readonly XY[], color: string, alpha = 1): Ink => faint(alpha, (c) => {
  if (all.length > 2) fill(c, outline(all), color);
});
export const stroke = (all: readonly XY[], color: string, width: number, alpha = 1): Ink => faint(alpha, (c) => {
  if (all.length > 1) line(c, poly(pairs(all), false), color, width);
});
export const round = ({ x, y }: XY, r: number, color: string, alpha = 1): Ink => faint(alpha, (c) => fill(c, oval(x, y, r), color));
export const inside = (all: readonly XY[], ink: Ink): Ink => (c) => clipTo(c, outline(all), () => ink(c));
export const moved = ({ x, y }: XY, dx: number, dy: number): XY => ({ x: x + dx, y: y + dy });

export function blend(a: string, b: string, k: number): string {
  const channel = (color: string, i: number) => Number.parseInt(color.slice(i, i + 2), 16);
  return `#${[1, 3, 5].map((i) => Math.round(channel(a, i) + (channel(b, i) - channel(a, i)) * k).toString(16).padStart(2, '0')).join('')}`;
}
/** A drawing that comes from the light goes to the other side with it. */
export const lit = (light: Light, shape: string, axis = 0): Shape => (light > 0 ? shape : (points(shape)[0].map(([x, y]) => [2 * axis - x, y] as const) as Flat));

/** A drawing filled on a surface. */
export const laid = (v: Volume, shape: Shape, color: string, out = 0, alpha = 1, dx = 0, dy = 0): Ink =>
  inks(v.laid(shape, out, dx, dy).map((part) => (part.some(({ seen }) => seen) ? area(part, color, alpha) : () => {})));
/** A line on a surface: it stops where the surface turns away. */
export const drawn = (v: Volume, shape: Shape, color: string, width: number, out = 0): Ink => {
  const strokes: Ink[] = [];
  for (const part of v.laid(shape, out)) {
    let run: Dot[] = [];
    const end = () => {
      strokes.push(stroke(run, color, width * (run[0]?.k ?? 1)));
      run = [];
    };
    for (const p of part) p.seen ? run.push(p) : end();
    end();
  }
  return inks(strokes);
};
/** The dark strip away from the light and the clear one near it. */
export const shades = (v: Volume, light: Light, y0: number, y1: number, out: number, dark = 0.26, clear = 0.17): Ink => {
  const from = (at: (t: number) => number) => (light > 0 ? at : (t: number) => 1 - at(t));
  const strip = (a: (t: number) => number, b: (t: number) => number) => (light > 0 ? v.shell(y0, y1, out, a, b) : v.shell(y0, y1, out, from(b), from(a)));
  return inks([
    area(strip(() => 0, (t) => 0.24 + 0.05 * Math.sin(t * 5)), '#000000', dark),
    ...(clear ? [area(strip((t) => 0.83 + 0.02 * Math.sin(t * 4), () => 0.955), '#FFFFFF', clear)] : []),
  ]);
};
/** A piece loose over the clothes: its shadow, its thickness and its face. */
export const flap = (v: Volume, light: Light, shape: Shape, color: string, out: number, edge: string): Ink =>
  inks([laid(v, shape, '#000000', 1, 0.26, -5 * light, 6), laid(v, shape, edge, out - 4, 1, -light, 2), laid(v, shape, color, out)]);

/** A limb between two points, with its strips. `starts`: the strips are born at the first point, as at a shoulder. */
export function tube(light: Light, a: XY, b: XY, ra: number, rb: number, color: string, starts = false): Ink {
  const angle = Math.atan2(b.y - a.y, b.x - a.x) + Math.PI / 2;
  const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
  const across = (from: number, atA: number, atB: number): XY[] => [moved(a, cos * ra * from, sin * ra * from), moved(b, cos * rb * from, sin * rb * from), moved(b, cos * rb * atB, sin * rb * atB), moved(a, cos * ra * atA, sin * ra * atA)];
  const side = cos * 0.8 * light - sin * 0.6 > 0 ? 1 : -1;
  return inks([
    area(across(-1, 1, 1), color),
    area(across(-side, starts ? -side : -side * 0.25, -side * 0.25), '#00000047'),
    area(across(side, starts ? side : side * 0.62, side * 0.62), '#FFFFFF33'),
  ]);
}
