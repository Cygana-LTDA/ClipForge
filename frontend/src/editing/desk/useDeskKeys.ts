import { useEffect, useRef } from 'react'
import { isTyped } from '../../shared/isTyped'
import type { ToolId } from '../../sequence/tools/tools'

/** The tool that a key with Ctrl (or Cmd) calls. The names are the ones that each tool shows as its `shortcut`. */
function toolOfKey({ key, shiftKey }: KeyboardEvent): ToolId | undefined {
  const letter = key.toLowerCase()
  if (letter === 'z') return shiftKey ? 'redo' : 'undo'
  if (shiftKey) return
  return letter === 'y' ? 'redo' : letter === 'k' ? 'search' : undefined
}

/** The keys that work in every area of Edição. `timeline`: whether it is in sight. Undoing and redoing out of sight would change the version without anybody seeing it. */
export function useDeskKeys(open: (id: ToolId) => void, timeline: boolean) {
  const latest = useRef({ open, timeline })
  useEffect(() => { latest.current = { open, timeline } })
  useEffect(() => {
    const listen = (event: KeyboardEvent) => {
      if (event.defaultPrevented || !(event.ctrlKey || event.metaKey) || event.altKey) return
      const id = toolOfKey(event)
      // In a field, Ctrl+Z is about what was typed there. The search is the exception: it opens from anywhere.
      if (!id || (id !== 'search' && isTyped(event.target instanceof Element ? event.target : null))) return
      // A panel over the screen, as the one of the colour, has its own keys.
      const covered = document.querySelector('dialog[open]')
      if (!covered || id === 'search') event.preventDefault()
      if (!covered && (id === 'search' || latest.current.timeline)) latest.current.open(id)
    }
    window.addEventListener('keydown', listen)
    return () => window.removeEventListener('keydown', listen)
  }, [])
}
