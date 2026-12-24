/**
 * Text that a motion.move brings from outside the screen, or takes there (docs/index.html#animacao-lint). It may cross
 * the margins on the way, and only on the way (decision of the user, 24/12/2026): a text at rest outside the safe area,
 * or one that drags itself over the buttons of the network, is refused as before.
 *
 * The page is measured at some frames only, so the frames in between come from the animated values of the document: the
 * nearest measured box, moved by the difference of position. What the box does by other means (a scale) is in the boxes.
 *
 * A text that its own element carries has no such values in the document. The element marks it (`moves` of
 * runtime/text-marks.ts) and MovedTexts reads where it is at every frame of its scene; the limits are the same.
 */
import type { ResolvedComposition } from '../composition/types.ts';
import { resolveTrack, trackAt, wordFrameFrom, type Track } from '../time/track.ts';
import { FRAME_RECT, intersect, isEmptyRect, marginOverrun, union, worstOverrun, type Margins } from './math.ts';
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
  /** The same without the wobble, when there is one: a text that trembles in its place has stopped (lint/text-wobble.ts limits it). */
  steady?(frame: number): { x: number; y: number };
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
      const track = (prop: string) => (host.props[prop] === undefined ? null : resolveTrack(host.props[prop], { ...timing, prop }).track);
      return { start, end: scene.startFrame + host.endFrame, x: track('x'), y: track('y'), opacity: track('opacity') };
    });
  if (!hosts.some(({ x, y }) => x?.kind === 'points' || y?.kind === 'points')) return null;
  const calm = (track: Track | null) => track && { ...track, wobble: undefined };
  const value = (frame: number, prop: 'x' | 'y' | 'opacity', none: number, steady = false) => {
    // Outside the time of its host the layer is in its own place.
    const host = hosts.find(({ start, end }) => frame >= start && frame < end);
    const track = steady ? calm(host?.[prop] ?? null) : host?.[prop];
    return host && track ? trackAt(track, frame - host.start) : none;
  };
  return {
    start: scene.startFrame + layer.startFrame,
    end: Math.min(scene.startFrame + layer.endFrame, scene.endFrame),
    at: (frame) => ({ x: value(frame, 'x', 0), y: value(frame, 'y', 0), seen: value(frame, 'opacity', 1) >= seenFrom }),
    ...(hosts.some(({ x, y }) => x?.wobble || y?.wobble) && { steady: (frame: number) => ({ x: value(frame, 'x', 0, true), y: value(frame, 'y', 0, true) }) }),
  };
}

/**
 * Where the texts marked with `moves` are, frame by frame. The renderer shows it the sampled frames (`expect`), then adds
 * every frame of the scenes that have such a text, which it visits anyway for the motion rules.
 */
export class MovedTexts {
  private readonly composition: ResolvedComposition;
  private readonly seenFrom: number;
  private readonly scenes = new Set<number>();
  private readonly measured = new Set<number>();
  private readonly places = new Map<string, Map<number, { x: number; y: number; seen: boolean }>>();

  constructor(composition: ResolvedComposition, seenFrom: number) {
    this.composition = composition;
    this.seenFrom = seenFrom;
  }

  expect(texts: readonly MeasuredText[]): void {
    for (const { scene, moves } of texts) if (moves !== undefined) this.scenes.add(scene);
  }

  /** False too while a scene enters: the page measures nothing there. */
  needs(frame: number): boolean {
    return [...this.scenes].some((i) => {
      const { startFrame, endFrame, transition } = this.composition.scenes[i];
      return frame >= startFrame + ((transition.kind === 'cut' ? 0 : transition.durationFrames)) && frame < endFrame;
    });
  }

  add(frame: number, texts: readonly MeasuredText[]): void {
    this.measured.add(frame);
    for (const text of texts) {
      const box = union(text.lines);
      if (text.moves === undefined || !box) continue;
      const key = keyOf(text);
      if (!this.places.has(key)) this.places.set(key, new Map());
      this.places.get(key)!.set(frame, { x: box.left, y: box.top, seen: text.color[3] * text.opacity >= this.seenFrom });
    }
  }

  /** Read when the lint asks, so the frames may be added after this call. */
  motionOf(text: MeasuredText): LayerMotion | null {
    const scene = this.composition.scenes[text.scene];
    if (text.moves === undefined || !scene) return null;
    const { startFrame: start, endFrame: end } = scene;
    return {
      start,
      end,
      at: (frame) => {
        const places = this.places.get(keyOf(text));
        const here = places?.get(frame);
        if (here) return here;
        // Not drawn: gone. Not measured: still where it was last known to be, so nothing is excused by not looking.
        const seen = !this.measured.has(frame);
        for (let away = 1; places && away < end - start; away++) {
          const near = places.get(frame - away) ?? places.get(frame + away);
          if (near) return { ...near, seen: seen && near.seen };
        }
        return { x: 0, y: 0, seen };
      },
    };
  }
}

const keyOf = ({ scene, layer, prop, ordinal }: MeasuredText) => `${scene}/${layer}/${prop}#${ordinal}`;

export interface MeasuredBounds {
  frame: number;
  bounds: Rect;
}

export function isAtRest(motion: LayerMotion, frame: number): boolean {
  const place = (at: number) => motion.steady?.(at) ?? motion.at(at);
  const step = (to: number) => {
    if (to < motion.start || to >= motion.end) return 0;
    const [a, b] = [place(frame), place(to)];
    return Math.max(Math.abs(b.x - a.x), Math.abs(b.y - a.y));
  };
  return step(frame - 1) < REST_PX && step(frame + 1) < REST_PX;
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
  const rests = (at: number) => isAtRest(motion, at);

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
