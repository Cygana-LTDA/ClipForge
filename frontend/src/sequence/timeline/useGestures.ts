import { useCallback, useEffect, useRef, useState } from 'react'
import { projectOperations } from '../base/projectOperations'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import type { GestureAct } from '../tools/tools'
import { refused, remove, split, step, subjectOf, trimAtLine } from './gestures'
import type { Answer, Gesture, Subject } from './gestures'
import { segmentOf } from './timelineItems'
import { goToFrame, lineOf } from './timelineMap'
import { useAnimationLengths } from './useAnimationLengths'
import { turnMagnet } from './useMagnet'
import { useResizing } from './useResizing'

/** Saves a gesture, or says why it cannot be saved now. With `run` it may still grow, and waits for `settle`. */
export type Commit = (name: string, steps: Gesture['steps'], run?: string) => string
/** Where the gestures of the timeline are written. */
export type TimelineEditor = {
  commit: Commit
  /** The run that the next step can still join, at this very moment. */
  running: () => string | null
  settle: () => void
  /** False while the version on the screen is still arriving. */
  ready: boolean
  holdPreparation: (giveUp: (() => void) | null) => void
  /** What was being prepared did not go into the version, and why. */
  unmade: (name: string, why: string) => void
}
export type Said = { text: string; bad: boolean; turn: number }
/** Frames that an arrow carries what has a time of its own: a tenth of a second, and a whole one with Shift. */
const nudge = 3, stride = 30
/** How long the hand rests before what the arrows did is saved, in ms. A key that is held only repeats after the first wait of Windows, of up to a second. */
const rests = 600, holds = 1500

/**
 * Whether the keys are of the timeline: the focus is there, or on nothing. A button or a slider has keys of its own, and Delete on it would take
 * away a piece that the person was not looking at. The ruler is where the line of the timeline is. A slider has no use for a letter with Ctrl nor for an
 * arrow with Alt, which are of the timeline there too.
 */
export function onTimeline(target: Element | null, what: GestureAct) {
  if (target?.matches('input[type=range]') && (what === 'split' || what.startsWith('move-'))) return true
  if (!target?.matches('button, a, input, select, textarea, video, summary, [contenteditable], [tabindex="0"]')) return true
  return Boolean(target.closest('.sequence-timeline')) && (!target.matches('input') || Boolean(target.closest('.timeline-ruler')))
}

/** The key of each gesture, as its tool shows it (`shortcut`). */
function actOfKey(event: KeyboardEvent): GestureAct | undefined {
  const { key, ctrlKey, metaKey, altKey, shiftKey } = event
  const letter = key.toLowerCase()
  if (ctrlKey || metaKey) return letter === 'b' && !altKey && !shiftKey ? 'split' : undefined
  if (altKey) return key === 'ArrowLeft' ? 'move-before' : key === 'ArrowRight' ? 'move-after' : undefined
  if (key === 'Delete') return shiftKey ? 'delete-space' : 'delete'
  return ({ q: 'trim-start', w: 'trim-end', n: 'magnet' } as const)[letter as 'q' | 'w' | 'n']
}

/** The gestures of the bar, the keys and the menu, about what is chosen and the line of the timeline. The mouse has its own (useDrag.ts). */
export function useGestures(document: SequenceDocument, editor: TimelineEditor | undefined, music?: number) {
  const commit = editor?.commit
  const { source, selection, area, setGestures } = useDesk()
  const [said, setSaid] = useState<Said>({ text: '', bad: false, turn: 0 })
  const say = useCallback((text: string, bad = false) => setSaid(before => ({ text, bad, turn: before.turn + 1 })), [])

  const track = document.tracks.find(track => track.id === selection?.trackId)
  const item = track?.items.find(item => item.id === selection?.itemId)
  const animations = useAnimationLengths(document, Boolean(editor))
  const subject = (track: SequenceDocument['tracks'][number], item: TrackItem) => subjectOf(document, track, item, { animations, music })
  const chosen = track && item ? subject(track, item) : null
  const line = () => lineOf(source, document.segments, segmentOf(document, item)?.id)
  const [carrying, setCarrying] = useState(false)
  const resizing = useResizing({ document, busy: carrying || !editor?.ready, commit: (name, steps) => commit?.(name, steps) ?? '', say, hold: giveUp => editor?.holdPreparation(giveUp), unmade: (name, why) => editor?.unmade(name, why) })

  /** What the arrows are carrying, counted from where it was: `by` places for a piece, and frames for the rest. */
  const run = useRef<{ id: string; of: string; base: SequenceDocument; subject: Subject; by: number } | null>(null)
  const pause = useRef<number>(undefined)
  const settle = useRef(() => {})
  useEffect(() => { settle.current = () => { window.clearTimeout(pause.current); editor?.settle() } })
  const settleIn = useCallback((time: number) => { window.clearTimeout(pause.current); pause.current = window.setTimeout(() => settle.current(), time) }, [])

  /** One step of the arrows. While the hand does not rest they are one gesture, and only the whole way is saved. */
  function carry(way: -1 | 1, frames: number) {
    if (!chosen || !selection) { finish(step(document, null, way, frames)); return }
    const of = `${selection.trackId} ${selection.itemId}`
    const now = run.current?.of === of && run.current.id === editor?.running() ? run.current : { id: crypto.randomUUID(), of, base: document, subject: chosen, by: 0 }
    const pieces = now.subject.kind === 'segment'
    const by = now.by + way * (pieces ? 1 : frames)
    const answer: ReturnType<typeof step> = by ? step(now.base, now.subject, by, 1) : { name: '', steps: [], start: now.subject.start, at: now.subject.start }
    const went = refused(answer) || pieces ? by : answer.start - now.subject.start
    if (refused(answer) || went === now.by) { say(refused(answer) ? answer.why : answer.warns ?? 'Não dá para passar daqui.', true); return }
    if (finish(answer, now)) run.current = { ...now, by: went }
  }

  /** Saves it, and takes the video to where the person goes on from. `from`: the run that it goes on with, and the version where that began. */
  function finish(answer: Answer, from?: { id: string; base: SequenceDocument }) {
    if (!refused(answer) && answer.draws) { say(answer.warns ?? 'Preparando a animação no tamanho novo.', Boolean(answer.warns)); resizing.ask(answer); return true }
    const why = refused(answer) ? answer.why : commit?.(answer.name, answer.steps, from?.id)
    if (why === undefined) return false
    const warns = refused(answer) ? undefined : answer.warns
    say(why || warns || (answer as { name: string }).name, Boolean(why || warns))
    if (why || refused(answer)) return false
    if (answer.at !== undefined) { const next = projectOperations(from?.base ?? document, answer.steps); goToFrame(source, next, answer.at, next) }
    return true
  }

  function act(what: GestureAct, wide = false) {
    if (!commit) return
    switch (what) {
      case 'magnet': say(turnMagnet() ? 'Ímã ligado' : 'Ímã desligado'); return
      case 'split': finish(split(document, line(), chosen, crypto.randomUUID())); return
      case 'delete': case 'delete-space': finish(remove(document, chosen, what === 'delete-space')); return
      case 'trim-start': case 'trim-end': finish(trimAtLine(document, what === 'trim-start' ? 'start' : 'end', line(), chosen, wide)); return
      default: carry(what === 'move-before' ? -1 : 1, wide ? stride : nudge); settleIn(rests)
    }
  }

  const latest = useRef(act)
  useEffect(() => { latest.current = act })
  const able = Boolean(commit)
  useEffect(() => {
    if (!able) return
    setGestures(what => latest.current(what))
    return () => setGestures(null)
  }, [able, setGestures])
  // Going away from the window or from the screen, the hand is not on the keys any more.
  useEffect(() => {
    const rest = () => settle.current()
    window.addEventListener('blur', rest)
    return () => { window.removeEventListener('blur', rest); rest() }
  }, [])
  const shown = able && (area === 'edit' || area === 'color')
  useEffect(() => {
    if (!shown) return
    const listen = (event: KeyboardEvent) => {
      const target = event.target instanceof Element ? event.target : null
      const what = actOfKey(event)
      // A panel over the screen has its own keys.
      if (!what || event.defaultPrevented || !onTimeline(target, what) || window.document.querySelector('dialog[open], [role=menu]')) return
      event.preventDefault()
      // Held down, a key would take the video away piece by piece.
      if (!event.repeat || what.startsWith('move-')) latest.current(what, event.shiftKey)
      if (what.startsWith('move-')) settleIn(holds)
    }
    const letGo = (event: KeyboardEvent) => { if (event.key === 'Alt' || event.key.startsWith('Arrow')) settleIn(rests) }
    window.addEventListener('keydown', listen)
    window.addEventListener('keyup', letGo)
    return () => { window.removeEventListener('keydown', listen); window.removeEventListener('keyup', letGo) }
  }, [shown, settleIn])

  return { act, finish, said, say, line, subject, resizing, setCarrying }
}
export type Gestures = ReturnType<typeof useGestures>
