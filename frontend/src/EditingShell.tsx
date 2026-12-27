import type { KeyboardEvent, ReactNode } from 'react'

/**
 * A browser in English drops the comma from a field of numbers, and 1,5 becomes 15. The point is read by all of them. Heard here for every field of
 * Edição, the ones in a dialog or in another panel too, because a field that had to ask for it would be forgotten.
 */
const pointForComma = (event: KeyboardEvent) => {
  if (event.key !== ',' || event.ctrlKey || event.metaKey || !(event.target instanceof HTMLInputElement) || event.target.type !== 'number') return
  event.preventDefault()
  document.execCommand('insertText', false, '.')
}

/** What is around the whole of Edição. */
export default function EditingShell({ children }: { children: ReactNode }) {
  return <div className="app-shell" onKeyDown={pointForComma}>{children}</div>
}
