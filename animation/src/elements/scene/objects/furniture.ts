/**
 * Furniture of any room, seen from any side (pure): sizes in px of the room, 500 to the metre. The brand is in the
 * `Material` of each piece. A piece comes as several bodies: one body is always painted in the same order, and here the
 * camera goes all around.
 */
import type { Pt } from '../../diagram/path.ts';
import { box, disk, join, lying, moved, prism, type Body, type Material, type Paint, type Plane } from '../perspective/body.ts';
import { ahead } from '../perspective/body.ts';
import type { Camera, V3 } from '../perspective/camera.ts';
import { rect, times, type Mark } from '../perspective/marks.ts';
import { mix } from '../perspective/solid.ts';

const WHITE = '#FFFFFF';
const BLACK = '#000000';

/** One color under the light of a room, that comes from above, from the left and the front. */
export const paintOf = (color: string): Material => ({ front: color, up: mix(color, WHITE, 0.2), left: mix(color, WHITE, 0.1), right: mix(color, BLACK, 0.28), down: mix(color, BLACK, 0.45) });

/** Where a piece stands: the middle of its foot on the floor, and its turn, degrees. */
export interface Spot {
  x: number;
  y: number;
  z: number;
  turn?: number;
}
const ground = ({ x, y, z, turn = 0 }: Spot): Plane => moved(lying([x, y, z]), { x: 0, y: 0 }, 0, turn);
/** A block standing on the floor: its middle from the one of the piece, its size, and how high it begins. */
const block = (at: Plane, x: number, y: number, w: number, d: number, from: number, h: number, look: Material, r = 0) => box(at, { x: x - w / 2, y: y - d / 2, w, h: d, r }, h, look, {}, from);

export interface TableSize {
  w: number;
  d: number;
  h: number;
}
const TOP = 30;
/** Two panels and a top, with a line of color along its edge. The first body is the top. */
export function table(spot: Spot, { w, d, h }: TableSize, look: { top: Material; leg: Material; edge: string }, marks: readonly Mark[] = []): Body[] {
  const at = ground(spot);
  const edge = { front: look.edge, up: look.edge, left: look.edge, right: mix(look.edge, BLACK, 0.25), down: look.edge };
  return [
    join('mesa tampo', block(at, 0, 0, w - 16, d - 16, h - TOP - 8, 8, edge), box(at, { x: -w / 2, y: -d / 2, w, h: d }, TOP, look.top, { main: marks }, h - TOP)),
    ...[-1, 1].map((side) => join(`mesa pé ${side}`, block(at, side * (w / 2 - 90), 0, 44, d - 130, 0, h - TOP - 8, look.leg))),
  ];
}

export const CHAIR = { w: 210, seat: 226, back: 250 } as const;
/** An office chair; at turn 0 who sits on it looks to the front of the room. */
export function chair(id: string, spot: Spot, look: { cloth: Material; metal: Material }): Body[] {
  const at = ground(spot);
  const { w, seat, back } = CHAIR;
  return [
    join(`${id} base`, disk(at, { x: 0, y: 0 }, 92, 14, look.metal), disk(at, { x: 0, y: 0 }, 17, seat - 44, look.metal, 14)),
    join(`${id} assento`, block(at, 0, 8, w, w - 16, seat - 30, 34, look.cloth, 34)),
    join(`${id} encosto`, block(at, 0, -w / 2 - 12, w - 18, 26, seat + 24, back, look.cloth, 12)),
  ];
}

/** Lamp that hangs from the ceiling over a point; `spot.z` is the bottom of its shade. */
export function pendant(id: string, spot: Spot, ceiling: number, look: { shade: Material; light: string }): Body[] {
  const at = ground(spot);
  const cone = (r: number, h: number, from: number) => disk(at, { x: 0, y: 0 }, r, h, look.shade, from);
  return [
    join(`${id} lâmpada`, disk(at, { x: 0, y: 0 }, 84, 8, { front: look.light, up: look.light, left: look.light, right: look.light, down: look.light }, -8)),
    join(`${id} cúpula`, cone(104, 40, 0), cone(78, 30, 40), cone(30, 26, 70)),
    join(`${id} fio`, block(at, 0, 0, 6, 6, 96, ceiling - spot.z - 96, look.shade)),
  ];
}

export interface ShelfItem {
  shelf: number;
  /** Middle, from the middle of the shelf. */
  x: number;
  w: number;
  h: number;
  look: Material;
  marks?: readonly Mark[];
}
export const SHELF = { w: 640, d: 150, h: 960, boards: 4 } as const;
/** Open shelf with its back to a wall; at turn 0 it looks to the front of the room. */
export function shelf(id: string, spot: Spot, look: Material, items: readonly ShelfItem[]): Body[] {
  const at = ground(spot);
  const { w, d, h, boards } = SHELF;
  const step = (h - 24) / boards;
  return [
    join(`${id} fundo`, block(at, 0, -d / 2 + 6, w, 12, 0, h, paintOf(mix(look.front, BLACK, 0.35)))),
    ...[-1, 1].map((side) => join(`${id} lado ${side}`, block(at, side * (w / 2 - 11), 6, 22, d - 12, 0, h, look))),
    ...times(boards + 1, (i) => join(`${id} prateleira ${i}`, block(at, 0, 6, w - 44, d - 12, i * step, 24, look))),
    ...items.map(({ shelf: on, x, w: wide, h: high, look: paint }, i) => join(`${id} objeto ${i}`, block(at, x, 10, wide, d - 56, on * step + 24, high, paint))),
  ];
}

/** A panel on a wall: a screen, a board or a picture. (x, y) is its top left corner on the wall. */
export const panel = (id: string, wall: Plane, at: Pt & { w: number; h: number }, thick: number, look: Material, marks: readonly Mark[]): Body =>
  join(id, box(wall, { x: at.x, y: at.y, w: at.w, h: at.h, r: 8 }, thick, look, { main: marks }));

const FRAME = { w: 34, out: 16 } as const;
export interface Opening {
  x: number;
  w: number;
  /** From the floor. */
  h: number;
}
/** What is beyond a door that is open, as a drawing on the wall. `floor` is the px of the floor on it. */
export const doorway = ({ x, w, h }: Opening, floor: number, color: string): Mark[] => [
  rect(x, floor - h, w, h, mix(color, BLACK, 0.55)),
  { kind: 'area', points: [{ x, y: floor }, { x: x + w * 0.22, y: floor - h * 0.1 }, { x: x + w * 0.78, y: floor - h * 0.1 }, { x: x + w, y: floor }], fill: mix(color, BLACK, 0.3) },
  rect(x + w * 0.22, floor - h * 0.92, w * 0.56, h * 0.82, mix(color, WHITE, 0.08)),
];
/** Frame around an opening of a wall and its leaf, open into the room from the left side. */
export function door(wall: Plane, { x, w, h }: Opening, floor: number, open: number, look: { frame: Material; leaf: Material; handle: string }): Body[] {
  const c = Math.cos((open * Math.PI) / 180);
  const s = Math.sin((open * Math.PI) / 180);
  const hinge = moved(wall, { x: x + 4, y: floor - h }, FRAME.out + 2);
  const mixV = (a: V3, b: V3, p: number, q: number): V3 => [a[0] * p + b[0] * q, a[1] * p + b[1] * q, a[2] * p + b[2] * q];
  const leaf: Plane = { o: hinge.o, u: mixV(wall.u, wall.n, c, s), v: wall.v, n: mixV(wall.u, wall.n, s, -c) };
  const side = (id: string, at: number) => join(id, box(wall, { x: at, y: floor - h - FRAME.w, w: FRAME.w, h: h + FRAME.w }, FRAME.out, look.frame));
  const handle: Mark[] = [rect(w - 58, h * 0.52, 34, 12, look.handle, 6)];
  return [
    side('porta batente 1', x - FRAME.w),
    side('porta batente 2', x + w),
    join('porta verga', box(wall, { x, y: floor - h - FRAME.w, w, h: FRAME.w }, FRAME.out, look.frame)),
    join('porta folha', box(leaf, { x: 0, y: 0, w: w - 8, h: h - 6 }, 18, look.leaf, { main: [rect(40, 60, w - 88, h * 0.36, mix(look.leaf.front, BLACK, 0.12), 6), rect(40, h * 0.6, w - 88, h * 0.32, mix(look.leaf.front, BLACK, 0.12), 6), ...handle] })),
  ];
}

/** A window as a drawing on the wall, with its sky, and its frame as bodies. */
export function windowOf(id: string, wall: Plane, { x, y, w, h }: Pt & { w: number; h: number }, look: { frame: Material; sky: string; far: string }): { marks: Mark[]; bodies: Body[] } {
  const towers = [[0.04, 0.42, 0.15], [0.2, 0.6, 0.12], [0.34, 0.34, 0.16], [0.53, 0.52, 0.11], [0.66, 0.28, 0.14], [0.83, 0.46, 0.14]] as const;
  const bar = (n: string, bx: number, by: number, bw: number, bh: number) => join(`${id} ${n}`, box(wall, { x: bx, y: by, w: bw, h: bh }, 18, look.frame));
  const t = 22;
  return {
    marks: [rect(x, y, w, h, look.sky), rect(x, y + h * 0.55, w, h * 0.45, mix(look.sky, WHITE, 0.16)), ...towers.map(([at, high, wide]) => rect(x + at * w, y + h * (1 - high), wide * w, h * high, look.far)), ...towers.flatMap(([at, high, wide], i) => times(3, (k) => rect(x + (at + wide * 0.3) * w, y + h * (1 - high) + 26 + k * 46 + i * 5, wide * w * 0.4, 12, mix(look.far, WHITE, (i + k) % 3 ? 0.2 : 0.62)))), { kind: 'area', points: [[0.1, 0], [0.24, 0], [0.02, 1], [-0.0, 1], [-0.0, 0.5]].map(([a, b]) => ({ x: x + Math.max(0, a) * w, y: y + b * h })), fill: '#FFFFFF1F' }],
    bodies: [bar('cima', x - t, y - t, w + 2 * t, t), bar('baixo', x - t, y + h, w + 2 * t, t), bar('esquerda', x - t, y, t, h), bar('direita', x + w, y, t, h), bar('meio', x + w / 2 - t / 2, y, t, h)],
  };
}

/** A plant in a pot. The leaves are drawn from the farthest to the nearest, so it needs the camera. */
export function plant(id: string, spot: Spot, size: number, look: { pot: Material; leaf: string }, camera: Camera): Body[] {
  const at = ground(spot);
  const [r, pot] = [70 * size, 150 * size];
  const foot: V3 = [spot.x, spot.y, spot.z + pot];
  const leaves = times(11, (i) => {
    const way = ((i * 137.5) * Math.PI) / 180;
    const [out, up, wide] = [(i % 3 === 0 ? 70 : 150 + (i % 4) * 22) * size, (i % 3 === 0 ? 420 : 210 + ((i * 53) % 130)) * size, (30 + (i % 3) * 7) * size];
    const [c, s] = [Math.cos(way), Math.sin(way)];
    const mid = (t: number): V3 => [foot[0] + c * out * t * t, foot[1] + s * out * t * t, foot[2] + up * (1.25 * t - 0.25 * t * t)];
    const half = (t: number) => wide * Math.sin(Math.PI * Math.min(1, 0.06 + t * 0.94)) ** 0.8;
    const edge = (sign: number) => times(9, (k): V3 => {
      const t = k / 8;
      const [x, y, z] = mid(t);
      return [x - s * half(t) * sign, y + c * half(t) * sign, z - half(t) * 0.25];
    });
    return { depth: ahead(camera, mid(0.7)), one: [...edge(1), ...times(9, (k) => mid(1 - k / 8))], two: [...edge(-1), ...times(9, (k) => mid(1 - k / 8))], light: 0.5 + 0.5 * -c };
  }).sort((a, b) => b.depth - a.depth);
  const reach = 240 * size;
  const flat = lying([spot.x, spot.y, 0]);
  const paint = leaves.flatMap(({ one, two, light }): Paint[] => [
    { kind: 'under', points: one, fill: mix(look.leaf, WHITE, 0.16 * light) },
    { kind: 'under', points: two, fill: mix(look.leaf, BLACK, 0.34 - 0.2 * light) },
  ]);
  const around = prism(flat, [{ x: -reach, y: -reach }, { x: reach, y: -reach }, { x: reach, y: reach }, { x: -reach, y: reach }], 450 * size, look.pot, { from: foot[2] });
  return [join(`${id} vaso`, disk(at, { x: 0, y: 0 }, r, pot, look.pot)), { id: `${id} folhas`, hulls: around.hulls, paint }];
}
