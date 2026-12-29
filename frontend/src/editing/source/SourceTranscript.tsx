import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import JobWaitReason from '../../shared/JobWaitReason'
import { formatTime } from '../../shared/projectMedia'
import type { Job, Project } from '../../shared/projectMedia'
import { useOneStop } from '../../shared/useOneStop'

export type Transcript = { language: string; wordTimestamps?: boolean; segments: { start: number; end: number; text: string }[] }
type Clock = { read: () => number; subscribe: (onChange: () => void) => () => void; seek: (seconds: number) => void }

const transcriptionStages: Record<string, string> = {
  extracting_audio: 'Separando o som', loading_model: 'Preparando a transcrição', finalizing: 'Terminando',
}

/** What is said in the recording. Each phrase takes the video to it. */
export default function SourceTranscript({ project, transcript, job, busy, source, onTranscribe, onCancel }: {
  project: Project; transcript: Transcript | null; job: Job | null; busy: boolean; source: Clock; onTranscribe: () => void; onCancel: () => void
}) {
  return <div className="transcript">
    {job && <div className="transcription-progress">
      <div><strong>{job.status === 'queued' ? 'Transcrição na fila' : transcriptionStages[job.stage ?? ''] ?? 'Transcrevendo a fala'}</strong><span>{job.progress}%</span></div>
      <progress aria-label="Progresso da transcrição" max={100} value={job.progress} />
      <JobWaitReason jobId={job.id} status={job.status} />
      {job.activityAt && <p>Último sinal às {new Date(job.activityAt).toLocaleTimeString('pt-BR')}{job.etaSeconds != null && ' · cerca de ' + formatTime(job.etaSeconds) + ' restantes'}</p>}
      <button className="danger-button" type="button" disabled={busy} onClick={onCancel}>Cancelar transcrição</button>
    </div>}
    {transcript ? <>
      <Phrases segments={transcript.segments} source={source} />
      <footer>
        <button type="button" className="mini-button" disabled={busy || !!job} onClick={onTranscribe}>Transcrever de novo</button>
        <details className="technical"><summary>Detalhes técnicos</summary>
          <p>Idioma {transcript.language?.toUpperCase()} · {transcript.segments.length} {transcript.segments.length === 1 ? 'frase' : 'frases'}{transcript.wordTimestamps ? ' · tempo de cada palavra' : ''}</p></details>
      </footer>
    </> : job ? <p>A fala aparece aqui quando a transcrição terminar.</p> : <div className="empty">
      <h3>Transcrição ainda não criada</h3><p>{project.hasAudio ? 'O ClipForge escreve a fala aqui no seu computador. Com ela, dá para cortar e legendar pelas palavras.' : 'Sem som, não há fala para escrever.'}</p>
      <button type="button" className="primary" disabled={busy || !project.hasAudio} onClick={onTranscribe}>{project.hasAudio ? 'Transcrever vídeo' : 'Vídeo sem áudio'}</button>
    </div>}
  </div>
}

function Phrases({ segments, source }: { segments: Transcript['segments']; source: Clock }) {
  const current = useSyncExternalStore(source.subscribe, () => {
    const now = source.read() + .001
    return segments.findIndex(segment => now >= segment.start && now < segment.end)
  })
  const { stop, list } = useOneStop(segments.length, current, 'ArrowUp', 'ArrowDown')
  const [copied, setCopied] = useState(-1)
  const timer = useRef(0)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  async function copy(index: number) {
    try { await navigator.clipboard.writeText(segments[index].text) } catch { return }
    setCopied(index)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setCopied(-1), 1500)
  }
  return <ol className="phrases" aria-label="Frases" {...list}>{segments.map((segment, index) => <li key={index}>
    <button type="button" className="phrase" data-stop tabIndex={index === stop ? 0 : -1} aria-current={index === current ? 'true' : undefined} onClick={() => source.seek(segment.start)}>
      <time>{formatTime(segment.start)}</time><span>{segment.text}</span></button>
    <button type="button" className="mini-button" tabIndex={index === stop ? 0 : -1} aria-label={`Copiar a frase de ${formatTime(segment.start)}`} onClick={() => void copy(index)}>{copied === index ? 'Copiado' : 'Copiar'}</button>
  </li>)}</ol>
}
