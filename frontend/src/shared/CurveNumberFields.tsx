import { changeCurve, curveKind, curveNumbers, readCurve } from './sequenceCurves'

/** The numbers of a curve that has them: in Edição and in the Studio of the animation. */
export default function CurveNumberFields({ value, onChange }: { value: string; onChange: (curve: string) => void }) {
  const kind = curveKind(value)
  const numbers = readCurve(value)
  if (!curveNumbers[kind]) return null
  return <div className="curve-numbers">
    {curveNumbers[kind].map((number, index) => <label key={number.label}>{number.label}
      <input type="number" required step={number.step ?? .0001} value={numbers[index] ?? ''}
        min={kind === 'speed' && index === 1 ? Number(numbers[0]) || 0 : number.min} max={number.max}
        onChange={event => onChange(changeCurve(value, index, event.target.value))} /></label>)}
  </div>
}
