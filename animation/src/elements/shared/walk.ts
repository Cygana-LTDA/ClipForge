/**
 * Layers that walk along a line (`motion.path`, `map.route`): where each one is, which way it looks and how much of the
 * line is drawn. Pure: the component, the layout lint and the picture of the way (`npm run path`) read the same places.
 */
import { pathAt, pathBetween, pathHeading, type MotionPath, type PathPoint } from '../../time/path.ts';
import { repeatAt } from '../../time/repeat.ts';
import { trackAt, type Track } from '../../time/track.ts';
import { dashPattern, type LineStyle } from '../diagram/draw.ts';

export const DIRECTIONS = ['none', 'rotate', 'flip'] as const;
export type Direction = (typeof DIRECTIONS)[number];
export const WALK_LINES = ['none', 'follow', 'stay', 'whole'] as const;
export type WalkLine = (typeof WALK_LINES)[number];
export const SPACINGS = ['px', 'frames'] as const;

export interface Walker {
  /** Id of the layer. */
  content: string;
  /** The point of its drawing that touches the line, in pixels of the screen, where the layer draws it by itself. */
  anchorX: number;
  anchorY: number;
  /** Where the drawing points: 0 right, 90 down, 180 left, -90 up. */
  facing: number;
}

export interface Queue {
  layers: readonly Walker[];
  spacing: number;
  spacingIn: (typeof SPACINGS)[number];
  direction: Direction;
  /** Pixels before and after the point from which the direction is taken. */
  turnReach: number;
}

/** A movement along a line. `lengthAt`: pixels from the start at a frame, whole or not. */
export interface Walk {
  path: MotionPath;
  lengthAt(frame: number): number;
  /** 1 going to the end of the line, -1 coming back. */
  wayAt(frame: number): 1 | -1;
}

/** `length`: what a value of the progress is in pixels. */
export function walkOf(path: MotionPath, progress: Track, length: (value: number) => number = (share) => share * path.total): Walk {
  return { path, lengthAt: (frame) => length(trackAt(progress, frame)), wayAt: (frame) => wayOf(progress, frame) };
}

const turned = (way: 1 | -1) => (way === 1 ? -1 : 1);

/**
 * Which way a value goes at a frame, by the points as written: up is 1. Standing still, it is the way it was going. The
 * little returns of `elastic` and `bounce` do not count: whoever passes the end and settles does not turn round.
 */
export function wayOf(track: Track, frame: number): 1 | -1 {
  if (track.kind === 'fixed' || track.points.length < 2) return 1;
  if (track.kind === 'link') return track.points[1].value < track.points[0].value ? turned(track.follow!.way(frame)) : track.follow!.way(frame);
  const { points, repeat } = track;
  let place = frame;
  let back = false;
  if (repeat && frame > points[0].frame) {
    const { frame: within, pass } = repeatAt(repeat, frame - points[0].frame);
    place = points[0].frame + within;
    back = repeat.mode === 'ping-pong' && pass % 2 === 1;
  }
  const last = points.length - 2;
  let here = 0;
  while (here < last && points[here + 1].frame <= place) here++;
  const rise = (i: number) => points[i + 1].value - points[i].value;
  // Behind in time first: on the way back, that is the stretch after.
  const order = Array.from({ length: last + 1 }, (_, i) => i).sort((a, b) => Number(back ? a < here : a > here) - Number(back ? b < here : b > here) || Math.abs(a - here) - Math.abs(b - here));
  const moving = order.find((i) => rise(i) !== 0);
  const up = moving === undefined || rise(moving) > 0;
  return up !== back ? 1 : -1;
}

/** A direction this close to the vertical (of its length, 0.2 is 78 degrees) does not say left or right. */
const SIDEWAYS = 0.2;

/**
 * 1 when the walker goes to the right, -1 to the left. Near the vertical it keeps the side it had, looked for BEHIND on
 * the line and never in the frame before: any frame is drawn alone.
 */
export function sideAt(path: MotionPath, length: number, way: 1 | -1, reach: number): 1 | -1 {
  for (const search of [-way, way]) {
    for (let away = 0; away <= path.total; away += reach) {
      const { x, y } = pathHeading(path, length + search * away, reach);
      if (Math.abs(x) >= SIDEWAYS * Math.sqrt(x * x + y * y)) return x * way > 0 ? 1 : -1;
    }
  }
  return 1;
}

export interface WalkerPose extends PathPoint {
  /** Degrees. */
  rotation: number;
  mirrored: boolean;
}

/** Pixels from the start of the line of the walker `k` of the queue. Counted in pixels, the queue comes back in reverse, like a train. */
export function walkerLength(walk: Walk, queue: Pick<Queue, 'spacing' | 'spacingIn'>, k: number, frame: number): number {
  return queue.spacingIn === 'frames' ? walk.lengthAt(frame - k * queue.spacing) : walk.lengthAt(frame) - k * queue.spacing;
}

/** Where the walker `k` of the queue is, on the screen, and how it is turned. The first one leads. */
export function walkerPose(walk: Walk, queue: Queue, k: number, frame: number): WalkerPose {
  const { path } = walk;
  const s = walkerLength(walk, queue, k, frame);
  const at = pathAt(path, s);
  const { facing } = queue.layers[k];
  const way = walk.wayAt(queue.spacingIn === 'frames' ? frame - k * queue.spacing : frame);
  if (queue.direction === 'rotate') {
    const { x, y } = pathHeading(path, s, queue.turnReach);
    return { ...at, rotation: (Math.atan2(y * way, x * way) * 180) / Math.PI - facing, mirrored: false };
  }
  if (queue.direction === 'flip') return { ...at, rotation: 0, mirrored: sideAt(path, s, way, queue.turnReach) !== (Math.abs(facing) > 90 ? -1 : 1) };
  return { ...at, rotation: 0, mirrored: false };
}

/** Pixels of the line drawn at a frame, from its start. */
export function drawnLength(walk: Walk, line: WalkLine, frame: number): number {
  const { total } = walk.path;
  if (line === 'none') return 0;
  if (line === 'whole') return total;
  let far = walk.lengthAt(frame);
  // What the walker has shown so far, counted again at every frame: nothing is kept from one to the next.
  if (line === 'stay') for (let at = 0; at < frame; at++) far = Math.max(far, walk.lengthAt(at));
  return Math.min(total, Math.max(0, far));
}

/** The first `length` pixels of the line, whole or cut into dashes that stay in their place while it grows. */
export function lineStrokes(path: MotionPath, length: number, style: LineStyle, width: number): PathPoint[][] {
  const pattern = dashPattern(style, width);
  if (!pattern) return length > 0 ? [pathBetween(path, 0, length)] : [];
  const strokes: PathPoint[][] = [];
  for (let from = 0; from < length; from += pattern.dash + pattern.gap) strokes.push(pathBetween(path, from, Math.min(from + pattern.dash, length)));
  return strokes;
}
