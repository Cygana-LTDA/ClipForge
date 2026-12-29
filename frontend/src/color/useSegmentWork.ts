import { useEffect, useRef, useState } from 'react'
import { request } from '../shared/projectMedia'
import type { Project } from '../shared/projectMedia'
import { reasonOf } from './sequenceColorApi'
import { personTime } from './sequenceColorMask'
import { GAVE_UP, runColorJob } from './colorJob'
import { reviewStatusText } from '../sequence/base/sequenceReviewApi'
import { plainReason } from '../shared/plainReason'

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
  const running = useRef<{ mode: WorkMode; controller: AbortController } | null>(null)

  // A cut-out goes on without the panel, because it is kept for the next time. Nobody would be here to receive a face.
  useEffect(() => () => {
    const now = running.current
    now?.controller.abort(now.mode === 'mask-follow' ? GAVE_UP : undefined)
  }, [])

  function cancel() {
    const now = running.current
    running.current = null
    now?.controller.abort(GAVE_UP)
    setWork(null)
  }

  /** The answer of the reading, or null when it was stopped or failed: then `failure` says why. */
  async function run<T>(mode: WorkMode, span: WorkSpan): Promise<T | null> {
    cancel()
    const now = { mode, controller: new AbortController() }
    running.current = now
    const { signal } = now.controller
    const since = Date.now()
    setFailure(null)
    setWork({ mode, since, text: 'Na fila', progress: 0 })
    try {
      const job = await runColorJob(path, revisionId, { mode, ...span }, signal,
        ({ status, progress }) => setWork({ mode, since, text: reviewStatusText(status, progress), progress }), text => setFailure({ mode, text }))
      if (job.status !== 'completed') throw new Error(job.error ? plainReason(job.error) : (job.status === 'cancelled' ? 'O trabalho foi cancelado.' : 'O trabalho não terminou.'))
      return await request<T>(`${path}/revisions/${revisionId}/reviews/${job.id}/artifact`, { signal })
    } catch (reason) {
      if (!signal.aborted) setFailure({ mode, text: reasonOf(reason) })
      return null
    } finally { if (running.current === now) { running.current = null; setWork(null) } }
  }
  return { work, failure, personTime: personTime(blocks, fps), run, cancel, fail: (mode: WorkMode, text: string) => setFailure(text ? { mode, text } : null) }
}
export type SegmentWork = ReturnType<typeof useSegmentWork>
