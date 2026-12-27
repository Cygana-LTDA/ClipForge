/**
 * Browser side of the framing on the source: the same arithmetic as `SequenceFraming.Window` in C# and the crop of the
 * render graph (docs/index.html#enquadramento-fonte). The fixture source-framing.json keeps them together.
 */
import { fitCurve, parseCurve } from '../../../../animation/src/time/curve.ts'
import type { CurveParse } from '../../../../animation/src/time/curve.ts'
import { frameFormat } from '../../shared/frameFormats.ts'

export type FramingPoint = { frame: number; x: number; y: number; curve: string }
export type SourceFraming = { points: FramingPoint[]; size: number; aspect: number }
export type FramingWindow = { left: number; top: number; width: number; height: number }

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
// The five simple curves of Edição: its ease-in-out is not the one of the animation engine.
const eases: Record<string, (ratio: number) => number> = {
  hold: () => 0,
  'ease-in': ratio => ratio ** 3,
  'ease-out': ratio => 1 - (1 - ratio) ** 3,
  'ease-in-out': ratio => ratio * ratio * (3 - 2 * ratio),
}

/** How much of the way is done at `ratio` of the time, between two points `frames` apart. A curve still being typed counts as linear; the API refuses it. */
export function progress(curve: string, ratio: number, frames: number): number {
  if (eases[curve]) return eases[curve](ratio)
  const shaped = parseCurve(curve)
  return shaped.ok ? fitCurve(shaped.curve, frames).at(ratio) : ratio
}

/** A curve as Edição moves it, for its drawing: the text and the limits of the engine, with the simple ones of here. */
export function editingCurve(curve: string): CurveParse {
  const parsed = parseCurve(curve)
  const ease = eases[curve]
  return parsed.ok && ease ? { ok: true, curve: { ...parsed.curve, at: ratio => (ratio >= 1 ? 1 : ratio <= 0 ? 0 : ease(ratio)) } } : parsed
}

export function framingWindow({ points, size, aspect }: SourceFraming, frame: number,
  sourceWidth: number, sourceHeight: number): FramingWindow {
  const pixels = (largest: number) => Math.max(2, Math.round(largest * size))
  const width = pixels(Math.min(sourceWidth, sourceHeight * aspect))
  const height = pixels(Math.min(sourceHeight, sourceWidth / aspect))
  // Each point is held inside the picture before interpolating, as in the render.
  function travel(axis: 'x' | 'y', source: number, window: number) {
    const corner = (point: FramingPoint) => clamp(point[axis] * source - window / 2, 0, source - window)
    for (let index = 1; index < points.length; index++) {
      const from = points[index - 1]
      const to = points[index]
      if (frame >= to.frame) continue
      const ratio = clamp((frame - from.frame) / (to.frame - from.frame), 0, 1)
      // A curve that passes its ends is held inside the picture too.
      return clamp(corner(from) + (corner(to) - corner(from)) * progress(from.curve, ratio, to.frame - from.frame), 0, source - window)
    }
    return corner(points[points.length - 1])
  }
  return { left: travel('x', sourceWidth, width), top: travel('y', sourceHeight, height), width, height }
}

/** Size of the window on the screen of the sequence, before the position and scale keys. */
export function framedPicture(aspect: number, fill: boolean, { width, height }: { width: number; height: number } = frameFormat()) {
  const byWidth = fill ? aspect <= width / height : aspect >= width / height
  return byWidth ? { width, height: width / aspect } : { width: height * aspect, height }
}

/** Places the centre of the window at a frame: moves the point already there or adds one, keeping the order. */
export function placePoint(points: FramingPoint[], frame: number, x: number, y: number): FramingPoint[] {
  const previous = points.findLast(point => point.frame <= frame)
  return [...points.filter(point => point.frame !== frame), { frame, x, y, curve: previous?.curve ?? 'linear' }]
    .sort((a, b) => a.frame - b.frame)
}

/** A place on the picture, in fractions of it (0 to 1). */
export type PicturePoint = { x: number; y: number }

/** Pressing inside the window drags it from where it was held. Pressing outside brings its centre to the finger. */
export function grabWindow(at: PicturePoint, window: FramingWindow, picture: { width: number; height: number }): PicturePoint {
  const [x, y] = [at.x * picture.width, at.y * picture.height]
  const inside = x >= window.left && x <= window.left + window.width && y >= window.top && y <= window.top + window.height
  return inside ? { x: (window.left + window.width / 2) / picture.width - at.x, y: (window.top + window.height / 2) / picture.height - at.y } : { x: 0, y: 0 }
}

/** The centre closest to the asked one with the whole window inside the picture. */
export function holdWindow(centre: PicturePoint, window: FramingWindow, picture: { width: number; height: number }): PicturePoint {
  const [halfWidth, halfHeight] = [window.width / picture.width / 2, window.height / picture.height / 2]
  return { x: clamp(centre.x, halfWidth, 1 - halfWidth), y: clamp(centre.y, halfHeight, 1 - halfHeight) }
}

export type RegionPercent = { x: number; y: number; width: number; height: number }

/** The box between two corners, in tenths of a percent as the fields show it. Null while it is too small to be a box. */
export function regionBetween(from: PicturePoint, to: PicturePoint): RegionPercent | null {
  const tenths = (value: number) => Math.round(value * 1000)
  const [left, right] = [tenths(Math.min(from.x, to.x)), tenths(Math.max(from.x, to.x))]
  const [top, bottom] = [tenths(Math.min(from.y, to.y)), tenths(Math.max(from.y, to.y))]
  // Whole tenths until the end: left + width must not pass 100 by a rounding error.
  return right - left < 10 || bottom - top < 10 ? null : { x: left / 10, y: top / 10, width: (right - left) / 10, height: (bottom - top) / 10 }
}
