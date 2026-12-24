import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import type { ValidationIssue } from '@clipforge/animation'
import type { FrameFormat } from '../frameFormats'
import { animationApi, isAbort } from './animationApi'
import type { AnimationProject, AnimationRevision } from './animationApi'
import {
  applyResultMessage, buildPackageRequest, describeChange, describeExchangeError, maxBriefLength, maxImportBytes, narrationOfDocument, packageFileName,
  packageLanguages, parseApplyResult, parseImportPreview, previewVerdict, staleReasons,
} from './animationExchange'
import type { ApplyResult, ExchangeError, ImportPreview } from './animationExchange'
import { formatLabel, importFormatChange } from './documentFormat'

/**
 * GPT/Claude exchange of the animation engine (docs/index.html#animacao-intercambio) on screen: export the
 * `clipforge.animation-package` of the project's current revision, and import a `clipforge.animation-import` in two
 * steps (preview, then an explicit confirmation to apply). The files are the only boundary: nothing here calls an AI
 * provider. Applying is idempotent by the file's SHA-256, so the same file again is reported, never duplicated.
 */

type Props = {
  projectId: string
  /** Format of the project: a file made for the other one is refused before the API is asked. */
  format: FrameFormat
  project: AnimationProject | null
  /** The project's current revision (the one the package carries); null before the first save. */
  currentRevision: AnimationRevision | null
  brands: { id: string; name: string }[]
  /** Document in the editor: only its `audio.narration` is read, to offer the same narration to the package. */
  editorDocument: unknown
  /** Unsaved edits in the editor: neither the package nor an applied import includes or replaces them silently. */
  dirty: boolean
  /** Called after an import created or replayed a revision, so the workspace reloads the revision list. */
  onApplied: (result: ApplyResult) => Promise<void>
  onOpenRevision: (revisionId: string) => void
}

/** Issues of an import answer: read-only (the paths point into the imported file, prefixed `/document`, not into the editor). */
function ImportIssues({ issues }: { issues: ValidationIssue[] }) {
  return <ul className="animation-issues animation-issues-static">
    {issues.map((issue, index) => <li key={index} data-severity={issue.severity}>
      <div>
        <span className="animation-issue-head">
          <span className="animation-badge" data-status={issue.severity === 'error' ? 'failed' : 'queued'}>{issue.severity === 'error' ? 'erro' : 'aviso'}</span>
          <code>{issue.code}</code>
          <code className="animation-muted">{issue.path || '(raiz)'}</code>
        </span>
        <span>{issue.message}</span>
        {issue.hint && <span className="animation-muted">Dica: {issue.hint}</span>}
        {(issue.expected != null || issue.actual != null) && <span className="animation-muted">
          {issue.expected != null && <>esperado <code>{JSON.stringify(issue.expected)}</code> </>}
          {issue.actual != null && <>recebido <code>{JSON.stringify(issue.actual)}</code></>}
        </span>}
      </div>
    </li>)}
  </ul>
}

function download(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.append(link)
  link.click()
  link.remove()
  // The click has already started the save; revoking on the next tick keeps the URL valid for it.
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function ExportCard({ projectId, format, project, currentRevision, brands, editorDocument, dirty }: Pick<Props, 'projectId' | 'format' | 'project' | 'currentRevision' | 'brands' | 'editorDocument' | 'dirty'>) {
  // The package asks for a vertical piece unless the brief says otherwise, so the horizontal starts written there.
  const [form, setForm] = useState({ language: 'pt-BR', brief: format.name === 'vertical' ? '' : 'Vídeo ' + formatLabel(format).toLowerCase() + '.', brand: '', narrationRevisionId: '', transcriptRevisionId: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ExchangeError | null>(null)
  const [done, setDone] = useState('')
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const documentNarration = narrationOfDocument(editorDocument)

  async function exportPackage() {
    setError(null); setDone('')
    const built = buildPackageRequest(form)
    if (!built.ok) { setError({ tone: 'other', title: 'Confira o pedido', message: built.error, issues: [] }); return }
    const current = new AbortController()
    controller.current = current
    setBusy(true)
    try {
      const blob = await animationApi.exportPackage(projectId, built.request, current.signal)
      const fileName = packageFileName(project ?? { name: 'animacao' }, currentRevision, built.request.language)
      download(blob, fileName)
      setDone('Pacote salvo como ' + fileName + ' (' + (blob.size / 1024).toFixed(0) + ' KiB). Entregue esse arquivo ao autor (ChatGPT ou Claude) e peça a resposta num único arquivo JSON.')
    } catch (err) {
      if (!isAbort(err)) setError(describeExchangeError(err, 'export'))
    } finally {
      if (!current.signal.aborted) setBusy(false)
    }
  }

  return <article className="animation-render-card" aria-busy={busy}>
    <header><h3>Exportar pacote para o ChatGPT ou o Claude</h3></header>
    <p className="animation-muted">
      {currentRevision
        ? 'O pacote leva a revisão atual (' + currentRevision.number + '), o catálogo de templates, o guia da marca, os assets e as regras de resposta. Não grava nada no projeto.'
        : 'O projeto ainda não tem revisão: o pacote leva o catálogo, o guia da marca e as regras, sem documento atual. Não grava nada no projeto.'}
    </p>
    {dirty && <p className="animation-note">O editor tem alterações não salvas: o pacote usa a revisão atual como foi gravada, sem elas.</p>}
    <label className="animation-field">
      <span className="animation-field-label">Idioma do pacote</span>
      <select value={form.language} onChange={event => setForm({ ...form, language: event.target.value })}>
        {packageLanguages.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
      </select>
      <span className="animation-muted">Idioma das instruções ao autor. O documento em si segue o idioma da narração.</span>
    </label>
    <label className="animation-field">
      <span className="animation-field-label">Briefing (opcional)</span>
      <textarea rows={4} value={form.brief} maxLength={maxBriefLength} onChange={event => setForm({ ...form, brief: event.target.value })}
        placeholder="O que a peça precisa contar, para quem, o tom…" />
      <span className="animation-muted">{form.brief.length.toLocaleString('pt-BR')} / {maxBriefLength.toLocaleString('pt-BR')} caracteres; vai ao autor sem alteração.</span>
    </label>
    <label className="animation-field">
      <span className="animation-field-label">Marca</span>
      <select value={form.brand} onChange={event => setForm({ ...form, brand: event.target.value })}>
        <option value="">Automática (a do documento atual)</option>
        {brands.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
      </select>
      <span className="animation-muted">Num projeto sem documento e com mais de uma marca, escolha uma.</span>
    </label>
    <details>
      <summary>Narração (opcional)</summary>
      <div className="animation-props">
        <p className="animation-muted">Para o autor planejar as cenas pelas palavras da fala, informe a revisão de narração (e a de transcrição). O tempo vem sempre dos índices de palavras da transcrição.</p>
        {documentNarration && <div className="animation-row">
          <button type="button" onClick={() => setForm({ ...form, ...documentNarration })}>Usar a narração do documento aberto</button>
        </div>}
        <label className="animation-field">
          <span className="animation-field-label">Revisão de narração (UUID)</span>
          <input type="text" value={form.narrationRevisionId} spellCheck={false} onChange={event => setForm({ ...form, narrationRevisionId: event.target.value })} />
        </label>
        <label className="animation-field">
          <span className="animation-field-label">Revisão de transcrição (UUID, opcional)</span>
          <input type="text" value={form.transcriptRevisionId} spellCheck={false} onChange={event => setForm({ ...form, transcriptRevisionId: event.target.value })} />
        </label>
      </div>
    </details>
    <div className="animation-row">
      <button type="button" className="animation-primary" disabled={busy || !project} onClick={() => void exportPackage()}>{busy ? 'Montando o pacote…' : 'Exportar pacote'}</button>
    </div>
    {busy && <p role="status" className="animation-muted">Montando o pacote na API local…</p>}
    {error && <div role="alert" className="animation-error"><strong>{error.title}</strong> {error.message}</div>}
    {done && <p role="status" className="animation-ok">{done}</p>}
  </article>
}

type Chosen = { name: string; bytes: ArrayBuffer }

function ImportCard({ projectId, format, currentRevision, dirty, onApplied, onOpenRevision }: Pick<Props, 'projectId' | 'format' | 'currentRevision' | 'dirty' | 'onApplied' | 'onOpenRevision'>) {
  const [chosen, setChosen] = useState<Chosen | null>(null)
  const [phase, setPhase] = useState<'idle' | 'reading' | 'previewing' | 'applying'>('idle')
  const [preview, setPreview] = useState<ImportPreview | null>(null)
  const [error, setError] = useState<ExchangeError | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [applied, setApplied] = useState<ApplyResult | null>(null)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // the same file can be chosen again (e.g. after fixing it)
    if (!file) return
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setChosen(null); setPreview(null); setError(null); setConfirming(false); setApplied(null)
    if (file.size > maxImportBytes) {
      setError({ tone: 'invalid', issues: [], title: 'Arquivo grande demais', message: file.name + ' tem ' + (file.size / 1048576).toFixed(1).replace('.', ',') + ' MiB; a API aceita até 4 MiB.' })
      return
    }
    setPhase('reading')
    try {
      const bytes = await file.arrayBuffer()
      if (current.signal.aborted) return
      const otherFormat = importFormatChange(bytes, format)
      if (otherFormat) {
        setError({ tone: 'invalid', issues: [], title: 'Arquivo de outro formato', message: otherFormat + ' Nada foi gravado.' })
        return
      }
      setChosen({ name: file.name, bytes })
      setPhase('previewing')
      const next = parseImportPreview(await animationApi.previewImport(projectId, bytes, current.signal))
      if (!current.signal.aborted) setPreview(next)
    } catch (err) {
      if (!isAbort(err) && !current.signal.aborted) setError(describeExchangeError(err, 'preview'))
    } finally {
      if (!current.signal.aborted) setPhase('idle')
    }
  }

  async function apply() {
    if (!chosen) return
    setConfirming(false); setError(null); setPhase('applying')
    const current = new AbortController()
    controller.current = current
    try {
      const result = parseApplyResult(await animationApi.applyImport(projectId, chosen.bytes, current.signal))
      setApplied(result)
      setPreview(null)
      await onApplied(result)
    } catch (err) {
      if (!isAbort(err)) setError(describeExchangeError(err, 'apply'))
    } finally {
      if (!current.signal.aborted) setPhase('idle')
    }
  }

  const verdict = preview ? previewVerdict(preview) : null
  const busy = phase !== 'idle'

  return <article className="animation-render-card" aria-busy={busy}>
    <header><h3>Importar a resposta do autor</h3></header>
    <p className="animation-muted">Escolha o arquivo <code>clipforge.animation-import</code> v1 devolvido pelo ChatGPT ou pelo Claude. Primeiro a API valida sem gravar nada; só depois você confirma a aplicação.</p>
    <label className="animation-field">
      <span className="animation-field-label">Arquivo de importação (.json)</span>
      <input type="file" accept=".json,application/json" disabled={busy} onChange={event => void choose(event)} />
    </label>
    {phase === 'reading' && <p role="status" className="animation-muted">Lendo o arquivo…</p>}
    {phase === 'previewing' && <p role="status" className="animation-muted">Validando {chosen?.name} na API (nada é gravado)…</p>}
    {phase === 'applying' && <p role="status" className="animation-muted">Aplicando a importação…</p>}

    {error && <div role="alert" className="animation-server-issues">
      <p className="animation-error"><strong>{error.title}</strong> {error.message}</p>
      {error.tone === 'stale' && <p className="animation-note">Abra o painel "Exportar pacote" acima, gere um pacote novo e peça o documento de novo a partir dele.</p>}
      {error.issues.length > 0 && <ImportIssues issues={error.issues} />}
    </div>}

    {preview && verdict && <div className="animation-server-issues" role="status">
      <p className={verdict.kind === 'ready' ? 'animation-ok' : verdict.kind === 'applied' ? 'animation-muted' : 'animation-error'}>
        <span className="animation-badge" data-status={verdict.kind === 'ready' ? 'completed' : verdict.kind === 'applied' ? 'queued' : 'failed'}>{verdict.kind === 'ready' ? 'válida' : verdict.kind === 'applied' ? 'já aplicada' : verdict.kind === 'stale' ? 'desatualizada' : 'recusada'}</span>
        {' '}<strong>{verdict.title}.</strong> {verdict.detail}
      </p>
      {verdict.kind === 'stale' && <>
        <ul>{staleReasons(preview.issues).map(reason => <li key={reason}>{reason}</li>)}</ul>
        <p className="animation-note">Use o cartão de exportação acima para gerar um pacote novo.</p>
      </>}
      <dl className="animation-meta">
        {preview.importSha256 && <><dt>Arquivo</dt><dd><code title={preview.importSha256}>{chosen?.name} · {preview.importSha256.slice(0, 16)}…</code></dd></>}
        {preview.documentSha256 && <><dt>Documento</dt><dd><code title={preview.documentSha256}>{preview.documentSha256.slice(0, 16)}…</code></dd></>}
        <dt>Revisão base</dt><dd>{currentRevision && preview.currentRevisionId === currentRevision.id ? 'revisão ' + currentRevision.number + ' (atual)' : preview.currentRevisionId ? 'outra revisão atual no servidor' : 'projeto sem revisão'}</dd>
      </dl>
      {preview.summary && verdict.kind !== 'applied' && <>
        <h4>O que muda</h4>
        <ul>{describeChange(preview, currentRevision).map(line => <li key={line}>{line}</li>)}</ul>
        <p className="animation-muted">Marca {preview.summary.brand} · documento v{preview.summary.documentVersion} · {preview.summary.narration ? 'com narração' : 'sem narração'}{preview.summary.musicTrackId ? ' · trilha ' + preview.summary.musicTrackId : ''}{preview.summary.sonify ? ' · sonificação' : ''}</p>
        <ol className="animation-exchange-scenes">
          {preview.summary.scenes.map(scene => <li key={scene.id + scene.index}>
            <strong>{scene.index + 1}. {scene.name || '(sem nome)'}</strong>
            <span className="animation-muted">{scene.template ? scene.template.id + ' v' + scene.template.version : (scene.layers ?? 0) + ' camadas'} · quadros {scene.startFrame}–{scene.startFrame + scene.durationFrames - 1}</span>
          </li>)}
        </ol>
      </>}
      {/* For an already applied file the issues are the stale basis the import itself caused; showing them would mislead. */}
      {preview.issues.length > 0 && verdict.kind !== 'applied' && <>
        <h4>{preview.issues.some(issue => issue.severity === 'error') ? 'Erros e avisos' : 'Avisos (não bloqueiam)'}</h4>
        <ImportIssues issues={preview.issues} />
      </>}
      {verdict.canApply && !confirming && <div className="animation-row">
        <button type="button" className="animation-primary" disabled={busy} onClick={() => setConfirming(true)}>Aplicar importação…</button>
      </div>}
      {verdict.canApply && confirming && <div className="animation-note" role="group" aria-label="Confirmar a aplicação">
        <p><strong>Confirmar?</strong> Vai criar a revisão {preview.nextRevisionNumber} a partir de <code>{chosen?.name}</code> e marcá-la como atual. As revisões antigas não mudam; importar o mesmo arquivo de novo não cria outra.</p>
        <div className="animation-row">
          <button type="button" className="animation-primary" disabled={busy} onClick={() => void apply()}>Sim, criar a revisão {preview.nextRevisionNumber}</button>
          <button type="button" onClick={() => setConfirming(false)}>Cancelar</button>
        </div>
      </div>}
    </div>}

    {applied && <div role="status" className="animation-server-issues">
      <p className="animation-ok">{applyResultMessage(applied)}</p>
      {dirty
        ? <p className="animation-note">O editor tem alterações não salvas, então a revisão não foi aberta nele. <button type="button" onClick={() => onOpenRevision(applied.revisionId)}>Abrir a revisão {applied.revisionNumber}</button></p>
        : <p className="animation-muted">A revisão {applied.revisionNumber} foi aberta no editor. Rode o lint e renderize o rascunho para conferir o resultado.</p>}
    </div>}
  </article>
}

export default function ExchangePanel(props: Props) {
  return <div className="animation-props animation-exchange">
    <p className="animation-muted">Intercâmbio por arquivos com o ChatGPT ou o Claude: o ClipForge exporta um pacote e importa a resposta; nenhuma IA é chamada daqui. Aprovar ou aplicar uma importação não autoriza publicar a peça.</p>
    <ExportCard projectId={props.projectId} format={props.format} project={props.project} currentRevision={props.currentRevision} brands={props.brands} editorDocument={props.editorDocument} dirty={props.dirty} />
    <ImportCard projectId={props.projectId} format={props.format} currentRevision={props.currentRevision} dirty={props.dirty} onApplied={props.onApplied} onOpenRevision={props.onOpenRevision} />
  </div>
}
