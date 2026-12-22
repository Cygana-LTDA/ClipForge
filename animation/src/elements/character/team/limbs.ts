/** Legs, feet, arms, hands and the tools of the main characters. */
import { box, clamp, fill, lerp, line, oval, within, type Ctx } from '../client/cast/canvas.ts';
import { area, inks, inside, moved, round, stroke, tube, type Ink, type Light, type XY } from './ink.ts';
import type { ArmPose, HandName, Leg, LegsLook, MemberLook, SkinMark, Tones, ToolName } from './look.ts';
import { hull, lens, RAD, type Bone, type Dot, type V3 } from './space.ts';

const { sin, cos, atan2, min, max, PI } = Math;
const at = (p: V3): Dot & { depth: number } => {
  const [x, y, k, depth] = lens(p);
  return { x, y, k, depth, seen: true };
};
const between = (a: XY, b: XY, t: number): XY => ({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t) });

function foot({ shoe, colors: [upper, sole] }: LegsLook, { toe, heel = 0, up = 0, toes = 0, foot: [px, , pz] }: Leg, light: Light, bone: Bone): Ink {
  const a = toe * RAD;
  const size = shoe === 'boot' ? 1.14 : shoe === 'dress' ? 0.92 : 1;
  const length = shoe === 'dress' ? 33 : 28;
  const h = shoe === 'boot' ? 9 : 6;
  const point = (ahead: number, aside: number, y: number) => at(bone([px + sin(a) * ahead + cos(a) * aside, y - up - heel * clamp((22 - ahead) / 36) - toes * clamp((ahead + 14) / 44), pz + cos(a) * ahead - sin(a) * aside]));
  const ring = (wide: number, y: number, long = 1) => Array.from({ length: 26 }, (_, i) => {
    const t = (i / 26) * 2 * PI;
    const c = cos(t);
    return point((c > 0 ? 8 + c * length * long : -2 + c * 13) * size, sin(t) * (c > 0 ? 13 : 11.5) * wide * size, y);
  });
  const ankle = Array.from({ length: 16 }, (_, i) => point(-2 + cos((i / 16) * 2 * PI) * 13 * size, sin((i / 16) * 2 * PI) * 11.5 * size, -h - (shoe === 'dress' ? 14 : 24)));
  const body = hull([...ring(1, -h), ...ring(0.9, -h - 9, 0.9), ...ankle]);
  const width = max(...body.map(({ x }) => x)) - min(...body.map(({ x }) => x));
  const laces = shoe === 'dress' ? [] : [10, 17, 24].map((k) => stroke([point(k * size, -5, -h - 17 + k * 0.42), point(k * size, 5, -h - 17 + k * 0.42)], shoe === 'sneaker' ? '#8E9096' : '#C9C9CE', 2.2));
  return inks([
    area(hull([...ring(1.06, 0), ...ring(1.06, -h)]), sole),
    area(body, upper),
    inside(body, inks([area(hull(ring(0.72, -h - 10, 0.84).map((p) => moved(p, 4 * light, -2))), '#FFFFFF', upper === '#F2F2F2' ? 0.9 : 0.13), area(body.map((p) => moved(p, -width * 0.74 * light, 0)), '#000000', 0.22)])),
    ...laces,
  ]);
}

/** `heading`, radians: where the hips of someone who moves look. */
export function leg(look: LegsLook, one: Leg, light: Light, bone: Bone, heading?: number): Ink {
  const [px, py, pz] = one.foot;
  const [hip, knee, ankle] = ([one.hip, one.knee, [px, py - 12 - (one.heel ?? 0) - (one.up ?? 0), pz]] as V3[]).map((p) => at(bone(p)));
  const { width, color, hem } = look;
  const r = (p: Dot, i: number) => (width[i] * p.k) / 1.05;
  const [rh, rk, ra] = [r(hip, 0), r(knee, 1), r(ankle, 2)];
  const low = (t: number) => lerp(rk, ra, t);
  const hemAt = between(knee, ankle, 0.84);
  const pocket = (() => {
    if (!look.pockets) return [];
    const across = atan2(knee.y - hip.y, knee.x - hip.x) + PI / 2;
    const on = (t: number, x: number): XY => moved(between(hip, knee, t), cos(across) * lerp(rh, rk, t) * x, sin(across) * lerp(rh, rk, t) * x);
    const side = one.hip[0] < 0 ? -1 : 1;
    // The pocket is on the outer side of the leg: in profile it is in the middle of the near one, and the far one hides it.
    if (heading !== undefined && -side * sin(heading) < -0.5) return [];
    const middle = -0.53 * side * cos(heading ?? 0);
    const [a, b] = heading === undefined ? (side < 0 ? [0.96, 0.1] : [-0.96, -0.1]) : [middle + 0.43, middle - 0.43];
    const piece = (from: number, to: number, fillWith: string) => area([on(from, a), on(from, b), on(to, b), on(to, a)], fillWith);
    return [piece(0.52, 1, '#26262B'), piece(0.5, 0.63, '#44444C')];
  })();
  return inks([
    foot(look, one, light, bone),
    round(knee, rk, color),
    tube(light, knee, ankle, rk, ra, color),
    tube(light, hip, knee, rh, rk, color),
    stroke([{ x: knee.x - rk * 0.7, y: knee.y + 2 }, { x: knee.x, y: knee.y + 7 }, { x: knee.x + rk * 0.6, y: knee.y + 3 }], '#000000', 2.4, 0.3),
    ...(hem ? [hem.out ? tube(light, hemAt, ankle, low(0.84) + 1.6, ra + 1.6, hem.color) : tube(light, hemAt, ankle, low(0.8) * 0.92, ra * 0.92, hem.color)] : []),
    ...pocket,
  ]);
}

/** Hands: fingers together and the thumb apart, pointing to the right. */
const HANDS: Record<HandName, (c: Ctx, tones: Tones) => void> = {
  closed: (c, { base, shade }) => { fill(c, 'M-10 -10L8 -12Q16 -12 16 -4L15 8Q14 12 8 12L-9 10Z', base); fill(c, 'M-4 -11Q4 -17 10 -12L12 -4Q4 -3 -2 -6Z', base); line(c, 'M15 -2H6M15 3H6M14 8H7', shade, 1.8); },
  open: (c, { base }) => { fill(c, 'M-11 -8L4 -11L10 7L-10 9Z', base); line(c, 'M4 -7L21 -16M7 -3L27 -7M8 2L26 3M6 6L21 11', base, 6.6); line(c, 'M-2 -8Q0 -17 6 -23', base, 7); },
  loose: (c, { base, shade }) => { fill(c, 'M-11 -8L8 -9Q20 -8 27 -3Q30 1 25 4L10 10L-10 9Z', base); line(c, 'M-2 -6Q6 -14 13 -14', base, 6.4); line(c, 'M25 0L12 0M23 4L12 4', shade, 1.5); },
  flat: (c, { base, shade }) => { fill(c, 'M-10 -9L8 -11L21 -7Q27 -3 25 4L20 9L-10 9Z', base); line(c, 'M24 -1L11 -2M23 4L11 3', shade, 1.6); line(c, 'M2 -9Q8 -16 15 -14', base, 6.2); },
  thumb: (c, { base, shade }) => { fill(c, 'M-10 -9L8 -10Q15 -9 15 -3L14 9Q13 12 8 12L-9 9Z', base); line(c, 'M2 -8Q3 -18 6 -23', base, 8.4); line(c, 'M14 -2H5M14 3H5M13 8H6', shade, 1.8); },
  // The index leaves from the edge of the hand and the thumb lies over the closed fingers: with the thumb out, the finger would seem the middle one.
  point: (c, { base, shade }) => { fill(c, 'M-10 -10L9 -11L15 -4L16 9Q15 14 9 14L-9 10Z', base); line(c, 'M4 -7.6L33 -9.5', base, 7.2); line(c, 'M16 -2.6H7M17 3.4H8M16 9H8', shade, 1.8); line(c, 'M-5 3L6 -1', shade, 8.4); line(c, 'M-6 2L6 -2.4', base, 6.8); },
};

const RED = '#BE1622';
/** Thickness of a flat tool, on the side away from the light. */
const thick = (c: Ctx, light: Light, x: number, y: number, w: number, h: number, dx: number, dy: number, color: string) => {
  const corners = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]].map(([a, b]): XY => ({ x: a, y: b }));
  area(hull([...corners, ...corners.map((p) => moved(p, dx * light, dy))]), color)(c);
};
interface Tool {
  /** From the hand to its middle, and its turn, when it does not follow the hand. */
  at?: readonly [number, number, number];
  /** A part of it hangs from the hand. */
  hangs?: boolean;
  draw: (c: Ctx, light: Light) => void;
}
const TOOLS: Record<ToolName, Tool> = {
  driver: { draw: (c, light) => { thick(c, light, -19, -6, 36, 12, -2, 5, '#8E1019'); fill(c, box(-20, -7, 38, 14, 5), RED); fill(c, box(-16, -4.5, 30, 3.4, 1.5), '#FFFFFF66'); fill(c, box(18, -3.4, 40, 7), '#C3C6CB'); fill(c, box(18, 0.6, 40, 3), '#808389'); fill(c, 'M56 -5H67V5H56Z', '#6E7076'); } },
  drive: { at: [24, -26, -5], draw: (c, light) => { thick(c, light, -34, -26, 68, 52, -8, 7, '#A9A9AF'); fill(c, box(-34, -26, 68, 52, 6), '#F2F2F2'); fill(c, box(-34, 18, 68, 8, 4), '#DDDDDD'); fill(c, box(-6, -18, 32, 30, 3), '#1F1F23'); fill(c, oval(18, -9, 4), RED); for (const i of [0, 1, 2]) fill(c, box(-28 + i * 6.4, -18, 3.2, 30, 1.5), '#B4B4B8'); } },
  folder: { at: [16, -18, -5], draw: (c, light) => { thick(c, light, -46, -34, 92, 70, -7, 6, '#6E0B13'); fill(c, 'M-46 -34H-10L-4 -42H26L32 -34H46V36H-46Z', '#8E1019'); fill(c, box(-41, -29, 82, 56, 2), '#FFFFFF'); fill(c, 'M-46 -20H46V36H-46Z', RED); fill(c, box(-46, -20, 92, 5, 2), '#E04550'); fill(c, box(-32, -4, 44, 7, 3), '#FFFFFF'); fill(c, box(-32, 9, 28, 6, 2), '#EB7B88'); } },
  plug: { hangs: true, draw: (c, light) => { const lead = 'M-8 0C-44 2 -60 34 -52 104'; line(c, lead, '#FFFFFF', 15); line(c, lead, RED, 9); line(c, 'M-8 -2.5C-46 0 -62 32 -54.5 104', '#E8606A', 2); thick(c, light, -12, -10, 52, 21, -3, 6, '#7A7A80'); fill(c, box(-12, -10, 22, 20, 3), RED); fill(c, box(8, -12, 32, 24, 3), '#F0F0F0'); fill(c, box(18, -12, 16, 6), '#B4B4B8'); for (const i of [0, 1, 2, 3]) fill(c, box(34, -8.6 + i * 4.8, 7, 2.6), '#D8B25A'); } },
  fan: { at: [22, -26, -6], draw: (c, light) => { thick(c, light, -32, -32, 64, 64, -8, 7, '#0C0C0E'); fill(c, box(-32, -32, 64, 64, 7), '#35353B'); fill(c, oval(0, 0, 27), '#111114'); for (let i = 0; i < 7; i++) within(c, 0, 0, i * 51.4 * RAD, () => fill(c, 'M3 -7C12 -10 20 -16 23 -8C20 2 10 5 4 4Z', '#8E9096')); fill(c, oval(0, 0, 8.5), '#DDDDDD'); fill(c, oval(0, 0, 3.4), RED); for (const [x, y] of [[-26, -26], [26, -26], [-26, 26], [26, 26]]) fill(c, oval(x, y, 3), '#77777F'); } },
  flask: { at: [4, -30, 0], draw: (c, light) => {
    const glass = 'M-8 -34H8V-10L27 24Q30 32 21 32H-21Q-30 32 -27 24L-8 -10Z';
    fill(c, glass, '#E9EEF0D9'); fill(c, 'M-15.5 4H15.5L27 24Q30 32 21 32H-21Q-30 32 -27 24Z', RED); fill(c, 'M-15.5 4H15.5L18 8.5H-18Z', '#E04550');
    for (const [x, y, r] of [[-8, 18, 3], [4, 24, 2.2], [9, 14, 2.6]]) fill(c, oval(x, y, r), '#F08A93');
    line(c, glass, '#AEB6BB', 2.4); fill(c, box(-11, -38, 22, 6, 2.5), '#C9D0D4'); line(c, `M${10 * light} -4L${19 * light} 13`, '#FFFFFF', 3);
  } },
  bell: { at: [20, -26, 0], draw: (c, light) => {
    fill(c, box(-36, 8, 72, 10, 4), '#3A3A41'); fill(c, box(-36, 8, 72, 4, 2), '#777781');
    const dome = 'M-30 8C-30 -16 -16 -28 0 -28C16 -28 30 -16 30 8Z'; fill(c, dome, '#DA4A61');
    // The dome less itself moved to the light, and to the other side.
    const crescent = (dx: number, dy: number, color: string) => { const p = new Path2D('M-400 -700H400V200H-400Z'); p.addPath(new Path2D(dome), new DOMMatrix([1, 0, 0, 1, dx, dy])); c.save(); c.clip(new Path2D(dome)); c.fillStyle = color; c.fill(p, 'evenodd'); c.restore(); };
    crescent(7 * light, -3.5, '#0000004D'); crescent(-3.15 * light, 2.8, '#FFFFFF59');
    fill(c, box(-4, -38, 8, 11, 3), '#DDDDDD'); fill(c, oval(0, -39, 9, 4), '#FFFFFF');
  } },
};

/** A mark of the skin follows the limb, whatever its length on the drawing, and never leaves its outline. */
const marked = (a: XY, b: XY, ra: number, rb: number, shapes: SkinMark['shapes']): Ink => {
  const [dx, dy] = [b.x - a.x, b.y - a.y];
  const size = Math.hypot(dx, dy) || 1;
  const [nx, ny] = [-dy / size, dx / size];
  const ring = (p: XY, r: number) => Array.from({ length: 24 }, (_, i) => moved(p, cos((i / 24) * 2 * PI) * r, sin((i / 24) * 2 * PI) * r));
  const r = max(ra, rb);
  return inside(hull([...ring(a, ra), ...ring(b, rb)]), (c) => {
    c.save();
    c.transform(dx, dy, nx * r, ny * r, a.x, a.y);
    for (const [path, color] of shapes) fill(c, path, color);
    c.restore();
  });
};

const placed = ({ x, y }: XY, degrees: number, size: number, draw: (c: Ctx) => void): Ink => (c) => within(c, x, y, degrees * RAD, () => draw(c), size);

export interface Arm {
  ink: Ink;
  /** Depth of the hand and of the shoulder. */
  hand: number;
  shoulder: number;
}
/** An arm from the shoulder to a hand, both in the space of the trunk. */
export function arm(look: MemberLook, side: 1 | -1, { elbow, hand, shape, angle = 0, tool, toolSize = 1 }: ArmPose, light: Light, trunk: Bone): Arm {
  const { tones, sleeve, shoulders: [sx, sy] } = look;
  const [S, E, H] = ([[side * sx, sy, 0], elbow, hand] as V3[]).map((p) => at(trunk(p)));
  const [w0, w1, w2] = [(sleeve.width[0] * S.k) / 1.06, (sleeve.width[1] * E.k) / 1.06, (sleeve.width[2] * H.k) / 1.02];
  const cloth = side * light < 0 ? (sleeve.dark ?? sleeve.color) : sleeve.color;
  const { covers, cuff } = sleeve;
  const list: Ink[] = [];
  if (covers < 1) list.push(round(S, w0 * 0.84, tones.base), tube(light, S, E, w0 * 0.84, w1 * 0.88, tones.base), round(E, w1 * 0.88, tones.base), tube(light, E, H, w1 * 0.88, w2, look.gloves?.base ?? tones.base));
  // Before the cloth, that covers what is under it.
  for (const { side: on, part, shapes } of look.marks ?? []) if (on === side) list.push(part === 'upper' ? marked(S, E, w0 * 0.84, w1 * 0.88, shapes) : marked(E, H, w1 * 0.88, w2, shapes));
  if (covers > 0) {
    const end = between(E, H, min(covers, 0.93));
    const re = w1 + (w2 + 3 - w1) * covers;
    const crease = [0, 0.25, 0.5, 0.75, 1].map((t): XY => ({ x: E.x - 6 + 10 * t * (1 - t) + 11 * t * t, y: E.y - 3 + 10 * t * (1 - t) + 2 * t * t }));
    list.push(round(S, w0, cloth), tube(light, S, E, w0, w1, cloth, true), round(E, w1, cloth), tube(light, E, end, w1, re, cloth), stroke(crease, '#0000004D', 2), tube(light, between(E, H, min(covers, 0.93) - 0.15), end, re + 1, re + 1, cuff));
  } else {
    const end = between(S, E, 1 + covers);
    list.push(round(S, w0 * 1.08, cloth), tube(light, S, end, w0 * 1.08, w1 * 1.34, cloth, true), tube(light, between(S, E, 0.88 + covers), end, w1 * 1.4, w1 * 1.38, cuff));
  }
  if (side > 0 && look.onArm) list.push(placed(moved(between(S, E, 0.5), 2, 10), atan2(E.y - S.y, E.x - S.x) / RAD - 90, 1, inks(look.onArm)));
  if (shape !== 'hidden') {
    const size = H.k * 1.08;
    // The hand points to the other side: its thumb stays up, and what it holds hangs down.
    const back = Math.abs(angle) > 95;
    if (side > 0 && look.onWrist) list.push(placed(H, atan2(H.y - E.y, H.x - E.x) / RAD, size, inks(look.onWrist)));
    if (tool) {
      const { at: held, draw, hangs } = TOOLS[tool];
      const [dx, dy, turn] = held ? [held[0] * (back ? -1 : 1), held[1], held[2] * (back ? -1 : 1)] : [0, 0, angle];
      list.push(placed(moved(H, dx * size, dy * size), turn, size * toolSize, (c) => {
        if (hangs && back) c.scale(1, -1);
        draw(c, light);
      }));
    }
    list.push(placed(H, angle, size, (c) => {
      if (back) c.scale(1, -1);
      HANDS[shape](c, look.gloves ? { ...tones, ...look.gloves } : tones);
      look.onHand?.forEach((ink) => ink(c));
    }));
  }
  return { ink: inks(list), hand: H.depth, shoulder: S.depth };
}
