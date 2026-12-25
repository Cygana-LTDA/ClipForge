/**
 * Text that a motion.move or what makes it walk (motion.path, map.route) brings from outside the screen, or takes there (docs/index.html#animacao-lint). It may cross
 * the margins on the way, and only on the way (decision of the user, 24/12/2026): a text at rest outside the safe area,
 * or one that drags itself over the buttons of the network, is refused as before.
 *
 * The page is measured at some frames only, so the frames in between come from the animated values of the document: the
 * nearest measured box, moved by the difference of position. What the box does by other means (a scale) is in the boxes.
 *
 * A text that its own element carries has no such values in the document. The element marks it (`moves` of
 * runtime/text-marks.ts) and MovedTexts reads where it is at every frame of its scene; the limits are the same.
 */
import type { ResolvedComposition, ResolvedLayer } from '../composition/types.ts';
import { walkerLength, walkOf } from '../elements/shared/walk.ts';
import { pathAt } from '../time/path.ts';
import { resolveTrack, trackAt, wordFrameFrom, type Track, type TrackTiming } from '../time/track.ts';
import { allHoldersOf, holdersOf } from './holders.ts';
import { layerWalk } from './layer-walk.ts';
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

/** Where a motion.move, a motion.path or a map.route puts a layer. Frames of the document. */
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

/** The movement of the layer of a text; null when nothing that carries it changes its position. */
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
  const held = new Map([layer, ...allHoldersOf(scene, layer)].map((item) => [item, holdersOf(scene, item).map((host) => {
    const start = scene.startFrame + host.startFrame;
    const timing = { durationFrames: host.endFrame - host.startFrame, wordFrame: composition.words ? wordFrameFrom(composition.words, start) : undefined };
    const carried = host.element.id === 'motion.move' ? moved(host.props, timing) : walked(host, item.id, timing, composition.width > composition.height);
    return { ...(carried ?? STILL), layer: host, start, end: scene.startFrame + host.endFrame };
  })]));
  const hosts = [...held.values()].flat();
  if (!hosts.some(({ moves }) => moves)) return null;
  // From the inside out. Outside the time of its host a layer is in its own place.
  const chainAt = (frame: number) => {
    const chain = [];
    const next = (item: ResolvedLayer) => held.get(item)!.find(({ start, end }) => frame >= start && frame < end);
    for (let host = next(layer); host; host = next(host.layer)) chain.push(host);
    return chain;
  };
  const place = (frame: number, steady: boolean) => chainAt(frame).reduce((at, host) => host.place(frame - host.start, steady, at), { x: 0, y: 0 });
  return {
    start: scene.startFrame + layer.startFrame,
    end: Math.min(scene.startFrame + layer.endFrame, scene.endFrame),
    at: (frame) => ({ ...place(frame, false), seen: chainAt(frame).reduce((opacity, host) => opacity * host.opacity(frame - host.start), 1) >= seenFrom }),
    ...(hosts.some(({ wobbles }) => wobbles) && { steady: (frame: number) => place(frame, true) }),
  };
}

/** What an element that carries a layer does to it, in frames of the element. */
interface Carried {
  /** The place changes. */
  moves: boolean;
  wobbles: boolean;
  /** `inner`: where the layer already is, from its own place, by what carries it inside this one. */
  place(frame: number, steady: boolean, inner: { x: number; y: number }): { x: number; y: number };
  opacity(frame: number): number;
}

/** A window, a frame: it holds the layer in its place, and may be carried itself. */
const STILL: Carried = { moves: false, wobbles: false, place: (_frame, _steady, inner) => inner, opacity: () => 1 };

const same = (id: unknown, layer: string) => typeof id === 'string' && id.toLowerCase() === layer.toLowerCase();
const calm = (track: Track): Track => ({ ...track, wobble: undefined });

function moved(props: Readonly<Record<string, unknown>>, timing: TrackTiming): Carried {
  const track = (prop: string) => (props[prop] === undefined ? null : resolveTrack(props[prop], { ...timing, prop }).track);
  const [x, y, scale, rotation, opacity] = [track('x'), track('y'), track('scale'), track('rotation'), track('opacity')];
  const value = (of: Track | null, frame: number, steady: boolean, rest = 0) => (of ? trackAt(steady ? calm(of) : of, frame) : rest);
  return {
    moves: x?.kind === 'points' || y?.kind === 'points',
    wobbles: Boolean(x?.wobble || y?.wobble),
    place: (frame, steady, inner) => {
      const size = value(scale, frame, steady, 1);
      const turn = (value(rotation, frame, steady) * Math.PI) / 180;
      const [cos, sin] = [Math.cos(turn) * size, Math.sin(turn) * size];
      return { x: value(x, frame, steady) + cos * inner.x - sin * inner.y, y: value(y, frame, steady) + sin * inner.x + cos * inner.y };
    },
    opacity: (frame) => value(opacity, frame, false, 1),
  };
}

/** By the point that touches the line: what the text turns by is in the boxes, like a scale. */
function walked(host: { element: { id: string }; props: Readonly<Record<string, unknown>> }, layer: string, timing: TrackTiming, horizontal: boolean): Carried | null {
  const found = layerWalk(host, timing, horizontal);
  if (!found) return null;
  const { path, progress, length, queue } = found;
  const places = queue.layers.flatMap(({ content }, k) => (same(content, layer) ? [k] : []));
  // Drawn in two places of the queue, no box of it can be told from the other.
  if (places.length !== 1) return null;
  const { anchorX, anchorY } = queue.layers[places[0]];
  const [walk, steadyWalk] = [walkOf(path, progress, length), walkOf(path, calm(progress), length)];
  return {
    moves: progress.kind === 'points',
    wobbles: Boolean(progress.wobble),
    place: (frame, steady, inner) => {
      const { x, y } = pathAt(path, walkerLength(steady ? steadyWalk : walk, queue, places[0], frame));
      return { x: x - anchorX + inner.x, y: y - anchorY + inner.y };
    },
    opacity: () => 1,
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
