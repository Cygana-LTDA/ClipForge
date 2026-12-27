/** Objects of the support desk as solids (docs/planos/identidade-animacao-lotus.md, "Ambientes"): sizes in px of the table. */
import type { Pt } from '../../diagram/path.ts';
import { disc, line, rect, times, type Mark, type Rect } from '../perspective/marks.ts';
import { cylinder, slab, type At, type Solid, type Tones } from '../perspective/solid.ts';

export const INK = '#0A0A0A';
export const WHITE = '#FFFFFF';

// The grays of an object are its material and do not follow the brand.
const WHITE_PLASTIC: Tones = { top: '#EDEDED', light: '#FFFFFF', mid: '#CFCFCF', dark: '#A3A3A3', edge: '#FFFFFF' };
const BLACK_PLASTIC: Tones = { top: '#262626', light: '#565656', mid: '#161616', dark: '#0C0C0C', edge: '#5E5E5E' };
const GRAPHITE: Tones = { top: '#3A3A3A', light: '#6E6E6E', mid: '#262626', dark: '#151515', edge: '#7A7A7A' };
const METAL: Tones = { top: '#D9D9D9', light: '#FFFFFF', mid: '#A9A9A9', dark: '#7C7C7C' };
const CABLE: Tones = { top: '#3A3A3A', light: '#5A5A5A', mid: '#0A0A0A', dark: '#0A0A0A' };
const PAPER: Tones = { top: '#FFFFFF', light: '#FFFFFF', mid: '#D6D6D6', dark: '#B4B4B4' };

const CHECK = (x: number, y: number, size: number, width: number): Mark => line([[x - size * 0.45, y + size * 0.02], [x - size * 0.1, y + size * 0.36], [x + size * 0.48, y - size * 0.34]], WHITE, width);

export const DRIVE = { w: 350, d: 236, h: 62, label: { x: 102, y: 26, w: 224, h: 104 } } as const;
/** The panel across the whole top, from `scene.support-desk` v4 on: the label is read on a phone, also in an ad. */
export const WIDE_LABEL = { x: 18, y: 20, w: 314, h: 128 } as const;

/** External drive with a labelled panel. `tested` runs the bar; `done` turns the light on. */
export function drive(at: At, label: { text: string; size: number; prop: string }, tested: number, done: boolean, accent: string, panel: typeof DRIVE.label | typeof WIDE_LABEL = DRIVE.label): Solid {
  const { w, d, h } = DRIVE;
  // The bar and the light go down with a taller panel; the slits are only where there is room for them.
  const wide = panel === WIDE_LABEL;
  const [bar, light] = wide ? [170, 188] : [158, 174];
  return {
    id: 'hd',
    ...at,
    parts: [
      slab({ w, d, h, r: 26 }, WHITE_PLASTIC, {
        top: [
          ...times(wide ? 0 : 5, (i) => rect(24 + i * 14, 28, 7, d - 56, '#BDBDBD', 3)),
          rect(panel.x, panel.y, panel.w, panel.h, done ? accent : INK, 12),
          { kind: 'text', text: label.text, x: panel.x + (wide ? 10 : 14), y: panel.y + panel.h / 2 + label.size * 0.35, size: label.size, color: WHITE, prop: label.prop },
          rect(panel.x, bar, 144, 20, '#B9B9B9', 10),
          ...(tested > 0 ? [rect(panel.x, bar, Math.max(20, 144 * tested), 20, done ? accent : INK, 10)] : []),
          disc(292, light, 30, done ? accent : '#C6C6C6'),
          ...(done ? [CHECK(292, light, 32, 8)] : [disc(292, light, 13, tested > 0 ? INK : '#8A8A8A')]),
        ],
        right: [rect(d / 2 - 30, 16, 60, 30, '#5A5A5A', 5), rect(d / 2 - 23, 22, 46, 18, INK, 3)],
      }),
    ],
  };
}

/** A plug and its cable, straight along X from the socket (`away`: 0 in it, 1 a gap from it) to `end`. */
export function plug(port: Pt, away: number, end: number): Solid {
  const x = port.x - 22 + away * 50;
  // Only the metal still outside is a solid: two solids never share a place.
  const inside = Math.min(22, Math.max(0, port.x - x));
  return {
    id: 'plugue',
    x,
    y: port.y,
    parts: [
      slab({ x: inside, y: -17, z: 23, w: 24 - inside, d: 34, h: 16 }, METAL),
      slab({ x: 24, y: -26, z: 14, w: 48, d: 52, h: 34, r: 8 }, WHITE_PLASTIC, { top: [line([[17, 15], [17, 37]], '#8A8A8A', 5), line([[30, 15], [30, 37]], '#8A8A8A', 5)] }),
      slab({ x: 72, y: -8, z: 22, w: Math.max(2, end - x - 72), d: 16, h: 16 }, CABLE),
    ],
  };
}

/** What the screen of the notebook shows. */
export type Screen = { on: false } | { on: true; files: number; chosen: boolean; opened: boolean };

export const LAPTOP = { w: 480, d: 300, h: 22, screen: 300, hinge: 16 } as const;
const FILES = { columns: 3, rows: 2, x: 30, y: 62, w: 132, h: 98, gapX: 144, gapY: 110, chosen: 4 } as const;

function screenMarks(screen: Screen, accent: string): Mark[] {
  const { w, screen: h } = LAPTOP;
  const glass = { x: 14, y: 12, w: w - 28, h: h - 26 };
  if (!screen.on) {
    return [rect(glass.x, glass.y, glass.w, glass.h, '#161616', 6), { kind: 'area', points: [[w - 170, 12], [w - 70, 12], [w - 216, h - 14], [w - 316, h - 14]].map(([x, y]) => ({ x, y })), fill: '#242424' }];
  }
  const window = [rect(glass.x, glass.y, glass.w, glass.h, '#E6E6E6', 6), rect(glass.x, glass.y, glass.w, 36, '#C9C9C9', 6), rect(30, 23, 110, 14, INK, 6)];
  if (screen.opened) {
    return [...window, rect(74, 60, w - 148, h - 74, WHITE), rect(74, 60, w - 148, 26, accent), disc(w / 2 - 74, 190, 62, accent), CHECK(w / 2 - 74, 190, 68, 15), ...times(4, (i) => rect(w / 2 + 14, 142 + i * 28, i === 3 ? 74 : 128, 13, '#BDBDBD', 5))];
  }
  return [
    ...window,
    ...times(Math.min(FILES.columns * FILES.rows, screen.files), (i): Mark[] => {
      const x = FILES.x + (i % FILES.columns) * FILES.gapX;
      const y = FILES.y + Math.floor(i / FILES.columns) * FILES.gapY;
      const on = screen.chosen && i === FILES.chosen;
      return [rect(x, y, FILES.w, FILES.h, on ? accent : WHITE, 9), rect(x + 14, y + 16, 54, 14, on ? WHITE : '#7E7E7E', 5), rect(x + 14, y + 46, FILES.w - 30, 11, on ? WHITE : '#C4C4C4', 4), rect(x + 14, y + 68, FILES.w - 58, 11, on ? WHITE : '#C4C4C4', 4)];
    }).flat(),
  ];
}

const keyRow = (keys: readonly number[], unit: number, y: number, left: number, depth: number, r: number): Rect[] => {
  let x = left;
  return keys.map((units) => {
    const key = { x: x + 2.5, y: y + 2.5, w: units * unit - 5, h: depth - 5, r };
    x += units * unit;
    return key;
  });
};

/** Whole notebook, open, its screen to the viewer. */
export function laptop(at: At, screen: Screen, accent: string): Solid {
  const { w, d, h, hinge } = LAPTOP;
  const keys = times(4, (r) => keyRow(times(12, () => 1), 36, 30 + r * 33, 24, 33, 4)).flat();
  return {
    id: 'notebook',
    ...at,
    parts: [
      slab({ w, d, h, r: 18 }, GRAPHITE, {
        top: [rect(18, 25, w - 36, 142, '#141414', 7), ...keys.map((key) => rect(key.x, key.y, key.w, key.h, '#4A4A4A', key.r)), rect(w / 2 - 78, 184, 156, 96, '#5C5C5C', 9), rect(w / 2 - 74, 188, 148, 88, '#2C2C2C', 7)],
      }),
      slab({ z: h, w, d: hinge, h: LAPTOP.screen }, GRAPHITE, { front: screenMarks(screen, accent) }),
    ],
  };
}

const KEY_ROWS = [
  [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2],
  [1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.5],
  [1.75, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.25],
  [2.25, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.75],
  [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25],
];
const ENTER_ROW = 2;
export const KEYBOARD = { w: 564, d: 204 } as const;

/** Keyboard with a white Enter, which goes down while `pressed`. */
export function keyboard(at: At, pressed: boolean): Solid {
  const rows = KEY_ROWS.map((row, r) => keyRow(row, 36, 12 + r * 36, 12, 36, 6));
  const raised = (items: readonly Rect[], top: string, side: string, h = 12): Mark => ({ kind: 'raised', items, h, top, side });
  return {
    id: 'teclado',
    ...at,
    parts: [
      slab({ ...KEYBOARD, h: 16, r: 14 }, BLACK_PLASTIC, {
        top: rows.flatMap((row, r) => (r === ENTER_ROW ? [raised(row.slice(0, -1), '#474747', '#0E0E0E'), raised(row.slice(-1), pressed ? '#D0D0D0' : WHITE, '#9A9A9A', pressed ? 4 : 12)] : [raised(row, '#474747', '#0E0E0E')])),
      }),
    ],
  };
}

export function mug(at: At): Solid {
  return {
    id: 'caneca',
    ...at,
    parts: [
      cylinder({ x: 66, y: 66, r: 66, h: 118 }, PAPER, [disc(66, 66, 56, '#B9B9B9'), disc(66, 68, 53, '#2B1A16'), line([[32, 56], [40, 40], [54, 30], [68, 27]], '#8C7A74', 5)]),
      // Two arms and a grip, with a hole between them.
      slab({ x: 132, y: 56, z: 84, w: 34, d: 20, h: 16 }, PAPER),
      slab({ x: 132, y: 56, z: 28, w: 34, d: 20, h: 16 }, PAPER),
      slab({ x: 166, y: 56, z: 28, w: 16, d: 20, h: 72, r: 4 }, PAPER),
    ],
  };
}

export function mouse(at: At): Solid {
  return {
    id: 'mouse',
    ...at,
    parts: [
      slab({ w: 100, d: 158, h: 20, r: 46 }, { ...BLACK_PLASTIC, edge: undefined }),
      slab({ x: 5, y: 7, z: 20, w: 90, d: 142, h: 12, r: 42 }, { ...BLACK_PLASTIC, light: '#6E6E6E' }, { top: [line([[45, 5], [45, 56]], INK, 4), line([[5, 60], [24, 66], [45, 68], [66, 66], [85, 60]], INK, 4), rect(38, 20, 14, 32, '#B5B5B5', 7)] }),
    ],
  };
}

/** Checklist of three lines: `checked` of them have the mark. */
export function checklist(at: At, checked: number, accent: string): Solid {
  return {
    id: 'bloco',
    ...at,
    parts: [
      slab({ w: 230, d: 280, h: 18, r: 8 }, PAPER, {
        top: [
          rect(0, 0, 230, 36, '#5A5A5A', 8),
          ...times(9, (i) => rect(17 + i * 23, 5, 9, 25, '#D0D0D0', 4)),
          ...times(3, (i): Mark[] => {
            const y = 66 + i * 66;
            const on = i < checked;
            return [rect(24, y, 40, 40, on ? accent : '#8E8E8E', 7), ...(on ? [CHECK(44, y + 20, 26, 6)] : [rect(29, y + 5, 30, 30, WHITE, 4)]), rect(82, y + 7, i === 1 ? 96 : 122, 10, '#7E7E7E', 4), rect(82, y + 25, i === 2 ? 60 : 88, 8, '#C4C4C4', 4)];
          }).flat(),
        ],
      }),
    ],
  };
}

export function pen(at: At): Solid {
  return { id: 'caneta', ...at, parts: [slab({ y: 44, w: 18, d: 176, h: 15, r: 5 }, { ...BLACK_PLASTIC, edge: undefined }), slab({ w: 18, d: 44, h: 15, r: 5 }, METAL)] };
}

/** Mat under a group of objects, thin enough to have no shadow of its own to see. */
export function mat(size: { x: number; y: number; w: number; d: number }): Solid {
  const cell = 72;
  const grid = [...times(Math.floor(size.w / cell) - 1, (i) => rect((i + 1) * cell, 14, 3, size.d - 28, '#262626')), ...times(Math.floor(size.d / cell) - 1, (i) => rect(14, (i + 1) * cell, size.w - 28, 3, '#262626'))];
  return { id: 'tapete', x: size.x, y: size.y, parts: [slab({ w: size.w, d: size.d, h: 6, r: 18 }, { top: '#141414', light: '#3A3A3A', mid: '#0A0A0A', dark: '#050505', edge: '#3A3A3A' }, { top: grid })] };
}

