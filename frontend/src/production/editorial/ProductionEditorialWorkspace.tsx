import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ProductionApiError } from '../../shared/productionMediaApi'
import {
  editorialExportPath, mutateEditorial, previewResearch, previewScript, readResearch, readResearchRevision, readScript, readScriptRevision,
} from './productionEditorialApi'
import type {
  EditorialDecision, EditorialRevisionSummary, EditorialStage, PendingEditorialCommand, ResearchDetail,
  ResearchDocument, ResearchPreview, ResearchRevision, ScriptDetail, ScriptDuration, ScriptPreview, ScriptRevision, ScriptVoiceDuration,
} from './productionEditorialApi'
import ScriptTextImport from './ScriptTextImport'
import './ProductionEditorialWorkspace.css'

const stageLabels = { research: 'Pesquisa', script: 'Roteiro em inglês' }
const ordinalDate = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const researchKinds = { verified: 'Verificada', conflicting: 'Evidências conflitantes', hypothesis: 'Hipótese', creative: 'Recurso criativo' }
const scriptKinds = { factual: 'Factual', hypothesis: 'Hipótese', dramatization: 'Dramatização', editorial: 'Editorial' }
const sectionKinds = { hook: 'Gancho', development: 'Desenvolvimento', payoff: 'Desfecho', conclusion: 'Conclusão', section: 'Bloco' }

function editorialError(error: unknown) {
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'A API local excedeu o tempo de resposta.'
  if (error instanceof TypeError) return 'A conexão com a API local caiu. Tente novamente.'
  return error instanceof Error ? error.message : 'A operação não pôde ser concluída.'
}

function durationText(milliseconds: number) {
  const seconds = Math.round(milliseconds / 1000)
  return `${Math.floor(seconds / 60)} min ${seconds % 60} s`
}

/** Where the rhythm came from, in words: the API's `baseline` names the measurement for whoever has to repeat it. */
function rhythmSource(voice: ScriptVoiceDuration | null | undefined) {
  if (!voice) return 'Ritmo padrão do idioma. Depois de escolher a voz da narração, a conta usa o ritmo dela.'
  const speed = voice.speed === 1 ? '' : `, na velocidade ${voice.speed.toLocaleString('pt-BR')}×`
  return voice.measured ? `Ritmo medido na voz ${voice.voice}${speed}. Fonte da medida: ${voice.duration.baseline}.` : `A voz ${voice.voice} ainda não tem ritmo medido: vale o padrão do idioma${speed}.`
}

function Duration({ duration: imported, voice }: { duration: ScriptDuration; voice?: ScriptVoiceDuration | null }) {
  const duration = voice?.duration ?? imported
  return <><dl className="editorial-duration">
    <div><dt>Duração estimada</dt><dd>{durationText(duration.estimatedMilliseconds)}</dd></div>
    <div><dt>Palavras</dt><dd>{duration.wordCount}</dd></div>
    <div><dt>Pausas</dt><dd>{durationText(duration.pauseMilliseconds)}</dd></div>
    <div><dt>Ritmo estimado</dt><dd>{duration.wordsPerMinute.toLocaleString('pt-BR')} palavras/min</dd></div>
    {duration.tolerancePercent != null && <div><dt>Tolerância</dt><dd>{duration.tolerancePercent}%</dd></div>}
  </dl><p className="editorial-rhythm" title={duration.baseline}>{rhythmSource(voice)}</p></>
}

function ResearchContent({ document }: { document: ResearchDocument }) {
  const sources = new Map(document.sources.map(source => [source.id, source]))
  return <div className="editorial-document">
    <details open>
      <summary>Afirmações ({document.claims.length})</summary>
      {document.claims.length > 0 ? <ol className="editorial-entries">
        {document.claims.map(claim => <li key={claim.id}>
          <div className="editorial-entry-heading"><strong>{claim.text}</strong><span className="production-status" data-status={claim.classification === 'conflicting' ? 'rejected' : undefined}>{researchKinds[claim.classification]}</span></div>
          <small>{claim.id}</small>
          {claim.note && <p>{claim.note}</p>}
          {claim.evidence.length > 0 && <ul className="editorial-evidence">
            {claim.evidence.map((evidence, index) => {
              const source = sources.get(evidence.sourceId)
              return <li key={`${evidence.sourceId}:${index}`}>
                {source && <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>}
                <blockquote>{evidence.excerpt}</blockquote>
              </li>
            })}
          </ul>}
        </li>)}
      </ol> : <p>Nenhuma afirmação registrada.</p>}
    </details>
    <details>
      <summary>Fontes ({document.sources.length})</summary>
      {document.sources.length > 0 ? <ul className="editorial-entries">
        {document.sources.map(source => <li key={source.id}>
          <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
          <small>{source.author && `${source.author} · `}Acesso em {source.accessedAt}</small>
          {source.note && <p>{source.note}</p>}
        </li>)}
      </ul> : <p>Nenhuma fonte registrada.</p>}
    </details>
    <details open={document.gaps.length > 0}>
      <summary>Lacunas ({document.gaps.length})</summary>
      {document.gaps.length > 0 ? <ul className="editorial-entries">{document.gaps.map(gap => <li key={gap.id}>{gap.description}</li>)}</ul>
        : <p>Nenhuma lacuna registrada.</p>}
    </details>
  </div>
}

function ScriptEvidence({ projectId, revision }: { projectId: string; revision: ScriptRevision }) {
  const [open, setOpen] = useState(false)
  const [research, setResearch] = useState<ResearchRevision>()
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const claimIds = new Set(revision.document.sections.flatMap(section => section.paragraphs.flatMap(paragraph => paragraph.claimIds)))

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    void readResearchRevision(projectId, revision.researchRevisionId, controller.signal).then(result => {
      if (!controller.signal.aborted) setResearch(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(editorialError(failure))
    })
    return () => controller.abort()
  }, [open, attempt, projectId, revision.researchRevisionId])

  if (!claimIds.size) return null
  const relevant = research?.document.claims.filter(claim => claimIds.has(claim.id))
  const sourceIds = new Set(relevant?.flatMap(claim => claim.evidence.map(evidence => evidence.sourceId)))
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Evidências da pesquisa vinculada</summary>
    {open && !research && !error && <p role="status">Consultando a revisão vinculada da pesquisa…</p>}
    {error && <div><p className="editorial-error" role="alert">{error}</p>
      <button className="production-button" type="button" onClick={() => { setError(''); setAttempt(value => value + 1) }}>Tentar novamente</button></div>}
    {research && relevant && <>
      <p>Pesquisa · Revisão {research.number}</p>
      <ResearchContent document={{ claims: relevant, sources: research.document.sources.filter(source => sourceIds.has(source.id)), gaps: [] }} />
    </>}
  </details>
}

function ScriptContent({ projectId, revision, voice }: { projectId: string; revision: ScriptRevision; voice?: ScriptVoiceDuration | null }) {
  return <div className="editorial-document">
    <h4 lang="en">{revision.document.title}</h4>
    <Duration duration={revision.duration} voice={voice} />
    <ol className="editorial-entries">
      {revision.document.sections.map(section => <li key={section.id}>
        <div className="editorial-entry-heading"><strong lang="en">{section.title}</strong><span className="production-status">{sectionKinds[section.kind]}</span></div>
        <ol className="editorial-paragraphs">{section.paragraphs.map(paragraph => <li key={paragraph.id}>
          <p lang="en">{paragraph.text}</p>
          <small>{scriptKinds[paragraph.kind]}{paragraph.pauseAfterMilliseconds > 0 && ` · Pausa de ${paragraph.pauseAfterMilliseconds / 1000} s`}</small>
          {paragraph.claimIds.length > 0 && <small>Afirmações vinculadas · {paragraph.claimIds.join(', ')}</small>}
        </li>)}</ol>
      </li>)}
    </ol>
    <ScriptEvidence key={revision.researchRevisionId} projectId={projectId} revision={revision} />
    <details>
      <summary>Glossário de pronúncia ({revision.document.glossary.length})</summary>
      {revision.document.glossary.length > 0 ? <dl className="editorial-glossary">
        {revision.document.glossary.map(entry => <div key={entry.term}>
          <dt>{entry.term}</dt><dd>{entry.pronunciation}{entry.note && <p>{entry.note}</p>}</dd>
        </div>)}
      </dl> : <p>Nenhum termo registrado.</p>}
    </details>
  </div>
}

function RevisionStatus({ revision }: { revision: EditorialRevisionSummary }) {
  const decision = revision.review?.decision
  return <span className="production-status" data-status={decision ?? 'pending_review'}>
    {decision === 'approved' ? 'Aprovada' : decision === 'rejected' ? 'Rejeitada' : 'Aguardando revisão'}
  </span>
}

function RevisionHeading({ revision }: { revision: EditorialRevisionSummary }) {
  return <><div className="editorial-entry-heading"><h3>Revisão {revision.number}</h3><RevisionStatus revision={revision} /></div>
    {revision.review?.reason && <p>{revision.review.reason}</p>}</>
}

function ReviewDialog({ stage, decision, revision, onClose, onConfirm }: {
  stage: EditorialStage; decision: EditorialDecision; revision: EditorialRevisionSummary; onClose: () => void; onConfirm: (reason?: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  const approved = decision === 'approved'
  const title = `${approved ? 'Aprovar' : 'Rejeitar'} ${stage === 'research' ? 'pesquisa' : 'roteiro'}`

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get('reason') ?? '').trim()
    dialog.current?.close()
    onConfirm(reason || undefined)
  }

  return <dialog ref={dialog} className="production-dialog" aria-labelledby={`${stage}-review-title`} onClose={onClose}>
    <form className="production-form" onSubmit={submit}>
      <h2 id={`${stage}-review-title`}>{title}</h2>
      <p>Confirme sua decisão sobre a revisão {revision.number}. A decisão ficará no histórico.</p>
      <label>Motivo (opcional)<textarea name="reason" rows={3} maxLength={1000} /></label>
      <div className="production-actions">
        <button className="production-button" type="button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button className={`production-button ${approved ? 'is-primary' : 'is-danger'}`} type="submit">{approved ? 'Confirmar aprovação' : 'Confirmar rejeição'}</button>
      </div>
    </form>
  </dialog>
}

function ImportPanel({ stage, projectId, canImport, disabled, onApply }: {
  stage: EditorialStage; projectId: string; canImport: boolean; disabled: boolean; onApply: (packageJson: string, requestId?: string) => Promise<boolean>;
}) {
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState<{ output: ResearchPreview | ScriptPreview; packageJson: string; requestId?: string }>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const controllerRef = useRef<AbortController | null>(null)
  useEffect(() => () => controllerRef.current?.abort(), [])
  const label = stage === 'research' ? 'pesquisa' : 'roteiro'

  async function validate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    const controller = new AbortController()
    controllerRef.current = controller
    setPreview(undefined)
    setError('')
    setBusy(true)
    try {
      const packageJson = await file.text()
      const parsed = JSON.parse(packageJson) as { actor?: { requestId?: string } } | null
      const output = stage === 'research' ? await previewResearch(projectId, packageJson, controller.signal) : await previewScript(projectId, packageJson, controller.signal)
      if (!controller.signal.aborted) setPreview({ output, packageJson, requestId: parsed?.actor?.requestId })
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof SyntaxError ? 'O arquivo contém JSON inválido.' : editorialError(failure))
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return <div className="editorial-exports">
    {(stage === 'research' || canImport) && <a className="production-button" href={editorialExportPath(projectId, stage)}>Exportar pacote de {label}</a>}
    <details className="editorial-collapsible">
      <summary>Importar {stage === 'research' ? 'dossiê' : 'roteiro'}</summary>
      <form className="production-form" onSubmit={event => void validate(event)}>
        <fieldset disabled={!canImport || disabled || busy}>
          <label>Pacote JSON de {label}<input type="file" accept="application/json,.json" onChange={event => {
            setFile(event.target.files?.[0]); setError(''); setPreview(undefined)
          }} /></label>
          <button className="production-button" type="submit" disabled={!file}>Validar pacote de {label}</button>
        </fieldset>
      </form>
      {!canImport && <p>Confira os bloqueios desta etapa antes de preparar o pacote.</p>}
      {busy && <p role="status">Validando pacote…</p>}
      {error && <p className="editorial-error" role="alert">{error}</p>}
      {preview && <div className="production-gate editorial-import-preview" role="region" aria-label={`Prévia de ${label}`}>
        <h3>Prévia do pacote</h3>
        {'sourceCount' in preview.output ? <>
          <p>{preview.output.sourceCount} fontes · {preview.output.claimCount} afirmações · {preview.output.gapCount} lacunas</p>
          {!!preview.output.blockers.length && <ul>{preview.output.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
        </> : <><p>Nova revisão {preview.output.nextRevisionNumber}</p><Duration duration={preview.output.duration} /></>}
        <button type="button" className="production-button is-primary" disabled={!canImport || disabled}
          onClick={() => void onApply(preview.packageJson, preview.requestId)}>Aplicar pacote de {label}</button>
      </div>}
    </details>
  </div>
}

function ReviewHistory({ stage, projectId, revisions, current, approvedId }: {
  stage: EditorialStage; projectId: string; revisions: EditorialRevisionSummary[]; current: ResearchRevision | ScriptRevision; approvedId: string | null;
}) {
  const [selected, setSelected] = useState<ResearchRevision | ScriptRevision>()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function select(revisionId: string) {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setSelected(undefined)
    setError('')
    setLoading(true)
    try {
      const revision = stage === 'research' ? await readResearchRevision(projectId, revisionId, controller.signal)
        : await readScriptRevision(projectId, revisionId, controller.signal)
      if (!controller.signal.aborted) setSelected(revision)
    } catch (failure) {
      if (!controller.signal.aborted) setError(editorialError(failure))
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  function content(revision: ResearchRevision | ScriptRevision): ReactNode {
    return 'duration' in revision ? <ScriptContent projectId={projectId} revision={revision} /> : <ResearchContent document={revision.document} />
  }

  return <details className="editorial-collapsible">
    <summary>Histórico de revisões ({revisions.length})</summary>
    <ol className="editorial-entries editorial-history">
      {revisions.slice().reverse().map(revision => <li key={revision.id}>
        <div className="editorial-entry-heading"><strong>Revisão {revision.number}{revision.id === current.id && ' · Atual'}
          {revision.id === approvedId && ' · Última aprovada'}</strong><RevisionStatus revision={revision} /></div>
        <time dateTime={revision.createdAt}>{ordinalDate.format(new Date(revision.createdAt))}</time>
        {revision.id !== current.id && <button type="button" className="production-button" onClick={() => void select(revision.id)}
          aria-label={`Comparar revisão ${revision.number}`}>Comparar com a atual</button>}
      </li>)}
    </ol>
    {loading && <p role="status">Consultando revisão…</p>}
    {error && <p className="editorial-error" role="alert">{error}</p>}
    {selected && <div className="editorial-compare">
      <article aria-label="Revisão anterior"><RevisionHeading revision={selected} />{content(selected)}</article>
      <article aria-label="Revisão atual"><RevisionHeading revision={current} />{content(current)}</article>
    </div>}
  </details>
}

function StagePanel({ stage, projectId, refreshKey, disabled, onChange }: {
  stage: EditorialStage; projectId: string; refreshKey?: string; disabled: boolean; onChange?: () => void;
}) {
  const [state, setState] = useState<ResearchDetail | ScriptDetail>()
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [feedback, setFeedback] = useState<{ kind: 'error' | 'success'; message: string }>()
  const [confirmation, setConfirmation] = useState<EditorialDecision>()
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState(false)
  const inFlight = useRef(false)
  const storageKey = `clipforge.editorial.pending:${editorialExportPath(projectId, stage)}`
  const [pending, setPending] = useState<PendingEditorialCommand | null>(() => {
    try { return JSON.parse(sessionStorage.getItem(storageKey) ?? 'null') as PendingEditorialCommand | null }
    catch { return null }
  })

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setLoading(true)
      setLoadError('')
      try {
        const value = stage === 'research' ? await readResearch(projectId, controller.signal) : await readScript(projectId, controller.signal)
        if (!controller.signal.aborted) setState(value)
      } catch (failure) {
        if (!controller.signal.aborted) setLoadError(editorialError(failure))
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void load()
    return () => controller.abort()
  }, [projectId, stage, refresh, refreshKey])

  function storePending(next: PendingEditorialCommand | null) {
    setPending(next)
    try {
      if (next) sessionStorage.setItem(storageKey, JSON.stringify(next))
      else sessionStorage.removeItem(storageKey)
    } catch {
      // Keep the same retry key in memory when storage is unavailable.
    }
  }

  async function run(operation: PendingEditorialCommand) {
    if (inFlight.current) return false
    inFlight.current = true
    setBusy(true)
    setFeedback(undefined)
    storePending(operation)
    try {
      const result = await mutateEditorial(projectId, stage, operation)
      setState(result)
      setFeedback({ kind: 'success', message: 'Operação registrada e confirmada no histórico.' })
      storePending(null)
      onChange?.()
      return true
    } catch (failure) {
      if (failure instanceof ProductionApiError && failure.status >= 400 && failure.status < 500 && failure.status !== 408 && failure.status !== 429) {
        storePending(null)
        setRefresh(value => value + 1)
      }
      setFeedback({ kind: 'error', message: editorialError(failure) })
      return false
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  const capabilities = state?.capabilities
  const current = state?.currentRevision
  const canImport = capabilities ? ('import' in capabilities ? capabilities.import : capabilities.canImport) : false
  const canReview = capabilities ? ('review' in capabilities ? capabilities.review : capabilities.canReview) : false
  const canApprove = capabilities ? ('approve' in capabilities ? capabilities.approve : capabilities.canReview) : false
  const label = stage === 'research' ? 'pesquisa' : 'roteiro'
  const locked = disabled || loading || !!loadError || busy || pending !== null

  return <section id={`editorial-${stage}`} className="production-panel editorial-stage" aria-labelledby={`editorial-${stage}-title`} aria-busy={loading || busy}>
    <div className="editorial-entry-heading">
      <h2 id={`editorial-${stage}-title`}>{stageLabels[stage]}</h2>
      <button className="production-button" type="button" disabled={loading || busy} onClick={() => setRefresh(value => value + 1)}>Atualizar {label}</button>
    </div>
    {loading && <p role="status">Consultando {label}…</p>}
    {loadError && <p className="production-feedback is-error" role="alert">{loadError}</p>}
    {feedback && <p className={`production-feedback is-${feedback.kind}`} role={feedback.kind === 'error' ? 'alert' : 'status'}>{feedback.message}</p>}
    {pending && <div className="production-feedback production-pending">
      <p role="status">{busy ? 'Confirmando a operação na API local…' : 'Há uma confirmação pendente.'}</p>
      {!busy && <button className="production-button" type="button" disabled={disabled || loading} onClick={() => void run(pending)}>Retomar operação de {label}</button>}
    </div>}
    {!!state?.blockers.length && <ul className="editorial-blocks">{state.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
    {state && <ImportPanel key={`${state.briefRevisionId}:${state.currentRevisionId}`} stage={stage} projectId={projectId}
      canImport={canImport} disabled={locked} onApply={(packageJson, requestId) => run({ key: crypto.randomUUID(), command: { action: 'import', packageJson, requestId } })} />}
    {state && 'researchRevisionId' in state &&
      <ScriptTextImport key={'text:' + state.researchRevisionId + ':' + state.currentRevisionId} state={state}
        disabled={locked} onApply={packageJson => run({ key: crypto.randomUUID(), command: { action: 'import', packageJson } })} />}
    {state && !current && <p className="production-empty">{stage === 'research' ? 'Nenhum dossiê importado.' : 'Nenhum roteiro importado.'}</p>}
    {state && current && <>
      <div className="editorial-current">
        <RevisionHeading revision={current} />
        {'effectiveApprovedRevisionId' in state && state.approvedRevisionId && !state.effectiveApprovedRevisionId && <p>Existe uma aprovação histórica. A revisão vigente precisa passar pelos gates atuais.</p>}
        {'duration' in current ? <ScriptContent projectId={projectId} revision={current} voice={'effectiveApprovedRevisionId' in state ? state.voiceDuration : undefined} /> : <ResearchContent document={current.document} />}
        {canReview && <div className="production-actions editorial-review-actions">
          <button className="production-button is-primary" type="button" disabled={locked || !canApprove} onClick={() => setConfirmation('approved')}>Aprovar {label}</button>
          <button className="production-button is-danger" type="button" disabled={locked} onClick={() => setConfirmation('rejected')}>Rejeitar {label}</button>
        </div>}
      </div>
      <ReviewHistory stage={stage} projectId={projectId} revisions={state.revisions} current={current} approvedId={state.approvedRevisionId} />
      {confirmation && <ReviewDialog stage={stage} decision={confirmation} revision={current}
        onClose={() => setConfirmation(undefined)} onConfirm={reason => void run({ key: crypto.randomUUID(),
          command: { action: 'review', revisionId: current.id, decision: confirmation, reason } })} />}
    </>}
  </section>
}

export default function ProductionEditorialWorkspace({ projectId, refreshKey, disabled = false, onChange }: {
  projectId: string; refreshKey?: string; disabled?: boolean; onChange?: () => void;
}) {
  const [researchChange, setResearchChange] = useState(0)
  return <section className="editorial-workspace" aria-label="Pesquisa e roteiro">
    <nav className="editorial-stage-links" aria-label="Etapas editoriais">
      <a href="#editorial-research">Pesquisa</a><a href="#editorial-script">Roteiro em inglês</a>
    </nav>
    <StagePanel key={`${projectId}:research`} stage="research" projectId={projectId} refreshKey={refreshKey} disabled={disabled}
      onChange={() => { setResearchChange(value => value + 1); onChange?.() }} />
    <StagePanel key={`${projectId}:script`} stage="script" projectId={projectId} refreshKey={`${refreshKey ?? ''}:${researchChange}`} disabled={disabled} onChange={onChange} />
  </section>
}
