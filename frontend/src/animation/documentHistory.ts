/**
 * Undo and redo of the document in the editor. It keeps the text itself, not the changes: undoing back to what was
 * opened gives the same bytes, and the document is then not marked as changed.
 */

export type DocumentHistory = {
  past: readonly string[]
  present: string
  future: readonly string[]
  /** What is making the current step: changes of the same gesture (one drag, typing in one field) are one step. */
  gesture: object | null
}

/** Every step holds a whole document. */
export const MAX_STEPS = 100

export const startHistory = (text: string): DocumentHistory => ({ past: [], present: text, future: [], gesture: null })

export function record(history: DocumentHistory, next: string, gesture: object | null = null): DocumentHistory {
  const { past, present } = history
  if (next === present) return history
  if (!gesture || gesture !== history.gesture) return { past: [...past, present].slice(-MAX_STEPS), present: next, future: [], gesture }
  // A drag that came back to where it started leaves no step behind.
  if (next === past[past.length - 1]) return { past: past.slice(0, -1), present: next, future: [], gesture: null }
  return { ...history, present: next }
}

/** The next change starts another step. */
export const seal = (history: DocumentHistory): DocumentHistory => (history.gesture ? { ...history, gesture: null } : history)

export function undo({ past, present, future }: DocumentHistory): DocumentHistory {
  if (past.length === 0) return { past, present, future, gesture: null }
  return { past: past.slice(0, -1), present: past[past.length - 1], future: [present, ...future], gesture: null }
}

export function redo({ past, present, future }: DocumentHistory): DocumentHistory {
  if (future.length === 0) return { past, present, future, gesture: null }
  return { past: [...past, present], present: future[0], future: future.slice(1), gesture: null }
}

const TYPED = 'textarea, input:not([type="checkbox"], [type="radio"], [type="range"], [type="color"], [type="file"])'

/** The field takes text, so Ctrl+Z in it is the browser's. */
export const isTyped = (element: Element | null) => !!element?.matches(TYPED)

/** The gesture of a change made now. A button, a list or a choice is always a step of its own. */
export const gestureOf = (element: Element | null) => (element?.matches(TYPED + ', [data-gesture]') ? element : null)
