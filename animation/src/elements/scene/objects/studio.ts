/** Objects of the light studio as bodies (docs/planos/identidade-animacao-lotus.md, "Ambientes"): sizes in px of the stage. */
import type { Pt } from '../../diagram/path.ts';
import { box, disk, facing, join, lying, moved, on, prism, shadowMarks, swung, type Body, type Light, type Material, type Plane } from '../perspective/body.ts';
import { dashed } from '../perspective/dashes.ts';
import { circle, disc, rect, roundedRect, times, type Mark } from '../perspective/marks.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { Easing } from '../../../time/easing.ts';
import { mix } from '../perspective/solid.ts';
import { inTwoStates, isLit, pool, type Lamp } from '../perspective/spotlight.ts';

const INK = '#0A0A0A';
const WHITE = '#FFFFFF';

// The grays of an object are its material and do not follow the brand.
const OFF: Material = { front: '#191919', up: '#5A5A5A', left: '#444444', right: '#3A3A3A', down: '#0E0E0E', edge: '#6A6A6A' };
const ON: Material = { front: '#F3F3F3', up: '#D8D8D8', left: '#A8A8A8', right: '#8C8C8C', down: '#6E6E6E', edge: '#FFFFFF' };
const PHONE: Material = { front: '#1C1C1C', up: '#8A8A8A', left: '#5E5E5E', right: '#444444', down: '#0A0A0A', edge: '#6A6A6A' };
const DIM_PAPER: Material = { front: '#3B3B3B', up: '#6A6A6A', left: '#525252', right: '#484848', down: '#1E1E1E' };
const PAPER: Material = { front: WHITE, up: WHITE, left: '#D2D2D2', right: '#BDBDBD', down: '#9A9A9A' };
const STEEL: Material = { front: '#3A3A3A', up: '#5E5E5E', left: '#565656', right: '#2A2A2A', down: '#161616' };
const ARROW: Material = { front: INK, up: '#4A4A4A', left: '#3A3A3A', right: '#1E1E1E', down: '#161616' };

const DASH = '#8A8A8A';
/** Shadow over a drawing that still shows through it. */
const SHADE = '#00000059';
const area = (points: readonly Pt[], fill: string): Mark => ({ kind: 'area', points, fill });
type Way = readonly (readonly [number, number])[];
const pts = (list: Way): Pt[] => list.map(([x, y]) => ({ x, y }));

/** A line as areas, so the edge of the light can cut it. */
function stroke(points: Way, width: number, fill: string): Mark[] {
  const half = width / 2;
  const pieces = points.slice(1).map(([x, y], i) => {
    const [a, b] = points[i];
    const length = Math.hypot(x - a, y - b);
    const [nx, ny] = [(-(y - b) / length) * half, ((x - a) / length) * half];
    return area(pts([[a + nx, b + ny], [x + nx, y + ny], [x - nx, y - ny], [a - nx, b - ny]]), fill);
  });
  return [...pieces, ...points.map(([x, y]) => area(circle(x, y, half, 12), fill))];
}

const check = (x: number, y: number, s: number, width: number, fill: string) => stroke([[x - s * 0.45, y + s * 0.02], [x - s * 0.1, y + s * 0.36], [x + s * 0.48, y - s * 0.34]], width, fill);

function picture(x: number, y: number, w: number, h: number): Mark[] {
  const at = (list: Way) => pts(list.map(([a, b]) => [x + a * w, y + b * h]));
  const hill = (from: number, lift: number, bend: number): Way => [...times(17, (i) => [i / 16, from - lift * Math.sin((i / 16) * Math.PI * bend + 0.4)] as const), [1, 1], [0, 1]];
  return [rect(x, y, w, h, '#CFCFCF'), disc(x + w * 0.72, y + h * 0.3, h * 0.17, WHITE), area(at(hill(0.72, 0.2, 1.5)), '#9A9A9A'), area(at(hill(0.84, 0.13, -1.2)), '#4C4C4C')];
}

/** The light of the stage, and the bodies that throw their shadow on a face. */
export interface Lit {
  lamp: Lamp;
  light: Light;
  over?: readonly Body[];
}

const face = (plane: Plane, outline: readonly Pt[], { lamp, light, over = [] }: Lit, lit: boolean, dark: readonly Mark[], ready: readonly Mark[]): Mark[] => [
  ...inTwoStates(outline, pool(lamp, plane), lit, dark, ready),
  ...(lit ? shadowMarks(plane, outline, over, light, SHADE) : []),
];

export const WINDOW = { w: 860, h: 600, d: 74, r: 26, bar: 54, button: { x: 48, y: 352, w: 222, h: 72 }, image: { x: 452, y: 148, w: 364, h: 276 } } as const;
const CARDS = { xs: [48, 312, 576], y: 462, w: 240, h: 102 } as const;

/** Frames the cursor takes to drag the frame of the picture open. */
export const DRAG = 20;
/** Part of a drawing that is done `since` frames after the plan started: it begins at `at` and takes `frames`. */
const drawn = (marks: readonly Mark[], since: number, at: number, frames = 9) => marks.slice(0, Math.round(marks.length * interpolate(since, [at, at + frames], [0, 1])));

/** The page as a plan: only dashes, drawn from the top to the bottom. */
function plan(since: number): Mark[] {
  const { w, bar, button, image } = WINDOW;
  const frame = (x: number, y: number, bw: number, h: number, r = 8) => dashed(roundedRect({ x, y, w: bw, h, r }), DASH, 4.5, 18, 13);
  const pulled = Easing.inOut(Easing.sine)(interpolate(since, [0, DRAG], [0, 1]));
  const crossed = interpolate(since, [DRAG, DRAG + 7], [0, 1]);
  const across = (a: Pt, b: Pt): Mark[] => (crossed > 0 ? [{ kind: 'line', points: [a, { x: a.x + (b.x - a.x) * crossed, y: a.y + (b.y - a.y) * crossed }], color: '#4A4A4A', width: 4.5 }] : []);
  const [l, t, r, b] = [image.x + 14, image.y + 14, image.x + image.w - 14, image.y + image.h - 14];
  return [
    rect(0, bar - 5, w, 5, '#5A5A5A'),
    ...[34, 66, 98].flatMap((x) => [disc(x, bar / 2, 10, DASH), disc(x, bar / 2, 5, OFF.front)]),
    ...drawn(frame(48, 82, 150, 34), since, 0),
    ...drawn(frame(560, 84, 256, 30), since, 2),
    ...drawn(frame(48, 146, 340, 50), since, 4),
    ...drawn(frame(48, 208, 270, 50), since, 8),
    ...drawn(frame(48, 276, 316, 44), since, 12),
    ...drawn(frame(button.x, button.y, button.w, button.h - 6, 28), since, 16),
    ...(pulled > 0.05 ? frame(image.x, image.y, image.w * pulled, image.h * pulled) : []),
    ...across({ x: l, y: t }, { x: r, y: b }),
    ...across({ x: r, y: t }, { x: l, y: b }),
    ...CARDS.xs.flatMap((x, i) => drawn(frame(x, CARDS.y, CARDS.w, CARDS.h), since, 18 + i * 3)),
  ];
}

export type ButtonState = 'rest' | 'down' | 'done';

/** The same page, ready. */
function page(state: ButtonState, accent: string): Mark[] {
  const { w, h, bar, button: b, image } = WINDOW;
  const low = state === 'rest' ? 0 : 5;
  const icons = [
    (x: number, y: number) => check(x + 22, y + 22, 24, 6, WHITE),
    (x: number, y: number) => stroke([[x + 22, y + 10], [x + 22, y + 24], [x + 32, y + 29]], 6, WHITE),
    (x: number, y: number) => times(3, (k) => rect(x + 9 + k * 10, y + 27 - k * 8, 7, 8 + k * 8, WHITE)),
  ];
  return [
    rect(0, 0, w, h, '#F3F3F3', 22),
    rect(0, 20, w, bar - 20, '#D6D6D6'),
    rect(0, 0, w, 40, '#D6D6D6', 22),
    ...[34, 66, 98].map((x) => disc(x, bar / 2, 9, '#929292')),
    rect(140, 12, 380, 30, WHITE, 15),
    rect(160, 23, 150, 9, '#A0A0A0', 4),
    disc(63, 99, 15, INK),
    rect(90, 91, 108, 16, INK, 6),
    ...[560, 632, 704].map((x) => rect(x, 94, 48, 10, '#929292', 4)),
    rect(770, 82, 46, 34, INK, 16),
    rect(48, 148, 340, 44, INK, 5),
    rect(48, 208, 270, 44, INK, 5),
    rect(48, 278, 310, 13, '#929292', 5),
    rect(48, 304, 236, 13, '#929292', 5),
    rect(b.x, b.y + 6, b.w, b.h - 6, mix(accent, '#000000', 0.34), 30),
    rect(b.x, b.y + low, b.w, b.h - 6, accent, 30),
    ...(state === 'done' ? check(b.x + b.w / 2, b.y + 38, 42, 10, WHITE) : [rect(b.x + 46, b.y + 26 + low, 90, 14, WHITE, 6), ...stroke([[b.x + 160, b.y + 21 + low], [b.x + 172, b.y + 33 + low], [b.x + 160, b.y + 45 + low]], 7, WHITE)]),
    ...picture(image.x, image.y, image.w, image.h),
    ...CARDS.xs.flatMap((x, i): Mark[] => [
      rect(x, CARDS.y + 5, CARDS.w, CARDS.h, '#C6C6C6', 12),
      rect(x, CARDS.y, CARDS.w, CARDS.h, WHITE, 12),
      rect(x + 18, CARDS.y + 26, 44, 44, INK, 10),
      ...icons[i](x + 18, CARDS.y + 26),
      rect(x + 80, CARDS.y + 28, 110, 14, INK, 5),
      rect(x + 80, CARDS.y + 54, 138, 10, '#B0B0B0', 4),
    ]),
  ];
}

/** Post and round foot behind a screen, from `from` px below its top to the floor. */
function stand(id: string, plane: Plane, x: number, from: number, floor: number, wide: number): Body {
  const [px, py, pz] = on(plane, { x, y: from }, -18);
  return join(id, disk(lying([px, py, floor]), { x: 0, y: 0 }, wide, 14, STEEL), box(facing([px - 11, py - 11, pz]), { x: 0, y: 0, w: 22, h: pz - floor - 14 }, 22, STEEL));
}

/** Browser window on a stand: a plan in the dark, `since` frames after it started, and the ready page where the light is. */
export function browser(plane: Plane, floor: number, light: Lit, since: number, state: ButtonState, accent: string): Body[] {
  const { w, h, d, r } = WINDOW;
  const front = moved(plane, { x: 0, y: 0 }, d);
  const lit = isLit(light.lamp, front, w, h);
  const outline = roundedRect({ x: 4, y: 4, w: w - 8, h: h - 8, r: r - 4 });
  return [stand('pé da janela', plane, w / 2, h * 0.6, floor, 116), join('janela', box(plane, { x: 0, y: 0, w, h, r }, d, lit ? ON : OFF, { main: face(front, outline, light, lit, plan(since), page(state, accent)) }))];
}

export const HANDSET = { w: 172, h: 348, d: 24, r: 28, rim: 9 } as const;

export function phone(plane: Plane, floor: number, light: Lit, since: number, done: boolean, accent: string): Body[] {
  const { w, h, d, r, rim } = HANDSET;
  const front = moved(plane, { x: 0, y: 0 }, d);
  const lit = isLit(light.lamp, front, w, h);
  const frame = (x: number, y: number, bw: number, bh: number, br = 6) => dashed(roundedRect({ x, y, w: bw, h: bh, r: br }), DASH, 4, 12, 9);
  const dark = [frame(26, 52, w - 52, 100), frame(26, 172, w - 52, 38), frame(26, 226, w - 52, 38), frame(26, 286, w - 52, 34, 16)].flatMap((marks, i) => drawn(marks, since, 14 + i * 4));
  const ready: Mark[] = [
    rect(rim, rim, w - 2 * rim, h - 2 * rim, '#F3F3F3', r - rim),
    rect(w / 2 - 24, 18, 48, 12, INK, 6),
    rect(24, 44, 64, 11, INK, 5),
    ...times(3, (i) => rect(w - 44, 42 + i * 7, 22, 4, INK)),
    ...picture(22, 66, w - 44, 88),
    ...[172, 224].flatMap((y) => [rect(22, y, w - 44, 42, WHITE, 8), rect(31, y + 10, 22, 22, INK, 6), rect(62, y + 12, 58, 8, INK, 4), rect(62, y + 26, 40, 6, '#B0B0B0', 3)]),
    rect(22, 286, w - 44, 36, accent, 17),
    ...(done ? check(w / 2, 303, 22, 6, WHITE) : [rect(w / 2 - 24, 300, 48, 9, WHITE, 4)]),
  ];
  const outline = roundedRect({ x: rim, y: rim, w: w - 2 * rim, h: h - 2 * rim, r: r - rim });
  return [stand('pé do celular', plane, w / 2, h * 0.6, floor, 62), join('celular', box(plane, { x: 0, y: 0, w, h, r }, d, lit ? PHONE : OFF, { main: face(front, outline, light, lit, dark, ready) }))];
}

export const SHEET = { w: 226, h: 300, d: 8, fold: 48 } as const;

/** Paper with the plan by hand. In the dark it is only a gray sheet. */
export function sheet(plane: Plane, light: Lit, accent: string): Body {
  const { w, h, d, fold } = SHEET;
  const outline = pts([[0, 0], [w - fold, 0], [w, fold], [w, h], [0, h]]);
  const folded = pts([[w - fold, 0], [w, fold], [w - fold, fold]]);
  const front = moved(plane, { x: 0, y: 0 }, d);
  const lit = isLit(light.lamp, front, w, h);
  const ink = (points: Way, width = 7, color = INK) => stroke(points, width, color);
  const drawing: Mark[] = [
    area(outline, WHITE),
    ...ink([[24, 36], [72, 33], [132, 36]]),
    ...ink([[24, 60], [60, 62], [96, 58]]),
    ...ink([[26, 90], [112, 86], [199, 89], [201, 137], [197, 182], [107, 185], [25, 182], [24, 135], [26, 90]]),
    ...ink([[29, 94], [110, 137], [194, 180]], 6),
    ...ink([[196, 93], [114, 134], [29, 179]], 6),
    ...ink([[31, 226], [49, 212], [90, 211], [108, 224], [102, 243], [61, 249], [34, 243], [31, 226]], 7, accent),
    ...ink([[132, 216], [165, 213], [199, 216]]),
    ...ink([[132, 240], [155, 242], [184, 239]]),
    ...ink([[31, 265], [94, 262], [168, 265]]),
    area(folded, '#C4C4C4'),
  ];
  const dim = '#7C7C7C';
  const dark: Mark[] = [area(folded, '#262626'), ...dashed(roundedRect({ x: 24, y: 32, w: 118, h: 28, r: 6 }), dim, 4, 14, 10), ...dashed(roundedRect({ x: 24, y: 86, w: 178, h: 98, r: 6 }), dim, 4, 14, 10), ...dashed(roundedRect({ x: 28, y: 208, w: 80, h: 42, r: 18 }), dim, 4, 14, 10), ...dashed(roundedRect({ x: 128, y: 214, w: 74, h: 28, r: 6 }), dim, 4, 14, 10)];
  return join('rascunho', prism(plane, outline, d, lit ? PAPER : DIM_PAPER), { hulls: [], paint: [{ kind: 'marks', plane: front, marks: face(front, outline, light, lit, dark, drawing) }] });
}

/** A plane with its foot on the floor, leaning back by some degrees and turned by `swing`; (x, y) is the left end of the foot. */
export function leaning([x, y, z]: readonly [number, number, number], h: number, lean: number, swing: number): Plane {
  const [c, s] = [Math.cos((lean * Math.PI) / 180), Math.sin((lean * Math.PI) / 180)];
  const { u, v, n } = swung({ o: [0, 0, 0], u: [1, 0, 0], v: [0, s, -c], n: [0, c, s] }, swing);
  return { o: [x - v[0] * h, y - v[1] * h, z - v[2] * h], u, v, n };
}

export const NOTE = { w: 232, h: 176, d: 6, text: 196 } as const;

/** Paper note that sticks to a face; `out` is how far from it the note still is. */
export function note(plane: Plane, corner: Pt, out: number, degrees: number, label: { text: string; size: number; prop: string }, color: string): Body {
  const { w, h, d } = NOTE;
  const at = moved(plane, corner, out, degrees);
  const paper: Material = { front: color, up: mix(color, WHITE, 0.4), left: mix(color, WHITE, 0.25), right: mix(color, INK, 0.3), down: mix(color, INK, 0.42) };
  const cut = 34;
  const outline = pts([[0, 0], [w, 0], [w, h - cut], [w - cut, h], [0, h]]);
  const marks: Mark[] = [
    rect(0, 0, w, 26, mix(color, INK, 0.14)),
    area(pts([[w, h - cut], [w - cut, h], [w - cut, h - cut]]), mix(color, INK, 0.34)),
    { kind: 'text', text: label.text, x: 18, y: 26 + (h - 26 - 28) / 2 + label.size * 0.36, size: label.size, color: INK, prop: label.prop },
    rect(18, h - 34, 130, 9, mix(color, INK, 0.5), 4),
  ];
  return join('recado', prism(at, outline, d, paper), { hulls: [], paint: [{ kind: 'marks', plane: moved(at, { x: 0, y: 0 }, d), marks }] });
}

/** The pad the note is taken from: the same paper, thicker. In the dark it is a gray of the same pink. */
export const PAD = { d: 26 } as const;
export function pad(plane: Plane, light: Lit, color: string): Body {
  const { w, h } = NOTE;
  const lit = isLit(light.lamp, moved(plane, { x: 0, y: 0 }, PAD.d), w, h);
  const [front, side] = lit ? [color, mix(color, WHITE, 0.45)] : [mix(color, INK, 0.72), mix(color, INK, 0.62)];
  const body = prism(plane, pts([[0, 0], [w, 0], [w, h], [0, h]]), PAD.d, { front, up: side, left: side, right: mix(front, INK, 0.3), down: mix(front, INK, 0.5) });
  return join('bloco', body, { hulls: [], paint: [{ kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, PAD.d), marks: [rect(0, 0, w, 26, mix(front, INK, 0.14)), ...[74, 104, 134].map((y, i) => rect(24, y, i === 2 ? 96 : 184, 6, mix(front, INK, 0.22), 3))] }] });
}

export const CURSOR = { size: 1.16, d: 16 } as const;

/** Pointer in front of a face: its tip is at a point of the face, `out` px from it. */
export function cursor(plane: Plane, tip: Pt, out: number): Body {
  const { size: k, d } = CURSOR;
  const at = (list: Way) => pts(list.map(([x, y]) => [tip.x + x * k, tip.y + y * k]));
  const head = at([[0, 0], [70, 66], [40, 69], [0, 100]]);
  const tail = at([[21, 82], [40, 69], [59, 110], [40, 119]]);
  const outline = at([[0, 0], [70, 66], [40, 69], [59, 110], [40, 119], [21, 82], [0, 100]]);
  const inner = at([[7, 16], [54, 60], [30, 62.5], [50, 105], [43.5, 108], [24, 67], [7, 84]]);
  return join('cursor', prism(plane, outline, d, ARROW, { from: out, convex: [head, tail] }), { hulls: [], paint: [{ kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, out + d), marks: [area(inner, WHITE)] }] });
}
