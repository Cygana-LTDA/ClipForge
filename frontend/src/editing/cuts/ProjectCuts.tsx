import { Fragment, useState } from 'react'
import ClipEditor from '../../clip/ClipEditor'
import JobWaitReason from '../../shared/JobWaitReason'
import { API, formatTime } from '../../shared/projectMedia'
import type { Job, Project } from '../../shared/projectMedia'
import { captionStyles, clipCount, clipStatuses } from './cutNames'
import { plainReason } from '../../shared/plainReason'

export default function ProjectCuts({ project, segments, job: renderJob, busy, onCancel, onRetry, onChanged: refresh }: {
  project: Project; segments?: { start: number; end: number; text: string }[]; job: Job | null; busy: boolean
  onCancel: () => void; onRetry: (clipId: string) => void; onChanged: () => Promise<void>
}) {
  const [editingClipId, setEditingClipId] = useState('')
  const clips = project.clips ?? []
  return <section className="clips-section" id="editing-renders" tabIndex={-1} aria-labelledby="editing-renders-title">
    <div className="heading-row"><h2 id="editing-renders-title">Cortes do projeto</h2><span>{clipCount(clips.length)}</span></div>
    {renderJob && <div className="render-feedback">
      <div><span role="status">{renderJob.status === 'queued' ? 'Corte na fila' : 'Gerando o corte'} · {renderJob.progress}%</span>
        <button className="danger-button" type="button" disabled={busy} onClick={() => onCancel()}>Cancelar</button></div>
      <progress aria-label="Progresso do render" max={100} value={renderJob.progress} />
      <JobWaitReason jobId={renderJob.id} status={renderJob.status} />
    </div>}
    <div className="clips-grid">
      {clips.map(clip => <Fragment key={clip.id}>
        <article className="card clip">
          {clip.hasOutput ? <video controls src={API + '/clips/' + clip.id + '/preview'} /> : <div className="clip-placeholder"><span>9:16</span></div>}
          <div className="clip-body">
            <span className={'status ' + clip.status}>{clipStatuses[clip.status] ?? clip.status}</span>
            <h3>#{String(clip.sequenceNumber).padStart(2, '0')} · {clip.title}</h3>
            <p>{clip.description}</p>
            <p>{formatTime(clip.startSeconds)} — {formatTime(clip.endSeconds)} · {clip.subtitlesEnabled ? 'legendas ' + (captionStyles[clip.captionStyle] || clip.captionStyle) : 'sem legenda'}</p>
            {clip.errorMessage && <p className="clip-error">{plainReason(clip.errorMessage)}</p>}
            <div className="clip-actions">
              <button type="button" className="mini-button" aria-expanded={editingClipId === clip.id} onClick={() => setEditingClipId(editingClipId === clip.id ? '' : clip.id)}>
                {editingClipId === clip.id ? 'Fechar editor' : 'Editar'}
              </button>
              {clip.hasOutput ? <a className="primary button-link" href={API + '/clips/' + clip.id + '/download'} download>Baixar</a>
                : clip.status === 'queued' || clip.status === 'rendering' ? <span className="render-pending">Sendo gerado</span>
                  : <button type="button" className="secondary" disabled={busy} onClick={() => onRetry(clip.id)}>{clip.status === 'draft' ? 'Gerar o corte' : 'Tentar novamente'}</button>}
            </div>
          </div>
        </article>
        {editingClipId === clip.id && <ClipEditor clipId={clip.id} projectId={project.id}
          projectDuration={project.durationSeconds} title={clip.title} number={clip.sequenceNumber} segments={segments} hasAudio={project.hasAudio} onChanged={refresh} />}
      </Fragment>)}
      {!clips.length && <p className="empty-clips">Nenhum corte ainda. Comece por «Novo corte» ou «Sugestões de cortes».</p>}
    </div>
  </section>
}
