import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { request } from '../../shared/projectMedia'
import type { FinishCapabilities, ZoomCapabilities } from './sequenceAssembly'
import { sequenceScreen } from './sequenceFormat'
import type { SequenceFormats } from './sequenceFormat'
import type { MusicCapabilities } from '../../audio/sequence/sequenceMusic'

export type SequenceCapabilities = { finishing: FinishCapabilities; zoom: ZoomCapabilities; music?: MusicCapabilities; formats?: SequenceFormats }
export type CapabilitiesState = { value: SequenceCapabilities | null; error: string; reload: () => void }

/** The screen of the version being shown, for the fields below it. */
export const SequenceScreenContext = createContext(sequenceScreen())
export const useSequenceScreen = () => useContext(SequenceScreenContext)

/** What this API takes, read once for the whole panel. */
export function useSequenceCapabilities(path: string): CapabilitiesState {
  const [value, setValue] = useState<SequenceCapabilities | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    void request<SequenceCapabilities>(`${path}/capabilities`, { signal: controller.signal })
      .then(result => { setValue(result); setError('') })
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [path, attempt])
  return { value, error, reload: useCallback(() => { setError(''); setAttempt(count => count + 1) }, []) }
}
