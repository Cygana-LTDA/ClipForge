import { useEffect } from 'react'
import type { RefObject } from 'react'

/** Takes the keyboard to something once it is drawn. */
export const focusOn = (selector: string) => requestAnimationFrame(() => document.querySelector<HTMLElement>(selector)?.focus())

/** When what has the focus of the keyboard goes away, the focus goes to the part of the desk where it was, and not to the top of the page. */
export function useKeptFocus(desk: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const root = desk.current
    if (!root) return
    let last: { element: Element; part: HTMLElement } | undefined
    const keep = ({ target }: FocusEvent) => {
      const part = target instanceof Element ? target.closest<HTMLElement>('.desk > *') : null
      last = part && target instanceof Element ? { element: target, part } : undefined
    }
    const watch = new MutationObserver(() => {
      if (!last || last.element.isConnected || document.activeElement !== document.body) return
      last.part.focus({ preventScroll: true })
    })
    root.addEventListener('focusin', keep)
    watch.observe(root, { childList: true, subtree: true })
    return () => { root.removeEventListener('focusin', keep); watch.disconnect() }
  }, [desk])
}
