import { useEffect, useState } from 'react'
import { mediaRequest } from './productionMediaApi'

/**
 * What a queued job waits for, in one sentence (`waitReason` of GET /api/jobs/{id}). It asks by itself, only while the job is
 * queued, so any screen that lists a job shows the reason with one line. Nothing to say, or no answer: nothing on the screen.
 */
export default function JobWaitReason({ jobId, status, className = 'job-wait-reason' }: {
  jobId: string | null | undefined; status: string | undefined; className?: string;
}) {
  const [wait, setWait] = useState<{ jobId: string; reason: string | null }>()
  const queued = status === 'queued'
  useEffect(() => {
    if (!queued || !jobId) return
    const controller = new AbortController()
    let timer: number | undefined
    async function poll(id: string) {
      try {
        const job = await mediaRequest<{ waitReason?: string | null }>(`/jobs/${encodeURIComponent(id)}`, { signal: controller.signal })
        if (!controller.signal.aborted) setWait({ jobId: id, reason: job.waitReason ?? null })
      } catch { /* The screen that lists the job already reports a lost API. */ }
      if (!controller.signal.aborted) timer = window.setTimeout(() => void poll(id), 3000)
    }
    void poll(jobId)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [queued, jobId])
  return queued && wait?.reason && wait.jobId === jobId ? <p role="status" className={className}>{wait.reason}</p> : null
}
