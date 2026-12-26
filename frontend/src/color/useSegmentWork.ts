import { useEffect, useRef, useState } from 'react'
import { request } from '../projectMedia'
import type { Project } from '../projectMedia'
import { reasonOf } from './sequenceColorApi'
import { personTime } from './sequenceColorMask'
import { inWords } from './sequenceColorWords'
import { jsonPost, reviewIsActive, reviewStatusText } from '../sequenceReviewApi'
import type { ReviewJob } from '../sequenceReviewApi'

export type WorkMode = 'mask-follow' | 'person-mask'
export type WorkSpan = { trackId: string; itemId: string; startFrame: number; endFrame: number; reframeRegion?: { x: number; y: number; width: number; height: number } }

/** What following a face takes on this machine once its turn comes, in words. Measured: 3 seconds and little more for a long segment. */
export function followTime(frames: number): string {
  const seconds = Math.ceil((3 + frames / 30) / 5) * 5
  return seconds < 60 ? `cerca de ${seconds} segundos` : `cerca de ${Math.ceil(seconds / 60)} ${seconds === 60 ? 'minuto' : 'minutos'}`
}

/**
 * The two readings that a mask may need, which take a while and wait in the queue of the machine (docs/index.html#cor-mascaras): following a face and cutting
 * the person out. One at a time in the panel, with its progress, its failure and the way to stop it.
 */
export function useSegmentWork(path: string, revisionId: string, blocks: number) {
  const [fps, setFps] = useState<number>()
  // Only for the time that is said before cutting a person out, so its failure is not worth a message.
  useEffect(() => { request<Partial<Project>>(path.replace(/\/sequence$/, '')).then(({ fps: rate }) => setFps(rate || undefined), () => {}) }, [path])
  const [work, setWork] = useState<{ mode: WorkMode; since: number; text: string; progress: number } | null>(null)
  const [failure, setFailure] = useState<{ mode: WorkMode; text: string } | null>(null)
  const running = useRef<{ mode: WorkMode; controller: AbortController; id: string } | null>(null)
  const stop = (id: string) => void request(`/jobs/${id}/cancel`, { method: 'POST' }).catch(() => {})

  // A cut-out goes on without the panel, because it is kept for the next time. Nobody would be here to receive a face.
  useEffect(() => () => {
    const now = running.current
    now?.controller.abort()
    if (now?.id && now.mode === 'mask-follow') stop(now.id)
  }, [])

  function cancel() {
    const now = running.current
    running.current = null
    now?.controller.abort()
    if (now?.id) stop(now.id)
    setWork(null)
  }

  /** The answer of the reading, or null when it was stopped or failed: then `failure` says why. */
  async function run<T>(mode: WorkMode, span: WorkSpan): Promise<T | null> {
    cancel()
    const now = { mode, controller: new AbortController(), id: '' }
    running.current = now
    const { signal } = now.controller
    const since = Date.now()
    setFailure(null)
    setWork({ mode, since, text: 'Na fila', progress: 0 })
    try {
      const reviews = `${path}/revisions/${revisionId}/reviews`
      // Without the signal: a request that was already on its way makes a work, and its id is needed to stop it.
      let job = await request<ReviewJob>(reviews, jsonPost({ schema: 'clipforge.sequence-review', version: 1, requestId: crypto.randomUUID(), mode, ...span }))
      now.id = job.id
      if (signal.aborted) { stop(job.id); return null }
      while (reviewIsActive(job)) {
        setWork({ mode, since, text: reviewStatusText(job.status, job.progress), progress: job.progress })
        await new Promise(resolve => setTimeout(resolve, 500))
        signal.throwIfAborted()
        job = await request<ReviewJob>(`${reviews}/${job.id}`, { signal })
      }
      if (job.status !== 'completed') throw new Error(job.error ?? (job.status === 'cancelled' ? 'O trabalho foi cancelado.' : 'O trabalho não terminou.'))
      return await request<T>(`${reviews}/${job.id}/artifact`, { signal })
    } catch (reason) {
      if (!signal.aborted) setFailure({ mode, text: reasonOf(reason) })
      return null
    } finally { if (running.current === now) { running.current = null; setWork(null) } }
  }
  return { work, failure, personTime: personTime(blocks, fps), run, cancel, fail: (mode: WorkMode, text: string) => setFailure(text ? { mode, text: inWords(text) } : null) }
}
export type SegmentWork = ReturnType<typeof useSegmentWork>
