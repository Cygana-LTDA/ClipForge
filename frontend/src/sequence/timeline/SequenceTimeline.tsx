import { useEffect, useId, useState } from 'react'
import { formatLabel } from '../../animation/documentFormat'
import JobWaitReason from '../../shared/JobWaitReason'
import { frameFormat } from '../../shared/frameFormats'
import { overlayStage } from '../base/overlayJob'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import ToolButton from '../tools/ToolButton'
import type { ToolId } from '../tools/tools'
import TimelineLanes from './TimelineLanes'
import { useGestures } from './useGestures'
import type { Said, TimelineEditor } from './useGestures'
import { useMagnetOn } from './useMagnet'
import type { Resizing } from './useResizing'
import './timeline.css'

const nearby: ToolId[] = ['split', 'delete', 'trim-start', 'trim-end', 'insert', 'pauses', 'magnet']

/** `forms`: it shows changes that wait for «Aplicar». `saving`: the last gesture is on its way to the server. `stalled`: it did not get there. */
export type TimelineState = 'forms' | 'saving' | 'stalled'

/** The timeline of the version, with the tools used all the time beside it. */
export default function SequenceTimeline({ document, title, state, editor, music }: {
  document: SequenceDocument; title: string; state?: TimelineState; music: MusicAsset | null
  /** Absent in a version that is only seen. `transcripts`: where the words of the recording are. */
  editor?: TimelineEditor & { transcripts: string }
}) {
  const id = useId()
  const desk = useDesk()
  const magnet = useMagnetOn()
  const [scale, setScale] = useState(1)
  const gestures = useGestures(document, editor, music?.media.samples)
  const empty = !document.segments.length
  return <section className="sequence-timeline" aria-labelledby={id}>
    <header className="timeline-bar">
      {editor && nearby.map(tool => <ToolButton key={tool} id={tool} pressed={tool === 'magnet' ? magnet : tool === 'insert' ? desk.tool === tool : undefined}
        disabled={empty && tool !== 'insert'} onClick={() => desk.openTool(tool)} />)}
      <h3 id={id}><span>{title}</span><small>{state === 'forms' ? 'Como vai ficar · ainda não gravado' : `${formatLabel(frameFormat(document.format))} · ${clockText(document.durationFrames)}`}</small>
        {state === 'saving' && <small className="timeline-saving">Gravando…</small>}{state === 'stalled' && <small className="timeline-stalled">Sem gravar</small>}</h3>
      <label className="timeline-scale">Ampliar<input type="range" min={1} max={12} step={.5} value={scale} onChange={event => setScale(Number(event.target.value))} /></label>
    </header>
    {empty ? <p className="timeline-empty">Nada nesta montagem. Use «Inserir» para trazer a gravação de volta.</p>
      : <TimelineLanes document={document} scale={scale} music={music} gestures={editor ? gestures : null} transcripts={editor?.transcripts} />}
    {gestures.resizing.all.map(item => <Preparing key={item.id} item={item} onCancel={() => gestures.resizing.cancel(item.id)} />)}
    {editor && <Note said={gestures.said} />}
  </section>
}

/** The animation that waits for its picture in the new size. The version changes when it is ready, and until then this is the only sign of it. */
function Preparing({ item: { name, status, ready }, onCancel }: { item: Resizing; onCancel: () => void }) {
  const progress = ready ? 100 : status?.job.progress ?? 0
  return <div className="timeline-preparing">
    <p role="status"><strong>{name}</strong> {status ? overlayStage(status) : 'pedindo o preparo'}</p>
    <progress max={100} value={progress} aria-label="Preparo da animação" /><span>{progress}%</span>
    {status && <JobWaitReason jobId={status.job.id} status={status.job.status} />}
    <button type="button" className="mini-button" disabled={ready} onClick={onCancel}>Cancelar</button>
  </div>
}

/** What a gesture did, for who does not see the timeline, and in sight only why one was not done. */
function Note({ said }: { said: Said }) {
  const [over, setOver] = useState(0)
  useEffect(() => {
    if (!said.bad) return
    const timer = window.setTimeout(() => setOver(said.turn), 6000)
    return () => window.clearTimeout(timer)
  }, [said])
  return <p role="status" className={said.bad && over !== said.turn ? 'timeline-note' : 'visually-hidden'}>{said.text}</p>
}
