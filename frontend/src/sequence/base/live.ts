import { createContext } from 'react'
import type { Operation, SequenceDocument } from './sequenceAssembly'

/**
 * What a control does to the video while the hand is on it (docs/index.html#palco-editado). The stage shows it at once, from the document that the
 * server answers, and one version is saved when the hand lets go.
 */
export type Live = {
  /** Shows what a change would do. Null shows the version again. */
  look: (step: Operation | null) => void
  /** Saves it, as one more gesture. The answer has the version with it, or why it was not done. */
  keep: (step: Operation) => Promise<{ document: SequenceDocument } | { problem: string }>
}
export const LiveContext = createContext<Live | null>(null)
