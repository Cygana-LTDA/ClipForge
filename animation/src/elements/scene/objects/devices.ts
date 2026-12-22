/**
 * Things of the trade of each brand at the size of a room, seen from any side (pure). The ones of `repair.ts` and
 * `reception.ts` are for a table seen from above and close. Sizes in px of the room, 500 to the metre, a little more
 * than the real ones so that they read on a phone.
 */
import type { Pt } from '../../diagram/path.ts';
import { box, disk, join, lying, moved, prism, tone, type Body, type Material, type Plane } from '../perspective/body.ts';
import type { V3 } from '../perspective/camera.ts';
import { circle, disc, line, rect, times, type Mark } from '../perspective/marks.ts';
import { mix } from '../perspective/solid.ts';
import { paintOf, type Spot } from './furniture.ts';

const INK = '#0A0A0A';
const RAD = Math.PI / 180;

const foot = ({ x, y, z, turn = 0 }: Spot): Plane => moved(lying([x, y, z]), { x: 0, y: 0 }, 0, turn);
const block = (at: Plane, x: number, y: number, w: number, d: number, from: number, h: number, look: Material, marks: readonly Mark[] = [], r = 0) => box(at, { x: x - w / 2, y: y - d / 2, w, h: d, r }, h, look, { main: marks }, from);
/** The face of a thing that stands on `at`, `lean` degrees back from upright: its top left corner, `w` by `h`. */
function upright(at: Plane, y: number, from: number, w: number, h: number, lean = 0): Plane {
  const [c, s] = [Math.cos(lean * RAD), Math.sin(lean * RAD)];
  const of = (a: V3, b: V3, p: number, q: number): V3 => [a[0] * p + b[0] * q, a[1] * p + b[1] * q, a[2] * p + b[2] * q];
  const base = moved(at, { x: -w / 2, y }, from).o;
  const v = of(at.v, at.n, s, -c);
  return { o: [base[0] - v[0] * h, base[1] - v[1] * h, base[2] - v[2] * h], u: at.u, v, n: of(at.v, at.n, c, s) };
}

export interface Name {
  text: string;
  size: number;
  prop: string;
}
const written = ({ text, size, prop }: Name, x: number, y: number, color: string): Mark => ({ kind: 'text', text, x, y, size, color, prop });
/** A round piece that gets narrow: from radius `r` to `to`, with the tones of a round side. */
function cone(at: Plane, r: number, to: number, from: number, h: number, look: Material): Omit<Body, 'id'> {
  const n = 28;
  const ring = (radius: number, z: number): V3[] => times(n, (i) => moved(at, onArc({ x: 0, y: 0 }, radius, (i * 360) / n), z).o);
  const [low, high] = [ring(r, from), ring(to, from + h)];
  const long = Math.hypot(h, r - to);
  const sides = times(n, (i) => {
    const way = moved(at, { x: 0, y: 0 }, 0, 0);
    const a = ((i + 0.5) * 360) / n;
    const [u, v, up] = [(Math.sin(a * RAD) * h) / long, (Math.cos(a * RAD) * h) / long, (r - to) / long];
    const normal: V3 = [way.u[0] * u + way.v[0] * v, way.u[1] * u + way.v[1] * v, up];
    return { points: [low[i], low[(i + 1) % n], high[(i + 1) % n], high[i]], normal };
  });
  return {
    hulls: [{ points: [...low, ...high], planes: [{ at: high[0], normal: at.n }, { at: low[0], normal: [-at.n[0], -at.n[1], -at.n[2]] }, ...sides.map(({ points, normal }) => ({ at: points[0], normal }))] }],
    paint: [{ kind: 'under', points: [...low, ...high], fill: tone(look, [0, 1, 0]) }, ...sides.map(({ points, normal }): Body['paint'][number] => ({ kind: 'face', points, normal, fill: tone(look, normal) })), { kind: 'face', points: high, normal: at.n, fill: tone(look, at.n) }],
  };
}
const tick = (x: number, y: number, s: number, color: string): Mark => line([[x - s * 0.42, y + s * 0.02], [x - s * 0.1, y + s * 0.34], [x + s * 0.44, y - s * 0.32]], color, s * 0.2);

// Support ------------------------------------------------------------------------------------------------------------

export const LAPTOP = { w: 260, d: 176, h: 172, thick: 12, lean: 16 } as const;
/** Open; at turn 0 its screen looks to the front of the room. */
export function laptop(id: string, spot: Spot, look: { shell: Material; screen: string }, screen: readonly Mark[] = []): Body[] {
  const at = foot(spot);
  const { w, d, h, thick, lean } = LAPTOP;
  const keys = times(4, (row) => times(11, (i) => rect(17 + i * 20.8, 16 + row * 21, 17, 17, '#141414', 3))).flat();
  return [
    join(`${id} base`, block(at, 0, 0, w, d, 0, thick, look.shell, [...keys, rect(w / 2 - 46, 112, 92, 52, mix(look.shell.up, INK, 0.16), 5)], 10)),
    join(`${id} tela`, box(upright(at, -d / 2 + 8, thick + 4, w, h, lean), { x: 0, y: 0, w, h, r: 10 }, 9, look.shell, { main: [rect(9, 9, w - 18, h - 22, look.screen, 4), ...screen] }, -9)),
  ];
}

export const DRIVE = { w: 208, h: 214, d: 74, dock: 34, label: { x: 18, w: 172 } } as const;
/** A backup drive standing in its dock: its name and a light for each of the four files that opened. */
export function drive(id: string, spot: Spot, look: { shell: Material; dock: Material; on: string }, name: Name, done: number): Body[] {
  const at = foot(spot);
  const { w, h, d, dock, label } = DRIVE;
  const plane = upright(at, d / 2, dock, w, h);
  const files = times(4, (i): Mark[] => {
    const x = 18 + i * 45;
    return [rect(x, 122, 38, 46, i < done ? look.on : '#C9C9CC', 5), ...(i < done ? [tick(x + 19, 146, 30, '#FFFFFF')] : [rect(x + 8, 134, 22, 5, '#8E8E92', 2), rect(x + 8, 145, 16, 5, '#8E8E92', 2)])];
  }).flat();
  return [
    join(`${id} base`, block(at, 0, 0, w + 34, d + 40, 0, dock, look.dock, [], 10)),
    join(id, box(plane, { x: 0, y: 0, w, h, r: 14 }, d, look.shell, { main: [rect(label.x - 6, 20, w - 24, 84, INK, 8), written(name, label.x + 4, 74, '#FFFFFF'), ...files] }, -d)),
  ];
}

// Network ------------------------------------------------------------------------------------------------------------

export const RACK = { w: 340, d: 400, h: 1030, unit: 78, first: 70, tag: { x: 40, w: 214, h: 62 } } as const;
const CUT = (x: number, y: number, w: number, h: number, c: number, fill: string): Mark => ({ kind: 'area', points: [[x + c, y], [x + w - c, y], [x + w, y + c], [x + w, y + h - c], [x + w - c, y + h], [x + c, y + h], [x, y + h - c], [x, y + c]].map(([a, b]) => ({ x: a, y: b })), fill });
/** The unit with ports is two high: `second` holds the place under it. */
export type Unit = 'patch' | 'server' | 'blank' | 'second' | { ports: number; name: Name };
/** A rack with its open front to the front of the room at turn 0. The unit with ports lights them one by one. */
export function rack(id: string, spot: Spot, look: { frame: Material; unit: string; cable: string }, units: readonly Unit[], frame: number): Body[] {
  const at = foot(spot);
  const { w, d, h, unit, first, tag } = RACK;
  const inner = w - 48;
  const lights = (x: number, y: number, seed: number) => times(3, (i) => rect(x + i * 14, y, 8, 8, (Math.floor(frame / 7) * 5 + i * 3 + seed) % 7 < 4 ? '#FFFFFF' : '#5C5C5C'));
  const marks = units.flatMap((what, i): Mark[] => {
    const y = first + i * unit;
    if (what === 'second') return [];
    const back = CUT(24, y, inner, unit - 8, 6, what === 'blank' ? '#101010' : look.unit);
    if (what === 'blank') return [back];
    if (what === 'patch') return [back, ...times(8, (k) => rect(40 + k * 33, y + 16, 25, 9, '#E4E4E4')), ...times(8, (k) => rect(40 + k * 33, y + 31, 25, 25, '#050505'))];
    if (what === 'server') return [back, ...times(5, (k) => rect(110, y + 14 + k * 10, 160, 4, '#0D0D0D')), ...lights(42, y + 32, i), rect(284, y + 14, 14, 42, '#4A4A4A')];
    const { ports, name } = what;
    return [
      CUT(24, y, inner, unit * 2 - 8, 6, '#242424'),
      ...times(4, (k): Mark[] => {
        const x = 40 + k * 56;
        return [rect(x, y + 12, 46, 46, k < ports ? '#FFFFFF' : '#5A5A5A'), rect(x + 6, y + 18, 34, 34, '#050505'), rect(x + 13, y + 42, 20, 10, k < ports ? '#FFFFFF' : '#5A5A5A')];
      }).flat(),
      // The label of the cable: a white tag with its corner cut.
      { kind: 'area', points: [[tag.x + 20, y + 72], [tag.x + tag.w + 22, y + 72], [tag.x + tag.w + 22, y + 72 + tag.h], [tag.x + 20, y + 72 + tag.h], [tag.x, y + 72 + tag.h / 2]].map(([a, b]) => ({ x: a, y: b })), fill: '#FFFFFF' },
      disc(tag.x + 17, y + 72 + tag.h / 2, 4, INK),
      written(name, tag.x + 30, y + 72 + tag.h * 0.67, INK),
    ];
  });
  const at0 = units.findIndex((what) => typeof what === 'object');
  // The one red cable: out of the switch, by an elbow at 45° to the side of the rack and up. White on both sides.
  const run: readonly (readonly [number, number])[] = at0 < 0 ? [] : [[288, first + at0 * unit + 36], [300, first + at0 * unit + 36], [318, first + at0 * unit + 18], [318, 0]];
  const cable = run.length ? [line(run, '#FFFFFF', 20), line(run, look.cable, 10)] : [];
  return [
    join(id, box(upright(at, d / 2, 0, w, h), { x: 0, y: 0, w, h, cut: 10 }, d, look.frame, { main: [CUT(14, 14, w - 28, h - 28, 8, '#0A0A0A'), ...times(2, (s) => times(24, (k) => rect(s ? w - 22 : 15, 60 + k * 39, 6, 16, '#3C3C3C'))).flat(), ...marks, ...cable], right: times(9, (k) => rect(70, 160 + k * 26, d - 140, 10, mix(look.frame.right, INK, 0.45))) }, -d)),
  ];
}
/** The red cable off the rack, straight up to the tray on the ceiling. */
export const riser = (id: string, spot: Spot, h: number, color: string): Body => {
  const at = foot(spot);
  return join(id, block(at, 0, -4, 20, 8, 0, h, paintOf('#FFFFFF')), block(at, 0, 1, 10, 8, 0, h, paintOf(color)));
};
/** A reel of cable lying on the floor. */
export function reel(id: string, spot: Spot, look: { side: Material; cable: Material }): Body[] {
  const at = foot(spot);
  const o = { x: 0, y: 0 };
  return [join(id, disk(at, o, 88, 14, look.side), disk(at, o, 66, 74, look.cable, 14), disk(at, o, 88, 14, look.side, 88), disk(at, o, 18, 2, paintOf(INK), 102))];
}

// Workshop -----------------------------------------------------------------------------------------------------------

export const BOARD = { w: 330, d: 228, h: 20 } as const;
/** The base of a notebook without its lid: the four parts go into their places, that are dashed until then. */
export function openNotebook(id: string, spot: Spot, done: number, accent: string, spin: number): Body[] {
  const at = foot(spot);
  const { w, d, h } = BOARD;
  const board = { x: 14, y: 14 };
  const gap = (x: number, y: number, pw: number, ph: number): Mark[] => [line([[x, y], [x + pw, y], [x + pw, y + ph], [x, y + ph], [x, y]], '#8E8E92', 3)];
  const fan = { x: 74, y: 72, r: 46 };
  const has = (i: number) => i < done;
  const marks: Mark[] = [
    rect(8, 8, w - 16, d - 16, '#17181A', 8), rect(board.x, board.y, w - 28, 118, '#2C3A34', 6),
    rect(140, 34, 50, 50, '#A9ABB0', 4), rect(150, 44, 30, 30, '#6E7076', 3), line([[120, 60], [150, 60]], '#B9784A', 11), line([[120, 74], [150, 74]], '#B9784A', 11),
    ...times(5, (i) => rect(140 + i * 13, 100, 8, 18, '#0E0F10')),
    ...(has(0) ? [] : [line(circle(fan.x, fan.y, fan.r).map(({ x, y }) => [x, y] as const), '#8E8E92', 3)]),
    ...(has(1) ? [] : gap(206, 30, 98, 38)), ...(has(2) ? [] : gap(206, 82, 98, 34)), ...(has(3) ? [] : gap(20, 146, w - 40, 62)),
  ];
  const [dark, red] = [paintOf('#2A2B2F'), paintOf(accent)];
  const on = (x: number, y: number, pw: number, ph: number, tall: number, look: Material, drawn: readonly Mark[] = []) => box(at, { x: x - w / 2, y: y - d / 2, w: pw, h: ph, r: 4 }, tall, look, { main: drawn }, h);
  const c = { x: fan.x - w / 2, y: fan.y - d / 2 };
  const blades: Mark[] = [disc(0, 0, 38, '#1A1A1C'), ...times(7, (i): Mark => {
    const a = i * (360 / 7) + spin;
    const p = (r: number, by: number) => ({ x: Math.cos((a + by) * RAD) * r, y: Math.sin((a + by) * RAD) * r });
    return { kind: 'area', points: [p(9, 0), p(35, 14), p(36, 34), p(10, 40)], fill: '#EB7B88' };
  }), disc(0, 0, 12, accent)];
  const fanPiece = disk(at, c, fan.r, 12, red, h);
  return [
    join(`${id} base`, box(at, { x: -w / 2, y: -d / 2, w, h: d, r: 14 }, h, paintOf('#4A4B50'), { main: marks })),
    ...(has(0) ? [join(`${id} cooler`, { hulls: fanPiece.hulls, paint: [...fanPiece.paint, { kind: 'marks', plane: moved(at, c, h + 12), marks: blades }] })] : []),
    ...(has(1) ? [join(`${id} memória`, on(206, 30, 98, 38, 9, paintOf('#3E6B4F'), times(4, (i) => rect(8 + i * 22, 7, 16, 24, '#111111', 2))))] : []),
    ...(has(2) ? [join(`${id} disco`, on(206, 82, 98, 34, 9, paintOf('#D9DADD'), [rect(8, 8, 50, 6, '#6E7076', 2), rect(8, 19, 34, 6, '#6E7076', 2)]))] : []),
    ...(has(3) ? [join(`${id} bateria`, on(20, 146, w - 40, 62, 13, dark, [rect(14, 14, 110, 34, '#F3F3F4', 4), rect(24, 24, 64, 5, '#6E7076', 2), rect(24, 34, 44, 5, '#6E7076', 2)]))] : []),
  ];
}

/** A laboratory flask: wide foot, narrow neck, with some liquid. */
export function flask(id: string, spot: Spot, size: number, liquid: string): Body[] {
  const at = foot(spot);
  const o = { x: 0, y: 0 };
  const glass = paintOf('#EEF1F3');
  const ring = (r: number, from: number, h: number, look: Material) => disk(at, o, r * size, h * size, look, from * size);
  const part = (r: number, to: number, from: number, h: number, look: Material) => cone(at, r * size, to * size, from * size, h * size, look);
  const full = paintOf(liquid);
  return [join(id, part(36, 23, 0, 34, full), part(23, 10, 34, 34, glass), ring(10, 68, 18, glass), ring(12, 86, 5, glass))];
}

export const SIGN = { w: 250, h: 104, label: { w: 214 } } as const;
/** A card standing on a table with the name of what is beside it, and a dot for each part that is done. */
export function sign(id: string, spot: Spot, look: { card: Material; ink: string; on: string; off: string; r?: number; cut?: number }, name: Name, done: number): Body[] {
  const at = foot(spot);
  const { w, h } = SIGN;
  const shape = { x: 0, y: 0, w, h, ...(look.cut ? { cut: look.cut } : { r: look.r ?? 8 }) };
  const parts = times(4, (i) => (look.cut ? rect(20 + i * 54, 74, 46, 12, i < done ? look.on : look.off) : disc(32 + i * 32, 79, 11, i < done ? look.on : look.off)));
  return [join(id, box(upright(at, 0, 4, w, h, 14), shape, 10, look.card, { main: [written(name, 18, 50, look.ink), ...parts] }, -10))];
}

// Reception ----------------------------------------------------------------------------------------------------------

export interface Arc {
  /** Radius of the inner side and how thick it is. */
  r: number;
  thick: number;
  /** Degrees; 0 looks to the front of the room. */
  from: number;
  to: number;
  h: number;
}
const TOP = 34;
export const onArc = ({ x, y }: Pt, r: number, degrees: number): Pt => ({ x: x + r * Math.sin(degrees * RAD), y: y + r * Math.cos(degrees * RAD) });
/** A counter in a curve around a point, in slices: each one is convex, so whoever stands inside is behind some and ahead of others. */
export function counter(id: string, spot: Spot, { r, thick, from, to, h }: Arc, look: { front: string; top: Material; foot: string }): Body[] {
  const at = foot(spot);
  const n = Math.max(2, Math.round((to - from) / 9));
  const o = { x: 0, y: 0 };
  const slice = (i: number, inner: number, outer: number) => {
    const a = from + ((to - from) * i) / n;
    const b = a + (to - from) / n;
    return [onArc(o, inner, a), onArc(o, outer, a), onArc(o, outer, b), onArc(o, inner, b)];
  };
  return times(n, (i) => {
    // The ribs of the front: one slice a little darker than the next.
    const face = paintOf(i % 2 ? look.front : mix(look.front, INK, 0.07));
    return join(`${id} ${i}`, prism(at, slice(i, r + 14, r + thick - 22), 40, paintOf(look.foot)), prism(at, slice(i, r + 14, r + thick - 14), h - TOP - 40, { ...face, up: look.front }, { from: 40 }), prism(at, slice(i, r, r + thick), TOP, look.top, { from: h - TOP }));
  });
}

export const BELL = { r: 46, top: 62 } as const;
/** A call bell; `press` from 0 to 1 is how far its button is down. */
export function bell(id: string, spot: Spot, look: { base: Material; dome: Material }, press: number): Body[] {
  const at = foot(spot);
  const o = { x: 0, y: 0 };
  const { r } = BELL;
  const n = 6;
  const wide = (i: number) => r * 0.9 * Math.sqrt(Math.max(0.03, 1 - (i / n) ** 2));
  const dome = times(n, (i) => cone(at, wide(i), wide(i + 1), 10 + (r * 0.8 * i) / n, (r * 0.8) / n, look.dome));
  return [join(id, disk(at, o, r, 10, look.base), ...dome, disk(at, o, 5, 12 - press * 7, look.base, 10 + r * 0.8), disk(at, o, 10, 6, look.base, 21 + r * 0.8 - press * 7))];
}

/** A round chair of a waiting room; at turn 0 who sits on it looks to the front. */
export function shell(id: string, spot: Spot, look: { shell: Material; leg: Material }): Body[] {
  const at = foot(spot);
  const back = times(5, (i) => {
    const [a, b] = [148 + i * 12.8, 148 + (i + 1) * 12.8];
    const o = { x: 0, y: 0 };
    return prism(at, [onArc(o, 92, a), onArc(o, 116, a), onArc(o, 116, b), onArc(o, 92, b)], 190 + 26 * Math.sin((Math.PI * (i + 0.5)) / 5), look.shell, { from: 213 });
  });
  return [
    join(`${id} pé`, disk(at, { x: 0, y: 0 }, 78, 12, look.leg), disk(at, { x: 0, y: 0 }, 14, 170, look.leg, 12)),
    join(`${id} assento`, disk(at, { x: 0, y: 0 }, 114, 30, look.shell, 182)),
    join(`${id} encosto`, ...back),
  ];
}

/** A round clock on a wall, at a time of its own. */
export const clock = (id: string, wall: Plane, at: Pt, r: number, look: { rim: Material; face: string; hand: string }, hour: number, minute: number): Body => {
  const piece = disk(wall, at, r, 20, look.rim);
  const hand = (turn: number, long: number, wide: number, color: string) => line([[0, 0], [Math.sin(turn * RAD) * long, -Math.cos(turn * RAD) * long]], color, wide);
  return join(id, { hulls: piece.hulls, paint: [...piece.paint, { kind: 'marks', plane: moved(wall, at, 20), marks: [disc(0, 0, r - 14, look.face), ...times(12, (i) => disc(Math.sin(i * 30 * RAD) * (r - 30), -Math.cos(i * 30 * RAD) * (r - 30), i % 3 ? 4 : 7, '#8A8A90')), hand((hour + minute / 60) * 30, r * 0.42, 12, INK), hand(minute * 6, r * 0.62, 8, INK), disc(0, 0, 10, look.hand)] }] });
};
