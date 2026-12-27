import { useRef, useState } from 'react'
import { ProductionApiError } from '../shared/productionMediaApi'
import { readPendingPlanning, storePendingPlanning, verifyPlanningCommand } from './videoPlanningApi'
import type { PendingPlanningCommand, PlanDetail, PlanningCommand } from './videoPlanningApi'

export function usePlanningWrite(planId?: string) {
  const [pending, setPending] = useState(() => readPendingPlanning(planId))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const inFlight = useRef(false)

  async function run(operation: PendingPlanningCommand): Promise<PlanDetail | undefined> {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setError(undefined)
    setPending(operation)
    storePendingPlanning(planId, operation)
    try {
      const result = await verifyPlanningCommand(operation)
      storePendingPlanning(planId, null)
      setPending(null)
      return result
    } catch (failure) {
      if (failure instanceof ProductionApiError && failure.status >= 400 && failure.status < 500
        && failure.status !== 408 && failure.status !== 429) {
        storePendingPlanning(planId, null)
        setPending(null)
      }
      setError(failure)
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  return {
    pending, busy, error, locked: busy || pending !== null,
    submit: (command: PlanningCommand) => pending ? Promise.resolve(undefined) : run({ command, key: crypto.randomUUID() }),
    retry: () => pending ? run(pending) : Promise.resolve(undefined),
  }
}
