/**
 * What every room of the family does the same (pure): someone comes in by the door, walks to a place, shows a thing and
 * says the rest to the camera, and the shots cut on the words. A room gives its places and its cameras.
 */
import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { BrandMove } from '../../../brand/gesture.ts';
import type { Body, Light } from '../perspective/body.ts';
import { between, type Camera, type V3 } from '../perspective/camera.ts';
import { rect, times, type Mark } from '../perspective/marks.ts';
import type { Furnished, RoomSize } from '../perspective/room.ts';
import type { Place } from '../perspective/RoomStage.tsx';
import type { Attention, Mark as Stop, Walker } from '../perspective/walk.ts';
import type { Pt } from '../../diagram/path.ts';
import type { RoomShot } from './entry.ts';

export interface RoomCues {
  shots: readonly { at: number; shot: RoomShot }[];
  arrive: number;
  show: number;
  start: number;
  end: number;
}

/** From one camera to another, at one slow pace: a shot never stands quite still. */
export type Shots = Record<RoomShot, readonly [Camera, Camera]>;

export interface Visit {
  size: RoomSize;
  /** Height of the tallest character, px of the room: 500 to the metre, as the furniture. */
  height: number;
  /** The middle of the door, where it stops and the bend of the way. */
  enters: Pt;
  stands: Pt;
  via: Pt;
  /** Where the body faces coming in and, there, between the thing and the camera of each shot, degrees. */
  faces: { enters: number; half: number; opposite: number };
  /** What it looks at, and where the hand goes. */
  subject: V3;
  hand: V3;
  shots: Shots;
  /** Room the arms take there, px across: more than the usual when a thing goes around the person. */
  wide?: number;
}

export const LENS = { focal: 1900, screen: { x: 540, y: 960 } } as const;

/** The detail is of the thing alone. */
const withPerson = (shot: RoomShot) => shot !== 'detail';

export function shotAt({ shots: cameras }: Pick<Visit, 'shots'>, { shots }: RoomCues, frame: number, frames: number): { shot: RoomShot; camera: Camera; person: boolean } {
  let i = shots.length - 1;
  while (i > 0 && frame < shots[i].at) i--;
  const [from, to] = [i === 0 ? 0 : shots[i].at, shots[i + 1]?.at ?? frames];
  const { shot } = shots[i];
  const [a, b] = cameras[shot];
  return { shot, camera: between(a, b, Math.min(1, Math.max(0, (frame - from) / Math.max(1, to - from)))), person: withPerson(shot) };
}

/** Frames before the first one in which the walk began: on frame 0 it is already coming in. */
const COMING = 9;
const EYES_BACK = 22;
const LONG = 100000;

export function walkerOf(visit: Visit, cues: RoomCues, frame: number): Walker {
  const { enters, stands, via, faces, subject, height, size } = visit;
  // There it turns to who watches: the feet step to it as the shot begins.
  const turns = cues.shots.filter(({ shot, at }) => at > cues.arrive && (shot === 'opposite' || shot === 'half')).map(({ shot, at }) => ({ at: Math.max(cues.arrive + 20, at - 4), faces: faces[shot as 'opposite' | 'half'] }));
  const marks: Stop[] = [
    { arrives: -60, leaves: -COMING, ...enters, faces: faces.enters },
    { arrives: cues.arrive, leaves: turns[0]?.at ?? LONG, ...stands, faces: faces.half, via },
    ...turns.map(({ at, faces: to }, i): Stop => ({ arrives: at + 16, leaves: turns[i + 1]?.at ?? LONG, ...stands, faces: to })),
  ];
  // It greets when it comes in, looks at the thing when it gets there, and at who watches when it speaks to them.
  const attention: Attention[] = [
    { at: -60, to: 'ahead' },
    { at: 8, to: 'camera' },
    ...cues.shots.slice(1).flatMap(({ at, shot }): Attention[] => (shot === 'walk' ? [{ at: at - 3, to: 'ahead' }] : shot === 'detail' ? [] : [{ at: at - 12, to: subject }, { at: at + 7, to: 'camera' }])),
    // It gets there, sees the thing and says the rest over the shoulder.
    { at: cues.arrive - 16, to: subject },
    { at: cues.arrive + 9, to: 'camera' },
    { at: cues.show - 14, to: subject },
    { at: cues.show + EYES_BACK, to: 'camera' },
  ];
  attention.sort((a, b) => a.at - b.at);
  return { marks, attention, height, floor: size.floor, bend: 7 * reachOf(visit, cues, frame).amount };
}

const smooth = Easing.inOut(Easing.sine);
/** The hand goes to the thing on its word, stays a little and comes back. */
export function reachOf({ hand }: Pick<Visit, 'hand'>, { show: at }: RoomCues, frame: number): { at: V3; amount: number } {
  return { at: hand, amount: interpolate(frame, [at - 11, at, at + 20, at + 34], [0, 1, 1, 0], { easing: smooth }) };
}

// The room -----------------------------------------------------------------------------------------------------------

export interface RoomNow {
  shot: RoomShot;
  frame: number;
  cues: RoomCues;
  /** Its name and the one at the end, at a size that fits both. */
  label: { text: string; done: string; size: number };
  ground: string;
  accent: string;
}

export interface Room {
  visit: Visit;
  light: Light;
  /** Color of the shadow of the person on the floor. */
  shadow: string;
  /** Width and largest size of the name on the thing, px of it. */
  label: { w: number; size: number };
  at: (move: Pick<BrandMove, 'motion'>, camera: Camera, now: RoomNow) => { places: Place[]; bodies: Body[] };
}

/** How many of the four parts are done. */
export function doneAt({ start, end }: RoomCues, frame: number): number {
  const step = Math.max(1, (end - start) / 3);
  return frame < start ? 0 : Math.min(4, 1 + Math.floor((frame - start) / step));
}
export const nameOf = ({ text, done, size }: RoomNow['label'], parts: number) => ({ size, ...(parts === 4 ? { text: done, prop: '/doneLabel' } : { text, prop: '/label' }) });

/** From afar or upside down a name is not there to be read: a line of ink stands for it. */
export const plain = (body: Body, ink = '#2A2A2A'): Body => ({ ...body, paint: body.paint.map((paint) => (paint.kind === 'marks' ? { ...paint, marks: paint.marks.map((mark) => (mark.kind === 'text' ? rect(mark.x, mark.y - mark.size * 0.6, mark.size * 4.6, mark.size * 0.5, ink, 6) : mark)) } : paint)) });

export const on = (bodies: readonly Body[], wall?: Furnished['wall']): Furnished[] => bodies.map((body) => ({ body, ...(wall ? { wall } : {}) }));

/** A band on a wall with its elbows, as areas: a wall goes on behind the camera, and a line cannot be cut there. */
export function band(points: readonly (readonly [number, number])[], width: number, fill: string): Mark[] {
  const way = (i: number) => {
    const [a, b] = [points[Math.max(0, Math.min(points.length - 2, i))], points[Math.max(0, Math.min(points.length - 2, i)) + 1]];
    const long = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return [(b[0] - a[0]) / long, (b[1] - a[1]) / long] as const;
  };
  // At an elbow both pieces end on the line that halves its angle.
  const ends = points.map(([x, y], i) => {
    const [p, q] = [way(i - 1), way(i)];
    const n = [-(p[1] + q[1]), p[0] + q[0]] as const;
    const by = width / 2 / (0.5 * (n[0] * n[0] + n[1] * n[1]));
    return [1, -1].map((side) => ({ x: x + side * n[0] * by, y: y + side * n[1] * by }));
  });
  return ends.slice(1).map(([c, d], i) => ({ kind: 'area', points: [ends[i][0], c, d, ends[i][1]], fill }));
}

/** Joints of the floor, every 400 px. */
export function tiles({ left, right, back, front }: RoomSize, seam: string): Mark[] {
  const [w, d] = [right - left, front - back];
  return [...times(6, (i) => rect(200 + i * 400, 0, 6, d, seam)), ...times(6, (i) => rect(0, 180 + i * 400, w, 6, seam))];
}
