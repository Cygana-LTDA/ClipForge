import { useState } from 'react'

/** The step of a slider: a round one that crosses the range in about a hundred. */
const stepOf = (span: number) => span <= 2 ? .01 : span <= 40 ? .1 : 1

/** A number in a form that is read by its names, with a slider to look for it by eye. */
export default function NumberField({ label, name, initial, min, max, step = 'any' }: {
  label: string; name: string; initial?: number; min: number; max: number; step?: number | 'any'
}) {
  const [value, setValue] = useState(initial === undefined ? '' : String(initial))
  return <div className="number-field">
    <label>{label}<input name={name} type="number" min={min} max={max} step={step} value={value} required onChange={event => setValue(event.target.value)} /></label>
    <NumberSlider label={label} min={min} max={max} step={step === 'any' ? undefined : step} value={Number(value)} onChange={next => setValue(String(next))} />
  </div>
}

/** The slider of a number that has its own field beside it, which is the one with the name. */
export function NumberSlider({ label, min, max, step = stepOf(max - min), value, onChange }: {
  label: string; min: number; max: number; step?: number; value: number; onChange: (value: number) => void
}) {
  // A value between two steps stays as it is until the slider moves: the browser would round it.
  return <input type="range" min={min} max={max} step={step} value={Number.isFinite(value) ? value : min} aria-label={`${label}, na régua`} onChange={event => onChange(event.target.valueAsNumber)} />
}
