import { useCallback, useRef, useSyncExternalStore } from 'react'
import { request } from '../../shared/projectMedia'
import type { SequenceDocument } from '../base/sequenceAssembly'
import type { SpokenWord } from './magnet'

const key = 'clipforge.edit-magnet'
const listeners = new Set<() => void>()
// Private windows refuse the storage: the choice then lasts while the page is open.
let chosen: boolean | null = null
function on() {
  if (chosen === null) {
    try { chosen = localStorage.getItem(key) !== 'off' } catch { chosen = true }
  }
  return chosen
}
/** Whether an edge that is dragged holds at the places of `marksOf`. It is the person's choice, kept in this browser. */
export const useMagnetOn = () => useSyncExternalStore(onChange => { listeners.add(onChange); return () => { listeners.delete(onChange) } }, on)
export function turnMagnet() {
  chosen = !on()
  try { localStorage.setItem(key, chosen ? 'on' : 'off') } catch { /* The choice above still holds. */ }
  for (const listener of listeners) listener()
  return chosen
}

const page = 200
/** The words of a transcript revision never change, so they are read once for each. */
const read = new Map<string, SpokenWord[]>()

/**
 * The words of the recording, read a page at a time the first time that somebody comes to the timeline. Until they arrive, or without a
 * transcript, the edges hold at the cuts all the same.
 */
export function useSpokenWords(path: string | undefined) {
  const asked = useRef('')
  const words = useRef<SpokenWord[]>([])
  const load = useCallback(async (document: SequenceDocument) => {
    if (!path || asked.current === path) return
    asked.current = path
    try {
      const revisions = await request<{ id: string; wordCount: number; isCurrent: boolean }[]>(path)
      const pinned = document.segments.find(segment => segment.transcript)?.transcript?.revisionId
      const revision = revisions.find(item => item.id === pinned) ?? revisions.find(item => item.isCurrent) ?? revisions[0]
      if (!revision) return
      const known = read.get(revision.id) ?? []
      words.current = known
      while (known.length < revision.wordCount) {
        const next = await request<{ words: SpokenWord[] }>(`${path}/${revision.id}/words?startIndex=${known.length}&count=${page}`)
        if (!next.words.length) break
        known.push(...next.words)
        read.set(revision.id, known)
      }
    } catch { asked.current = '' /* The next visit to the timeline asks again. */ }
  }, [path])
  return { words, load }
}
