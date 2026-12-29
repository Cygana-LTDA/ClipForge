import { useEffect, useState } from 'react'
import { adProblem, readSpeakerMap } from './adApi'
import type { Said, SpeakerMap } from './adApi'

export type Voices = ReturnType<typeof useVoices>

/** The voices of the recording, read the first time the tool opens. */
export function useVoices(slug: string, opened: boolean) {
  const [map, setMap] = useState<SpeakerMap | null>()
  const [problem, setProblem] = useState<Said>()
  const [turn, setTurn] = useState(0)
  const [reading, setReading] = useState(true)
  useEffect(() => {
    if (!opened) return
    const controller = new AbortController()
    readSpeakerMap(slug, controller.signal).then(value => { if (!controller.signal.aborted) { setMap(value); setProblem(undefined) } })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setProblem(adProblem(failure)) })
      .finally(() => { if (!controller.signal.aborted) setReading(false) })
    return () => controller.abort()
  }, [slug, opened, turn])
  return { map, problem, reading, readAgain: () => { setReading(true); setProblem(undefined); setTurn(value => value + 1) } }
}
