import type { Operation } from './sequenceAssembly'

type Field = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
/** Several presses of the arrows in a row are one change. */
const stillPressing = 500
const isField = (target: EventTarget | null): target is Field => target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement
/** Where a press puts the cursor, instead of changing something. */
const isWritten = (target: EventTarget | null) => target instanceof HTMLTextAreaElement || (target instanceof HTMLInputElement && ['text', 'number', 'search'].includes(target.type))
/** As if the person had written it: React only hears the event that comes after the setter of the browser. */
function write(field: Field, value: string) {
  Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), 'value')!.set!.call(field, value)
  field.dispatchEvent(new Event(field instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }))
}

export type Watch = {
  /** The operation that the fields say now. It may throw why there is none. */
  read: () => Operation | null
  look: (step: Operation | null) => void
  /** Saves it. The answer is why it was not done, or nothing. */
  keep: (step: Operation) => Promise<string>
  /** False for what the form does not save by itself. */
  saves: (step: Operation) => boolean
  /** Whether the hand has something that would be saved when it lets go. */
  hold: (on: boolean) => void
  onProblem: (problem: string) => void
}

/**
 * Follows the hand on a form: each change is shown, and letting go saves it. What is written is saved when the field is left, and Esc gives back what was
 * there before. It listens to the browser, because React does not tell when a slider was let go. `rest`: what the form says is already in the version;
 * without it, what the form brings chosen is shown, and saved, as soon as it opens.
 */
export function watchForm(form: HTMLFormElement, { read, look, keep, saves, hold, onProblem }: Watch, rest: boolean) {
  const over = new AbortController()
  let field: { element: Field; value: string } | null = null
  let held = false, dropped = false, keyed = false, touched = false, owed = false, closed = false, holding = false
  let drawing = 0
  let timer: ReturnType<typeof setTimeout> | undefined
  const said = () => { const step = form.checkValidity() ? read() : null; return step && { step, text: JSON.stringify(step) } }
  const quiet = () => { try { return said() } catch { return null } }
  let kept = rest ? quiet()?.text ?? '' : ''
  let now = kept

  const holds = (on: boolean) => { if (on !== holding) { holding = on; hold(on) } }
  const unsaved = (found: ReturnType<typeof said>) => found !== null && found.text !== kept && saves(found.step)

  function check() {
    const found = quiet()
    if (found) holds(unsaved(found))
    if (found && found.text !== now) {
      now = found.text
      look(now === kept ? null : found.step)
    }
    return found
  }
  function reason() {
    try { said() } catch (problem) { return (problem as Error).message }
    const wrong = [...form.elements].find(element => isField(element) && !element.validity.valid)
    return wrong ? `${(wrong as Field).labels?.[0]?.firstChild?.textContent?.trim() ?? ''}: ${(wrong as Field).validationMessage}`.replace(/^: /, '') : ''
  }
  async function settle() {
    clearTimeout(timer)
    owed = false
    const found = check()
    if (!found) { holds(false); if (touched) onProblem(reason()); return }
    if (!unsaved(found)) { onProblem(''); return }
    const before = kept
    kept = found.text
    if (field) field.value = field.element.value
    const answer = keep(found.step)
    // Only now: it is in the line of the changes, and the page never sees the hand empty in between.
    holds(false)
    const problem = await answer
    // It may be corrected and tried again.
    if (problem && kept === found.text) kept = before
    if (!closed) onProblem(problem)
  }
  // The hidden fields only have the new value after React draws.
  const later = (what: () => void) => { cancelAnimationFrame(drawing); drawing = requestAnimationFrame(what) }
  const save = () => { owed = true; later(() => void settle()) }
  const see = () => { if (!owed) later(check) }

  const on = <K extends keyof HTMLElementEventMap>(target: HTMLElement | Window, name: K, listen: (event: HTMLElementEventMap[K]) => void) =>
    target.addEventListener(name, listen as EventListener, { signal: over.signal })
  // The press of a slider has already moved it when the focus arrives: what it was before is what the press saw.
  on(form, 'focusin', ({ target }) => { if (isField(target) && !(held && field?.element === target)) field = { element: target, value: target.value } })
  on(form, 'pointerdown', ({ target }) => {
    keyed = false
    held = !isWritten(target)
    if (isField(target)) field = { element: target, value: target.value }
  })
  on(window, 'pointermove', () => { if (held) see() })
  for (const end of ['pointerup', 'pointercancel'] as const) on(window, end, () => { if (held && !dropped) save(); held = dropped = false })
  on(form, 'input', ({ target }) => {
    // The hand still has the slider that Esc gave back.
    if (dropped && field && target === field.element && field.element.value !== field.value) { write(field.element, field.value); return }
    touched = true
    // Before the next drawing, which may come too late for who is already leaving. And after this event: React hears it later than the form does, and
    // whatever draws the page now would give the field its old text back.
    setTimeout(() => { if (!closed && unsaved(quiet())) holds(true) })
    see()
  })
  on(form, 'change', ({ target }) => {
    touched = true
    if (!keyed || !(target instanceof HTMLInputElement) || !['number', 'range'].includes(target.type) || document.activeElement !== target) { save(); return }
    clearTimeout(timer)
    timer = setTimeout(save, stillPressing)
    owed = true
  })
  // At once: what the person does next, as a gesture on the timeline, comes after it and is made over it.
  on(form, 'focusout', () => { if (owed) { cancelAnimationFrame(drawing); void settle() } })
  on(form, 'click', ({ target }) => { if (target instanceof Element && target.closest('button[type=button]')) save() })
  on(form, 'keydown', event => {
    keyed = true
    if (event.key !== 'Escape' || !field || field.element.value === field.value) return
    event.preventDefault()
    event.stopPropagation()
    clearTimeout(timer)
    owed = false
    dropped = held
    write(field.element, field.value)
    onProblem('')
  })
  on(form, 'keyup', ({ target }) => { if (!isField(target)) { see(); clearTimeout(timer); timer = setTimeout(save, stillPressing) } })
  if (!rest) void settle()

  return {
    settle,
    /** What was already let go is saved, also when the form gives its place to another. */
    close() {
      over.abort()
      cancelAnimationFrame(drawing)
      if (owed) void settle()
      closed = true
      holds(false)
      clearTimeout(timer)
      look(null)
    },
  }
}
