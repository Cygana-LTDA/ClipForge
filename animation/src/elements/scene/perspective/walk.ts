/** Someone who moves in a room (pure): where it is at each frame. */
import type { Pt } from '../../diagram/path.ts';

/** A place where it stops. */
export interface Mark {
  /** Frame it is there, and frame it goes on to the next one. */
  arrives: number;
  leaves: number;
  x: number;
  y: number;
  /** The way to here bends through this point. */
  via?: Pt;
}

const clamp = (v: number, from = 0, to = 1) => Math.min(to, Math.max(from, v));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** Frames to get to the pace of the way, and to stop. */
const PACE = 10;

const bend = (a: Pt, via: Pt | undefined, b: Pt, t: number): Pt =>
  via ? { x: (1 - t) ** 2 * a.x + 2 * t * (1 - t) * via.x + t * t * b.x, y: (1 - t) ** 2 * a.y + 2 * t * (1 - t) * via.y + t * t * b.y } : { x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t) };

/** How much of the way is done, at one pace between a soft start and a soft stop. */
function done(t: number, frames: number): number {
  const ramp = Math.min(PACE, frames / 2);
  const full = frames - ramp;
  if (t <= 0 || t >= frames) return t <= 0 ? 0 : 1;
  const from = (k: number) => (k * k) / (2 * ramp);
  return (t < ramp ? from(t) : t > frames - ramp ? full - from(frames - t) : t - ramp / 2) / full;
}

/** By length, and not by the parameter of the curve: the pace does not change in the bend. */
function onWay(a: Mark, b: Mark, way: number): Pt {
  const n = 40;
  const line = Array.from({ length: n + 1 }, (_, i) => bend(a, b.via, b, i / n));
  const lengths = line.map((p, i) => (i ? Math.hypot(p.x - line[i - 1].x, p.y - line[i - 1].y) : 0));
  let left = lengths.reduce((sum, v) => sum + v, 0) * way;
  let i = 1;
  while (i < n && left > lengths[i]) left -= lengths[i++];
  const t = clamp(left / (lengths[i] || 1));
  return { x: lerp(line[i - 1].x, line[i].x, t), y: lerp(line[i - 1].y, line[i].y, t) };
}

export function bodyAt(marks: readonly Mark[], frame: number): Pt {
  let i = marks.length - 1;
  while (i > 0 && frame < marks[i - 1].leaves - 2) i--;
  const [here, before] = [marks[i], marks[i - 1]];
  return before ? onWay(before, here, done(frame - before.leaves, here.arrives - before.leaves)) : { x: here.x, y: here.y };
}
