import { useId, useState } from 'react'
import CurveNumberFields from '../../shared/CurveNumberFields'
import CurveEditor from '../../animation/CurveEditor'
import type { CurveStretch } from '../../animation/CurveEditor'
import { curveKind, curveNames, curveOfKind, shapedKinds } from '../../shared/sequenceCurves'
import { editingCurve } from '../framing/sequenceFraming'

/** Choice of a curve. `shapes` are the ones with numbers, where the parameter takes them; the sound does not. */
export default function SequenceCurveField({ label, value, simple, shapes = [], none, stretch, onChange }: {
  label: string; value: string; simple: string[]; shapes?: string[]
  /** Name of the empty choice, where there is one. */
  none?: string
  /** What the curve moves, for the drawing; null when no point comes after. */
  stretch: CurveStretch | null
  onChange: (curve: string) => void
}) {
  const name = useId()
  const [open, setOpen] = useState(false)
  const kinds = [...simple, ...shapedKinds(shapes)]
  const kind = curveKind(value)
  const drawn = open && stretch && kind
  return <>
    <label>{label}<select value={kind} onChange={event => onChange(curveOfKind(event.target.value))}>
      {none && <option value="">{none}</option>}
      {kinds.map(key => <option key={key} value={key}>{curveNames[key] ?? key}</option>)}
    </select></label>
    {!drawn && <CurveNumberFields value={value} onChange={onChange} />}
    {stretch && kind && <div className="curve-drawing">
      <button type="button" className="mini-button" aria-expanded={open} aria-label={(open ? 'Fechar o desenho · ' : 'Ver e arrastar a curva · ') + label}
        onClick={() => setOpen(!open)}>{open ? 'Fechar o desenho' : 'Ver e arrastar a curva'}</button>
      {open && stretch.from === stretch.to && <p>Os dois pontos têm o mesmo valor: nada se move aqui, seja qual for a curva.</p>}
      {open && <CurveEditor name={name} value={value} kinds={kinds} read={editingCurve} stretch={stretch} onChange={onChange} />}
    </div>}
  </>
}
