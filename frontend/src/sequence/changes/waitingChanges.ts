import type { Operation, SequenceDocument } from '../base/sequenceAssembly'

/** Why the server did not do it. `refusal`: it read the request and said no, as opposed to being offline, busy or broken. `overtaken`: another version is the current one. */
export type Problem = { message: string; refusal: boolean; overtaken?: boolean; cause?: unknown }
/** Told how a change comes out before it is written, or why it cannot be. Answers whether the person can read the problem where the change was made. */
export type Trial = (problem: Problem | null, document: SequenceDocument) => boolean

/**
 * What the person did once, however many operations it takes: it is named, taken away and refused as one thing. `gesture`: it came from the
 * timeline, and would be saved at once if nothing were waiting before it. `document`: the version with it, when the server already said how it is.
 * `trial`: a control was let go before anybody knew whether the server takes it, so it is asked first, in its turn.
 */
export type Change = { id: string; name?: string; steps: Operation[]; gesture?: boolean; document?: SequenceDocument; trial?: Trial }

/** Operations that one version takes, as the API counts them. */
export const most = 50

export const stepsOf = (changes: Change[]) => changes.flatMap(change => change.steps)
export const fits = (changes: Change[], steps: Operation[]) => stepsOf(changes).length + steps.length <= most
export const sameChanges = (some: Change[], others: Change[]) => some.length === others.length && some.every((change, index) => change === others[index])
