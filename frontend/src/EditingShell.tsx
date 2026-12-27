import type { KeyboardEvent, ReactNode } from 'react'

/**
 * A browser in English drops the comma from a field of numbers, and 1,5 becomes 15: there the point goes in its place. One in Portuguese takes it, and
 * then what the person typed stays as it is. The field itself says which one it is, because it follows the language of the browser's own interface, and
 * `navigator.language` is the one of the pages: the comma is typed, and a field that dropped it tells of no comma in its `input` event.
 * Heard here for every field of Edição, the ones in a dialog or in another panel too, because a field that had to ask for it would be forgotten.
 */
const pointForComma = (event: KeyboardEvent) => {
  if (event.key !== ',' || event.ctrlKey || event.metaKey || !(event.target instanceof HTMLInputElement) || event.target.type !== 'number') return
  event.preventDefault()
  const field = event.target
  let taken = false
  const heard = (typed: Event) => { taken ||= (typed as InputEvent).data === ',' }
  field.addEventListener('input', heard)
  document.execCommand('insertText', false, ',')
  field.removeEventListener('input', heard)
  if (!taken) document.execCommand('insertText', false, '.')
}

/** What is around the whole of Edição. */
export default function EditingShell({ children }: { children: ReactNode }) {
  return <div className="app-shell" onKeyDown={pointForComma}>{children}</div>
}
