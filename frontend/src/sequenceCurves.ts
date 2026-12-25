/** Curves of Edição as the person chooses them (docs/index.html#ritmo-edicao): a name and, for some of them, numbers. */

export type CurveNumber = { label: string; min: number; max: number; step?: number }

export const curveNames: Record<string, string> = {
  hold: 'Manter valor', linear: 'Linear', 'ease-in': 'Acelerar', 'ease-out': 'Desacelerar', 'ease-in-out': 'Acelerar e desacelerar',
  speed: 'Acelerar, seguir e frear', bezier: 'Curva livre (bézier)', elastic: 'Elástico (passa e volta)', bounce: 'Quique (bate e pula)',
}

/** In `speed` and `bezier`, shares of the time between the two points: 0.2 is one fifth of it. In the others, how many times and
 * how much of the way. */
export const curveNumbers: Record<string, CurveNumber[]> = {
  speed: [{ label: 'Acelera até (0 a 1)', min: 0, max: 1 }, { label: 'Freia a partir de (0 a 1)', min: 0, max: 1 }],
  bezier: [{ label: 'x1 (0 a 1)', min: 0, max: 1 }, { label: 'y1 (−1 a 2)', min: -1, max: 2 },
    { label: 'x2 (0 a 1)', min: 0, max: 1 }, { label: 'y2 (−1 a 2)', min: -1, max: 2 }],
  elastic: [{ label: 'Quantas vezes (1 a 4)', min: 1, max: 4, step: 1 }, { label: 'Quanto passa (0 a 0,5)', min: 0, max: .5 }],
  bounce: [{ label: 'Quantos pulos (1 a 4)', min: 1, max: 4, step: 1 }, { label: 'Altura do primeiro (0 a 0,5)', min: 0, max: .5 }],
}

/** Where a curve starts when it is chosen, to be changed by the person. Never applied by itself. */
const first: Record<string, string> = { speed: 'speed(0.2,0.6)', bezier: 'bezier(0.16,1,0.3,1)', elastic: 'elastic(1,0.08)', bounce: 'bounce(2,0.25)' }

export const curveKind = (curve: string) => curve.split('(', 1)[0]
export const curveOfKind = (kind: string) => first[kind] ?? kind
/** The numbers as they were typed: a half-written one stays in its field instead of becoming zero. */
export const readCurve = (curve: string): string[] => curve.includes('(') ? curve.slice(curve.indexOf('(') + 1, -1).split(',') : []
export const changeCurve = (curve: string, index: number, value: string) =>
  `${curveKind(curve)}(${readCurve(curve).map((number, position) => position === index ? value : number).join(',')})`
/** What the API takes with numbers, from its announcement: `speed(a,b)` is `speed`. */
export const shapedKinds = (curves: string[]) => curves.map(curveKind).filter(kind => curveNumbers[kind])
