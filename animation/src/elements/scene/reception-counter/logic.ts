/** What is at the reception at each frame, and from where it is seen (pure). */
import type { BrandMove } from '../../../brand/gesture.ts';
import { cubicBezier, Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { spring } from '../../../time/spring.ts';
import { balloon, BALLOON, bell, BELL, BELL_HEIGHT, clock, counter, COUNTER, sign, SIGN, ticket } from '../objects/reception.ts';
import { facing, lying, type Body, type Light } from '../perspective/body.ts';
import type { Camera, V3 } from '../perspective/camera.ts';
import { circle, rect, times, type Mark } from '../perspective/marks.ts';
import type { Place } from '../perspective/RoomStage.tsx';
import { mix } from '../perspective/solid.ts';
import type { COUNTER_VIEWS } from './manifest.ts';

const FPS = 30;
const WHITE = '#FFFFFF';
const INK = '#0A0A0A';

/** Soft light from the ceiling: short shadows, back and a little to the right. */
export const LIGHT: Light = [0.2, -0.42, -1];

const SEEN_AT = { screen: { x: 540, y: 900 }, target: { x: 0, y: 0 }, focal: 1900, distance: 2000 } as const;
export const VIEWS: Record<(typeof COUNTER_VIEWS)[number], Camera> = {
  wide: { ...SEEN_AT, distance: 2090, pitch: 79, yaw: -7 },
  front: { ...SEEN_AT, distance: 1990, pitch: 79, yaw: -2 },
  side: { ...SEEN_AT, distance: 2060, pitch: 78, yaw: -13 },
  high: { ...SEEN_AT, distance: 2060, pitch: 75, yaw: -6 },
};
/** With a person the camera turns less: the counter is nearer than the person, and moves more. */
export const beside = (camera: Camera): Camera => ({ ...camera, distance: camera.distance * 0.35 + 1300, yaw: -4 + (camera.yaw + 4) * 0.3, pitch: 79 });

/**
 * Behind the lower part of the counter, that covers from the waist down. Right of the bell the top is free: the caption goes
 * there. A little over the floor, which nobody sees, so the hand at rest stays off that caption.
 */
export const PERSON = { x: 66, y: 70, z: COUNTER.floor + 26, height: 1230 } as const;
export const PERSON_LIGHT: Light = [0.12, -0.3, -1];

/** Where things are, alone or with a person: with one, everything goes to the left of them. */
export interface Layout {
  bell: V3;
  ticket: { at: V3; scale: number };
  nail: { x: number; y: number };
  clock: { x: number; y: number };
  /** Middle of the balloon of each conversation, and of the two that answer each other. */
  spots: (count: number) => V3[];
  talk: readonly [V3, V3];
  /** Size of the balloons of the conversations, and widest one before that. */
  size: (count: number) => number;
  widest: number;
  /** One side, then the other. With a person all come from the left: from the right they would cross the face. */
  bothSides: boolean;
}

/** They lean back, so a lower one is behind the one over it: this keeps the thickness of a balloon between two of them. */
const LANE = { first: 296, step: -10 } as const;
const lane = (i: number) => LANE.first + i * LANE.step;

const ALONE: Layout = {
  bell: [-92, 318, COUNTER.low],
  ticket: { at: [122, 330, COUNTER.low], scale: 0.96 },
  nail: { x: -322, y: -408 },
  clock: { x: 140, y: -300 },
  spots: () => ([[-262, 156], [108, 134], [-246, -14], [88, -26]] as const).map(([x, z], i) => [x, lane(i), z]),
  talk: [[-226, lane(0), 84], [62, lane(0), -28]],
  size: () => 1,
  widest: 300,
  bothSides: true,
};
const TOGETHER: Layout = {
  bell: [-212, 318, COUNTER.low],
  ticket: { at: [-392, 330, COUNTER.low], scale: 0.72 },
  nail: { x: -322, y: -408 },
  clock: { x: 372, y: -300 },
  spots: (count) => times(count, (i) => [-286 + (i % 2) * 30, lane(i), 160 - i * (count > 3 ? 88 : 118)] as V3),
  talk: [[-278, lane(0), 98], [-264, lane(0), -50]],
  size: (count) => (count > 3 ? 0.64 : 0.82),
  widest: 314,
  bothSides: false,
};
export const layoutOf = (person: boolean): Layout => (person ? TOGETHER : ALONE);

export interface CounterCues {
  channels: readonly number[];
  gather: number;
  ticket: number;
  open: number;
  reply: number;
}

export interface Label {
  text: string;
  size: number;
  width: number;
  prop: string;
}

export interface Reception {
  frame: number;
  cues: CounterCues;
  layout: Layout;
  labels: { channels: readonly Label[]; signs: readonly [Label, Label]; hello: Label; answer: Label };
  colors: { accent: string; light: string; gray: string };
}

type Move = Pick<BrandMove, 'motion'>;

/** Frames a balloon takes to come, to go to the bell, and between two that go. */
export const TRAVEL = { come: 14, go: 15, next: 6 } as const;
const APART = 9;

const progress = (frame: number, from: number, frames: number) => (frame <= from ? 0 : interpolate(frame, [from, from + frames], [0, 1]));

/** From outside of the frame to its place, by a soft curve; the spring of the brand goes a little past it. */
function coming(move: Move, frame: number, start: number, to: V3, right: boolean): V3 {
  const t = spring({ frame: Math.max(0, frame - start), fps: FPS, config: move.motion.spring });
  const left = 1 - t;
  // While it waits it breathes: never a still frame.
  const rest = Math.sin((frame * Math.PI) / 34 + to[0]) * 4;
  return [to[0] + (right ? 1 : -1) * 620 * left, to[1], to[2] - 130 * left * Math.abs(left) + rest];
}

/** When each conversation is at the bell. The last that came is the lowest and goes first: none passes through another. */
export const arrivals = (cues: CounterCues): number[] => cues.channels.map((_, i) => cues.gather + (cues.channels.length - 1 - i) * TRAVEL.next);

/** Down to the bell: out to its own side first, so the way is a curve, and back from the ones that still wait. */
function going(from: V3, to: V3, t: number, right: boolean): V3 {
  const by: V3 = [from[0] + (right ? 60 : -60), from[1] - 110, (from[2] + to[2]) / 2 - 40];
  const point = (i: 0 | 1 | 2) => (1 - t) ** 2 * from[i] + 2 * t * (1 - t) * by[i] + t * t * to[i];
  return [point(0), point(1), point(2)];
}

/** Degrees the sign has turned. */
export const signTurn = (frame: number, open: number): number => 180 * interpolate(frame, [open - 6, open + 12], [0, 1], { easing: Easing.inOut(Easing.cubic) });

export function receptionBodies(move: Move, { frame, cues, layout, labels, colors }: Reception): Body[] {
  const { accent, light, gray } = colors;
  const looks = [accent, WHITE, light, gray];
  const widthOf = ({ width }: Label) => Math.min(layout.widest, Math.max(224, width + 2 * BALLOON.pad));
  const spots = layout.spots(cues.channels.length);
  const there = arrivals(cues);
  const above: V3 = [layout.bell[0], layout.bell[1], layout.bell[2] + BELL_HEIGHT + 30];
  const size = layout.size(cues.channels.length);

  const channels = cues.channels.flatMap((at, i): Body[] => {
    const right = i % 2 === 1;
    // The first one is on its way when the scene begins, and is still writing until its word.
    const start = i === 0 ? Math.min(-6, at - TRAVEL.come) : at - TRAVEL.come;
    const leave = there[i] - TRAVEL.go;
    // The answer takes the place of what still waits: with every word already said, all the steps are on one frame.
    if (frame < start || frame >= there[i] || frame >= cues.reply - TRAVEL.come) return [];
    const t = progress(frame, leave, TRAVEL.go) ** 1.7;
    const from = coming(move, Math.min(frame, leave), start, spots[i], right && layout.bothSides);
    const label = labels.channels[i];
    return [balloon({ id: `conversa ${i + 1}`, at: t === 0 ? from : going(from, above, t, right), w: widthOf(label), scale: size * (1 - 0.86 * t), right, color: looks[i], ink: INK, frame, ...(frame >= at && frame <= leave ? { text: label } : {}) })];
  });

  const talk = ([[labels.hello, cues.reply, WHITE], [labels.answer, cues.reply + APART, accent]] as const).flatMap(([label, at, color], i): Body[] => {
    const start = at - TRAVEL.come;
    if (frame < start) return [];
    return [balloon({ id: i === 0 ? 'cliente' : 'equipe', at: coming(move, frame, start, layout.talk[i], i === 1 && layout.bothSides), w: widthOf(label), scale: 1, right: i === 1, color, ink: INK, frame, ...(frame >= at ? { text: label } : {}) })];
  });

  const last = Math.max(-Infinity, ...there.filter((at) => at <= frame));
  const since = frame - last;
  const [x, y, z] = layout.bell;
  const ringing = bell([x, y, z], accent, since < 6 ? 10 * (1 - since / 6) : 0, since < 14 ? since / 14 : null);

  const enter = cubicBezier(...move.motion.enterCurve);
  const out = enter(progress(frame, cues.ticket - 8, move.motion.enterFrames));
  const ready = out > 0.04 ? [ticket(layout.ticket.at, out, layout.ticket.scale, accent)] : [];

  // The nail holds it: it swings from the start, and again after it is turned.
  const swing = (from: number, most: number) => (frame < from ? 0 : Math.sin((frame - from) / 7 + 1) * most * Math.exp(-(frame - from) / 38));
  const plate = sign(layout.nail, signTurn(frame, cues.open), swing(0, 5) + swing(cues.open + 10, 3), accent, labels.signs);

  // Time runs while nobody answers, and stops at the bell.
  const wait = Math.max(1, cues.gather);
  const minutes = 604 + 96 * (1 - (1 - Math.min(1, frame / wait)) ** 1.5);

  return [counter(accent, [ringing, ...ready], LIGHT), ringing, ...ready, plate, clock(layout.clock, minutes, accent), ...channels, ...talk];
}

/** A balloon is far from the wall, in a soft light: its shadow does not get there. The one of the sign is `signShadow`. */
export const isBalloon = ({ id }: Body): boolean => /^(conversa|cliente|equipe)/.test(id);

/** Shadow of the sign, that gets thin while it turns. The true one would go down the whole wall, because the sign comes out to turn. */
function signShadow({ nail }: Layout, turn: number, fill: string): Mark {
  const [x, , down] = LIGHT.map((way) => way / -LIGHT[1]);
  const [near, far] = [SIGN.out, SIGN.out + SIGN.d];
  const w = Math.max(SIGN.d, SIGN.w * Math.abs(Math.cos((turn * Math.PI) / 180)));
  return rect(nail.x - w / 2 + far * x, nail.y + SIGN.string - near * down, w, SIGN.h - (far - near) * down, fill, SIGN.r);
}

export function receptionPlaces(ground: string, layout: Layout, turn: number): Place[] {
  const dark = mix(ground, '#000000', 0.4);
  const far = 2600;
  const round = mix(ground, WHITE, 0.13);
  const area = (points: readonly (readonly [number, number])[]) => points.map(([x, y]) => ({ x, y }));
  const niche: Mark[] = [
    { kind: 'area', points: circle(0, 1038, 1484, 220), fill: mix(ground, WHITE, 0.24) },
    { kind: 'area', points: circle(0, 1044, 1480, 220), fill: round },
  ];
  return [
    { plane: facing([0, 0, 0]), area: area([[-far, -1900], [far, -1900], [far, -COUNTER.floor], [-far, -COUNTER.floor]]), fill: ground, shadow: dark, marks: [...niche, signShadow(layout, turn, dark)], casts: (body) => !isBalloon(body) && body.id !== 'placa' },
    { plane: lying([0, 0, COUNTER.floor]), area: area([[-far, 0], [far, 0], [far, 1180], [-far, 1180]]), fill: mix(ground, WHITE, 0.08), shadow: '#000000', marks: [rect(-far, 0, far * 2, 8, mix(ground, WHITE, 0.2))] },
  ];
}

/** Frames the hand takes to go up, how long it is on the bell and the way back. */
const HAND = { go: 12, stay: 22, back: 12 } as const;

/** The person rings the bell when the first conversation is there. */
export function personReach(frame: number, cues: CounterCues, { bell: [x, y, z] }: Layout): { at: V3; amount: number } {
  const end = cues.gather + HAND.stay;
  return { at: [x + BELL.knob, y, z + BELL_HEIGHT], amount: interpolate(frame, [cues.gather - HAND.go, cues.gather, end, end + HAND.back], [0, 1, 1, 0], { easing: Easing.inOut(Easing.sine) }) };
}
