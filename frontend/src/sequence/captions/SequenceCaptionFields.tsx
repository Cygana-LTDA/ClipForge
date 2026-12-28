import { useState } from 'react'
import type { SequenceDocument, TranscriptPin } from '../base/sequenceAssembly'
import { FrameRange } from '../base/SequenceFrameFields'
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
    <p>As legendas deste intervalo são refeitas com o tempo de cada palavra da transcrição. O texto que você já corrigiu continua.</p>
    <label>Máximo de palavras por bloco<input type="number" name="maxWords" min={1} max={limit} step={1} required /></label>
    <label>Palavras para legendar<select value={range ? 'range' : 'all'} onChange={event => onRange(event.target.value === 'range')}>
      <option value="all">Todas as do trecho</option><option value="range">Um intervalo de palavras</option>
    </select></label>
    <SequenceWordPicker path={path} pin={pin} range={range} />
    <label className="assembly-check"><input type="checkbox" name="wordPlacement" checked={placed}
      onChange={event => setPlaced(event.target.checked)} /> Escolher a posição destas legendas</label>
    {placed && <div className="assembly-pair">
      <label>Posição horizontal (px)<input type="number" name="wordX" min={0} max={format.width} step="any" required /></label>
      <label>Posição vertical (px)<input type="number" name="wordY" min={0} max={format.height} step="any" required /></label>
    </div>}
  </>
}

export function ManualCaptionLayout({ cues }: { cues: Cues }) {
  const [id, setId] = useState('')
  const cue = cues.find(item => item.id === id) ?? cues[0]
  if (!cue) return <p>Este trecho ainda não tem legendas.</p>
  return <>
    <label>Legenda para ajustar<select name="cueId" value={cue.id} onChange={event => setId(event.target.value)}>
      {cues.map(item => <option key={item.id} value={item.id}>{item.text}</option>)}
    </select></label>
    <CaptionLayoutFields key={cue.id} text={cue.text} position={cue.position} allowClear />
  </>
}

export function CaptionFields({ cues, length }: { cues: Cues; length: number }) {
  const [id, setId] = useState('')
  const [timing, setTiming] = useState(false)
  const selected = cues.find(cue => cue.id === id)
  return <>
    <label>Legenda para editar<select name="cueId" value={id} onChange={event => { setId(event.target.value); setTiming(false) }}>
      <option value="">Nova legenda</option>{cues.map(cue => <option key={cue.id} value={cue.id}>{cue.text}</option>)}
    </select></label>
    <label>Texto da legenda<textarea key={id} name="text" maxLength={500} defaultValue={selected?.text ?? ''} required /></label>
    {selected ? <label className="assembly-check"><input type="checkbox" name="editTiming" checked={timing}
      onChange={event => setTiming(event.target.checked)} /> Alterar intervalo da legenda</label>
      : <input type="hidden" name="editTiming" value="on" />}
    {(!selected || timing) && <FrameRange key={id} length={length}
      from={selected ? Math.floor(selected.startSeconds * 30 + 1e-9) : 0}
      to={selected ? Math.ceil(selected.endSeconds * 30 - 1e-9) : length} />}
  </>
}
