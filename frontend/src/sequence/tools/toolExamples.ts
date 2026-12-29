import { useSyncExternalStore } from 'react'

const key = 'clipforge.edit-examples'
const listeners = new Set<() => void>()
// Private windows refuse the storage: the choice then lasts while the page is open.
let chosen: boolean | null = null
function shown() {
  if (chosen === null) {
    try { chosen = localStorage.getItem(key) !== 'off' } catch { chosen = true }
  }
  return chosen
}

/** Whether the examples move and appear over the buttons. It is the person's choice, kept in this browser. */
export const useToolExamples = () => useSyncExternalStore(onChange => {
  listeners.add(onChange)
  return () => { listeners.delete(onChange) }
}, shown)

export function showToolExamples(on: boolean) {
  chosen = on
  try { localStorage.setItem(key, on ? 'on' : 'off') } catch { /* The choice above still holds. */ }
  for (const listener of listeners) listener()
}
