import { useEffect, useMemo, useRef, useState } from 'react'
import { isTyped } from '../../shared/isTyped'
import { adProblem, isDefinitiveError, listeningKindLabels, readPending, storePending, submitListeningDecision } from './adApi'
import type { ListeningDecision, ListeningDecisionKind, ListeningItem, PendingDecision, VerticalAdDetail } from './adApi'
import { CAPTION_LIMIT, isPendingItem, nextPendingAfter, pointName, PREROLL_SECONDS, sameAction } from './adListening'
import type { Notice } from './AdParts'
import { leaveAnswer, settlePending, useHere, useLateAnswer } from './lateAnswer'
import type { AdPlayer } from './useAdPlayer'
import { focusOn } from './useKeptFocus'

export type Listening = ReturnType<typeof useListening>

const focusItem = (id: string) => focusOn(`[data-listen-item="${CSS.escape(id)}"]`)
/** Whether the keys go into a text. The caption that was sent is not one: its field only waits for the answer. */
const isWriting = () => !!document.querySelector('dialog[open]') || (isTyped(document.activeElement) && !document.activeElement!.closest('.ad-item form'))
/** The second click of a double click comes up to this long after the first, and its point may have opened in between. */
const SAME_GESTURE = 700
const anotherWaits: Notice = { error: true, text: 'Uma decisão ainda espera resposta. Envie de novo ou descarte, e depois decida esta.' }

/** The decisions of the ad, with the ones just confirmed by the API over the document until the next one arrives. */
export function useDecisions(ad: VerticalAdDetail) {
  const [local, setLocal] = useState<{ source: VerticalAdDetail; decisions: Record<string, ListeningDecision> }>({ source: ad, decisions: {} })
  const items = useMemo(() => {
    const decisions = local.source === ad ? local.decisions : {}
    return (ad.listening?.items ?? []).map(item => decisions[item.id] ? { ...item, decision: decisions[item.id], pending: false } : item)
  }, [ad, local])
  const decided = (id: string, decision: ListeningDecision) =>
    setLocal(current => ({ source: ad, decisions: { ...(current.source === ad ? current.decisions : {}), [id]: decision } }))
  return { items, decided }
}

/** Listening to each point and saying whether the caption is right. `open`: the tool is on the screen, so its keys work. */
export function useListening({ ad, items, decided, player, open, onDecided, onLate }: {
  ad: VerticalAdDetail; player: AdPlayer; open: boolean; onDecided: () => void
  /** A refusal that came while the person was in another ad. */
  onLate: (notice: Notice) => void
} & ReturnType<typeof useDecisions>) {
  const firstPending = items.find(isPendingItem)
  const [filter, setFilter] = useState<'pending' | 'all'>(firstPending ? 'pending' : 'all')
  const [selectedId, setSelectedId] = useState(firstPending?.id ?? items[0]?.id ?? '')
  const [preroll, setPreroll] = useState(true)
  const [advance, setAdvance] = useState(true)
  const [replacing, setReplacing] = useState(false)
  const [caption, setCaption] = useState('')
  const [captionError, setCaptionError] = useState('')
  const [pending, setPending] = useState(() => readPending<PendingDecision>(ad.slug, 'decision'))
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice>()
  const inFlight = useRef(false)
  const here = useHere()
  /** The point that is open after a decision, without the person having chosen it. */
  const arrived = useRef({ id: '', at: 0 })

  const visible = filter === 'pending' ? items.filter(item => isPendingItem(item) || item.id === selectedId) : items
  const selected = items.find(item => item.id === selectedId) ?? visible[0]
  const canReplace = !!selected && selected.kind !== 'cut-edge' && selected.expected !== null
  const locked = busy || !!pending
  const from = (item: ListeningItem) => Math.max(0, item.start - (preroll ? PREROLL_SECONDS : 0))

  const repeat = () => { if (selected && player.state === 'ready') player.playStretch(selected.id, from(selected), selected.end) }
  const toggle = () => { if (player.playing) player.pause(); else repeat() }

  function choose(item: ListeningItem | undefined, focus = false, byItself = false) {
    if (!item) return
    arrived.current = { id: byItself ? item.id : '', at: performance.now() }
    player.pause()
    setSelectedId(item.id)
    setReplacing(false)
    setCaptionError('')
    // The video waits on the item, so its first frame is in sight before it plays.
    player.goTo(from(item))
    // The focus follows the item, so a later Space plays the new one instead of pressing again the button that had the focus, which would decide
    // the next one without anybody hearing it.
    if (focus) focusItem(item.id)
  }

  function step(offset: number) {
    if (!visible.length) return
    const index = visible.findIndex(item => item.id === selected?.id)
    choose(visible[(index + offset + visible.length) % visible.length], true)
  }

  // An answer may come much later, so it looks at what is on the screen then, and not at what was there when the decision left.
  const screen = useRef({ items, selected, open, advance, choose, decided, onDecided })
  useEffect(() => { screen.current = { items, selected, open, advance, choose, decided, onDecided } })

  async function send(action: PendingDecision) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true); setNotice(undefined)
    setPending(action); storePending(ad.slug, 'decision', action)
    let said: Notice, settled = true, decision: ListeningDecision | undefined
    try {
      const result = await submitListeningDecision(ad.slug, action)
      decision = {
        decision: result.decision ?? action.decision, caption: result.caption ?? action.caption ?? null,
        decidedAt: result.decidedAt ?? new Date().toISOString(),
      }
      const before = (result as { replayed?: boolean }).replayed ? ' Ela já estava gravada.' : ''
      said = { text: action.decision === 'confirmed' ? `Gravado: a legenda confere.${before}`
        : `Gravado: a nova legenda é «${decision.caption}».${before} Ela aparece no vídeo quando o agente montar de novo.` }
    } catch (error) {
      settled = isDefinitiveError(error)
      said = { error: true, ...adProblem(error) }
    }
    inFlight.current = false
    if (settled) settlePending(ad.slug, 'decision', action.key)
    const elsewhere = { ...said, text: `Em ${pointName(items.find(item => item.id === action.itemId), listeningKindLabels)}: ${said.text}` }
    // The ad that is open now may have a point with the same name.
    if (!here.current) { leaveAnswer(ad.slug, 'decision', { key: action.key, settled, notice: decision ? undefined : elsewhere }); return }

    setBusy(false)
    if (settled) setPending(null)
    const now = screen.current
    const same = now.selected?.id === action.itemId
    setNotice(same ? said : elsewhere)
    if (!decision) return
    now.decided(action.itemId, decision)
    now.onDecided()
    if (same) setReplacing(false)
    // Whoever went to another point or another tool, or is writing, stays there.
    if (!same || !now.open || isWriting()) return
    const next = now.advance ? nextPendingAfter(now.items, action.itemId) : undefined
    if (next) now.choose(next, true, true)
    else { arrived.current = { id: action.itemId, at: performance.now() }; focusItem(action.itemId) }
  }
  useLateAnswer(ad.slug, 'decision', ({ key, settled, notice: late }) => {
    if (settled) setPending(current => current?.key === key ? null : current)
    if (late) onLate(late)
    else onDecided()
  })

  function decide(decision: ListeningDecisionKind, text?: string) {
    if (!selected || busy) return
    // Nobody has heard a point that opened under the finger: a second click or key is still the decision of the one before.
    // That click left the focus on its button, and there the space bar would decide the point instead of playing it.
    if (arrived.current.id === selected.id && performance.now() - arrived.current.at < SAME_GESTURE) { focusItem(selected.id); return }
    // Repeating the same action reuses its Idempotency-Key, so the API records it only once.
    if (pending) {
      if (sameAction(pending, selected.id, decision, text)) void send(pending)
      else setNotice(anotherWaits)
      return
    }
    void send({ key: crypto.randomUUID(), itemId: selected.id, decision, caption: text })
  }

  function openReplace() {
    if (!selected || !canReplace || busy) return
    if (pending) { setNotice(anotherWaits); return }
    // Whoever writes a caption chose this point.
    arrived.current.id = ''
    setReplacing(true)
    setCaption(selected.decision?.caption ?? selected.expected ?? '')
    setCaptionError('')
  }

  function submitReplace() {
    const text = caption.trim()
    if (!text) { setCaptionError('Escreva a nova legenda.'); return }
    if (text.length > CAPTION_LIMIT) { setCaptionError(`A legenda pode ter até ${CAPTION_LIMIT} letras.`); return }
    setCaptionError('')
    decide('replace-caption', text)
  }

  // Space is of the stage, which plays the stretch while this tool is open.
  const keys = useRef<Record<string, () => void>>({})
  useEffect(() => { keys.current = { r: repeat, c: () => decide('confirmed'), t: openReplace, j: () => step(1), k: () => step(-1) } })
  useEffect(() => {
    if (!open) return
    const listen = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return
      const target = event.target instanceof HTMLElement ? event.target : null
      if (isTyped(target) || target?.isContentEditable || target?.matches('select') || document.querySelector('dialog[open]')) return
      const key = event.key.toLowerCase()
      const act = Object.hasOwn(keys.current, key) ? keys.current[key] : undefined
      if (!act) return
      event.preventDefault()
      // A key held down goes on through the list, and never decides one item after the other.
      if (!event.repeat || key === 'j' || key === 'k') act()
    }
    window.addEventListener('keydown', listen)
    return () => window.removeEventListener('keydown', listen)
  }, [open])

  return {
    items, visible, selected, filter, setFilter, preroll, setPreroll, advance, setAdvance, replacing, caption, captionError, pending, busy, notice, locked, canReplace,
    waiting: items.filter(isPendingItem).length, choose, step, toggle, repeat, decide, openReplace, submitReplace,
    write: (text: string) => { setCaption(text); setCaptionError('') },
    cancelReplace: () => { setReplacing(false); focusOn('.ad-decide [aria-keyshortcuts="T"]') },
    // The buttons of what waits go away with it.
    sendAgain: () => { if (!pending) return; if (selected) focusItem(selected.id); void send(pending) },
    drop: () => { setPending(null); storePending(ad.slug, 'decision', null); if (selected) focusItem(selected.id) },
  }
}
