import type { PictureChoice } from './sequenceFormat'

/** How a picture of another shape enters the screen. It starts without an answer: what is hidden or left empty is the user's choice. */
export default function SequencePictureFit({ label, none, choices, value, onChange }: {
  label: string; none: string; choices: PictureChoice[]; value: string; onChange: (key: string) => void
}) {
  return <label>{label}<select value={value} onChange={event => onChange(event.target.value)}>
    <option value="">{none}</option>
    {choices.map(({ key, label }) => <option key={key} value={key}>{label}</option>)}
  </select></label>
}
