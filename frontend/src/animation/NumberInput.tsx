import { useState } from 'react'

/** A number of the document. What is being typed and is not a number yet stays in the field; the document keeps the last one. */
export default function NumberInput({ value, min, max, step = 'any', label, onChange }: {
  value: unknown; min?: number; max?: number; step?: number | 'any'; label: string; onChange: (value: number) => void
}) {
  const [typing, setTyping] = useState<string | null>(null)
  return <input type="number" aria-label={label} min={min} max={max} step={step} value={typing ?? (typeof value === 'number' ? value : '')}
    onChange={event => {
      const number = event.target.valueAsNumber
      const good = Number.isFinite(number) && (step !== 1 || Number.isInteger(number))
      setTyping(event.target.value)
      if (good) onChange(number)
    }}
    onBlur={() => setTyping(null)} />
}
