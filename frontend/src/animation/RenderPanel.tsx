import { useEffect, useRef, useState } from 'react'
import type { ValidationIssue } from '@clipforge/animation'
import type { FrameFormat } from '../frameFormats'
import JobWaitReason from '../JobWaitReason'
import { AnimationApiError, animationApi, apiUrl, errorText, isAbort } from './animationApi'
import type { LintIssue, LintReport, RenderProfile, RenderStatus } from './animationApi'
import { draftSize, sizeLabel } from './documentFormat'
import { IssueItems } from './ValidationPanel'

/**
 * Draft and delivery renders of a SAVED revision (jobs are per revision and
 * profile). The API is idempotent: asking again returns the queued, running or
 * completed job, so the buttons simply repeat the request. The panel follows a
 * job with the long-poll route until it ends and shows progress, cancellation,
 * failure (renderer code, message, stderr) and the probe that admitted the MP4.
 *
 * Layout lint (docs/index.html#animacao-lint): a NEW delivery job is refused
 * with 422 `animation.lint_blocking` while the revision's lint has errors; the
 * card lists those issues. Draft never waits for the lint. "Rodar lint" asks
 * for the lint directly (cached by the API per revision and environment).
 */

type FocusIssue = (issue: ValidationIssue) => void

function IssueSplit({ issues, onFocus }: { issues: LintIssue[]; onFocus: FocusIssue }) {
  const errors = issues.filter(issue => issue.severity === 'error')
  const warnings = issues.filter(issue => issue.severity !== 'error')
  return <>
    {errors.length > 0 && <IssueItems issues={errors} onFocus={onFocus} />}
    {warnings.length > 0 && <>
      <h4>Avisos (não bloqueiam)</h4>
      <IssueItems issues={warnings} onFocus={onFocus} />
    </>}
  </>
}

function LintCard({ projectId, revisionId, onFocus }: { projectId: string; revisionId: string; onFocus: FocusIssue }) {
  const [report, setReport] = useState<LintReport | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const controller = useRef<AbortController | null>(null)
  // A lint takes about a minute; leaving the revision aborts the request.
  useEffect(() => () => controller.current?.abort(), [])

  async function run() {
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setBusy(true); setError('')
    try {
      const next = await animationApi.lint(projectId, revisionId, current.signal)
      if (!current.signal.aborted) setReport(next)
    } catch (err) {
      if (!isAbort(err) && !current.signal.aborted) setError(errorText(err))
    } finally {
      if (!current.signal.aborted) setBusy(false)
    }
  }

  return <article className="animation-render-card" aria-busy={busy}>
    <header>
      <h3>Lint de layout</h3>
      {report && <span className="animation-badge" data-status={report.blocking ? 'failed' : 'completed'}>{report.blocking ? 'bloqueia a entrega' : 'entrega liberada'}</span>}
    </header>
    <div className="animation-row">
      <button type="button" disabled={busy} onClick={() => void run()}>{busy ? 'Rodando o lint…' : report ? 'Rodar lint de novo' : 'Rodar lint'}</button>
    </div>
    {busy && <p role="status" className="animation-muted">Medindo a revisão no navegador (cerca de 1 min; espera a vaga do Chromium).</p>}
    {error && <p role="alert" className="animation-error">{error}</p>}
    {report && !busy && <>
      <p role="status" className={report.blocking ? 'animation-error' : 'animation-ok'}>
        {report.errors} {report.errors === 1 ? 'erro' : 'erros'} · {report.warnings} {report.warnings === 1 ? 'aviso' : 'avisos'}
        <span className="animation-muted"> · {report.layoutFrames} quadros medidos, {report.motionFrames} de movimento{report.cached ? ' · do cache' : ''}</span>
      </p>
      {report.issues.length > 0 ? <IssueSplit issues={report.issues} onFocus={onFocus} /> : <p className="animation-ok">Sem issues de lint.</p>}
      <p className="animation-muted">{report.next}</p>
    </>}
  </article>
}

const profiles: { id: RenderProfile; label: string; size: (format: FrameFormat) => string }[] = [
  { id: 'draft', label: 'Rascunho', size: (format: FrameFormat) => sizeLabel(draftSize(format)) },
  { id: 'delivery', label: 'Entrega', size: (format: FrameFormat) => sizeLabel(format) },
]

const terminal = (status: string) => status === 'completed' || status === 'failed' || status === 'cancelled'

const stageLabels: Record<string, string> = {
  preparing: 'preparando', capture: 'capturando quadros', concat: 'juntando trechos', mux: 'multiplexando', probing: 'conferindo o MP4',
}

const statusLabels: Record<string, string> = {
  queued: 'na fila', running: 'renderizando', completed: 'concluído', failed: 'falhou', cancelled: 'cancelado',
}

function ProfileCard({ format, projectId, revisionId, profile, initialJob, onFocus }: { format: FrameFormat; projectId: string; revisionId: string; profile: typeof profiles[number]; initialJob?: string; onFocus: FocusIssue }) {
  const [status, setStatus] = useState<RenderStatus | null>(null)
  const [jobId, setJobId] = useState(initialJob)
  const [busy, setBusy] = useState<'' | 'start' | 'cancel' | 'load'>(initialJob ? 'load' : '')
  const [error, setError] = useState('')
  /** Issues of a 422 `animation.lint_blocking` answer to the last delivery request. */
  const [lintBlocked, setLintBlocked] = useState<LintIssue[] | null>(null)
  const alive = useRef(true)
  // Set again on mount: StrictMode runs mount → unmount → mount in development.
  useEffect(() => {
    alive.current = true
    return () => { alive.current = false }
  }, [])

  // Follows the job until it ends. The long-poll route only returns early on a
  // STATUS change, so it is used while the job waits in the queue; while it
  // runs, a plain read every second keeps the progress and stage current.
  useEffect(() => {
    if (!jobId) return
    const controller = new AbortController()
    void (async () => {
      try {
        let current = await animationApi.render(jobId, controller.signal)
        setStatus(current)
        setBusy(state => (state === 'load' ? '' : state))
        while (!terminal(current.job.status)) {
          if (current.job.status === 'queued') current = await animationApi.waitRender(jobId, controller.signal)
          else {
            await new Promise<void>((resolve, reject) => {
              const timer = window.setTimeout(resolve, 1000)
              controller.signal.addEventListener('abort', () => { window.clearTimeout(timer); reject(new DOMException('aborted', 'AbortError')) }, { once: true })
            })
            current = await animationApi.render(jobId, controller.signal)
          }
          setStatus(current)
        }
      } catch (err) {
        if (isAbort(err)) return
        setError(errorText(err))
        setBusy('')
      }
    })()
    return () => controller.abort()
  }, [jobId])

  async function start() {
    setBusy('start'); setError(''); setLintBlocked(null)
    try {
      const next = await animationApi.startRender(projectId, revisionId, profile.id)
      if (!alive.current) return
      setStatus(next)
      setJobId(next.job.id)
    } catch (err) {
      if (!alive.current) return
      setError(errorText(err))
      if (err instanceof AnimationApiError && err.code === 'animation.lint_blocking') setLintBlocked(err.issues ?? [])
    } finally {
      if (alive.current) setBusy('')
    }
  }

  async function cancel() {
    if (!jobId) return
    setBusy('cancel'); setError('')
    try {
      setStatus(await animationApi.cancelRender(jobId))
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy('')
    }
  }

  const job = status?.job
  const active = !!job && !terminal(job.status)
  const output = status?.output
  const failure = status?.failure

  return <article className="animation-render-card" aria-busy={active || busy !== ''}>
    <header>
      <h3>{profile.label} <span className="animation-muted">{profile.size(format)}</span></h3>
      {job && <span className="animation-badge" data-status={job.status}>{statusLabels[job.status] ?? job.status}</span>}
    </header>
    <div className="animation-row">
      <button type="button" className="animation-primary" disabled={busy !== '' || active} onClick={() => void start()}>
        {busy === 'start' ? 'Pedindo…' : job?.status === 'completed' ? 'Pedir de novo' : 'Renderizar ' + profile.label.toLowerCase()}
      </button>
      {active && <button type="button" disabled={busy === 'cancel'} onClick={() => void cancel()}>{busy === 'cancel' ? 'Cancelando…' : 'Cancelar'}</button>}
    </div>
    {busy === 'load' && <p role="status" className="animation-muted">Carregando o job existente…</p>}
    {error && <p role="alert" className="animation-error">{error}</p>}
    {lintBlocked && <div className="animation-server-issues">
      <h4>Lint de layout bloqueou a entrega (422)</h4>
      <IssueSplit issues={lintBlocked} onFocus={onFocus} />
      <p className="animation-muted">Corrija cada path e salve uma revisão nova. O rascunho continua permitido.</p>
    </div>}
    {active && job && <div role="status">
      <progress max={100} value={job.progress}>{job.progress}%</progress>
      <p className="animation-muted">{job.progress}% · {job.stage ? stageLabels[job.stage] ?? job.stage : job.status === 'queued' ? 'na fila' : 'iniciando'}</p>
      <JobWaitReason jobId={job.id} status={job.status} className="animation-muted" />
    </div>}
    {job?.status === 'cancelled' && <p className="animation-muted">Cancelado; os parciais foram apagados.</p>}
    {failure && <div className="animation-failure" role="alert">
      <p><code>{failure.code}</code> {failure.message}{failure.exitCode !== null ? ' (saída ' + failure.exitCode + ')' : ''}</p>
      {status?.next && <p className="animation-muted">{status.next}</p>}
      {failure.stderrTail.length > 0 && <details><summary>stderr ({failure.stderrTail.length} linhas)</summary><pre>{failure.stderrTail.join('\n')}</pre></details>}
      {failure.detail != null && <details><summary>Detalhe</summary><pre>{JSON.stringify(failure.detail, null, 2)}</pre></details>}
    </div>}
    {!failure && job?.status === 'failed' && job.errorMessage && <p role="alert" className="animation-error">{job.errorMessage}</p>}
    {output && <div className="animation-output">
      <video controls preload="metadata" src={apiUrl(output.video)} />
      <dl>
        <dt>Vídeo</dt><dd>{output.probe.videoCodec} · {output.probe.width}×{output.probe.height} · {output.probe.averageFrameRate ?? output.probe.frameRate} fps · {output.probe.frames ?? '?'} quadros · {output.probe.durationSeconds.toFixed(2)} s</dd>
        <dt>Cor</dt><dd>{[output.probe.pixelFormat, output.probe.colorSpace, output.probe.colorPrimaries, output.probe.colorTransfer, output.probe.colorRange].filter(Boolean).join(' · ')}</dd>
        <dt>Áudio</dt><dd>{output.probe.audioStreams ? output.probe.audioCodec + ' · ' + output.probe.audioSampleRate + ' Hz · ' + output.probe.audioChannels + ' canais' : 'sem áudio'}</dd>
        <dt>Render</dt><dd>{output.encoder ?? '?'} · captura {output.captureMethod ?? '?'}{output.elapsedMs != null ? ' · ' + (output.elapsedMs / 1000).toFixed(1) + ' s' : ''} · {(output.bytes / 1048576).toFixed(1)} MiB</dd>
        <dt>SHA-256</dt><dd><code>{output.sha256.slice(0, 16)}…</code></dd>
      </dl>
      {output.warnings.length > 0 && <ul className="animation-warnings">{output.warnings.map((warning, index) => <li key={index}><code>{warning.code}</code> {warning.message}</li>)}</ul>}
      <p className="animation-row">
        <a href={apiUrl(output.video)} target="_blank" rel="noreferrer">Abrir MP4</a>
        <a href={apiUrl(output.frameHashes)} target="_blank" rel="noreferrer">frame-hashes.json</a>
      </p>
      <p className="animation-muted">Renderizar ou aprovar não autoriza publicar: a publicação é decisão humana, fora do aplicativo.</p>
    </div>}
  </article>
}

export default function RenderPanel({ format, projectId, revisionId, revisionNumber, dirty, onFocus }: { format: FrameFormat; projectId: string; revisionId: string; revisionNumber: number; dirty: boolean; onFocus: FocusIssue }) {
  const [jobs, setJobs] = useState<{ revisionId: string; draft?: string; delivery?: string } | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    animationApi.revision(projectId, revisionId, controller.signal)
      .then(detail => { setJobs({ revisionId, ...detail.renders }); setError('') })
      .catch(err => { if (!isAbort(err)) setError(errorText(err)) })
    return () => controller.abort()
  }, [projectId, revisionId])

  return <section className="animation-panel" aria-labelledby="animation-render-title">
    <h2 id="animation-render-title">Render da revisão {revisionNumber}</h2>
    {dirty && <p className="animation-note">O editor tem alterações não salvas: o render usa a revisão {revisionNumber} como foi gravada.</p>}
    {error && <p role="alert" className="animation-error">{error}</p>}
    {!jobs && !error && <p role="status" className="animation-muted">Carregando os renders da revisão…</p>}
    {jobs && jobs.revisionId === revisionId && <div className="animation-render-grid">
      {profiles.map(profile => <ProfileCard key={revisionId + profile.id} format={format} projectId={projectId} revisionId={revisionId} profile={profile} initialJob={jobs[profile.id]} onFocus={onFocus} />)}
    </div>}
    <LintCard key={revisionId} projectId={projectId} revisionId={revisionId} onFocus={onFocus} />
  </section>
}
