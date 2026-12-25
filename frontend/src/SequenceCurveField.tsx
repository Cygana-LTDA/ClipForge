import { changeCurve, curveKind, curveNames, curveNumbers, curveOfKind, readCurve, shapedKinds } from './sequenceCurves'

/** Choice of a curve. `shapes` are the ones with numbers, where the parameter takes them; the sound does not. */
export default function SequenceCurveField({ label, value, simple, shapes = [], none, onChange }: {
  label: string; value: string; simple: string[]; shapes?: string[]
  /** Name of the empty choice, where there is one. */
  none?: string; onChange: (curve: string) => void
}) {
  const kind = curveKind(value)
  return <>
    <label>{label}<select value={kind} onChange={event => onChange(curveOfKind(event.target.value))}>
      {none && <option value="">{none}</option>}
      {[...simple, ...shapedKinds(shapes)].map(key => <option key={key} value={key}>{curveNames[key] ?? key}</option>)}
    </select></label>
    <CurveNumberFields value={value} onChange={onChange} />
  </>
}

/** The numbers of a curve that has them, for the Studio of the animation too. */
export function CurveNumberFields({ value, onChange }: { value: string; onChange: (curve: string) => void }) {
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
