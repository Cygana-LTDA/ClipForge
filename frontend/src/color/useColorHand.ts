import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { gestureOf } from '../animation/documentHistory'
import { isTyped } from '../shared/isTyped'
import type { Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { useSequenceScreen } from '../sequence/base/useSequenceScreen'
import { ColourHand } from './sequenceColorHand'
import { CutFramings } from './sequenceColorCuts'
import { colourOperations } from './sequenceColorSave'
import type { Grade } from './sequenceColor'

/** Whether the mouse or a key is down now, for whoever has to know if a change comes from a hand that still holds something. */
function usePressed(onRelease: () => void, onEscape: () => boolean) {
  const [pressed] = useState(() => ({ mouse: false, keys: new Set<string>(), given: false }))
  useEffect(() => {
    const typed = (event: Event) => isTyped(event.target instanceof Element ? event.target : null)
    const down = () => { pressed.mouse = true; pressed.given = false }
    const up = () => { pressed.mouse = pressed.given = false; onRelease() }
    const press = (event: KeyboardEvent) => {
      // Esc gives the value back, and the control that is still held changes nothing more. The keys of the whole area leave alone what was answered.
      if (event.key === 'Escape' && onEscape()) { pressed.given = pressed.mouse; event.preventDefault(); return }
      // After the field took what was written in it.
      if (event.key === 'Enter' && typed(event)) setTimeout(onRelease)
      else pressed.keys.add(event.code)
    }
    // A number is let go when the person leaves the field, and not at each digit.
    const lift = (event: KeyboardEvent) => { pressed.keys.delete(event.code); if (!typed(event) && !pressed.keys.size) onRelease() }
    const leave = (event: FocusEvent) => { if (typed(event)) onRelease() }
    // What was down when the window lost the keyboard never says that it came up.
    const away = () => { pressed.mouse = pressed.given = false; pressed.keys.clear(); onRelease() }
    window.addEventListener('pointerdown', down, true)
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
    window.addEventListener('keydown', press, true)
    window.addEventListener('keyup', lift)
    window.addEventListener('focusout', leave)
    window.addEventListener('blur', away)
    return () => {
      window.removeEventListener('pointerdown', down, true)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', up)
      window.removeEventListener('keydown', press, true)
      window.removeEventListener('keyup', lift)
      window.removeEventListener('focusout', leave)
      window.removeEventListener('blur', away)
    }
  }, [pressed, onRelease, onEscape])
  return pressed
}

/** The colour of the area and the way it is saved (docs/index.html#cor-tela): it follows the hand, and letting go is one version. */
export function useColorHand({ scope, saved, start, document, batch, most, ready, shown, onSave, onHold }: {
  scope: string | null; saved: Grade | null; start: Grade
  document: SequenceDocument; batch: Operation[]; most: number; ready: boolean
  /** Whether the colour is on the screen. Out of it nothing stays in the hand. */
  shown: boolean
  onSave: (steps: Operation[], document: SequenceDocument | null) => string
  /** What lets go of the hand for whoever goes on, and what takes away the colour that still waits; or null. */
  onHold: (settle: (() => boolean) | null, takeBack?: () => boolean) => void
}) {
  const { format } = useSequenceScreen()
  const [hand] = useState(() => new ColourHand())
  const [framings] = useState(() => new CutFramings())
  const state = useSyncExternalStore(hand.subscribe, hand.read)
  const [{ release, giveBack }] = useState(() => ({ release: () => hand.release(), giveBack: () => hand.giveBack() }))
  const pressed = usePressed(release, giveBack)

  // Before the page is painted: a key may come right after.
  useLayoutEffect(() => {
    hand.sync({ scope, saved, start, document, batch, ready,
      build: colours => colourOperations(document, colours, batch, framings, format),
      read: colours => framings.read(document, colours.map(({ id }) => id), batch),
      send: (steps, made) => steps.length > most ? `Ainda ${most === 1 ? 'cabe 1 mudança' : `cabem ${most} mudanças`}, e aqui são ${steps.length}. Aplique as que esperam, ou mude menos trechos de uma vez.` : onSave(steps, made) })
  })
  // Read before it is needed. A failure is said when the colour is saved.
  useEffect(() => { framings.read(document, [scope], batch).catch(() => {}) }, [framings, document, scope, batch])
  useEffect(() => { if (!shown) hand.settle() }, [hand, shown])
  const holds = Boolean(state.held && !state.refusal) || state.waits
  const holding = useRef(onHold)
  useEffect(() => { holding.current = onHold })
  // Only what was taken is let go: the form of another area may hold the same hand.
  useEffect(() => {
    if (!holds) return
    holding.current(() => hand.settle(), () => hand.takeBack())
    return () => holding.current(null)
  }, [hand, holds])

  return useMemo(() => ({
    ...state, hand,
    /** A change made by a control. It is saved when the hand lets go, or at once when nothing holds it. */
    put(next: Grade) {
      if (pressed.given) return
      const held = gestureOf(window.document.activeElement)
      hand.change(next, !(held && isTyped(held)) && !pressed.mouse && !pressed.keys.size)
    },
    /** A change over the colour of this very moment, by something that took a while: it is a step of its own. */
    update(change: (grade: Grade) => Grade) { const next = change(hand.now); hand.settle(true); hand.change(next, true) },
  }), [state, hand, pressed])
}
export type ColorHand = ReturnType<typeof useColorHand>
