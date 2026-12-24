/**
 * The walk of a layer of a resolved document, for who reads it without drawing: the layout lint and `npm run path`. It is
 * here because the results of the lint are kept by the text of this folder.
 */
import { buildRoute } from '../elements/map/route/route.ts';
import type { MapRouteProps } from '../elements/map/route/manifest.ts';
import type { PathProps } from '../elements/motion/path/manifest.ts';
import type { WalkProps } from '../elements/shared/walk-fields.ts';
import { nodeShare, resolvePath, type MotionPath } from '../time/path.ts';
import { resolveTrack, type Track, type TrackTiming } from '../time/track.ts';

export interface LayerWalk {
  path: MotionPath;
  progress: Track;
  /** Pixels from the start to a value of the progress; absent, it is the share of the line. */
  length?: (value: number) => number;
  queue: WalkProps;
}

/** null when the element is not one that makes layers walk. */
export function layerWalk({ element, props }: { element: { id: string }; props: Readonly<Record<string, unknown>> }, timing: TrackTiming, horizontal: boolean): LayerWalk | null {
  if (element.id === 'motion.path') {
    const queue = props as unknown as PathProps;
    const { path } = resolvePath(queue.path);
    const progress = path && resolveTrack(queue.progress, { ...timing, nodeAt: (id) => nodeShare(path, id), prop: 'progress' }).track;
    return path && progress ? { path, progress, queue } : null;
  }
  if (element.id === 'map.route') {
    const queue = props as unknown as MapRouteProps;
    const { track } = resolveTrack(queue.progress, { ...timing, prop: 'progress' });
    if (!track) return null;
    const { path, length } = buildRoute(queue, horizontal);
    return { path, progress: track, length, queue };
  }
  return null;
}
