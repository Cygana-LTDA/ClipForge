import { keysOf } from './color/sequenceColor.ts'
import type { FinishKeys, FinishType, Operation, SequenceDocument, TextFinish, TimedTitle, VideoFinish } from './sequenceAssembly'
import type { Grade } from './color/sequenceColor'
import type { SourceFraming } from './sequenceFraming'
import type { WordHighlight } from './sequenceWordBox'
import type { AudioFinish, VoiceFinish } from './sequenceVoice'

export type FinishOperation = Extract<Operation, { op: 'finish-video' | 'finish-audio' | 'finish-text' | 'mix-track' }>
export const isFinishing = (op: Operation['op']): op is FinishOperation['op'] =>
  op === 'finish-video' || op === 'finish-audio' || op === 'finish-text' || op === 'mix-track'

type SegmentFinishes = { 'finish-video': VideoFinish; 'finish-audio': AudioFinish; 'finish-text': TextFinish }
/** What the next operation starts from: `offset` is where the segment begins on the clock of the keys. */
export type CurrentFinish<T> = { settings: T; offset: number }

/**
 * Each finish replaces the whole group. Until the batch is simulated the document does not show what is already in it, so a second
 * operation filled from the document alone would erase the first: the last one of the batch is the starting point.
 */
export function currentFinish<K extends keyof SegmentFinishes>(op: K, document: SequenceDocument, segmentId: string | undefined,
  batch: Operation[]): CurrentFinish<SegmentFinishes[K]> | undefined {
  type Current = CurrentFinish<SegmentFinishes[K]> | undefined
  const entry = document.assembly?.segments.find(candidate => candidate.input.id === segmentId)
  const saved = { 'finish-video': entry?.videoFinish, 'finish-audio': entry?.audioFinish, 'finish-text': entry?.textFinish }[op] as Current
  return batch.reduce<Current>((current, operation) => {
    if (operation.op !== op || !('segmentId' in operation) || operation.segmentId !== segmentId) return current
    const { settings, preserveClock } = operation as { settings: SegmentFinishes[K] | null; preserveClock?: boolean }
    return settings ? { settings, offset: preserveClock ? current?.offset ?? 0 : 0 } : undefined
  }, saved)
}

/**
 * Where the animation of the picture of a segment ends, on its own clock, and whether its colour moves there: a preset of framing changes the rest, and
 * the colour, with its windows, has to stay on the clock where its keys are.
 */
export function videoClock(image: CurrentFinish<VideoFinish> | undefined, length: number): { extent: number; colourMoves: boolean } {
  const { keys, framing, grade } = image?.settings ?? {}
  const colour = grade ? keysOf(grade) : []
  const frames = [...Object.values(keys ?? {}), framing?.points ?? [], ...colour].flatMap(points => points.map(({ frame }) => frame + 1))
  return { extent: frames.reduce((last, frame) => Math.max(last, frame), length + (image?.offset ?? 0)), colourMoves: colour.length > 0 }
}

const string = (data: FormData, key: string) => String(data.get(key) ?? '')
const number = (data: FormData, key: string) => Number(string(data, key))
const checked = (data: FormData, key: string) => data.has(key)
const readVoice = (data: FormData) => checked(data, 'voice') ? JSON.parse(string(data, 'voice')) as VoiceFinish : undefined

export function readFinishing(op: FinishOperation['op'], segmentId: string, data: FormData): FinishOperation {
  const clear = checked(data, 'clearFinish')
  const keys = JSON.parse(string(data, 'finishKeys') || '{}') as FinishKeys
  switch (op) {
    case 'finish-video': {
      const kind = string(data, 'transition')
      return { op, segmentId, ...(checked(data, 'preserveClock') && { preserveClock: true }), settings: clear ? null : {
        // Empty is the choice of the sequence, which the API fills in when the field is left out.
        ...(string(data, 'fit') && { fit: string(data, 'fit') }), ...(string(data, 'background') && { background: string(data, 'background') }),
        blur: number(data, 'blur'), keys,
        ...(checked(data, 'framing') ? { framing: JSON.parse(string(data, 'framing')) as SourceFraming } :
          { crop: { left: number(data, 'left'), top: number(data, 'top'), right: number(data, 'right'), bottom: number(data, 'bottom') } }),
        // The colour has its own panel; this operation replaces the whole group and gives it back as it was.
        ...(checked(data, 'grade') && { grade: JSON.parse(string(data, 'grade')) as Grade }),
        ...(checked(data, 'live') && { live: JSON.parse(string(data, 'live')) as VideoFinish['live'] }),
        ...(kind && { transition: { kind, frames: number(data, 'transitionFrames'), curve: string(data, 'transitionCurve') } }),
      } }
    }
    case 'finish-audio': {
      // An empty voice is a decision of the segment («not even the one of the track»), so it is sent.
      const voice = readVoice(data)
      return { op, segmentId, ...(!clear && checked(data, 'preserveClock') && { preserveClock: true }),
        settings: clear ? null : { keys, ...(voice && { voice }) } }
    }
    case 'mix-track': {
      const voice = readVoice(data)
      return { op, trackId: string(data, 'mixTrack'), settings: clear ? null : {
        gain: number(data, 'trackGain'), pan: number(data, 'trackPan'), muted: checked(data, 'trackMuted'),
        ...(voice && Object.keys(voice).length > 0 && { voice }),
      } }
    }
    case 'finish-text': {
      const title = string(data, 'title').trim()
      return { op, segmentId, settings: clear ? null : {
        ...(title && { title, titleStyle: readType(data, 'title'), keys }),
        ...(checked(data, 'customCaptions') && { captionStyle: readType(data, 'caption') }),
        ...(checked(data, 'highlight') && { highlight: readHighlight(data) }),
      } }
    }
  }
}

export function readHighlight(data: FormData): WordHighlight {
  return {
    color: string(data, 'highlightColor'), scale: number(data, 'highlightScale') / 100,
    ...(checked(data, 'wordBox') && { box: {
      color: string(data, 'boxColor'), radius: number(data, 'boxRadius'), paddingX: number(data, 'boxPaddingX'),
      paddingY: number(data, 'boxPaddingY'), moveFrames: number(data, 'boxMoveFrames'), overshoot: number(data, 'boxOvershoot') / 100,
      ...(checked(data, 'boxHollow') && { border: number(data, 'boxBorder') }),
      ...(checked(data, 'boxEnter') && { enterScale: number(data, 'boxEnterScale') / 100 }),
    } }),
  }
}

export const titleLines = (text: string) => text.replace(/\r\n?/g, '\n').split('\n')

export function readTitle(data: FormData): { op: 'put-title' } & TimedTitle {
  // A form field turns line breaks into CRLF; the outer blanks would shift the colours of the lines.
  const text = titleLines(string(data, 'titleText').trim()).join('\n')
  const fadeInFrames = number(data, 'titleFadeIn')
  const fadeOutFrames = number(data, 'titleFadeOut')
  const keys = JSON.parse(string(data, 'finishKeys') || '{}') as FinishKeys
  return {
    op: 'put-title', id: string(data, 'titleId') || crypto.randomUUID(), text,
    startFrame: number(data, 'titleStart'), endFrame: number(data, 'titleEnd'), style: readType(data, 'title'),
    ...(checked(data, 'titleLineColors') && { lineColors: data.getAll('titleLineColor').map(String) }),
    ...(fadeInFrames > 0 && { fadeInFrames }), ...(fadeOutFrames > 0 && { fadeOutFrames }),
    ...(Object.keys(keys).length > 0 && { keys }),
  }
}

function readType(data: FormData, prefix: string): FinishType {
  return {
    font: string(data, prefix + 'Font'), size: number(data, prefix + 'Size'), bold: checked(data, prefix + 'Bold'),
    color: string(data, prefix + 'Color'), align: string(data, prefix + 'Align'), outline: number(data, prefix + 'Outline'),
    shadow: number(data, prefix + 'Shadow'), box: checked(data, prefix + 'Box'), tracking: number(data, prefix + 'Tracking'),
    x: number(data, prefix + 'X'), y: number(data, prefix + 'Y'), ...(checked(data, prefix + 'Heavy') && { weight: 'heavy' as const }),
  }
}
