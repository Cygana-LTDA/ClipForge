/** Head of a main character on its volumes: ear, cap, face, jaw, eyes, nose and lenses. */
import { clamp, lerp } from '../client/cast/canvas.ts';
import { area, blend, drawn, inks, inside, laid, lit, moved, outline, round, shades, stroke, type Ink, type Light, type XY } from './ink.ts';
import type { Face, HeadLook, HeadParts, Tones } from './look.ts';
import { behindOf, ellipse, hull, points, RAD, volume, type Bone, type Dot, type Rings, type Volume } from './space.ts';

const { sin, cos, abs, min, max, PI } = Math;
const INK = '#1A1210';
const INNER = '#2A0E10';

export interface Expression {
  face: Face;
  /** Opening of the mouth, 0 to 1. */
  mouth: number;
  /** Eyelids down. */
  shut: boolean;
  /** Where the eyes look, sideways, units. */
  gaze: number;
}

function mouth(v: Volume, { y, smile: w }: HeadLook['mouth'], { face, mouth: open }: Expression, { lip }: Tones): Ink {
  const x = 1;
  const out = 2.8;
  // Between two words the mouth is the one at rest.
  if (face === 'neutral' || (face === 'talking' && open < 0.12)) return drawn(v, `M${x - 11} ${y}Q${x} ${y + 3} ${x + 12} ${y - 1.5}`, lip, 4.6, out);
  if (face === 'focused') return drawn(v, `M${x - 9} ${y + 1}Q${x + 1} ${y - 2} ${x + 11} ${y + 1}`, lip, 4.4, out);
  if (face === 'doubt') return drawn(v, `M${x - 9} ${y + 3}Q${x + 2} ${y - 3} ${x + 13} ${y - 5}`, lip, 4.6, out);
  if (face === 'discovery') return inks([laid(v, ellipse(x + 1, y + 3, 9, 11), INNER, out), laid(v, `M${x - 6} ${y - 5}Q${x + 1} ${y - 9} ${x + 8} ${y - 5}L${x + 7} ${y - 2}H${x - 5}Z`, '#FFFFFF', out)]);
  if (face === 'talking') {
    const low = (y - 1 + 12 * open).toFixed(2);
    const teeth = (y - 3 + 4 * open).toFixed(2);
    return inks([
      laid(v, `M${x - 12} ${y - 3}Q${x + 1} ${y - 6} ${x + 13} ${y - 4}Q${x + 9} ${low} ${x + 1} ${low}Q${x - 8} ${low} ${x - 12} ${y - 3}Z`, INNER, out),
      laid(v, `M${x - 8} ${y - 3}Q${x + 1} ${y - 5} ${x + 10} ${y - 3.6}L${x + 8} ${teeth}H${x - 6}Z`, '#FFFFFF', out),
    ]);
  }
  return inks([
    laid(v, `M${x - w - 1.6} ${y - 7.6}Q${x} ${y - 2} ${x + w + 1.6} ${y - 8.6}Q${x + w * 0.76} ${y + 14.6} ${x} ${y + 14.6}Q${x - w * 0.76} ${y + 14.6} ${x - w - 1.6} ${y - 7.6}Z`, lip, out),
    laid(v, `M${x - w + 1} ${y - 4.6}Q${x} ${y} ${x + w - 1} ${y - 5.6}Q${x + w * 0.66} ${y + 11.6} ${x} ${y + 11.6}Q${x - w * 0.66} ${y + 11.6} ${x - w + 1} ${y - 4.6}Z`, '#FFFFFF', out),
  ]);
}

/** Turn and height of the left brow and of the right one, in each expression. `knit` is how much they close. */
const brows = (face: Face, knit: number): readonly number[] =>
  ({ neutral: [0, 0, 0, 0], smile: [-3, -3, 3, -3], doubt: [6, 1, -9, -8], discovery: [-6, -8, 6, -8], focused: [knit, 4, -knit, 4], talking: [-3, -3, 3, -3] })[face];

function eyes(v: Volume, look: HeadLook, { face, shut, gaze }: Expression, light: Light, { iris, shade }: Tones): Ink {
  const y = look.eyes?.y ?? 0;
  const wide = face === 'discovery';
  const narrow = face === 'focused';
  const { width: w, high, color, knit = 9 } = look.brow;
  const turns = brows(face, knit);
  return inks([-20, 20].flatMap((x, i) => {
    const a = 9.6;
    const h = (wide ? 8.6 : narrow ? 4.6 : 6.2) * (look.eyes?.open ?? 1);
    const to = wide ? 0 : gaze;
    const eye =
      face === 'smile' ? [drawn(v, `M${x - 8} ${y + 2.5}Q${x} ${y - 9} ${x + 8} ${y + 2.5}`, INK, 3.8, 1)]
      : shut ? [drawn(v, `M${x - a} ${y + 0.5}Q${x} ${y + 4.5} ${x + a} ${y + 0.5}`, INK, 3, 1)]
      : [
          laid(v, ellipse(x, y, a, h), '#FFFFFF', 0.6),
          laid(v, ellipse(x + to, y + (narrow ? 0.6 : 0), wide ? 4 : 4.5, min(h, wide ? 4.6 : 5)), iris, 0.8),
          laid(v, ellipse(x + to + 1.5 * light, y - 1.6, 1.4, 1.4, 10), '#FFFFFF', 1),
          ...(wide ? [] : [
            laid(v, `M${x - a - 2} ${y - h - 3}H${x + a + 2}V${y - h + 2.6}Q${x} ${y - h - 1} ${x - a - 2} ${y - h + 2.6}Z`, shade, 0.9),
            drawn(v, `M${x - a} ${y - h + 2.4}Q${x} ${y - h - 1.4} ${x + a} ${y - h + 2.4}`, INK, 2.3, 1),
          ]),
        ];
    const angle = turns[i * 2] * RAD;
    const side = i ? 1 : -1;
    const brow = points(`M-14 ${w * 0.3}Q-2 ${-w} 13 ${-w * 0.2}L13 ${w * 0.55}Q-1 ${-w * 0.1} -13 ${w}Z`)[0]
      .map(([p, r]) => [x + side * p * cos(angle) - r * sin(angle), y - high + turns[i * 2 + 1] + side * p * sin(angle) + r * cos(angle)] as const);
    return [...eye, laid(v, brow, color, 2.4)];
  }));
}

/** Past this turn the face is out of sight, radians. */
export const REAR = 1.83;
/** Where the head ends seen from behind, units below the eyes. */
const NAPE = 34;

type Side = 1 | -1;
/** An ear goes out and back from the side of the head. */
function ear(v: Volume, side: Side, light: Light, { base, shade, deep }: Tones, hoops: boolean): Ink {
  const w = v.ringAt(2).w - 1;
  const on = (d: string, out = 0) => points(d)[0].map(([p, r]) => v.loose(side * (w + p * 0.66 + out), r + 3, -4 - p * 0.78 + out));
  const shell = 'M0 -12Q10 -20 15 -10Q18 0 11 7Q8 16 0 15Z';
  const list = [area(on(shell, -2.4), deep), area(on(shell), side * light < 0 ? blend(base, shade, 0.35) : base), area(on('M4 -7Q10 -11 11 -4Q10 2 5 7Z'), shade)];
  if (hoops) {
    const { k } = v.loose(side * w, 20, -9);
    const ring = ellipse(0, 0, 1, 1).map(([a, b]) => v.loose(side * (w + 6 + a * 4.6), 21 + b * 7.6, -9 - a * 6));
    list.push(area(ring.map((p) => moved(p, -2.4 * light, 1)), '#6C7076'), area(ring, '#26262B'), stroke([...ring, ring[0]], '#D5D8DD', 3.2 * k), round(v.loose(side * (w + 9), 5, -11), 2.4, '#ECECEE'));
  }
  return inks(list);
}

function nose(v: Volume, { y, out }: { y: number; out: number }, light: Light, { base, shade }: Tones): Ink {
  const [left, right, tip, under] = [v.ahead(-3, -7, 1), v.ahead(3, -7, 1), v.ahead(0, y, out), v.ahead(0, y + 5, out - 5)];
  const [wingL, wingR, low] = [v.ahead(-10, y + 4, -1), v.ahead(10, y + 4, -1), v.ahead(0, y + 8, 0)];
  const r = 6 * tip.k;
  const ball = ellipse(tip.x, tip.y, r, r, 18).map(([a, b]): XY => ({ x: a, y: b }));
  const around = (...all: XY[]) => hull(all);
  // The wedge has one side away from the light, and its shadow goes with it.
  const [bridge, wing] = light > 0 ? [left, wingL] : [right, wingR];
  return inks([
    area([bridge, wing, low, tip].map((p) => moved(p, -5 * light, 3)), '#000000', 0.1),
    area(around(left, right, wingL, wingR, low, ...ball, under), base),
    area(around(bridge, wing, low, under, { x: tip.x - r * 0.55 * light, y: tip.y }), blend(base, shade, 0.75)),
    area(around(wingL, low, wingR, under), shade),
    round({ x: tip.x + r * 0.3 * light, y: tip.y - r * 0.3 }, r * 0.32, '#FFFFFF', 0.4),
  ]);
}

const chance = (n: number) => {
  const v = sin(n * 127.1) * 43758.5;
  return v - Math.floor(v);
};

interface Tuft {
  at: Dot;
  /** How much it faces us, its radius, its row and how far it is from the front of the head. */
  front: number;
  r: number;
  row: number;
  away: number;
}
/** Rows of round tufts on the cap, open where the face is. */
function tuftsOf(cap: Volume, size: number): Tuft[] {
  const rows = [[-80, 4, 0], [-68, 9, 0.3], [-50, 11, 0.1], [-28, 12, 0.4], [-8, 12, 0]] as const;
  return rows.flatMap(([y, n, first], row) => Array.from({ length: n }, (_, i) => ((i + first) / n) * 2 * PI - PI).flatMap((a, i): Tuft[] => {
    const away = abs(a);
    if ((y > -36 && away < 1.25) || (y > -12 && away < 1.75)) return [];
    return [{ at: cap.on(cap.ringAt(y), a, -4), front: cos(a) * cos(cap.turn) - sin(a) * sin(cap.turn), r: size + chance(i * 7 + row) * 2.4, row, away }];
  }));
}
function glint({ at, r }: Tuft, color: string, light: Light): Ink {
  const curve = Array.from({ length: 9 }, (_, i): XY => {
    const [t, u] = [i / 8, 1 - i / 8];
    return { x: at.x + (-r * 0.55 + t * u * r + t * t * r * 1.1) * light, y: at.y + 1 - 2 * t * u * r * 0.85 - t * t * r * 0.1 };
  });
  return stroke(curve, color, 3);
}

const DEFAULT_EDGE = 'M-37 -6C-37 -22 -36 -33 -31 -42C-14 -49 16 -49 34 -43C38 -37 41 -28 40 -12L37 -12C37 -25 35 -32 31 -36C14 -41 -12 -41 -28 -35C-32 -28 -34 -18 -34 -6Z';

const turned = (all: readonly XY[]) => all.reduce((sum, p, i) => sum + p.x * all[(i + 1) % all.length].y - all[(i + 1) % all.length].x * p.y, 0);
const closed = <T,>(all: readonly T[]) => [...all, all[0]];

/** The part of the head that goes behind the face, and the rest. */
export function head(look: HeadLook, tones: Tones, expression: Expression, light: Light, bone: Bone, turn: number): { back: Ink; front: Ink } {
  const skull = volume(look.skull, bone, turn);
  const cap = look.cap ? volume(look.cap, bone, turn) : skull;
  const jaw = look.jaw ? volume(look.jaw.rings, bone, turn) : skull;
  const [near, far]: [Side, Side] = turn >= 0 ? [-1, 1] : [1, -1];
  const { lenses, tufts: tuftLook } = look;

  // A dark tone outside the head would be a stray line on the ground: it is cut by the outline of all its parts.
  const within = (ink: Ink): Ink => (c) => {
    const whole = new Path2D();
    for (const part of [cap.lid(cap.top, -40), cap.shell(undefined, 24), skull.shell(), ...(look.jaw ? jaw.laid(look.jaw.shape, 2) : [])]) whole.addPath(outline(turned(part) < 0 ? [...part].reverse() : part));
    c.save();
    c.clip(whole);
    ink(c);
    c.restore();
  };
  const parts: HeadParts = { skull, cap, jaw, light, within };

  /** Seen from behind: the hair, the ears and the nape, without the face. */
  const rear = abs(turn) > REAR;
  /** In profile the far lens is behind the nose, and the hair does not cover the forehead. */
  const profile = abs(turn) > 0.95;
  const temple = (side: Side): Ink[] => {
    if (!lenses || rear) return [];
    const { w } = skull.ringAt(0);
    const line = [skull.ahead(side * (lenses.x + lenses.w * 0.96), lenses.y - 4, -1), skull.loose(side * (w + 3), 0, 4), skull.loose(side * (w + 3), 3, -12)];
    return [within(stroke(line.map((p) => moved(p, 0, 2.4)), '#000000', lenses.line * 1.05, 0.3)), stroke(line, lenses.color, lenses.line * 1.05), ...(lenses.clear ? [stroke(line, lenses.clear, 1.8)] : [])];
  };

  const list: Ink[] = [];
  const { color } = look;
  const tufts = tuftLook ? tuftsOf(cap, tuftLook.size) : [];
  const tuft = ({ at, r }: Tuft) => round(at, r * at.k, color);
  if (look.cap) list.push(...tufts.map(tuft), area(cap.lid(cap.top, -40), color), area(cap.shell(undefined, 24), color), shades(cap, light, cap.top, 24, 0, 0.3, 0.1));
  else list.push(area(skull.shell(undefined, rear ? 14 : undefined), color), shades(skull, light, skull.top, 20, 0, 0.16, 0.2));

  if (rear) {
    // The skull goes on to the chin, ahead of the neck: from behind only the nape is in sight.
    const nape = volume(look.skull.map(([y, ...sizes]) => [y, ...sizes.map((v) => v * (1 - 0.55 * clamp((y - 6) / NAPE) ** 2))] as unknown as Rings[number]), bone, turn);
    list.unshift(area(nape.shell(-30, NAPE), tones.base), area(light > 0 ? nape.shell(-30, NAPE - 4, 0, 0, 0.3) : nape.shell(-30, NAPE - 4, 0, 0.7, 1), tones.shade, 0.8));
    const back = behindOf(look.cap ?? look.skull, bone, turn);
    list.push(ear(skull, near, light, tones, look.hoops ?? false), ...(look.onCap?.(parts) ?? []), ...(look.onBack?.(back, light) ?? []));
    if (tuftLook) list.push(...tufts.filter(({ front }) => front > 0.1).map(tuft), ...tufts.filter(({ front }) => front > 0.3).map((t) => glint(t, tuftLook.glint, light)));
    return { back: ear(skull, far, light, tones, look.hoops ?? false), front: inks(list) };
  }

  if (profile && look.cap) list.push(laid(cap, points(look.opening)[0].map(([x, y]) => [clamp(x, -44, 44), min(y, -2)] as const), tones.base, 0.4));
  list.push(laid(skull, look.opening, tones.base, 0.4));
  // Side of the face away from the light, kept off the cap.
  const [rim, inner]: [Dot[], Dot[]] = [[], []];
  for (let y = -38; y <= skull.bottom; y += 3) {
    const s = skull.ringAt(y);
    const [left, right] = skull.edges(s);
    const wide = 0.3 + 0.05 * sin(y * 0.07);
    const brink = PI / 2 - 0.3;
    const edge = light > 0 ? max(left, y < 4 ? -brink : left) : min(right, y < 4 ? brink : right);
    rim.push(skull.on(s, edge, 0.5));
    inner.push(skull.on(s, light > 0 ? max(edge, lerp(left, right, wide)) : min(edge, lerp(right, left, wide)), 0.5));
  }
  list.push(area([...rim, ...inner.reverse()], tones.shade, 0.8));
  if (look.cap) list.push(laid(skull, look.edge ?? DEFAULT_EDGE, '#000000', 0.6, 0.2));
  else list.push(laid(skull, lit(light, 'M2 -84C16 -82 29 -66 30 -46C23 -62 14 -74 2 -84Z'), '#FFFFFF', 0.8, 0.24));

  const [firstOnJaw, ...onJaw] = look.onJaw?.(parts) ?? [];
  if (look.jaw) {
    const { shape, color: dark, clear, plane } = look.jaw;
    const cut = jaw.laid(shape, 2.3)[0];
    const [x0, x1] = [min(...cut.map((p) => p.x)), max(...cut.map((p) => p.x))];
    const width = (x1 - x0) * 0.27;
    const from = light > 0 ? x0 : x1 - width;
    const strip = [{ x: from, y: -900 }, { x: from + width, y: -900 }, { x: from + width, y: 300 }, { x: from, y: 300 }];
    list.push(within(laid(jaw, shape, '#000000', 0, 0.18, -3 * light, -3)), laid(jaw, shape, dark, 2), laid(jaw, lit(light, plane, 2), clear, 2.2));
    if (firstOnJaw) list.push(firstOnJaw);
    list.push(inside(cut, area(strip, '#000000', 0.3)));
  } else if (firstOnJaw) list.push(firstOnJaw);
  list.push(...onJaw, mouth(jaw, look.mouth, expression, tones), ...(look.onMouth?.(parts) ?? []), eyes(skull, look, expression, light, tones));
  if (look.dot) list.push(laid(skull, ellipse(look.dot.x, look.dot.y, 2.3, 2.3, 12), tones.deep, 0.8));
  // Its length was chosen for a face seen almost from the front.
  const { y: noseY, out: noseOut } = look.nose ?? { y: 15, out: 15 };
  list.push(nose(skull, { y: noseY, out: noseOut * (1 - 0.4 * clamp((abs(turn) - 0.8) / 0.5)) }, light, tones), ...(look.onNose?.(parts) ?? []), ear(skull, near, light, tones, look.hoops ?? false));
  if (tuftLook) list.push(...tufts.filter(({ front, row, away }) => front > 0.1 && row === 2 && away < 1.3).map(tuft), ...tufts.filter(({ front }) => front > 0.3).map((t) => glint(t, tuftLook.glint, light)));
  list.push(...(look.onCap?.(parts) ?? []));

  const behind: Ink[] = [];
  if (lenses) {
    const [bend, out] = [0.3, 6];
    const { x, y, w, h, shape, line, bridge } = lenses;
    const arc = (side: Side, dz: number) => closed(shape.map(([p, r]) => skull.ahead(side * x + p * w * cos(bend), y + r * h, dz - p * side * w * sin(bend))));
    const order = [far, near];
    list.push(...(profile ? [near] : order).map((side) => stroke(closed(shape.map(([a, b]) => skull.point(side * x + a * w - 3 * light, y + b * h + 3.5, 1))), '#000000', line, 0.13)), ...temple(near));
    for (const side of order) {
      const shine = ([[-0.55, 0.35], [0.25, -0.6], [0.5, -0.45], [-0.3, 0.5]] as const).map(([a, b]) => skull.ahead(side * x + a * w * light, y + b * h, out));
      // The rim behind is its thickness.
      const under = (profile && side === far) || abs(turn) > 1.62;
      (under ? behind : list).push(stroke(arc(side, out - 5), blend(lenses.color, '#000000', 0.45), line), area(arc(side, out), lenses.glass, lenses.opacity), area(shine, '#FFFFFF', 0.28), stroke(arc(side, out), lenses.color, line));
      if (lenses.clear) (under ? behind : list).push(stroke(arc(side, out), lenses.clear, 2));
    }
    (profile ? behind : list).push(stroke([skull.ahead(-3, y + bridge, out), skull.ahead(0, y + bridge - 3, out + 1), skull.ahead(3, y + bridge, out)], lenses.color, line));
  }
  return { back: inks([ear(skull, far, light, tones, look.hoops ?? false), ...temple(far), ...behind]), front: inks(list) };
}
