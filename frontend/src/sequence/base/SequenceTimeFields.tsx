import { useState } from 'react'
import { framesOf, secondsOf } from './sequenceTime'
import { usePlayhead } from './usePlayhead'

const maxFrame = Math.floor(Number.MAX_SAFE_INTEGER / 1600)

type Limits = { min?: number; max?: number; required?: boolean; disabled?: boolean }

/** A field that shows seconds and speaks in frames, which is what the document keeps. */
export function SecondsInput({ frames, min = 0, max = maxFrame, required = true, disabled, onFrames }: Limits & {
  frames: number | undefined; onFrames: (frames: number | undefined) => void
}) {
  const [typed, setTyped] = useState('')
  // What is typed stays as it was written while it means the same frame: «1.50» does not turn into «1.5» under the cursor.
  const same = typed === '' ? frames === undefined : framesOf(Number(typed)) === frames
  return <input type="number" step="any" min={secondsOf(min)} max={secondsOf(max)} required={required} disabled={disabled}
    value={same ? typed : frames === undefined ? '' : secondsOf(frames)} onChange={event => {
      setTyped(event.target.value)
      onFrames(event.target.value === '' ? undefined : framesOf(Number(event.target.value)))
    }} />
}

/** A moment or a length in a form that is read by its names: `name` carries the frames. */
export function TimeField({ label, name, initial, follows = false, from, onFrames, ...limits }: Limits & {
  label: string; name: string; initial?: number
  /** Goes with `initial` when it changes, until somebody writes here: what is on the timeline moved, and the field must not write the old time back. */
  follows?: boolean
  /** Frame of the sequence where this field counts from, when the point where the video is may be used here. */
  from?: number
  onFrames?: (frames: number | undefined) => void
}) {
  const [frames, setFrames] = useState(initial)
  const [start, setStart] = useState(initial)
  if (follows && start !== initial) {
    setStart(initial)
    if (frames === start) setFrames(initial)
  }
  const playhead = usePlayhead()
  const change = (next: number | undefined) => { setFrames(next); onFrames?.(next) }
  const { min = 0, max = maxFrame } = limits
  function takePlayhead() {
    const at = playhead?.()
    if (at != null) change(Math.min(max, Math.max(min, at - from!)))
  }
  return <div className="time-field">
    <label>{label} (segundos)<SecondsInput frames={frames} onFrames={change} {...limits} /></label>
    <input type="hidden" name={name} value={frames ?? ''} />
    {playhead && from !== undefined && <button type="button" className="mini-button" aria-label={`Usar o ponto do vídeo em «${label}»`} onClick={takePlayhead}>Usar o ponto do vídeo</button>}
  </div>
}

/** What stays of a stretch, counted from its beginning. */
export function RangeFields({ length, from = 0, to = length, start }: { length: number; from?: number; to?: number; start?: number }) {
  return <div className="assembly-pair">
    <TimeField label="Começa em" name="fromFrame" initial={from} max={Math.max(0, length - 1)} from={start} />
    <TimeField label="Termina em" name="toFrame" initial={to} min={1} max={length} from={start} />
  </div>
}
