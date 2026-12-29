import type { Segment, SequenceDocument } from '../base/sequenceAssembly'
import { framesOf } from '../base/sequenceTime.ts'
import type { Place, SourceClock } from '../desk/sequenceDesk'

/**
 * Between the moment of the recording that the stage shows and its place in the version. The recording alone does not say the place of a stretch
 * used twice: it is in the piece where the person last went, or, when that one no longer has it (it was divided, or the video ran on), in the
 * place nearest to where the video would be by now. Before anybody goes anywhere, `preferred` answers.
 */
export function frameOfSource(segments: Segment[], seconds: number, last: Place | null, preferred?: string): number | null {
  const places = segments.filter(item => seconds >= item.sourceStartSeconds - .0005 && seconds < item.sourceEndSeconds)
    .map(({ id, startFrame, endFrame, sourceStartSeconds }) => ({ id, frame: Math.min(endFrame - 1, startFrame + framesOf(Math.max(0, seconds - sourceStartSeconds))) }))
  const known = places.find(item => item.id === (last ? last.segmentId : preferred))
  if (known || !last) return (known ?? places[0])?.frame ?? null
  const far = (frame: number) => Math.abs(frame - last.frame - framesOf(seconds - last.seconds))
  return places.length ? places.reduce((near, item) => far(item.frame) < far(near.frame) ? item : near).frame : null
}

/** The recording at a frame of the version. A place without any segment goes to the next one, and past the end to the last picture. */
export function sourceOfFrame(segments: Segment[], frame: number): Place | null {
  const inOrder = [...segments].sort((a, b) => a.startFrame - b.startFrame)
  const segment = inOrder.find(item => frame < item.endFrame) ?? inOrder.at(-1)
  if (!segment) return null
  const inside = Math.min(Math.max(0, frame - segment.startFrame), segment.endFrame - segment.startFrame - 1)
  return { segmentId: segment.id, frame: segment.startFrame + inside, seconds: segment.sourceStartSeconds + inside / 30 + .0005 }
}

/** Where the video of the stage is in the version. The edited one knows it, and the original is placed by its moment. */
export const lineOf = (source: SourceClock, segments: Segment[], preferred?: string): number | null =>
  source.frame() ?? frameOfSource(segments, source.read(), source.place(), preferred)

/** Takes the video of the stage to a frame of a version: `of`, when it is not the one on the screen yet. */
export function goToFrame(source: SourceClock, { segments }: Pick<SequenceDocument, 'segments'>, frame: number, of?: SequenceDocument) {
  if (source.show(frame, of)) return
  const place = sourceOfFrame(segments, frame)
  if (place) source.goTo(place)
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

/** Where an item is in its lane, from the first frame to the one after the last. */
export const timelinePlace = (start: number, end: number, total: number) => ({ left: `${100 * start / total}%`, width: `${100 * (end - start) / total}%` })
