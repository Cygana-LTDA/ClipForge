/** Objects of the repair bench as solids (docs/planos/identidade-animacao-lotus.md, "Ambientes"): sizes in px of the table. */
import type { Pt } from '../../diagram/path.ts';
import type { Camera } from '../perspective/camera.ts';
import { dashed } from '../perspective/dashes.ts';
import { circle, disc, line, rect, roundedRect, times, type Mark, type Rect } from '../perspective/marks.ts';
import { eyeOver, lit, well } from '../perspective/relief.ts';
import { cylinder, mix, slab, type At, type Part, type Solid, type Tones } from '../perspective/solid.ts';

export const INK = '#0A0A0A';
export const WHITE = '#FFFFFF';

// The grays of an object are its material and do not follow the brand.
const CASE: Tones = { top: '#3C3C3C', light: '#767676', mid: '#2A2A2A', dark: '#161616', edge: '#8A8A8A' };
const BOARD: Tones = { top: '#2F2F2F', light: '#4C4C4C', mid: '#1C1C1C', dark: '#121212' };
const CELL: Tones = { top: '#1D1D1D', light: '#585858', mid: '#111111', dark: '#080808', edge: '#5A5A5A' };
const METAL: Tones = { top: '#D6D6D6', light: '#FFFFFF', mid: '#A6A6A6', dark: '#787878' };
const STEEL: Tones = { top: '#F2F2F2', light: '#FFFFFF', mid: '#9C9C9C', dark: '#6E6E6E' };
const LIGHT_PLASTIC: Tones = { top: '#E4E4E4', light: '#FFFFFF', mid: '#BEBEBE', dark: '#929292', edge: '#FFFFFF' };
const RUBBER: Tones = { top: '#242424', light: '#5C5C5C', mid: '#141414', dark: '#0B0B0B', edge: '#5C5C5C' };

const paint = (color: string): Tones => ({ top: color, light: mix(color, WHITE, 0.32), mid: mix(color, '#000000', 0.24), dark: mix(color, '#000000', 0.44), edge: mix(color, WHITE, 0.4) });
const area = (points: readonly Pt[], fill: string): Mark => ({ kind: 'area', points, fill });
const raised = (items: readonly Rect[], h: number, top: string, side: string): Mark => ({ kind: 'raised', items, h, top, side });

/** Clockwise around the middle and without repeated points: a side of length 0 faces nowhere. */
function tidy(points: readonly Pt[]): Pt[] {
  const c = { x: points.reduce((sum, p) => sum + p.x, 0) / points.length, y: points.reduce((sum, p) => sum + p.y, 0) / points.length };
  const around = (p: Pt) => Math.atan2(p.y - c.y, p.x - c.x);
  const sorted = [...points].sort((a, b) => around(a) - around(b));
  return sorted.filter((p, i) => Math.hypot(p.x - sorted[(i + 1) % sorted.length].x, p.y - sorted[(i + 1) % sorted.length].y) > 0.01);
}

/** Base of a notebook, open from below: a floor and four walls around it, so what goes in stands inside. */
export const BASE = { w: 860, d: 560, h: 46, wall: 18, floor: 14 } as const;

export function base(at: At): Solid {
  const { w, d, h, wall, floor } = BASE;
  const r = 30;
  const corners = roundedRect({ x: 0, y: 0, w, h: d, r });
  // The walls of the back and of the front carry the round corners; the inside of a corner stays square.
  const end = (y: number, outline: readonly Pt[], depth: number): Part => ({ outline: tidy(outline), box: { x: 0, y, w, d: depth }, z: floor, h: h - floor, tones: { ...CASE, top: '#5E5E5E', edge: undefined } });
  const side = (x: number) => slab({ x, y: r, z: floor, w: wall, d: d - 2 * r, h: h - floor }, { ...CASE, top: '#5E5E5E', edge: undefined });
  return {
    id: 'base',
    ...at,
    parts: [
      slab({ w, d, h: floor, r }, { ...CASE, edge: undefined }, { top: [rect(wall, r, w - 2 * wall, d - 2 * r, '#191919')] }),
      end(0, corners.filter((p) => p.y <= r), r),
      side(0),
      side(w - wall),
      end(d - r, corners.filter((p) => p.y >= d - r), r),
    ],
  };
}

/** The cooler: plate over the processor, two heat pipes, fins and a fan. It is screwed by the `ears`. */
export const COOLER = {
  w: 668,
  d: 276,
  plate: { x: 0, y: 60, w: 130, d: 130, h: 10 },
  fins: { x: 330, y: 18, w: 72, d: 214, h: 34 },
  fan: { x: 402, y: 10, w: 230, h: 36, hole: 94 },
  ears: [{ x: 432, y: 240 }, { x: 566, y: 240 }, { x: 632, y: 24 }],
  ear: 36,
} as const;

/** Round, with the corner where the air goes out. */
const FAN_SHAPE = (() => {
  const c = COOLER.fan.w / 2;
  return tidy([...circle(c, c, c, 64).filter((p) => !(p.x < c && p.y < c)), { x: 0, y: 6 }, { x: 6, y: 0 }]);
})();

/** Few and wide, and one of them white: the eye can follow a turn. */
const BLADES = 7;
function blade(index: number, spin: number, c: number, from: number, to: number): Pt[] {
  const at = (angle: number, r: number) => ({ x: c + Math.cos(angle) * r, y: c + Math.sin(angle) * r });
  const start = ((index * 360) / BLADES + spin) * (Math.PI / 180);
  // The two edges bend back; the blade is wider at the rim.
  const edge = (offset: number, sweep: number) => times(6, (i) => at(start + offset + sweep * (i / 5) ** 1.5, from + ((to - from) * i) / 5));
  return [...edge(0, 0.5), ...edge(0.36, 0.92).reverse()];
}

/** `spin`: degrees the fan has turned. */
export function cooler(at: At, camera: Camera, spin: number, accent: string): Solid {
  const { plate, fins, fan, ears, ear } = COOLER;
  const red = paint(accent);
  const c = fan.w / 2;
  const hole = circle(c, c, fan.hole, 56);
  const [ex, ey, ez] = eyeOver(camera, at, { x: plate.x + plate.w / 2, y: plate.y + plate.d / 2 });
  const pink = mix(accent, WHITE, 0.46);
  const mark = (spin * Math.PI) / 180;
  const blades = (fill: string, turn: number, first = fill) => times(BLADES, (i) => area(blade(i, spin + turn, c, 34, fan.hole - 7), i === 0 ? first : fill));
  return {
    id: 'cooler',
    ...at,
    parts: [
      slab({ ...plate, r: 12 }, { ...METAL, edge: '#FFFFFF' }, { top: [[18, 18], [112, 18], [18, 112], [112, 112]].flatMap(([x, y]) => [disc(x, y, 10, '#8E8E8E'), line([[x - 5, y], [x + 5, y]], '#4A4A4A', 3)]) }),
      ...[88, 132].map((y) => slab({ x: 24, y, z: plate.h, w: fins.x - 24, d: 24, h: 14, r: 10 }, STEEL, { top: [rect(8, 6, fins.x - 44, 5, WHITE, 2)] })),
      slab({ ...fins }, { ...METAL, top: '#8C8C8C' }, { top: times(12, (i) => rect(0, 4 + i * 17.6, fins.w, 9, '#E9E9E9')), front: [rect(0, 0, fins.w, 6, '#E0E0E0')] }),
      {
        outline: FAN_SHAPE.map((p) => ({ x: p.x + fan.x, y: p.y + fan.y })),
        box: { x: fan.x, y: fan.y, w: fan.w, d: fan.w },
        z: 0,
        h: fan.h,
        tones: { ...red, edge: undefined },
        top: [
          area(circle(c, c, fan.hole + 8, 56), red.mid),
          ...well([ex - fan.x, ey - fan.y, ez - fan.h], hole, red.dark, [
            { depth: 30, marks: [area(circle(c, c, fan.hole, 56), mix(accent, '#000000', 0.74)), area(lit(hole, 30), mix(accent, '#000000', 0.62))] },
            { depth: 17, marks: blades(mix(accent, '#000000', 0.3), 3) },
            { depth: 7, marks: [...blades(pink, 0, WHITE), disc(c, c, 38, red.dark)] },
            { depth: 1, marks: [disc(c, c, 36, accent), disc(c, c, 25, red.mid), disc(c + Math.cos(mark) * 15, c + Math.sin(mark) * 15, 5, pink)] },
          ]),
        ],
      },
      ...ears.map(({ x, y }) => slab({ x, y, w: ear, d: ear, h: 10, r: 8 }, { ...red, edge: undefined }, { top: [disc(ear / 2, ear / 2, 12, red.dark)] })),
    ],
  };
}

const HEAT = { side: 3, period: 44, late: 4, far: 330, length: 200, w: 28, wave: 130, bend: 12, gap: 54, h: 9 } as const;

/** Hot air that leaves the fins and goes over the back of the notebook: three ribbons side by side, then other three. `since`: frames of it. */
export function heat(at: At, since: number, accent: string): Solid[] {
  const { fins } = COOLER;
  return times(HEAT.side * 2, (i): Solid | null => {
    const lane = i % HEAT.side;
    const age = since - lane * HEAT.late - (i < HEAT.side ? 0 : HEAT.period / 2);
    if (age <= 0) return null;
    const along = (age % HEAT.period) / HEAT.period;
    // It comes out of nothing and ends in nothing by its size, without a fade.
    const size = Math.sin(Math.PI * along) ** 0.7;
    const [length, y, x] = [HEAT.length * size, fins.y + 130 - HEAT.far * along, fins.x + fins.w / 2 - 14 + (lane - 1) * HEAT.gap];
    const edge = (side: number) =>
      times(15, (k) => {
        const t = k / 14;
        const from = y + length * (t - 0.5);
        return { x: x + Math.sin((from / HEAT.wave) * 2 * Math.PI) * HEAT.bend + side * (1 + (HEAT.w / 2) * size * Math.sin(Math.PI * t) ** 0.6), y: from };
      });
    const reach = HEAT.bend + HEAT.w / 2 + 1;
    return {
      id: `calor ${i + 1}`,
      ...at,
      z: (at.z ?? 0) + fins.h + 14 + 60 * along,
      parts: [{ outline: [...edge(1), ...edge(-1).reverse()], box: { x: x - reach, y: y - length / 2, w: reach * 2, d: length }, z: 0, h: HEAT.h, tones: { ...paint(accent), edge: undefined } }],
    };
  }).filter((solid) => solid !== null);
}

/** Outline of the place of the cooler, dashed, in the px of the cooler. */
export function coolerPlace(color: string): Mark[] {
  const { plate, fan } = COOLER;
  const c = fan.w / 2;
  return [...dashed(roundedRect({ x: plate.x, y: plate.y, w: plate.w, h: plate.d, r: 10 }), color, 5, 22, 14), ...dashed(circle(fan.x + c, fan.y + c, c - 6, 48), color, 5, 22, 14)];
}

/** Screw over the height `z`, `out` of its hole; (x, y) is its middle. `turn` turns the cross of its head. */
export function screw(id: string, at: { x: number; y: number; z: number }, turn: number, out: number): Solid {
  const r = 13;
  return {
    id,
    x: at.x - r,
    y: at.y - r,
    z: at.z,
    turn,
    parts: [
      cylinder({ x: r, y: r, z: out, r, h: 7 }, STEEL, [line([[r - 8, r], [r + 8, r]], '#3A3A3A', 4), line([[r, r - 8], [r, r + 8]], '#3A3A3A', 4)]),
      ...(out > 1 ? [cylinder({ x: r, y: r, r: 5, h: out }, METAL)] : []),
    ],
  };
}

export const PLANK = { x: 24, y: 32, w: 812, d: 296, h: 6 } as const;
/** Where the plug of the battery goes, in the px of the base. */
export const PORT = { x: 336, y: 282, w: 74, d: 34 } as const;

/** Main board, in place in the base: `place` is where the cooler goes and what is drawn there. */
export function board(at: At, place: { x: number; y: number; marks: readonly Mark[] }, on: boolean, accent: string): Solid {
  const { x, y, w, d, h } = PLANK;
  const o = { x: place.x - x, y: place.y - y };
  const move = (mark: Mark): Mark => (mark.kind === 'line' || mark.kind === 'area' ? { ...mark, points: mark.points.map((p) => ({ x: p.x + o.x, y: p.y + o.y })) } : mark);
  const cpu = { x: o.x + 65, y: o.y + 125 };
  return {
    id: 'placa',
    ...at,
    parts: [
      slab({ x, y, w, d, h, r: 10 }, BOARD, {
        top: [
          // Traces turn at 45 degrees.
          ...times(4, (i) => line([[cpu.x + 60, cpu.y - 30 + i * 18], [cpu.x + 130 + i * 10, cpu.y - 30 + i * 18], [cpu.x + 170 + i * 10, cpu.y + 10 + i * 18], [cpu.x + 260, cpu.y + 10 + i * 18]], '#484848', 5)),
          disc(o.x + COOLER.fan.x + 115, o.y + COOLER.fan.y + 115, 104, '#1A1A1A'),
          raised([{ x: cpu.x - 46, y: cpu.y - 46, w: 92, h: 92, r: 6 }], 4, '#565656', '#141414'),
          rect(cpu.x - 26, cpu.y - 22, 52, 44, '#C9C9C9', 3),
          raised([{ x: 22, y: 22, w: 58, h: 40 }, { x: 24, y: 206, w: 50, h: 62 }], 8, '#4C4C4C', '#0E0E0E'),
          raised(times(5, (i) => ({ x: 104 + i * 26, y: 236, w: 16, h: 28, r: 3 })), 9, '#B9B9B9', '#6A6A6A'),
          rect(PORT.x - x - 6, PORT.y - y - 14, PORT.w + 12, 14, '#DADADA', 3),
          disc(452, 266, 10, on ? accent : '#5A5A5A'),
          ...place.marks.map(move),
        ],
      }),
    ],
  };
}

const BOLT = (x: number, y: number, s: number): Pt[] => [[0.55, 0], [0.1, 0.56], [0.44, 0.56], [0.3, 1], [0.9, 0.38], [0.52, 0.38], [0.78, 0]].map(([a, b]) => ({ x: x + a * s, y: y + b * s }));

export const BATTERY = { w: 580, d: 180, h: 24 } as const;

/** Battery of three cells. */
export function battery(at: At, accent: string): Solid {
  const { w, d, h } = BATTERY;
  return {
    id: 'bateria',
    ...at,
    parts: [
      slab({ w, d, h, r: 12 }, CELL, {
        top: [
          ...times(3, (i) => rect(14 + (i * w) / 3, 14, w / 3 - 28, d - 28, '#2B2B2B', 8)),
          rect(34, 38, 250, 104, '#E6E6E6', 6),
          rect(52, 58, 130, 18, INK, 5),
          rect(52, 90, 96, 11, '#8E8E8E', 4),
          rect(52, 112, 116, 11, '#8E8E8E', 4),
          area(BOLT(204, 56, 66), accent),
        ],
      }),
    ],
  };
}

/** Storage stick beside the battery, held by one screw. */
export function storage(at: At, accent: string): Solid {
  return {
    id: 'ssd',
    ...at,
    parts: [
      slab({ w: 176, d: 62, h: 8, r: 4 }, { ...BOARD, top: '#5A5A5A', light: '#8A8A8A' }, {
        top: [rect(0, 8, 10, 46, '#D8D8D8'), rect(20, 8, 118, 46, '#E6E6E6', 3), rect(30, 17, 62, 10, INK, 3), rect(30, 35, 84, 7, '#A0A0A0', 3), rect(104, 16, 24, 12, accent, 3), disc(158, 31, 11, '#D8D8D8'), line([[153, 31], [163, 31]], '#4A4A4A', 3)],
      }),
    ],
  };
}

/** The plug of the battery and its wires, which end `reach` px after the port. `away` 1: a gap from it; 0: in it. */
export function batteryPlug(at: At, away: number, reach: number): Solid {
  const back = away * 26;
  const { w, d } = PORT;
  return {
    id: 'conector',
    ...at,
    y: at.y + back,
    parts: [
      slab({ w, d, h: 16, r: 4 }, LIGHT_PLASTIC, { top: [line([[14, 10], [w - 14, 10]], '#8A8A8A', 4)] }),
      ...times(3, (i) => slab({ x: 14 + i * 18, y: d, z: 5, w: 9, d: Math.max(2, reach - d - back), h: 7 }, i === 1 ? { ...METAL, top: '#8E8E8E' } : { top: '#0A0A0A', light: '#4A4A4A', mid: '#0A0A0A', dark: '#050505' })),
    ],
  };
}

/** Memory module: chips, label and the contacts with their notch. */
export function memory(at: At, accent: string): Solid {
  return {
    id: 'memória',
    ...at,
    parts: [
      slab({ w: 372, d: 118, h: 9, r: 5 }, { ...BOARD, top: '#4A4A4A', light: '#8A8A8A', edge: '#7E7E7E' }, {
        top: [
          raised([22, 84, 238, 300].map((x) => ({ x, y: 22, w: 50, h: 56, r: 3 })), 8, '#1A1A1A', '#050505'),
          rect(142, 20, 88, 60, WHITE, 4),
          rect(152, 30, 56, 11, INK, 3),
          rect(152, 48, 66, 8, '#A8A8A8', 3),
          rect(152, 63, 34, 8, accent, 3),
          ...times(22, (i) => (i === 9 ? [] : [rect(14 + i * 15.8, 92, 10, 22, '#E0E0E0')])).flat(),
        ],
      }),
    ],
  };
}

const TRAY = { w: 270, d: 196, h: 40, depth: 26 } as const;
const TRAY_SCREWS = [[24, 26], [66, 40], [32, 78], [80, 92], [28, 126], [72, 134], [154, 30], [204, 52], [160, 84], [212, 108], [166, 132]] as const;

/** Tray with two wells of screws. */
export function tray(at: At, camera: Camera): Solid {
  const { w, d, h, depth } = TRAY;
  const [x, y, z] = eyeOver(camera, at, { x: w / 2, y: d / 2 });
  const wells = [0, 1].map((i) => roundedRect({ x: 14 + i * 124, y: 14, w: 118, h: d - 28, r: 14 }));
  return {
    id: 'bandeja',
    ...at,
    parts: [
      slab({ w, d, h, r: 20 }, LIGHT_PLASTIC, {
        top: wells.flatMap((hole, side) =>
          well([x, y, z - h], hole, '#A9A9A9', [
            { depth, marks: [area(roundedRect({ x: 0, y: 0, w, h: d }), '#8E8E8E'), area(lit(hole, depth), '#C6C6C6')] },
            {
              depth: depth - 5,
              marks: TRAY_SCREWS.filter(([sx]) => (sx > 130 ? 1 : 0) === side).flatMap(([sx, sy], i) => {
                const c = { x: sx + 14, y: sy + 14 };
                const [cos, sin] = [Math.cos(i * 0.9) * 7, Math.sin(i * 0.9) * 7];
                return [disc(c.x + 5, c.y + 4, 12, '#7A7A7A'), disc(c.x, c.y, 12, '#F4F4F4'), line([[c.x - cos, c.y - sin], [c.x + cos, c.y + sin]], '#4A4A4A', 3), line([[c.x + sin, c.y - cos], [c.x - sin, c.y + cos]], '#4A4A4A', 3)];
              }),
            },
          ]),
        ),
      }),
    ],
  };
}

/** Screwdriver standing on its tip, which is at (x, y, z). Below `cut` it is inside something and is not drawn. */
export function screwdriver(tip: { x: number; y: number; z: number }, turn: number, cut: number, accent: string): Solid {
  const red = paint(accent);
  const hex = (r: number, z: number, h: number, tones: Tones, top?: readonly Mark[]): Part => ({ outline: circle(0, 0, r, 6), box: { x: -r, y: -r, w: 2 * r, d: 2 * r }, z, h, tones, top });
  const from = Math.max(0, cut - tip.z);
  const all = [
    cylinder({ x: 0, y: 0, z: 0, r: 7, h: 98 }, STEEL),
    cylinder({ x: 0, y: 0, z: 98, r: 15, h: 14 }, RUBBER),
    hex(25, 112, 104, { ...red, edge: undefined }),
    hex(21, 216, 12, { ...red, top: red.light, edge: undefined }, [disc(21, 21, 11, red.mid)]),
  ];
  return { id: 'chave', ...tip, turn, parts: all.filter((part) => part.z + part.h > from + 0.5).map((part) => (part.z >= from ? part : { ...part, z: from, h: part.z + part.h - from })) };
}

export const STAND = { w: 232, d: 96, h: 60, slots: [44, 116, 188] } as const;

/** Block that keeps the tools standing: the last place is of the screwdriver; a brush and tweezers are in the others. */
export function toolStand(at: At): Solid {
  const { w, d, h, slots } = STAND;
  const y = d / 2;
  return {
    id: 'suporte',
    ...at,
    parts: [
      slab({ w, d, h, r: 14 }, RUBBER, { top: slots.map((x) => disc(x, y, 17, '#050505')) }),
      // Tweezers: two legs that meet at the top.
      slab({ x: slots[1] - 13, y: y - 6, z: h, w: 8, d: 12, h: 106 }, STEEL),
      slab({ x: slots[1] + 5, y: y - 6, z: h, w: 8, d: 12, h: 106 }, STEEL),
      slab({ x: slots[1] - 13, y: y - 6, z: h + 106, w: 26, d: 12, h: 36, r: 3 }, STEEL),
      // Brush, with the bristles up.
      cylinder({ x: slots[0], y, z: h, r: 9, h: 70 }, CELL),
      cylinder({ x: slots[0], y, z: h + 70, r: 14, h: 26 }, METAL),
      cylinder({ x: slots[0], y, z: h + 96, r: 18, h: 46 }, { top: '#6A6A6A', light: '#A0A0A0', mid: '#5A5A5A', dark: '#3E3E3E' }),
    ],
  };
}

export const TAG = { w: 304, d: 100, h: 12, slant: 26, text: { x: 46, w: 212 } } as const;

/** Name of the piece on a tag with the slanted cut of the brand. */
export function nameTag(at: At, label: { text: string; size: number; prop: string }, accent: string): Solid {
  const { w, d, h, slant, text } = TAG;
  const red = paint(accent);
  const shape = (inset: number): Pt[] => [{ x: slant + inset, y: inset }, { x: w - inset * 1.4, y: inset }, { x: w - slant - inset, y: d - inset }, { x: inset * 1.4, y: d - inset }];
  return {
    id: 'etiqueta',
    ...at,
    parts: [
      {
        outline: shape(0),
        box: { x: 0, y: 0, w, d },
        z: 0,
        h,
        tones: { ...red, top: red.edge! },
        top: [area(shape(4), accent), { kind: 'text', text: label.text, x: text.x, y: d / 2 + label.size * 0.35, size: label.size, color: WHITE, prop: label.prop }],
      },
    ],
  };
}

/** Mat of the bench. */
export function blanket(at: At, size: { w: number; d: number }): Solid {
  const cell = 84;
  const { w, d } = size;
  const grid = [...times(Math.ceil(w / cell) - 1, (i) => rect((i + 1) * cell, 16, 4, d - 32, '#2A2A2A')), ...times(Math.ceil(d / cell) - 1, (i) => rect(16, (i + 1) * cell, w - 32, 4, '#2A2A2A'))];
  return { id: 'manta', ...at, parts: [slab({ w, d, h: 8, r: 26 }, { top: '#1B1B1B', light: '#4E4E4E', mid: '#0D0D0D', dark: '#060606', edge: '#4A4A4A' }, { top: grid })] };
}
