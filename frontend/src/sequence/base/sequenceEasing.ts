/** How Edição moves between two points (docs/index.html#ritmo-edicao): the framing, the keys and the colour walk by the same arithmetic. */
import { fitCurve, parseCurve } from '../../../../animation/src/time/curve.ts'
import type { CurveParse } from '../../../../animation/src/time/curve.ts'
import type { FinishKey } from './sequenceAssembly'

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

/** The value of the keys at a frame: the first one before it begins, the last one after it ends. The same as `SequenceFinishing.Sample` in C#. */
export function sampleKeys(points: readonly FinishKey[], frame: number): number {
  if (frame <= points[0].frame) return points[0].value
  for (let index = 1; index < points.length; index++) {
    const [from, to] = [points[index - 1], points[index]]
    if (frame < to.frame) return from.value + (to.value - from.value) * progress(from.curve, (frame - from.frame) / (to.frame - from.frame), to.frame - from.frame)
  }
  return points[points.length - 1].value
}
