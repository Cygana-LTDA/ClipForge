/** A number in a form that is read by its names. */
export default function NumberField({ label, name, initial, min, max, step = 'any' }: {
  label: string; name: string; initial?: number; min: number; max: number; step?: number | 'any'
}) {
  return <label>{label}<input name={name} type="number" min={min} max={max} step={step} defaultValue={initial} required /></label>
}
