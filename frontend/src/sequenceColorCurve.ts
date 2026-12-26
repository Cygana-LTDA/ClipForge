import type { ColorCurveSpec, ColorPoint } from './sequenceColor'

/**
 * The line of a curve on the screen: the same one of `GradeCurve` in C# (docs/index.html#cor-tela). It is only a drawing, and the picture never uses it:
 * the colours come from the table of the server. The fixture color-curves.json keeps the two together.
 */
export function colorCurve(points: readonly ColorPoint[], { ends, minX, maxX }: Pick<ColorCurveSpec, 'ends' | 'minX' | 'maxX'>): (at: number) => number {
  const period = maxX - minX
  const all = ends === 'around' ? [...points, { x: points[0].x + period, y: points[0].y }] : points
  const x = all.map(point => point.x)
  const y = all.map(point => point.y)
  const last = x.length - 1
  const width = (i: number) => x[i + 1] - x[i]
  const rise = (i: number) => (y[i + 1] - y[i]) / width(i)
  // Zero at a turn or beside a flat stretch: that is what keeps the curve between its points.
  const inner = (before: number, riseBefore: number, after: number, riseAfter: number) => {
    if (riseBefore * riseAfter <= 0) return 0
    const [first, second] = [2 * after + before, after + 2 * before]
    return (first + second) / (first / riseBefore + second / riseAfter)
  }
  const end = (near: number, far: number, riseNear: number, riseFar: number) => {
    const estimate = ((2 * near + far) * riseNear - near * riseFar) / (near + far)
    if (estimate * riseNear <= 0) return 0
    return riseNear * riseFar <= 0 && Math.abs(estimate) > 3 * Math.abs(riseNear) ? 3 * riseNear : estimate
  }
  const slope = x.map((_, i) => (i > 0 && i < last ? inner(width(i - 1), rise(i - 1), width(i), rise(i)) : 0))
  if (last > 0) {
    if (ends === 'around') slope[0] = slope[last] = inner(width(last - 1), rise(last - 1), width(0), rise(0))
    else if (last === 1) slope[0] = slope[1] = rise(0)
    else {
      slope[0] = end(width(0), width(1), rise(0), rise(1))
      slope[last] = end(width(last - 1), width(last - 2), rise(last - 1), rise(last - 2))
    }
  }
  return at => {
    let place = at
    if (ends === 'around') {
      place = x[0] + (at - x[0]) % period
      if (place < x[0]) place += period
    }
    if (place <= x[0]) return ends === 'extend' ? y[0] + (place - x[0]) * slope[0] : y[0]
    if (place >= x[last]) return ends === 'extend' ? y[last] + (place - x[last]) * slope[last] : y[last]
    let i = 0
    while (place >= x[i + 1]) i++
    const t = (place - x[i]) / width(i)
    const rest = 1 - t
    return y[i] * (1 + 2 * t) * rest * rest + y[i + 1] * t * t * (3 - 2 * t) + width(i) * t * rest * (slope[i] * rest - slope[i + 1] * t)
  }
}

const hold = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
const round = (value: number, range: number) => Number(value.toFixed(range > 10 ? 0 : 3))
/** The height that changes nothing at a place. */
export const neutralAt = (spec: ColorCurveSpec, x: number) => spec.neutral ?? x

/** What an absent curve shows: the line that changes nothing. */
export const restingCurve = (spec: ColorCurveSpec): ColorPoint[] =>
  spec.ends === 'around' ? [] : [spec.minX, spec.maxX].map(x => ({ x, y: neutralAt(spec, x) }))

/** Between its neighbours, with the gap the API asks for, also across the end of the circle. */
function room(points: readonly ColorPoint[], index: number, spec: ColorCurveSpec): [number, number] {
  const [before, after] = [points[index - 1], points[index + 1]]
  const around = spec.ends === 'around' && points.length > 1
  const period = spec.maxX - spec.minX
  const least = before ? before.x + spec.minGap : around ? Math.max(spec.minX, points[points.length - 1].x - period + spec.minGap) : spec.minX
  // The end of the circle is its start: a point stops just before it.
  const last = spec.ends === 'around' ? spec.maxX - 1 : spec.maxX
  const most = after ? after.x - spec.minGap : around ? Math.min(last, points[0].x + period - spec.minGap) : last
  return [least, most]
}

export function movePoint(points: readonly ColorPoint[], index: number, to: ColorPoint, spec: ColorCurveSpec): ColorPoint[] {
  const [least, most] = room(points, index, spec)
  const x = most < least ? points[index].x : hold(round(to.x, spec.maxX - spec.minX), least, most)
  return points.map((point, i) => (i === index ? { x: Number(x.toFixed(3)), y: hold(round(to.y, spec.maxY - spec.minY), spec.minY, spec.maxY) } : point))
}

/**
 * Adds a point where the person pressed. On a curve that did not exist it also writes the points that hold the rest where it was: one point alone is a
 * level for every colour. Null when there is no room for one more.
 */
export function addPoint(points: readonly ColorPoint[], at: ColorPoint, spec: ColorCurveSpec, most: number): { points: ColorPoint[]; index: number } | null {
  let base = points.length ? points : restingCurve(spec)
  const x = hold(round(at.x, spec.maxX - spec.minX), spec.minX, spec.ends === 'around' ? spec.maxX - 1 : spec.maxX)
  if (!points.length && spec.ends === 'around') {
    const period = spec.maxX - spec.minX
    base = [period / 6, period / 2, 5 * period / 6].map(away => spec.minX + (x - spec.minX + away) % period).map(place => ({ x: Math.round(place), y: spec.neutral ?? 0 }))
  }
  if (base.length >= most) return null
  const next = [...base, { x, y: hold(round(at.y, spec.maxY - spec.minY), spec.minY, spec.maxY) }].sort((a, b) => a.x - b.x)
  const index = next.findIndex(point => point.x === x)
  const gap = (from: ColorPoint | undefined, to: ColorPoint | undefined) => (from && to ? to.x - from.x : Infinity)
  const period = spec.ends === 'around' && next.length > 1 ? next[0].x + spec.maxX - spec.minX - next[next.length - 1].x : Infinity
  return Math.min(gap(next[index - 1], next[index]), gap(next[index], next[index + 1]), period) < spec.minGap - 1e-9 ? null : { points: next, index }
}

/** Null when what is left says nothing: the curve goes away. */
export function dropPoint(points: readonly ColorPoint[], index: number, spec: ColorCurveSpec): ColorPoint[] | null {
  const rest = points.filter((_, i) => i !== index)
  const needed = spec.ends === 'extend' ? 2 : 1
  return rest.length < needed || rest.every(point => point.y === neutralAt(spec, point.x)) ? null : rest
}
