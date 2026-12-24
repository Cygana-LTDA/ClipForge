/** The walk of a layer of a resolved document, for who reads it without drawing: the layout lint and `npm run path`. */
import { nodeShare, resolvePath, type MotionPath } from '../../time/path.ts';
import { resolveTrack, type Track, type TrackTiming } from '../../time/track.ts';
import type { PathProps } from '../motion/path/manifest.ts';
import type { WalkProps } from './walk-fields.ts';

export interface LayerWalk {
  path: MotionPath;
  progress: Track;
  queue: WalkProps;
}

/** null when the element is not one that makes layers walk. */
export function layerWalk({ element, props }: { element: { id: string }; props: Readonly<Record<string, unknown>> }, timing: TrackTiming): LayerWalk | null {
  if (element.id !== 'motion.path') return null;
  const queue = props as unknown as PathProps;
  const { path } = resolvePath(queue.path);
  const progress = path && resolveTrack(queue.progress, { ...timing, nodeAt: (id) => nodeShare(path, id), prop: 'progress' }).track;
  return path && progress ? { path, progress, queue } : null;
}
