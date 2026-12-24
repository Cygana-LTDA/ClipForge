/**
 * Text that a motion.move brings from outside the screen, or takes there (docs/index.html#animacao-lint). It may cross
 * the margins on the way, and only on the way (decision of the user, 24/12/2026): a text at rest outside the safe area,
 * or one that drags itself over the buttons of the network, is refused as before.
 *
 * The page is measured at some frames only, so the frames in between come from the animated values of the document: the
 * nearest measured box, moved by the difference of position. What the box does by other means (a scale) is in the boxes.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { resolveTrack, trackAt, wordFrameFrom } from '../time/track.ts';
import { FRAME_RECT, intersect, isEmptyRect, marginOverrun, worstOverrun, type Margins } from './math.ts';
import type { MeasuredText, Rect } from './types.ts';

/**
 * Longest time a text may be seen outside the area while it passes: 0.8 s. A wide title that comes from outside in one
 * second at constant speed, the slowest entrance that still reads as one, is outside for 22 frames; braking, for fewer.
 */
export const PASSAGE_MAX_FRAMES = 24;
/** Under this many pixels from a frame to the next, the text is at rest: the eye does not see it move. */
export const REST_PX = 0.5;
/** It has stopped in the safe area when it rests there this long: 0.3 s, the shortest a caption stays on screen. */
export const REST_MIN_FRAMES = 9;

/** Where a motion.move puts a layer. Frames of the document. */
export interface LayerMotion {
  /** Inclusive. */
  start: number;
  /** Exclusive. */
  end: number;
  /** Offset from the place of the layer, and whether its opacity lets it be seen. */
  at(frame: number): { x: number; y: number; seen: boolean };
}

export type MotionOf = (text: Pick<MeasuredText, 'scene' | 'layer'>) => LayerMotion | null;

/** The movement of the layer of a text; null when no motion.move changes its position. */
export function layerMotion(composition: ResolvedComposition, seenFrom: number): MotionOf {
  const known = new Map<string, LayerMotion | null>();
  return ({ scene: i, layer: j }) => {
    const key = `${i}/${j}`;
    if (!known.has(key)) known.set(key, read(composition, i, j, seenFrom));
    return known.get(key)!;
  };
}

function read(composition: ResolvedComposition, i: number, j: number | null, seenFrom: number): LayerMotion | null {
  const scene = composition.scenes[i];
  if (scene?.kind !== 'layers' || j === null || !scene.layers[j]) return null;
  const layer = scene.layers[j];
  const hosts = scene.layers
    .filter(({ element, props }) => element.id === 'motion.move' && typeof props.content === 'string' && props.content.toLowerCase() === layer.id.toLowerCase())
    .map((host) => {
      const start = scene.startFrame + host.startFrame;
      const timing = { durationFrames: host.endFrame - host.startFrame, wordFrame: composition.words ? wordFrameFrom(composition.words, start) : undefined };
      const track = (prop: string) => (host.props[prop] === undefined ? null : resolveTrack(host.props[prop], timing).track);
      return { start, end: scene.startFrame + host.endFrame, x: track('x'), y: track('y'), opacity: track('opacity') };
    });
  if (!hosts.some(({ x, y }) => x?.kind === 'points' || y?.kind === 'points')) return null;
  return {
    start: scene.startFrame + layer.startFrame,
    end: Math.min(scene.startFrame + layer.endFrame, scene.endFrame),
    at(frame) {
      // Outside the time of its host the layer is in its own place.
      const host = hosts.find(({ start, end }) => frame >= start && frame < end);
      const value = (prop: 'x' | 'y' | 'opacity', none: number) => (host?.[prop] ? trackAt(host[prop], frame - host.start) : none);
      return { x: value('x', 0), y: value('y', 0), seen: value('opacity', 1) >= seenFrom };
    },
  };
}

export interface MeasuredBounds {
  frame: number;
  bounds: Rect;
}

/**
 * True when what the text does outside `margins` at `frame` is only a passage: it moves at every frame it is seen there,
 * for up to PASSAGE_MAX_FRAMES; on one side of that time it is in the area, where it stops; on the other it is not seen
 * at all. So a text that leaves the area and comes back is not one. `measured`: every box of the text.
 */
export function isPassage(motion: LayerMotion, measured: readonly MeasuredBounds[], frame: number, margins: Margins, tolerance: number, screen: Rect = FRAME_RECT): boolean {
  const { start, end } = motion;
  if (frame < start || frame >= end) return false;
  const where = (at: number): 'gone' | 'inside' | 'outside' => {
    if (at < start || at >= end) return 'gone';
    const here = motion.at(at);
    if (!here.seen) return 'gone';
    const near = measured.reduce((best, item) => (Math.abs(item.frame - at) < Math.abs(best.frame - at) ? item : best));
    const there = motion.at(near.frame);
    const [dx, dy] = [here.x - there.x, here.y - there.y];
    const box = { left: near.bounds.left + dx, right: near.bounds.right + dx, top: near.bounds.top + dy, bottom: near.bounds.bottom + dy };
    if (isEmptyRect(intersect(box, screen))) return 'gone';
    return worstOverrun(marginOverrun(box, margins, screen)) > tolerance ? 'outside' : 'inside';
  };
  const step = (from: number, to: number) => {
    if (to < start || to >= end) return 0;
    const [a, b] = [motion.at(from), motion.at(to)];
    return Math.max(Math.abs(b.x - a.x), Math.abs(b.y - a.y));
  };
  const rests = (at: number) => step(at, at - 1) < REST_PX && step(at, at + 1) < REST_PX;

  let first = frame;
  let last = frame;
  while (last - first < PASSAGE_MAX_FRAMES && where(first - 1) === 'outside') first--;
  while (last - first < PASSAGE_MAX_FRAMES && where(last + 1) === 'outside') last++;
  if (last - first + 1 > PASSAGE_MAX_FRAMES) return false;
  for (let at = first; at <= last; at++) if (rests(at)) return false;

  const [before, after] = [where(first - 1), where(last + 1)];
  if ((before === 'inside') === (after === 'inside')) return false;
  const way = after === 'inside' ? 1 : -1;
  let still = 0;
  for (let at = way === 1 ? last + 1 : first - 1; where(at) === 'inside'; at += way) {
    still = rests(at) ? still + 1 : 0;
    if (still === REST_MIN_FRAMES) return true;
  }
  return false;
}
