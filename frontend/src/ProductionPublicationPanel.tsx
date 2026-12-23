import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { isDefinitiveMediaError, productionMediaError } from './productionMediaApi'
import { getApprovedProvenance, getPublication, getPublicationProposals, packageUrl, thumbnailUrl, writePublication } from './productionPublicationApi'
import type { EditorialChecklist, PublicationDocument, PublicationIntent, PublicationOperation, PublicationProposals, PublicationProvenance, PublicationState } from './productionPublicationApi'
import './ProductionMediaPanels.css'

const checklistItems: { key: keyof EditorialChecklist; label: string }[] = [
  { key: 'copyright', label: 'Verifiquei direitos, licenças e atribuições.' },
  { key: 'factuality', label: 'Conferi a factualidade dos metadados e do vídeo.' },
  { key: 'thumbnail', label: 'Conferi a thumbnail deste vídeo.' },
  { key: 'metadata', label: 'Revisei o título, a descrição, as palavras-chave e o disclosure.' },
]
const date = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const reviewLabel = { approved: 'Aprovada', rejected: 'Rejeitada' }

function PublicationDraft({ document, disabled, onChange, onSave }: {
  document: PublicationDocument; disabled: boolean;
  onChange: (document: PublicationDocument) => void; onSave: (document: PublicationDocument) => void;
}) {
  const [keywordText, setKeywordText] = useState(document.keywords.join(', '))
  function changeVariant(kind: 'titles' | 'descriptions', index: number, text: string) {
    onChange({ ...document, [kind]: document[kind].map((value, position) => position === index ? text : value) })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSave({ ...document, keywords: keywordText.split(',').map(word => word.trim()).filter(Boolean) })
  }

  return <form className="production-form" onSubmit={submit}>
    <fieldset disabled={disabled}>
      <div className="production-media-local-fields">
        {document.titles.map((title, index) => <label key={index}>Título {index + 1}
          <input value={title} required maxLength={100} lang={document.language} onChange={event => changeVariant('titles', index, event.target.value)} />
        </label>)}
        <label>Título escolhido<select value={document.selectedTitle} onChange={event => onChange({ ...document, selectedTitle: +event.target.value })}>
          {document.titles.map((title, index) => <option key={index} value={index}>{index + 1} · {title}</option>)}
        </select></label>
      </div>
      <div className="production-media-local-fields">
        {document.descriptions.map((description, index) => <label key={index}>Descrição {index + 1}
          <textarea rows={4} value={description} required maxLength={5000} lang={document.language} onChange={event => changeVariant('descriptions', index, event.target.value)} />
        </label>)}
        <label>Descrição escolhida<select value={document.selectedDescription} onChange={event => onChange({ ...document, selectedDescription: +event.target.value })}>
          {document.descriptions.map((_, index) => <option key={index} value={index}>Descrição {index + 1}</option>)}
        </select></label>
      </div>
      <label>Palavras-chave, separadas por vírgula<input value={keywordText} lang={document.language} maxLength={600}
        onChange={event => setKeywordText(event.target.value)} /></label>
      <div className="production-media-local-fields">
        {document.thumbnails.map((thumbnail, index) => <label key={thumbnail.paragraphId}>Texto sugerido da thumbnail {index + 1}
          <input maxLength={70} lang={document.language} value={thumbnail.overlay ?? ''} onChange={event => onChange({ ...document,
            thumbnails: document.thumbnails.map((item, position) => position === index ? { ...item, overlay: event.target.value || null } : item),
          })} />
        </label>)}
        <label>Thumbnail escolhida<select value={document.selectedThumbnail} onChange={event => onChange({ ...document, selectedThumbnail: +event.target.value })}>
          {document.thumbnails.map((thumbnail, index) => <option key={thumbnail.paragraphId} value={index}>{index + 1} · {thumbnail.overlay || 'sem texto'}</option>)}
        </select></label>
      </div>
      {!!document.chapters?.length && <div className="production-media-local-fields">
        {document.chapters.map((chapter, index) => <label key={chapter.paragraphId}>Capítulo {index + 1}
          <input value={chapter.title} required maxLength={100} lang={document.language} onChange={event => onChange({ ...document,
            chapters: document.chapters?.map((item, position) => position === index ? { ...item, title: event.target.value } : item),
          })} />
        </label>)}
      </div>}
      <label>Disclosure para o upload manual<textarea value={document.disclosure || ''} rows={2} maxLength={500} lang={document.language}
        onChange={event => onChange({ ...document, disclosure: event.target.value || null })} /></label>
      <button className="production-button is-primary production-media-fit" type="submit">Salvar revisão editorial</button>
    </fieldset>
  </form>
}

function PublicationRights({ sources, credits, music }: Pick<PublicationProposals, 'sources' | 'credits'> & { music?: PublicationProvenance['music'] }) {
  return <div className="production-media-group">
    <h3>Fontes, créditos e licenças</h3>
    {sources.length > 0 && <ul className="production-media-list">{sources.map(source => <li key={source.id} className="production-media-item">
      <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a> · {source.author || 'Autor não registrado'} · {source.accessedAt}
    </li>)}</ul>}
    {credits.length > 0 && <ul className="production-media-list">{credits.map(credit => <li key={credit.selectionId} className="production-media-item">
      <strong>{credit.title}</strong><p>{credit.creator} · {credit.license} · {credit.authorization}</p>
      {credit.restrictions && <p>{credit.restrictions}</p>}
      {credit.reviewFlags.length > 0 && <p>Alertas registrados · {credit.reviewFlags.join(', ')}</p>}
      {credit.sourceUrl && <a href={credit.sourceUrl} target="_blank" rel="noreferrer">Ver origem</a>}
    </li>)}</ul>}
    {music && <p>Trilha · {music.title} · {music.creator} · {music.license} · {music.authorization}</p>}
    {sources.length === 0 && credits.length === 0 && !music && <p>Nenhuma fonte ou mídia informada.</p>}
  </div>
}

function ReviewDialog({ decision, onClose, onConfirm }: {
  decision: 'approved' | 'rejected'; onClose: () => void; onConfirm: (items: EditorialChecklist, reason?: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  const approving = decision === 'approved'
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const items = { copyright: data.has('copyright'), factuality: data.has('factuality'), thumbnail: data.has('thumbnail'), metadata: data.has('metadata') }
    dialog.current?.close()
    onConfirm(items, String(data.get('reason') ?? '').trim() || undefined)
  }
  return <dialog ref={dialog} className="production-dialog" aria-labelledby="publication-review-heading" onClose={onClose}>
    <form className="production-form" onSubmit={submit}>
      <h2 id="publication-review-heading">{approving ? 'Aprovar revisão editorial' : 'Rejeitar revisão editorial'}</h2>
      <fieldset>
        <legend>Checklist humano</legend>
        {checklistItems.map(item => <label key={item.key} className="production-media-checkbox">
          <input type="checkbox" name={item.key} required={approving} />{item.label}
        </label>)}
      </fieldset>
      <label>Motivo (opcional)<textarea name="reason" rows={3} maxLength={1000} /></label>
      <div className="production-actions">
        <button className="production-button" type="button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button className={`production-button ${approving ? 'is-primary' : 'is-danger'}`} type="submit">
          {approving ? 'Confirmar aprovação editorial' : 'Confirmar rejeição editorial'}
        </button>
      </div>
    </form>
  </dialog>
}

function pendingKey(projectId: string) { return `clipforge:publication-intent:${projectId}` }

function readPending(projectId: string) {
  try {
    const value = sessionStorage.getItem(pendingKey(projectId))
    return value ? JSON.parse(value) as PublicationOperation : null
  }
  catch { return null }
}

export default function ProductionPublicationPanel({ projectId, disabled = false, refreshKey }: {
  projectId: string; disabled?: boolean; refreshKey?: string;
}) {
  const [state, setState] = useState<PublicationState>()
  const [draft, setDraft] = useState<{ scriptRevisionId: string; expectedRevisionId: string | null; document: PublicationDocument }>()
  const [proposals, setProposals] = useState<PublicationProposals>()
  const [provenance, setProvenance] = useState<PublicationProvenance>()
  const [decision, setDecision] = useState<'approved' | 'rejected'>()
  const [visibleThumb, setVisibleThumb] = useState('')
  const [thumbError, setThumbError] = useState(false)
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean }>()
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [reload, setReload] = useState(0)
  const [pending, setPending] = useState(() => readPending(projectId))
  const inFlight = useRef(false)

  useEffect(() => {
    const ctrl = new AbortController()
    async function load() {
      setLoading(true)
      setLoadError('')
      try {
        const value = await getPublication(projectId, ctrl.signal)
        if (!ctrl.signal.aborted) setState(value)
      } catch (error) {
        if (!ctrl.signal.aborted) setLoadError(productionMediaError(error))
      } finally {
        if (!ctrl.signal.aborted) setLoading(false)
      }
    }
    void load()
    return () => ctrl.abort()
  }, [projectId, reload, refreshKey])

  function storePending(value: PublicationOperation | null) {
    try {
      if (value) sessionStorage.setItem(pendingKey(projectId), JSON.stringify(value))
      else sessionStorage.removeItem(pendingKey(projectId))
    } catch { /* Keep the in-memory receipt if browser storage is unavailable. */ }
    setPending(value)
  }

  async function run(operation: PublicationOperation) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setFeedback(undefined)
    try {
      storePending(operation)
      const result = await writePublication(projectId, operation)
      storePending(null)
      setState(result)
      if (operation.intent.action === 'save') setDraft(undefined)
      setFeedback({ message: operation.intent.action === 'export' ? 'Pacote local pronto para baixar.' : 'Revisão registrada e conferida no histórico.' })
    } catch (error) {
      if (isDefinitiveMediaError(error)) { storePending(null); setReload(value => value + 1) }
      setFeedback({ message: productionMediaError(error), error: true })
    } finally { setBusy(false); inFlight.current = false }
  }

  async function prepare() {
    setBusy(true)
    setFeedback(undefined)
    try {
      const value = await getPublicationProposals(projectId)
      setProposals(value)
      setDraft({ scriptRevisionId: value.scriptRevisionId, expectedRevisionId: state?.currentRevision?.id ?? null,
        document: state?.currentRevision?.scriptRevisionId === value.scriptRevisionId ? state.currentRevision.document : value.document })
    } catch (error) { setFeedback({ message: productionMediaError(error), error: true }) }
    finally { setBusy(false) }
  }

  async function inspectProvenance(outputId: string) {
    setBusy(true)
    setFeedback(undefined)
    try { setProvenance(await getApprovedProvenance(projectId, outputId)) }
    catch (error) { setFeedback({ message: productionMediaError(error), error: true }) }
    finally { setBusy(false) }
  }

  function start(intent: PublicationIntent) { void run({ key: crypto.randomUUID(), intent }) }
  const locked = disabled || loading || busy || !!loadError || pending !== null
  const revision = state?.currentRevision
  const language = revision?.document.language
  const output = state?.currentApprovedOutput
  const thumbnail = revision && output ? thumbnailUrl(projectId, revision.id, output.id) : ''
  const actualProvenance = provenance && output && provenance.outputId === output.id ? provenance : null

  return <section id="production-publication" className="production-panel production-media-panel" aria-labelledby="publication-heading">
    <div className="production-media-heading production-media-top">
      <h2 id="publication-heading">Pacote editorial</h2>
      <button className="production-button" type="button" disabled={loading || busy} onClick={() => setReload(value => value + 1)}>Atualizar pacote editorial</button>
    </div>
    {loading && <p role="status">Consultando revisões e exportações…</p>}
    {loadError && <p role="alert" className="production-feedback is-error">{loadError}</p>}
    {feedback && <p role={feedback.error ? 'alert' : 'status'} className={`production-feedback is-${feedback.error ? 'error' : 'success'}`}>{feedback.message}</p>}
    {pending && <div className="production-feedback production-pending">
      <p role="status">{busy ? 'Confirmando operação do pacote editorial…' : 'Há uma operação pendente de confirmação.'}</p>
      {!busy && <button className="production-button" type="button" disabled={disabled || loading} onClick={() => void run(pending)}>Retomar operação editorial</button>}
    </div>}
    {!!state?.blockers.length && <ul className="production-media-blocks">{state.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
    {state?.capabilities.canPrepareMetadata && <div className="production-media-group">
      <h3>Metadados</h3>
      {!draft && <button className="production-button" type="button" disabled={locked} onClick={() => void prepare()}>
        {revision ? 'Preparar nova revisão editorial' : 'Preparar metadados sugeridos'}
      </button>}
      {draft && <>
        <PublicationDraft document={draft.document} disabled={locked} onChange={document => setDraft({ ...draft, document })}
          onSave={document => start({ action: 'save', body: { expectedRevisionId: draft.expectedRevisionId, expectedScriptRevisionId: draft.scriptRevisionId, document } })} />
        <button className="production-button production-media-spacing" type="button" disabled={locked} onClick={() => setDraft(undefined)}>Fechar edição</button>
      </>}
    </div>}
    {output && <div className="production-actions production-media-spacing">
      <button className="production-button" type="button" disabled={locked} onClick={() => void inspectProvenance(output.id)}>Inspecionar fontes e créditos do vídeo</button>
    </div>}
    {actualProvenance ? <PublicationRights sources={actualProvenance.research.sources} credits={actualProvenance.credits} music={actualProvenance.music} />
      : proposals && proposals.scriptRevisionId === state?.scriptRevisionId ? <PublicationRights sources={proposals.sources} credits={proposals.credits} /> : null}
    {revision && <div className="production-media-group">
      <div className="production-media-heading"><h3>Revisão editorial {revision.number}</h3>
        <span className="production-status" data-status={revision.review?.decision ?? 'pending_review'}>{revision.review ? reviewLabel[revision.review.decision] : 'Aguardando checklist'}</span>
      </div>
      <p lang={language}><strong>{revision.document.titles[revision.document.selectedTitle]}</strong></p>
      <p lang={language} style={{ whiteSpace: 'pre-line' }}>{revision.document.descriptions[revision.document.selectedDescription]}</p>
      <p lang={language}>{revision.document.keywords.join(', ')}</p>
      {revision.document.disclosure && <p lang={language}>{revision.document.disclosure}</p>}
      {!!revision.document.chapters?.length && <><p>Capítulos{state?.chapters.length ? '' : ' · os tempos aparecem com o vídeo aprovado'}</p>
        <ul className="production-media-list">{revision.document.chapters.map((chapter, index) => <li className="production-media-item" key={chapter.paragraphId} lang={language}>
          {state?.chapters[index] ? `${state.chapters[index].timestamp} ` : ''}{chapter.title}
        </li>)}</ul></>}
      {!!state?.warnings.length && <ul className="production-media-blocks">{state.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
      <p>Texto sugerido para thumbnail · <span lang={language}>{revision.document.thumbnails[revision.document.selectedThumbnail]?.overlay || 'sem texto'}</span></p>
      <p>A imagem exportada é o quadro do vídeo, sem esse texto por cima.</p>
      {revision.review?.reason && <p>{revision.review.reason}</p>}
      {thumbnail && <>
        <button className="production-button" type="button" disabled={locked} onClick={() => { setThumbError(false); setVisibleThumb(visibleThumb === thumbnail ? '' : thumbnail) }}>
          {visibleThumb === thumbnail ? 'Ocultar thumbnail' : 'Visualizar thumbnail'}
        </button>
        {visibleThumb === thumbnail && <img className="production-media-visual" src={thumbnail} alt="Frame da thumbnail selecionada" onError={() => setThumbError(true)} />}
        {visibleThumb === thumbnail && thumbError && <p role="alert">A thumbnail deste vídeo está indisponível.</p>}
      </>}
      {state?.capabilities.canReview && <div className="production-actions production-media-spacing">
        <button className="production-button is-primary" type="button" disabled={locked || !!draft || !state.capabilities.canApprove} onClick={() => setDecision('approved')}>Aprovar revisão editorial</button>
        <button className="production-button is-danger" type="button" disabled={locked || !!draft} onClick={() => setDecision('rejected')}>Rejeitar revisão editorial</button>
      </div>}
      {state?.capabilities.canExport && output && <button className="production-button is-primary production-media-spacing" type="button" disabled={locked || !!draft}
        onClick={() => start({ action: 'export', body: { expectedRevisionId: revision.id, expectedOutputId: output.id } })}>Gerar pacote para upload manual</button>}
    </div>}
    {!!state && state.revisions.length > 1 && <details className="production-media-collapse">
      <summary>Histórico de revisões editoriais</summary>
      <ul className="production-media-list">{state.revisions.map(item => <li className="production-media-item" key={item.id}>
        <strong>Revisão {item.number}</strong> · <time dateTime={item.createdAt}>{date.format(new Date(item.createdAt))}</time>
        <p>{item.review ? reviewLabel[item.review.decision] : 'Aguardando checklist'}{item.review?.reason ? ` · ${item.review.reason}` : ''}</p>
      </li>)}</ul>
    </details>}
    {!!state?.packages.length && <div className="production-media-group"><h3>Pacotes para upload manual</h3>
      <ul className="production-media-list">{state.packages.map(item => <li className="production-media-item" key={item.id}>
        <p><time dateTime={item.createdAt}>{date.format(new Date(item.createdAt))}</time> · {item.archiveSha256.slice(0, 12)}</p>
        <div className="production-actions"><a className="production-button" href={packageUrl(projectId, item.id, true)}>Baixar pacote ZIP</a>
          <a href={packageUrl(projectId, item.id)} target="_blank" rel="noreferrer">Ver manifesto</a></div>
      </li>)}</ul>
    </div>}
    {decision && revision && <ReviewDialog decision={decision} onClose={() => setDecision(undefined)} onConfirm={(checklist, reason) =>
      start({ action: 'review', body: { revisionId: revision.id, expectedOutputId: output?.id ?? null, decision, confirmed: true, checklist, reason } })} />}
  </section>
}
