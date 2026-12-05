
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import {
  evidenceStatuses, importResearch, levels, modes, platforms, radarDownload, radarRequest,
  setIdeaStatus, statuses, urgency, windows,
} from './radarApi'
import type { Evidence, IdeaEntry, ImportResult, Research, Status, Workspace } from './radarApi'
import RadarReferencePanel from './RadarReferencePanel'
import './radar.css'

const dateTime = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
})
const dayFormat = new Intl.DateTimeFormat('fr-CA', {
  year: 'numeric', month: '2-digit', day: '2-digit', timeZone: 'America/Sao_Paulo',
})

const initialFilters = { mode: '', platform: '', priority: '', difficulty: '', status: '', from: '', to: '' }
const labels = {
  mode: 'Modo', platform: 'Plataforma', priority: 'Prioridade', difficulty: 'Dificuldade',
  status: 'Status de produção', from: 'De', to: 'Até',
}
const filterOptions = { mode: modes, platform: platforms, priority: levels, difficulty: levels, status: statuses }

function matches(entry: IdeaEntry, filters: typeof initialFilters) {
  const day = dayFormat.format(new Date(entry.researchedAt))
  return (!filters.mode || entry.mode === filters.mode)
    && (!filters.platform || entry.evidence.some(item => item.platform === filters.platform))
    && (!filters.priority || entry.priority === filters.priority)
    && (!filters.difficulty || entry.idea.difficulty === filters.difficulty)
    && (!filters.status || entry.status === filters.status)
    && (!filters.from || day >= filters.from)
    && (!filters.to || day <= filters.to)
}

function Options({ values }: { values: Record<string, string> }) {
  return Object.entries(values).map(([value, label]) => <option key={value} value={value}>{label}</option>)
}

function Download({ path, children }: { path: string; children: ReactNode }) {
  return <a className="radar-link" href={radarDownload(path)}>{children}</a>
}

function SourceList({ items, runId }: { items: Evidence[]; runId: string }) {
  return <ul className="radar-sources">{items.map(item => <li key={item.id}>
    <div className="radar-source-title">
      <a href={item.url} target="_blank" rel="noreferrer">{platforms[item.platform]} ↗</a>
      <span>{windows[item.window]} · {evidenceStatuses[item.status]}</span>
    </div>
    <p>{item.query} <span className="radar-muted">· {dateTime.format(new Date(item.checkedAt))}</span></p>
    {item.observed && <p>{item.observed}</p>}
    {item.limitation && <p className="radar-muted">{item.limitation}</p>}
    {item.capture && <Download path={`/runs/${runId}/captures/${encodeURIComponent(item.capture)}`}>Arquivo bruto</Download>}
  </li>)}</ul>
}

function IdeaCard({ entry, onStatus }: { entry: IdeaEntry; onStatus: (status: Status) => Promise<void> }) {
  const { idea } = entry
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const sourceNames = [...new Set(entry.evidence.map(item => platforms[item.platform]))]

  async function update(status: Status) {
    setError('')
    setSaving(true)
    try { await onStatus(status) }
    catch (err) { setError((err as Error).message) }
    finally { setSaving(false) }
  }

  return <article className="radar-card">
    <div className="radar-card-head">
      <div>
        <p className="radar-card-meta">{modes[entry.mode]} · {dateTime.format(new Date(entry.researchedAt))}</p>
        <h3>{idea.theme}</h3>
      </div>
      <div className={`radar-score radar-score-${entry.priority}`} aria-label={`Nota editorial: ${entry.score} de 100`}>
        <strong>{entry.score}</strong><span>/100</span>
      </div>
    </div>
    <p className="radar-proposal">{idea.videoIdea}</p>
    <div className="radar-attrs">
      <span className={`radar-priority-${entry.priority}`}>Prioridade {levels[entry.priority].toLowerCase()}</span>
      <span>Dificuldade {levels[idea.difficulty].toLowerCase()}</span><span>{urgency[idea.urgency]}</span>
    </div>
    <p className="radar-muted radar-card-sources">{sourceNames.join(' · ')}</p>
    <details className="radar-details">
      <summary>Ficha e evidências</summary>
      <dl className="radar-fields">
        <div><dt>Público</dt><dd>{idea.audience}</dd></div>
        <div><dt>Título sugerido</dt><dd>{idea.title}</dd></div>
        <div><dt>Gancho</dt><dd>{idea.hook}</dd></div>
        <div><dt>Formato</dt><dd>{idea.format}</dd></div>
        {idea.thumbnail && <div><dt>Conceito de thumbnail</dt><dd>{idea.thumbnail}</dd></div>}
        <div><dt>Justificativa editorial</dt><dd>{idea.rationale}</dd></div>
        <div><dt>Composição da nota</dt><dd>
          Demanda {idea.score.demand}/30 · Momento {idea.score.momentum}/25 · Aderência {idea.score.fit}/20 · Diferenciação {idea.score.differentiation}/15 · Viabilidade {idea.score.feasibility}/10
        </dd></div>
      </dl>
      <SourceList items={entry.evidence} runId={entry.runId} />
      <div className="radar-downloads">
        <Download path={`/runs/${entry.runId}/report`}>Relatório da pesquisa</Download>
        {idea.script && <Download path={`/runs/${entry.runId}/scripts/${entry.key}`}>Roteiro</Download>}
      </div>
      {entry.history.length > 1 && <div className="radar-revisions">
        <h4>Pesquisas anteriores</h4>
        <ul>{entry.history.slice(1).map(item => <li key={item.runId}>
          <Download path={`/runs/${item.runId}/report`}>{dateTime.format(new Date(item.researchedAt))}</Download>
          {' · '}{item.theme}{' · '}{item.score}/100
        </li>)}</ul>
      </div>}
    </details>
    <div className="radar-card-footer">
      <label>Status de produção
        <select value={entry.status} disabled={saving} onChange={event => void update(event.target.value as Status)}>
          <Options values={statuses} />
        </select>
      </label>
      {saving && <span role="status">Salvando…</span>}
      {error && <p role="alert" className="radar-error">{error}</p>}
    </div>
  </article>
}

function ImportPanel({ onImported }: { onImported: () => Promise<void> }) {
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState<ImportResult>()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const effects = { created: 'Nova ideia', updated: 'Nova observação', duplicate: 'Já importada' }

  async function submit(action: 'preview' | 'apply') {
    if (!file) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await importResearch(file, action)
      setPreview(result)
      if (action === 'apply') {
        setMessage(result.alreadyImported ? 'Esta pesquisa já está no histórico.' : 'Pesquisa adicionada ao histórico.')
        await onImported()
      }
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }

  return <details className="radar-import">
    <summary>Importar pesquisa</summary>
    <form onSubmit={event => { event.preventDefault(); void submit('preview') }}>
      <label>Pacote JSON
        <input type="file" accept=".json,application/json" required disabled={busy} onChange={event => {
          setFile(event.target.files?.[0]); setPreview(undefined); setMessage(''); setError('')
        }} />
      </label>
      <div className="radar-downloads">
        <button disabled={busy || !file}>Validar pacote</button>
        {preview && !preview.alreadyImported && !message && <button type="button" className="radar-primary"
          disabled={busy} onClick={() => void submit('apply')}>Adicionar ao Radar</button>}
      </div>
      {busy && <p role="status">Processando arquivo…</p>}
      {error && <p role="alert" className="radar-error">{error}</p>}
      {message && <p role="status">{message}</p>}
      {preview && <div aria-live="polite">
        <p>{modes[preview.mode]} · {preview.evidenceCount} consultas · {preview.captureCount} arquivos brutos</p>
        {preview.alreadyImported && !message && <p>Este pacote já foi importado.</p>}
        <ul>{preview.ideas.map(item => <li key={item.key}>{item.theme} · {effects[item.effect]}</li>)}</ul>
      </div>}
    </form>
  </details>
}

function ResearchCard({ research }: { research: Research }) {
  const [referencesOpen, setReferencesOpen] = useState(false)
  return <article className="radar-card">
    <div className="radar-card-head">
      <div>
        <p className="radar-card-meta">{dateTime.format(new Date(research.researchedAt))} · {research.region} · {research.language}</p>
        <h3>{modes[research.mode]}</h3>
      </div>
      <span className="radar-muted">{research.ideaCount} ideias</span>
    </div>
    <p>{research.scope}</p>
    <p className="radar-proposal">{research.summary}</p>
    <div className="radar-downloads">
      <Download path={`/runs/${research.id}/report`}>Relatório</Download>
      <Download path={`/runs/${research.id}/package`}>Pacote original</Download>
    </div>
    <details className="radar-details" onToggle={event => setReferencesOpen(event.currentTarget.open)}>
      <summary>Referências em vídeo</summary>
      {referencesOpen && <RadarReferencePanel runId={research.id} />}
    </details>
    <details className="radar-details">
      <summary>Consultas, arquivos e limitações</summary>
      {research.scripts.length > 0 && <ul className="radar-captures">{research.scripts.map(script => <li key={script.key}>
        <Download path={'/runs/' + research.id + '/scripts/' + script.key}>Roteiro · {script.title}</Download>
      </li>)}</ul>}
      <SourceList items={research.evidence} runId={research.id} />
      {research.captures.length > 0 && <ul className="radar-captures">{research.captures.map(capture => <li key={capture.name}>
        <Download path={`/runs/${research.id}/captures/${encodeURIComponent(capture.name)}`}>{capture.name}</Download>
        {' · '}{capture.kind === 'official-export' ? 'Exportação oficial' : 'Trecho do navegador'}
      </li>)}</ul>}
    </details>
  </article>
}

export default function RadarStudio() {
  const [workspace, setWorkspace] = useState<Workspace>()
  const [error, setError] = useState('')
  const [filters, setFilters] = useState(initialFilters)
  const [section, setSection] = useState<'ideas' | 'history'>('ideas')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    radarRequest<Workspace>('', { signal: controller.signal }).then(data => {
      setWorkspace(data); setError('')
    }).catch(err => {
      if (!controller.signal.aborted) setError(err.message)
    })
    return () => controller.abort()
  }, [refresh])

  const visible = workspace?.ideas.filter(entry => matches(entry, filters)) ?? []

  async function changeStatus(entry: IdeaEntry, status: Status) {
    const result = await setIdeaStatus(entry, status)
    setWorkspace(current => current && ({
      ...current,
      ideas: current.ideas.map(item => item.key === entry.key && item.mode === entry.mode
        ? { ...item, status: result.status } : item),
    }))
  }

  async function reload() {
    setWorkspace(await radarRequest<Workspace>())
    setError('')
  }

  return <main className="radar-studio">
    <div className="radar-content">
      <div className="radar-heading">
        <div><h1>Radar de Conteúdo</h1><p>Pesquisas de tendência, evidências e ideias para produção.</p></div>
        <div className="radar-heading-actions">
          <ImportPanel onImported={reload} />
          {workspace && <Download path="/ideas/export">Exportar banco de ideias</Download>}
        </div>
      </div>
      <nav className="radar-tabs" aria-label="Seções do Radar">
        <button aria-pressed={section === 'ideas'} onClick={() => setSection('ideas')}>Banco de ideias{workspace && ` (${workspace.ideas.length})`}</button>
        <button aria-pressed={section === 'history'} onClick={() => setSection('history')}>Histórico{workspace && ` (${workspace.runs.length})`}</button>
      </nav>
      {!workspace && !error && <p role="status">Carregando pesquisas…</p>}
      {error && <div className="radar-error" role="alert">{error}{' '}
        <button onClick={() => { setError(''); setRefresh(value => value + 1) }}>Tentar novamente</button>
      </div>}
      {workspace && section === 'ideas' && <section aria-labelledby="radar-results">
        <div className="radar-filters" role="group" aria-label="Filtros de ideias">
          {(Object.keys(filterOptions) as (keyof typeof filterOptions)[]).map(key => <label key={key}>{labels[key]}
            <select value={filters[key]} onChange={event => setFilters({ ...filters, [key]: event.target.value })}>
              <option value="">Todos</option><Options values={filterOptions[key]} />
            </select>
          </label>)}
          {(['from', 'to'] as const).map(key => <label key={key}>{labels[key]}
            <input type="date" value={filters[key]} onChange={event => setFilters({ ...filters, [key]: event.target.value })} />
          </label>)}
        </div>
        <div className="radar-results">
          <h2 id="radar-results" aria-live="polite">{visible.length} de {workspace.ideas.length} ideias</h2>
          <button disabled={Object.values(filters).every(value => !value)} onClick={() => setFilters(initialFilters)}>Limpar filtros</button>
        </div>
        {visible.length === 0 && <p className="radar-empty">
          {workspace.ideas.length > 0 ? 'Nenhuma ideia corresponde aos filtros.' : 'Importe uma pesquisa para adicionar ideias ao Radar.'}
        </p>}
        <div className="radar-grid">{visible.map(entry => <IdeaCard key={`${entry.mode}/${entry.key}`} entry={entry}
          onStatus={status => changeStatus(entry, status)} />)}</div>
      </section>}
      {workspace && section === 'history' && <section aria-label="Histórico de pesquisas">
        {workspace.runs.length === 0 && <p className="radar-empty">Ainda não há pesquisas importadas.</p>}
        <div className="radar-grid radar-history">{workspace.runs.map(research => <ResearchCard key={research.id} research={research} />)}</div>
      </section>}
    </div>
  </main>
}
