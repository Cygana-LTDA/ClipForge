import type { Operation } from '../base/sequenceAssembly'

/**
 * What the person did once, however many operations it takes: it is named, taken away and refused as one thing. `gesture`: it came from the
 * timeline, and would be saved at once if nothing were waiting before it.
 */
export type Change = { id: string; name?: string; steps: Operation[]; gesture?: boolean }

/** Operations that one version takes, as the API counts them. */
export const most = 50

export const stepsOf = (changes: Change[]) => changes.flatMap(change => change.steps)
export const fits = (changes: Change[], steps: Operation[]) => stepsOf(changes).length + steps.length <= most
export const sameChanges = (some: Change[], others: Change[]) => some.length === others.length && some.every((change, index) => change === others[index])
