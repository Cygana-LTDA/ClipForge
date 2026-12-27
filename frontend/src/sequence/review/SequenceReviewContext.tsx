import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API, request } from '../../shared/projectMedia'
import type { AssemblyResult, RevisionInfo, SequenceRevision } from '../base/sequenceAssembly'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { jsonPost, reviewIsActive, reviewModeName, reviewStatusText } from '../base/sequenceReviewApi'
import type { ReviewJob, ReviewMode, ReviewStatus } from '../base/sequenceReviewApi'

type FrameWindow = { startFrame: number; endFrame: number }
type ContextQuery = FrameWindow & { baseRevisionId?: string; transcriptId?: string; jobId?: string }
type Evidence = { href: string; sha256: string; boardIndex: number | null }
type Word = { index: number; text: string }
type Speech = FrameWindow & {
  segmentId: string; transcriptRevisionId: string | null; status: 'available' | 'unlinked' | 'unavailable'
  firstWordIndex: number | null; lastWordIndex: number | null; omittedWords: number; words: Word[]
}
type Alert = { id: string; kind: string; priority: string; clock: string; start: number; end: number; decision: string | null; href: string }
type ContextJob = FrameWindow & {
  id: string; mode: ReviewMode; status: ReviewStatus; progress: number; error: string | null
  cacheStatus: string | null; href: string; waitHref: string; cancelHref: string | null; artifact: Evidence | null
}
type ReviewContext = {
  revision: { id: string; number: number }
  source: { fileName: string; sha256: string }
  window: FrameWindow
  changes: { baseRevisionId: string; diff: AssemblyResult['diff'] } | null
  speech: Speech[]
  broll?: (FrameWindow & { id: string; assetId: string; sha256: string; title: string; creator: string; license: string })[]
  frames: { role: 'opening' | 'change' | 'ending'; frame: number | null; evidence: Evidence | null }[]
  perception: { coverage: FrameWindow; alerts: Alert[]; href: string; jobId: string } | null
  qc: { coverage: FrameWindow; status: string; findings: { index: number; code: string; severity: string }[]; href: string; jobId: string } | null
  jobs: ContextJob[]
  omitted: { kind: string; count: number | null; reason: string }[]
  links: { self: string; transcripts: string; reviews: string; maxFrames: number }
}
type Transcript = { id: string; wordCount: number; isCurrent: boolean }
type WordPage = { words: (Word & { startSeconds: number; endSeconds: number })[] }

const roles = { opening: 'Abertura', change: 'Mudança', ending: 'Desfecho' }
const alertNames: Record<string, string> = {
  scene_cut: 'Mudança de cena', silence: 'Silêncio', video_gap: 'Lacuna de vídeo', audio_gap: 'Lacuna de áudio',
}
const qcNames: Record<string, string> = { pass: 'Aprovado no QC', review: 'Revisão necessária', fail: 'Falhou no QC' }
const href = (path: string) => new URL(path, API).href
const apiPath = (path: string) => path.slice('/api'.length)
const range = ({ startFrame, endFrame }: FrameWindow) => startFrame + '–' + endFrame

function initialQuery(duration: number): ContextQuery {
  const params = new URLSearchParams(window.location.search)
  return {
    startFrame: Number(params.get('contextStart') ?? 0),
    endFrame: Number(params.get('contextEnd') ?? Math.min(300, duration)),
    baseRevisionId: params.get('contextBase') ?? undefined,
    transcriptId: params.get('contextTranscript') ?? undefined,
    jobId: params.get('contextJob') ?? undefined,
  }
}

function queryString(query: ContextQuery) {
  return new URLSearchParams(Object.entries(query).flatMap(([key, value]) =>
    value === undefined ? [] : [[key, String(value)]])).toString()
}

export default function SequenceReviewContext({ path, revision, history }: {
  path: string; revision: SequenceRevision; history: RevisionInfo[]
}) {
  const duration = revision.document.durationFrames
  const sectionId = useId()
  const panel = useRef<HTMLElement>(null)
  const { format } = useSequenceScreen()
  const [query, setQuery] = useState(() => initialQuery(duration))
  const [start, setStart] = useState(String(query.startFrame))
  const [end, setEnd] = useState(String(query.endFrame))
  const [base, setBase] = useState(query.baseRevisionId ?? '')
  const [transcript, setTranscript] = useState(query.transcriptId ?? '')
  const [transcripts, setTranscripts] = useState<Transcript[] | null>(null)
  const [transcriptLoads, setTranscriptLoads] = useState(0)
  const [transcriptError, setTranscriptError] = useState('')
  const [data, setData] = useState<ReviewContext | null>(null)
  const [reload, setReload] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const [failure, setFailure] = useState('')
  const [watch, setWatch] = useState<ContextJob | null>(null)
  const [live, setLive] = useState<ContextJob | null>(null)
  const requestIdentity = useRef<{ key: string; id: string } | null>(null)
  const contextPath = path + '/review-context?' + queryString(query)

  useEffect(() => {
    if (window.location.hash !== '#sequence-review-context') return
    const frame = window.requestAnimationFrame(() => {
      panel.current?.focus({ preventScroll: true })
      panel.current?.scrollIntoView({ block: 'start' })
    })
    return () => window.cancelAnimationFrame(frame)
  }, [])

  useEffect(() => {
    if (duration === 0) return
    const controller = new AbortController()
    void request<ReviewContext>(contextPath, { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(error => { if (!controller.signal.aborted) setFailure((error as Error).message) })
    return () => controller.abort()
  }, [contextPath, duration, reload])

  useEffect(() => {
    if (!transcriptLoads || !data?.links.transcripts) return
    const controller = new AbortController()
    void request<Transcript[]>(apiPath(data.links.transcripts), { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setTranscripts(result) })
      .catch(error => { if (!controller.signal.aborted) setTranscriptError((error as Error).message) })
    return () => controller.abort()
  }, [data?.links.transcripts, transcriptLoads])

  useEffect(() => {
    if (!watch) return
    const controller = new AbortController()
    const selected = watch
    void follow().catch(error => {
      if (!controller.signal.aborted) { setFailure((error as Error).message); setWatch(null) }
    })
    return () => controller.abort()

    async function follow() {
      let current = selected
      while (reviewIsActive(current) && !controller.signal.aborted) {
        const next: ReviewJob = await request(apiPath(current.waitHref) +
          '?afterStatus=' + current.status + '&afterProgress=' + current.progress, { signal: controller.signal })
        if (controller.signal.aborted) return
        current = { ...current, status: next.status, progress: next.progress, error: next.error ?? null,
          cacheStatus: next.cacheStatus ?? null }
        setLive(current)
      }
      setWatch(null)
      setReload(value => value + 1)
    }
  }, [watch])

  function load(next: ContextQuery) {
    setFailure('')
    setData(null)
    setWatch(null)
    setLive(null)
    setQuery(next)
    setReload(value => value + 1)
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    load({ startFrame: Number(start), endFrame: Number(end), baseRevisionId: base || undefined, transcriptId: transcript || undefined })
  }

  function expand() {
    if (!data) return
    const { startFrame, endFrame } = data.window
    const room = data.links.maxFrames - (endFrame - startFrame)
    const before = Math.min(startFrame, 90, Math.ceil(room / 2))
    const after = Math.min(duration - endFrame, 90, room - before)
    const nextStart = startFrame - Math.min(startFrame, 90, room - after)
    const nextEnd = endFrame + after
    setStart(String(nextStart))
    setEnd(String(nextEnd))
    load({ ...query, startFrame: nextStart, endFrame: nextEnd, jobId: undefined })
  }

  async function schedule(mode: ReviewMode, frame?: number) {
    if (!data || submitting) return
    setSubmitting(true)
    setFailure('')
    const spec = { mode, startFrame: frame ?? data.window.startFrame, endFrame: frame === undefined ? data.window.endFrame : undefined }
    const key = JSON.stringify(spec)
    const id = requestIdentity.current?.key === key ? requestIdentity.current.id : crypto.randomUUID()
    requestIdentity.current = { key, id }
    try {
      const result = await request<ReviewJob>(apiPath(data.links.reviews), jsonPost({
        schema: 'clipforge.sequence-review', version: 1, requestId: id, ...spec,
      }))
      requestIdentity.current = null
      const jobPath = data.links.reviews + '/' + result.id
      const job: ContextJob = {
        startFrame: result.spec.startFrame, endFrame: result.spec.endFrame,
        id: result.id, mode, status: result.status, progress: result.progress, error: result.error ?? null,
        cacheStatus: result.cacheStatus ?? null, href: jobPath, waitHref: jobPath + '/wait',
        cancelHref: '/api/jobs/' + result.id + '/cancel', artifact: null,
      }
      setLive(job)
      setQuery(previous => ({ ...previous, jobId: result.id }))
      setWatch(reviewIsActive(job) ? job : null)
      setReload(value => value + 1)
    } catch (error) { setFailure((error as Error).message) }
    finally { setSubmitting(false) }
  }

  async function cancel(job: ContextJob) {
    if (!job.cancelHref) return
    setFailure('')
    try {
      const result = await request<{ status: ReviewStatus; progress: number; errorMessage?: string }>(
        apiPath(job.cancelHref), { method: 'POST' })
      const latest = { ...job, status: result.status, progress: result.progress, error: result.errorMessage ?? null }
      setLive(latest)
      setWatch(reviewIsActive(latest) ? latest : null)
      setReload(value => value + 1)
    } catch (error) { setFailure((error as Error).message) }
  }

  function pageLink(current: ContextQuery) {
    const url = new URL(window.location.href)
    url.searchParams.set('sequenceRevision', revision.revision.id)
    url.searchParams.set('contextStart', String(current.startFrame))
    url.searchParams.set('contextEnd', String(current.endFrame))
    for (const [key, value] of Object.entries({
      contextBase: current.baseRevisionId, contextTranscript: current.transcriptId, contextJob: current.jobId,
    })) {
      if (value) url.searchParams.set(key, value)
      else url.searchParams.delete(key)
    }
    url.hash = 'sequence-review-context'
    return url.href
  }

  if (!duration) return null
  const visibleJobs = data?.jobs.map(job => job.id === live?.id && reviewIsActive(job) &&
    (watch?.id === job.id || !reviewIsActive(live)) ? { ...live, artifact: job.artifact } : job) ?? []
  if (live && !visibleJobs.some(job => job.id === live.id)) visibleJobs.unshift(live)

  return <section ref={panel} tabIndex={-1} className="sequence-review sequence-context"
    id="sequence-review-context" aria-labelledby={sectionId}>
    <h3 id={sectionId}>Pacote compacto de revisão</h3>
    <form className="sequence-review-form" onSubmit={submit}>
      <label>Quadro inicial do pacote
        <input type="number" min={0} max={duration - 1} step={1} required value={start} onChange={event => setStart(event.target.value)} />
      </label>
      <label>Fim exclusivo do pacote
        <input type="number" min={Number(start) + 1} max={Math.min(duration, Number(start) + 900)} step={1}
          required value={end} onChange={event => setEnd(event.target.value)} />
      </label>
      <label>Revisão-base
        <select value={base} onChange={event => setBase(event.target.value)}>
          <option value="">Versão anterior</option>
          {history.filter(item => item.id !== revision.revision.id).map(item =>
            <option key={item.id} value={item.id}>v{item.number} · {item.name}</option>)}
        </select>
      </label>
      <button type="submit" className="primary" disabled={submitting}>Consultar pacote</button>
    </form>
    {!data && !failure && <p role="status">Carregando pacote de revisão…</p>}
    {failure && <div className="sequence-feedback"><p role="alert">{failure}</p>
      <button className="secondary" type="button" onClick={() => { setFailure(''); setReload(value => value + 1) }}>Recarregar pacote</button></div>}
    {watch && <div className="sequence-heading">
      <p role="status">{reviewModeName(watch.mode, format.name)} · {reviewStatusText(live?.status ?? watch.status, live?.progress ?? watch.progress)}</p>
      <button className="secondary" type="button" onClick={() => {
        setWatch(null)
        setReload(value => value + 1)
      }}>Parar acompanhamento</button>
      <button className="secondary" type="button" onClick={() => void cancel(live ?? watch)}>Cancelar execução acompanhada</button>
    </div>}
    {data && <>
      <p>v{data.revision.number} · {data.source.fileName} · quadros {range(data.window)}</p>
      {!!data.broll?.length && <details className="finish-details">
        <summary>B-roll nesta janela</summary>
        <ul>{data.broll.map(item => <li key={item.id}>{item.title} · {item.creator} · {item.license} · quadros {range(item)}</li>)}</ul>
      </details>}
      <div className="assembly-actions">
        <button type="button" className="secondary" onClick={expand} disabled={submitting ||
          data.window.endFrame - data.window.startFrame >= data.links.maxFrames || (data.window.startFrame === 0 && data.window.endFrame === duration)}>
          Ampliar janela
        </button>
        <a href={pageLink(query)}>Link do trecho e da execução</a>
        <a href={href(data.links.self)} target="_blank" rel="noreferrer">Abrir pacote JSON</a>
      </div>
      <div className="sequence-context-frames">
        {data.frames.map(slot => <div key={slot.role}>
          <h4>{roles[slot.role]}{slot.frame !== null ? ' · quadro ' + slot.frame : ''}</h4>
          {slot.evidence
            ? <a href={href(slot.evidence.href)} target="_blank" rel="noreferrer">
              {slot.evidence.boardIndex === null ? 'Abrir PNG' : 'Abrir prancha · posição ' + (slot.evidence.boardIndex + 1)}
            </a>
            : slot.frame !== null
              ? <button className="secondary" type="button" disabled={submitting} onClick={() => void schedule('frame', slot.frame!)}>Gerar PNG</button>
              : <p>Sem mudança identificada na janela.</p>}
        </div>)}
      </div>
      <div className="assembly-actions">
        <button type="button" className="secondary" disabled={submitting} onClick={() => void schedule('perception')}>Analisar alertas</button>
        <button type="button" className="secondary" disabled={submitting} onClick={() => void schedule('qc')}>Executar QC da janela</button>
        <button type="button" className="secondary" disabled={submitting} onClick={() => void schedule('audio')}>Gerar WAV da janela</button>
      </div>
      <details>
        <summary>Texto literal indexado</summary>
        {!data.speech.length && <p>Sem trechos da fonte nesta janela.</p>}
        {data.speech.map(entry => <SpeechDetails key={entry.segmentId + ':' + range(data.window) + ':' + entry.transcriptRevisionId}
          path={path} speech={entry} />)}
        {data.speech.some(entry => entry.status === 'unlinked') && ((!transcriptLoads || transcriptError) ? <>
          {transcriptError && <p role="alert">{transcriptError}</p>}
          <button className="secondary" type="button" onClick={() => {
            setTranscriptError('')
            setTranscriptLoads(value => value + 1)
          }}>Listar transcrições compatíveis</button>
        </>
          : transcripts ? <div className="assembly-actions">
            <label>Transcrição para trechos sem vínculo
              <select value={transcript} onChange={event => setTranscript(event.target.value)}>
                <option value="">Selecione uma transcrição</option>
                {transcripts.map(entry => <option key={entry.id} value={entry.id}>
                  {entry.isCurrent ? 'Atual · ' : ''}{entry.id} · {entry.wordCount} palavras
                </option>)}
              </select>
            </label>
            {!transcripts.length && <p>Nenhuma revisão compatível está disponível.</p>}
            <button type="button" className="secondary" disabled={!transcript || submitting}
              onClick={() => load({ ...query, transcriptId: transcript })}>Consultar texto da transcrição</button>
          </div> : <p role="status">Consultando transcrições…</p>)}
      </details>
      <details>
        <summary>Mudanças desde a revisão-base</summary>
        {data.changes ? <ChangeDetails changes={data.changes} history={history} /> : <p>Esta versão não tem revisão-base.</p>}
      </details>
      <details>
        <summary>Alertas e QC{data.perception ? ' · ' + data.perception.alerts.length + ' alertas' : ''}</summary>
        {data.perception ? <>
          <p>Percepção · quadros {range(data.perception.coverage)} · <a href={href(data.perception.href)} target="_blank" rel="noreferrer">Relatório de percepção</a></p>
          {data.perception.alerts.length ? <ul>{data.perception.alerts.map(alert => <li key={alert.id}>
            <a href={href(alert.href)} target="_blank" rel="noreferrer">{alertNames[alert.kind] ?? alert.kind} · {alert.start}–{alert.end}</a>
            {' · ' + (alert.clock === 'sample' ? 'amostras' : 'quadros')}
            {alert.decision ? ' · ' + alert.decision : ''}
          </li>)}</ul> : <p>Sem alertas na parte analisada da janela.</p>}
        </> : <p>Percepção disponível depois da análise da janela.</p>}
        {data.qc ? <>
          <p>{qcNames[data.qc.status] ?? data.qc.status} · quadros {range(data.qc.coverage)} · <a href={href(data.qc.href)} target="_blank" rel="noreferrer">Relatório de QC</a></p>
          {data.qc.findings.length > 0 && <ul>{data.qc.findings.map(finding => <li key={finding.index}>{finding.code} · {finding.severity}</li>)}</ul>}
        </> : <p>Relatório de QC disponível depois da medição.</p>}
      </details>
      <details>
        <summary>Itens omitidos</summary>
        <ul>{data.omitted.map(item => <li key={item.kind}>{item.count !== null ? item.count + ' · ' : ''}{item.reason}</li>)}</ul>
      </details>
    </>}
    {visibleJobs.length > 0 && <div className="sequence-context-jobs">
      <h4>Execuções do trecho</h4>
      <ul>{visibleJobs.map(job => <li key={job.id}>
        <div className="sequence-heading">
          <strong>{reviewModeName(job.mode, format.name)} · {range(job)}</strong>
          <span role="status">{reviewStatusText(job.status, job.progress, job.cacheStatus)}</span>
        </div>
        {job.error && <p role={job.status === 'failed' ? 'alert' : 'status'}>{job.error}</p>}
        <div className="assembly-actions">
          <a href={pageLink({ ...query, jobId: job.id })} aria-label={'Retomar execução ' + reviewModeName(job.mode, format.name)}>Retomar execução</a>
          {reviewIsActive(job) && job.id !== watch?.id &&
            <button className="secondary" type="button" onClick={() => { setLive(job); setWatch(job) }}>Acompanhar</button>}
          {job.cancelHref && reviewIsActive(job) && job.id !== watch?.id &&
            <button className="secondary" type="button" onClick={() => void cancel(job)}>Cancelar execução</button>}
          {job.artifact && <a href={href(job.artifact.href)} target="_blank" rel="noreferrer">{job.mode === 'audio' ? 'Abrir WAV' : 'Abrir artefato'}</a>}
        </div>
        {job.mode === 'audio' && job.artifact && <audio controls preload="none" src={href(job.artifact.href)} aria-label="WAV da janela" />}
      </li>)}</ul>
    </div>}
  </section>
}

function ChangeDetails({ changes, history }: { changes: NonNullable<ReviewContext['changes']>; history: RevisionInfo[] }) {
  const previous = history.find(item => item.id === changes.baseRevisionId)
  const { diff } = changes
  const counts = ({ added, removed, changed }: AssemblyResult['diff']['segments']) =>
    added.length + ' adicionados · ' + removed.length + ' removidos · ' + changed.length + ' alterados'
  return <div>
    <p>{previous ? 'v' + previous.number + ' · ' + previous.name : changes.baseRevisionId}</p>
    <ul>
      <li>Duração · {diff.beforeFrames} → {diff.afterFrames} quadros</li>
      <li>Trechos · {counts(diff.segments)}</li>
      <li>Faixas · {counts(diff.tracks)}</li>
    </ul>
  </div>
}

function SpeechDetails({ path, speech }: { path: string; speech: Speech }) {
  const [words, setWords] = useState<WordPage | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const first = speech.firstWordIndex
  const last = speech.lastWordIndex
  const pageSize = 24
  const nextIndex = words?.words.at(-1)?.index

  async function show(from: number) {
    if (last === null) return
    setLoading(true)
    setError('')
    try {
      setWords(await request<WordPage>(path + '/transcripts/' + speech.transcriptRevisionId + '/words?startIndex=' + from +
        '&count=' + Math.min(pageSize, last - from + 1)))
    } catch (reason) { setError((reason as Error).message) }
    finally { setLoading(false) }
  }

  return <div className="sequence-context-speech">
    <p>Quadros {range(speech)}</p>
    {speech.status === 'unlinked' && <p>Trecho sem transcrição vinculada.</p>}
    {speech.status === 'unavailable' && <p>Transcrição vinculada indisponível.</p>}
    {speech.status === 'available' && <>
      {speech.words.length > 0 && <p className="sequence-context-literal">
        {speech.words.map(word => <span key={word.index}><sup>{word.index}</sup>{word.text}{' '}</span>)}
      </p>}
      {first === null && <p>Sem palavras da transcrição nesta janela.</p>}
      {error && <p role="alert">{error}</p>}
      {first !== null && <button type="button" className="secondary" disabled={loading} onClick={() => void show(first)}>Consultar palavras e tempos</button>}
      {loading && <p role="status">Carregando palavras…</p>}
      {words && <>
        <ol>{words.words.map(word => <li key={word.index} value={word.index}>{word.text} · {word.startSeconds}–{word.endSeconds} s</li>)}</ol>
        {nextIndex !== undefined && last !== null && nextIndex < last &&
          <button type="button" className="secondary" disabled={loading} onClick={() => void show(nextIndex + 1)}>Próximas palavras do trecho</button>}
      </>}
    </>}
  </div>
}
