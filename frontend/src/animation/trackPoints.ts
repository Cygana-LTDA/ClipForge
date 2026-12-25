import { trackExtent } from '../../../animation/src/time/track.ts'
import type { Track } from '../../../animation/src/time/track.ts'
import { asObj } from './documentModel.ts'
import type { Obj } from './documentModel.ts'

/**
 * Changes to the points of a value that moves, as they are written in the document. Where the value is at each frame is
 * always read from the engine (animation/src/time/track.ts); here a point only gets another number, in the same key: one
 * held by a word stays with the word, one counted from the end stays counted from it, and one held by a node stays there.
 */

/** What of a point can change: a word says its time and a node its value. */
export const holdsTime = (point: Obj) => 'word' in point
export const holdsValue = (point: Obj) => 'node' in point

/** The grid of a drag, from what is in sight: a pixel, a degree or a hundredth. Finer numbers are typed. */
export const valueStep = (span: number) => (span > 0 ? Math.min(1, Math.max(.01, 10 ** Math.floor(Math.log10(span / 80)))) : .01)

/** On the grid and with no noise of the division: 0.30000000000000004 never gets to the document. */
export const onGrid = (value: number, step: number) => Number((Math.round(value / step) * step).toFixed(4))

/** Exchanges values and keeps the keys where they were written, so the text changes only in what changed. */
const rewrite = (point: Obj, change: Obj): Obj => ({ ...point, ...change })

const replaced = (points: readonly unknown[], index: number, point: Obj) => points.map((old, at) => (at === index ? point : old))

/** `frames`: of each point, as the engine reads them. A point stops one frame from its neighbours and at the ends of the layer. */
export function frameFor(frames: readonly number[], index: number, frame: number, last: number): number {
  const first = index > 0 ? frames[index - 1] + 1 : 0
  const latest = index < frames.length - 1 ? frames[index + 1] - 1 : last
  return Math.max(first, Math.min(latest, Math.round(frame)))
}

export function pointAtFrame(points: readonly unknown[], frames: readonly number[], index: number, frame: number, last: number): unknown[] {
  const point = asObj(points[index])
  if (holdsTime(point)) return [...points]
  const next = frameFor(frames, index, frame, last)
  return replaced(points, index, rewrite(point, { frame: point.from === 'end' ? last - next : next }))
}

export function pointAtValue(points: readonly unknown[], index: number, value: number): unknown[] {
  const point = asObj(points[index])
  return holdsValue(point) ? [...points] : replaced(points, index, rewrite(point, { value }))
}

/** The person asked for it: the point stays where the word is today and no longer follows it. */
export function releaseWord(points: readonly unknown[], index: number, frame: number): unknown[] {
  return replaced(points, index, Object.fromEntries(Object.entries(asObj(points[index])).map(([key, value]) => (key === 'word' ? ['frame', frame] : [key, value]))))
}

export function releaseNode(points: readonly unknown[], index: number, value: number): unknown[] {
  return replaced(points, index, Object.fromEntries(Object.entries(asObj(points[index])).map(([key, old]) => (key === 'node' ? ['value', value] : [key, old]))))
}

/** A point between others goes on with the curve of the stretch it falls in, as in the framing of Edição. */
export function pointAdded(points: readonly unknown[], frames: readonly number[], frame: number, value: number): { points: unknown[]; index: number } {
  const index = frames.filter(at => at < frame).length
  const curve = index > 0 && index < points.length ? asObj(points[index - 1]).curve : undefined
  const point = { frame, value, ...(curve !== undefined && { curve }) }
  return { points: [...points.slice(0, index), point, ...points.slice(index)], index }
}

/** From a fixed value: one point, that still does not move. How far and until when is of whoever asked for it. */
export function movementFrom(track: Obj, value: number, frame: number): Obj {
  const { value: _, ...rest } = track
  return { points: [{ frame, value }], ...rest }
}

export type GraphView = { first: number; last: number; low: number; high: number }

/** What the graph shows: every point, with room to pull the last one farther, inside what the layer and the property take. */
export function graphView(track: Track, frames: readonly number[], now: number | null, last: number, { min, max }: { min: number; max: number }): GraphView {
  const extent = trackExtent(track)
  const span = extent.max - extent.min
  const range = max - min
  const room = span > 0 ? span / 5 : range > 1000 ? 300 : range > 300 ? 100 : .5
  const end = Math.max(...frames, now ?? 0, 1)
  return {
    first: 0, last: Math.max(1, Math.min(last, Math.ceil(end + Math.max(10, end / 5)))),
    low: Math.max(min, extent.min - room), high: Math.min(max, extent.max + room),
  }
}
