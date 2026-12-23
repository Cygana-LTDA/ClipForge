/**
 * Browser side of the framing on the source: the same arithmetic as `SequenceFraming.Window` in C# and the crop of the
 * render graph (docs/index.html#enquadramento-fonte). The fixture source-framing.json keeps them together.
 */
export type FramingPoint = { frame: number; x: number; y: number; curve: string }
export type SourceFraming = { points: FramingPoint[]; size: number; aspect: number }
export type FramingWindow = { left: number; top: number; width: number; height: number }

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
const eases: Record<string, (ratio: number) => number> = {
  hold: () => 0,
  'ease-in': ratio => ratio ** 3,
  'ease-out': ratio => 1 - (1 - ratio) ** 3,
  'ease-in-out': ratio => ratio * ratio * (3 - 2 * ratio),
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
      return corner(from) + (corner(to) - corner(from)) * (eases[from.curve]?.(ratio) ?? ratio)
    }
    return corner(points[points.length - 1])
  }
  return { left: travel('x', sourceWidth, width), top: travel('y', sourceHeight, height), width, height }
}

/** Size of the window on the 1080 × 1920 canvas, before the position and scale keys. */
export function framedPicture(aspect: number, fill: boolean) {
  const byWidth = fill ? aspect <= 9 / 16 : aspect >= 9 / 16
  return byWidth ? { width: 1080, height: 1080 / aspect } : { width: 1920 * aspect, height: 1920 }
}

/** Places the centre of the window at a frame: moves the point already there or adds one, keeping the order. */
export function placePoint(points: FramingPoint[], frame: number, x: number, y: number): FramingPoint[] {
  const previous = points.findLast(point => point.frame <= frame)
  return [...points.filter(point => point.frame !== frame), { frame, x, y, curve: previous?.curve ?? 'linear' }]
    .sort((a, b) => a.frame - b.frame)
}
