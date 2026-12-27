/** Objects of the meeting table of the Lotus Squad (docs/planos/identidade-animacao-lotus.md, "Ambientes"): sizes in px of the table. */
import type { Pt } from '../../diagram/path.ts';
import { box, facing, join, lying, moved, prism, shadowMarks, type Body, type Hull, type Light, type Material, type Plane } from '../perspective/body.ts';
import { cable } from '../perspective/cable.ts';
import type { V3 } from '../perspective/camera.ts';
import { sized } from '../perspective/carry.ts';
import { hinged, leaf, onPlane, stone } from '../perspective/hinge.ts';
import { line, rect, times, type Mark } from '../perspective/marks.ts';
import { clip } from '../perspective/clip.ts';
import { mix } from '../perspective/solid.ts';
import { cableLook, plug, port } from './network.ts';

const INK = '#0A0A0A';
const WHITE = '#FFFFFF';
const area = (points: readonly Pt[], fill: string): Mark => ({ kind: 'area', points, fill });
const pts = (list: readonly (readonly [number, number])[]): Pt[] => list.map(([x, y]) => ({ x, y }));

// The grays of an object are its material and do not follow the brand.
const BOARD: Material = { front: '#1E1E1E', up: '#141414', left: '#3A3A3A', right: '#101010', down: '#080808' };
const LEAF: Material = { front: '#4A4A4A', up: '#7A7A7A', left: '#6A6A6A', right: '#3A3A3A', down: '#1A1A1A' };
const CARD: Material = { front: '#8E8E8E', up: '#A6A6A6', left: '#C2C2C2', right: '#6E6E6E', down: '#5A5A5A' };
const COVER: Material = { front: '#A2A2A2', up: '#DDDDDD', left: '#FFFFFF', right: '#8A8A8A', down: '#6E6E6E' };
const SHEET: Material = { front: '#C4C4C4', up: WHITE, left: WHITE, right: '#B4B4B4', down: '#9A9A9A' };
const UNIT: Material = { front: '#303030', up: '#3E3E3E', left: '#5A5A5A', right: '#1E1E1E', down: '#101010', edge: '#6A6A6A' };
const BOOT: Material = { front: '#ECECEC', up: WHITE, left: WHITE, right: '#ABABAB', down: '#8C8C8C' };

/** Half of the diagonal of the diamond: its corners are at the middle of the sides of the open table. */
export const HALF = 600;
export const THICK = { board: 46, leaf: 14 } as const;

/** The arms, each one with its corner of the open table and its color. The order is the one of the leaves. */
export const ARMS = [
  { id: 'pixel', sx: -1, sy: -1, color: null, shade: '#8E0F18', back: '#404040' },
  { id: 'atomx', sx: -1, sy: 1, color: '#494949', shade: '#2B2B2B', back: '#272727' },
  { id: 'cygana', sx: 1, sy: -1, color: '#FFFFFF', shade: '#CDCDCD', back: '#333333' },
  { id: 'shiva', sx: 1, sy: 1, color: '#DDDDDD', shade: '#B4B4B4', back: '#1D1D1D' },
] as const;
export type Arm = (typeof ARMS)[number];

const TRIANGLE = pts([[0, 0], [HALF * Math.SQRT2, 0], [HALF * Math.SQRT1_2, HALF * Math.SQRT1_2]]);
const DIAMOND = pts([[0, -HALF], [HALF, 0], [0, HALF], [-HALF, 0]]);

/** The surface of each arm, as it is on its own table, in the px of the world: only the part on the leaf stays. */
function surface({ id }: Arm, color: string): [readonly Pt[], string][] {
  const dark = mix(color, '#000000', id === 'atomx' ? 0.24 : id === 'pixel' ? 0.13 : 0.07);
  const wide = (x: number, y: number, w: number, h: number): Pt[] => pts([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]);
  if (id === 'pixel') return times(4, (i) => [[wide(-HALF + 96 + i * 144, -HALF, 6, HALF), dark], [wide(-HALF, -HALF + 96 + i * 144, HALF, 6), dark]] as [Pt[], string][]).flat();
  // Grooves at 45 degrees, across the hinge.
  if (id === 'atomx') return [150, 330].flatMap((at) => [[pts([[-HALF, at], [-HALF, at + 26], [-at - 26, HALF], [-at, HALF]]), dark], [pts([[-HALF, at + 26], [-HALF, at + 31], [-at - 31, HALF], [-at - 26, HALF]]), mix(color, WHITE, 0.14)]] as [Pt[], string][]);
  if (id === 'cygana') return [[wide(0, -HALF + 40, HALF, 5), dark], [wide(HALF - 45, -HALF, 5, HALF), dark]];
  return times(3, (i) => [pts([[60 + i * 230, HALF], [130 + i * 230, HALF], [430 + i * 230, 0], [360 + i * 230, 0]]), dark]);
}

/** Black in the middle, with a band along its border: `lit` of its four sides are in the color of the brand. */
export function board(lit: number, accent: string, light: Light, over: readonly Body[]): Body {
  const top = lying([0, 0, 0]);
  const inner = (by: number) => pts([[0, -HALF + by], [HALF - by, 0], [0, HALF - by], [-HALF + by, 0]]);
  const [a, b] = [inner(12), inner(36)];
  const bands = times(4, (i): Mark[] => {
    const next = (i + 1) % 4;
    const part = Math.min(1, Math.max(0, lit - i));
    const along = (from: Pt, to: Pt, t: number) => ({ x: from.x + (to.x - from.x) * t, y: from.y + (to.y - from.y) * t });
    // Facets: two sides in the light and two in the dark.
    const gray = i === 0 || i === 3 ? '#4C4C4C' : '#303030';
    return [area([a[i], a[next], b[next], b[i]], gray), ...(part > 0 ? [area([a[i], along(a[i], a[next], part), along(b[i], b[next], part), b[i]], i === 0 || i === 3 ? accent : mix(accent, '#000000', 0.28))] : [])];
  }).flat();
  return join('mesa', prism(top, DIAMOND, THICK.board, BOARD, { from: -THICK.board }), { hulls: [], paint: [{ kind: 'marks', plane: top, marks: [...bands, ...shadowMarks(top, DIAMOND, over, light, '#050505')] }] });
}

/** Never crossed by a leaf, folded or open: the two vertical planes from the middle of the table to the ends of its hinge. */
const bounds = ({ sx, sy }: Arm): Hull['planes'] => [{ at: [0, 0, 0], normal: [0, -sy, 0] }, { at: [0, 0, 0], normal: [-sx, 0, 0] }];

export function leafPlane({ sx, sy }: Arm, degrees: number): Plane {
  const [side, end] = [{ x: sx * HALF, y: 0 }, { x: 0, y: sy * HALF }];
  return sx * sy > 0 ? hinged(end, side, degrees) : hinged(side, end, degrees);
}

/** One of the four leaves: 0 folded over the board, 180 open. The light comes from above, so its colors change with the turn. */
export function tableLeaf(arm: Arm, degrees: number, accent: string, light: Light, over: readonly Body[]): Body {
  const plane = leafPlane(arm, degrees);
  const color = arm.color ?? accent;
  const up = plane.n[2];
  const shaded = (fill: string, facing: number) => mix(fill, '#000000', 0.42 * (1 - Math.max(0, facing)));
  const marks = surface(arm, color).map(([points, fill]) => area(clip(points.map((p) => onPlane(leafPlane(arm, 180), [p.x, p.y, 0])), TRIANGLE, 'crossing'), shaded(fill, up))).filter((mark) => mark.kind === 'area' && mark.points.length > 2);
  const shadows = degrees >= 180 ? shadowMarks(plane, TRIANGLE, over, light, arm.shade) : [];
  const rim = (fill: string): Mark => ({ kind: 'line', points: pts([[14, 6], [HALF * Math.SQRT2 - 14, 6]]), color: fill, width: 5 });
  return join(`aba ${arm.id}`, leaf(plane, TRIANGLE, THICK.leaf, { inner: shaded(color, up), outer: shaded(arm.back, -up), sides: LEAF, marks: [...marks, ...shadows], back: [rim(mix(arm.back, WHITE, 0.3))] }, bounds(arm)));
}

export const SWITCH = { w: 440, d: 210, h: 84 } as const;

/** Network switch on the table, with one cable in its first port. (x, y) is its back left corner. */
export function networkSwitch({ x, y, z, scale }: { x: number; y: number; z: number; scale: number }, frame: number, accent: string): Body {
  const { w, d, h } = SWITCH;
  const front = sized(facing([x, y, z + h * scale]), scale);
  const floor = sized(lying([x, y, z]), scale);
  const xs = times(6, (i) => 78 + i * 60);
  const ports = xs.flatMap((left, i): Mark[] => {
    // Traffic: each port blinks with its own step, the same on every render.
    const busy = (frame + i * 7) % (11 + (i % 4) * 3) < 4;
    return [...port(left, 34, 42), rect(left, 13, 15, 11, WHITE, 2), rect(left + 24, 13, 15, 11, busy ? '#5A5A5A' : WHITE, 2)];
  });
  const vents = times(3, (r) => times(9, (i) => rect(48 + i * 40, 46 + r * 34, 26, 14, '#1C1C1C', 5))).flat();
  const from = xs[1] + 21;
  const way = pts([[from, d + 34], [from, d + 40], [from + 28, d + 68], [from + 210, d + 68]]);
  return join(
    'switch',
    box(front, { x: 0, y: 0, w, h, r: 8 }, d, UNIT, { main: [rect(20, 20, 34, 9, '#9A9A9A', 3), rect(20, 38, 22, 7, '#6A6A6A', 3), ...ports], up: [...vents, rect(w - 96, 166, 60, 12, '#9A9A9A', 4)] }),
    box(moved(front, { x: 0, y: 0 }, d), { x: from - 19, y: h - 48, w: 38, h: 44, r: 4 }, 36, BOOT),
    cable(floor, way, 9999, cableLook(accent, accent), { tip: false }),
    plug(floor, { x: from + 206, y: d + 68 }, 180, 0, accent),
  );
}

export const FOLDER = { w: 470, d: 290, tab: 32, cover: 198, label: { x: 24, w: 330 } } as const;
const LAYERS = { back: 9, sheet: 3, cover: 9 } as const;
/** Height of the closed folder. */
export const FOLDER_TOP = LAYERS.back + LAYERS.sheet + LAYERS.cover;
export const PAGE = { w: 410, d: 266, out: 186 } as const;

const tick = (x: number, y: number, s: number): Mark => line([[x - s * 0.45, y + s * 0.02], [x - s * 0.1, y + s * 0.36], [x + s * 0.48, y - s * 0.34]], WHITE, 7);

/**
 * The folder of the case, lying. `out` (0 to 1) of its page is out, with one line for each arm; `done` of them are ticked.
 * `middle` is the middle of the folder; `over`, what throws a shadow on its cover. `scale` makes all of it bigger.
 */
export function folder(middle: V3, turn: number, out: number, done: number, label: { text: string; size: number; prop: string }, accent: string, light: Light, over: readonly Body[], scale = 1): Body {
  const { w, d, tab, cover } = FOLDER;
  const plane = sized(moved(lying(middle), { x: 0, y: 0 }, 0, turn), scale);
  const at = moved(plane, { x: -w / 2, y: -d / 2 });
  const back = pts([[0, 0], [18, -tab], [160, -tab], [184, 0], [w, 0], [w, d], [0, d]]);
  const convex = [pts([[0, 0], [w, 0], [w, d], [0, d]]), pts([[0, 0], [18, -tab], [160, -tab], [184, 0]])];
  const page = moved(at, { x: (w - PAGE.w) / 2, y: 12 - PAGE.out * out }, LAYERS.back + LAYERS.sheet);
  const rows = times(4, (i): Mark[] => {
    const [x, y] = [28 + (i % 2) * 194, 24 + Math.floor(i / 2) * 78];
    const on = i < done;
    return [rect(x, y, 56, 56, on ? accent : '#8A8A8A', 9), ...(on ? [tick(x + 28, y + 28, 38)] : [rect(x + 6, y + 6, 44, 44, WHITE, 5)]), rect(x + 70, y + 10, i % 3 ? 96 : 80, 14, INK, 5), rect(x + 70, y + 35, i % 3 ? 66 : 88, 11, '#A6A6A6', 5)];
  }).flat();
  const top = LAYERS.back + LAYERS.sheet;
  const lid = pts([[0, d - cover], [w, d - cover], [w, d], [0, d]]);
  const face = moved(at, { x: 0, y: 0 }, FOLDER_TOP);
  // A shadow is measured in px of the world, on the same face at its own size.
  const real = moved(moved(lying(middle), { x: 0, y: 0 }, 0, turn), { x: (-w / 2) * scale, y: (-d / 2) * scale }, FOLDER_TOP * scale);
  const by = (points: readonly Pt[], k: number) => points.map(({ x, y }) => ({ x: x * k, y: y * k }));
  const shade = shadowMarks(real, by(lid, scale), over, light, '#A8A8A8').map((mark) => (mark.kind === 'area' ? { ...mark, points: by(mark.points, 1 / scale) } : mark));
  return join(
    'pasta',
    prism(at, back, LAYERS.back, CARD, { convex }),
    prism(page, pts([[0, 0], [PAGE.w, 0], [PAGE.w, PAGE.d], [0, PAGE.d]]), LAYERS.sheet, SHEET, { from: -LAYERS.sheet }),
    { hulls: [], paint: [{ kind: 'marks', plane: page, marks: rows }] },
    prism(at, lid, LAYERS.cover, COVER, { from: top }),
    { hulls: [], paint: [{ kind: 'marks', plane: face, marks: [
      rect(0, d - cover, w, 5, WHITE),
      { kind: 'text', text: label.text, x: FOLDER.label.x, y: d - cover + 54 + label.size * 0.35, size: label.size, color: INK, prop: label.prop },
      rect(FOLDER.label.x, d - 88, 180, 12, '#8E8E8E', 5),
      rect(FOLDER.label.x, d - 60, 126, 12, '#8E8E8E', 5),
      ...shade,
    ] }] },
  );
}

export const STONE = { r: 70, waist: 28, h: 88, table: 26 } as const;

/** The red stone of the Lotus: a flat top, eight sides. `middle` is the middle of its foot. */
export function redStone(middle: V3, turn: number, accent: string): Body {
  const { r, waist, h, table } = STONE;
  const ring = (radius: number, z: number): V3[] => times(4, (i) => {
    const angle = ((turn + i * 90) * Math.PI) / 180;
    return [middle[0] + Math.cos(angle) * radius, middle[1] + Math.sin(angle) * radius, middle[2] + z];
  });
  const corners = [...ring(r * 0.62, 0), ...ring(r, waist), ...ring(table, h)];
  const side = (low: number) => times(4, (i) => [low + i, low + ((i + 1) % 4), low + 4 + ((i + 1) % 4), low + 4 + i]);
  // Each face has one flat tone, by how much of the light it takes.
  const fill = ([x, y, z]: V3) => {
    const lit = -0.42 * x - 0.3 * y + 0.72 * z;
    return lit > 0.35 ? mix(accent, WHITE, Math.min(0.5, (lit - 0.35) * 0.95)) : mix(accent, '#000000', Math.min(0.55, (0.35 - lit) * 0.9));
  };
  return join('peça', stone(corners, [[8, 9, 10, 11], ...side(4), ...side(0)], fill));
}
