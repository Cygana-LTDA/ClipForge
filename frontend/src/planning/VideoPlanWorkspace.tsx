import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ProductionApiError } from '../shared/productionMediaApi'
import PlanningFeedback from './PlanningFeedback'
import VideoPlanEditor from './VideoPlanEditor'
import { usePlanningWrite } from './usePlanningWrite'
import { planExportPath, planningError, planningPath, planStatusLabels, previewPlanPackage, readPlan, readPlanDraft, readPlanRevision, storePlanDraft } from './videoPlanningApi'
import type { LocalPlanDraft, PlanDetail, PlanDocument, PlanPreview, PlanRevision, PlanningCommand, ThemeDecision } from './videoPlanningApi'

type Approval = 'handoff' | ThemeDecision
const timeFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const auditLabels: Record<string, string> = {
  create_plan: 'Pauta criada', revise_plan: 'Revisão salva', apply_package: 'Pacote aplicado',
  approve_theme: 'Tema aprovado', reject_theme: 'Tema rejeitado', handoff: 'Produção vinculada', recover_handoff: 'Vínculo confirmado',
}

const documentLabels: Record<keyof PlanDocument, string> = {
  title: 'Título', theme: 'Tema', objective: 'Objetivo', audience: 'Público', format: 'Formato', language: 'Idioma',
  targetDurationSeconds: 'Duração estimada', series: 'Série', priority: 'Prioridade', targetDate: 'Data-alvo', owner: 'Responsável',
  synopsis: 'Sinopse', script: 'Roteiro de trabalho', notes: 'Notas', status: 'Estado', opportunityId: 'Oportunidade',
  materials: 'Materiais', checklist: 'Checklist',
}

function Confirmation({ action, detail, onClose, onConfirm }: {
  action: Approval
  detail: PlanDetail
  onClose: () => void
  onConfirm: (reason?: string) => void
}) {
  const modal = useRef<HTMLDialogElement>(null)
  useEffect(() => { modal.current?.showModal() }, [])
  const handoff = action === 'handoff'
  const title = handoff ? 'Encaminhar à produção' : action === 'approved' ? 'Aprovar tema' : 'Rejeitar tema'

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const reason = String(values.get('reason') ?? '').trim()
    modal.current?.close()
    onConfirm(reason || undefined)
  }

  return <dialog ref={modal} onClose={onClose} aria-labelledby="planning-confirm-title" className="production-dialog">
    <form className="production-form" onSubmit={submit}>
      <h2 id="planning-confirm-title">{title}</h2>
      <p>Revisão {detail.currentRevision.number} de “{detail.title}”.</p>
      <p>{handoff ? 'O encaminhamento cria uma produção com o briefing pendente de revisão e guarda esta versão da pauta.'
        : `Confirme a decisão sobre o tema “${detail.theme}”.`}</p>
      {!handoff && <label>Motivo (opcional)<textarea name="reason" maxLength={1000} rows={3} /></label>}
      <div className="production-actions">
        <button className="production-button" type="button" autoFocus onClick={() => modal.current?.close()}>Voltar</button>
        <button className={`production-button ${action === 'rejected' ? 'is-danger' : 'is-primary'}`} type="submit">
          {handoff ? 'Confirmar encaminhamento' : action === 'approved' ? 'Confirmar aprovação' : 'Confirmar rejeição'}
        </button>
      </div>
    </form>
  </dialog>
}

function PlanPackagePanel({ detail, disabled, dirty, onApply }: {
  detail: PlanDetail
  disabled: boolean
  dirty: boolean
  onApply: (packageJson: string, token: string) => Promise<boolean>
}) {
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState<{ output: PlanPreview; input: string }>()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const controllerRef = useRef<AbortController | null>(null)

  useEffect(() => () => controllerRef.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    const controller = new AbortController()
    controllerRef.current = controller
    setError('')
    setPreview(undefined)
    setLoading(true)
    try {
      const input = await file.text()
      JSON.parse(input)
      const output = await previewPlanPackage(detail.id, input, controller.signal)
      if (!controller.signal.aborted) setPreview({ output, input })
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof SyntaxError ? 'O arquivo contém JSON inválido.' : planningError(failure))
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  async function apply() {
    if (preview && await onApply(preview.input, preview.output.previewToken)) {
      setPreview(undefined)
      setFile(undefined)
    }
  }

  return <section id="pauta-contexto" className="production-panel planning-section" aria-labelledby="planning-context-heading">
    <h2 id="planning-context-heading">Contexto e intercâmbio</h2>
    <div className="production-actions">
      <a className="production-button" href={planExportPath(detail.id, 'context')}>Exportar Markdown</a>
      <a className="production-button" href={planExportPath(detail.id, 'package')}>Exportar pacote JSON</a>
    </div>
    <details className="planning-collapse">
      <summary>Importar atualização</summary>
      <form className="production-form" onSubmit={event => void submit(event)}>
        <fieldset disabled={loading || disabled}>
          <label>Pacote JSON da pauta<input type="file" accept="application/json,.json"
            onChange={event => {
              setPreview(undefined)
              setError('')
              setFile(event.target.files?.[0])
            }} /></label>
          {file && <p className="planning-field-note">{file.name}</p>}
          <button className="production-button planning-align-start" disabled={!file} type="submit">Validar e pré-visualizar</button>
        </fieldset>
      </form>
      {loading && <p role="status">Validando pacote…</p>}
      {error && <p role="alert" className="planning-inline-error">{error}</p>}
      {preview && <div className="production-gate planning-package-preview">
        <h3>Prévia da atualização</h3>
        <p>Revisão de origem {detail.currentRevision.number}.</p>
        {preview.output.changes.length > 0 ? <ul>{preview.output.changes.map(change => <li key={change}>{documentLabels[change as keyof PlanDocument] ?? change}</li>)}</ul>
          : <p>O pacote tem o mesmo conteúdo da revisão atual.</p>}
        {dirty && <p>Salve ou descarte o rascunho local antes de aplicar um pacote.</p>}
        <button type="button" className="production-button is-primary" disabled={disabled || loading || dirty || !preview.output.changes.length}
          onClick={() => void apply()}>Aplicar atualização</button>
      </div>}
    </details>
  </section>
}

function DocumentSummary({ document }: { document: PlanDocument }) {
  return <dl className="planning-document-summary">
    {(Object.keys(documentLabels) as (keyof PlanDocument)[]).map(key => {
      const value = document[key]
      if (!value || Array.isArray(value)) return null
      return <div key={key}><dt>{documentLabels[key]}</dt><dd>{key === 'status' ? planStatusLabels[value as keyof typeof planStatusLabels] : value}</dd></div>
    })}
    {!!document.materials?.length && <div><dt>Materiais</dt><dd><ul className="planning-material-summary">{document.materials.map(item => <li key={item.id}>
      <strong>{item.title}</strong>
      {item.description && <p>{item.description}</p>}
      {item.reference && <p>Referência · {item.reference}</p>}
      {item.source && <p>Origem · {item.source}</p>}
      {item.license && <p>Licença · {item.license}</p>}
      {item.authorization && <p>Autorização · {item.authorization}</p>}
    </li>)}</ul></dd></div>}
    {!!document.checklist?.length && <div><dt>Checklist</dt><dd><ol>{document.checklist.map(item => <li key={item.id}>{item.label} · {item.done ? 'Concluída' : 'Pendente'}</li>)}</ol></dd></div>}
  </dl>
}

function History({ detail, disabled, onRestore }: {
  detail: PlanDetail
  disabled: boolean
  onRestore: (revision: PlanRevision) => void
}) {
  const [revision, setRevision] = useState<PlanRevision>()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const pendingRead = useRef<AbortController | null>(null)
  useEffect(() => () => pendingRead.current?.abort(), [])

  async function load(revisionId: string) {
    pendingRead.current?.abort()
    const controller = new AbortController()
    pendingRead.current = controller
    setError('')
    setLoading(true)
    setRevision(undefined)
    try {
      const historical = await readPlanRevision(detail.id, revisionId, controller.signal)
      if (!controller.signal.aborted) setRevision(historical)
    } catch (failure) {
      if (!controller.signal.aborted) setError(planningError(failure))
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  return <section id="pauta-historico" className="production-panel planning-section" aria-labelledby="planning-history-heading">
    <h2 id="planning-history-heading">Histórico</h2>
    <ol className="production-list planning-revisions">
      {detail.revisions.map(item => <li key={item.id}>
        <div><strong>Revisão {item.number}{item.id === detail.currentRevisionId ? ' · Atual' : ''}</strong>
          <time dateTime={item.createdAt}>{timeFormat.format(new Date(item.createdAt))}</time></div>
        <button className="production-button" type="button" onClick={() => void load(item.id)} aria-label={`Consultar revisão ${item.number}`}>Consultar</button>
      </li>)}
    </ol>
    {loading && <p role="status">Consultando revisão…</p>}
    {error && <p role="alert" className="planning-inline-error">{error}</p>}
    {revision && <div className="planning-history-preview">
      <h3>Revisão {revision.number}</h3>
      <DocumentSummary document={revision.document} />
      {revision.id !== detail.currentRevisionId && <button className="production-button" type="button" disabled={disabled}
        onClick={() => onRestore(revision)}>Copiar revisão para o rascunho</button>}
    </div>}
    {detail.audit.length > 0 && <details className="planning-collapse">
      <summary>Auditoria de mudanças</summary>
      <ol className="production-list planning-audit">
        {detail.audit.map(event => <li key={event.requestId}>
          <strong>{auditLabels[event.action] ?? event.action}</strong>
          <time dateTime={event.createdAt}>{timeFormat.format(new Date(event.createdAt))}</time>
          {event.skill && <span>{event.skill} {event.skillVersion}</span>}
          {event.reason && <span>{event.reason}</span>}
        </li>)}
      </ol>
    </details>}
  </section>
}

function NextActions({ detail, locked, dirty, onAction }: {
  detail: PlanDetail
  locked: boolean
  dirty: boolean
  onAction: (approval: Approval) => void
}) {
  const theme = detail.currentRevision.themeReview
  const blockers = detail.handoffBlockers.filter(Boolean)
  return <section className="production-panel" aria-labelledby="planning-next-heading">
    <h2 id="planning-next-heading">Tema e produção</h2>
    <p className="planning-theme-state"><span className="production-status" data-status={theme?.decision ?? 'pending_review'}>
      {theme?.decision === 'approved' ? 'Tema aprovado' : theme?.decision === 'rejected' ? 'Tema rejeitado' : 'Tema sem aprovação'}
    </span></p>
    {theme?.reason && <p>{theme.reason}</p>}
    {!detail.link && blockers.length > 0 && <ul className="planning-blockers">{blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
    {dirty && <p>Salve as mudanças para decidir sobre o tema da nova revisão.</p>}
    <div className="production-actions">
      {detail.capabilities.reviewTheme && <>
        <button className="production-button" type="button" disabled={locked || dirty} onClick={() => onAction('approved')}>Aprovar tema</button>
        <button className="production-button is-danger" type="button" disabled={locked || dirty} onClick={() => onAction('rejected')}>Rejeitar tema</button>
      </>}
      {detail.capabilities.handoff && <button className="production-button is-primary" type="button" disabled={locked || dirty}
        onClick={() => onAction('handoff')}>Encaminhar à produção</button>}
      {detail.link && <a className="production-button is-primary" href={`/production/${detail.link.productionProjectId}`}>Abrir produção vinculada</a>}
    </div>
    {detail.link && <p>Revisão {detail.revisions.find(item => item.id === detail.link?.revisionId)?.number ?? detail.link.revisionId} encaminhada à produção.</p>}
  </section>
}

export default function VideoPlanWorkspace({ planId }: { planId: string }) {
  const [detail, setDetail] = useState<PlanDetail>()
  const [draft, setDraft] = useState<LocalPlanDraft | null>(() => readPlanDraft(planId))
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [success, setSuccess] = useState('')
  const [storageError, setStorageError] = useState(false)
  const [confirmation, setConfirmation] = useState<Approval>()
  const [compare, setCompare] = useState(false)
  const write = usePlanningWrite(planId)

  useEffect(() => {
    const controller = new AbortController()
    void readPlan(planId, controller.signal).then(result => {
      if (!controller.signal.aborted) setDetail(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setLoadError(planningError(failure))
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [planId, refresh])

  useEffect(() => {
    document.title = `${detail?.title ?? 'Pauta'} · Planejamento · ClipForge`
  }, [detail?.title])

  function reload() {
    setLoadError('')
    setLoading(true)
    setRefresh(value => value + 1)
  }

  function keepDraft(value: LocalPlanDraft | null) {
    setDraft(value)
    setStorageError(!storePlanDraft(planId, value))
  }

  function showResult(result: PlanDetail, action: PlanningCommand['action']) {
    setDetail(result)
    if (action === 'revise') keepDraft(null)
    setSuccess(action === 'handoff' ? 'Encaminhamento registrado e vínculo confirmado.' : 'Operação registrada e confirmada no histórico da pauta.')
  }

  async function send(command: PlanningCommand) {
    setSuccess('')
    const result = await write.submit(command)
    if (result) showResult(result, command.action)
    else reload()
    return !!result
  }

  async function retry() {
    if (!write.pending) return
    const action = write.pending.command.action
    const result = await write.retry()
    if (result) showResult(result, action)
    else reload()
  }

  const disabled = write.locked || loading || !!loadError || !detail?.capabilities.edit
  const stale = !!(detail && draft && draft.baseRevisionId !== detail.currentRevisionId)

  return <>
    <a className="production-back" href={planningPath}>← Quadro de pautas</a>
    <header className="production-intro planning-detail-intro">
      <div><h1>{detail?.title ?? 'Pauta'}</h1>{detail && <p>{detail.theme}</p>}</div>
      <div className="planning-heading-status">
        {detail && <span className="production-status planning-state-badge" data-state={detail.status}>{planStatusLabels[detail.status]}</span>}
        <button className="production-button" type="button" disabled={loading || write.busy} onClick={reload}>Atualizar estado</button>
      </div>
    </header>
    {loading && <p className="production-feedback" role="status">Consultando pauta…</p>}
    {loadError && <p className="production-feedback is-error" role="alert">{loadError}</p>}
    <PlanningFeedback {...write} retry={() => void retry()} />
    {write.error instanceof ProductionApiError && write.error.status === 409 && draft && <p className="production-feedback" role="status">
      O rascunho foi preservado. Confira a revisão atual antes de tentar novamente.
    </p>}
    {success && <p className="production-feedback is-success" role="status">{success}</p>}
    {storageError && <p className="production-feedback is-error" role="alert">O navegador não conseguiu guardar o rascunho local. Salve antes de sair da página.</p>}

    {detail && <>
      <div className="planning-detail-meta"><span>Revisão {detail.currentRevision.number}</span><code>{detail.id}</code>
        <time dateTime={detail.updatedAt}>Atualizada em {timeFormat.format(new Date(detail.updatedAt))}</time></div>
      <nav className="planning-section-links" aria-label="Seções da pauta">
        <a href="#pauta-ficha">Ficha</a><a href="#pauta-roteiro">Roteiro e notas</a><a href="#pauta-materiais">Materiais</a>
        <a href="#pauta-checklist">Checklist</a><a href="#pauta-historico">Histórico</a><a href="#pauta-contexto">Contexto</a>
      </nav>

      {stale && draft && <section className="production-panel planning-conflict" aria-labelledby="planning-conflict-heading">
        <h2 id="planning-conflict-heading">Rascunho de uma revisão anterior</h2>
        <p>Outra revisão foi salva desde a última edição local. Compare as versões para decidir como retomar.</p>
        <div className="production-actions">
          <button className="production-button" type="button" onClick={() => setCompare(value => !value)} aria-expanded={compare}
            aria-controls="planning-compare">{compare ? 'Fechar comparação' : 'Comparar versões'}</button>
          {compare && <>
            <button className="production-button" type="button" disabled={!detail.capabilities.edit || loading || write.locked} onClick={() => {
              if (window.confirm('Usar a versão local como base? Confira eventuais mudanças da revisão atual antes de salvar.')) {
                keepDraft({ baseRevisionId: detail.currentRevisionId, document: draft.document })
                setCompare(false)
              }
            }}>Usar rascunho como base</button>
            <button className="production-button is-danger" type="button" disabled={write.locked} onClick={() => {
              if (window.confirm('Descartar as alterações locais desta pauta?')) { keepDraft(null); setCompare(false) }
            }}>Descartar rascunho</button>
          </>}
        </div>
        {compare && <div className="planning-compare-grid" id="planning-compare">
          <article><h3>Revisão atual</h3><DocumentSummary document={detail.currentRevision.document} /></article>
          <article><h3>Rascunho local</h3><DocumentSummary document={draft.document} /></article>
        </div>}
      </section>}

      <div className="planning-workspace">
        <VideoPlanEditor draft={draft?.document ?? detail.currentRevision.document} dirty={!!draft} productionLinked={!!detail.link}
          disabled={disabled || stale} onChange={document => keepDraft({ baseRevisionId: draft?.baseRevisionId ?? detail.currentRevisionId, document })}
          onDiscard={() => { if (window.confirm('Descartar as alterações locais desta pauta?')) keepDraft(null) }}
          onSave={() => {
            if (draft) void send({ action: 'revise', planId, expectedRevisionId: draft.baseRevisionId, document: draft.document })
          }} />
        <aside className="planning-aside" aria-label="Revisão, vínculos e contexto">
          <NextActions detail={detail} locked={loading || write.locked || !!loadError} dirty={!!draft} onAction={setConfirmation} />
          <PlanPackagePanel key={detail.currentRevisionId} detail={detail} disabled={disabled} dirty={!!draft}
            onApply={(packageJson, token) => send({ action: 'apply_package', planId, packageJson, previewToken: token })} />
          <History detail={detail} disabled={disabled || !!draft} onRestore={revision => {
            keepDraft({ baseRevisionId: detail.currentRevisionId, document: revision.document })
            document.getElementById('pauta-ficha')?.scrollIntoView()
          }} />
        </aside>
      </div>

      {confirmation && <Confirmation action={confirmation} detail={detail} onClose={() => setConfirmation(undefined)} onConfirm={reason => {
        const target = { planId, expectedRevisionId: detail.currentRevisionId }
        void send(confirmation === 'handoff' ? { ...target, action: 'handoff' } : { ...target, action: 'review', decision: confirmation, reason })
      }} />}
    </>}
  </>
}
