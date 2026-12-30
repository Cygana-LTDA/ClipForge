/**
 * What is on the screen of the sequence at one frame, from the bottom to the top. It only reads the version: no picture and no page, so it is
 * tested by itself. The order and the opacities are the ones of `SequenceRenderPlan.Compile`.
 */
import { cutFinish } from '../../color/sequenceColor.ts'
import type { Clip } from '../../shared/projectMedia'
import { brollTrackId, graphicsTrackId } from '../base/sequenceAssembly.ts'
import type { AssemblyEntry, BrollPlacement, Fade, GraphicsItem, Segment, SequenceDocument, TrackItem, VideoFinish } from '../base/sequenceAssembly'
import { faded, passage, valueOf } from './stageMotion.ts'
import type { Size } from './stageMotion'

/** What the stage reads of a saved cut (docs/index.html#contratos, `clipforge.edit-revision`). */
export type CutEdit = {
  layout: { scale: number; positionX: number; positionY: number; cropX: number; cropY: number; cropWidth: number; cropHeight: number }
  audio: { volume: number; fadeInSeconds: number; fadeOutSeconds: number }
  captions: { style?: string; styleOptions?: Clip['captionStyleOptions'] | null }
  appearance?: { background: string } | null
}
/** The saved cuts of the segments that have one, by the id of the revision. */
export type CutEdits = ReadonlyMap<string, CutEdit>

/** A moment of the recording. `still`: it is the last picture of a segment that is over, under the transition of the next one. */
export type Recorded = {
  kind: 'recorded'; segmentId: string; itemId: string; seconds: number; still: boolean
  /** The frame inside the segment, and on the clock of its keys. */
  frame: number; clock: number
  finish: VideoFinish; opacity: number; shift: number
}
export type Plate = { kind: 'plate'; color: string }
export type Covering = { kind: 'broll'; item: BrollPlacement; frame: number }
export type Animated = { kind: 'graphics'; item: GraphicsItem; frame: number; opacity: number }
export type StageLayer = Recorded | Plate | Covering | Animated

const entryOf = (document: SequenceDocument, id: string) => document.assembly?.segments.find(entry => entry.input.id === id)
const segmentOf = (document: SequenceDocument, id: string) => document.segments.find(segment => segment.id === id)
export const editOf = (segment: Segment, edits: CutEdits) => segment.editRevisionId ? edits.get(segment.editRevisionId) : undefined

/** The moment of the recording that an item shows at a frame of the sequence, in seconds of its file. */
export function secondsAt(document: SequenceDocument, { source, start }: TrackItem, frame: number): number {
  const base = document.source.streams.find(stream => stream.index === source!.streamIndex)!.timeBase
  return source!.startPts * base.numerator / base.denominator + (frame - start) / 30
}

/**
 * The size by which the recording is laid on the screen. The render works with the pixels of the file, and the browser already shows them with the shape
 * that the file says each one has. Only a lying video measures that shape, and its version keeps the size that came out of it.
 */
export function shapeOfRecording({ original }: SequenceDocument, stored: Size, shown: Size): Size {
  return original?.pixelAspect ? { width: original.width, height: original.height } : storedSize(stored, shown)
}
/** The pixels of the recording, turned to the side on which it is shown. */
export function storedSize(stored: Size, shown: Size): Size {
  if (!stored.width || !stored.height) return shown
  // A phone writes a standing video as a lying one, with a note to turn it.
  const turned = shown.width > shown.height !== stored.width > stored.height && shown.width !== shown.height && stored.width !== stored.height
  return turned ? { width: stored.height, height: stored.width } : { width: stored.width, height: stored.height }
}

/**
 * Whether a picture of the recording goes through the shader of the colour: when there is a colour, and always for a live HDR recording, which the browser shows
 * as HDR while the render takes the numbers of its file as they are until someone converts it. Any other one goes straight to the canvas.
 */
export const throughShader = (steps: number, hdr: boolean, live: boolean) => steps > 0 || (hdr && live)

/** The fades of an older version, from before the assembly, are the ones of the cut, and in seconds. */
const edges = (fade: Fade | null | undefined, edit: CutEdit | undefined, historical: boolean): Fade => fade ??
  (historical && edit ? { inFrames: Math.round(edit.audio.fadeInSeconds * 30), outFrames: Math.round(edit.audio.fadeOutSeconds * 30) } : { inFrames: 0, outFrames: 0 })
/** A version from before the assembly. */
const historical = (document: SequenceDocument) => !document.assembly

export function soundFade(document: SequenceDocument, entry: AssemblyEntry | undefined, edit: CutEdit | undefined): Fade {
  return edges(entry?.audio?.fade, edit, historical(document))
}

/** How a segment sits on the screen when nobody gave it a finishing: as the cut that it came from, or as the screen of the sequence asks. */
function untouched(document: SequenceDocument, edit: CutEdit | undefined, screen: Size): VideoFinish {
  const lying = screen.width > screen.height
  const { layout } = edit ?? {}
  const plain = !layout || (layout.scale === 1 && !layout.positionX && !layout.positionY && !layout.cropX && !layout.cropY && layout.cropWidth === 1 && layout.cropHeight === 1)
  if (lying && plain) return { fit: document.original?.fit ?? 'fill', background: document.original?.background ?? 'black' }
  if (!edit) return { fit: 'fit', background: 'blur' }
  return cutFinish({ layout: edit.layout, ...(edit.appearance && { appearance: edit.appearance }) }, screen, document.original)
}

function recorded(document: SequenceDocument, item: TrackItem, at: number, edits: CutEdits, screen: Size, isStill = false): Recorded | null {
  const segment = segmentOf(document, item.segmentId)
  if (!segment || !item.source) return null
  const [entry, edit, frame] = [entryOf(document, segment.id), editOf(segment, edits), at - segment.startFrame]
  const clock = (entry?.videoFinish?.offset ?? 0) + frame
  const finish = entry?.videoFinish?.settings ?? untouched(document, edit, screen)
  return { kind: 'recorded', segmentId: segment.id, itemId: item.id, seconds: secondsAt(document, item, at), still: isStill, frame, clock, finish, shift: 0,
    opacity: faded(edges(entry?.video?.fade, edit, historical(document)), frame, segment.endFrame - segment.startFrame) * valueOf(finish, 'opacity', clock) }
}

/** The layers of the picture at a frame, without the text, which is always over them (stageText.ts). */
export function layersAt(document: SequenceDocument, at: number, edits: CutEdits, screen: Size): StageLayer[] {
  return document.tracks.flatMap((track): StageLayer[] => {
    const here = track.items.filter(item => item.start <= at && item.end > at)
    if (track.id === graphicsTrackId) return here.flatMap(({ segmentId }) => {
      const item = document.graphics?.items.find(candidate => candidate.id === segmentId)
      return item ? { kind: 'graphics', item, frame: at - item.startFrame, opacity: item.opacity ?? 1 } : []
    })
    if (track.id === brollTrackId) return here.flatMap(({ segmentId }) => {
      const item = document.broll?.items.find(candidate => candidate.id === segmentId)
      return item ? { kind: 'broll', item, frame: at - item.startFrame } : []
    })
    if (track.kind !== 'video') return []
    return here.flatMap((item): StageLayer[] => {
      const own = recorded(document, item, at, edits, screen)
      if (!own) return []
      const { transition } = own.finish
      if (!transition || own.frame >= transition.frames) return [own]
      const done = passage(transition, own.frame)
      const dips = transition.kind.startsWith('dip-')
      const start = at - own.frame
      const before = track.items.find(other => other.source && other.end === start)
      const held = before && recorded(document, before, before.end - 1, edits, screen, true)
      return [
        ...dips ? [{ kind: 'plate' as const, color: transition.kind === 'dip-white' ? '#fff' : '#000' }] : [],
        ...held ? [{ ...held, opacity: held.opacity * (dips ? Math.max(0, 1 - 2 * done) : 1) }] : [],
        { ...own, opacity: own.opacity * (dips ? Math.max(0, 2 * done - 1) : transition.kind === 'dissolve' ? done : 1),
          shift: transition.kind === 'slide-left' ? screen.width * (1 - done) : transition.kind === 'slide-right' ? -screen.width * (1 - done) : 0 },
      ]
    })
  })
}

/** Whether nothing under this layer is seen, so that the stage does not draw it. */
export const coversAll = (layer: StageLayer) => layer.kind === 'plate' || layer.kind === 'broll' ||
  (layer.kind === 'recorded' && layer.opacity >= 1 && !layer.shift && layer.finish.background !== 'transparent')
