import { useEffect, useRef, useState } from 'react'
import type { DragEvent, FormEvent } from 'react'
import { readOpportunity } from '../opportunities/opportunityApi'
import type { Opportunity } from '../opportunities/opportunityApi'
import PlanningFeedback from './PlanningFeedback'
import PlanningSuggestions from './PlanningSuggestions'
import { radarIdeaDraft } from './planningRadarDraft'
import VideoPlanWorkspace from './VideoPlanWorkspace'
import { usePlanningWrite } from './usePlanningWrite'
import {
  listPlans, planningError, planPath, planStatusLabels, readPlan,
} from './videoPlanningApi'
import type { DraftStatus, PlanDocument, PlanDetail, PlanFilters, PlanStatus, PlanSummary } from './videoPlanningApi'
import '../shared/ProductionStudio.css'
import './VideoPlanningStudio.css'
import { navigate } from '../shared/navigation'

const states = Object.keys(planStatusLabels) as PlanStatus[]
const emptyFilters: PlanFilters = { q: '', status: '', series: '', targetFrom: '', targetTo: '' }

function moveTargets(plan: PlanSummary): DraftStatus[] {
  const options: DraftStatus[] = plan.productionProjectId ? ['planning', 'archived'] : ['idea', 'planning', 'ready_for_review', 'archived']
  return options.filter(option => option !== plan.status && !(plan.status === 'in_production' && option === 'planning'))
}

function moveDestination(plan: PlanSummary, state: DraftStatus): PlanStatus {
  return plan.productionProjectId && state === 'planning' ? 'in_production' : state
}

function PlanCard({ plan, disabled, onMove, onDragStart, onDragEnd }: {
  plan: PlanSummary
  disabled: boolean
  onMove: (plan: PlanSummary, target: DraftStatus) => void
  onDragStart: (event: DragEvent<HTMLAnchorElement>, plan: PlanSummary) => void
  onDragEnd: () => void
}) {
  const [target, setTarget] = useState<DraftStatus | ''>('')
  const targets = moveTargets(plan)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (target) onMove(plan, target)
  }

  return <li className="planning-card">
    <a className="planning-card-link" href={planPath(plan.id)} draggable={!disabled} onDragStart={event => onDragStart(event, plan)} onDragEnd={onDragEnd}>
      <strong>{plan.title}</strong><span>{plan.theme}</span>
    </a>
    <div className="planning-card-meta">
      {plan.series && <span>{plan.series}</span>}
      {plan.targetDate && <time dateTime={plan.targetDate}>{plan.targetDate.split('-').reverse().join('/')}</time>}
      {plan.priority === 'high' && <span className="planning-priority">Prioridade alta</span>}
      {plan.priority === 'low' && <span>Prioridade baixa</span>}
    </div>
    <details className="planning-card-move">
      <summary aria-label={`Mover pauta ${plan.title}`}>Mover pauta</summary>
      <form className="production-form" onSubmit={submit}>
        <label>Nova coluna<select value={target} disabled={disabled} onChange={event => setTarget(event.target.value as DraftStatus | '')}>
          <option value="">Selecionar estado</option>
          {targets.map(state => <option key={state} value={state}>{planStatusLabels[moveDestination(plan, state)]}</option>)}
        </select></label>
        <button className="production-button" type="submit" disabled={disabled || !target}>Confirmar mudança</button>
      </form>
    </details>
  </li>
}

function PlanBoard() {
  const [filters, setFilters] = useState<PlanFilters>(emptyFilters)
  const [plans, setPlans] = useState<PlanSummary[]>()
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [moveError, setMoveError] = useState('')
  const [keepingRevision, setKeepingRevision] = useState(false)
  const moving = useRef(false)
  const [success, setSuccess] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [dragged, setDragged] = useState<PlanSummary>()
  const [over, setOver] = useState<PlanStatus>()
  const opportunityId = new URLSearchParams(window.location.search).get('opportunityId')
  const [opportunity, setOpportunity] = useState<Opportunity>()
  const [opportunityError, setOpportunityError] = useState('')
  const [creatingTheme, setCreatingTheme] = useState('')
  const [creatingTitle, setCreatingTitle] = useState('')
  const [radarDraft, setRadarDraft] = useState<Partial<PlanDocument>>()
  const createSection = useRef<HTMLElement>(null)
  const typedTheme = useRef(false)
  const pickedSuggestion = useRef(false)
  const write = usePlanningWrite()

  useEffect(() => {
    if (!opportunityId) return
    const controller = new AbortController()
    void readOpportunity(opportunityId, controller.signal).then(({ opportunity: result }) => {
      if (!controller.signal.aborted && !pickedSuggestion.current) {
        setOpportunity(result)
        if (!typedTheme.current) setCreatingTheme(result.term)
      }
    }).catch(() => {
      if (!controller.signal.aborted && !pickedSuggestion.current) setOpportunityError('A oportunidade indicada não foi encontrada. Você pode criar uma pauta manual.')
    })
    return () => controller.abort()
  }, [opportunityId])

  useEffect(() => {
    const controller = new AbortController()
    void listPlans(filters, controller.signal).then(result => {
      if (!controller.signal.aborted) setPlans(result)
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setLoadError(planningError(error))
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [filters, refresh])

  function reload() {
    setLoading(true)
    setLoadError('')
    setRefresh(value => value + 1)
  }

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    setFilters({
      q: String(values.get('q')), status: String(values.get('status')) as PlanFilters['status'],
      series: String(values.get('series')), targetFrom: String(values.get('targetFrom')), targetTo: String(values.get('targetTo')),
    })
    setLoading(true)
    setLoadError('')
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const from = window.location.href
    setSuccess('')
    void write.submit({ action: 'create', document: { ...radarDraft, title: String(values.get('title')), theme: String(values.get('theme')), opportunityId: opportunity?.id } })
      .then(result => { if (result) navigate(planPath(result.id), from) })
  }

  function showMove(result: PlanDetail) {
    setSuccess(`${result.title} · ${planStatusLabels[result.status]}. Mudança confirmada na revisão ${result.currentRevision.number}.`)
  }

  async function move(plan: PlanSummary, target: DraftStatus) {
    if (moving.current || write.locked) return
    moving.current = true
    setKeepingRevision(true)
    setMoveError('')
    setSuccess('')
    try {
      const current = await readPlan(plan.id)
      if (plan.currentRevisionId !== current.currentRevisionId) {
        setMoveError('A pauta recebeu outra revisão. Confira o quadro atualizado e tente de novo.')
      } else {
        const result = await write.submit({ action: 'revise', planId: plan.id, expectedRevisionId: current.currentRevisionId,
          document: { ...current.currentRevision.document, status: target } })
        if (result) showMove(result)
      }
    } catch (error) {
      setMoveError(planningError(error))
    } finally {
      moving.current = false
      setKeepingRevision(false)
      reload()
    }
  }

  async function retry() {
    const action = write.pending?.command.action
    const from = window.location.href
    const result = await write.retry()
    if (result && action === 'create') navigate(planPath(result.id), from)
    else if (result) { showMove(result); reload() }
  }

  function startDrag(event: DragEvent<HTMLAnchorElement>, plan: PlanSummary) {
    if (locked || loading) { event.preventDefault(); return }
    event.dataTransfer.setData('text/plain', plan.id)
    event.dataTransfer.effectAllowed = 'move'
    setDragged(plan)
  }

  function resetDrag() {
    setDragged(undefined)
    setOver(undefined)
  }

  const columns = filters.status ? states.filter(state => state === filters.status) : states
  const locked = write.locked || keepingRevision

  return <>
    <header className="production-intro planning-board-intro">
      <div><h1>Planejamento</h1><p>Organize pautas, roteiros e materiais para os próximos vídeos.</p></div>
      <a className="production-button is-primary" href="#nova-pauta">Nova pauta</a>
    </header>

    <form className="production-panel production-form planning-filters" role="search" aria-label="Filtrar pautas" onSubmit={filter}>
      <label>Buscar pautas<input type="search" name="q" placeholder="Título, tema ou ID" maxLength={400} /></label>
      <label>Estado<select name="status"><option value="">Todos os estados</option>
        {states.map(state => <option key={state} value={state}>{planStatusLabels[state]}</option>)}
      </select></label>
      <label>Série<input name="series" maxLength={120} /></label>
      <label>Data-alvo de<input name="targetFrom" type="date" /></label>
      <label>Data-alvo até<input name="targetTo" type="date" /></label>
      <div className="production-actions planning-filter-actions">
        <button className="production-button is-primary" type="submit">Filtrar</button>
        <button className="production-button" type="reset" onClick={() => { setFilters({ ...emptyFilters }); setLoading(true); setLoadError('') }}>Limpar</button>
      </div>
    </form>

    <PlanningFeedback {...write} retry={() => void retry()} />
    {moveError && <p className="production-feedback is-error" role="alert">{moveError}</p>}
    {loadError && <div className="production-feedback is-error production-pending"><p role="alert">{loadError}</p>
      <button className="production-button" type="button" onClick={reload}>Recarregar quadro</button>
    </div>}
    {success && <p className="production-feedback is-success" role="status">{success}</p>}
    {loading && <p className="production-feedback" role="status">Consultando pautas…</p>}
    {keepingRevision && !write.busy && <p className="production-feedback" role="status">Conferindo revisão da pauta…</p>}

    <section className="planning-board" aria-label="Quadro de pautas" aria-busy={loading} tabIndex={0}>
      {columns.map(state => {
        const items = plans?.filter(plan => plan.status === state) ?? []
        const destination = dragged && moveTargets(dragged).find(target => moveDestination(dragged, target) === state)
        return <section className="planning-column" data-state={state} data-drop-target={destination && over === state ? 'active' : undefined}
          key={state} aria-labelledby={`planning-state-${state}`} onDragOver={event => {
            if (!destination) return
            event.preventDefault()
            event.dataTransfer.dropEffect = 'move'
            if (over !== state) setOver(state)
          }} onDragLeave={event => {
            if (over === state && !event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(undefined)
          }} onDrop={event => {
            event.preventDefault()
            if (dragged && destination && event.dataTransfer.getData('text/plain') === dragged.id) void move(dragged, destination)
            resetDrag()
          }}>
          <h2 id={`planning-state-${state}`}>{planStatusLabels[state]} <span aria-label={`${items.length} pautas`}>{items.length}</span></h2>
          {items.length ? <ul className="planning-cards">
            {items.map(plan => <PlanCard key={`${plan.id}:${plan.currentRevisionId}`} plan={plan} disabled={locked || loading}
              onMove={(item, target) => void move(item, target)} onDragStart={startDrag} onDragEnd={resetDrag} />)}
          </ul> : <p className="planning-column-empty">{loading ? 'Consultando…' : 'Nenhuma pauta'}</p>}
        </section>
      })}
    </section>

    <PlanningSuggestions disabled={locked} onOpportunity={item => {
      pickedSuggestion.current = true; setOpportunityError('')
      setRadarDraft(undefined); setOpportunity(item); typedTheme.current = true
      setCreatingTitle(item.term.slice(0, 160)); setCreatingTheme(item.term)
      createSection.current?.focus()
    }} onRadar={entry => {
      pickedSuggestion.current = true; setOpportunityError('')
      const draft = radarIdeaDraft(entry)
      setOpportunity(undefined); setRadarDraft(draft); typedTheme.current = true
      setCreatingTitle(draft.title ?? ''); setCreatingTheme(draft.theme ?? '')
      createSection.current?.focus()
    }} />
    <section ref={createSection} id="nova-pauta" tabIndex={-1} className="production-panel planning-create" aria-labelledby="planning-create-heading">
      <h2 id="planning-create-heading">Nova pauta</h2>
      {radarDraft && <div className="production-actions planning-opportunity-current">
        <span>{radarDraft.materials?.[0]?.source} · {radarDraft.title}</span>
        <button className="production-button" type="button" onClick={() => setRadarDraft(undefined)}>Remover vínculo com o Radar</button>
      </div>}
      {opportunityError && <p role="status">{opportunityError}</p>}
      {opportunity && <div className="production-actions planning-opportunity-current"><span>Oportunidade · {opportunity.term}</span>
        <button className="production-button" type="button" onClick={() => setOpportunity(undefined)}>Remover vínculo</button></div>}
      <form className="production-form" onSubmit={create}>
        <fieldset disabled={locked} className="planning-form-grid">
          <label>Título<input name="title" required maxLength={160} value={creatingTitle} onChange={event => setCreatingTitle(event.target.value)} /></label>
          <label>Tema<input name="theme" required maxLength={400} value={creatingTheme} onChange={event => {
            typedTheme.current = true
            setCreatingTheme(event.target.value)
          }} /></label>
          <button className="production-button is-primary planning-align-start" type="submit">Criar pauta</button>
        </fieldset>
      </form>
    </section>
  </>
}

export default function VideoPlanningStudio({ planId }: { planId?: string }) {
  useEffect(() => { document.title = 'Planejamento · ClipForge' }, [])
  return <main className={`production-main video-planning-main${planId ? ' is-detail' : ''}`}>
    {planId ? <VideoPlanWorkspace key={planId} planId={planId} /> : <PlanBoard />}
  </main>
}
