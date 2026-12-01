import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  isDefinitiveError, isPendingItem, listeningKindLabels, readPending, seconds, skillPaths, storePending, submitListeningDecision,
  verticalAdError, verticalAdVideoUrl,
} from './verticalAdsApi'
import type { ListeningDecision, ListeningDecisionKind, ListeningItem, PendingDecision, VerticalAdDetail } from './verticalAdsApi'

const PREROLL_SECONDS = 0.3
const CAPTION_LIMIT = 120
const kindHelp = {
  caption: 'A retranscrição do trecho diverge da legenda.',
  elision: 'Divergência coberta pela tabela de elisões (ex.: pra/para). Confira se a legenda soa natural com a fala.',
  'cut-edge': 'O corte fica a menos de 0,25 s de fala fora de quadro (ditado). Confira se nenhuma voz do ditado vaza.',
  cover: 'Confira o texto e o quadro da capa.',
}
const decisionLabels: Record<ListeningDecisionKind, string> = { confirmed: 'Confere', 'replace-caption': 'Trocar legenda' }
const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

type Status = 'pending' | 'decided' | 'resolved'
function itemStatus(item: ListeningItem): Status {
  if (isPendingItem(item)) return 'pending'
  return item.resolved ? 'resolved' : 'decided'
}
const statusLabels: Record<Status, string> = { pending: 'A decidir', decided: 'Decisão registrada', resolved: 'Resolvido' }

function sameAction(pending: PendingDecision, itemId: string, decision: ListeningDecisionKind, caption?: string) {
  return pending.itemId === itemId && pending.decision === decision && (pending.caption ?? '') === (caption ?? '')
}

const normalizeWord = (word: string) => word.toLocaleLowerCase('pt-BR').replace(/[^\p{L}\p{N}]/gu, '')

/** Word-level LCS: marks the heard words that are missing from the expected caption. */
function HeardDiff({ expected, heard }: { expected: string; heard: string }) {
  const a = expected.split(/\s+/).filter(Boolean).map(normalizeWord)
  const b = heard.split(/\s+/).filter(Boolean)
  const nb = b.map(normalizeWord)
  const table = Array.from({ length: a.length + 1 }, () => new Array<number>(nb.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) for (let j = nb.length - 1; j >= 0; j--) {
    table[i][j] = a[i] === nb[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1])
  }
  const marks: boolean[] = []
  let i = 0
  let j = 0
  while (j < nb.length) {
    if (i < a.length && a[i] === nb[j]) { marks.push(false); i++; j++ }
    else if (i < a.length && table[i + 1][j] >= table[i][j + 1]) i++
    else { marks.push(true); j++ }
  }
  return <>{b.map((word, index) => <span key={index}>{index > 0 && ' '}{marks[index] ? <mark className="va-diff">{word}</mark> : word}</span>)}</>
}

function isTextTarget(target: EventTarget | null) {
  return target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
}

export default function VerticalAdListening({ ad, onDecided }: { ad: VerticalAdDetail; onDecided: () => void }) {
  const [local, setLocal] = useState<{ source: VerticalAdDetail; decisions: Record<string, ListeningDecision> }>({ source: ad, decisions: {} })
  // Decisions confirmed by the API are shown at once; they are dropped as soon as a refreshed document arrives.
  const items = useMemo(() => {
    const decisions = local.source === ad ? local.decisions : {}
    // A decision just confirmed by the API is current, so the item stops being pending until the next refresh.
    return (ad.listening?.items ?? []).map(item => decisions[item.id] ? { ...item, decision: decisions[item.id], pending: false } : item)
  }, [ad, local])
  const firstPending = items.find(item => itemStatus(item) === 'pending')
  const [filter, setFilter] = useState<'pending' | 'all'>(firstPending ? 'pending' : 'all')
  const [selectedId, setSelectedId] = useState(firstPending?.id ?? items[0]?.id ?? '')
  const [preroll, setPreroll] = useState(true)
  const [advance, setAdvance] = useState(true)
  const [replacing, setReplacing] = useState(false)
  const [caption, setCaption] = useState('')
  const [captionError, setCaptionError] = useState('')
  const [pending, setPending] = useState(() => readPending<PendingDecision>(ad.slug, 'decision'))
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ error?: boolean; text: string }>()
  const [videoState, setVideoState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [segment, setSegment] = useState<{ itemId: string; end: number }>()
  const [position, setPosition] = useState(0)
  const video = useRef<HTMLVideoElement>(null)
  const segmentEnd = useRef<number | null>(null)
  const frame = useRef(0)
  const inFlight = useRef(false)
  const captionInput = useRef<HTMLInputElement>(null)

  const visible = filter === 'pending' ? items.filter(item => itemStatus(item) === 'pending' || item.id === selectedId) : items
  const selected = items.find(item => item.id === selectedId) ?? visible[0]
  const pendingCount = items.filter(item => itemStatus(item) === 'pending').length
  const canReplace = !!selected && selected.kind !== 'cut-edge' && selected.expected !== null
  const locked = busy || !!pending

  const stopSegment = useCallback(() => {
    segmentEnd.current = null
    cancelAnimationFrame(frame.current)
    setSegment(undefined)
    video.current?.pause()
  }, [])

  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  // `timeupdate` fires only ~4 times per second, so the stop point is watched on every animation frame.
  const watchSegment = useCallback(() => {
    const tick = () => {
      const element = video.current
      const end = segmentEnd.current
      if (!element || end === null) return
      if (element.currentTime >= end) {
        element.pause()
        element.currentTime = end
        segmentEnd.current = null
        setSegment(undefined)
        return
      }
      frame.current = requestAnimationFrame(tick)
    }
    cancelAnimationFrame(frame.current)
    frame.current = requestAnimationFrame(tick)
  }, [])

  const playSegment = useCallback(async (item: ListeningItem | undefined) => {
    const element = video.current
    if (!element || !item || videoState !== 'ready') return
    cancelAnimationFrame(frame.current)
    element.currentTime = Math.max(0, item.start - (preroll ? PREROLL_SECONDS : 0))
    segmentEnd.current = item.end
    setSegment({ itemId: item.id, end: item.end })
    try {
      await element.play()
      watchSegment()
    } catch {
      segmentEnd.current = null
      setSegment(undefined)
      setNotice({ error: true, text: 'O navegador não conseguiu tocar o vídeo. Clique no player e tente de novo.' })
    }
  }, [preroll, videoState, watchSegment])

  function toggleSegment() {
    if (segment) stopSegment()
    else void playSegment(selected)
  }

  const choose = useCallback((item: ListeningItem | undefined, focus = false) => {
    if (!item) return
    stopSegment()
    setSelectedId(item.id)
    setReplacing(false)
    setCaptionError('')
    // Parks the player on the item so its first frame is visible before playback.
    if (video.current && videoState === 'ready') video.current.currentTime = Math.max(0, item.start - (preroll ? PREROLL_SECONDS : 0))
    // Focus follows the selection so a later Space plays the new item instead of re-pressing
    // the decision button that still had focus (which would decide the next item unheard).
    if (focus) requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-listen-item="${CSS.escape(item.id)}"]`)?.focus())
  }, [preroll, stopSegment, videoState])

  function step(offset: number) {
    if (!visible.length) return
    const index = visible.findIndex(item => item.id === selected?.id)
    choose(visible[(index + offset + visible.length) % visible.length], true)
  }

  function nextPendingAfter(itemId: string) {
    const start = items.findIndex(item => item.id === itemId)
    for (let offset = 1; offset <= items.length; offset++) {
      const candidate = items[(start + offset) % items.length]
      if (candidate.id !== itemId && itemStatus(candidate) === 'pending') return candidate
    }
  }

  async function send(action: PendingDecision) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true); setNotice(undefined)
    setPending(action); storePending(ad.slug, 'decision', action)
    try {
      const result = await submitListeningDecision(ad.slug, action)
      const decision: ListeningDecision = {
        decision: result.decision ?? action.decision, caption: result.caption ?? action.caption ?? null,
        decidedAt: result.decidedAt ?? new Date().toISOString(),
      }
      setPending(null); storePending(ad.slug, 'decision', null)
      setLocal(current => ({ source: ad, decisions: { ...(current.source === ad ? current.decisions : {}), [action.itemId]: decision } }))
      setReplacing(false)
      const replayed = (result as { replayed?: boolean }).replayed ? ' (a API já tinha esta decisão)' : ''
      setNotice({ text: action.decision === 'confirmed'
        ? `Decisão registrada: ${action.itemId} confere${replayed}.`
        : `Troca registrada para ${action.itemId}${replayed}. Ela só aparece no vídeo depois de um novo render pela Skill.` })
      const next = advance ? nextPendingAfter(action.itemId) : undefined
      if (next) choose(next, true)
      else requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-listen-item="${CSS.escape(action.itemId)}"]`)?.focus())
      onDecided()
    } catch (error) {
      if (isDefinitiveError(error)) { setPending(null); storePending(ad.slug, 'decision', null) }
      setNotice({ error: true, text: verticalAdError(error) })
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  function decide(decision: ListeningDecisionKind, text?: string) {
    if (!selected || busy) return
    // Repeating the same action reuses its Idempotency-Key, so the API records it only once.
    if (pending) {
      if (sameAction(pending, selected.id, decision, text)) void send(pending)
      else setNotice({ error: true, text: 'Reenvie ou descarte a decisão pendente antes de registrar outra.' })
      return
    }
    void send({ key: crypto.randomUUID(), itemId: selected.id, decision, caption: text })
  }

  function openReplace() {
    if (!selected || !canReplace || locked) return
    setReplacing(true)
    setCaption(selected.decision?.caption ?? selected.expected ?? '')
    setCaptionError('')
    requestAnimationFrame(() => captionInput.current?.focus())
  }

  function submitReplace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = caption.trim()
    if (!text) { setCaptionError('Escreva a nova legenda.'); return }
    if (text.length > CAPTION_LIMIT) { setCaptionError(`A legenda pode ter até ${CAPTION_LIMIT} caracteres.`); return }
    setCaptionError('')
    decide('replace-caption', text)
  }

  // Shortcuts are ignored while typing and leave native activation of buttons and links untouched.
  const handlers = useRef({ toggleSegment, step, decide, openReplace, playSegment, selected })
  useEffect(() => { handlers.current = { toggleSegment, step, decide, openReplace, playSegment, selected } })
  useEffect(() => {
    function onKey(event: globalThis.KeyboardEvent) {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey || isTextTarget(event.target)) return
      if (document.querySelector('dialog[open]')) return
      const target = event.target instanceof HTMLElement ? event.target : null
      const h = handlers.current
      const key = event.key.toLowerCase()
      if (key === ' ') {
        const onSelectedItem = target?.closest<HTMLElement>('[data-listen-item]')?.dataset.listenItem === h.selected?.id
        if (target?.closest('button, a, summary, [role="tab"]') && !onSelectedItem) return
        event.preventDefault(); h.toggleSegment()
      } else if (key === 'r') { event.preventDefault(); void h.playSegment(h.selected) }
      else if (key === 'c') { event.preventDefault(); h.decide('confirmed') }
      else if (key === 't') { event.preventDefault(); h.openReplace() }
      else if (key === 'j') { event.preventDefault(); h.step(1) }
      else if (key === 'k') { event.preventDefault(); h.step(-1) }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [])

  const paths = skillPaths(ad)
  const queueError = ad.listening?.error ? <p className="production-feedback is-error" role="alert">{ad.listening.error}</p> : null
  if (!ad.listening || ad.listening.available === false) return <div className="va-section">
    <h2>Escuta assistida</h2>
    {queueError}
    <div className="production-empty"><p>A fila de escuta ainda não foi gerada para este anúncio. Depois do render, rode a revisão da Skill para criar <code>review/listen.json</code>:</p>
      <pre className="va-command">python skills/clipforge-vertical-ad/scripts/review.py {paths.edit} --work {paths.work}</pre>
      {!paths.known && <p>A pasta de trabalho é <code>build/</code> quando existe <code>build/timing.js</code>; senão, a própria pasta do anúncio.</p>}</div>
  </div>

  if (!items.length) return <div className="va-section">
    <h2>Escuta assistida</h2>
    {queueError}
    <p className="production-empty">A revisão não encontrou trechos para ouvir: nenhuma divergência de legenda, elisão, borda de corte ou capa.</p>
  </div>

  return <div className="va-section va-listening">
    <div className="production-media-heading">
      <h2>Escuta assistida</h2>
      <p className="va-muted">{pendingCount ? `${pendingCount} de ${items.length} itens a decidir` : `Todos os ${items.length} itens têm decisão`}</p>
    </div>
    {queueError}
    <p className="va-note">Ouça só o trecho de cada item e decida se a legenda confere. Trocar uma legenda registra a decisão em <code>review/listen-decisions.json</code>; o app não altera o <code>edit.json</code> nem o vídeo, e a troca só vale depois de um novo render pela Skill.</p>
    {notice && <p className={`production-feedback is-${notice.error ? 'error' : 'success'}`} role={notice.error ? 'alert' : 'status'}>{notice.text}</p>}
    {busy && <p className="production-feedback" role="status">Enviando decisão para a API local…</p>}
    {pending && !busy && <div className="production-feedback production-pending">
      <p role="status">A decisão “{decisionLabels[pending.decision]}” para <code>{pending.itemId}</code> ainda não foi confirmada pela API.</p>
      <div className="production-actions">
        <button type="button" className="production-button is-primary" onClick={() => void send(pending)}>Reenviar decisão</button>
        <button type="button" className="production-button" onClick={() => { setPending(null); storePending(ad.slug, 'decision', null) }}>Descartar</button>
      </div>
    </div>}
    <div className="va-listen-layout">
      <div className="va-queue-panel">
        <div className="va-segmented" role="group" aria-label="Itens exibidos">
          <button type="button" aria-pressed={filter === 'pending'} onClick={() => setFilter('pending')}>A decidir ({pendingCount})</button>
          <button type="button" aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>Todos ({items.length})</button>
        </div>
        {visible.length === 0 ? <p className="production-empty">Nenhum item a decidir. Veja “Todos” para revisar decisões.</p>
          : <ol className="va-queue" aria-label="Fila de escuta">{visible.map(item => {
            const status = itemStatus(item)
            return <li key={item.id}>
              <button type="button" data-listen-item={item.id} aria-current={item.id === selected?.id ? 'true' : undefined} onClick={() => choose(item)}>
                <span className="va-queue-top"><span className="va-kind" data-kind={item.kind}>{listeningKindLabels[item.kind] ?? item.kind}</span>
                  <span className="va-muted">{item.take ?? 'sem trecho'} · {seconds(item.start)}</span></span>
                <span className="va-queue-text">{item.expected ?? item.note ?? item.id}</span>
                <span className="va-status" data-status={status}>{statusLabels[status]}</span>
              </button>
            </li>
          })}</ol>}
      </div>
      <div className="va-stage">
        <div className="va-player">
          {!ad.output.exists && <p className="production-empty">O MP4 deste edit ainda não existe. Rode o build pela Skill para ouvir os trechos.</p>}
          {ad.output.exists && <>
            <video ref={video} src={verticalAdVideoUrl(ad.slug)} controls playsInline preload="auto"
              aria-label={`Vídeo de ${ad.title}`}
              onLoadedMetadata={() => {
                setVideoState('ready')
                if (video.current && selected) video.current.currentTime = Math.max(0, selected.start - (preroll ? PREROLL_SECONDS : 0))
              }}
              onError={() => setVideoState('error')}
              onTimeUpdate={event => setPosition(event.currentTarget.currentTime)}
              onSeeked={event => setPosition(event.currentTarget.currentTime)}
              onPause={() => { if (segmentEnd.current !== null) { segmentEnd.current = null; setSegment(undefined) } }} />
            {videoState === 'loading' && <p role="status" className="va-muted">Carregando vídeo…</p>}
            {videoState === 'error' && <p role="alert" className="production-feedback is-error">Não foi possível carregar o MP4 pela API local.</p>}
          </>}
        </div>
        {selected && <article className="va-item" aria-labelledby="va-item-title">
          <div className="production-media-heading">
            <h3 id="va-item-title"><span className="va-kind" data-kind={selected.kind}>{listeningKindLabels[selected.kind] ?? selected.kind}</span> {selected.take ?? 'Sem trecho'}</h3>
            <code className="va-muted">{selected.id}</code>
          </div>
          <p className="va-muted">{seconds(selected.start)} → {seconds(selected.end)} ({seconds(selected.end - selected.start)}) · {kindHelp[selected.kind] ?? selected.note ?? ''}</p>
          <div className="production-actions va-play-actions">
            <button type="button" className="production-button is-primary" disabled={!ad.output.exists || videoState !== 'ready'} onClick={toggleSegment}
              aria-keyshortcuts="Space">{segment ? 'Parar' : 'Tocar trecho'}</button>
            <button type="button" className="production-button" disabled={!ad.output.exists || videoState !== 'ready'} onClick={() => void playSegment(selected)}
              aria-keyshortcuts="R">Repetir</button>
            <label className="va-check"><input type="checkbox" checked={preroll} onChange={event => setPreroll(event.target.checked)} /> Pré-roll de 0,3 s</label>
          </div>
          <p className="va-muted va-position" aria-live="off">{segment ? `Tocando até ${seconds(segment.end)} · ` : ''}posição {seconds(position)}</p>
          <dl className="va-compare">
            <div><dt>Esperado (legenda)</dt><dd>{selected.expected ?? '—'}</dd></div>
            <div><dt>Ouvido (retranscrição)</dt><dd>{selected.heard == null ? '—'
              : selected.expected ? <HeardDiff expected={selected.expected} heard={selected.heard} /> : selected.heard}</dd></div>
            {selected.note && <div className="is-wide"><dt>Nota</dt><dd>{selected.note}</dd></div>}
          </dl>
          {selected.decision && <div className="va-decision" data-resolved={selected.resolved} data-stale={!!selected.decision.stale}>
            <strong>{selected.decision.decision === 'confirmed' ? 'Decisão registrada: confere'
              : <>Decisão registrada: trocar legenda por “{selected.decision.caption}”</>}</strong>
            <span className="va-muted"> · {dateFormat.format(new Date(selected.decision.decidedAt))}</span>
            {selected.decision.stale ? <p>O texto esperado ou ouvido mudou depois desta decisão. Ouça de novo e decida outra vez.</p>
              : selected.resolved ? <p>Item resolvido.</p>
              : selected.decision.decision === 'replace-caption'
                ? <p>Aguardando novo render: aplique a troca no <code>edit.json</code> e gere de novo pela Skill. O app não altera o documento.</p>
                : <p>Confirmado: o item saiu das pendências.</p>}
          </div>}
          {selected.resolved && !selected.decision && <p className="va-decision" data-resolved="true"><strong>Item resolvido</strong> sem decisão nesta fila.</p>}
          <div className="production-actions">
            <button type="button" className="production-button is-primary" disabled={locked} onClick={() => decide('confirmed')} aria-keyshortcuts="C">Confere</button>
            <button type="button" className="production-button" disabled={locked || !canReplace} onClick={openReplace} aria-keyshortcuts="T"
              aria-expanded={replacing}>Trocar legenda</button>
            <button type="button" className="production-button" onClick={() => step(1)} aria-keyshortcuts="J">Próximo</button>
            <label className="va-check"><input type="checkbox" checked={advance} onChange={event => setAdvance(event.target.checked)} /> Avançar após decidir</label>
          </div>
          {!canReplace && selected.kind === 'cut-edge' && <p className="va-muted">Borda de corte não se corrige pela legenda: se vazar ditado, ajuste o corte no <code>edit.json</code> e renderize de novo pela Skill.</p>}
          {replacing && <form className="production-form va-replace" onSubmit={submitReplace} noValidate>
            <label>Nova legenda
              <input ref={captionInput} value={caption} maxLength={CAPTION_LIMIT + 20} aria-describedby="va-caption-help va-caption-error"
                aria-invalid={!!captionError} onChange={event => { setCaption(event.target.value); setCaptionError('') }} />
            </label>
            <p id="va-caption-help" className="va-muted">{caption.trim().length}/{CAPTION_LIMIT} caracteres. A troca não muda o vídeo: ela exige um novo render pela Skill.</p>
            {captionError && <p id="va-caption-error" role="alert" className="production-feedback is-error">{captionError}</p>}
            <div className="production-actions">
              <button type="submit" className="production-button is-primary" disabled={locked}>Registrar troca</button>
              <button type="button" className="production-button" onClick={() => setReplacing(false)}>Cancelar troca</button>
            </div>
          </form>}
        </article>}
        <div className="va-shortcuts" aria-label="Atalhos de teclado">
          <span><kbd>Espaço</kbd> tocar/parar</span><span><kbd>R</kbd> repetir</span><span><kbd>C</kbd> confere</span>
          <span><kbd>T</kbd> trocar legenda</span><span><kbd>J</kbd> próximo</span><span><kbd>K</kbd> anterior</span>
        </div>
      </div>
    </div>
  </div>
}
