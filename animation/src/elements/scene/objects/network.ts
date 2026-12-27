/** Objects of the server room as bodies (docs/planos/identidade-animacao-lotus.md, "Ambientes"): sizes in px of the wall. */
import type { Pt } from '../../diagram/path.ts';
import { box, cutRect, disk, facing, join, lying, moved, prism, swung, type Body, type Light, type Material, type Plane, shadowMarks } from '../perspective/body.ts';
import { strip, type CableLook } from '../perspective/cable.ts';
import { disc, line, rect, times, type Mark } from '../perspective/marks.ts';
import { mix } from '../perspective/solid.ts';

const INK = '#0A0A0A';
const WHITE = '#FFFFFF';

// The grays of an object are its material and do not follow the brand.
const WHITE_PLASTIC: Material = { front: '#ECECEC', up: '#FFFFFF', left: '#FFFFFF', right: '#ABABAB', down: '#8C8C8C', edge: '#FFFFFF' };
const CLEAR_PLASTIC: Material = { front: '#D3D3D3', up: '#F2F2F2', left: '#F2F2F2', right: '#9A9A9A', down: '#868686', edge: '#F4F4F4' };
const RACK: Material = { front: '#151515', up: '#414141', left: '#2A2A2A', right: '#3B3B3B', down: '#080808', edge: '#4E4E4E' };
const UNIT: Material = { front: '#303030', up: '#686868', left: '#4A4A4A', right: '#1E1E1E', down: '#101010', edge: '#4C4C4C' };
const CORD: Material = { front: '#8F8F8F', up: '#B8B8B8', left: '#B8B8B8', right: '#5E5E5E', down: '#4E4E4E' };
const LIT_CORD: Material = { front: '#FFFFFF', up: '#FFFFFF', left: '#FFFFFF', right: '#B0B0B0', down: '#9C9C9C' };
const SPOOL: Material = { front: '#C9C9C9', up: '#EFEFEF', left: '#EFEFEF', right: '#8D8D8D', down: '#7B7B7B', edge: '#E6E6E6' };
const WOUND: Material = { front: '#9A9A9A', up: '#B9B9B9', left: '#B0B0B0', right: '#717171', down: '#5C5C5C' };
const JACKET: Material = { front: '#FFFFFF', up: '#FFFFFF', left: '#FFFFFF', right: '#B9B9B9', down: '#A2A2A2' };
const DEAD: Material = { front: '#8A8A8A', up: '#ADADAD', left: '#ADADAD', right: '#666666', down: '#5A5A5A' };

const flatOf = (color: string): Material => ({ front: color, up: mix(color, WHITE, 0.32), left: mix(color, WHITE, 0.32), right: mix(color, '#000000', 0.3), down: mix(color, '#000000', 0.38) });

export const cableLook = (accent: string, tip: string): CableLook => ({ jacket: JACKET, off: DEAD, lit: flatOf(accent), tip: flatOf(tip) });

/** Opening of a network port with its notch and its eight contacts; (x, y) is the corner. */
export function port(x: number, y: number, w: number, light = false): Mark[] {
  const h = w * 0.86;
  const step = w * 0.17;
  const hole: Pt[] = [[0, h], [0, step * 2], [step, step * 2], [step, step], [step * 2, step], [step * 2, 0], [w - step * 2, 0], [w - step * 2, step], [w - step, step], [w - step, step * 2], [w, step * 2], [w, h]].map(([px, py]) => ({ x: x + px, y: y + py }));
  const pin = w * 0.055;
  return [
    rect(x - w * 0.13, y - w * 0.13, w * 1.26, h + w * 0.26, light ? '#B4B4B4' : '#4A4A4A', 3),
    { kind: 'area', points: hole, fill: '#050505' },
    ...(w >= 30 ? times(6, (i) => rect(x + w * 0.18 + i * w * 0.115, y + h - w * 0.2, pin, w * 0.2, '#8F8F8F')) : []),
  ];
}

export const RACK_SIZE = { w: 600, d: 290, foot: 26, unit: 82, rail: 46, head: 26, out: 14 } as const;
const PORTS = { patch: 8, patchW: 36, switch: 10, switchW: 27, switchX: 130 } as const;
const inside = RACK_SIZE.w - 2 * RACK_SIZE.rail;
const patchX = (i: number) => ((i + 0.5) * inside) / PORTS.patch;
const switchX = (i: number) => PORTS.switchX + ((i + 0.5) * (inside - PORTS.switchX - 14)) / PORTS.switch;

/** Which port of the switch feeds which one of the patch panel. */
const CORDS = [[1, 0], [2, 1], [3, 3], [5, 5]] as const;
/** The one of the scene. */
export const FEED = { patch: 6, switch: 8 } as const;

export interface RackState {
  /** Ports of the switch that are on, 0 to 10. */
  on: number;
  /** The cord of the scene is lit; the label over its port is the color of the brand. */
  fed: boolean;
  /** Frame, for the small lights that blink. */
  frame: number;
}

function patchPanel(accent: string | null): Mark[] {
  return times(PORTS.patch, (i): Mark[] => {
    const x = patchX(i);
    const mine = i === FEED.patch && accent !== null;
    return [
      ...(mine ? [rect(x - 25, 7, 50, 19, WHITE, 3), rect(x - 21, 11, 42, 11, accent!, 2)] : [rect(x - 22, 9, 44, 15, '#CFCFCF', 2), rect(x - 14, 14, 28, 5, '#8A8A8A')]),
      ...port(x - PORTS.patchW / 2, 36, PORTS.patchW),
    ];
  }).flat();
}

function switchFront({ on: lights, frame }: RackState): Mark[] {
  return [
    rect(18, 16, 74, 9, '#8A8A8A', 2),
    rect(18, 32, 46, 7, '#565656', 2),
    ...times(4, (i) => rect(18 + i * 16, 56, 10, 10, i === 0 || (lights > 0 && i < 3) ? WHITE : '#565656', 2)),
    ...times(PORTS.switch, (i): Mark[] => {
      const x = switchX(i);
      const live = i < lights;
      // Traffic: each port blinks with its own step, the same on every render.
      const busy = live && (frame + i * 7) % (11 + (i % 4) * 3) < 4;
      return [rect(x - 12, 11, 11, 11, live ? WHITE : '#3E3E3E', 2), rect(x + 3, 11, 11, 11, live && !busy ? WHITE : '#3E3E3E', 2), ...port(x - PORTS.switchW / 2, 36, PORTS.switchW)];
    }).flat(),
  ];
}

const organizer = (): Mark[] => times(9, (i) => {
  const x = ((i + 0.5) * inside) / 9;
  return [rect(x - 13, 12, 26, 58, '#0B0B0B', 5), rect(x - 8, 17, 16, 6, '#5A5A5A', 2)];
}).flat();

const vents = (): Mark[] => times(3, (r) => times(15, (i) => rect(26 + i * 31.4, 20 + r * 17, 21, 8, '#141414', 3))).flat();

/**
 * Open rack with a lateral panel, standing on its feet: patch panel, organizer, switch, blank panel. `corner` is
 * the front corner of its top, at the left.
 */
export function rack(corner: readonly [number, number, number], floor: number, state: RackState, accent: string, light: Light, laid: readonly Body[]): Body {
  const { w, d, foot, unit, rail, head, out } = RACK_SIZE;
  const [x, y, top] = corner;
  const front = facing([x, y - d, top]);
  const h = top - floor - foot;
  const shade = '#050505';
  const units = [patchPanel(state.fed ? accent : null), organizer(), switchFront(state), vents()];
  const holes = (left: number) => times(Math.floor((h - 30) / 27), (i) => rect(left, 20 + i * 27, 11, 13, '#474747', 2));
  const cords = CORDS.map(([from, to]) => cord(moved(front, { x: rail, y: head }, d + out), from, to, false));
  const mine = cord(moved(front, { x: rail, y: head }, d + out), FEED.patch, FEED.switch, state.fed);
  const all = [...cords, mine];
  const topPlane = lying([x, y - d, top]);
  const topArea = [{ x: 0, y: 0 }, { x: w, y: 0 }, { x: w, y: d }, { x: 0, y: d }];
  const slats = times(6, (r) => times(2, (i) => rect(56 + i * 92, 56 + r * 22, 78, 9, '#161616', 4))).flat();
  return join(
    'rack',
    ...[[14, 20], [w - 54, 20], [14, d - 60], [w - 54, d - 60]].map(([fx, fy]) => box(facing([x + fx, y - d + fy, floor + foot]), { x: 0, y: 0, w: 40, h: foot }, 40, RACK)),
    box(front, { x: 0, y: 0, w, h }, d, RACK, {
      main: [...holes(14), ...holes(w - 25), rect(rail - 6, 10, inside + 12, h - 20, '#070707')],
      right: [rect(18, 20, d - 36, h - 40, '#565656', 6), rect(22, 24, d - 44, h - 48, '#343434', 5), ...slats, disc(46, h - 66, 13, '#141414'), disc(46, h - 66, 6, '#B0B0B0')],
      up: [rect(12, 12, w - 24, d - 24, '#363636', 6), ...times(12, (i) => rect(38 + i * 26, 64, 12, d - 128, '#1C1C1C', 5)), ...shadowMarks(topPlane, topArea, laid, light, '#161616')],
    }),
    ...units.map((marks, i) => {
      const y0 = head + i * unit;
      const face = moved(front, { x: rail, y: y0 }, d + out);
      const area = cutRect({ x: 0, y: 0, w: inside, h: unit - 6 });
      return box(front, { x: rail, y: y0, w: inside, h: unit - 6, r: 5 }, out, UNIT, { main: [...marks, ...shadowMarks(face, area, all, light, shade)] }, d);
    }),
    ...all,
  );
}

/** A patch cord from the patch panel down to the switch, two units below. */
function cord(plane: Plane, from: number, to: number, lit: boolean): Body {
  const [a, b] = [patchX(from), switchX(to)];
  const [top, bottom] = [54, RACK_SIZE.unit * 2 + 54];
  const middle = RACK_SIZE.unit + 38;
  const half = Math.abs(b - a) / 2;
  const way: Pt[] = half < 1 ? [{ x: a, y: top }, { x: a, y: bottom }] : [{ x: a, y: top }, { x: a, y: middle - half }, { x: b, y: middle + half }, { x: b, y: bottom }];
  const material = lit ? LIT_CORD : CORD;
  return join(`cabo curto ${from}`, strip(plane, way, 13, 12, material), ...[[a, top], [b, bottom]].map(([x, y]) => box(plane, { x: x - 11, y: y - 13, w: 22, h: 26, r: 3 }, 16, material)));
}

export const OUTLET = { w: 270, h: 262, d: 100, cut: 30, port: 168 } as const;

/** Network outlet of the wall, with the port of the scene on its right side. `done` turns its light on. */
export function outlet(corner: Pt, done: boolean, accent: string): Body {
  const { w, h, d, cut } = OUTLET;
  const middle = { x: w / 2, y: 176 };
  return join('tomada', box(facing([corner.x, 0, -corner.y]), { x: 0, y: 0, w, h, cut }, d, WHITE_PLASTIC, {
    main: [
            rect(44, 38, w - 88, 72, '#D2D2D2', 6),
      ...port(w / 2 - 76, 50, 56, true),
      ...port(w / 2 + 20, 50, 56, true),
      { kind: 'area', points: cutRect({ x: middle.x - 42, y: middle.y - 42, w: 84, h: 84, cut: 24 }), fill: done ? accent : '#BDBDBD' },
      ...(done ? [line([[middle.x - 20, middle.y + 1], [middle.x - 5, middle.y + 16], [middle.x + 21, middle.y - 14]], WHITE, 10)] : [{ kind: 'area' as const, points: cutRect({ x: middle.x - 18, y: middle.y - 18, w: 36, h: 36, cut: 10 }), fill: '#7A7A7A' }]),
    ],
    right: [rect(18, OUTLET.port - 34, 58, 68, '#7E7E7E', 4), rect(24, OUTLET.port - 28, 46, 56, INK, 3)],
  }));
}

export const PLUG = { metal: 58, boot: 84, w: 54, d: 38, out: 5 } as const;

/** A network plug whose cable leaves by `back`, turned by `degrees` (0 is to the left). `inside` px of it are in the port. */
export function plug(wall: Plane, back: Pt, degrees: number, insidePort: number, accent: string): Omit<Body, 'id'> {
  const { metal, boot, w, d, out } = PLUG;
  const plane = moved(wall, back, 0, degrees);
  const seenMetal = Math.max(0.5, metal - insidePort);
  const grip = flatOf(accent);
  const outline: Pt[] = [[0, -20], [-26, -w / 2 - 3], [-boot, -w / 2 - 3], [-boot, w / 2 + 3], [-26, w / 2 + 3], [0, 20]].map(([x, y]) => ({ x, y }));
  const red: Pt[] = [[-7, -14], [-29, -w / 2 + 4], [-boot + 7, -w / 2 + 4], [-boot + 7, w / 2 - 4], [-29, w / 2 - 4], [-7, 14]].map(([x, y]) => ({ x, y }));
  const base = prism(plane, outline, d - 6, JACKET, { from: out });
  const cover = prism(plane, red, 10, grip, { from: out + d - 6 });
  const ribs: Mark[] = times(3, (i) => rect(-boot + 20 + i * 14, -15, 6, 30, mix(accent, '#000000', 0.35), 2));
  const clear = box(plane, { x: -boot - seenMetal, y: -w / 2 + 3, w: seenMetal, h: w - 6 }, d - 4, CLEAR_PLASTIC, { main: seenMetal > 30 ? times(6, (i) => rect(8, 7 + i * 6.4, seenMetal - 24, 3.4, '#7C7C7C')) : [] }, out + 2);
  return {
    hulls: [...clear.hulls, ...base.hulls, ...cover.hulls],
    paint: [...clear.paint, ...base.paint, ...cover.paint, { kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, out + d + 4), marks: ribs }],
  };
}

export const TAG = { w: 318, h: 112, point: 46, d: 10 } as const;

/** Cable tag on the wall: one end is a point with a hole, as the tag of the titles of the brand. It comes out from the point; the name is on it when it is whole. */
export function tag(wall: Plane, at: Pt, out: number, label: { text: string; size: number; prop: string }): Body {
  const { w, h, point, d } = TAG;
  const end = point + (w - point) * Math.max(0.05, out);
  const outline: Pt[] = [[0, h / 2], [point, 0], [end, 0], [end, h], [point, h]].map(([x, y]) => ({ x, y }));
  const plane = moved(wall, at);
  const piece = prism(plane, outline, d, { ...WHITE_PLASTIC, front: '#FFFFFF' });
  const name: Mark[] = out < 1 ? [] : [{ kind: 'text', text: label.text, x: point + 26, y: h / 2 + label.size * 0.35, size: label.size, color: INK, prop: label.prop }];
  return { id: 'etiqueta', hulls: piece.hulls, paint: [...piece.paint, { kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, d), marks: [disc(point + 4, h / 2, 8, '#4A4A4A'), ...name] }] };
}

const octagon = (r: number): Pt[] => cutRect({ x: -r, y: -r, w: 2 * r, h: 2 * r, cut: r * 0.586 });

/** Cable spool standing on the floor, its flanges cut at 45°, turned so that the wound cable shows. (x, y) is the middle of its back. */
export function spool(x: number, y: number, floor: number, r: number): Body {
  const plane = swung(facing([x, y, floor + r]), 34);
  const flange = (from: number) => prism(plane, octagon(r), 13, SPOOL, { from, fill: SPOOL.edge });
  const turns = times(6, (i) => disk(plane, { x: 0, y: 0 }, r * (i % 2 ? 0.74 : 0.78), 17, i % 2 ? WOUND : { ...WOUND, up: '#C9C9C9', left: '#C4C4C4', right: '#868686' }, 13 + i * 17));
  const end = 13 + 6 * 17;
  const marks: Mark[] = [
    { kind: 'area', points: octagon(r - 5), fill: SPOOL.front },
    { kind: 'area', points: octagon(r * 0.52), fill: '#AFAFAF' },
    ...times(4, (i): Mark => {
      const angle = (i * Math.PI) / 2 + Math.PI / 4;
      return disc(Math.cos(angle) * r * 0.72, Math.sin(angle) * r * 0.72, r * 0.075, '#7E7E7E');
    }),
    { kind: 'area', points: octagon(r * 0.2), fill: '#1E1E1E' },
  ];
  return join('bobina', flange(0), ...turns, flange(end), { hulls: [], paint: [{ kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, end + 13), marks }] });
}
