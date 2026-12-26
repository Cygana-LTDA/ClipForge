import { useEffect, useRef, useState } from 'react'
import type { SegmentWork, WorkMode } from './useSegmentWork'

const doing: Record<WorkMode, string> = { 'mask-follow': 'Seguindo o rosto', 'person-mask': 'Recortando a pessoa' }

/** A reading that is waiting or running, with the way to stop it, or why it did not finish. Nothing when there is nothing to say of this one. */
export default function ColorWork({ mode, work: { work, failure, cancel } }: { mode: WorkMode; work: SegmentWork }) {
  if (work?.mode === mode) return <Running text={work.text} progress={work.progress} since={work.since} title={doing[mode]} onCancel={cancel} />
  return failure?.mode === mode ? <p className="color-bad" role="alert">{failure.text}</p> : null
}

function Running({ title, text, progress, since, onCancel }: { title: string; text: string; progress: number; since: number; onCancel: () => void }) {
  const [now, setNow] = useState(since)
  const box = useRef<HTMLDivElement>(null)
  // It may enter below what the panel shows, and then nothing would seem to have happened.
  useEffect(() => { box.current?.scrollIntoView({ block: 'nearest' }) }, [])
  useEffect(() => {
    const clock = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(clock)
  }, [])
  return <div className="color-running" ref={box}>
    <p role="status">{title}: {text.toLowerCase()}</p>
    <progress aria-label={title} max={100} {...(progress > 0 && { value: progress })} />
    <div className="color-row"><button type="button" className="secondary" onClick={onCancel}>Cancelar</button><p className="color-note">{Math.max(0, Math.round((now - since) / 1000))} s. Você pode continuar mexendo na cor.</p></div>
  </div>
}
