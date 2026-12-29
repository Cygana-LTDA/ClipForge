import { useId, useState } from 'react'
import { formatLabel } from '../../animation/documentFormat'
import { frameFormat } from '../../shared/frameFormats'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import ToolButton from '../tools/ToolButton'
import type { ToolId } from '../tools/tools'
import TimelineLanes from './TimelineLanes'
import './timeline.css'

const nearby: ToolId[] = ['split', 'delete', 'trim', 'move', 'insert', 'pauses']

/** The timeline of the version, with the tools used all the time beside it. `proposed` tells that it shows changes nobody saved yet. */
export default function SequenceTimeline({ document, title, proposed, editable, music }: {
  document: SequenceDocument; title: string; proposed: boolean; editable: boolean; music: MusicAsset | null
}) {
  const id = useId()
  const desk = useDesk()
  const [scale, setScale] = useState(1)
  const empty = !document.segments.length
  return <section className="sequence-timeline" aria-labelledby={id}>
    <header className="timeline-bar">
      {editable && nearby.map(tool => <ToolButton key={tool} id={tool} pressed={desk.tool === tool} disabled={empty && tool !== 'insert'} onClick={() => desk.openTool(tool)} />)}
      <h3 id={id}><span>{title}</span><small>{proposed ? 'Como vai ficar · ainda não gravado' : `${formatLabel(frameFormat(document.format))} · ${clockText(document.durationFrames)}`}</small></h3>
      <label className="timeline-scale">Ampliar<input type="range" min={1} max={12} step={.5} value={scale} onChange={event => setScale(Number(event.target.value))} /></label>
    </header>
    {empty ? <p className="timeline-empty">Nada nesta montagem. Use «Inserir» para trazer a gravação de volta.</p> : <TimelineLanes document={document} scale={scale} music={music} />}
  </section>
}
