import JobWaitReason from '../../shared/JobWaitReason'
import { formatTime } from '../../shared/projectMedia'
import type { Job, Project } from '../../shared/projectMedia'

export type Transcript = { language: string; wordTimestamps?: boolean; segments: { start: number; end: number; text: string }[] }

const transcriptionStages: Record<string, string> = {
  extracting_audio: 'Extraindo áudio', loading_model: 'Carregando modelo Whisper', finalizing: 'Finalizando arquivos',
}

export default function SourceTranscript({ project, transcript, job: transcriptionJob, busy, onTranscribe: transcribe, onCancel }: {
  project: Project; transcript: Transcript | null; job: Job | null; busy: boolean; onTranscribe: () => void; onCancel: () => void
}) {
  return <div className="transcript-card">
  <div className="card-title"><span>Transcrição</span>{transcript && <div className="transcript-tools">
    <small>{transcript.language?.toUpperCase()} · {transcript.segments.length} segmentos{transcript.wordTimestamps ? ' · palavras sincronizadas' : ''}</small>
    <button type="button" className="mini-button" disabled={busy || !!transcriptionJob} onClick={transcribe}>Retranscrever</button>
  </div>}</div>
  {transcriptionJob && <div className="transcription-progress">
    <div><strong>{transcriptionJob.status === 'queued' ? 'Transcrição na fila' : transcriptionStages[transcriptionJob.stage ?? ''] ?? 'Transcrevendo áudio'}</strong><span>{transcriptionJob.progress}%</span></div>
    <progress aria-label="Progresso da transcrição" max={100} value={transcriptionJob.progress} />
    <JobWaitReason jobId={transcriptionJob.id} status={transcriptionJob.status} />
    {transcriptionJob.activityAt && <p>Último sinal às {new Date(transcriptionJob.activityAt).toLocaleTimeString('pt-BR')}{transcriptionJob.etaSeconds != null && ' · cerca de ' + formatTime(transcriptionJob.etaSeconds) + ' restantes'}</p>}
    <button className="danger-button" type="button" disabled={busy} onClick={() => onCancel()}>Cancelar transcrição</button>
  </div>}
  {transcript ? <div className="segments">{transcript.segments.map((segment, index) => <button type="button" key={index} onClick={() => void navigator.clipboard.writeText(segment.text)}>
    <time>{formatTime(segment.start)}</time><span>{segment.text}</span>
  </button>)}</div> : transcriptionJob ? <p className="transcription-waiting">A transcrição aparecerá quando o processamento terminar.</p> : <div className="empty">
    <h3>Transcrição ainda não criada</h3><p>O ClipForge transcreve localmente com Whisper.</p>
    <button type="button" className="primary" disabled={busy || !project.hasAudio} onClick={transcribe}>{project.hasAudio ? 'Transcrever vídeo' : 'Vídeo sem áudio'}</button>
  </div>}
</div>
}
