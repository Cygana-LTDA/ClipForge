/** Objects of the reception of IRISAC as bodies (docs/planos/identidade-animacao-lotus.md, "Ambientes"): all round, sizes in px of the world. */
import type { Pt } from '../../diagram/path.ts';
import { cut } from '../perspective/clip.ts';
import { box, disk, facing, join, lying, moved, on, prism, shadowMarks, swung, type Body, type Light, type Material, type Paint } from '../perspective/body.ts';
import type { V3 } from '../perspective/camera.ts';
import { disc, line, rect, roundedRect, times, type Mark } from '../perspective/marks.ts';
import { bend, dome, leaned } from '../perspective/round.ts';
import { mix } from '../perspective/solid.ts';

type Piece = Omit<Body, 'id'>;

const INK = '#0A0A0A';
const WHITE = '#FFFFFF';

const tint = (color: string): Material => ({ front: color, up: mix(color, WHITE, 0.4), left: mix(color, WHITE, 0.16), right: mix(color, INK, 0.3), down: mix(color, INK, 0.34) });
const TOP: Material = { front: '#C9C9CF', up: WHITE, left: '#E4E4E8', right: '#B4B4BB', down: '#8C8C92' };
const METAL: Material = { front: '#8C8C92', up: '#D6D6DA', left: '#A3A3A8', right: '#5C5C62', down: '#4A4A50' };
const LIGHT_METAL: Material = { front: '#D6D6DA', up: '#EDEDF0', left: '#E4E4E8', right: '#9A9AA0', down: '#7E7E84' };
const CLOCK_RIM: Material = { front: '#EDEDF0', up: WHITE, left: '#D6D6DA', right: '#A3A3A8', down: '#7E7E84' };
const PAPER: Material = { front: '#1C1C1E', up: '#55555B', left: '#3A3A3F', right: INK, down: INK };

// The counter --------------------------------------------------------------------------------------------------------

/** The top seen from above is an oval; right of `split` the counter is taller. All of it is one round piece of furniture. */
export const COUNTER = { x: 0, y: 312, a: 760, b: 176, split: 232, corner: 74, low: -470, high: -318, slab: 26, over: 20, floor: -900 } as const;

const oval = (inset: number): Pt[] => Array.from({ length: 96 }, (_, i) => {
  const angle = (i * 2 * Math.PI) / 96;
  return { x: COUNTER.x + Math.cos(angle) * (COUNTER.a - inset), y: COUNTER.y + Math.sin(angle) * (COUNTER.b - inset) };
});
/** y of the edge to the viewer. */
const frontAt = (x: number, inset: number) => COUNTER.y + (COUNTER.b - inset) * Math.sqrt(1 - ((x - COUNTER.x) / (COUNTER.a - inset)) ** 2);

/** The taller part from above, with a round corner to the viewer. */
function tallShape(inset: number): Pt[] {
  const edge = COUNTER.split + inset;
  const { corner } = COUNTER;
  const right = cut(oval(inset), (p) => p.x - edge);
  const front = right.filter((p) => p.y >= COUNTER.y && p.x > edge + corner).sort((p, q) => q.x - p.x);
  const back = right.filter((p) => p.y < COUNTER.y).sort((p, q) => p.x - q.x);
  return [...front, ...bend({ x: edge + corner, y: frontAt(edge + corner, inset) }, { x: edge, y: frontAt(edge, inset) }, { x: edge, y: frontAt(edge, inset) - corner }), ...back];
}

/** Lines down the front, as boards: they show the curve. */
function boards(from: number, to: number, color: string, tall: boolean): Paint[] {
  const half = 2.6;
  const { over } = COUNTER;
  return times(23, (i) => (180 * (i + 0.5)) / 23).flatMap((degrees): Paint[] => {
    const angle = (degrees * Math.PI) / 180;
    const x = COUNTER.x + Math.cos(angle) * (COUNTER.a - over);
    const y = COUNTER.y + Math.sin(angle) * (COUNTER.b - over) + 0.5;
    if (tall && x < COUNTER.split + over + COUNTER.corner) return [];
    return [{ kind: 'face', points: [[x - half, y, from], [x + half, y, from], [x + half, y, to], [x - half, y, to]], normal: [(x - COUNTER.x) / COUNTER.a, 1, 0], fill: color }];
  });
}

/** Counter with a white top, lower where the person of the wheelchair is. `things` stand on the lower top. */
export function counter(color: string, things: readonly Body[], light: Light): Body {
  const { low, high, slab, over, floor } = COUNTER;
  const wood: Material = { front: color, up: color, left: mix(color, INK, 0.12), right: mix(color, INK, 0.22), down: INK };
  const dark = mix(color, INK, 0.28);
  const seam = mix(color, INK, 0.2);
  const line = 26;
  // From the floor, or from the lower top, up to the slab, with the shadow of the slab as a dark line.
  const column = (shape: Pt[], from: number, z: number, tall: boolean): Piece => join('',
    prism(lying([0, 0, from]), shape, z - slab - from, wood),
    { hulls: [], paint: boards(from, z - slab - line, seam, tall) },
    prism(lying([0, 0, z - slab - line]), shape, line, { ...wood, front: dark, up: dark, left: mix(dark, INK, 0.12) }),
  );
  const lid = (shape: Pt[], z: number, marks: Mark[] = []): Piece => join('', prism(lying([0, 0, z - slab]), shape, slab, TOP), { hulls: [], paint: [{ kind: 'marks', plane: lying([0, 0, z]), marks }] });
  const taller = join('', column(tallShape(over), low, high, true), lid(tallShape(0), high));
  return join('balcão', column(oval(over), floor, low, false), lid(oval(0), low, shadowMarks(lying([0, 0, low]), oval(0), [taller, ...things], light, '#D6D6DA')), taller);
}

// The bell -----------------------------------------------------------------------------------------------------------

export const BELL = { r: 88, h: 104, base: 108, plate: 14, stem: 20, knob: 30 } as const;
export const BELL_HEIGHT = BELL.plate * 2 + BELL.h + BELL.stem + 12;

/** `press` px down of the button, and `ring` from 0 to 1: the lines of the sound beside it. */
export function bell([x, y, z]: V3, color: string, press: number, ring: number | null): Body {
  const at = (up: number) => lying([x, y, z + up]);
  const zero = { x: 0, y: 0 };
  const top = BELL.plate * 2 + BELL.h - 3;
  const sound = ring === null ? [] : [-1, 1].flatMap((side) => [0, 1].map((i): Mark => {
    const r = 128 + i * 34 + ring * 20;
    const [from, to] = [24, 54 - i * 3].map((a) => (a * Math.PI) / 180);
    return line(times(9, (k) => from + ((to - from) * k) / 8).map((a) => [side * Math.cos(a) * r, -Math.sin(a) * r] as const), WHITE, 9 * (1 - ring) + 3);
  }));
  return join(
    'campainha',
    { hulls: [], paint: [{ kind: 'marks', plane: facing([x, y, z + BELL.plate * 2]), marks: sound }] },
    disk(at(0), zero, BELL.base, BELL.plate, METAL),
    disk(at(BELL.plate), zero, BELL.base - 6, BELL.plate, LIGHT_METAL),
    dome([x, y, z + BELL.plate * 2], BELL.r, BELL.h, { body: color, shade: mix(color, INK, 0.28), shine: WHITE }),
    disk(at(top), zero, 9, BELL.stem - press, METAL),
    disk(at(top + BELL.stem - press), zero, BELL.knob, 12, LIGHT_METAL),
  );
}

// The balloon --------------------------------------------------------------------------------------------------------

export const BALLOON = { h: 136, r: 52, tail: 44, depth: 48, lean: 30, pad: 46 } as const;

/** Round balloon with its tail under a corner: to the left, or to the right when `right`. */
function balloonShape(w: number, right: boolean): { outline: Pt[]; convex: Pt[][] } {
  const { h, r, tail } = BALLOON;
  const body = roundedRect({ x: 0, y: 0, w, h, r });
  const [root, tip, side] = [{ x: 104, y: h }, { x: 2, y: h + tail }, { x: 0, y: h - r }];
  const low = [...bend(root, { x: 44, y: h + 2 }, tip), ...bend(tip, { x: 34, y: h + 4 }, side)];
  // The corners come in the order top left, top right, bottom right, bottom left: the tail is in the place of the last.
  const steps = body.length / 4;
  const outline = [...body.slice(0, steps * 3), ...low];
  const flip = (points: readonly Pt[]) => (right ? points.map(({ x, y }) => ({ x: w - x, y })) : [...points]);
  return { outline: flip(outline), convex: [flip(body), flip([{ x: 24, y: h - 14 }, root, tip])] };
}

export interface Talk {
  id: string;
  /** Middle of the balloon. */
  at: V3;
  w: number;
  scale: number;
  right: boolean;
  color: string;
  ink: string;
  /** One line, or the three dots of who is writing; the dots count frames. */
  text?: { text: string; size: number; width: number; prop: string };
  frame: number;
}

export function balloon({ id, at, w, scale, right, color, ink, text, frame }: Talk): Body {
  const { h, depth, lean } = BALLOON;
  const middle = leaned(facing(at), lean);
  const sized = (v: V3): V3 => [v[0] * scale, v[1] * scale, v[2] * scale];
  const plane = moved({ o: at, u: sized(middle.u), v: sized(middle.v), n: sized(middle.n) }, { x: -w / 2, y: -h / 2 }, -depth / 2);
  const { outline, convex } = balloonShape(w, right);
  const dots = times(3, (i): Mark => {
    const up = Math.max(0, Math.sin(((frame - i * 5) * Math.PI) / 12));
    return disc(w / 2 + (i - 1) * 44, h / 2 - up * 9, 13, mix(color, ink, 0.45 + up * 0.55));
  });
  const words: Mark[] = text ? [{ kind: 'text', text: text.text, x: w / 2 - text.width / 2, y: h / 2 + text.size * 0.33, size: text.size, color: ink, prop: text.prop }] : dots;
  return join(id, prism(plane, outline, depth, tint(color), { convex }), {
    hulls: [],
    paint: [{ kind: 'marks', plane: moved(plane, { x: 0, y: 0 }, depth), marks: [rect(w * 0.24, 12, w * 0.52, 5, mix(color, WHITE, 0.5), 2.5), ...words] }],
  });
}

// On the wall --------------------------------------------------------------------------------------------------------

export const SIGN = { w: 300, h: 136, r: 30, d: 22, string: 58, out: 5 } as const;

/** A sign hanging from a nail. `turn` from 0 to 180 degrees shows its other side; `sway` turns it on the nail. */
export function sign(nail: Pt, turn: number, sway: number, color: string, faces: readonly [{ text: string; size: number; width: number; prop: string }, { text: string; size: number; width: number; prop: string }]): Body {
  const { w, h, r, d, string, out } = SIGN;
  const angle = (turn * Math.PI) / 180;
  // While it turns it comes away from the wall, by as much as its side would enter it.
  const y = out + d / 2 + Math.sin(angle) * (w / 2);
  const hung = moved(facing([nail.x, y, -nail.y]), { x: 0, y: 0 }, 0, sway);
  const back = turn > 90;
  const middle = swung(moved(hung, { x: 0, y: string }), back ? turn - 180 : turn);
  const plane = moved(middle, { x: -w / 2, y: 0 }, -d / 2);
  const { text, size, width, prop } = faces[back ? 1 : 0];
  const hold = 92;
  const thread = [-1, 1].map((side): Paint => {
    const from: V3 = [nail.x, out, -nail.y];
    const to = on(middle, { x: side * hold, y: 6 });
    return { kind: 'face', points: [[from[0] - 2.5, from[1], from[2]], [from[0] + 2.5, from[1], from[2]], [to[0] + 2.5, to[1], to[2]], [to[0] - 2.5, to[1], to[2]]], normal: [0, 1, 0], fill: '#D6D6DA' };
  });
  const lip = 16;
  const plate = box(plane, { x: 0, y: 0, w, h, r }, d, { ...tint(color), front: mix(color, INK, 0.3) }, {
    main: [
      rect(0, 0, w, h - lip, color, r),
      rect(13, 13, w - 26, h - lip - 26, WHITE, r - 11),
      rect(18, 18, w - 36, h - lip - 36, color, r - 15),
      { kind: 'text', text, x: w / 2 - width / 2, y: (h - lip) / 2 + size * 0.33, size, color: WHITE, prop },
    ],
  });
  return join('placa', { hulls: [], paint: thread }, disk(facing([nail.x, 0, -nail.y]), { x: 0, y: 0 }, 13, out + 6, METAL), plate);
}

export const CLOCK = { r: 112, d: 28 } as const;

/** Wall clock; `minutes` from 12 o'clock on. */
export function clock(at: Pt, minutes: number, accent: string): Body {
  const face = facing([at.x, 0, -at.y]);
  const front = moved(face, { x: 0, y: 0 }, CLOCK.d);
  const hand = (turns: number, length: number, width: number): Mark => {
    const angle = turns * 2 * Math.PI;
    const [s, c] = [Math.sin(angle), -Math.cos(angle)];
    return line([[-s * 16, -c * 16], [s * length, c * length]], INK, width);
  };
  return join('relógio', disk(face, { x: 0, y: 0 }, CLOCK.r, CLOCK.d, CLOCK_RIM), {
    hulls: [],
    paint: [{
      kind: 'marks',
      plane: front,
      marks: [
        disc(0, 0, CLOCK.r - 13, '#D6D6DA'),
        disc(0, 0, CLOCK.r - 18, WHITE),
        ...times(12, (i) => {
          const angle = (i * Math.PI) / 6;
          const [s, c] = [Math.sin(angle), -Math.cos(angle)];
          const from = i % 3 === 0 ? 68 : 76;
          return line([[s * from, c * from], [s * 84, c * 84]], '#6E6E74', i % 3 === 0 ? 7 : 5);
        }),
        hand(minutes / 720, 48, 11),
        hand(minutes / 60, 74, 8),
        disc(0, 0, 12, accent),
      ],
    }],
  });
}

// The ticket ---------------------------------------------------------------------------------------------------------

export const TICKET = { w: 176, h: 118, d: 14, lean: 14 } as const;

/** Four points with sides that bend in, as the star of the brand. */
const star = (x: number, y: number, r: number): Pt[] => times(4, (i) => i * 90).flatMap((degrees) => {
  const point = (a: number, out: number) => ({ x: x + Math.sin((a * Math.PI) / 180) * out, y: y - Math.cos((a * Math.PI) / 180) * out });
  return bend(point(degrees, r), point(degrees + 45, r * 0.16), point(degrees + 90, r)).slice(0, -1);
});

/** Ticket that comes up out of a slot of the counter; (x, y) is the middle of the slot and `out` how much of it is seen, 0 to 1. */
export function ticket([x, y, z]: V3, out: number, scale: number, accent: string): Body {
  const { w, h, d, lean } = TICKET;
  const plane = moved(leaned(facing([x, y, z]), lean), { x: (-w * scale) / 2, y: 0 }, 0);
  const up = h * out;
  const real = (points: readonly Pt[]): Pt[] => cut(points.map((p) => ({ x: p.x * scale, y: (p.y - up) * scale })), (p) => -p.y);
  const area = (points: readonly Pt[], fill: string): Mark[] => {
    const seen = real(points);
    return seen.length > 2 ? [{ kind: 'area', points: seen, fill }] : [];
  };
  const shape = real(roundedRect({ x: 0, y: 0, w, h, r: 16 }));
  return join('senha', prism(plane, shape, d, PAPER), {
    hulls: [],
    paint: [{
      kind: 'marks',
      plane: moved(plane, { x: 0, y: 0 }, d),
      marks: [
        ...area(star(62, h / 2, 38), accent),
        ...times(6, (i) => area(roundedRect({ x: w - 58, y: 14 + i * 16, w: 5, h: 9 }), '#A3A3A8')).flat(),
        ...area(roundedRect({ x: w - 40, y: h / 2 - 15, w: 24, h: 8, r: 4 }), WHITE),
        ...area(roundedRect({ x: w - 40, y: h / 2 + 5, w: 24, h: 8, r: 4 }), WHITE),
      ],
    }],
  });
}

