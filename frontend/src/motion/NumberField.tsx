const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

export default function NumberField({ label, value, min, max, step = 1, onChange }: {
  label: string; value: number; min: number; max: number; step?: number; onChange: (value: number) => void
}) {
  return <label>{label}
    <input type="number" value={value} min={min} max={max} step={step} onChange={event => {
      if (event.target.value !== '' && Number.isFinite(event.target.valueAsNumber)) {
        const input = event.target.valueAsNumber
        onChange(clamp(step === 1 ? Math.round(input) : input, min, max))
      }
    }} />
  </label>
}
