import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { compactSeconds, isDefinitiveMediaError, productionMediaApi, productionMediaError } from './productionMediaApi'
import {
  cancelNarration, narrationAudio, narrationJobActive, previewNarration, readNarration, readNarrationModels, readNarrationRevision, writeNarration,
} from './productionNarrationApi'
import type {
  NarrationDecision, NarrationGeneration, NarrationJob, NarrationModel, NarrationPreview, NarrationProfile, NarrationRevision, NarrationSegment, NarrationState, PendingNarration,
} from './productionNarrationApi'
import './ProductionMediaPanels.css'

const jobLabels: Record<string, string> = {
  queued: 'Na fila', running: 'Em execução', cancelling: 'Cancelando', cancel_requested: 'Cancelamento solicitado',
  cancelled: 'Cancelado', completed: 'Concluído', failed: 'Falhou',
}
const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const decisionLabels = { approved: 'Aprovado', rejected: 'Rejeitado' }

type ReviewTarget = { revision: NarrationRevision; segment?: NarrationSegment; decision: NarrationDecision }

function NarrationReviewDialog({ target, onClose, onConfirm }: {
  target: ReviewTarget; onClose: () => void; onConfirm: (reason?: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  const approved = target.decision === 'approved'
  const title = `${approved ? 'Aprovar' : 'Rejeitar'} ${target.segment ? `trecho ${target.segment.number}` : 'narração'}`

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get('reason') ?? '').trim()
    dialog.current?.close()
    onConfirm(reason || undefined)
  }

  return <dialog ref={dialog} className="production-dialog" aria-labelledby="narration-review-title" onClose={onClose}>
    <form className="production-form" onSubmit={submit}>
      <h2 id="narration-review-title">{title}</h2>
      <p>Narração · Revisão {target.revision.number}. Confira o inglês, a pronúncia e o ritmo antes de registrar a decisão.</p>
      <label>Motivo (opcional)<textarea name="reason" rows={3} maxLength={1000} /></label>
      <div className="production-actions">
        <button type="button" className="production-button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button type="submit" className={`production-button ${approved ? 'is-primary' : 'is-danger'}`}>{approved ? 'Confirmar aprovação' : 'Confirmar rejeição'}</button>
      </div>
    </form>
  </dialog>
}

function JobStatus({ job, locked, onCancel }: { job: NarrationJob; locked: boolean; onCancel: () => void }) {
  return <div className="production-media-item">
    <div className="production-media-heading">
      <strong>{jobLabels[job.status] ?? job.status}</strong>
      <time dateTime={job.createdAt}>{dateTimeFormat.format(new Date(job.createdAt))}</time>
    </div>
    {narrationJobActive(job) && <label className="production-media-progress">Progresso <progress value={job.progress} max={100} /> {job.progress}%</label>}
    {job.errorMessage && <p role={job.status === 'failed' ? 'alert' : 'status'}>{job.errorMessage}</p>}
    {(job.status === 'queued' || job.status === 'running') && <button type="button" className="production-button is-danger" disabled={locked} onClick={onCancel}>Cancelar geração</button>}
  </div>
}

function ProfileForm({ models, disabled, onCreate }: {
  models: NarrationModel[]; disabled: boolean; onCreate: (model: NarrationModel, voice: string, speed: number, language: string) => void;
}) {
  const [selectedModelId, setSelectedModelId] = useState('')
  const [selectedVoice, setSelectedVoice] = useState('')
  const model = models.find(item => item.id === selectedModelId) ?? models[0]
  const voice = model?.voices.includes(selectedVoice) ? selectedVoice : model?.voices[0] ?? ''

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!model || !voice) return
    const values = new FormData(event.currentTarget)
    onCreate(model, voice, Number(values.get('speed')), String(values.get('language')))
  }

  return <details className="production-media-collapse">
    <summary>Criar perfil de voz</summary>
    {model ? <form className="production-form" onSubmit={submit}>
      <fieldset className="production-media-fields" disabled={disabled}>
        <label>Modelo<select value={model.id} onChange={event => setSelectedModelId(event.target.value)}>
          {models.map(item => <option key={item.id} value={item.id}>{item.id} · {item.version}</option>)}
        </select></label>
        <label>Voz<select value={voice} onChange={event => setSelectedVoice(event.target.value)}>
          {model.voices.map(item => <option key={item}>{item}</option>)}
        </select></label>
        <label>Variante de inglês<select name="language" defaultValue="en-us"><option value="en-us">Estados Unidos</option><option value="en-gb">Reino Unido</option></select></label>
        <label>Velocidade<input name="speed" type="number" required min={0.7} max={1.3} step={0.01} defaultValue={1} /></label>
        <button className="production-button" type="submit" disabled={!voice}>Salvar perfil de voz</button>
      </fieldset>
    </form> : <p>Nenhum modelo local disponível. Confira o catálogo de modelos da API.</p>}
  </details>
}

function GenerationForm({ projectId, state, disabled, onGenerate }: {
  projectId: string; state: NarrationState; disabled: boolean; onGenerate: (generation: NarrationGeneration) => void;
}) {
  const [profileChoice, setProfileChoice] = useState('')
  const [paragraphs, setParagraphs] = useState<string[]>([])
  const [preview, setPreview] = useState<{ generation: NarrationGeneration; estimate: NarrationPreview }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const controllerRef = useRef<AbortController | null>(null)
  const current = state.currentRevision
  const choices = state.profiles.slice().sort((a, b) => b.number - a.number)
  const profile = choices.find(item => item.id === profileChoice) ?? choices.find(item => item.id === current?.profileId) ?? choices[0]
  const selective = current && current.scriptRevisionId === state.scriptRevisionId && current.profileId === profile?.id
  useEffect(() => () => controllerRef.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!state.scriptRevisionId || !profile || (selective && paragraphs.length === 0)) return
    const controller = new AbortController()
    controllerRef.current?.abort()
    controllerRef.current = controller
    setError('')
    setBusy(true)
    setPreview(undefined)
    const generation: NarrationGeneration = { scriptRevisionId: state.scriptRevisionId, profileId: profile.id,
      expectedRevisionId: state.currentRevisionId, regenerateParagraphIds: selective ? paragraphs : undefined }
    try {
      const estimate = await previewNarration(projectId, generation, controller.signal)
      if (!controller.signal.aborted) setPreview({ generation, estimate })
    } catch (failure) {
      if (!controller.signal.aborted) setError(productionMediaError(failure))
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  if (!profile) return null
  return <div className="production-media-group">
    <h3>{selective ? 'Regenerar trechos' : 'Gerar narração'}</h3>
    <form className="production-form" onSubmit={event => void submit(event)}>
      <fieldset disabled={disabled || busy}>
        <label>Perfil para geração<select value={profile.id} onChange={event => {
          setProfileChoice(event.target.value); setPreview(undefined); setParagraphs([])
        }}>
          {choices.map(item => <option key={item.id} value={item.id}>Perfil {item.number} · {item.document.voice} · {item.document.speed}×</option>)}
        </select></label>
        {selective && <fieldset className="production-media-choices">
          <legend>Trechos para regenerar</legend>
          {current.segments.map(segment => <label key={segment.paragraphId}>
            <input type="checkbox" checked={paragraphs.includes(segment.paragraphId)} onChange={event => {
              setParagraphs(event.target.checked ? [...paragraphs, segment.paragraphId] : paragraphs.filter(id => id !== segment.paragraphId))
              setPreview(undefined)
            }} />
            <span>Trecho {segment.number} · {segment.text}</span>
          </label>)}
        </fieldset>}
        <button type="submit" className="production-button production-media-fit" disabled={!!selective && paragraphs.length === 0}>Pré-visualizar geração</button>
      </fieldset>
    </form>
    {busy && <p role="status">Verificando geração…</p>}
    {error && <p className="production-feedback is-error" role="alert">{error}</p>}
    {preview && <div className="production-gate production-media-preview">
      <p>{preview.estimate.paragraphCount} trechos · {preview.estimate.estimatedRenderCount} para gerar · {preview.estimate.estimatedReusedCount} para reutilizar.</p>
      <button type="button" className="production-button is-primary" disabled={disabled || busy} onClick={() => onGenerate(preview.generation)}>
        {selective ? 'Regenerar trechos selecionados' : 'Iniciar geração'}
      </button>
    </div>}
  </div>
}

function AudioClip({ url, label }: { url: string; label: string }) {
  return <audio controls preload="none" src={url} aria-label={label} />
}

function RevisionAudio({ projectId, revision, previous, profile, canReviewSegments, canApprove, canReject, disabled, onReview }: {
  projectId: string; revision: NarrationRevision; previous?: NarrationRevision; profile?: NarrationProfile;
  canReviewSegments: boolean; canApprove: boolean; canReject: boolean; disabled: boolean; onReview: (target: ReviewTarget) => void;
}) {
  const earlier = new Map(previous?.segments.map(segment => [segment.paragraphId, segment]))
  return <div className="production-media-group">
    <div className="production-media-heading">
      <h3>Narração · Revisão {revision.number}</h3>
      <span className="production-status" data-status={revision.review?.decision ?? 'pending_review'}>{revision.review ? decisionLabels[revision.review.decision] : 'Aguardando revisão'}</span>
    </div>
    <p className="production-media-metadata">{profile?.document.voice && `${profile.document.voice} · `}{compactSeconds(revision.durationMilliseconds)}
      {revision.loudnessLufs != null && ` · ${revision.loudnessLufs.toFixed(1)} LUFS`}
      {revision.truePeakDb != null && ` · pico ${revision.truePeakDb.toFixed(1)} dBTP`}</p>
    <label className="production-media-audio">Áudio da revisão atual<AudioClip url={narrationAudio(projectId, revision.id)} label={`Narração completa, revisão ${revision.number}`} /></label>
    {revision.review?.reason && <p>{revision.review.reason}</p>}
    <ol className="production-media-list">
      {revision.segments.map(segment => {
        const before = earlier.get(segment.paragraphId)
        return <li key={segment.id} className="production-media-item">
          <div className="production-media-heading"><strong>Trecho {segment.number}</strong><span className="production-status" data-status={segment.review?.decision ?? 'pending_review'}>
            {segment.review ? decisionLabels[segment.review.decision] : 'Aguardando revisão'}</span></div>
          <p lang="en">{segment.text}</p>
          <p className="production-media-metadata">{compactSeconds(segment.durationMilliseconds)}
            {segment.pauseAfterMilliseconds > 0 && ` · pausa ${compactSeconds(segment.pauseAfterMilliseconds)}`}{segment.reused && ' · áudio reutilizado'}</p>
          <div className="production-media-audio-pair">
            <label className="production-media-audio">Áudio atual<AudioClip label={`Trecho ${segment.number}, revisão atual`} url={narrationAudio(projectId, revision.id, segment.id)} /></label>
            {previous && before && <label className="production-media-audio">Revisão {previous.number}
              <AudioClip label={`Trecho ${segment.number}, revisão ${previous.number}`} url={narrationAudio(projectId, previous.id, before.id)} />
            </label>}
          </div>
          {segment.review?.reason && <p>{segment.review.reason}</p>}
          {canReviewSegments && !segment.review && <div className="production-actions production-media-spacing">
            <button type="button" className="production-button" disabled={disabled} onClick={() => onReview({ revision, segment, decision: 'approved' })}>Aprovar trecho {segment.number}</button>
            <button type="button" className="production-button is-danger" disabled={disabled} onClick={() => onReview({ revision, segment, decision: 'rejected' })}>Rejeitar trecho {segment.number}</button>
          </div>}
        </li>
      })}
    </ol>
    {(canApprove || canReject) && <div className="production-actions production-media-spacing">
      {canApprove && <button type="button" className="production-button is-primary" disabled={disabled} onClick={() => onReview({ revision, decision: 'approved' })}>Aprovar narração</button>}
      {canReject && <button type="button" className="production-button is-danger" disabled={disabled} onClick={() => onReview({ revision, decision: 'rejected' })}>Rejeitar narração</button>}
    </div>}
  </div>
}

export default function ProductionNarrationPanel({ projectId, refreshKey, disabled = false, onTimelineSourceChange }: {
  projectId: string; refreshKey?: string; disabled?: boolean; onTimelineSourceChange?: () => void;
}) {
  const [state, setState] = useState<NarrationState>()
  const [models, setModels] = useState<NarrationModel[]>([])
  const [version, setVersion] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingError, setLoadingError] = useState('')
  const [catalogError, setCatalogError] = useState('')
  const [pollError, setPollError] = useState('')
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean }>()
  const [review, setReview] = useState<ReviewTarget>()
  const [pastId, setPastId] = useState('')
  const [past, setPast] = useState<NarrationRevision>()
  const [pastError, setPastError] = useState('')
  const pastRead = useRef<AbortController | null>(null)
  const inFlight = useRef(false)
  const storageKey = `clipforge.narration.pending:${productionMediaApi}:${projectId}`
  const [pending, setPending] = useState<PendingNarration | null>(() => {
    try { return JSON.parse(sessionStorage.getItem(storageKey) ?? 'null') as PendingNarration | null }
    catch { return null }
  })

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setLoading(true)
      setLoadingError('')
      setCatalogError('')
      const [status, catalog] = await Promise.allSettled([readNarration(projectId, controller.signal), readNarrationModels(controller.signal)])
      if (controller.signal.aborted) return
      if (status.status === 'fulfilled') setState(status.value)
      else setLoadingError(productionMediaError(status.reason))
      if (catalog.status === 'fulfilled') setModels(catalog.value)
      else setCatalogError(productionMediaError(catalog.reason))
      setLoading(false)
    }
    void load()
    return () => controller.abort()
  }, [projectId, refreshKey, version])

  const activeJob = state?.jobs.find(narrationJobActive)
  const activeId = activeJob?.id
  useEffect(() => {
    if (!activeId || busy) return
    const controller = new AbortController()
    let timer: number | undefined
    async function poll() {
      try {
        const latest = await readNarration(projectId, controller.signal)
        if (!controller.signal.aborted) {
          setState(latest)
          setPollError('')
          if (latest.jobs.some(narrationJobActive)) timer = window.setTimeout(() => void poll(), 1500)
        }
      } catch (failure) {
        if (!controller.signal.aborted) {
          setPollError(productionMediaError(failure))
          timer = window.setTimeout(() => void poll(), 3500)
        }
      }
    }
    timer = window.setTimeout(() => void poll(), 1000)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [activeId, busy, projectId])
  useEffect(() => () => pastRead.current?.abort(), [])

  function storePending(operation: PendingNarration | null) {
    setPending(operation)
    try {
      if (operation) sessionStorage.setItem(storageKey, JSON.stringify(operation))
      else sessionStorage.removeItem(storageKey)
    } catch {
      // Retain the same key in memory if session storage is unavailable.
    }
  }

  async function run(operation: PendingNarration) {
    if (inFlight.current) return
    inFlight.current = true
    storePending(operation)
    setBusy(true)
    setFeedback(undefined)
    try {
      setState(await writeNarration(projectId, operation))
      onTimelineSourceChange?.()
      storePending(null)
      setFeedback({ message: 'Operação registrada e confirmada no histórico da narração.' })
    } catch (failure) {
      if (isDefinitiveMediaError(failure)) { storePending(null); setVersion(value => value + 1) }
      setFeedback({ message: productionMediaError(failure), error: true })
    } finally {
      setBusy(false)
      inFlight.current = false
    }
  }

  async function cancel(job: NarrationJob) {
    if (inFlight.current || !window.confirm('Cancelar esta geração de narração?')) return
    inFlight.current = true
    setBusy(true)
    setFeedback(undefined)
    try {
      await cancelNarration(job.id)
      setState(await readNarration(projectId))
      setFeedback({ message: 'Cancelamento solicitado. Acompanhe o estado da tarefa.' })
    } catch (failure) {
      setFeedback({ message: productionMediaError(failure), error: true })
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  async function compare(id: string) {
    pastRead.current?.abort()
    setPastId(id)
    setPast(undefined)
    setPastError('')
    if (!id) return
    const controller = new AbortController()
    pastRead.current = controller
    try {
      const revision = await readNarrationRevision(projectId, id, controller.signal)
      if (!controller.signal.aborted) setPast(revision)
    } catch (failure) {
      if (!controller.signal.aborted) setPastError(productionMediaError(failure))
    }
  }

  const locked = disabled || busy || loading || !!loadingError || pending !== null
  const revision = state?.currentRevision
  const pref = state?.profiles.find(item => item.id === revision?.profileId)
  const latestJob = state?.jobs[0]

  return <section id="production-narration" className="production-panel production-media-panel" aria-labelledby="production-narration-heading">
    <div className="production-media-heading production-media-top">
      <h2 id="production-narration-heading">Narração</h2>
      <button type="button" className="production-button" disabled={loading || busy} onClick={() => setVersion(value => value + 1)}>Atualizar narração</button>
    </div>
    {loading && <p role="status">Consultando voz, revisões e tarefas…</p>}
    {loadingError && <p role="alert" className="production-feedback is-error">{loadingError}</p>}
    {catalogError && <p role="alert" className="production-feedback is-error">Catálogo de voz. {catalogError}</p>}
    {pollError && activeJob && <p role="status">Falha ao consultar o progresso. Nova consulta em instantes. {pollError}</p>}
    {feedback && <p className={`production-feedback is-${feedback.error ? 'error' : 'success'}`} role={feedback.error ? 'alert' : 'status'}>{feedback.message}</p>}
    {pending && <div className="production-feedback production-pending">
      <p role="status">{busy ? 'Confirmando operação de narração…' : 'Há uma confirmação de narração pendente.'}</p>
      {!busy && <button type="button" className="production-button" disabled={disabled || loading} onClick={() => void run(pending)}>Retomar operação de narração</button>}
    </div>}
    {!!state?.blockers.length && <ul className="production-media-blocks">{state.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
    {state && <>
      <ProfileForm models={models} disabled={locked || !state.capabilities.canCreateProfile} onCreate={(model, voice, speed, language) => {
        if (state.scriptRevisionId) void run({ key: crypto.randomUUID(), operation: { action: 'profile', expectedScriptRevisionId: state.scriptRevisionId, modelId: model.id, voice, speed, language } })
      }} />
      <GenerationForm key={`${state.scriptRevisionId}:${state.currentRevisionId}:${latestJob?.id ?? ''}`} projectId={projectId} state={state}
        disabled={locked || !state.capabilities.canGenerate || !!activeJob} onGenerate={generation => void run({ key: crypto.randomUUID(), operation: { ...generation, action: 'generate' } })} />
      {latestJob && <div className="production-media-group">
        <h3>Tarefas de narração</h3>
        <JobStatus job={activeJob ?? latestJob} locked={disabled || busy} onCancel={() => void cancel(activeJob ?? latestJob)} />
        {state.jobs.length > 1 && <details className="production-media-collapse">
          <summary>Histórico de tarefas</summary>
          <ul className="production-media-list">{state.jobs.filter(job => job.id !== (activeJob ?? latestJob).id).map(job => <li key={job.id}>
            <JobStatus job={job} locked onCancel={() => undefined} />
          </li>)}</ul>
        </details>}
      </div>}
      {revision && <>
        {state.revisions.some(item => item.id !== revision.id) && <div className="production-form production-media-group">
          <label>Comparar com outra revisão<select value={pastId === revision.id ? '' : pastId} onChange={event => void compare(event.target.value)}>
            <option value="">Selecionar revisão</option>
            {state.revisions.slice().reverse().filter(item => item.id !== revision.id).map(item => <option key={item.id} value={item.id}>Revisão {item.number}</option>)}
          </select></label>
          {pastId && pastId !== revision.id && !past && !pastError && <p role="status">Consultando áudio histórico…</p>}
          {pastError && <p role="alert">{pastError}</p>}
        </div>}
        <RevisionAudio projectId={projectId} revision={revision} previous={past?.id === revision.id ? undefined : past} profile={pref}
          disabled={locked || !!activeJob} canReviewSegments={state.capabilities.canReviewSegments} canApprove={state.capabilities.canReview}
          canReject={state.capabilities.canReject} onReview={setReview} />
      </>}
    </>}
    {review && <NarrationReviewDialog target={review} onClose={() => setReview(undefined)} onConfirm={reason => void run({ key: crypto.randomUUID(),
      operation: { action: 'review', revisionId: review.revision.id, segmentId: review.segment?.id, decision: review.decision, reason } })} />}
  </section>
}
