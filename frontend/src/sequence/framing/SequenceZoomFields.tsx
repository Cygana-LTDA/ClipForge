import { useState } from 'react'
import type { Segment, ZoomCapabilities, ZoomPreset } from '../base/sequenceAssembly'
import { zoomNames } from '../base/sequenceAssembly'
import SequenceCurveField from '../base/SequenceCurveField'
import SequenceWordPicker from '../base/SequenceWordPicker'
import NumberField from '../base/NumberField'
import { TimeField } from '../base/SequenceTimeFields'
import { useMarker } from '../base/usePlayhead'
import ToolChoices from '../tools/ToolChoices'
import type { ToolId } from '../tools/tools'

const examples: Record<ZoomPreset, ToolId> = { in: 'zoom-in', out: 'zoom-out', 'punch-in': 'zoom-punch', progressive: 'zoom-slow' }

export default function SequenceZoomFields({ segment, capabilities, start: asked, curves, shapes, path, usesWords, onAnchor }: {
  segment: Segment; capabilities: ZoomCapabilities
  /** The zoom that the person asked for on the shelf. */
  start?: ZoomPreset
  curves: string[]; shapes: string[]; path: string; usesWords: boolean; onAnchor: (word: boolean) => void
}) {
  const [preset, setPreset] = useState<ZoomPreset>(asked && capabilities.presets[asked] ? asked : 'in')
  const [curve, setCurve] = useState('')
  const [typed, setTyped] = useState<{ preset: ZoomPreset; frames?: number } | null>(null)
  const defaults = capabilities.presets[preset]
  const first = segment.startFrame
  const last = segment.endFrame - 1
  const at = useMarker(first, last - 1, first + Math.floor((last - first) / 3))
  // The movement ends inside the piece, also when it starts near the end.
  const start = Math.max(1, Math.min(defaults.rampFrames, last - at))
  // The field starts again with each kind; what was typed is only for the drawing of the curve.
  const ramp = typed?.preset === preset ? typed.frames : start

  return <>
    <ToolChoices legend="Tipo de zoom" name="zoomPreset" value={preset} onChange={value => setPreset(value as ZoomPreset)}
      choices={(Object.keys(capabilities.presets) as ZoomPreset[]).map(key => ({ value: key, label: zoomNames[key] ?? key, example: examples[key] }))} />
    <label>Começa<select value={usesWords ? 'word' : 'frame'} onChange={event => onAnchor(event.target.value === 'word')}>
      <option value="frame">Em um momento</option><option value="word">Quando uma palavra é dita</option>
    </select></label>
    {usesWords ? <SequenceWordPicker path={path} pin={segment.transcript} single /> :
      <TimeField label="Começa em" name="atFrame" min={first} max={last} initial={at} from={0} />}
    <div className="assembly-pair" key={preset}>
      <NumberField label={preset === 'out' ? 'Quanto afasta (1 é nada)' : 'Quanto aproxima (1 é nada)'} name="zoomFactor" min={preset === 'out' ? .05 : 1} max={preset === 'out' ? 1 : 20} initial={defaults.factor} />
      {defaults.requiresReturn ? <input type="hidden" name="rampFrames" value={0} /> :
        <TimeField label="Leva" name="rampFrames" min={1} max={Math.max(1, last - first)} initial={start} onFrames={frames => setTyped({ preset, frames })} />}
      <TimeField label={defaults.requiresReturn ? 'Volta em' : 'Volta em (vazio não volta)'} name="returnFrame" min={first} max={last} required={defaults.requiresReturn}
        initial={defaults.requiresReturn ? at + Math.max(1, Math.floor((last - at) / 2)) : undefined} from={0} />
    </div>
    {!defaults.requiresReturn && <div className="finish-key zoom-ramp">
      <SequenceCurveField label="Ritmo do movimento" value={curve} none="O deste tipo de zoom" simple={curves.filter(name => name !== 'hold')} shapes={shapes}
        stretch={{ from: 'início', to: 'zoom', frames: ramp && ramp > 0 ? ramp : null, now: null }} onChange={setCurve} />
      <input type="hidden" name="zoomCurve" value={curve} />
    </div>}
    <fieldset className="finish-keys">
      <legend>Para onde aproxima</legend>
      <p>De 0 a 1, a partir da esquerda e do alto da imagem. 0,5 e 0,5 é o meio.</p>
      <div className="assembly-pair">
        <NumberField label="Da esquerda" name="zoomX" min={0} max={1} initial={.5} />
        <NumberField label="Do alto" name="zoomY" min={0} max={1} initial={.5} />
        <NumberField label="Largura que interessa" name="zoomWidth" min={0} max={1} initial={.3} />
        <NumberField label="Altura que interessa" name="zoomHeight" min={0} max={1} initial={.3} />
      </div>
    </fieldset>
  </>
}
