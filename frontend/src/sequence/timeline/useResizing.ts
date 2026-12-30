import { useCallback, useEffect, useRef, useState } from 'react'
import { isAbort } from '../../animation/animationApi'
import { cancelOverlay, followOverlay, overlayFailure, startOverlay } from '../base/overlayJob'
import type { OverlayStatus } from '../base/overlayJob'
import type { GraphicsItem, GraphicsOperation, SequenceDocument } from '../base/sequenceAssembly'
import { overtaken, stays } from './gestures'
import type { Gesture } from './gestures'

type Step = GraphicsOperation & { op: 'put-graphics' }
/** An animation that is being drawn in another size. The version has the old one until it is ready. */
export type Resizing = { id: string; name: string; before: GraphicsItem; step: Step; status: OverlayStatus | null; ready: boolean }

/**
 * The size of an animation, which the server only takes with the picture of exactly that stretch (docs/index.html#animacao-overlay). The gesture asks for
 * the drawing and the version waits for it. Each animation is prepared by itself, and a new size takes the place of the one before.
 */
export function useResizing({ document, busy, commit, say, hold }: {
  document: SequenceDocument
  /** Something is in the hand, or the version on the screen is still arriving: what gets ready goes in after that. */
  busy: boolean
  commit: (name: string, steps: Gesture['steps']) => string
  say: (text: string, bad?: boolean) => void
  /** Told how to give all of it up, while there is any. Leaving the screen asks because of it. */
  hold: (giveUp: (() => void) | null) => void
}) {
  const [all, setAll] = useState<Resizing[]>([])
  const working = useRef(new Map<string, AbortController>())
  const drop = useCallback((id: string) => {
    working.current.get(id)?.abort()
    working.current.delete(id)
    setAll(before => before.filter(item => item.id !== id))
  }, [])

  async function draw(id: string, { animationProjectId: project, animationRevisionId: revision, fromFrame: from, toFrame: to }: Step) {
    const controller = new AbortController()
    working.current.set(id, controller)
    const { signal } = controller
    const change = (now: Partial<Resizing>) => { if (!signal.aborted) setAll(before => before.map(item => item.id === id ? { ...item, ...now } : item)) }
    let job = ''
    try {
      const first = await startOverlay({ project, revision, from, to })
      job = first.job.id
      signal.throwIfAborted()
      const last = await followOverlay(first, signal, status => change({ status }))
      signal.throwIfAborted()
      if (last.job.status === 'completed') { change({ ready: true }); return }
      say(`${last.job.status === 'failed' ? overlayFailure(last) : 'O preparo da animação foi cancelado.'} ${stays}`, true)
      drop(id)
    } catch (reason) {
      if (!signal.aborted) { say(`${isAbort(reason) ? 'O preparo da animação parou.' : (reason as Error).message} ${stays}`, true); drop(id); return }
      // Nobody waits for it any more. The one that already ended has nothing to cancel, and says so.
      if (job) void cancelOverlay(job).catch(() => {})
    }
  }

  const ready = busy ? undefined : all.find(item => item.ready)
  const land = useRef(() => {})
  useEffect(() => {
    land.current = () => {
      if (!ready) return
      const why = overtaken(document, ready) || commit(ready.name, [ready.step])
      say(why || ready.name, Boolean(why))
      drop(ready.id)
    }
  })
  const landing = ready?.id
  useEffect(() => { if (landing) land.current() }, [landing])

  const some = all.length > 0
  const holds = useRef(hold)
  useEffect(() => { holds.current = hold })
  useEffect(() => {
    if (!some) return
    const { current } = working
    holds.current(() => { for (const id of [...current.keys()]) drop(id) })
    return () => holds.current(null)
  }, [some, drop])
  useEffect(() => {
    const { current } = working
    return () => { for (const controller of current.values()) controller.abort(); current.clear() }
  }, [])

  return {
    all,
    ask({ name, steps }: Gesture) {
      const step = steps[0] as Step
      const before = document.graphics!.items.find(item => item.id === step.id)!
      const other = all.find(item => item.step.id === step.id)
      // The same size again is the same drawing, which is already on its way.
      if (other && JSON.stringify(other.step) === JSON.stringify(step)) return
      if (other) drop(other.id)
      const id = crypto.randomUUID()
      setAll(items => [...items, { id, name, before, step, status: null, ready: false }])
      void draw(id, step)
    },
    cancel(id: string) { drop(id); say(`Cancelado. ${stays}`, true) },
  }
}
