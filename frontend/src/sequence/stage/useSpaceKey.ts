import { useEffect, useRef } from 'react'

/** What is chosen with Enter too: there the space plays, as in any editor. */
const chosenWithEnter = '.timeline-item, [data-space="plays"]'
/** What has a use of its own for the space bar. */
const typesSpace = `button:not(${chosenWithEnter}), a, input:not([type="range"]), select, textarea, video, summary, [contenteditable]`

/** The space bar plays and pauses the video of the stage while `on`. */
export function useSpaceKey(on: boolean, toggle: () => void) {
  const act = useRef(toggle)
  useEffect(() => { act.current = toggle })
  useEffect(() => {
    if (!on) return
    const listen = (event: KeyboardEvent) => {
      if (event.key !== ' ' || event.repeat || event.ctrlKey || event.altKey || event.metaKey || event.defaultPrevented) return
      if ((event.target instanceof Element && event.target.closest(typesSpace)) || window.document.querySelector('dialog[open], [role=menu]')) return
      event.preventDefault()
      act.current()
    }
    // The click of a button comes with the key going up.
    const release = (event: KeyboardEvent) => { if (event.key === ' ' && event.target instanceof Element && event.target.matches(chosenWithEnter)) event.preventDefault() }
    window.addEventListener('keydown', listen)
    window.addEventListener('keyup', release)
    return () => { window.removeEventListener('keydown', listen); window.removeEventListener('keyup', release) }
  }, [on])
}
