import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

const API = 'http://127.0.0.1:5187/api'

type AnalysisRun = {
  id: string; status: string; model: string; contentType: string; effectiveContentType: string
  contentTypeSource: string; requestedCandidateCount: number; candidateCount: number; completedChunks: number
  totalChunks: number; failedChunks: number; audioSignalStatus: string; errorMessage?: string; createdAt: string
}
type Job = { id: string; status: string; progress: number; errorMessage?: string }
type Candidate = {
  id: string; startSeconds: number; endSeconds: number; title: string; hook: string; justification: string
  narrativeRecipe: string; evidenceJson: string; editorialScore?: number; rankingPosition?: number
  rankingState: string; rankingExplanationJson: string; deduplicationState: string; deduplicationReason?: string
  reviewState: string; promotedClipId?: string; isFromCurrentTranscript: boolean
}
type RankingComponent = { name: string; score: number; effectiveWeight: number; source: string; available: boolean }
type RankingExplanation = { components?: RankingComponent[]; rejectionReasons?: string[]; notes?: string[] }
type Evidence = { text?: string; wordRange?: { startWordIndex: number; endWordIndex: number } }

const contentTypes = [
  ['auto', 'Sugerir automaticamente'], ['podcast_interview', 'Podcast / entrevista'], ['tutorial', 'Tutorial'],
  ['vlog', 'Vlog / storytelling'], ['stream', 'Stream / humor'], ['sport', 'Esporte'], ['generic', 'Genérico']
]

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error || body.detail || `Falha na requisição (${response.status})`)
  }
  return response.json() as Promise<T>
}

function parseJson<T>(value: string, fallback: T): T {
  try { return JSON.parse(value) as T } catch { return fallback }
}

function formatTime(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  const rest = Math.floor(seconds % 60)
  return `${minutes}:${String(rest).padStart(2, '0')}`
}

const labels: Record<string, string> = {
  hook_strength: 'Gancho', clarity: 'Clareza', self_containment: 'Autonomia', payoff: 'Conclusão',
  value: 'Valor', pacing: 'Ritmo', content_fit: 'Aderência', narrative_coherence: 'Coerência narrativa',
  duration_fit: 'Duração', speech_coverage: 'Cobertura de fala', speech_density: 'Densidade',
  word_confidence: 'Confiança', boundary_pause: 'Pausas', textual_variety: 'Variedade', audio_energy: 'Energia de áudio'
}

function CandidateCard({ candidate, busy, onPreview, onReview, onPromote }: {
  candidate: Candidate; busy: boolean
  onPreview: (start: number, end: number) => void
  onReview: (candidate: Candidate, state: string, start: number, end: number) => Promise<void>
  onPromote: (candidate: Candidate, subtitles: boolean) => Promise<void>
}) {
  const [start, setStart] = useState(candidate.startSeconds)
  const [end, setEnd] = useState(candidate.endSeconds)
  const [subtitles, setSubtitles] = useState(true)
  const explanation = parseJson<RankingExplanation>(candidate.rankingExplanationJson, {})
  const evidence = parseJson<Evidence[]>(candidate.evidenceJson, [])
  const promoted = Boolean(candidate.promotedClipId)
  const changed = Math.abs(start - candidate.startSeconds) > 0.001 || Math.abs(end - candidate.endSeconds) > 0.001

  return <article className={`card candidate-card ${!candidate.isFromCurrentTranscript ? 'stale' : ''}`}>
    <div className="candidate-head">
      <div className="score"><strong>{candidate.editorialScore?.toFixed(1) ?? '—'}</strong><small>nota editorial</small></div>
      <div><div className="candidate-badges"><span className={`status ${candidate.rankingState}`}>{candidate.rankingState.replace('_', ' ')}</span><span className={`review-state ${candidate.reviewState}`}>{candidate.reviewState}</span>{candidate.rankingPosition && <span>Top {candidate.rankingPosition}</span>}<span>{candidate.narrativeRecipe}</span></div><h3>{candidate.title}</h3><p>{candidate.justification}</p></div>
    </div>
    {!candidate.isFromCurrentTranscript && <div className="stale-warning">Revisão antiga: visualize para auditoria, mas use uma análise atual para promover.</div>}
    <blockquote>“{candidate.hook}”</blockquote>
    {!!evidence.length && <div className="candidate-evidence"><strong>Evidências</strong>{evidence.map((item, index) => <span key={index}>{item.text || 'Trecho materializado da transcrição'}</span>)}</div>}
    {!!explanation.components?.length && <details className="candidate-components"><summary>Como a nota foi calculada</summary><div>{explanation.components.map(component => <span className={!component.available ? 'unavailable' : ''} key={component.name}><b>{labels[component.name] || component.name}</b><i>{component.available ? component.score.toFixed(1) : 'n/d'}</i><small>peso {Math.round(component.effectiveWeight * 100)}% no grupo · {component.source}</small></span>)}</div>{!!explanation.rejectionReasons?.length && <p>Descartes: {explanation.rejectionReasons.join(', ')}</p>}</details>}
    {candidate.deduplicationState === 'suppressed' && <p className="candidate-reason">Duplicata suprimida: {candidate.deduplicationReason || 'sobreposição editorial'}</p>}
    <div className="candidate-timing">
      <label>Início<input type="number" min="0" step="0.1" value={start} disabled={promoted} onChange={event => setStart(Number(event.target.value))}/></label>
      <label>Fim<input type="number" min="0.1" step="0.1" value={end} disabled={promoted} onChange={event => setEnd(Number(event.target.value))}/></label>
      <button className="secondary" type="button" onClick={() => onPreview(start, end)}>▶ Preview {formatTime(start)}–{formatTime(end)}</button>
      {changed && <button className="mini-button" type="button" disabled={busy || promoted} onClick={() => onReview(candidate, candidate.reviewState, start, end)}>Salvar ajuste</button>}
    </div>
    <div className="candidate-actions">
      {!promoted && candidate.reviewState !== 'approved' && <button className="approve-button" disabled={busy} onClick={() => onReview(candidate, 'approved', start, end)}>✓ Aprovar</button>}
      {!promoted && candidate.reviewState !== 'rejected' && <button className="reject-button" disabled={busy} onClick={() => onReview(candidate, 'rejected', start, end)}>× Rejeitar</button>}
      {candidate.reviewState === 'approved' && !promoted && <><label className="check"><input type="checkbox" checked={subtitles} onChange={event => setSubtitles(event.target.checked)}/><span>Legendas</span></label><button className="primary" disabled={busy || !candidate.isFromCurrentTranscript} onClick={() => onPromote(candidate, subtitles)}>Transformar em corte</button></>}
      {candidate.reviewState === 'rejected' && !promoted && <button className="mini-button" disabled={busy} onClick={() => onReview(candidate, 'pending', start, end)}>Restaurar revisão</button>}
      {promoted && <span className="promoted-label">✓ Corte criado · renderização continua manual</span>}
    </div>
  </article>
}

export default function CandidateReviewPanel({ projectId, hasTranscript, onPreview, onPromoted }: {
  projectId: string; hasTranscript: boolean
  onPreview: (start: number, end: number) => void
  onPromoted: () => Promise<void>
}) {
  const [runs, setRuns] = useState<AnalysisRun[]>([])
  const [activeRunId, setActiveRunId] = useState('')
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [working, setWorking] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [error, setError] = useState('')

  const loadCandidates = useCallback(async (runId: string) => {
    setCandidates(runId ? await request<Candidate[]>(`/analyses/${runId}/candidates`) : [])
  }, [])

  const refresh = useCallback(async (preferredRunId?: string) => {
    if (!hasTranscript) { setRuns([]); setCandidates([]); setActiveRunId(''); return }
    const list = await request<AnalysisRun[]>(`/projects/${projectId}/analyses`)
    setRuns(list)
    const nextId = preferredRunId && list.some(run => run.id === preferredRunId) ? preferredRunId : list[0]?.id || ''
    setActiveRunId(nextId)
    await loadCandidates(nextId)
  }, [hasTranscript, loadCandidates, projectId])

  useEffect(() => {
    // Loading the selected project's persisted analyses is the external synchronization for this effect.
    // oxlint-disable-next-line react/set-state-in-effect
    void refresh().catch(reason => setError((reason as Error).message))
  }, [refresh])

  async function createAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setWorking(true); setError('')
    const data = new FormData(event.currentTarget)
    try {
      const result = await request<{ analysis: AnalysisRun; job: Job }>(`/projects/${projectId}/analyses`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contentType: data.get('contentType'), requestedCandidateCount: Number(data.get('candidateCount')) })
      })
      let current = result.job; setJob(current)
      while (current.status === 'queued' || current.status === 'running') {
        await new Promise(resolve => setTimeout(resolve, 1200))
        current = await request<Job>(`/jobs/${current.id}`); setJob(current)
      }
      if (current.status === 'failed') throw new Error(current.errorMessage || 'A análise falhou.')
      if (current.status === 'cancelled') throw new Error('A análise foi cancelada.')
      await refresh(result.analysis.id)
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false); setJob(null) }
  }

  async function cancelAnalysis() {
    if (!job) return
    try { setJob(await request<Job>(`/jobs/${job.id}/cancel`, { method: 'POST' })) }
    catch (reason) { setError((reason as Error).message) }
  }

  async function review(candidate: Candidate, state: string, start: number, end: number) {
    setWorking(true); setError('')
    try {
      await request(`/candidates/${candidate.id}/review`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ state, startSeconds: start, endSeconds: end }) })
      await loadCandidates(activeRunId)
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false) }
  }

  async function promote(candidate: Candidate, subtitlesEnabled: boolean) {
    setWorking(true); setError('')
    try {
      await request(`/candidates/${candidate.id}/promote`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ subtitlesEnabled }) })
      await Promise.all([loadCandidates(activeRunId), onPromoted()])
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false) }
  }

  const activeRun = runs.find(run => run.id === activeRunId)
  return <section className="candidate-section">
    <div className="candidate-section-heading"><div><span className="section-kicker">SELEÇÃO LOCAL</span><h2>Candidatos editoriais</h2><p>Notas explicam potencial editorial; não são previsão de viralização.</p></div>
      {hasTranscript && <form className="analysis-form" onSubmit={createAnalysis}><label>Tipo de conteúdo<select name="contentType" defaultValue="auto">{contentTypes.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label><label>Top N<input name="candidateCount" type="number" min="1" max="25" defaultValue="10"/></label><button className="primary" disabled={working}>{working ? 'Processando…' : 'Analisar transcrição'}</button></form>}
    </div>
    {error && <div className="notice error">{error}<button onClick={() => setError('')}>×</button></div>}
    {job && <div className="analysis-progress"><div><strong>Análise local em andamento</strong><span>{job.progress}%</span></div><progress max="100" value={job.progress}/><button className="danger-button" onClick={cancelAnalysis}>Cancelar análise</button></div>}
    {!hasTranscript ? <div className="empty-clips">Transcreva o projeto para habilitar a análise por palavras.</div> : <>
      {!!runs.length && <div className="analysis-history"><label>Execução<select value={activeRunId} onChange={async event => { setActiveRunId(event.target.value); try { await loadCandidates(event.target.value) } catch (reason) { setError((reason as Error).message) } }}>{runs.map(run => <option value={run.id} key={run.id}>{new Date(run.createdAt).toLocaleString('pt-BR')} · {run.status} · {run.effectiveContentType}</option>)}</select></label>{activeRun && <div><span className={`status ${activeRun.status}`}>{activeRun.status.replaceAll('_', ' ')}</span><span>{activeRun.contentTypeSource === 'manual' ? 'tipo manual' : 'sugestão automática'}: <b>{activeRun.effectiveContentType}</b></span><span>{activeRun.completedChunks}/{activeRun.totalChunks} janelas · {activeRun.candidateCount} candidatos</span>{activeRun.failedChunks > 0 && <span>{activeRun.failedChunks} janelas com erro</span>}</div>}</div>}
      <div className="candidate-grid">{candidates.map(candidate => <CandidateCard key={`${candidate.id}-${candidate.reviewState}-${candidate.startSeconds}-${candidate.promotedClipId || ''}`} candidate={candidate} busy={working} onPreview={onPreview} onReview={review} onPromote={promote}/>)}{!runs.length && <div className="empty-clips">Nenhuma análise ainda. Escolha o tipo de conteúdo e execute o Ollama local.</div>}{!!runs.length && !candidates.length && <div className="empty-clips">Esta execução não produziu candidatos válidos.</div>}</div>
    </>}
  </section>
}
