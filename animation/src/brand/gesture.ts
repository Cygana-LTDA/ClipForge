/**
 * The brand gesture as pure functions of the frame: where a part is, how much of it the mask
 * shows and when it starts. Elements reach this through `useGesture()`
 * (src/elements/shared/gesture.tsx); the numbers come from `<brand>.ts`.
 *
 * A part is absent before its own start (hard cut in, no fade: translucent text next to other
 * effects breaks the double render, references/new-template.md) and always whole while it
 * enters, so what is on screen can be read from its first frame.
 */
import { cubicBezier } from '../time/easing.ts';
import { interpolate } from '../time/interpolate.ts';
import { spring } from '../time/spring.ts';
import type { Brand, BrandGesture } from './types.ts';

export type BrandMove = Pick<Brand, 'motion' | 'gesture'>;

/** An exit speeds up (identity document, "Regras de movimento"). */
const EXIT_CURVE = cubicBezier(0.4, 0, 1, 1);

export interface Pose {
  /** Not started yet: the part is not drawn. */
  hidden: boolean;
  dx: number;
  dy: number;
  /** 0..1 of the round mask, or null when nothing is masked. */
  reveal: number | null;
  opacity: number;
}

export const RESTING: Pose = { hidden: false, dx: 0, dy: 0, reveal: null, opacity: 1 };

/** Start order of each of `count` parts: rank 0 enters first. */
export function gestureRanks(count: number, order: BrandGesture['order']): number[] {
  const indexes = Array.from({ length: count }, (_, i) => i);
  const center = (count - 1) / 2;
  const distance = (i: number) => Math.abs(i - center);
  const middle = Math.floor(center);
  const sorted = [...indexes];
  if (order === 'outside-in') sorted.sort((a, b) => distance(b) - distance(a) || a - b);
  else if (order === 'inside-out') sorted.sort((a, b) => distance(a) - distance(b) || a - b);
  // The trident: the middle point lands first, then left to right.
  else if (order === 'trident') sorted.sort((a, b) => Number(b === middle) - Number(a === middle) || a - b);
  const ranks = new Array<number>(count);
  sorted.forEach((index, rank) => (ranks[index] = rank));
  return ranks;
}

/** First frame of part `index` of `count`, relative to the start of the group. */
export function gestureStart(move: BrandMove, index: number, count: number): number {
  return (gestureRanks(count, move.gesture.order)[index] ?? 0) * move.gesture.staggerFrames;
}

const RAD = Math.PI / 180;

/** Angle (degrees, y down) each part of a `radial` group comes from: spread around the center. */
function radialAngle(index: number, count: number): number {
  if (count <= 1) return 90;
  if (count === 2) return -135 + index * 180;
  return -150 + (index * 360) / count;
}

/**
 * The side a part at `own` comes from: away from the middle of its group, so that petals open from where they are and
 * not in the order they were written. A part in the middle, or alone, comes from below as `radialAngle` does.
 */
export function radialSide(own: { x: number; y: number }, group: readonly { x: number; y: number }[]): number {
  const middle = (axis: 'x' | 'y') => { const all = group.map((point) => point[axis]); return (Math.min(...all) + Math.max(...all)) / 2; };
  const [dx, dy] = group.length < 2 ? [0, 0] : [own.x - middle('x'), own.y - middle('y')];
  return Math.hypot(dx, dy) < 1 ? 90 : Math.atan2(dy, dx) / RAD;
}

/**
 * Offset from the resting place at `t` of the way (0 = start of the trajectory, 1 = resting;
 * a spring may pass 1). `px` is the length of the trajectory.
 */
export function trajectory(path: BrandGesture['path'], t: number, px: number, index: number, count: number, axis: 'x' | 'y' = 'x', side = radialAngle(index, count)): { dx: number; dy: number } {
  const left = 1 - t;
  switch (path) {
    case 'mask':
      return { dx: 0, dy: 0 };
    case 'cell':
      return axis === 'x' ? { dx: -px * left, dy: 0 } : { dx: 0, dy: px * left };
    case 'drop':
      return { dx: 0, dy: -px * left };
    case 'radial': {
      const angle = side * RAD;
      return { dx: Math.cos(angle) * px * left, dy: Math.sin(angle) * px * left };
    }
    case 'arc': {
      // Comes level from its side and curls down into place; the sides alternate.
      const side = index % 2 === 0 ? -1 : 1;
      return { dx: side * px * left, dy: -px * 0.75 * left * Math.abs(left) };
    }
    case 'elbow': {
      // Horizontal, 45° down, horizontal, at the pace of the curve along the whole line.
      const flat = px * 0.4;
      const diagonal = px * 0.4;
      const step = diagonal / Math.SQRT2;
      const lastLeg = px - flat - diagonal;
      const remaining = Math.max(0, Math.min(1, left)) * px;
      if (remaining <= lastLeg) return { dx: -remaining, dy: 0 };
      if (remaining <= lastLeg + diagonal) {
        const along = (remaining - lastLeg) / Math.SQRT2;
        return { dx: -lastLeg - along, dy: -along };
      }
      return { dx: -lastLeg - step - (remaining - lastLeg - diagonal), dy: -step };
    }
  }
}

/** Progress 0..1 of a part `t` frames after its start, with the brand's curve or spring. */
export function enterProgress(move: BrandMove, t: number, fps = 30): number {
  if (t <= 0) return 0;
  if (move.gesture.settle === 'spring') return spring({ frame: t, fps, config: move.motion.spring });
  return interpolate(t, [0, move.motion.enterFrames], [0, 1], { easing: cubicBezier(...move.motion.enterCurve) });
}

export interface PoseInput {
  /** Frame relative to the layer. */
  frame: number;
  index: number;
  count: number;
  /** Start of the part; the brand's order and stagger when absent. */
  start?: number;
  /** Trajectory in px instead of the brand's (scales the same path). */
  travelPx?: number;
  /** The same for the way out. */
  exitTravelPx?: number;
  /** Degrees, y down: the side a part of a `radial` group comes from, for who knows where it is (`radialSide`). Its order in the group when absent. */
  angle?: number;
  /** Axis of the `cell` path: `y` comes from below. */
  axis?: 'x' | 'y';
  /** The part leaves at the end of a layer of this many frames; it stays to the cut when absent. */
  exitAt?: number;
  fps?: number;
}

/** Where a part is at a frame. Pure: any seek order gives the same pose. */
export function gesturePose(move: BrandMove, input: PoseInput): Pose {
  const { gesture } = move;
  const start = input.start ?? gestureStart(move, input.index, input.count);
  const t = input.frame - start;
  if (t < 0) return { ...RESTING, hidden: true };
  const px = input.travelPx ?? gesture.travelPx;
  const masked = gesture.path === 'mask';

  if (input.exitAt !== undefined) {
    // The last frame of the layer already shows the end of the exit, so nothing is left at the cut.
    const from = input.exitAt - gesture.exitFrames;
    const leaving = interpolate(input.frame + 1, [from, input.exitAt], [0, 1]);
    if (leaving > 0) {
      const gone = EXIT_CURVE(leaving);
      const { dx, dy } = trajectory(gesture.path, 1 - gone, input.exitTravelPx ?? gesture.exitTravelPx, input.index, input.count, input.axis, input.angle);
      return { hidden: masked && gone >= 1, dx, dy, reveal: masked ? 1 - gone : null, opacity: gesture.exitFade ? 1 - leaving : 1 };
    }
  }
  const done = enterProgress(move, t, input.fps);
  if (masked) return done >= 1 ? RESTING : { ...RESTING, reveal: done };
  const { dx, dy } = trajectory(gesture.path, done, px, input.index, input.count, input.axis, input.angle);
  return { ...RESTING, dx, dy };
}
