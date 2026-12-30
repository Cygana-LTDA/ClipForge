import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import AutomationPanel from '../clip/AutomationPanel'
import CandidateReviewPanel from '../clip/CandidateReviewPanel'
import EditingSequence from '../sequence/EditingSequence'
import { ShelfPanel } from '../sequence/desk/DeskPanel'
import { DeskContext } from '../sequence/desk/sequenceDesk'
import { API, reasonToTell, request } from '../shared/projectMedia'
import type { Job, Project } from '../shared/projectMedia'
import NewCutForm from './cuts/NewCutForm'
import ProjectCuts from './cuts/ProjectCuts'
import DeskHeader from './desk/DeskHeader'
import EditorDesk from './desk/EditorDesk'
import { useEditorDesk } from './desk/useEditorDesk'
import SourceTranscript from './source/SourceTranscript'
import type { Transcript } from './source/SourceTranscript'
import { plainReason } from '../shared/plainReason'

const activeJob = (job: Job) => job.status === 'queued' || job.status === 'running'

export default function ProjectEditor({ projectId, picker, failure, onChanged }: {
  projectId: string; onChanged: () => Promise<void>
  /** The choice of another project, on the top of the screen. */
  picker?: ReactNode
  /** The list of the projects did not come. Without the project either, one notice is about both. */
  failure?: ReactNode
}) {
  const path = '/projects/' + projectId
  const [project, setProject] = useState<Project | null>(null)
  const [transcript, setTranscript] = useState<Transcript | null>(null)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const state = useEditorDesk(project)
  const { desk } = state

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
    void load(controller.signal).catch(reason => { if (!controller.signal.aborted) setLoadError(reasonToTell(reason)) })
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
        if (next.status === 'failed') setError(plainReason(next.errorMessage || 'O processamento falhou.'))
        else setMessage(next.status === 'cancelled' ? 'Processamento cancelado.' : 'Processamento concluído.')
        // A terminal status stops polling this job. Refresh to pick up the next queued render, if any.
        await load(controller.signal)
        if (!controller.signal.aborted) await onChanged()
      } catch (reason) {
        if (!controller.signal.aborted) { setJob(null); setError(reasonToTell(reason)) }
      }
    }, 1200)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [job, load, onChanged])

  // The news of a finished work gives its line back to the screen. An error stays until it is dealt with.
  useEffect(() => {
    if (!message) return
    const timer = window.setTimeout(() => setMessage(''), 8000)
    return () => window.clearTimeout(timer)
  }, [message])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')
    try { await action() }
    catch (reason) { setError(reasonToTell(reason)) }
    finally { setBusy(false) }
  }

  /** The API may have been closed when the page was opened. */
  async function again() {
    setLoadError('')
    await Promise.all([load().catch(reason => setLoadError(reasonToTell(reason))), onChanged()])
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

  function transcribe() {
    return run(async () => {
      setJob(await request<Job>(path + '/transcribe', { method: 'POST' }))
      setMessage('Transcrição na fila.')
    })
  }

  if (!project) return <div className="editor-desk">
    <DeskHeader state={state} picker={picker} ready={false} />
    {loadError ? <div className="notice error"><span role="alert">O projeto não abriu. {loadError}</span><button type="button" className="secondary" onClick={() => void again()}>Tentar de novo</button></div> : <p className="workspace-loading" role="status">Carregando projeto…</p>}
  </div>

  const clips = project.clips ?? []
  const transcriptionJob = job?.kind === 'transcribe' && activeJob(job) ? job : null
  const renderJob = job?.kind === 'render' && activeJob(job) ? job : null
  const { area } = desk
  const { cuts: panel } = state.place
  // The progress is on the panel of each work. Away from it, one line keeps it in sight.
  const away = transcriptionJob && (area !== 'edit' || desk.tool !== 'transcript') ? { job: transcriptionJob, name: 'Transcrevendo a fala', tool: 'transcript' }
    : renderJob && (area !== 'cuts' || panel !== 'renders') ? { job: renderJob, name: 'Gerando um corte', tool: 'renders' } : null

  return <DeskContext value={desk}>
    {failure}
    <EditorDesk project={project} state={state} picker={picker} notices={<>
      {(error || message) && <div className={error ? 'notice error' : 'notice'} role={error ? 'alert' : 'status'}>{error || message}</div>}
      {away && <div className="desk-working"><progress aria-hidden="true" max={100} value={away.job.progress} /><span>{away.name} · {away.job.status === 'queued' ? 'na fila' : `${away.job.progress}%`}</span>
        <button type="button" className="mini-button" onClick={() => desk.openTool(away.tool)}>Ver</button></div>}
    </>} cuts={<>
      <div hidden={panel !== 'renders'}>
        <ProjectCuts project={project} segments={transcript?.segments} job={renderJob} busy={busy} onCancel={() => void run(cancelProcessing)} onRetry={clipId => void run(async () => {
          setJob(await request<Job>('/clips/' + clipId + '/render', { method: 'POST' }))
          await refresh()
          setMessage('Corte na fila para gerar.')
        })} onChanged={refresh} />
      </div>
      <div id="editing-candidates" tabIndex={-1} hidden={panel !== 'candidates'}>
        <CandidateReviewPanel projectId={projectId} onPreview={desk.inspectSource} onPromoted={refresh} />
      </div>
      <div hidden={panel !== 'new-cut'}>
        <NewCutForm project={project} busy={busy} run={run} onCreated={refresh} onMessage={setMessage} onError={setError} />
      </div>
      <div id="editing-metrics" tabIndex={-1} hidden={panel !== 'metrics'}><AutomationPanel clipIds={clips.map(clip => clip.id)} /></div>
    </>} />
    <ShelfPanel tool="transcript">
      <SourceTranscript project={project} transcript={transcript} job={transcriptionJob} busy={busy} onTranscribe={() => void transcribe()} onCancel={() => void run(cancelProcessing)} source={desk.source} />
    </ShelfPanel>
    <EditingSequence projectId={projectId} clips={clips} codec={project.videoCodec} />
  </DeskContext>
}
