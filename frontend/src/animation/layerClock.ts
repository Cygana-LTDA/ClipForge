import { nodeShare, resolvePath } from '../../../animation/src/time/path.ts'
import { resolveTrack, wordFrameFrom } from '../../../animation/src/time/track.ts'
import type { Track, TrackTiming } from '../../../animation/src/time/track.ts'
import type { ResolvedComposition } from '../../../animation/src/composition/types.ts'
import type { Obj } from './documentModel.ts'

/** What the Player shows, for the values that move. */
export type Preview = { composition: ResolvedComposition | null; frame: number; onSeek: (frame: number) => void }

/** When the values of the layer being edited happen. */
export type LayerClock = {
  timing: Pick<TrackTiming, 'durationFrames' | 'wordFrame' | 'nodeAt'>
  /** First frame of the layer in the video; null while the preview does not have the layer. */
  start: number | null
  /** Frame of the preview. */
  frame: number
  onSeek: (frame: number) => void
}

/** The path beside a value, as the engine finds it (elements/shared/scene-tracks.ts): a point by node is of it. */
export function pathBeside(props: Obj) {
  const beside = Object.values(props).find(value => Array.isArray((value as Obj | null)?.nodes))
  return beside ? resolvePath(beside).path : null
}

/**
 * When a layer happens. Its length is the one written; where its scene starts, and where the words fall, only the resolved
 * composition knows.
 */
export function layerClock(scene: Obj, layer: Obj, { composition, frame, onSeek }: Preview): LayerClock {
  const { startFrame, endFrame } = layer
  const known = typeof startFrame === 'number' && typeof endFrame === 'number' && Number.isInteger(startFrame) && Number.isInteger(endFrame) && endFrame > startFrame
  const resolved = composition?.scenes.find(item => item.id === scene.id)
  const start = known && resolved ? resolved.startFrame + startFrame : null
  const path = pathBeside((layer.props ?? {}) as Obj)
  return {
    timing: {
      durationFrames: known ? endFrame - startFrame : null, wordFrame: composition?.words && start !== null ? wordFrameFrom(composition.words, start) : null,
      nodeAt: path ? id => nodeShare(path, id) : null,
    },
    start, frame, onSeek,
  }
}

/** Frame of the preview counted from the start of the layer; null while the layer is not on screen. */
export function layerFrame(clock: LayerClock | undefined): number | null {
  if (clock?.start == null || clock.timing.durationFrames === null) return null
  const frame = clock.frame - clock.start
  return frame >= 0 && frame < clock.timing.durationFrames ? frame : null
}

/** The value as the engine reads it; null when it has an error, or when its time cannot be told here. */
export function readTrack(value: unknown, clock: LayerClock | undefined): Track | null {
  return clock && clock.timing.durationFrames !== null ? resolveTrack(value, clock.timing).track : null
}
