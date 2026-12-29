import { useState } from 'react'
import type { FocusEvent, KeyboardEvent } from 'react'

const stops = (list: HTMLElement) => [...list.querySelectorAll<HTMLElement>('[data-stop]')]

/**
 * One stop of the Tab key for a whole list. An hour of speech has a thousand phrases, and nobody could Tab past them to the rest of
 * the screen. Inside, the arrows walk; `[data-stop]` marks each place, and the one where the person was is where Tab comes back to.
 */
export function useOneStop(count: number, start: number, back: string, next: string) {
  const [last, setLast] = useState<number | null>(null)
  return {
    stop: Math.min(last ?? Math.max(start, 0), count - 1),
    list: {
      onFocus: (event: FocusEvent<HTMLElement>) => {
        const index = stops(event.currentTarget).indexOf(event.target as HTMLElement)
        if (index >= 0) setLast(index)
      },
      onKeyDown: (event: KeyboardEvent<HTMLElement>) => {
        // With Alt or Ctrl the arrows are of whoever uses the list, as when they carry an item.
        if (event.altKey || event.ctrlKey || event.metaKey) return
        const all = stops(event.currentTarget)
        const from = all.indexOf(event.target as HTMLElement)
        const to = { [back]: from - 1, [next]: from + 1, Home: 0, End: all.length - 1 }[event.key]
        if (from < 0 || to === undefined) return
        event.preventDefault()
        all[to]?.focus()
      },
    },
  }
}
