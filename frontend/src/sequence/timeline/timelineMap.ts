import type { Segment, SequenceDocument } from '../base/sequenceAssembly'
import { framesOf } from '../base/sequenceTime.ts'

/** Between the moment of the recording that the stage shows and its place in the version. A stretch used twice answers for `preferred`. */
export function frameOfSource(segments: Segment[], seconds: number, preferred?: string): number | null {
  const holds = (segment: Segment) => seconds >= segment.sourceStartSeconds - .0005 && seconds < segment.sourceEndSeconds
  const segment = segments.find(item => item.id === preferred && holds(item)) ?? segments.find(holds)
  return segment ? Math.min(segment.endFrame - 1, segment.startFrame + framesOf(Math.max(0, seconds - segment.sourceStartSeconds))) : null
}

/** The recording at a frame of the version. A place without any segment goes to the next one, and past the end to the last picture. */
export function sourceOfFrame(segments: Segment[], frame: number): { segmentId: string; seconds: number } | null {
  const inOrder = [...segments].sort((a, b) => a.startFrame - b.startFrame)
  const segment = inOrder.find(item => frame < item.endFrame) ?? inOrder.at(-1)
  if (!segment) return null
  const inside = Math.min(Math.max(0, frame - segment.startFrame), segment.endFrame - segment.startFrame - 1)
  return { segmentId: segment.id, seconds: segment.sourceStartSeconds + inside / 30 + .0005 }
}

const steps = [.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600]
/** Where the ruler writes the time, in seconds: about ten marks for each screen of the timeline. */
export function rulerMarks(duration: number, scale: number) {
  if (!(duration > 0)) return []
  const step = steps.find(candidate => duration / candidate <= 10 * scale) ?? steps.at(-1)!
  return Array.from({ length: Math.floor(duration / step) + 1 }, (_, index) => index * step)
}

const order = ['titles', 'captions', 'graphics', 'broll', 'video', 'audio', 'music']
/** What is seen above what is heard, as in the picture: the text on top, the music at the bottom. The layers of one kind keep their order. */
export const lanesInOrder = (tracks: SequenceDocument['tracks'], brollId: string) => {
  const place = (track: SequenceDocument['tracks'][number]) => order.indexOf(track.id === brollId ? 'broll' : track.kind)
  return [...tracks].sort((a, b) => place(a) - place(b))
}
