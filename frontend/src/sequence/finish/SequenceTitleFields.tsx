import { useState } from 'react'
import type { FinishCapabilities, SequenceDocument } from '../base/sequenceAssembly'
import { Keyframes, Typography } from './SequenceFinishFields'
import { titleLines } from '../base/sequenceFinishForm'

/** Title with its own time (docs/index.html#titulo-tempo-proprio): range in sequence frames, colour per line and fades. */
export default function SequenceTitleFields({ document, capabilities }: {
  document: SequenceDocument; capabilities: FinishCapabilities
}) {
  const titles = document.assembly?.titles ?? []
  const [id, setId] = useState('')
  const title = titles.find(item => item.id === id)
  return <>
    <label>Título<select name="titleId" value={id} onChange={event => setId(event.target.value)}>
      <option value="">Novo título</option>
      {titles.map(item => <option key={item.id} value={item.id}>{item.text} · quadros {item.startFrame}–{item.endFrame}</option>)}
    </select></label>
    <TitleForm key={id} title={title} duration={document.durationFrames} capabilities={capabilities} />
  </>
}

function TitleForm({ title, duration, capabilities }: {
  title?: NonNullable<NonNullable<SequenceDocument['assembly']>['titles']>[number]; duration: number; capabilities: FinishCapabilities
}) {
  const [text, setText] = useState(title?.text ?? '')
  const [colored, setColored] = useState(Boolean(title?.lineColors))
  const [start, setStart] = useState(title?.startFrame)
  const [end, setEnd] = useState(title?.endFrame)
  const style = title?.style ?? capabilities.textPresets['safe-title']
  const frame = (label: string, name: string, initial: number | undefined, min: number, max: number, onChange?: (value: number) => void) =>
    <label>{label}<input type="number" name={name} min={min} max={max} step={1} defaultValue={initial} required
      onChange={onChange && (event => onChange(event.target.valueAsNumber || 0))} /></label>
  return <>
    <label>Texto do título<textarea name="titleText" value={text} maxLength={200} required onChange={event => setText(event.target.value)} /></label>
    <div className="assembly-pair">
      {frame('Primeiro quadro na sequência', 'titleStart', title?.startFrame, 0, Math.max(0, duration - 1), setStart)}
      {frame('Quadro final exclusivo na sequência', 'titleEnd', title?.endFrame, 1, duration, setEnd)}
      {frame('Entrada suave em quadros (0 desliga)', 'titleFadeIn', title?.fadeInFrames ?? 0, 0, capabilities.maxTitleFade)}
      {frame('Saída suave em quadros (0 desliga)', 'titleFadeOut', title?.fadeOutFrames ?? 0, 0, capabilities.maxTitleFade)}
    </div>
    <p>O título fica nestes quadros da sequência e atravessa os cortes. Cada segundo tem 30 quadros.</p>
    <label className="assembly-check"><input type="checkbox" name="titleLineColors" checked={colored}
      onChange={event => setColored(event.target.checked)} /> Escolher uma cor para cada linha</label>
    {colored && <div className="assembly-pair">
      {titleLines(text).map((line, index) => <label key={index}>Cor da linha {index + 1}{line && ` · ${line}`}
        <input type="color" name="titleLineColor" defaultValue={title?.lineColors?.[index] ?? style.color} /></label>)}
    </div>}
    <Typography prefix="title" label="Tipografia do título" capabilities={capabilities} initial={style} />
    <Keyframes parameters={capabilities.timedTitle} initial={title?.keys ?? {}} capabilities={capabilities} length={Math.max(1, (end ?? 0) - (start ?? 0))}
      shapes={capabilities.motion.curves} frameLabel="Quadro no título" />
    <p>Sem quadros-chave, o título fica parado. Com eles, ele pode vir de fora da tela ou sair para fora, se cruzar a margem em até 24 quadros e parar dentro da área segura.</p>
  </>
}
