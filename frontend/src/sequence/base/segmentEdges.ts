import type { AssemblyEntry, Fade, SegmentRest } from './sequenceAssembly'

/** The part of the recording that a segment shows, in seconds. */
export type Range = { start: number; end: number }

const near = 1e-9
const close = (one: number, other: number) => Math.abs(one - other) < near
const frames = (seconds: number) => Math.ceil(seconds * 30 - 1e-6)
const wideOf = (rest: SegmentRest | undefined, now: Range): Range => rest ? { start: rest.startSeconds, end: rest.endSeconds } : now

/** Where the edges land when so many frames come in: a place where the segment already was may fall between two frames. */
export function reach(entry: AssemblyEntry | undefined, now: Range, startFrames: number, endFrames: number, recording: number): Range | null {
  const wide = wideOf(entry?.rest, now)
  const length = frames(now.end - now.start)
  const start = startFrames === 0 ? now.start : frames(now.start - wide.start) === startFrames ? wide.start : now.start - startFrames / 30
  let end = endFrames === 0 ? now.end : frames(wide.end - now.start) === length + endFrames ? wide.end : now.start + (length + endFrames) / 30
  // The last frame of a recording may be a piece of one.
  if (end > recording && frames(recording - now.start) >= length + endFrames) end = recording
  return start < -near || end > recording + near ? null : { start, end }
}

/**
 * The fades of a segment whose edges go to another part of the recording, and what it remembers of the widest one: `Resize`, in
 * ClipForge.Core/Editing/SequenceEdges.cs. The captions, only the server has: its answer brings them.
 */
export function withEdges(entry: AssemblyEntry, now: Range, to: Range): AssemblyEntry {
  if (same(now, to)) return entry
  const next = moved(entry, now, to)
  // A fade that the way back would not give again has to be remembered at the range where it was.
  if (JSON.stringify(state(moved(next, to, now))) === JSON.stringify(state(entry))) return next
  const { steps: _, ...rest } = entry.rest ?? {}
  const step = { startSeconds: now.start, endSeconds: now.end, video: entry.video?.fade ?? undefined, audio: entry.audio?.fade ?? undefined,
    rest: 'startSeconds' in rest && !same(wideOf(entry.rest, now), now) ? rest as SegmentRest : undefined }
  return { ...next, rest: { startSeconds: to.start, endSeconds: to.end, ...next.rest, steps: [...next.rest?.steps ?? [], step] } }
}

const same = (one: Range, other: Range) => close(one.start, other.start) && close(one.end, other.end)
const spanOf = ({ startSeconds, endSeconds }: { startSeconds: number; endSeconds: number }): Range => ({ start: startSeconds, end: endSeconds })
const kinds = ['video', 'audio'] as const
/** No fade and a fade of nothing look the same. */
const state = ({ video, audio, rest }: AssemblyEntry) => [video?.fade, audio?.fade, rest?.video, rest?.audio].map(fade => [fade?.inFrames ?? 0, fade?.outFrames ?? 0])

function moved(entry: AssemblyEntry, now: Range, to: Range): AssemblyEntry {
  const wide = wideOf(entry.rest, now)
  const steps = entry.rest?.steps?.filter(step => !same(spanOf(step), to)) ?? []
  const passed = entry.rest?.steps?.findLast(step => same(spanOf(step), to))
  const widest = passed ? wideOf(passed.rest, to) : { start: Math.min(wide.start, to.start), end: Math.max(wide.end, to.end) }
  const [video, audio] = kinds.map(kind => {
    if (passed) return { at: passed[kind] ?? null, wide: (passed.rest ?? passed)[kind] ?? null }
    const held = same(wide, now) ? entry[kind]?.fade : entry.rest?.[kind]
    // A fade that came from a step belongs to that place, and does not follow the edge away from it.
    const own = steps.reduce((fade, step) => without(fade, step[kind], close(now.start, step.startSeconds) && !close(now.start, wide.start),
      close(now.end, step.endSeconds) && !close(now.end, wide.end)), entry[kind]?.fade)
    const { at, wide: kept } = fadeAt(own, held, now, wide, to)
    // Only one of the edges is back where it had a fade of its own.
    return { at: steps.reduce((fade, step) => again(fade, step[kind], close(step.startSeconds, to.start), close(step.endSeconds, to.end), frames(to.end - to.start)), at), wide: kept }
  })
  const back = same(widest, to)
  return { ...entry, video: entry.video && { ...entry.video, fade: video.at }, audio: entry.audio && { ...entry.audio, fade: audio.at },
    rest: back && !steps.length ? undefined : { ...entry.rest, startSeconds: widest.start, endSeconds: widest.end, steps: steps.length ? steps : undefined,
      video: entry.video && !back ? video.wide ?? undefined : undefined, audio: entry.audio && !back ? audio.wide ?? undefined : undefined } }
}

function without<T extends Fade | null | undefined>(now: T, then: Fade | undefined, into: boolean, outOf: boolean): T | Fade {
  return now && then ? { inFrames: into && now.inFrames === then.inFrames ? 0 : now.inFrames, outFrames: outOf && now.outFrames === then.outFrames ? 0 : now.outFrames } : now
}

function again(now: Fade | null, then: Fade | undefined, into: boolean, outOf: boolean, length: number): Fade | null {
  if (!now || !then) return now
  const inFrames = into && !now.inFrames ? Math.min(length - now.outFrames, then.inFrames) : now.inFrames
  return { inFrames, outFrames: outOf && !now.outFrames ? Math.min(length - inFrames, then.outFrames) : now.outFrames }
}

function fadeAt(now: Fade | null | undefined, held: Fade | null | undefined, from: Range, wide: Range, to: Range): { at: Fade | null; wide: Fade | null } {
  if (!now && !held) return { at: null, wide: null }
  const [current, kept] = [now ?? { inFrames: 0, outFrames: 0 }, held ?? { inFrames: 0, outFrames: 0 }]
  const [length, most] = [frames(from.end - from.start), frames(to.end - to.start)]
  const [atStart, atEnd] = [close(from.start, wide.start), close(from.end, wide.end)]
  const shownIn = atStart ? Math.min(length, kept.inFrames) : 0
  const shownOut = atEnd ? Math.min(length - shownIn, kept.outFrames) : 0
  const into = edge(current.inFrames, shownIn, kept.inFrames, atStart, wide.start - to.start, to.start - from.start)
  const outOf = edge(current.outFrames, shownOut, kept.outFrames, atEnd, to.end - wide.end, from.end - to.end)
  const inFrames = Math.min(most, into.at)
  return { at: { inFrames, outFrames: Math.min(most - inFrames, outOf.at) }, wide: { inFrames: into.wide, outFrames: outOf.wide } }
}

/** `beyond`: how far the new edge is outside the widest range. `inwards`: how much this edge is trimmed. */
function edge(now: number, shown: number, kept: number, wasWide: boolean, beyond: number, inwards: number) {
  const untouched = now === shown
  return { at: beyond > -near && untouched ? kept : inwards < near ? now : 0, wide: untouched ? kept : wasWide || beyond > near ? now : kept }
}
