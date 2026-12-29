import { useCallback, useEffect, useRef, useState } from 'react'
import { projectOperations } from '../base/projectOperations'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import type { GestureAct } from '../tools/tools'
import { refused, remove, split, step, subjectOf, trimAtLine } from './gestures'
import type { Answer } from './gestures'
import { segmentOf } from './timelineItems'
import { frameOfSource, sourceOfFrame } from './timelineMap'
import { turnMagnet } from './useMagnet'

/** Saves a gesture, or says why it cannot be saved now. */
export type Commit = (name: string, steps: Extract<Answer, { steps: unknown }>['steps']) => string
export type Said = { text: string; bad: boolean; turn: number }
/** Frames that an arrow carries what has a time of its own: a tenth of a second, and a whole one with Shift. */
const nudge = 3, stride = 30

/**
 * Whether the keys are of the timeline: the focus is there, or on nothing. A button or a slider has keys of its own, and Delete on it would take
 * away a piece that the person was not looking at. The ruler is where the line of the timeline is.
 */
function onTimeline(target: Element | null) {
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
export function useGestures(document: SequenceDocument, commit: Commit | undefined) {
  const { source, selection, area, setGestures } = useDesk()
  const [said, setSaid] = useState<Said>({ text: '', bad: false, turn: 0 })
  const say = useCallback((text: string, bad = false) => setSaid(before => ({ text, bad, turn: before.turn + 1 })), [])

  const track = document.tracks.find(track => track.id === selection?.trackId)
  const item = track?.items.find(item => item.id === selection?.itemId)
  const chosen = track && item ? subjectOf(document, track, item) : null
  const line = () => frameOfSource(document.segments, source.read(), source.place(), segmentOf(document, item)?.id)

  /** Saves it, and takes the video to where the person goes on from. */
  function finish(answer: Answer) {
    const why = refused(answer) ? answer.why : commit?.(answer.name, answer.steps)
    if (why === undefined) return false
    const warns = refused(answer) ? undefined : answer.warns
    say(why || warns || (answer as { name: string }).name, Boolean(why || warns))
    if (why || refused(answer)) return false
    const place = answer.at !== undefined && sourceOfFrame(projectOperations(document, answer.steps).segments, answer.at)
    if (place) source.goTo(place)
    return true
  }

  function act(what: GestureAct, wide = false) {
    if (!commit) return
    switch (what) {
      case 'magnet': say(turnMagnet() ? 'Ímã ligado' : 'Ímã desligado'); return
      case 'split': finish(split(document, line(), chosen, crypto.randomUUID())); return
      case 'delete': case 'delete-space': finish(remove(document, chosen, what === 'delete-space')); return
      case 'trim-start': case 'trim-end': finish(trimAtLine(document, what === 'trim-start' ? 'start' : 'end', line(), chosen, wide)); return
      default: finish(step(document, chosen, what === 'move-before' ? -1 : 1, wide ? stride : nudge))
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
  const shown = able && (area === 'edit' || area === 'color')
  useEffect(() => {
    if (!shown) return
    const listen = (event: KeyboardEvent) => {
      const target = event.target instanceof Element ? event.target : null
      const what = actOfKey(event)
      // A panel over the screen has its own keys.
      if (!what || event.defaultPrevented || !onTimeline(target) || window.document.querySelector('dialog[open], [role=menu]')) return
      event.preventDefault()
      // Held down, a key would take the video away piece by piece.
      if (!event.repeat || what.startsWith('move-')) latest.current(what, event.shiftKey)
    }
    window.addEventListener('keydown', listen)
    return () => window.removeEventListener('keydown', listen)
  }, [shown])

  return { act, finish, said, say, line, chosen }
}
export type Gestures = ReturnType<typeof useGestures>
