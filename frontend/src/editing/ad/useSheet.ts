import { useEffect, useState } from 'react'
import { adProblem, readPreviewImage } from './adApi'
import type { Said } from './adApi'

type State = { status: 'loading' } | { status: 'missing' } | { status: 'error'; said: Said } | { status: 'ready'; url: string; size: number }
export type Sheet = ReturnType<typeof useSheet>

/** The sheet of frames, read the first time something shows it. */
export function useSheet(slug: string, opened: boolean) {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [turn, setTurn] = useState(0)
  useEffect(() => {
    if (!opened) return
    const controller = new AbortController()
    let url = ''
    readPreviewImage(slug, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      if (!blob) { setState({ status: 'missing' }); return }
      url = URL.createObjectURL(blob)
      setState({ status: 'ready', url, size: blob.size })
    }).catch((failure: unknown) => { if (!controller.signal.aborted) setState({ status: 'error', said: adProblem(failure) }) })
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url) }
  }, [slug, opened, turn])
  return { state, readAgain: () => { setState({ status: 'loading' }); setTurn(value => value + 1) } }
}
