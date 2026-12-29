import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import AutomationPanel from '../clip/AutomationPanel'
import CandidateReviewPanel from '../clip/CandidateReviewPanel'
import EditingSequence from '../sequence/EditingSequence'
import { API, formatTime, request } from '../shared/projectMedia'
import type { Job, Project } from '../shared/projectMedia'
import NewCutForm from './cuts/NewCutForm'
import ProjectCuts from './cuts/ProjectCuts'
import { clipCount } from './cuts/cutNames'
import SourceTranscript from './source/SourceTranscript'
import type { Transcript } from './source/SourceTranscript'

const activeJob = (job: Job) => job.status === 'queued' || job.status === 'running'

export default function ProjectEditor({ projectId, onChanged }: { projectId: string; onChanged: () => Promise<void> }) {
  const path = '/projects/' + projectId
  const [project, setProject] = useState<Project | null>(null)
  const [transcript, setTranscript] = useState<Transcript | null>(null)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const player = useRef<HTMLVideoElement>(null)
  const previewEnd = useRef<number | null>(null)
  const [timelineDock, setTimelineDock] = useState<HTMLElement | null>(null)
  const [inspectorDock, setInspectorDock] = useState<HTMLElement | null>(null)
  const sourceSeconds = project?.durationSeconds ?? 0
  const docks = useMemo(() => ({ timeline: timelineDock, inspector: inspectorDock, sourceSeconds }), [timelineDock, inspectorDock, sourceSeconds])

  const load = useCallback(async (signal?: AbortSignal) => {
    const [next, processing] = await Promise.all([
      request<Project>(path, { signal }),
      request<{ job: Job | null }>(path + '/jobs/active', { signal }),
    ])
    const response = next.hasTranscript ? await fetch(API + path + '/transcript', { signal }) : null
    const nextTranscript = response?.ok ? await response.json() as Transcript : null
    if (signal?.aborted) return
    setProject(next)
    setJob(processing.job)
    setTranscript(nextTranscript)
    setLoadError('')
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    // Preview and processing state must correspond to the selected project.
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal).catch(reason => { if (!controller.signal.aborted) setLoadError((reason as Error).message) })
    return () => controller.abort()
  }, [load])

  useEffect(() => {
    if (!job || !activeJob(job)) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const next = await request<Job>('/jobs/' + job.id, { signal: controller.signal })
        if (controller.signal.aborted) return
        if (activeJob(next)) {
          setJob(next)
          return
        }
        if (next.status === 'failed') setError(next.errorMessage || 'O processamento falhou.')
        else setMessage(next.status === 'cancelled' ? 'Processamento cancelado.' : 'Processamento concluído.')
        // A terminal status stops polling this job. Refresh to pick up the next queued render, if any.
        await load(controller.signal)
        if (!controller.signal.aborted) await onChanged()
      } catch (reason) {
        if (!controller.signal.aborted) { setJob(null); setError((reason as Error).message) }
      }
    }, 1200)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [job, load, onChanged])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')
    try { await action() }
    catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function refresh() {
    await load()
    await onChanged()
  }

  async function cancelProcessing() {
    if (!job) return
    const updated = await request<Job>('/jobs/' + job.id + '/cancel', { method: 'POST' })
    setJob(updated)
    if (activeJob(updated)) setMessage('Cancelamento solicitado…')
    else {
      setMessage(updated.status === 'cancelled' ? 'Processamento cancelado.' : 'Processamento encerrado.')
      await refresh()
    }
  }

  function previewCandidate(start: number, end: number) {
    if (!player.current || !Number.isFinite(start) || !Number.isFinite(end) || end <= start) return
    previewEnd.current = end
    player.current.currentTime = start
    void player.current.play().catch(() => undefined)
    player.current.scrollIntoView({ block: 'center' })
  }

  function inspectSequenceSource(start: number, end: number) {
    previewCandidate(start, end)
    player.current?.focus({ preventScroll: true })
  }

  function transcribe() {
    return run(async () => {
      setJob(await request<Job>(path + '/transcribe', { method: 'POST' }))
      setMessage('Transcrição na fila.')
    })
  }

  if (!project) return loadError
    ? <p className="notice error" role="alert">{loadError}</p>
    : <p className="workspace-loading" role="status">Carregando projeto…</p>

  const clips = project.clips ?? []
  const transcriptionJob = job?.kind === 'transcribe' && activeJob(job) ? job : null
  const renderJob = job?.kind === 'render' && activeJob(job) ? job : null

  return <section className="editor-page" aria-label={'Edição de ' + project.name}>
    {(error || message) && <p className={error ? 'notice error' : 'notice'} role={error ? 'alert' : 'status'}>{error || message}</p>}
    <div className="project-summary">
      <h2>{project.name}</h2>
      <p>{project.originalCreator || project.originalFileName} · {formatTime(project.durationSeconds)} · {project.width}×{project.height} · {clipCount(clips.length)} · {project.hasTranscript ? 'Transcrição pronta' : 'Sem transcrição'}</p>
      <nav className="editor-jumps" aria-label="Etapas de edição">
        <a href="#editing-transcription">Mesa de edição</a>
        <a href="#editing-sequence">Sequência</a>
        <a href="#editing-candidates">Candidatos</a>
        <a href="#editing-cut">Novo corte</a>
        <a href="#editing-renders">Cortes</a>
      </nav>
    </div>
    <section className="edit-desk" id="editing-transcription" tabIndex={-1} aria-label="Fonte e transcrição">
      <div className="player-card">
        <div className="card-title"><span>Vídeo original</span><small>{project.width}×{project.height} · {project.videoCodec}</small></div>
        <video ref={player} controls src={API + path + '/video'} onTimeUpdate={event => {
          if (previewEnd.current !== null && event.currentTarget.currentTime >= previewEnd.current) {
            event.currentTarget.pause()
            previewEnd.current = null
          }
        }} />
      </div>
      <SourceTranscript project={project} transcript={transcript} job={transcriptionJob} busy={busy} onTranscribe={() => void transcribe()} onCancel={() => void run(cancelProcessing)} />
      {/* Filled by the sequence: the version on screen shows its timeline and the selected piece next to the video. */}
      <aside className="edit-inspector" aria-label="Trecho selecionado" ref={setInspectorDock} />
      <div className="edit-timeline" ref={setTimelineDock} />
    </section>

    <div className="editor-panels">
    <EditingSequence projectId={projectId} clips={clips} docks={docks} onInspectSource={inspectSequenceSource} />
    <div id="editing-candidates" tabIndex={-1}>
      <CandidateReviewPanel projectId={projectId} onPreview={previewCandidate} onPromoted={refresh} />
    </div>

    <NewCutForm project={project} busy={busy} run={run} onCreated={refresh} onMessage={setMessage} onError={setError} />

    <ProjectCuts project={project} segments={transcript?.segments} job={renderJob} busy={busy} onCancel={() => void run(cancelProcessing)} onRetry={clipId => void run(async () => {
      setJob(await request<Job>('/clips/' + clipId + '/render', { method: 'POST' }))
      setMessage('Render na fila.')
    })} onChanged={refresh} />
    <AutomationPanel clipIds={clips.map(clip => clip.id)} />
    </div>
  </section>
}
