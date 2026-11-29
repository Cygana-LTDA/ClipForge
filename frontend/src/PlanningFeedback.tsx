import { planningError } from './videoPlanningApi'
import type { PendingPlanningCommand } from './videoPlanningApi'

export default function PlanningFeedback({ error, busy, pending, retry }: {
  error?: unknown
  busy: boolean
  pending: PendingPlanningCommand | null
  retry: () => void
}) {
  return <>
    {error != null && <p className="production-feedback is-error" role="alert">{planningError(error)}</p>}
    {pending && <div className="production-feedback production-pending">
      <p role="status">{busy ? 'Confirmando operação na API local…' : 'Há uma confirmação pendente.'}</p>
      {!busy && <button className="production-button" type="button" onClick={retry}>Retomar operação</button>}
    </div>}
  </>
}
