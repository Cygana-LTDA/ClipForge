import { useId } from 'react'
import ToolIcon from '../sequence/tools/ToolIcon'
import type { ToolIconName } from '../sequence/tools/toolIcons'
import type { FinishParameter } from '../sequence/base/sequenceAssembly'
import { ColorNumber, ResetButton } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import { adjustGroups, controlName, isMoving, resetValue, setValue, stepOf, technicalName, valueAt, written } from './sequenceColor'

/** What each end of the control does to the picture. */
const looks: Record<typeof adjustGroups.simple[number], { icon: ToolIconName; label?: string; less: string; more: string }> = {
  exposure: { icon: 'light', less: 'mais escuro', more: 'mais claro' },
  contrast: { icon: 'contrast', less: 'mais suave', more: 'mais forte' },
  saturation: { icon: 'drop', label: 'Cor', less: 'menos cor', more: 'mais cor' },
  temperature: { icon: 'warmth', less: 'mais frio', more: 'mais quente' },
}

/** The four adjustments that solve most videos, always in sight (docs/index.html#cor-tela). */
export default function ColorSimple({ editing, specs }: { editing: LayerEditing; specs: Record<string, FinishParameter> }) {
  return <div className="color-simple">{adjustGroups.simple.filter(name => specs[name]).map(name => <Simple key={name} editing={editing} name={name} spec={specs[name]} />)}</div>
}

function Simple({ editing: { layer, clock, change }, name, spec }: { editing: LayerEditing; name: typeof adjustGroups.simple[number]; spec: FinishParameter }) {
  const id = useId()
  const { icon, label = controlName(name), less, more } = looks[name]
  const technical = technicalName(name)
  const value = valueAt(layer, name, spec, clock)
  const step = stepOf(spec)
  const set = (next: number) => change(setValue(layer, name, next, spec, clock))
  const reset = () => change(resetValue(layer, name, spec))
  const middle = value === spec.default ? 'sem mudança' : value > spec.default ? more : less
  return <div className="color-simple-control" data-moving={isMoving(layer, name) || undefined}>
    <ToolIcon name={icon} />
    <label htmlFor={id}>{label}{technical && <small className="color-technical"> {technical}</small>}</label>
    <ColorNumber label={`${label}, valor`} value={value} min={spec.min} max={spec.max} step={step} onChange={set} />
    <ResetButton name={label} disabled={!isMoving(layer, name) && value === spec.default} onClick={reset} />
    <input id={id} type="range" data-gesture="" min={spec.min} max={spec.max} step={step} value={value} aria-valuetext={`${written(value)}, ${middle}`} onChange={event => set(event.target.valueAsNumber)} onDoubleClick={reset} />
    <span className="color-ends" aria-hidden="true"><span>{less}</span><span>{more}</span></span>
  </div>
}
