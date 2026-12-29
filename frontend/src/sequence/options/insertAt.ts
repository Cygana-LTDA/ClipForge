import type { Operation, SequenceDocument } from '../base/sequenceAssembly'

/** The server only pushes what comes after an edge. In the middle of a piece the insertion divides it first, as an editor does. */
export function insertAt(insert: Extract<Operation, { op: 'insert' }>, segments: SequenceDocument['segments']): Operation[] {
  const crossed = insert.placement === 'ripple' ? segments.filter(({ startFrame, endFrame }) => startFrame < insert.atFrame && insert.atFrame < endFrame) : []
  return [...crossed.map(({ id }): Operation => ({ op: 'split', segmentId: id, newSegmentId: crypto.randomUUID(), atFrame: insert.atFrame })), insert]
}
