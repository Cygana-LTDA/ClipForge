import type { Operation, SequenceDocument } from '../base/sequenceAssembly'

/**
 * What the person did once, however many operations it takes: it is named, taken away and refused as one thing. `gesture`: it came from the
 * timeline, and would be saved at once if nothing were waiting before it. `document`: the version with it, when the server already said how it is.
 */
export type Change = { id: string; name?: string; steps: Operation[]; gesture?: boolean; document?: SequenceDocument }

/** Operations that one version takes, as the API counts them. */
export const most = 50

export const stepsOf = (changes: Change[]) => changes.flatMap(change => change.steps)
export const fits = (changes: Change[], steps: Operation[]) => stepsOf(changes).length + steps.length <= most
export const sameChanges = (some: Change[], others: Change[]) => some.length === others.length && some.every((change, index) => change === others[index])
