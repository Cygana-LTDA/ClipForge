/**
 * What the animated values of a scene are counted against, for the runtime, the lint and the pictures alike: frames, words,
 * the nodes beside a progress and what a link follows (docs/index.html#animacao-vinculo).
 *
 * Where a layer is on the screen comes from the layers that carry it (motion.move, motion.path, map.route), one inside the
 * other. What an element does to its own drawing is not in the document and does not count.
 */
import type { ResolvedComposition, ResolvedLayer, ResolvedScene } from '../../composition/types.ts';
import { holdersOf } from '../../lint/holders.ts';
import { layerWalk } from '../../lint/layer-walk.ts';
import type { Clock, OtherSource } from '../../time/link.ts';
import { nodeShare, resolvePath } from '../../time/path.ts';
import { resolveTrack, trackAt, wordFrameFrom, type Track, type TrackTiming } from '../../time/track.ts';
import { squashAt } from '../motion/move/logic.ts';
import type { MoveProps } from '../motion/move/manifest.ts';
import { walkerPose, walkOf, wayOf } from './walk.ts';

export interface ScenePlace {
  scene: ResolvedScene;
  /** Of the narration, on frames of the document. */
  words: readonly { index: number; startFrame: number }[] | null;
  /** The whole video. */
  videoFrames: number;
  horizontal: boolean;
}

export function scenePlace(composition: Pick<ResolvedComposition, 'words' | 'durationFrames' | 'width' | 'height'>, scene: ResolvedScene): ScenePlace {
  return { scene, words: composition.words, videoFrames: composition.durationFrames, horizontal: composition.width > composition.height };
}

/** A component does not name what it reads: the props of the layer, or of the template scene (null). */
export function timingIn(place: ScenePlace, layer: ResolvedLayer | null, prop: string): TrackTiming {
  const { scene, words } = place;
  const start = layer?.startFrame ?? 0;
  const durationFrames = layer ? layer.endFrame - layer.startFrame : scene.durationFrames;
  const clocks: Record<Clock, { start: number; frames: number }> = {
    'layer.progress': { start: 0, frames: durationFrames },
    'scene.progress': { start: -start, frames: scene.durationFrames },
    'video.progress': { start: -(scene.startFrame + start), frames: place.videoFrames },
  };
  return {
    durationFrames, prop,
    wordFrame: words ? wordFrameFrom(words, scene.startFrame + start) : undefined,
    link: { clock: (clock) => clocks[clock], other: (source) => follow(place, layer, start, source) },
  };
}

/** An animated value at the top of the props of a layer. */
export function layerTrack(place: ScenePlace, layer: ResolvedLayer, prop: string): Track {
  // A point by node is of the path beside it.
  const beside = Object.values(layer.props).find((value) => Array.isArray((value as { nodes?: unknown } | null)?.nodes));
  const { path } = beside ? resolvePath(beside) : { path: null };
  const { track, issues } = resolveTrack(layer.props[prop], { ...timingIn(place, layer, prop), nodeAt: path ? (id) => nodeShare(path, id) : undefined });
  if (!track) throw new Error(`runtime.render_failed: ${issues.map((issue) => issue.message).join(' ')}`);
  return track;
}

function follow(place: ScenePlace, owner: ResolvedLayer | null, start: number, source: OtherSource): { at(frame: number): number; way(frame: number): 1 | -1 } {
  const target = layersOf(place).find(({ id }) => id.toLowerCase() === source.of.toLowerCase());
  if (!target) throw new Error(`runtime.render_failed: o vínculo aponta para ${source.of}, que não está na cena`);
  if (source.kind === 'other.value') {
    const track = layerTrack(place, target, source.prop);
    const own = (frame: number) => heldIn(target, frame + start) - target.startFrame;
    return { at: (frame) => trackAt(track, own(frame)), way: (frame) => wayOf(track, own(frame)) };
  }
  const axis = source.kind === 'other.x' ? 'x' : 'y';
  return { at: (frame) => placeOf(place, target, source.at, owner, frame + start)[axis], way: () => 1 };
}

const layersOf = ({ scene }: ScenePlace) => (scene.kind === 'layers' ? scene.layers : []);
/** Before it comes in and after it leaves, a layer is where it was on its first and on its last frame. */
const heldIn = ({ startFrame, endFrame }: ResolvedLayer, frame: number) => Math.min(Math.max(frame, startFrame), endFrame - 1);

/** x' = a·x + c·y + e, y' = b·x + d·y + f, as in CSS. */
type Matrix = readonly [a: number, b: number, c: number, d: number, e: number, f: number];
type Place = { x: number; y: number };

const apply = ([a, b, c, d, e, f]: Matrix, { x, y }: Place): Place => ({ x: a * x + c * y + e, y: b * x + d * y + f });

function undo([a, b, c, d, e, f]: Matrix, { x, y }: Place): Place {
  const area = a * d - b * c;
  return { x: (d * (x - e) - c * (y - f)) / area, y: (a * (y - f) - b * (x - e)) / area };
}

/** Turned by `degrees`, then `wide` and `tall` times its size on the screen, about `pivot`, which goes to `to`. */
function matrix(degrees: number, wide: number, tall: number, pivot: Place, to: Place): Matrix {
  const [cos, sin] = [Math.cos((degrees * Math.PI) / 180), Math.sin((degrees * Math.PI) / 180)];
  const [a, b, c, d] = [wide * cos, tall * sin, -wide * sin, tall * cos];
  return [a, b, c, d, to.x - a * pivot.x - c * pivot.y, to.y - b * pivot.x - d * pivot.y];
}

/** A carrier and what it carries, which a queue does differently to each layer. */
interface Link {
  holder: ResolvedLayer;
  child: ResolvedLayer | null;
}

/**
 * Where the point `at` of a layer is at a frame of the scene, in the pixels of `viewer`: what carries both changes nothing
 * between them. The point is where the layer draws it by itself.
 */
function placeOf(place: ScenePlace, target: ResolvedLayer, [x, y]: readonly [number, number], viewer: ResolvedLayer | null, frame: number): Place {
  const carriers = (layer: ResolvedLayer, itself: boolean): Link[] => {
    const links: Link[] = itself && layer.element.id === 'motion.move' ? [{ holder: layer, child: null }] : [];
    const at = heldIn(layer, frame);
    for (let child = layer; ; ) {
      const holder = holdersOf({ layers: layersOf(place) }, child).find(({ startFrame, endFrame }) => startFrame <= at && at < endFrame);
      if (!holder) return links;
      links.push({ holder, child });
      child = holder;
    }
  };
  const up = carriers(target, true);
  const down = viewer ? carriers(viewer, false) : [];
  const shared = (link: Link) => down.findIndex((other) => sameCarrier(link, other));
  const meet = up.findIndex((link) => shared(link) >= 0);
  const own = meet < 0 ? up : up.slice(0, meet);
  const theirs = meet < 0 ? down : down.slice(0, shared(up[meet]));
  const seen = own.reduce((point, link) => apply(carried(place, link, frame), point), { x, y });
  return theirs.reduceRight((point, link) => undo(carried(place, link, frame), point), seen);
}

const sameCarrier = (one: Link, other: Link) => one.holder === other.holder && (one.holder.element.id === 'motion.move' || one.child === other.child);

function carried(place: ScenePlace, { holder, child }: Link, frame: number): Matrix {
  const at = heldIn(holder, frame) - holder.startFrame;
  if (holder.element.id === 'motion.move') {
    const props = holder.props as unknown as MoveProps;
    const value = (prop: string) => trackAt(layerTrack(place, holder, prop), at);
    const [width, height] = place.horizontal ? [1920, 1080] : [1080, 1920];
    const pivot = { x: props.pivotX ?? width / 2, y: props.pivotY ?? height / 2 };
    const squash = props.squash ? squashAt(layerTrack(place, holder, 'y'), at, props.squash) : 0;
    const scale = value('scale');
    return matrix(value('rotation'), scale / (1 - squash), scale * (1 - squash), pivot, { x: pivot.x + value('x'), y: pivot.y + value('y') });
  }
  const found = layerWalk(holder, timingIn(place, holder, 'progress'), place.horizontal);
  if (!found || !child) throw new Error(`runtime.render_failed: um vínculo não sabe onde ${holder.element.id} desenha a camada`);
  const { path, progress, length, queue } = found;
  const k = queue.layers.findIndex(({ content }) => content.toLowerCase() === child.id.toLowerCase());
  const pose = walkerPose(walkOf(path, progress, length), queue, k, at);
  const { anchorX, anchorY } = queue.layers[k];
  return matrix(pose.rotation, pose.mirrored ? -1 : 1, 1, { x: anchorX, y: anchorY }, pose);
}
