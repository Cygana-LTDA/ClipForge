import { useEffect, useRef } from 'react'
import { readPending, storePending } from './adApi'
import type { Notice } from './AdParts'

/** What the API said of a request after the person had left the ad. `settled`: the same request does not go again. */
type LateAnswer = { key: string; settled: boolean; notice?: Notice }
const waiting = new Set<() => void>()

/** Keeps the answer for when the ad opens again, or gives it at once when the person has already come back to it. */
export function leaveAnswer(slug: string, kind: 'decision' | 'music', answer: LateAnswer) {
  storePending(slug, `${kind}-answer`, answer)
  for (const look of waiting) look()
}

export function useLateAnswer(slug: string, kind: 'decision' | 'music', hear: (answer: LateAnswer) => void) {
  const act = useRef(hear)
  useEffect(() => { act.current = hear })
  useEffect(() => {
    const look = () => {
      const answer = readPending<LateAnswer>(slug, `${kind}-answer`)
      if (!answer) return
      storePending(slug, `${kind}-answer`, null)
      act.current(answer)
    }
    look()
    waiting.add(look)
    return () => { waiting.delete(look) }
  }, [slug, kind])
}

/** Gives up the request that waits, unless another one has taken its place. */
export function settlePending(slug: string, kind: 'decision' | 'music', key: string) {
  if (readPending<{ key: string }>(slug, kind)?.key === key) storePending(slug, kind, null)
}

/** Whether the desk that asked is still on the screen. */
export function useHere() {
  const here = useRef(false)
  useEffect(() => { here.current = true; return () => { here.current = false } }, [])
  return here
}
