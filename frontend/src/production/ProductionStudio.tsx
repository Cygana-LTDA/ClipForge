import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  listProductions, loadPendingProduction, productionPath, readProduction, readProductionPlanSource,
  storePendingProduction, verifyProductionMutation,
} from './base/productionApi'
import { ProductionApiError } from '../shared/productionMediaApi'
import type { Brief, PendingMutation, ProductionDetail, ProductionMutation, ProductionPlanSource, ProductionState } from './base/productionApi'
import { navigate } from '../shared/navigation'
import ProductionEditorialWorkspace from './editorial/ProductionEditorialWorkspace'
import NarrationVoiceTest from '../audio/narration/NarrationVoiceTest'
import ProductionNarrationPanel from '../audio/narration/ProductionNarrationPanel'
import ProductionVisualAssetsPanel from './assets/ProductionVisualAssetsPanel'
import ProductionTimelinePanel from './timeline/ProductionTimelinePanel'
import ProductionPublicationPanel from './publication/ProductionPublicationPanel'
import '../shared/ProductionStudio.css'

const emptyBrief: Brief = { title: '', audience: '', language: 'en', format: '16:9', targetDurationSeconds: 600 }
const stageLabels = {
  pending_review: 'Aguardando revisão', approved: 'Aprovado', rejected: 'Rejeitado', superseded: 'Substituído',
}
const mutationLabels = {
  create: 'criação da produção', revise: 'criação da revisão', review: 'decisão de revisão', cancel: 'cancelamento da produção',
}
const shortDate = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

function projectUrl(id: string) {
  return `${productionPath}/${id}`
}

function errorMessage(error: unknown) {
  if (error instanceof ProductionApiError) return error.message
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'A API local excedeu o tempo de resposta.'
  if (error instanceof TypeError) return 'Não foi possível acessar a API local. Verifique a conexão e tente novamente.'
  return error instanceof Error ? error.message : 'Não foi possível concluir a solicitação.'
}

function duration(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  const remainder = seconds % 60
  return [minutes ? `${minutes} min` : '', remainder ? `${remainder} s` : ''].filter(Boolean).join(' ')
}

function ProjectStatus({ project }: { project: ProductionState }) {
  return <span className="production-status" data-status={project.status === 'cancelled' ? 'cancelled' : project.stageStatus}>
    {project.status === 'cancelled' ? 'Cancelado' : stageLabels[project.stageStatus]}
  </span>
}

function BriefForm({ initial, busy, submitLabel, onSubmit, onBack }: {
  initial: Brief
  busy: boolean
  submitLabel: string
  onSubmit: (brief: Brief) => void
  onBack?: () => void
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    onSubmit({
      ...initial,
      title: String(data.get('title')),
      audience: String(data.get('audience')),
      language: data.get('language') === 'pt-BR' ? 'pt-BR' : 'en',
      targetDurationSeconds: Number(data.get('duration')),
    })
  }

  return <form className="production-form" onSubmit={submit}>
    <fieldset disabled={busy}>
      <label>Título de trabalho<input name="title" defaultValue={initial.title} maxLength={160} required /></label>
      <label>Audiência<textarea name="audience" defaultValue={initial.audience} maxLength={400} rows={3} required /></label>
      <label>Duração-alvo em segundos<input name="duration" type="number" min={1} max={86400} step={1}
        defaultValue={initial.targetDurationSeconds} required /></label>
      <label>Idioma<select name="language" defaultValue={initial.language}>
        <option value="en">Inglês</option><option value="pt-BR">Português (Brasil)</option>
      </select></label>
      <dl className="production-format"><div><dt>Formato</dt><dd>16:9</dd></div></dl>
      <div className="production-actions">
        <button className="production-button is-primary" type="submit">{submitLabel}</button>
        {onBack && <button className="production-button" type="button" onClick={onBack}>Fechar formulário</button>}
      </div>
    </fieldset>
  </form>
}

type Confirmation =
  | { operation: 'review'; projectId: string; revisionId: string; decision: 'approved' | 'rejected'; revisionNumber?: number }
  | { operation: 'cancel'; projectId: string }

function ConfirmProductionAction({ action, onClose, onConfirm }: {
  action: Confirmation
  onClose: () => void
  onConfirm: (mutation: ProductionMutation) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  const cancelling = action.operation === 'cancel'
  const approving = action.operation === 'review' && action.decision === 'approved'
  const title = cancelling ? 'Cancelar produção' : approving ? 'Aprovar revisão' : 'Rejeitar revisão'
  const revision = action.operation === 'review' && action.revisionNumber ? `da revisão ${action.revisionNumber}` : 'da revisão atual'
  const explanation = cancelling ? 'O histórico continuará disponível para consulta. A produção ficará fechada para novas operações.'
    : approving ? `Confirme a aprovação ${revision}. Essa decisão ficará registrada no histórico.`
    : `Confirme a rejeição ${revision}. Para seguir com outro briefing, salve uma nova revisão.`

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get('reason')).trim() || undefined
    dialog.current?.close()
    if (action.operation === 'cancel') onConfirm({ ...action, reason })
    else onConfirm({ operation: 'review', projectId: action.projectId, revisionId: action.revisionId, decision: action.decision, reason })
  }

  return <dialog className="production-dialog" ref={dialog} onClose={onClose} aria-labelledby="production-confirm-title">
    <form onSubmit={submit} className="production-form">
      <h2 id="production-confirm-title">{title}</h2>
      <p>{explanation}</p>
      <label>Motivo (opcional)<textarea name="reason" maxLength={1000} rows={3} /></label>
      <div className="production-actions">
        <button autoFocus className="production-button" type="button" onClick={() => dialog.current?.close()}>Voltar</button>
        <button className={approving ? 'production-button is-primary' : 'production-button is-danger'} type="submit">Confirmar {cancelling ? 'cancelamento' : approving ? 'aprovação' : 'rejeição'}</button>
      </div>
    </form>
  </dialog>
}

function ProductionLibrary({ projects, locked, onCreate }: {
  projects?: ProductionState[]
  locked: boolean
  onCreate: (brief: Brief) => void
}) {
  return <div className="production-layout">
    <section className="production-panel" aria-labelledby="production-projects-title">
      <h2 id="production-projects-title">Produções</h2>
      {projects?.length ? <ul className="production-list">
        {projects.map(project => <li key={project.id}>
          <a href={projectUrl(project.id)} className="production-project">
            <div><strong>{project.brief.title}</strong><span>Atualizada em {shortDate.format(new Date(project.updatedAt))}</span></div>
            <ProjectStatus project={project} />
          </a>
        </li>)}
      </ul> : projects && <p className="production-empty">Nenhuma produção foi criada.</p>}
    </section>
    <section className="production-panel" aria-labelledby="production-create-title">
      <h2 id="production-create-title">Nova produção</h2>
      <BriefForm initial={emptyBrief} busy={locked || !projects} submitLabel="Criar produção" onSubmit={onCreate} />
    </section>
  </div>
}

function LinkedPlan({ projectId }: { projectId: string }) {
  const [source, setSource] = useState<ProductionPlanSource | null>()
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    readProductionPlanSource(projectId, controller.signal).then(result => {
      if (!controller.signal.aborted) setSource(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(errorMessage(failure))
    })
    return () => controller.abort()
  }, [projectId, retry])

  if (source === null) return null
  if (error) return <section className="production-panel production-history" aria-label="Pauta vinculada">
    <p role="alert">Não foi possível consultar a pauta. {error}</p>
    <button className="production-button" type="button" onClick={() => { setError(''); setRetry(value => value + 1) }}>Tentar novamente</button>
  </section>
  if (!source) return <p className="production-feedback" role="status">Consultando pauta vinculada…</p>

  const { document, number } = source.revision
  return <section className="production-panel production-history production-linked-plan" aria-labelledby="production-linked-plan-title">
    <h2 id="production-linked-plan-title">Pauta vinculada</h2>
    <p><a className="production-back" href={`${productionPath}/planning/${source.planId}`}>{document.title}</a></p>
    <p>Revisão encaminhada {number} · {document.theme}</p>
    {document.script && <details><summary>Roteiro de trabalho</summary><p className="production-plan-script">{document.script}</p></details>}
    {document.materials.length > 0 && <details><summary>Materiais ({document.materials.length})</summary>
      <ul className="production-list">{document.materials.map(material => <li key={material.id} className="production-project">
        <div><strong>{material.title}</strong>
          {material.description && <span>{material.description}</span>}
          {material.reference && <span>{material.reference}</span>}
          {material.source && <span>Origem · {material.source}</span>}
          {material.license && <span>Licença · {material.license}</span>}
          {material.authorization && <span>Autorização · {material.authorization}</span>}
          {(!material.source || (!material.license && !material.authorization)) && <span>Conferir proveniência</span>}
        </div>
      </li>)}</ul>
    </details>}
  </section>
}

function ProductionWorkspace({ project, locked, mutate }: {
  project: ProductionDetail
  locked: boolean
  mutate: (mutation: ProductionMutation) => void
}) {
  const [editingRevisionId, setEditingRevisionId] = useState<string>()
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null)
  const [editorialChanges, setEditorialChanges] = useState(0)
  const [timelineChanges, setTimelineChanges] = useState(0)
  const [timelineSourceChanges, setTimelineSourceChanges] = useState(0)
  const editorialRefreshKey = `${project.currentRevisionId}:${project.stageStatus}:${project.status}`
  const mediaRefreshKey = `${editorialRefreshKey}:${editorialChanges}`
  const timelineRefreshKey = `${mediaRefreshKey}:${timelineSourceChanges}`
  const refreshTimelineSources = () => setTimelineSourceChanges(value => value + 1)
  const currentRevision = project.revisions.find(revision => revision.id === project.currentRevisionId)
  const approvedRevision = project.revisions.find(revision => revision.id === project.approvedRevisionId)
  const gate = project.pendingHumanGate
  const editing = project.capabilities.createRevision && editingRevisionId === project.currentRevisionId
  const canReview = gate !== null && project.capabilities.reviewRevision

  function review(decision: 'approved' | 'rejected') {
    if (gate && canReview) setConfirmation({
      operation: 'review', projectId: project.id, revisionId: gate.revisionId, revisionNumber: currentRevision?.number, decision,
    })
  }

  return <>
    <div className="production-layout">
      <section className="production-panel" aria-labelledby="production-brief-title">
        <div className="production-panel-heading"><h2 id="production-brief-title">Briefing</h2><ProjectStatus project={project} /></div>
        <dl className="production-facts">
          <div className="is-wide"><dt>Audiência</dt><dd>{project.brief.audience}</dd></div>
          <div><dt>Duração-alvo</dt><dd>{duration(project.brief.targetDurationSeconds)}</dd></div>
          <div><dt>Idioma e formato</dt><dd>{project.brief.language === 'pt-BR' ? 'Português (Brasil)' : 'Inglês'} · 16:9</dd></div>
          <div><dt>Revisão atual</dt><dd>{currentRevision?.number ?? '—'}</dd></div>
          <div><dt>Última aprovação</dt><dd>{approvedRevision ? `Revisão ${approvedRevision.number}` : 'Sem revisão aprovada'}</dd></div>
        </dl>
        {editing ? <section className="production-revision-form" aria-labelledby="production-revise-title">
          <h3 id="production-revise-title">Nova revisão</h3>
          <BriefForm initial={project.brief} busy={locked} submitLabel="Salvar nova revisão" onBack={() => setEditingRevisionId(undefined)}
            onSubmit={brief => mutate({ operation: 'revise', projectId: project.id, expectedRevisionId: project.currentRevisionId, brief })} />
        </section> : project.capabilities.createRevision && <button className="production-button" type="button" disabled={locked}
          onClick={() => setEditingRevisionId(project.currentRevisionId)}>Criar nova revisão</button>}
      </section>
      <section className="production-panel" aria-labelledby="production-next-title">
        <h2 id="production-next-title">Próximas ações</h2>
        {canReview && <div className="production-gate">
          <h3>Revisão humana pendente</h3>
          <p>Confira o briefing atual antes de aprovar ou rejeitar essa revisão.</p>
          <div className="production-actions">
            <button type="button" className="production-button is-primary" disabled={locked} onClick={() => review('approved')}>Aprovar revisão</button>
            <button type="button" className="production-button" disabled={locked} onClick={() => review('rejected')}>Rejeitar revisão</button>
          </div>
        </div>}
        {!canReview && <p>{project.status === 'cancelled' ? 'Produção encerrada. O histórico está disponível para consulta.'
          : project.stageStatus === 'approved' ? 'O briefing foi aprovado.'
            : 'Para enviar um briefing à revisão humana, salve uma nova revisão.'}</p>}
        {project.capabilities.cancel && <button type="button" className="production-button is-danger production-cancel" disabled={locked}
          onClick={() => setConfirmation({ operation: 'cancel', projectId: project.id })}>Cancelar produção</button>}
      </section>
    </div>
    <LinkedPlan projectId={project.id} />
    <section className="production-panel production-history" aria-labelledby="production-history-title">
      <h2 id="production-history-title">Histórico de revisões</h2>
      <ol className="production-list">
        {project.revisions.map(revision => <li key={revision.id} className="production-project">
          <div><strong>Revisão {revision.number} · {revision.brief.title}</strong>
            <span>{shortDate.format(new Date(revision.createdAt))}{revision.id === project.currentRevisionId && ' · Atual'}</span></div>
          <span className="production-status" data-status={revision.status}>{stageLabels[revision.status]}</span>
        </li>)}
      </ol>
    </section>
    <ProductionEditorialWorkspace key={project.id} projectId={project.id} disabled={locked}
      refreshKey={editorialRefreshKey} onChange={() => setEditorialChanges(value => value + 1)} />
    <ProductionNarrationPanel projectId={project.id} language={project.brief.language} refreshKey={mediaRefreshKey} disabled={locked} onTimelineSourceChange={refreshTimelineSources} />
    <ProductionVisualAssetsPanel projectId={project.id} refreshKey={mediaRefreshKey} disabled={locked} onTimelineSourceChange={refreshTimelineSources} />
    <ProductionTimelinePanel projectId={project.id} refreshKey={timelineRefreshKey} disabled={locked}
      onChange={() => setTimelineChanges(value => value + 1)} />
    <ProductionPublicationPanel projectId={project.id} refreshKey={`${timelineRefreshKey}:${timelineChanges}`} disabled={locked} />
    {confirmation && <ConfirmProductionAction action={confirmation} onClose={() => setConfirmation(null)} onConfirm={mutate} />}
  </>
}

type ScreenData = { route: null; projects: ProductionState[] } | { route: string; project: ProductionDetail }

export default function ProductionStudio({ projectId }: { projectId?: string }) {
  const route = projectId ?? null
  const [screen, setScreen] = useState<ScreenData>()
  const [reload, setReload] = useState(0)
  const [refreshing, setLoading] = useState(true)
  const [loadFailure, setLoadFailure] = useState<{ route: string | null; message: string }>()
  const [feedback, setFeedback] = useState<{ route: string | null; kind: 'error' | 'success'; message: string }>()
  const [pending, setPending] = useState(loadPendingProduction)
  const [busy, setBusy] = useState(false)
  const inFlight = useRef(false)
  const activeScreen = screen?.route === route ? screen : undefined
  const loadError = loadFailure?.route === route ? loadFailure.message : ''
  const loading = refreshing || (!activeScreen && !loadError)

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        if (route !== null && !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(route)) {
          throw new Error('O endereço desta produção é inválido.')
        }
        const next = route === null
          ? { route, projects: await listProductions(controller.signal) }
          : { route, project: await readProduction(route, controller.signal) }
        if (!controller.signal.aborted) {
          setScreen(next)
          setLoadFailure(undefined)
        }
      } catch (error) {
        if (!controller.signal.aborted) setLoadFailure({ route, message: errorMessage(error) })
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void load()
    return () => controller.abort()
  }, [route, reload])

  const project = activeScreen && 'project' in activeScreen ? activeScreen.project : undefined
  const title = project?.brief.title ?? (route === null ? 'Produção narrativa' : 'Produção')

  useEffect(() => {
    document.title = `${title} · ClipForge`
  }, [title])

  function refresh() {
    setLoading(true)
    setLoadFailure(undefined)
    setReload(value => value + 1)
  }

  async function run(command: PendingMutation) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setFeedback(undefined)
    setPending(command)
    storePendingProduction(command)
    try {
      const result = await verifyProductionMutation(command)
      const currentPath = window.location.pathname.replace(/\/$/, '')
      if (currentPath === (route ? projectUrl(route) : productionPath) && route !== result.id) {
        navigate(projectUrl(result.id))
      }
      setScreen({ route: result.id, project: result })
      setLoadFailure(undefined)
      setPending(null)
      storePendingProduction(null)
      setFeedback({ route: result.id, kind: 'success', message: 'Operação registrada e estado confirmado pela API.' })
    } catch (error) {
      if (error instanceof ProductionApiError && error.code && error.status >= 400 && error.status < 500 && error.status !== 408 && error.status !== 429) {
        setPending(null)
        storePendingProduction(null)
        refresh()
      }
      setFeedback({ route, kind: 'error', message: errorMessage(error) })
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  function mutate(mutation: ProductionMutation) {
    if (!pending) void run({ key: crypto.randomUUID(), mutation })
  }

  const locked = busy || pending !== null || loading || !!loadError

  return <div className="production-studio">
    <main className="production-main">
      {route !== null && <a className="production-back" href={productionPath}>← Todas as produções</a>}
      <div className="production-intro">
        <div><h1>{title}</h1>{route === null && <p>Crie o briefing de um vídeo original ou retome uma produção salva.</p>}</div>
        <div className="production-connection">
          <span>{loading ? 'Consultando API local…' : loadError ? 'Consulta pendente' : 'API local conectada'}</span>
          <button type="button" className="production-button" disabled={busy || loading} onClick={refresh}>Atualizar estado</button>
        </div>
      </div>
      {loading && <p className="production-feedback" role="status">Consultando {route === null ? 'produções' : 'produção'}…</p>}
      {loadError && <p className="production-feedback is-error" role="alert">{loadError}</p>}
      {feedback && feedback.route === route && <p className={`production-feedback is-${feedback.kind}`} role={feedback.kind === 'error' ? 'alert' : 'status'}>{feedback.message}</p>}
      {pending && <div className="production-feedback production-pending">
        <p role="status">{busy ? `Confirmando ${mutationLabels[pending.mutation.operation]}…`
          : `Há uma confirmação pendente para ${mutationLabels[pending.mutation.operation]}.`}</p>
        {!busy && <button className="production-button" disabled={loading} type="button" onClick={() => void run(pending)}>Retomar operação</button>}
      </div>}
      {route === null && <ProductionLibrary projects={activeScreen && 'projects' in activeScreen ? activeScreen.projects : undefined}
        locked={locked} onCreate={brief => mutate({ operation: 'create', brief })} />}
      {route === null && <NarrationVoiceTest />}
      {project && <ProductionWorkspace key={project.id} project={project} locked={locked} mutate={mutate} />}
    </main>
  </div>
}
