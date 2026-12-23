import { useCallback, useEffect, useState } from 'react'
import { chosenAppearance, classicAppearance } from './clipAppearance'
import type { ClipAppearance } from './clipAppearance'
import ClipAppearanceFields from './ClipAppearanceFields'

const API = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

type AnalysisRun = {
  id: string; status: string; provider: string; model: string; contentType: string; effectiveContentType: string
  contentTypeSource: string; requestedCandidateCount: number; candidateCount: number; completedChunks: number
  totalChunks: number; failedChunks: number; audioSignalStatus: string; errorMessage?: string; createdAt: string
  validationErrors: ValidationError[]
}
type Candidate = {
  id: string; startSeconds: number; endSeconds: number; title: string; hook: string; justification: string
  narrativeRecipe: string; evidenceJson: string; editorialScore?: number; rankingPosition?: number
  rankingState: string; rankingExplanationJson: string; deduplicationState: string; deduplicationReason?: string
  reviewState: string; promotedClipId?: string; isFromCurrentTranscript: boolean
}
type RankingComponent = { name: string; score: number; effectiveWeight: number; source: string; available: boolean }
type RankingExplanation = { components?: RankingComponent[]; rejectionReasons?: string[]; notes?: string[] }
type Evidence = { text?: string; wordRange?: { startWordIndex: number; endWordIndex: number } }
type ValidationError = { code: string; path: string; message: string }
const limitFields = [
  { name: 'minimumDurationSeconds', label: 'Duração mínima (s)', initial: '15', min: 1, max: 180, step: 1 },
  { name: 'maximumDurationSeconds', label: 'Duração máxima (s)', initial: '75', min: 1, max: 180, step: 1 },
  { name: 'minimumSpokenWordCount', label: 'Mínimo de palavras', initial: '8', min: 1, max: undefined, step: 1 },
  { name: 'minimumSpeechCoverageRatio', label: 'Parte do trecho com fala (0 a 1)', initial: '0,35', min: 0, max: 1, step: 0.05 },
]
type ImportResponse = { analysis: AnalysisRun; errors: ValidationError[]; alreadyImported: boolean }
type QualityEvaluationInput = {
  schemaVersion: 1; cohort: string; evaluator: string; completenessScore: number; hookStrengthScore: number
  payoffScore: number; boundaryScore: number; redundancyState: string; redundantWithCandidateId: string | null
  reasonCodes: string[]; notes: string | null
}
type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean'
const captionStyleLabels: Record<CaptionStyle, string> = { karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean' }

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { error?: string; detail?: string; errors?: ValidationError[] }
    const details = body.errors?.slice(0, 3).map(item => `${item.path}: ${item.message}`).join(' · ')
    throw new Error([body.error || body.detail || `Falha na requisição (${response.status})`, details].filter(Boolean).join(' — '))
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

const qualityReasonLabels: Record<string, string> = {
  missing_context: 'Contexto ausente', weak_hook: 'Gancho fraco', missing_payoff: 'Payoff ausente',
  start_too_early: 'Início cedo', start_too_late: 'Início tarde', end_too_early: 'Fim cedo',
  end_too_late: 'Fim tarde', redundant: 'Redundante', unclear: 'Pouco claro', low_value: 'Baixo valor', other: 'Outro'
}

function CandidateCard({ candidate, busy, onPreview, onReview, onPromote, onEvaluate }: {
  candidate: Candidate; busy: boolean
  onPreview: (start: number, end: number) => void
  onReview: (candidate: Candidate, state: string, start: number, end: number, captionStyle: CaptionStyle, appearance: ClipAppearance | null) => Promise<void>
  onPromote: (candidate: Candidate, subtitles: boolean, captionStyle: CaptionStyle, appearance: ClipAppearance | null) => Promise<void>
  onEvaluate: (candidate: Candidate, input: QualityEvaluationInput) => Promise<void>
}) {
  const [start, setStart] = useState(candidate.startSeconds)
  const [end, setEnd] = useState(candidate.endSeconds)
  const [subtitles, setSubtitles] = useState(true)
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>('karaoke')
  const [appearance, setAppearance] = useState(classicAppearance)
  const look = chosenAppearance(appearance) ?? null
  const [cohort, setCohort] = useState('p3-pilot-v1')
  const [evaluator, setEvaluator] = useState('human')
  const [qualityScores, setQualityScores] = useState({ completeness: '', hook: '', payoff: '', boundary: '' })
  const [redundancy, setRedundancy] = useState('distinct')
  const [reasonCodes, setReasonCodes] = useState<string[]>([])
  const [qualityNotes, setQualityNotes] = useState('')
  const [qualitySaved, setQualitySaved] = useState(false)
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
      {changed && <button className="mini-button" type="button" disabled={busy || promoted} onClick={() => onReview(candidate, candidate.reviewState, start, end, captionStyle, look)}>Salvar ajuste</button>}
    </div>
    {!promoted && <details><summary>Aparência do corte</summary><ClipAppearanceFields value={appearance} onChange={setAppearance} /></details>}
    <div className="candidate-actions">
      {!promoted && candidate.reviewState !== 'approved' && <><label>Layout<select value={captionStyle} onChange={event => setCaptionStyle(event.target.value as CaptionStyle)}>{(Object.keys(captionStyleLabels) as CaptionStyle[]).map(style => <option value={style} key={style}>{captionStyleLabels[style]}</option>)}</select></label><button className="approve-button" disabled={busy} onClick={() => onReview(candidate, 'approved', start, end, captionStyle, look)}>✓ Aprovar e renderizar</button></>}
      {!promoted && candidate.reviewState !== 'rejected' && <button className="reject-button" disabled={busy} onClick={() => onReview(candidate, 'rejected', start, end, captionStyle, look)}>× Rejeitar</button>}
      {candidate.reviewState === 'approved' && !promoted && <><label className="check"><input type="checkbox" checked={subtitles} onChange={event => setSubtitles(event.target.checked)}/><span>Legendas animadas</span></label><label>Layout<select value={captionStyle} onChange={event => setCaptionStyle(event.target.value as CaptionStyle)}>{(Object.keys(captionStyleLabels) as CaptionStyle[]).map(style => <option value={style} key={style}>{captionStyleLabels[style]}</option>)}</select></label><button className="primary" disabled={busy || !candidate.isFromCurrentTranscript} onClick={() => onPromote(candidate, subtitles, captionStyle, look)}>Criar e renderizar</button></>}
      {candidate.reviewState === 'rejected' && !promoted && <button className="mini-button" disabled={busy} onClick={() => onReview(candidate, 'pending', start, end, captionStyle, look)}>Restaurar revisão</button>}
      {promoted && <span className="promoted-label">✓ Corte criado · renderização automática na fila</span>}
    </div>
    <details className="quality-evaluation">
      <summary>Avaliação humana P3 {qualitySaved && <span>✓ registrada</span>}</summary>
      <p>Preencha somente após assistir ao trecho. Cada envio cria uma revisão imutável; o relatório usa a avaliação mais recente deste avaliador.</p>
      <div className="quality-meta"><label>Coorte<input value={cohort} onChange={event => setCohort(event.target.value)}/></label><label>Avaliador<input value={evaluator} onChange={event => setEvaluator(event.target.value)}/></label></div>
      <div className="quality-scores">{([
        ['completeness', 'Completude'], ['hook', 'Gancho'], ['payoff', 'Payoff'], ['boundary', 'Bordas']
      ] as const).map(([key, label]) => <label key={key}>{label}<select value={qualityScores[key]} onChange={event => setQualityScores(current => ({ ...current, [key]: event.target.value }))}><option value="">—</option>{[1, 2, 3, 4, 5].map(score => <option value={score} key={score}>{score}</option>)}</select></label>)}</div>
      <label>Redundância<select value={redundancy} onChange={event => setRedundancy(event.target.value)}><option value="distinct">Distinto</option><option value="redundant">Redundante</option><option value="uncertain">Incerto</option></select></label>
      <fieldset><legend>Motivos observados</legend>{Object.entries(qualityReasonLabels).map(([code, label]) => <label className="check" key={code}><input type="checkbox" checked={reasonCodes.includes(code)} onChange={event => setReasonCodes(current => event.target.checked ? [...current, code] : current.filter(item => item !== code))}/><span>{label}</span></label>)}</fieldset>
      <label>Observações<textarea value={qualityNotes} maxLength={2000} onChange={event => setQualityNotes(event.target.value)} placeholder="Exemplo concreto do que funcionou ou falhou"/></label>
      <button className="secondary" type="button" disabled={busy || !cohort || !evaluator || Object.values(qualityScores).some(value => !value)} onClick={async () => {
        await onEvaluate(candidate, {
          schemaVersion: 1, cohort, evaluator,
          completenessScore: Number(qualityScores.completeness), hookStrengthScore: Number(qualityScores.hook),
          payoffScore: Number(qualityScores.payoff), boundaryScore: Number(qualityScores.boundary),
          redundancyState: redundancy, redundantWithCandidateId: null, reasonCodes, notes: qualityNotes.trim() || null
        })
        setQualitySaved(true)
      }}>Registrar avaliação</button>
    </details>
  </article>
}

export default function CandidateReviewPanel({ projectId, onPreview, onPromoted }: {
  projectId: string
  onPreview: (start: number, end: number) => void
  onPromoted: () => Promise<void>
}) {
  const [runs, setRuns] = useState<AnalysisRun[]>([])
  const [activeRunId, setActiveRunId] = useState('')
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const [limits, setLimits] = useState<Record<string, string>>({})
  const [importNotice, setImportNotice] = useState('')
  const [importErrors, setImportErrors] = useState<ValidationError[]>([])

  const loadCandidates = useCallback(async (runId: string) => {
    setCandidates(runId ? await request<Candidate[]>(`/analyses/${runId}/candidates`) : [])
  }, [])

  const refresh = useCallback(async (preferredRunId?: string) => {
    const list = await request<AnalysisRun[]>(`/projects/${projectId}/analyses`)
    setRuns(list)
    const nextId = preferredRunId && list.some(run => run.id === preferredRunId) ? preferredRunId : list[0]?.id || ''
    setActiveRunId(nextId)
    await loadCandidates(nextId)
  }, [loadCandidates, projectId])

  useEffect(() => {
    // Loading the selected project's persisted analyses is the external synchronization for this effect.
    // oxlint-disable-next-line react/set-state-in-effect
    void refresh().catch(reason => setError((reason as Error).message))
  }, [refresh])

  async function review(candidate: Candidate, state: string, start: number, end: number, captionStyle: CaptionStyle, appearance: ClipAppearance | null) {
    setWorking(true); setError('')
    try {
      await request(`/candidates/${candidate.id}/review`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ state, startSeconds: start, endSeconds: end, captionStyle, appearance }) })
      await Promise.all([loadCandidates(activeRunId), state === 'approved' ? onPromoted() : Promise.resolve()])
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false) }
  }

  async function promote(candidate: Candidate, subtitlesEnabled: boolean, captionStyle: CaptionStyle, appearance: ClipAppearance | null) {
    setWorking(true); setError('')
    try {
      await request(`/candidates/${candidate.id}/promote`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ subtitlesEnabled, captionStyle, appearance }) })
      await Promise.all([loadCandidates(activeRunId), onPromoted()])
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false) }
  }

  async function evaluate(candidate: Candidate, input: QualityEvaluationInput) {
    setWorking(true); setError('')
    try {
      await request(`/candidates/${candidate.id}/quality-evaluations`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input)
      })
    } catch (reason) { setError((reason as Error).message); throw reason }
    finally { setWorking(false) }
  }

  async function importCandidates(file: File) {
    setWorking(true); setError(''); setImportNotice(''); setImportErrors([])
    try {
      const response = await fetch(`${API}/projects/${projectId}/candidate-imports`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: await file.text()
      })
      const result = await response.json() as ImportResponse & { error?: string; detail?: string }
      setImportErrors(result.errors || [])
      if (!response.ok) throw new Error(result.error || result.detail || `Falha na importação (${response.status})`)
      await refresh(result.analysis.id)
      const rejected = result.errors.length ? ` ${result.errors.length} item(ns) inválido(s) foram rejeitados e permanecem listados no diagnóstico do lote.` : ''
      setImportNotice(result.alreadyImported ? `Este arquivo já havia sido importado; o lote existente foi aberto.${rejected}` : `Lote externo importado com ${result.analysis.candidateCount} candidato(s).${rejected}`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setWorking(false) }
  }

  const chosenLimits = Object.entries(limits).filter(([, value]) => value.trim())
  const packageUrl = `${API}/projects/${projectId}/analysis-package${chosenLimits.length ? `?${new URLSearchParams(chosenLimits)}` : ''}`
  const activeRun = runs.find(run => run.id === activeRunId)
  const displayedImportErrors = importErrors.length ? importErrors : activeRun?.validationErrors || []
  return <section className="candidate-section">
    <div className="candidate-section-heading"><div><span className="section-kicker">INTERCÂMBIO COM GPT</span><h2>Pacotes e candidatos</h2><p>Baixe a transcrição indexada, use-a com a Skill editorial e importe o JSON resultante. Os tempos serão sempre recalculados localmente.</p></div><div className="exchange-actions"><a className="secondary" href={packageUrl} download>↓ Baixar pacote</a><label className="primary exchange-upload">↑ Importar candidatos<input type="file" accept="application/json,.json" disabled={working} onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; if (file) void importCandidates(file) }}/></label></div></div>
    {error && <div className="notice error">{error}<button onClick={() => setError('')}>×</button></div>}
    <details className="candidate-limits"><summary><strong>Limites dos trechos</strong> · <span>{chosenLimits.length ? 'escolhidos para este pacote' : 'os do programa'}</span></summary>
      <p>Valem para o próximo pacote baixado. Campo vazio fica com o valor do programa.</p>
      {limitFields.map(field => <label key={field.name}>{field.label}
        <input type="number" min={field.min} max={field.max} step={field.step} placeholder={field.initial} value={limits[field.name] ?? ''}
          onChange={event => { const value = event.target.value; setLimits(current => ({ ...current, [field.name]: value })) }}/></label>)}
    </details>
    {importNotice && <div className="notice">{importNotice}<button onClick={() => setImportNotice('')}>×</button></div>}
    {!!displayedImportErrors.length && <details className="import-diagnostics" open={importErrors.length > 0}><summary><strong>Diagnóstico da importação</strong><span>{displayedImportErrors.length} erro(s) rejeitado(s), sem correção automática.</span></summary><ul>{displayedImportErrors.map((item, index) => <li key={`${item.path}-${item.code}-${index}`}><code>{item.path}</code><span>{item.message}</span><small>{item.code}</small></li>)}</ul></details>}
    <>
      {!!runs.length && <div className="analysis-history"><label>Lote<select value={activeRunId} onChange={async event => { setActiveRunId(event.target.value); try { await loadCandidates(event.target.value) } catch (reason) { setError((reason as Error).message) } }}>{runs.map(run => <option value={run.id} key={run.id}>{new Date(run.createdAt).toLocaleString('pt-BR')} · {run.provider === 'gpt-file-import' ? 'importado' : 'histórico'} · {run.status}</option>)}</select></label>{activeRun && <div><span className={`status ${activeRun.status}`}>{activeRun.status.replaceAll('_', ' ')}</span><span>{activeRun.provider === 'gpt-file-import' ? 'origem: arquivo externo validado' : <>tipo: <b>{activeRun.effectiveContentType}</b></>}</span><span>{activeRun.candidateCount} candidatos</span>{activeRun.failedChunks > 0 && <span>{activeRun.failedChunks} janelas com erro</span>}</div>}</div>}
      <div className="candidate-grid">{candidates.map(candidate => <CandidateCard key={`${candidate.id}-${candidate.reviewState}-${candidate.startSeconds}-${candidate.promotedClipId || ''}`} candidate={candidate} busy={working} onPreview={onPreview} onReview={review} onPromote={promote} onEvaluate={evaluate}/>)}{!runs.length && <div className="empty-clips">Não há lotes editoriais históricos neste projeto.</div>}{!!runs.length && !candidates.length && <div className="empty-clips">Esta execução não produziu candidatos válidos.</div>}</div>
    </>
  </section>
}
