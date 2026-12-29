import type { ToolId } from './tools'
import ToolExample from './ToolExample'

/** One answer among a few, each with its drawing. It goes in the form as any other field: `name` and the value chosen. */
export default function ToolChoices({ legend, name, value, choices, disabled, onChange }: {
  legend: string; name: string; value: string; disabled?: boolean
  choices: { value: string; label: string; example?: ToolId }[]; onChange: (value: string) => void
}) {
  return <fieldset className="tool-choices" disabled={disabled}>
    <legend>{legend}</legend>
    {choices.map(choice => <label key={choice.value} className="tool-choice">
      <input type="radio" name={name} value={choice.value} checked={choice.value === value} onChange={() => onChange(choice.value)} />
      {choice.example && <ToolExample id={choice.example} />}
      <span>{choice.label}</span>
    </label>)}
  </fieldset>
}
