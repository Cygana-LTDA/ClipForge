import { holdersOf } from '../../../animation/src/lint/holders.ts'
import { nodeShare, resolvePath } from '../../../animation/src/time/path.ts'
import { resolveTrack, wordFrameFrom } from '../../../animation/src/time/track.ts'
import type { Track, TrackTiming } from '../../../animation/src/time/track.ts'
import type { ResolvedComposition } from '../../../animation/src/composition/types.ts'
import type { Obj } from './documentModel.ts'

/** A piece of the space of the document, in its pixels. */
export type StageView = { x: number; y: number; width: number; height: number }

/** Where a field draws over the picture of the Player, one field at a time (PathField.tsx). */
export type StageSheet = {
  /** Pixels of the document. */
  size: { width: number; height: number }
  /** Over the picture, and right below it; null while the Player is not there. */
  over: HTMLElement | null; below: HTMLElement | null
  /** Pointer of the value being drawn. */
  editing: string | null
  onEditing: (pointer: string | null) => void
  /** What the picture shows: more than the screen when something is outside of it. null is the screen. */
  onView: (view: StageView | null) => void
}

/** What the Player shows, for the values that move. */
export type Preview = { composition: ResolvedComposition | null; frame: number; onSeek: (frame: number) => void; sheet: StageSheet }

/** When the values of the layer being edited happen. */
export type LayerClock = {
  timing: Pick<TrackTiming, 'durationFrames' | 'wordFrame' | 'nodeAt'>
  /** First frame of the layer in the video; null while the preview does not have the layer. */
  start: number | null
  /** Frame of the preview. */
  frame: number
  onSeek: (frame: number) => void
  sheet?: StageSheet
  /** Another layer carries this one (`motion.move`, a group), and may take its drawing elsewhere. */
  carried: boolean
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
export function layerClock(scene: Obj, layer: Obj, { composition, frame, onSeek, sheet }: Preview): LayerClock {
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
    start, frame, onSeek, sheet, carried: resolved?.layers !== undefined && typeof layer.id === 'string' && holdersOf({ layers: resolved.layers }, { id: layer.id }).length > 0,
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
