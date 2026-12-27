import { useState } from 'react'
import { zoomNames } from '../base/sequenceAssembly'
import type { Segment, ZoomCapabilities, ZoomPreset } from '../base/sequenceAssembly'
import SequenceCurveField from '../base/SequenceCurveField'
import SequenceWordPicker from '../base/SequenceWordPicker'

export default function SequenceZoomFields({ segment, capabilities, curves, shapes, path, usesWords, onAnchor }: {
  segment: Segment; capabilities: ZoomCapabilities; curves: string[]; shapes: string[]; path: string; usesWords: boolean; onAnchor: (word: boolean) => void
}) {
  const [preset, setPreset] = useState<ZoomPreset>('in')
  const [curve, setCurve] = useState('')
  const [typed, setTyped] = useState<{ preset: ZoomPreset; frames: number } | null>(null)
  const defaults = capabilities.presets[preset]
  const first = segment.startFrame
  const last = segment.endFrame - 1
  const start = Math.max(1, Math.min(defaults.rampFrames, last - first))
  // The field starts again with each preset; what was typed is only for the drawing of the curve.
  const ramp = typed?.preset === preset ? typed.frames : start

  return <>
    <label>Preset de zoom<select name="zoomPreset" value={preset} onChange={event => setPreset(event.target.value as ZoomPreset)}>
      {Object.keys(capabilities.presets).map(key => <option key={key} value={key}>{zoomNames[key as ZoomPreset]}</option>)}
    </select></label>
    <label>Ancorar zoom em<select value={usesWords ? 'word' : 'frame'} onChange={event => onAnchor(event.target.value === 'word')}>
      <option value="frame">Quadro da sequência</option><option value="word">Palavra da transcrição</option>
    </select></label>
    {usesWords ? <SequenceWordPicker path={path} pin={segment.transcript} single /> :
      <label>Quadro da âncora<input type="number" name="atFrame" min={first} max={last}
        defaultValue={first + Math.floor((last - first) / 3)} required /></label>}
    <div className="assembly-pair" key={preset}>
      <label>Fator de zoom<input type="number" name="zoomFactor" min={preset === 'out' ? .05 : 1}
        max={preset === 'out' ? 1 : 20} step="any" defaultValue={defaults.factor} required /></label>
      {defaults.requiresReturn ? <input type="hidden" name="rampFrames" value={0} /> :
        <label>Duração da rampa (quadros)<input type="number" name="rampFrames" min={1} max={Math.max(1, last - first)}
          defaultValue={start} onChange={event => setTyped({ preset, frames: event.target.valueAsNumber })} required /></label>}
      <label>Quadro de retorno {defaults.requiresReturn ? '(obrigatório)' : '(opcional)'}
        <input type="number" name="returnFrame" min={first} max={last} required={defaults.requiresReturn}
          defaultValue={defaults.requiresReturn ? first + Math.floor((last - first) * 2 / 3) : undefined} /></label>
    </div>
    {!defaults.requiresReturn && <div className="finish-key zoom-ramp">
      <SequenceCurveField label="Curva da rampa" value={curve} none="A do preset" simple={curves.filter(name => name !== 'hold')} shapes={shapes}
        stretch={{ from: 'início', to: 'zoom', frames: ramp > 0 ? Math.round(ramp) : null, now: null }} onChange={setCurve} />
      <input type="hidden" name="zoomCurve" value={curve} />
    </div>}
    <fieldset className="finish-keys">
      <legend>Região de interesse no quadro</legend>
      <p>Use valores de 0 a 1, a partir da esquerda e do topo da imagem.</p>
      <div className="assembly-pair">
        <label>Centro horizontal<input name="zoomX" type="number" step="any" min={0} max={1} defaultValue={.5} required /></label>
        <label>Centro vertical<input name="zoomY" type="number" step="any" min={0} max={1} defaultValue={.5} required /></label>
        <label>Largura<input name="zoomWidth" type="number" step="any" min={0} max={1} defaultValue={.3} required /></label>
        <label>Altura<input name="zoomHeight" type="number" step="any" min={0} max={1} defaultValue={.3} required /></label>
      </div>
    </fieldset>
  </>
}
