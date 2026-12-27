import { request } from '../shared/projectMedia'
import { reasonOf } from './sequenceColorApi'
import { jsonPost, reviewIsActive } from '../sequence/base/sequenceReviewApi'
import type { ReviewJob } from '../sequence/base/sequenceReviewApi'

/** Why a wait is aborted when the person gave the work up: the server stops too. Aborted without it, the work goes on and is kept for the next time. */
export const GAVE_UP = 'gave-up'

/**
 * Asks for a work of the machine queue and waits until it is ready or failed (docs/index.html#cor-previa). Each request makes its own work,
 * so stopping one never stops what another window asked for.
 * @param onStuck The person gave up and the server did not stop: nobody waits for this work any more, and it still takes the machine.
 */
export async function runColorJob(path: string, revisionId: string, ask: object, signal: AbortSignal, onStep: (job: ReviewJob) => void, onStuck: (text: string) => void): Promise<ReviewJob> {
  const reviews = `${path}/revisions/${revisionId}/reviews`
  // Without the signal: a request that was already on its way makes a work, and its id is needed to stop it.
  let job = await request<ReviewJob>(reviews, jsonPost({ schema: 'clipforge.sequence-review', version: 1, requestId: crypto.randomUUID(), ...ask }))
  const { id } = job
  const stop = () => {
    if (signal.reason === GAVE_UP) request(`/jobs/${id}/cancel`, { method: 'POST' }).catch((reason: unknown) => onStuck(`Não deu para cancelar, e o trabalho continua no computador até terminar. Motivo: ${reasonOf(reason)}`))
  }
  if (signal.aborted) stop()
  signal.throwIfAborted()
  signal.addEventListener('abort', stop)
  try {
    while (reviewIsActive(job)) {
      onStep(job)
      await new Promise(resolve => setTimeout(resolve, 500))
      signal.throwIfAborted()
      job = await request<ReviewJob>(`${reviews}/${id}`, { signal })
    }
    return job
  } finally { signal.removeEventListener('abort', stop) }
}
