import { useEffect, useId, useState } from 'react'
import { formatLabel } from '../../animation/documentFormat'
import { frameFormat } from '../../shared/frameFormats'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import ToolButton from '../tools/ToolButton'
import type { ToolId } from '../tools/tools'
import TimelineLanes from './TimelineLanes'
import { useGestures } from './useGestures'
import type { Commit, Said } from './useGestures'
import { useMagnetOn } from './useMagnet'
import './timeline.css'

const nearby: ToolId[] = ['split', 'delete', 'trim-start', 'trim-end', 'insert', 'pauses', 'magnet']

/** `forms`: it shows changes that wait for «Aplicar». `saving`: the last gesture is on its way to the server. `stalled`: it did not get there. */
export type TimelineState = 'forms' | 'saving' | 'stalled'

/** The timeline of the version, with the tools used all the time beside it. */
export default function SequenceTimeline({ document, title, state, editor, music }: {
  document: SequenceDocument; title: string; state?: TimelineState; music: MusicAsset | null
  /** Absent in a version that is only seen. `transcripts`: where the words of the recording are. */
  editor?: { commit: Commit; transcripts: string }
}) {
  const id = useId()
  const desk = useDesk()
  const magnet = useMagnetOn()
  const [scale, setScale] = useState(1)
  const gestures = useGestures(document, editor?.commit)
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
    {editor && <Note said={gestures.said} />}
  </section>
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
