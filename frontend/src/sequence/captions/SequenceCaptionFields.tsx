import { useState } from 'react'
import type { SequenceDocument, TranscriptPin } from '../base/sequenceAssembly'
import { RangeFields } from '../base/SequenceTimeFields'
import { suggestedLength, useMarker } from '../base/usePlayhead'
import SequenceWordPicker from '../base/SequenceWordPicker'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { CaptionLayoutFields } from './SequenceCaptionReport'

/** The caption operations in the form of the assembly. sequenceCaptionForms.ts reads what is typed here. */
type Cues = NonNullable<SequenceDocument['assembly']>['segments'][number]['input']['captions']

export function WordCaptionFields({ limit, path, pin, range, onRange }: {
  limit: number; path: string; pin?: TranscriptPin | null; range: boolean; onRange: (range: boolean) => void
}) {
  const { format } = useSequenceScreen()
  const [placed, setPlaced] = useState(false)
  return <>
    <p>As legendas são refeitas com o tempo de cada palavra que foi dita. O texto que você já corrigiu continua.</p>
    <label>Quantas palavras por vez, no máximo<input type="number" name="maxWords" min={1} max={limit} step={1} required /></label>
    <label>O que legendar<select value={range ? 'range' : 'all'} onChange={event => onRange(event.target.value === 'range')}>
      <option value="all">O trecho inteiro</option><option value="range">De uma palavra até outra</option>
    </select></label>
    <SequenceWordPicker path={path} pin={pin} range={range} />
    <label className="assembly-check"><input type="checkbox" name="wordPlacement" checked={placed}
      onChange={event => setPlaced(event.target.checked)} /> Escolher onde estas legendas ficam</label>
    {placed && <div className="assembly-pair">
      <label>Da esquerda (0 a {format.width})<input type="number" name="wordX" min={0} max={format.width} step="any" required /></label>
      <label>Do alto (0 a {format.height})<input type="number" name="wordY" min={0} max={format.height} step="any" required /></label>
    </div>}
  </>
}

/** `chosen` is the caption that is selected on the timeline. */
export function ManualCaptionLayout({ cues, chosen = '' }: { cues: Cues; chosen?: string }) {
  const [id, setId] = useState(chosen)
  const cue = cues.find(item => item.id === id) ?? cues[0]
  if (!cue) return <p>Este trecho ainda não tem legendas.</p>
  return <>
    <label>Qual legenda<select name="cueId" value={cue.id} onChange={event => setId(event.target.value)}>
      {cues.map(item => <option key={item.id} value={item.id}>{item.text}</option>)}
    </select></label>
    <CaptionLayoutFields key={cue.id} text={cue.text} position={cue.position} allowClear />
  </>
}

export function CaptionFields({ cues, chosen = '', length, start }: { cues: Cues; chosen?: string; length: number; start: number }) {
  const [id, setId] = useState(chosen)
  const [timing, setTiming] = useState(false)
  // A new one has its name from the start: each change of it is saved over the one before.
  const [fresh, setFresh] = useState(() => crypto.randomUUID())
  const made = !id && cues.some(cue => cue.id === fresh)
  const selected = cues.find(cue => cue.id === id)
  const marker = useMarker(start, start + length - 1, start) - start
  return <>
    <label>Qual legenda<select value={made ? fresh : id} onChange={event => { setId(event.target.value); setTiming(false); setFresh(crypto.randomUUID()) }}>
      <option value="">Nova legenda</option>{cues.map(cue => <option key={cue.id} value={cue.id}>{cue.text}</option>)}
    </select></label>
    <input type="hidden" name="cueId" value={id || fresh} />
    <label>Texto<textarea key={id || fresh} name="text" maxLength={500} defaultValue={selected?.text ?? ''} required /></label>
    {selected ? <label className="assembly-check"><input type="checkbox" name="editTiming" checked={timing}
      onChange={event => setTiming(event.target.checked)} /> Mudar quando ela aparece</label>
      : <input type="hidden" name="editTiming" value="on" />}
    {(!selected || timing) && <RangeFields key={id || fresh} length={length} start={start}
      from={selected ? Math.floor(selected.startSeconds * 30 + 1e-9) : marker}
      to={selected ? Math.ceil(selected.endSeconds * 30 - 1e-9) : Math.min(length, marker + suggestedLength)} />}
  </>
}
