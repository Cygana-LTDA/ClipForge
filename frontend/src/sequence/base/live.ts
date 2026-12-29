import { createContext } from 'react'
import type { Operation, SequenceDocument } from './sequenceAssembly'

/**
 * What a control does to the video while the hand is on it (docs/index.html#palco-editado). The stage shows it at once, from the document that the
 * server answers, and one version is saved when the hand lets go.
 */
export type Live = {
  /** Shows what a change would do. Null shows the version again. */
  look: (step: Operation | null) => void
  /**
   * Saves it, as one more gesture. It counts as done from this moment, whatever the server takes to answer. The answer has the version with it, or why it
   * was not done; `shows`: whether that can still be read where the change was made. Without it, the strip of the changes says it.
   */
  keep: (step: Operation, shows?: () => boolean) => Promise<{ document: SequenceDocument } | { problem: string }>
  /** What the hand changed and did not let go of yet, as a text with the cursor in it: leaving asks because of it. `settle` lets it go. Null when there is nothing. */
  hold: (settle: (() => void) | null) => void
}
export const LiveContext = createContext<Live | null>(null)
