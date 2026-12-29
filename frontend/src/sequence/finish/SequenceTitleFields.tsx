import { useState } from 'react'
import type { FinishCapabilities, SequenceDocument, TimedTitle } from '../base/sequenceAssembly'
import { TimeField } from '../base/SequenceTimeFields'
import { spanText } from '../base/sequenceTime'
import { suggestedLength, useMarker } from '../base/usePlayhead'
import { titleLines } from '../base/sequenceFinishForm'
import Keyframes from './Keyframes'
import Typography from './Typography'

/** Title with its own time (docs/index.html#titulo-tempo-proprio): when it is on the screen, colour per line and fades. */
export default function SequenceTitleFields({ document, capabilities, chosen }: {
  document: SequenceDocument; capabilities: FinishCapabilities
  /** The title chosen on the timeline. */
  chosen?: string
}) {
  const titles = document.assembly?.titles ?? []
  const [id, setId] = useState(titles.some(item => item.id === chosen) ? chosen! : '')
  // A new one has its name from the start: each change of it is saved over the one before.
  const [fresh, setFresh] = useState(() => crypto.randomUUID())
  const made = !id && titles.some(item => item.id === fresh)
  return <>
    {titles.length > 0 && <label>Título<select value={made ? fresh : id} onChange={event => { setId(event.target.value); setFresh(crypto.randomUUID()) }}>
      <option value="">Novo título</option>
      {titles.map(item => <option key={item.id} value={item.id}>{item.text} · {spanText(item.startFrame, item.endFrame)}</option>)}
    </select></label>}
    <input type="hidden" name="titleId" value={id || fresh} />
    <TitleForm key={id || fresh} title={titles.find(item => item.id === id)} duration={document.durationFrames} capabilities={capabilities} />
  </>
}

function TitleForm({ title, duration, capabilities }: { title?: TimedTitle; duration: number; capabilities: FinishCapabilities }) {
  const [text, setText] = useState(title?.text ?? '')
  const [colored, setColored] = useState(Boolean(title?.lineColors))
  const marker = useMarker(0, duration - 1, 0)
  const [start, setStart] = useState<number | undefined>(title?.startFrame ?? marker)
  const [end, setEnd] = useState<number | undefined>(title?.endFrame ?? Math.min(duration, marker + suggestedLength))
  const style = title?.style ?? capabilities.textPresets['safe-title']
  return <>
    <label>Texto<textarea name="titleText" value={text} maxLength={200} required onChange={event => setText(event.target.value)} /></label>
    <div className="assembly-pair">
      <TimeField label="Entra em" name="titleStart" initial={start} max={Math.max(0, duration - 1)} from={0} onFrames={setStart} />
      <TimeField label="Sai em" name="titleEnd" initial={end} min={1} max={duration} from={0} onFrames={setEnd} />
      <TimeField label="Aparece suave em" name="titleFadeIn" initial={title?.fadeInFrames ?? 0} max={capabilities.maxTitleFade} />
      <TimeField label="Some suave em" name="titleFadeOut" initial={title?.fadeOutFrames ?? 0} max={capabilities.maxTitleFade} />
    </div>
    <p>O título não depende dos cortes: fica na tela do começo ao fim que você marcar.</p>
    <label className="assembly-check"><input type="checkbox" name="titleLineColors" checked={colored}
      onChange={event => setColored(event.target.checked)} /> Uma cor para cada linha</label>
    {colored && <div className="assembly-pair">
      {titleLines(text).map((line, index) => <label key={index}>Linha {index + 1}{line && ` · ${line}`}
        <input type="color" name="titleLineColor" defaultValue={title?.lineColors?.[index] ?? style.color} /></label>)}
    </div>}
    <Typography prefix="title" label="Letra do título" capabilities={capabilities} initial={style} />
    <Keyframes parameters={capabilities.timedTitle} initial={title?.keys ?? {}} capabilities={capabilities} length={Math.max(1, (end ?? 0) - (start ?? 0))}
      shapes={capabilities.motion.curves} />
    <p>Sem pontos, o título fica parado. Com eles, ele pode vir de fora da tela ou sair dela, se passar pela margem em até 0,8 s e parar dentro da área segura.</p>
  </>
}
