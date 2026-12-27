import type { MotionCurve } from '@clipforge/animation'
import { changeCurve, readCurve } from '../shared/sequenceCurves.ts'

/**
 * What can be dragged on the drawing of a curve, and the text each drag writes. The curve itself is always the one of the
 * engine (animation/src/time/curve.ts): here a place on the drawing only becomes the numbers of its text.
 */

export type CurvePlace = {
  /** Share of the time between the two points. */
  u: number
  /** Share of the way: 0 is the first value and 1 the second. */
  value: number
}

export type CurveHandle = CurvePlace & {
  label: string
  /** The number of the text that each direction changes; a direction that is not here does not move. */
  numbers: { u?: number; value?: number }
  /** Where the line of a bezier handle starts. */
  from?: CurvePlace
}

/** One step of the keyboard, and the grid of a drag: 0.01 of the way. Finer numbers are typed. */
export const HANDLE_STEP = .01

export function curveHandles(curve: MotionCurve): CurveHandle[] {
  const [first, second, third, fourth] = readCurve(curve.text).map(Number)
  switch (curve.kind) {
    // On opposite edges, so they can always be told apart, even when there is no time between them.
    case 'speed': return [
      { label: 'Chega à velocidade máxima', u: first, value: 0, numbers: { u: 0 } },
      { label: 'Começa a frear', u: second, value: 1, numbers: { u: 1 } },
    ]
    case 'bezier': return [
      { label: 'Alça da saída', u: first, value: second, numbers: { u: 0, value: 1 }, from: { u: 0, value: 0 } },
      { label: 'Alça da chegada', u: third, value: fourth, numbers: { u: 2, value: 3 }, from: { u: 1, value: 1 } },
    ]
    case 'elastic': return [{ label: 'Quanto passa do ponto', u: curve.stretches![0], value: 1 + second, numbers: { value: 1 } }]
    case 'bounce': return [{ label: 'Altura do primeiro pulo', u: (curve.stretches![0] + curve.stretches![1]) / 2, value: 1 - second, numbers: { value: 1 } }]
    default: return []
  }
}

/** Limits of each number that a handle writes, as in the grammar of the curve. */
function held(kind: MotionCurve['kind'], number: number, value: number, numbers: number[]): number {
  const [min, max] = kind === 'speed' ? (number === 0 ? [0, numbers[1]] : [numbers[0], 1])
    : kind === 'bezier' ? (number % 2 === 0 ? [0, 1] : [-1, 2])
      : [0, .5]
  return Math.min(max, Math.max(min, value))
}

/** The text of the curve with one handle at another place. A number that did not move keeps the way it was written. */
export function moveHandle(curve: MotionCurve, index: number, to: CurvePlace): string {
  const handle = curveHandles(curve)[index]
  let text = curve.text
  for (const direction of ['u', 'value'] as const) {
    const number = handle.numbers[direction]
    if (number === undefined || Math.abs(to[direction] - handle[direction]) < HANDLE_STEP / 2) continue
    const wanted = curve.kind === 'elastic' ? to.value - 1 : curve.kind === 'bounce' ? 1 - to.value : to[direction]
    const numbers = readCurve(text).map(Number)
    // The limit after the grid: beside a number with 4 decimals the grid could step over it.
    const next = held(curve.kind, number, Math.round(wanted / HANDLE_STEP) * HANDLE_STEP, numbers)
    text = changeCurve(text, number, String(Number(next.toFixed(4))))
  }
  return text
}

/** Lowest and highest share of the way in the drawing. It stands still during a drag, or the curve would run from the finger. */
export function curveView(curve: MotionCurve): { low: number; high: number } {
  if (curve.kind === 'elastic') return { low: 0, high: 1.5 }
  if (curve.kind !== 'bezier') return { low: 0, high: 1 }
  const reach = [curve.min, curve.max, ...curveHandles(curve).map(handle => handle.value)]
  return Math.min(...reach) <= -.5 || Math.max(...reach) >= 1.5 ? { low: -1, high: 2 } : { low: -.5, high: 1.5 }
}

/** Points of the drawing, from the engine's own reading of the curve, with every corner and extreme in it. */
export function curveOutline(curve: MotionCurve, steps = 120): CurvePlace[] {
  const shares = Array.from({ length: steps + 1 }, (_, index) => index / steps)
  // Just before the end too: `hold` stays and jumps.
  shares.push(1 - 1e-6, ...(curve.stretches ?? []), ...curve.turns.map(turn => turn.u))
  return [...new Set(shares)].sort((a, b) => a - b).map(u => ({ u, value: curve.at(u) }))
}
