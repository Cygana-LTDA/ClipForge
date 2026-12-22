/**
 * Someone who moves in a room (pure): where the body is at each frame, where it faces, the feet and the eyes.
 *
 * What makes it a person and not a sliding cutout: a foot that is down stays on its point of the floor until its next
 * step, also when the body only turns; and the eyes go first, then the head, then the body.
 */
import type { FootAt, Staged } from '../../character/client/place.ts';
import type { Pt } from '../../diagram/path.ts';
import { eye, type Camera, type V3 } from './camera.ts';

/** A place where it stops. Degrees: 0 faces the front of the room (y up), 90 its right. */
export interface Mark {
  /** Frame it is there, and frame it goes on to the next one. */
  arrives: number;
  leaves: number;
  x: number;
  y: number;
  faces: number;
  /** The way to here bends through this point. */
  via?: Pt;
}
/** What it looks at from a frame on: the camera or a point of the room. */
export interface Attention {
  at: number;
  to: 'camera' | 'ahead' | V3;
}

const RAD = Math.PI / 180;
const clamp = (v: number, from = 0, to = 1) => Math.min(to, Math.max(from, v));
const smooth = (t: number) => t * t * (3 - 2 * t);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const around = (degrees: number) => ((((degrees + 180) % 360) + 360) % 360) - 180;
const turnTo = (from: number, to: number, t: number) => from + around(to - from) * t;

/** Frames of one step, how much of it before the foot lands it is in the air, and frames to get to the pace of the walk. */
const STEP = 14;
const AIR = 0.8;
/** The longest step, px of the room: on a longer way it takes quicker steps, because legs do not stretch. */
const STRIDE = 165;
const PACE = 10;
/** Frames the body takes to turn when it leaves and when it arrives. */
const TURNS = { out: 14, in: 16 } as const;

const bend = (a: Pt, via: Pt | undefined, b: Pt, t: number): Pt =>
  via ? { x: (1 - t) ** 2 * a.x + 2 * t * (1 - t) * via.x + t * t * b.x, y: (1 - t) ** 2 * a.y + 2 * t * (1 - t) * via.y + t * t * b.y } : { x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t) };

export interface Body {
  x: number;
  y: number;
  faces: number;
  /** 0 still, 1 at the pace of the walk. */
  walk: number;
}

/** How much of the way is done, at one pace between a soft start and a soft stop. */
function done(t: number, frames: number): { way: number; pace: number } {
  const ramp = Math.min(PACE, frames / 2);
  const full = frames - ramp;
  if (t <= 0 || t >= frames) return { way: t <= 0 ? 0 : 1, pace: 0 };
  const from = (k: number) => (k * k) / (2 * ramp);
  const way = t < ramp ? from(t) : t > frames - ramp ? full - from(frames - t) : t - ramp / 2;
  return { way: way / full, pace: clamp(Math.min(t, frames - t) / ramp) };
}

/** By length, and not by the parameter of the curve: the pace does not change in the bend. */
function onWay(a: Mark, b: Mark, way: number): { at: Pt; heads: number } {
  const n = 40;
  const line = Array.from({ length: n + 1 }, (_, i) => bend(a, b.via, b, i / n));
  const lengths = line.map((p, i) => (i ? Math.hypot(p.x - line[i - 1].x, p.y - line[i - 1].y) : 0));
  let left = lengths.reduce((sum, v) => sum + v, 0) * way;
  let i = 1;
  while (i < n && left > lengths[i]) left -= lengths[i++];
  const t = clamp(left / (lengths[i] || 1));
  const [p, q] = [line[i - 1], line[i]];
  return { at: { x: lerp(p.x, q.x, t), y: lerp(p.y, q.y, t) }, heads: Math.atan2(q.x - p.x, q.y - p.y) / RAD };
}

export function bodyAt(marks: readonly Mark[], frame: number): Body {
  let i = marks.length - 1;
  while (i > 0 && frame < marks[i - 1].leaves - 2) i--;
  const here = marks[i];
  const before = marks[i - 1];
  if (!before || Math.hypot(here.x - before.x, here.y - before.y) < 1) {
    const t = before ? smooth(clamp((frame - before.leaves + 2) / TURNS.in)) : 1;
    return { x: here.x, y: here.y, faces: before ? turnTo(before.faces, here.faces, t) : here.faces, walk: 0 };
  }
  const { way, pace } = done(frame - before.leaves, here.arrives - before.leaves);
  const { at, heads } = onWay(before, here, way);
  const out = turnTo(before.faces, heads, smooth(clamp((frame - before.leaves + 2) / TURNS.out)));
  return { ...at, faces: turnTo(out, here.faces, smooth(clamp((frame - here.arrives + TURNS.in / 2) / TURNS.in))), walk: smooth(pace) };
}

interface Down {
  x: number;
  y: number;
  faces: number;
}
/** Half of the room between the feet and how far they open, px for a person of 900 px and degrees. */
const STANDS = { aside: 40, toe: 16 } as const;

/** The foot of a side under a body. */
function under({ x, y, faces }: Body, side: 1 | -1, size: number, toe: number): Down {
  const by = STANDS.aside * size * side;
  return { x: x + Math.cos(faces * RAD) * by, y: y - Math.sin(faces * RAD) * by, faces: faces + side * toe };
}

/** Frames of a step on the way between two marks. */
function stepOf(a: Mark, b: Mark, size: number): number {
  const frames = b.arrives - a.leaves;
  const line = Array.from({ length: 41 }, (_, i) => bend(a, b.via, b, i / 40));
  const pace = line.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - line[i].x, p.y - line[i].y), 0) / Math.max(1, frames - Math.min(PACE, frames / 2));
  return Math.min(STEP, (STRIDE * size) / Math.max(1e-6, pace));
}

/** Both feet on the floor of the room: where each one is, off the floor by `up`, and how much of its step is done. */
export function feetAt(marks: readonly Mark[], frame: number, size: number): readonly { at: Down; step: number; walk: number }[] {
  const standing = (side: 1 | -1, i: number) => under(bodyAt(marks, i === 0 ? marks[0].leaves - 60 : marks[i].arrives + 60 > (marks[i].leaves ?? Infinity) ? marks[i].leaves - 3 : marks[i].arrives + 60), side, size, STANDS.toe);
  let i = marks.length - 1;
  while (i > 0 && frame < marks[i - 1].leaves - 2) i--;
  const before = marks[i - 1];
  return ([-1, 1] as const).map((side) => {
    if (!before) return { at: standing(side, 0), step: 0, walk: 0 };
    const start = before.leaves - 2;
    const moves = Math.hypot(marks[i].x - before.x, marks[i].y - before.y) >= 1;
    const end = moves ? marks[i].arrives + TURNS.in / 2 : before.leaves + TURNS.in;
    const beat = moves ? stepOf(before, marks[i], size) : STEP;
    // The foot on the side it turns to goes first: the other would cross in front of it.
    const first = Math.sign(around(bodyAt(marks, start + TURNS.out).faces - before.faces)) || 1;
    let from = standing(side, i - 1);
    for (let k = 0; k < 400; k++) {
      const lands = start + beat * (AIR + k);
      const mine = (k % 2 === 0) === (side === first);
      const last = lands - beat / 2 >= end;
      if (!mine) continue;
      const stands = lands + beat / 2 >= end;
      const to = stands ? standing(side, i) : under(bodyAt(marks, lands + beat / 2), side, size * 0.55, STANDS.toe * 0.3);
      if (frame < lands - beat * AIR) return { at: from, step: 0, walk: 0 };
      if (frame < lands) {
        const t = (frame - lands + beat * AIR) / (beat * AIR);
        const eased = smooth(t);
        const length = Math.hypot(to.x - from.x, to.y - from.y);
        return { at: { x: lerp(from.x, to.x, eased), y: lerp(from.y, to.y, eased), faces: turnTo(from.faces, to.faces, eased) }, step: t, walk: clamp(length / (160 * size)) };
      }
      from = to;
      if (last || stands) break;
    }
    return { at: from, step: 0, walk: 0 };
  });
}

/** Frames after the change in which the eyes, then the head, go to what it looks at. */
const LOOKS = { eyes: [0, 4], head: [3, 13] } as const;
/** How far the head turns from the body and the eyes from the head, degrees. */
const REACH = { head: 72, eyes: 30 } as const;
/** Units the pupil moves for each degree, and the most it moves. */
const PUPIL = { by: 0.14, most: 4 } as const;

export interface Walker {
  marks: readonly Mark[];
  attention: readonly Attention[];
  /** Height of the tallest character, px of the room, and of the eyes from the floor. */
  height: number;
  floor: number;
  /** How far the trunk goes ahead, degrees, at each frame. */
  bend?: number;
}

/** Everything the character needs, seen from the camera of the frame. */
export function stagedAt({ marks, attention, height, floor, bend: ahead = 0 }: Walker, camera: Camera, frame: number, tallest: number): Staged & { x: number; y: number } {
  const body = bodyAt(marks, frame);
  const from = eye(camera);
  const size = height / 900;
  const unit = tallest / height;
  const eyes = floor + height * 0.86;
  const angles = (to: Attention['to']) => {
    if (to === 'ahead') return { turn: body.faces, down: 0 };
    const [x, y, z] = to === 'camera' ? from : to;
    const flat = Math.hypot(x - body.x, y - body.y);
    return { turn: Math.atan2(x - body.x, y - body.y) / RAD, down: Math.atan2(eyes - z, flat) };
  };
  let i = attention.length - 1;
  while (i > 0 && frame < attention[i].at) i--;
  const [now, was] = [attention[i], attention[Math.max(0, i - 1)]];
  const between = ([a, b]: readonly [number, number]) => (i === 0 ? 1 : smooth(clamp((frame - now.at - a) / (b - a))));
  const [toNow, toWas] = [angles(now.to), angles(was.to)];
  // The head never goes past the shoulders.
  const ofHead = (to: number) => body.faces + clamp(around(to - body.faces), -REACH.head, REACH.head);
  const [eyesGo, headGoes] = [between(LOOKS.eyes), between(LOOKS.head)];
  const head = turnTo(ofHead(toWas.turn), ofHead(toNow.turn), headGoes);
  const sight = turnTo(toWas.turn, toNow.turn, eyesGo);
  const yaw = Math.atan2(from[0] - body.x, from[1] - body.y) / RAD;
  const far = Math.abs(around(ofHead(toNow.turn) - ofHead(toWas.turn))) > 28;
  const feet = feetAt(marks, frame, size).map(({ at, step, walk }): FootAt => {
    const [dx, dy] = [at.x - body.x, at.y - body.y];
    const [c, s] = [Math.cos(body.faces * RAD), Math.sin(body.faces * RAD)];
    const z = (dx * s + dy * c) * unit;
    const swing = step > 0 ? Math.sin(Math.PI * step) : 0;
    // The heel leaves the floor while the foot is behind, and comes down first.
    const behind = clamp((-z - 14) / 60);
    return { x: (dx * c - dy * s) * unit, z, toe: around(at.faces - body.faces), up: swing * lerp(5, 13, walk), heel: 22 * (step > 0 ? behind * (1 - step) : behind), toes: step > 0.6 ? 10 * walk * smooth((step - 0.6) / 0.4) : 0 };
  });
  return {
    x: body.x,
    y: body.y,
    turn: around(body.faces - yaw),
    look: around(head - yaw),
    gaze: clamp(around(sight - head) * PUPIL.by, -PUPIL.most, PUPIL.most) * (Math.abs(around(sight - head)) > REACH.eyes * 3 ? 0.6 : 1),
    nod: clamp(lerp(toWas.down, toNow.down, headGoes) * 0.5, -0.12, 0.3),
    blink: i > 0 && far && frame >= now.at + 3 && frame <= now.at + 6,
    walk: body.walk,
    bend: ahead + body.walk * 3,
    feet: [feet[0], feet[1]],
  };
}
