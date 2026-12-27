import { useCallback, useEffect, useRef, useState } from 'react'
import { isDefinitiveMediaError, productionMediaError } from '../../shared/productionMediaApi'
import {
  applyTimelineCommand, cancelTimelineJob, readTimeline, readTimelineRevision, readTimelineTemplate,
  simulateTimelineJob, timelineDocumentUrl, timelineTime, timelineVideoUrl,
} from './productionTimelineApi'
import type {
  TimelineCommand, TimelineDecision, TimelineDocument, TimelineJob, TimelineMode,
  TimelineOutput, TimelineRenderPlan, TimelineRevision, TimelineState, TimelineTemplate,
} from './productionTimelineApi'
import { useActivityArea, useEditorActivity } from '../../shared/editorActivity'
import { timelineEdits } from './timelineEdits'
import JobWaitReason from '../../shared/JobWaitReason'
import EditorActivityStatus from '../../shared/EditorActivityStatus'
import ProductionTimelineEditor from './ProductionTimelineEditor'
import '../../shared/ProductionMediaPanels.css'
import './ProductionTimelinePanel.css'

const labels = { preview: 'Prévia', final: 'Vídeo final' }
const statuses = { queued: 'Na fila', running: 'Em execução', completed: 'Concluído', failed: 'Falhou', cancelled: 'Cancelado' }
/** Name of the action in the activity record; a saved revision is recorded by its edits and only refused under this name. */
function actionName(command: TimelineCommand) {
  return command.kind === 'revision' ? 'save-revision' : command.kind === 'render' ? `render-${command.mode}`
    : command.decision === 'approved' ? 'approve-output' : 'reject-output'
}
type ReviewTarget = { output: TimelineOutput; revision: TimelineRevision; decision: TimelineDecision }
/** `activity` is fixed when the command is sent: by the time it is confirmed, the revision it changed is no longer the current one. */
type Pending = { key: string; command: TimelineCommand; activity: { commands: string[]; revisionId?: string | null } }
type Draft = TimelineTemplate & { baseRevisionId: string | null }
const active = (job: TimelineJob) => job.status === 'queued' || job.status === 'running'

function ReviewDialog({ target, onClose, onConfirm }: { target: ReviewTarget; onClose: () => void; onConfirm: (reason?: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  const approve = target.decision === 'approved'
  return <dialog ref={dialog} className="production-dialog" aria-labelledby="timeline-review-title" onClose={onClose}>
    <form className="production-form" onSubmit={event => {
      event.preventDefault()
      const reason = String(new FormData(event.currentTarget).get('reason') ?? '').trim()
      dialog.current?.close()
      onConfirm(reason || undefined)
    }}>
      <h2 id="timeline-review-title">{approve ? 'Aprovar vídeo final' : 'Rejeitar vídeo final'}</h2>
      <p>Confirme sua decisão sobre o MP4 da revisão {target.revision.number}, com {timelineTime(target.output.durationFrames)} e hash SHA-256 <code>{target.output.videoSha256}</code>.</p>
      <p>{approve ? 'A aprovação libera este arquivo para empacotamento local.' : 'Crie uma nova revisão para corrigir o vídeo.'}</p>
      <label>Motivo (opcional)<textarea name="reason" maxLength={1000} rows={3} /></label>
      <div className="production-actions">
        <button type="button" className="production-button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button type="submit" className={`production-button ${approve ? 'is-primary' : 'is-danger'}`}>{approve ? 'Confirmar aprovação do vídeo' : 'Confirmar rejeição do vídeo'}</button>
      </div>
    </form>
  </dialog>
}

function RenderJobs({ jobs, disabled, onCancel }: { jobs: TimelineJob[]; disabled: boolean; onCancel: (id: string) => void }) {
  return jobs.length > 0 && <div className="production-media-group">
    <h3>Jobs da timeline</h3>
    <ul className="production-media-list">{jobs.map(job => <li className="production-media-item" key={job.id}>
      <strong>{labels[job.mode]} · {statuses[job.status]}</strong>
      {active(job) && <>
        <label className="production-media-progress">Progresso {job.progress}% <progress max={100} value={job.progress} /></label>
        <JobWaitReason jobId={job.id} status={job.status} />
        <button type="button" className="production-button is-danger" onClick={() => onCancel(job.id)} disabled={disabled}>Cancelar {job.mode === 'final' ? 'render' : 'prévia'}</button>
      </>}
      {job.errorMessage && <p role={job.status === 'failed' ? 'alert' : undefined}>{job.errorMessage}</p>}
    </li>)}</ul>
  </div>
}

export default function ProductionTimelinePanel({ projectId, refreshKey, disabled = false, onChange }: {
  projectId: string; refreshKey?: string; disabled?: boolean; onChange?: () => void;
}) {
  const [state, setState] = useState<TimelineState>()
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ error?: boolean; text: string }>()
  const [pending, setPending] = useState<Pending>()
  const [draft, setDraft] = useState<Draft>()
  const [historical, setHistorical] = useState<TimelineRevision>()
  const [playhead, setPlayhead] = useState(0)
  const [selectedOutputId, setSelectedOutputId] = useState('')
  const [renderPlan, setRenderPlan] = useState<TimelineRenderPlan>()
  const [review, setReview] = useState<ReviewTarget>()
  const inFlight = useRef(false)
  const video = useRef<HTMLVideoElement>(null)
  const panel = useRef<HTMLElement>(null)
  const record = useEditorActivity('timeline', projectId)
  const anyActive = state?.jobs.some(active) ?? false

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setLoading(true); setLoadError('')
      try { const value = await readTimeline(projectId, controller.signal); if (!controller.signal.aborted) setState(value) }
      catch (error) { if (!controller.signal.aborted) setLoadError(productionMediaError(error)) }
      finally { if (!controller.signal.aborted) setLoading(false) }
    }
    void load()
    return () => controller.abort()
  }, [projectId, refreshKey, refresh])

  useEffect(() => {
    if (!anyActive) return
    const controller = new AbortController()
    const poll = window.setInterval(() => {
      if (!inFlight.current) void readTimeline(projectId, controller.signal).then(value => {
        if (!controller.signal.aborted && !inFlight.current) { setState(value); setLoadError('') }
      }).catch(error => { if (!controller.signal.aborted) setLoadError(productionMediaError(error)) })
    }, 1250)
    return () => { controller.abort(); window.clearInterval(poll) }
  }, [projectId, anyActive])

  const execute = useCallback(async (action: () => Promise<void>) => {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true); setNotice(undefined)
    try { await action() }
    catch (error) { setNotice({ error: true, text: productionMediaError(error) }) }
    finally { inFlight.current = false; setBusy(false) }
  }, [])

  function apply(item: Pending, retry: boolean) {
    return execute(async () => {
      setPending(item)
      try {
        const result = await applyTimelineCommand(projectId, item.command, item.key, retry)
        for (const command of item.activity.commands) record('command', command, item.activity.revisionId)
        setState(result); setPending(undefined); setRenderPlan(undefined)
        if (item.command.kind === 'revision') { setDraft(undefined); setHistorical(undefined) }
        setNotice({ text: 'Operação confirmada no histórico da timeline.' })
        if (item.command.kind === 'revision' || item.command.kind === 'review') onChange?.()
      } catch (error) {
        if (isDefinitiveMediaError(error)) {
          record('refusal', actionName(item.command), item.activity.revisionId)
          setPending(undefined); setRenderPlan(undefined); setRefresh(value => value + 1)
        }
        throw error
      }
    })
  }

  function submit(command: TimelineCommand) {
    if (!pending) void apply({ key: crypto.randomUUID(), command, activity: activityOf(command) }, false)
  }

  function activityOf(command: TimelineCommand): Pending['activity'] {
    if (command.kind !== 'revision') return {
      commands: [actionName(command)],
      revisionId: command.kind === 'render' ? command.revisionId : state?.outputs.find(output => output.id === command.outputId)?.revisionId,
    }
    const base = state?.currentRevision?.id === command.expectedRevisionId ? state.currentRevision.document : undefined
    return { commands: timelineEdits(base, command.document), revisionId: command.expectedRevisionId }
  }

  function edit(document: TimelineDocument) {
    if (!selectedTemplate) return
    setDraft({ document: { ...document, music: null }, sceneSpans: selectedTemplate.sceneSpans, baseRevisionId: draft?.baseRevisionId ?? state?.currentRevisionId ?? null })
    setRenderPlan(undefined)
  }

  function seek(frame: number) {
    setPlayhead(frame)
    if (video.current) video.current.currentTime = frame / (selectedOutput?.framesPerSecond ?? 30)
  }

  const current = state?.currentRevision
  const revision = historical ?? current
  const historyId = historical?.id ?? ''
  const selectedTemplate = draft ?? revision
  useActivityArea(panel, 'timeline', projectId, revision?.id)
  const locked = disabled || busy || loading || !!loadError || !!pending
  const compatible = !!current && !!state?.canCreateRevision && state.blockers.length === 0
  const canRender = compatible && !historical && !draft
  const canEdit = !!state?.canCreateRevision && !historical && (!!draft || compatible) && !locked
  const displayedOutputs = state?.outputs.filter(output => output.revisionId === revision?.id) ?? []
  const selectedOutput = displayedOutputs.find(output => output.id === selectedOutputId) ?? displayedOutputs.find(output => output.mode === 'preview') ?? displayedOutputs[0]
  const canReview = canRender && selectedOutput?.mode === 'final' && !selectedOutput.review
  const staleDraft = !!draft && draft.baseRevisionId !== state?.currentRevisionId

  return <section ref={panel} id="production-timeline" className="production-panel production-media-panel timeline-panel" aria-labelledby="production-timeline-heading">
    <div className="production-media-heading production-media-top">
      <h2 id="production-timeline-heading">Timeline narrativa</h2>
      <button type="button" className="production-button" disabled={loading || busy} onClick={() => setRefresh(value => value + 1)}>Atualizar timeline</button>
    </div>
    {loading && <p role="status">Consultando revisão e jobs da timeline…</p>}
    {loadError && <p className="production-feedback is-error" role="alert">{loadError}</p>}
    {notice && <p className={`production-feedback is-${notice.error ? 'error' : 'success'}`} role={notice.error ? 'alert' : 'status'}>{notice.text}</p>}
    {pending && !busy && <div className="production-actions"><button type="button" className="production-button" disabled={disabled}
      onClick={() => void apply(pending, true)}>Retomar operação da timeline</button></div>}
    {busy && <p role="status">Aguardando resposta da API local…</p>}
    {state && <>
      {!!state.blockers.length && <ul className="production-media-blocks">{state.blockers.map(text => <li key={text}>{text}</li>)}</ul>}
      <div className="production-actions timeline-actions">
        {state.canCreateRevision && <button type="button" className="production-button" disabled={locked || !!draft} onClick={() => void execute(async () => {
          const template = await readTimelineTemplate(projectId)
          setDraft({ ...template, baseRevisionId: state.currentRevisionId }); setHistorical(undefined); setRenderPlan(undefined); setPlayhead(0)
        })}>{current ? 'Carregar seleções atuais' : 'Preparar timeline'}</button>}
        {revision && <a className="production-button" href={timelineDocumentUrl(projectId, revision.id)}>Exportar documento da revisão</a>}
      </div>
      {!!state.revisions.length && <div className="production-form timeline-revision-select"><label>Revisão da timeline
        <select value={historyId} disabled={locked || !!draft} onChange={event => {
          const id = event.target.value
          void execute(async () => {
            setHistorical(id ? await readTimelineRevision(projectId, id) : undefined); setPlayhead(0); setRenderPlan(undefined)
          })
        }}><option value="">{current ? `Revisão ${current.number} · atual` : 'Sem revisão'}</option>
          {state.revisions.filter(entry => entry.id !== current?.id).map(entry => <option key={entry.id} value={entry.id}>Revisão {entry.number}</option>)}</select>
      </label></div>}
      {displayedOutputs.length > 0 && <div className="timeline-player">
        <div className="production-form"><label>Vídeo para revisar<select value={selectedOutput?.id ?? ''} onChange={event => setSelectedOutputId(event.target.value)}>
          {displayedOutputs.map(output => <option key={output.id} value={output.id}>{labels[output.mode]} · {output.width} × {output.height}</option>)}
        </select></label></div>
        {selectedOutput && <>
          <video key={selectedOutput.id} ref={video} controls preload="metadata" aria-label={`${labels[selectedOutput.mode]} da revisão ${revision?.number ?? ''}`}
            src={timelineVideoUrl(projectId, selectedOutput.id)} onLoadedMetadata={() => seek(playhead)}
            onTimeUpdate={event => setPlayhead(Math.min(selectedOutput.durationFrames - 1, Math.floor(event.currentTarget.currentTime * selectedOutput.framesPerSecond)))} />
          {draft && <p>O player mostra a última composição salva. Salve o rascunho e gere outra prévia para revisar as alterações.</p>}
          <div className="production-media-heading"><p>{labels[selectedOutput.mode]} · {timelineTime(selectedOutput.durationFrames)} · {selectedOutput.reusedScenes} cenas reutilizadas</p>
            {selectedOutput.review && <strong>{selectedOutput.review.decision === 'approved' ? 'Vídeo aprovado' : 'Vídeo rejeitado'}</strong>}</div>
          {canReview && revision && <div className="production-actions">
            <button type="button" className="production-button is-primary" disabled={locked} onClick={() => setReview({ output: selectedOutput, revision, decision: 'approved' })}>Aprovar vídeo final</button>
            <button type="button" className="production-button is-danger" disabled={locked} onClick={() => setReview({ output: selectedOutput, revision, decision: 'rejected' })}>Rejeitar vídeo final</button>
          </div>}
        </>}
      </div>}
      {selectedTemplate && <ProductionTimelineEditor key={revision?.id ?? 'draft'} document={selectedTemplate.document} sceneSpans={selectedTemplate.sceneSpans}
        musicAssets={state.musicAssets} frame={playhead} onSeek={seek} onEdit={edit} editable={canEdit} />}
      {draft && <div className="production-actions timeline-actions">
        <button type="button" className="production-button is-primary" disabled={locked || staleDraft || !canEdit}
          onClick={() => submit({ kind: 'revision', expectedRevisionId: draft.baseRevisionId, document: draft.document })}>Salvar revisão da timeline</button>
        <button type="button" className="production-button" disabled={!!pending || busy} onClick={() => { record('command', 'discard-draft', draft.baseRevisionId); setDraft(undefined) }}>Descartar rascunho</button>
        {staleDraft && <p role="alert">Outra revisão foi salva durante a edição. Descarte o rascunho para editar a revisão atual.</p>}
      </div>}
      {canRender && revision && <div className="production-media-group">
        <h3>Composição da revisão {revision.number}</h3>
        <div className="production-actions">{(['preview', 'final'] as TimelineMode[]).map(mode => <button type="button" className="production-button" key={mode}
          disabled={locked || displayedOutputs.some(output => output.mode === mode) || state.jobs.some(job => active(job) && job.mode === mode && job.revisionId === revision.id)}
          onClick={() => void execute(async () => {
            setRenderPlan(undefined)
            try { setRenderPlan(await simulateTimelineJob(projectId, revision.id, mode)) }
            catch (error) { if (isDefinitiveMediaError(error)) record('refusal', `render-${mode}`, revision.id); throw error }
          })}>
          {mode === 'preview' ? 'Planejar prévia' : 'Planejar render final'}</button>)}</div>
        {renderPlan?.revisionId === revision.id && <div className="production-gate production-media-preview">
          <p>{labels[renderPlan.mode]} da revisão {revision.number} · {renderPlan.sceneCount} cenas · {timelineTime(renderPlan.durationFrames)}</p>
          <button type="button" className="production-button is-primary" disabled={locked}
            onClick={() => submit({ kind: 'render', revisionId: revision.id, mode: renderPlan.mode })}>{renderPlan.mode === 'preview' ? 'Gerar prévia' : 'Gerar vídeo final'}</button>
        </div>}
      </div>}
      <RenderJobs jobs={state.jobs.filter(job => active(job) || job.revisionId === revision?.id)} disabled={locked} onCancel={id => void execute(async () => {
        await cancelTimelineJob(id); setState(await readTimeline(projectId)); setNotice({ text: 'Cancelamento solicitado. Confira o estado do job.' })
      })} />
      <EditorActivityStatus surface="timeline" projectId={projectId} />
    </>}
    {review && <ReviewDialog target={review} onClose={() => setReview(undefined)} onConfirm={reason => {
      submit({ kind: 'review', outputId: review.output.id, decision: review.decision, reason }); setReview(undefined)
    }} />}
  </section>
}
