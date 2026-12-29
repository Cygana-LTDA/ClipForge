import type { Operation, SequenceDocument } from '../base/sequenceAssembly'
import { describeOperation } from './operationNames'

/** What the person did once, however many operations it takes: it is named, taken away and refused as one thing. */
export type Change = { id: string; name?: string; steps: Operation[] }

/** Operations that one version takes, as the API counts them. */
export const most = 50

export const stepsOf = (changes: Change[]) => changes.flatMap(change => change.steps)
export const fits = (changes: Change[], steps: Operation[]) => stepsOf(changes).length + steps.length <= most
export const sameChanges = (some: Change[], others: Change[]) => some.length === others.length && some.every((change, index) => change === others[index])

export const describeChange = ({ name, steps }: Change, documents: SequenceDocument[]) => name ?? describeOperation(steps[0], documents)
