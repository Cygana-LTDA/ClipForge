/**
 * Where a picture of the recording goes on the screen of the sequence: the arithmetic of the render graph (SequenceFinishFilters.cs and
 * SequenceMotionTables.cs), for the stage that plays the edited video (docs/index.html#palco-editado). The fixture sequence-stage.json holds
 * both to the same numbers.
 */
import { readRepeat, repeatAt } from '../../../../animation/src/time/repeat.ts'
import type { TrackRepeat } from '../../../../animation/src/time/repeat.ts'
import { readWobble, wobbleAt } from '../../../../animation/src/time/wobble.ts'
import type { TrackWobble } from '../../../../animation/src/time/wobble.ts'
import { framedPicture, framingWindow } from '../framing/sequenceFraming.ts'
import type { VideoFinish } from '../base/sequenceAssembly'
import { progress, sampleKeys } from '../base/sequenceEasing.ts'

export type Size = { width: number; height: number }
/** A straight map of the plane, as `setTransform` of a canvas takes it. */
export type Matrix = [a: number, b: number, c: number, d: number, e: number, f: number]

/** What each control is worth when nobody moved it: `SequenceFinishing.Video`. */
export const still: Record<string, number> = {
  x: 0, y: 0, scaleX: 1, scaleY: 1, anchorX: .5, anchorY: .5, rotation: 0, opacity: 1, brightness: 0, contrast: 1, saturation: 1, gain: 0, pan: 0,
}
const geometry = ['x', 'y', 'anchorX', 'anchorY', 'rotation', 'scaleX', 'scaleY']
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

type Live = { last: number; repeat?: TrackRepeat; wobble?: TrackWobble }
/** What was read of each `live`, which is the same object while the version is the same. */
const read = new WeakMap<object, Live>()
function liveOf({ keys, live }: VideoFinish, name: string): Live | undefined {
  const written = live?.[name]
  if (!written) return
  const known = read.get(written)
  if (known) return known
  // The server refuses what cannot be read, so nothing is reported here: it only stands still.
  const [last, points] = [(written.frames ?? 1) - 1, keys?.[name]]
  const made: Live = { last,
    repeat: written.repeat && points && points.length > 1 ? readRepeat(written.repeat, points[points.length - 1].frame - points[0].frame, Math.max(0, last - points[0].frame), () => {}) : undefined,
    wobble: written.wobble ? readWobble(written.wobble, name, last + 1, () => {}) : undefined }
  read.set(written, made)
  return made
}

/** A control of the picture at a frame of the clock of its keys, with its repetition and its tremble. */
export function valueOf(finish: VideoFinish, name: string, clock: number): number {
  const points = finish.keys?.[name]
  const at = (frame: number) => points?.length ? sampleKeys(points, frame) : still[name]
  const live = liveOf(finish, name)
  if (!live) return at(clock)
  const trembles = live.wobble ? wobbleAt(live.wobble, Math.min(clock, live.last)) : 0
  if (!live.repeat || !points || clock <= points[0].frame) return at(clock) + trembles
  const { frame, pass } = repeatAt(live.repeat, Math.min(clock, live.last) - points[0].frame)
  return at(points[0].frame + frame) + (live.repeat.mode === 'add' ? pass * (points[points.length - 1].value - points[0].value) : 0) + trembles
}

/** Takes the picture, already laid on the screen, to where the position, the size and the angle say. Null when it stays where it is. */
export function movement(finish: VideoFinish, clock: number, { width, height }: Size): Matrix | null {
  if (!finish.live && !geometry.some(name => finish.keys?.[name])) return null
  const now = (name: string) => valueOf(finish, name, clock)
  const angle = now('rotation') * Math.PI / 180
  const [sin, cos, scaleX, scaleY] = [Math.sin(angle), Math.cos(angle), now('scaleX'), now('scaleY')]
  const [pivotX, pivotY] = [width * now('anchorX'), height * now('anchorY')]
  const [a, b, c, d] = [scaleX * cos, scaleX * sin, -scaleY * sin, scaleY * cos]
  return [a, b, c, d, width / 2 + now('x') - pivotX * a - pivotY * c, height / 2 + now('y') - pivotX * b - pivotY * d]
}

/** The part of the recording that is seen, in its pixels, and the size it takes on the screen, always centred. `cut`: what goes out of the screen is lost before it moves. */
export type Laid = { left: number; top: number; width: number; height: number; onScreen: Size; cut: boolean }
export function laid(finish: VideoFinish, clock: number, source: Size, screen: Size): Laid {
  const cut = finish.fit === 'fill'
  if (finish.framing) return { ...framingWindow(finish.framing, clock, source.width, source.height), onScreen: framedPicture(finish.framing.aspect, cut, screen), cut }
  const { left = 0, top = 0, right = 0, bottom = 0 } = finish.crop ?? {}
  const even = (value: number) => Math.max(2, Math.floor(value / 2 + 1e-9) * 2)
  const [width, height] = [even(source.width * (1 - left - right)), even(source.height * (1 - top - bottom))]
  return { left: clamp(source.width * left, 0, source.width - width), top: clamp(source.height * top, 0, source.height - height), width, height, onScreen: fitted({ width, height }, screen, cut), cut }
}

/** The size of a picture that covers the screen, or that shows whole inside it. */
export function fitted({ width, height }: Size, screen: Size, covers: boolean): Size {
  const scale = (covers ? Math.max : Math.min)(screen.width / width, screen.height / height)
  return { width: width * scale, height: height * scale }
}

/** How much of a transition is done at a frame of the segment that comes in. The last of its frames already shows all of it. */
export function passage({ frames, curve }: { frames: number; curve: string }, frame: number): number {
  if (frame >= frames) return 1
  const ratio = clamp(frame / (frames - 1 || 1), 0, 1)
  return ratio >= 1 ? 1 : progress(curve, ratio, frames - 1)
}

/** What the entrance and the exit leave of the picture, or of the sound, at a frame of the segment. */
export const faded = ({ inFrames, outFrames }: { inFrames: number; outFrames: number }, frame: number, length: number) =>
  (inFrames ? clamp(frame / inFrames, 0, 1) : 1) * (outFrames ? clamp((length - frame) / outFrames, 0, 1) : 1)
