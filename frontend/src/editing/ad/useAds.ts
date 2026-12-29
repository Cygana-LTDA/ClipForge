import { useCallback, useEffect, useState } from 'react'
import { adProblem, listVerticalAds } from './adApi'
import type { Said, VerticalAdSummary } from './adApi'

export type Ads = ReturnType<typeof useAds>

/** The vertical ads of this computer. `place`: what is open, because leaving an ad may have changed what is left to decide in it. */
export function useAds(place: string) {
  const [ads, setAds] = useState<VerticalAdSummary[]>()
  const [problem, setProblem] = useState<Said>()
  const [reading, setReading] = useState(true)
  const [turn, setTurn] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    listVerticalAds(controller.signal).then(value => { if (!controller.signal.aborted) { setAds(value); setProblem(undefined) } })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setProblem(adProblem(failure)) })
      .finally(() => { if (!controller.signal.aborted) setReading(false) })
    return () => controller.abort()
  }, [turn, place])
  return { ads, problem, reading, readAgain: useCallback(() => { setReading(true); setTurn(value => value + 1) }, []) }
}
