import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  applyOpportunityImport, collectTrends, createOpportunity, listOpportunities, opportunityPath,
  previewOpportunityImport, readOpportunity, readTrendsStatus, reviewOpportunity,
} from './opportunityApi'
import type {
  IngestResult, Observation, Opportunity, OpportunityDetail, OpportunityList, OpportunityStatus, ReviewDecision,
  Source, TrendsStatus,
} from './opportunityApi'
import { ProductionApiError } from './productionApi'
import './OpportunityStudio.css'
import { navigate } from './navigation'

const sources: Record<Source, string> = { manual: 'Manual', google_trends: 'Google Trends', vidiq: 'vidIQ' }
const statuses: Record<OpportunityStatus, string> = {
  pending_review: 'Aguardando revisão', approved: 'Aprovada', rejected: 'Rejeitada',
}
const signals: Record<string, string> = {
  google_traffic_bucket_floor: 'Limite inferior do volume no Google Trends',
  vidiq_search_volume: 'Volume de busca no vidIQ',
  vidiq_inverse_competition: 'Competição no vidIQ (menor competição rende mais pontos)',
  vidiq_overall_score: 'Pontuação geral informada pelo vidIQ',
}
const effects = { new_opportunity: 'Nova oportunidade', new_observation: 'Nova observação', duplicate: 'Já registrada' }
const dateFormatter = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const number = new Intl.NumberFormat('pt-BR')
const pageSize = 20

function formText(form: FormData, key: string) {
  return String(form.get(key) || '').trim()
}

function message(error: unknown) {
  if (error instanceof ProductionApiError) return error.message
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'A consulta à API local excedeu o tempo de resposta.'
  return error instanceof Error ? error.message : 'Não foi possível concluir a operação.'
}

function date(value: string) {
  return dateFormatter.format(new Date(value))
}

function ingestMessage(result: IngestResult) {
  return `${result.createdOpportunities} oportunidades novas, ${result.createdObservations} observações novas, ${result.skippedObservations} já registradas.`
}

function observedCosts(cost: Pick<Observation, 'observedCredits' | 'observedCost' | 'currency'>) {
  return [
    cost.observedCredits === null ? 'Créditos não informados' : `${number.format(cost.observedCredits)} créditos observados`,
    cost.observedCost === null ? 'Custo em dinheiro não informado' : `${number.format(cost.observedCost)} ${cost.currency}`,
  ].join(' · ')
}

function Status({ item }: { item: Opportunity }) {
  return <span className="production-status" data-status={item.status}>{statuses[item.status]}</span>
}

function ObservationCard({ observation, source }: { observation: Observation; source: Source }) {
  const scores = observation.rank.signals
  return <article className="opportunity-observation">
    <h3><time dateTime={observation.observedAt}>{date(observation.observedAt)}</time></h3>
    <p>Registrada em {date(observation.recordedAt)}</p>
    <dl className="production-facts">
      {observation.searchVolume !== null && <div><dt>Volume informado</dt>
        <dd>{number.format(observation.searchVolume)}{source === 'google_trends' ? '+' : ''}</dd></div>}
      {observation.competitionScore !== null && <div><dt>Competição vidIQ</dt><dd>{number.format(observation.competitionScore)}</dd></div>}
      {observation.providerOverallScore !== null && <div><dt>Pontuação vidIQ</dt><dd>{number.format(observation.providerOverallScore)}</dd></div>}
      <div><dt>Prioridade de pesquisa</dt><dd>{scores.length ? `${observation.rank.score}/100` : 'Sem sinais de ranking'}</dd></div>
      {source === 'vidiq' && <div className="is-wide"><dt>Custos observados</dt><dd>{observedCosts(observation)}</dd></div>}
      {observation.sourceReference && <div className="is-wide"><dt>Referência de origem</dt><dd>{observation.sourceReference}</dd></div>}
    </dl>
    {scores.length > 0 && <ul aria-label="Sinais do ranking" className="opportunity-signals">{scores.map(signal =>
      <li key={signal.name}>{signals[signal.name] ?? signal.name} ({number.format(signal.value)}) · {signal.points}/{signal.maximumPoints} pontos</li>)}</ul>}
    {observation.payload && <details className="opportunity-payload">
      <summary>Payload preservado</summary>
      <p>{observation.payload.path}</p>
      <p>SHA-256 <code>{observation.payload.sha256}</code></p>
    </details>}
  </article>
}

type HistoryMetric = 'searchVolume' | 'competitionScore' | 'providerOverallScore' | 'rank'

function ObservationCharts({ item, observations }: { item: Opportunity; observations: Observation[] }) {
  const choices: { key: HistoryMetric; label: string; upper?: number }[] = [
    { key: 'searchVolume', label: item.source === 'google_trends' ? 'Piso de buscas estimado' : 'Volume de busca' },
    { key: 'competitionScore', label: 'Competição vidIQ', upper: 100 },
    { key: 'providerOverallScore', label: 'Pontuação vidIQ', upper: 100 },
    { key: 'rank', label: 'Prioridade no ClipForge', upper: 100 },
  ]
  const [metric, setMetric] = useState<HistoryMetric>()
  const valueFor = (observation: Observation, key: HistoryMetric) => key === 'rank'
    ? observation.rank.signals.length ? observation.rank.score : null : observation[key]
  const available = choices.filter(choice => observations.some(observation => valueFor(observation, choice.key) != null))
  const current = available.find(choice => choice.key === metric) ?? available[0]
  const entries = observations.toSorted((left, right) => right.observedAt.localeCompare(left.observedAt)).slice(0, 12)
  const scale = Math.max(1, current?.upper ?? 0, ...entries.map(entry => current ? valueFor(entry, current.key) ?? 0 : 0))
  const latest = item.latestObservation.rank.signals
  return <section className="production-panel opportunity-charts" aria-labelledby="opportunity-charts">
    <h2 id="opportunity-charts">Comparar observações</h2>
    {current ? <>
      <label>Métrica <select value={current.key} onChange={event => setMetric(event.target.value as HistoryMetric)}>
        {available.map(choice => <option value={choice.key} key={choice.key}>{choice.label}</option>)}
      </select></label>
      <p>{sources[item.source]} · {entries.length} observações recentes
        {current.key === 'searchVolume' && item.source === 'google_trends' && ' · valores mínimos das faixas publicadas'}</p>
      <ul className="opportunity-bar-list" aria-label={current.label}>
        {entries.map(entry => {
          const value = valueFor(entry, current.key)
          return <li key={entry.id}>
            <time dateTime={entry.observedAt}>{date(entry.observedAt)}</time>
            <span className="opportunity-bar" aria-hidden="true">
              {value != null && <span style={{ width: (100 * value / scale) + '%' }} />}
            </span>
            <span>{value == null ? 'Sem dado' : number.format(value) +
              (current.key === 'searchVolume' && item.source === 'google_trends' ? '+' : '')}</span>
          </li>
        })}
      </ul>
    </> : <p>A fonte ainda não registrou métricas para este tema.</p>}
    {!!latest.length && <>
      <h3>Sinais da observação mais recente</h3>
      <ul className="opportunity-bar-list opportunity-bar-signals">
        {latest.map(signal => <li key={signal.name}>
          <span>{signals[signal.name] ?? signal.name}</span>
          <span className="opportunity-bar" aria-hidden="true"><span style={{ width: (100 * signal.points / Math.max(1, signal.maximumPoints)) + '%' }} /></span>
          <span>{number.format(signal.points)}/{number.format(signal.maximumPoints)} pontos</span>
        </li>)}
      </ul>
    </>}
  </section>
}

function ReviewDialog({ decision, item, onClose, onSaved }: {
  decision: ReviewDecision
  item: Opportunity
  onClose: () => void
  onSaved: (detail: OpportunityDetail) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const attempted = useRef<{ reason: string; key: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const approval = decision === 'approved'
  useEffect(() => { dialog.current?.showModal() }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const reason = formText(new FormData(event.currentTarget), 'reason')
    if (!reason) { setError('Informe o motivo da decisão.'); return }
    if (attempted.current?.reason !== reason) attempted.current = { reason, key: crypto.randomUUID() }
    setBusy(true)
    setError('')
    try {
      await reviewOpportunity(item, decision, reason, attempted.current.key)
      const detail = await readOpportunity(item.id)
      if (detail.decision?.status !== decision || detail.decision.observationId !== item.latestObservation.id)
        throw new Error('A decisão ainda não foi confirmada pela consulta à API local.')
      onSaved(detail)
      dialog.current?.close()
    } catch (problem) {
      setError(message(problem))
    } finally { setBusy(false) }
  }

  return <dialog className="production-dialog" ref={dialog} onClose={onClose}
    onCancel={event => { if (busy) event.preventDefault() }} aria-labelledby="opportunity-review-title">
    <form className="production-form" onSubmit={submit}>
      <h2 id="opportunity-review-title">{approval ? 'Aprovar oportunidade' : 'Rejeitar oportunidade'}</h2>
      <p>Confirme sua decisão sobre “{item.term}” com os dados de {date(item.latestObservation.observedAt)}.</p>
      {error && <p role="alert" className="production-feedback is-error">{error}</p>}
      <fieldset disabled={busy}>
        <label>Motivo<textarea name="reason" maxLength={1000} rows={3} required /></label>
        <div className="production-actions">
          <button autoFocus className="production-button" type="button" onClick={() => dialog.current?.close()}>Voltar</button>
          <button className={approval ? 'production-button is-primary' : 'production-button is-danger'} type="submit">
            {approval ? 'Confirmar aprovação' : 'Confirmar rejeição'}
          </button>
        </div>
      </fieldset>
      {busy && <p role="status">Verificando decisão…</p>}
    </form>
  </dialog>
}

function OpportunityRecord({ id }: { id: string }) {
  const [data, setData] = useState<OpportunityDetail>()
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [decision, setDecision] = useState<ReviewDecision>()
  const [saved, setSaved] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    void readOpportunity(id, controller.signal).then(setData)
      .catch(problem => { if (!controller.signal.aborted) setError(message(problem)) })
    return () => controller.abort()
  }, [id, attempt])

  const item = data?.opportunity
  return <>
    <a className="production-back" href={opportunityPath}>Voltar à lista de oportunidades</a>
    <div className="production-intro"><h1>{item ? item.term : 'Oportunidade'}</h1>{item && <Status item={item} />}</div>
    {error && <div role="alert" className="production-feedback is-error">
      <p>{error}</p>
      <button className="production-button" onClick={() => { setError(''); setAttempt(current => current + 1) }}>Tentar novamente</button>
    </div>}
    {saved && <p role="status" className="production-feedback is-success">Decisão registrada e confirmada.</p>}
    {!data && !error && <p role="status">Carregando oportunidade…</p>}
    {data && item && <>
      <ObservationCharts item={item} observations={data.observations} />
      <div className="production-layout">
        <section className="production-panel" aria-labelledby="opportunity-evidence">
          <h2 id="opportunity-evidence">Histórico de observações</h2>
          {data.observations.map(observation =>
            <ObservationCard key={observation.id} source={item.source} observation={observation} />)}
        </section>
        <section className="production-panel" aria-labelledby="opportunity-details">
          <h2 id="opportunity-details">Ficha do tema</h2>
          <dl className="production-facts">
            <div><dt>Fonte</dt><dd>{sources[item.source]}</dd></div>
            <div><dt>Região</dt><dd>{item.region || 'Não informada'}</dd></div>
            <div><dt>Idioma</dt><dd>{item.language || 'Não informado'}</dd></div>
            <div><dt>Cadastro</dt><dd>{date(item.createdAt)}</dd></div>
          </dl>
          {data.decision && <div className="opportunity-decision">
            <h3>Decisão em {date(data.decision.at)}</h3>
            <p>{data.decision.reason}</p>
            {data.decision.observationId !== item.latestObservation.id && <p>Há observações posteriores à revisão.</p>}
          </div>}
          {item.canReview && <div className="production-actions">
            <button className="production-button is-primary" onClick={() => setDecision('approved')}>Aprovar oportunidade</button>
            <button className="production-button is-danger" onClick={() => setDecision('rejected')}>Rejeitar oportunidade</button>
          </div>}
          <a className="production-back opportunity-plan-link"
            href={`/production/planning?opportunityId=${encodeURIComponent(item.id)}#nova-pauta`}>Planejar este tema</a>
        </section>
      </div>
      {decision && <ReviewDialog decision={decision} item={item} onClose={() => setDecision(undefined)}
        onSaved={result => { setData(result); setSaved(true); setDecision(undefined) }} />}
    </>}
  </>
}

function DiscoveryTools({ applied }: { applied: () => void }) {
  const [status, setStatus] = useState<TrendsStatus>()
  const [statusError, setStatusError] = useState(false)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [preview, setPreview] = useState<{ result: IngestResult; text: string; key: string }>()
  useEffect(() => {
    const controller = new AbortController()
    void readTrendsStatus(controller.signal).then(setStatus)
      .catch(() => { if (!controller.signal.aborted) setStatusError(true) })
    return () => controller.abort()
  }, [])

  async function run(label: string, work: () => Promise<void>) {
    if (busy) return
    setBusy(label)
    setError('')
    setFeedback('')
    try { await work() }
    catch (problem) { setError(message(problem)) }
    finally { setBusy('') }
  }

  function addManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const from = window.location.href
    void run('Cadastrando tema…', async () => {
      const created = await createOpportunity({
        term: formText(form, 'term'), region: formText(form, 'region') || undefined, language: formText(form, 'language') || undefined,
      })
      const checked = await readOpportunity(created.opportunity.id)
      navigate(`${opportunityPath}/${checked.opportunity.id}`, from)
    })
  }

  function collect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const region = formText(new FormData(event.currentTarget), 'trends-region')
    void run('Consultando Google Trends…', async () => {
      const result = await collectTrends(region)
      setFeedback(ingestMessage(result))
      applied()
    })
  }

  function previewPackage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const file = new FormData(event.currentTarget).get('package')
    setPreview(undefined)
    void run('Validando pacote vidIQ…', async () => {
      if (!(file instanceof File) || !file.size) throw new Error('Selecione um arquivo JSON.')
      if (file.size > 256 * 1024) throw new Error('O arquivo excede o limite de 256 KiB.')
      const text = await file.text()
      const result = await previewOpportunityImport(text)
      setPreview({ result, text, key: crypto.randomUUID() })
    })
  }

  return <div className="opportunity-tools">
    {busy && <p className="production-feedback" role="status">{busy}</p>}
    {error && <p className="production-feedback is-error" role="alert">{error}</p>}
    {feedback && <p className="production-feedback is-success" role="status">{feedback}</p>}
    <section className="production-panel" aria-labelledby="opportunity-new-theme">
      <h2 id="opportunity-new-theme">Novo tema</h2>
      <form className="production-form" onSubmit={addManual}>
        <fieldset disabled={!!busy}>
          <label>Tema<input name="term" maxLength={200} required /></label>
          <div className="opportunity-columns">
            <label>Região (opcional)<input name="region" maxLength={6} placeholder="BR" /></label>
            <label>Idioma (opcional)<input name="language" maxLength={32} placeholder="pt-BR" /></label>
          </div>
          <div className="production-actions"><button className="production-button is-primary">Cadastrar tema</button></div>
        </fieldset>
      </form>
    </section>
    <details className="production-panel opportunity-tool">
      <summary>Google Trends</summary>
      {status ? <p>{status.scheduleEnabled
        ? `Coleta agendada a cada ${status.intervalMinutes} min · ${status.regions.join(', ')}` : 'Coleta agendada desativada.'}</p>
        : <p>{statusError ? 'Estado da coleta agendada indisponível.' : 'Consultando o estado da coleta agendada…'}</p>}
      <form className="production-form" onSubmit={collect}>
        <fieldset disabled={!!busy}>
          <label>País do Google Trends<input name="trends-region" defaultValue="BR" minLength={2} maxLength={2} pattern="[A-Za-z]{2}" required /></label>
          <div className="production-actions"><button className="production-button">Coletar RSS agora</button></div>
        </fieldset>
      </form>
    </details>
    <details className="production-panel opportunity-tool">
      <summary>Importar vidIQ</summary>
      <form className="production-form" onSubmit={previewPackage}>
        <fieldset disabled={!!busy}>
          <label>Pacote JSON vidIQ<input type="file" name="package" accept=".json,application/json" required onChange={() => setPreview(undefined)} /></label>
          <div className="production-actions"><button className="production-button">Validar pacote</button></div>
        </fieldset>
      </form>
      {preview && <section className="opportunity-import-preview" aria-labelledby="opportunity-import-preview">
        <h3 id="opportunity-import-preview">Prévia de importação</h3>
        <p>{ingestMessage(preview.result)}</p>
        <ul>{preview.result.items.map((entry, index) => <li key={index}>
          <strong>{entry.term}</strong> · {effects[entry.effect]}<br />{observedCosts(entry)}
        </li>)}</ul>
        <button className="production-button is-primary" disabled={!!busy} onClick={() => void run('Importando observações…', async () => {
          const result = await applyOpportunityImport(preview.text, preview.key)
          setPreview(undefined)
          setFeedback(ingestMessage(result))
          applied()
        })}>Aplicar importação</button>
      </section>}
    </details>
  </div>
}

function OpportunityBoard() {
  const [data, setData] = useState<OpportunityList>()
  const [error, setError] = useState('')
  const [filters, setFilters] = useState('')
  const [offset, setOffset] = useState(0)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams(filters)
    query.set('limit', String(pageSize))
    query.set('offset', String(offset))
    void listOpportunities(query, controller.signal).then(setData)
      .catch(problem => { if (!controller.signal.aborted) setError(message(problem)) })
    return () => controller.abort()
  }, [filters, offset, revision])

  function refresh() {
    setData(undefined)
    setError('')
    setRevision(current => current + 1)
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const query = new URLSearchParams()
    for (const key of ['search', 'status', 'source', 'region', 'language']) {
      const value = formText(form, key)
      if (value) query.set(key, value)
    }
    setFilters(query.toString())
    setOffset(0)
    refresh()
  }

  function turnPage(next: number) {
    setOffset(next)
    refresh()
  }

  return <>
    <div className="production-intro"><div>
      <h1>Oportunidades</h1>
      <p>Reúna ideias de vídeo e confira os sinais de pesquisa antes de decidir quais temas explorar.</p>
    </div></div>
    <div className="production-layout opportunity-layout">
      <section className="production-panel" aria-labelledby="opportunity-list">
        <h2 id="opportunity-list">Lista de temas</h2>
        <form className="production-form opportunity-filters" onSubmit={applyFilters}>
          <fieldset>
            <label>Buscar tema<input type="search" name="search" maxLength={200} /></label>
            <div className="opportunity-columns">
              <label>Estado<select name="status"><option value="">Todos</option>
                {Object.entries(statuses).map(([key, title]) => <option key={key} value={key}>{title}</option>)}</select></label>
              <label>Fonte<select name="source"><option value="">Todas</option>
                {Object.entries(sources).map(([key, title]) => <option key={key} value={key}>{title}</option>)}</select></label>
              <label>Região<input name="region" maxLength={6} placeholder="BR" /></label>
              <label>Idioma<input name="language" maxLength={32} placeholder="pt-BR" /></label>
            </div>
            <div className="production-actions"><button className="production-button">Filtrar temas</button></div>
          </fieldset>
        </form>
        {error && <div className="production-feedback is-error" role="alert">
          <p>{error}</p><button className="production-button" onClick={refresh}>Tentar novamente</button>
        </div>}
        {!data && !error && <p role="status">Carregando oportunidades…</p>}
        {data && (data.items.length > 0 ? <>
          <p className="opportunity-total" role="status">{data.offset + 1}–{data.offset + data.items.length} de {data.total}</p>
          <ul className="production-list">
            {data.items.map(item => <li key={item.id}>
              <a className="production-project" href={`${opportunityPath}/${item.id}`}>
                <div><strong>{item.term}</strong><span>{[sources[item.source], item.region, item.language,
                  item.latestObservation.rank.signals.length ? `Prioridade ${item.latestObservation.rank.score}/100` : null]
                  .filter(Boolean).join(' · ')}</span></div>
                <Status item={item} />
              </a>
            </li>)}
          </ul>
          {data.total > pageSize && <nav className="production-actions opportunity-pagination" aria-label="Páginas de oportunidades">
            <button className="production-button" disabled={offset === 0} onClick={() => turnPage(offset - pageSize)}>Anterior</button>
            <button className="production-button" disabled={offset + pageSize >= data.total} onClick={() => turnPage(offset + pageSize)}>Próxima</button>
          </nav>}
        </> : <p className="production-empty">Nenhum tema encontrado para esses filtros.</p>)}
      </section>
      <DiscoveryTools applied={() => turnPage(0)} />
    </div>
  </>
}

export default function OpportunityStudio() {
  const path = window.location.pathname.replace(/\/$/, '')
  const id = path.startsWith(`${opportunityPath}/`) ? path.slice(opportunityPath.length + 1) : ''
  return <div className="opportunities-main">
    {id ? <OpportunityRecord id={id} /> : <OpportunityBoard />}
  </div>
}
