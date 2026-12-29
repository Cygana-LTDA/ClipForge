import { useEffect, useRef, useState } from 'react'
import { adProblem, readPreviewImage } from './adApi'
import type { Said } from './adApi'

type State = { status: 'loading' } | { status: 'missing' } | { status: 'error'; said: Said } | { status: 'ready'; url: string; size: number }
export type Sheet = ReturnType<typeof useSheet>

/** The sheet of frames, read the first time something shows it and each time the ad is read again (`turn`): the one in sight stays until the other arrives. */
export function useSheet(slug: string, opened: boolean, turn: number) {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [again, setAgain] = useState(0)
  const [reading, setReading] = useState(false)
  const shown = useRef('')
  useEffect(() => () => { URL.revokeObjectURL(shown.current) }, [])
  useEffect(() => {
    if (!opened) return
    const controller = new AbortController()
    readPreviewImage(slug, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      const before = shown.current
      shown.current = blob ? URL.createObjectURL(blob) : ''
      setState(blob ? { status: 'ready', url: shown.current, size: blob.size } : { status: 'missing' })
      if (before) URL.revokeObjectURL(before)
    }).catch((failure: unknown) => { if (!controller.signal.aborted) setState({ status: 'error', said: adProblem(failure) }) })
      .finally(() => { if (!controller.signal.aborted) setReading(false) })
    return () => controller.abort()
  }, [slug, opened, turn, again])
  return { state, reading: reading || state.status === 'loading', readAgain: () => { if (state.status === 'error') setState({ status: 'loading' }); setReading(true); setAgain(value => value + 1) } }
}
