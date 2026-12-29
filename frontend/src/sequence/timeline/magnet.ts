import type { SequenceDocument } from '../base/sequenceAssembly'

/** The places where an edge holds: the line of the timeline, the cuts, the ends of the video and where each word begins and ends. */
export type SpokenWord = { startSeconds: number; endSeconds: number }

/**
 * Every place of the version, in frames. A word that begins inside a frame holds at the whole frame, before it, and one that ends inside a
 * frame, after it: what is kept never cuts a word. `except`: what is being dragged, whose own edges go with it.
 */
export function marksOf(document: SequenceDocument, line: number | null, words: SpokenWord[], except: string[] = []) {
  const marks = new Set([0, document.durationFrames, ...(line === null ? [] : [line])])
  const { titles } = document.assembly ?? {}
  for (const item of [...document.segments, ...titles ?? [], ...document.broll?.items ?? [], ...document.graphics?.items ?? []])
    if (!except.includes(item.id)) marks.add(item.startFrame).add(item.endFrame)
  for (const { id, startFrame, endFrame, sourceStartSeconds, sourceEndSeconds } of document.segments) if (!except.includes(id)) for (const word of words) {
    // The words are in time, and the ones past the piece are most of a long recording.
    if (word.startSeconds >= sourceEndSeconds) break
    if (word.endSeconds <= sourceStartSeconds) continue
    const [from, to] = [Math.floor((word.startSeconds - sourceStartSeconds) * 30 + 1e-6), Math.ceil((word.endSeconds - sourceStartSeconds) * 30 - 1e-6)]
    if (from > 0) marks.add(startFrame + from)
    if (startFrame + to < endFrame) marks.add(startFrame + to)
  }
  return [...marks].sort((a, b) => a - b)
}

/** The nearest mark of one of the edges, not farther than `reach` frames. `by`: how much to add to every edge. */
export function hold(edges: number[], marks: number[], reach: number) {
  let best: { by: number; mark: number } | null = null
  for (const edge of edges) for (const mark of marks) {
    const by = mark - edge
    if (Math.abs(by) <= reach && (!best || Math.abs(by) < Math.abs(best.by))) best = { by, mark }
  }
  return best
}
