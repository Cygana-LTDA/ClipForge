/** The captions and the titles of a version at one frame, with the styles and the places of `SequenceRenderPlan.Text` in C#. */
import type { AssemblyEntry, Cue, FinishCapabilities, FinishType, Segment, SequenceDocument, TimedTitle, TrackItem } from '../base/sequenceAssembly'
import { titlesTrackId } from '../base/sequenceAssembly.ts'
import { sampleKeys } from '../base/sequenceEasing.ts'
import type { FrameFormat } from '../../shared/frameFormats'
import { placedText } from './stageLetters.ts'
import type { Letters, Measure, TextEvent } from './stageLetters'
import { litCaption, litWords } from './stageWords.ts'
import type { LitStyle } from './stageWords'
import { editOf } from './stagePlan.ts'
import type { CutEdit, CutEdits } from './stagePlan'
import { faded } from './stageMotion.ts'

const families: Record<string, string> = { sans: 'Arial', serif: 'Times New Roman', mono: 'Courier New' }
const known = Object.values(families)
/** The letters that the render uses for this style: `SequenceFonts.Resolve`. Arial is the only one with a weight above bold. */
export function lettersOf(style: Pick<FinishType, 'font' | 'bold' | 'weight' | 'size' | 'tracking'>): Letters {
  const family = families[style.font] ?? known.find(name => name.toLowerCase() === style.font.toLowerCase()) ?? 'Arial'
  const heavy = style.weight === 'heavy'
  return { family: heavy && family === 'Arial' ? 'Arial Black' : family, bold: heavy ? family !== 'Arial' : style.bold, size: style.size, tracking: style.tracking }
}

/** The look of a caption that has no style in the sequence: the one of its cut (CaptionStyles.cs), at the size of the screen. */
type CutLetters = { family: string; size: number; color: string; outline: number; plate: boolean; y: number; upper: boolean }
export function cutLetters(captions: CutEdit['captions'] | undefined): CutLetters {
  const look = (size: number, outline: number, y: number, more: Partial<CutLetters> = {}): CutLetters => ({ family: 'Arial', size, color: '#FFFFFF', outline, plate: false, y, upper: false, ...more })
  const { fontName, fontSize, textColor, position } = captions?.styleOptions ?? {}
  switch (captions?.style?.toLowerCase()) {
    case 'minimal': return look(50, 2, 1540)
    case 'tiktok': return look(64, 4, 1460, { plate: true })
    case 'gaming': return look(72, 6, 1510)
    case 'mrbeast': return look(80, 7, 1430, { upper: true })
    case 'clean': return look(46, 3, 1610, { color: '#F5F5F5' })
    case 'custom': return look(Math.min(100, Math.max(32, fontSize ?? 68)), 5, position === 'top' ? 430 : position === 'center' ? 1050 : 1510, { ...(fontName && { family: fontName }), ...(textColor && { color: textColor }) })
    default: return look(68, 5, 1500)
  }
}

const mark = ':caption:'
export const cueOf = (entry: AssemblyEntry | undefined, item: TrackItem): Cue | undefined => {
  const id = item.id.slice(item.id.indexOf(mark) + mark.length)
  return entry?.input.captions.find(cue => cue.id === id)
}

/** A text of one style around a point, with the plate behind each line when the style asks for one. */
function written(text: string, style: FinishType, place: { x: number; y: number }, hang: 'bottom' | 'middle', widest: number, measure: Measure, more: { opacity?: number; lineColors?: string[] } = {}): TextEvent {
  const letters = lettersOf(style)
  const runs = placedText(text, letters, { ...place, align: style.align, hang, widest, color: style.color, ...(more.lineColors && { lineColors: more.lineColors }) }, measure)
  return { letters, runs, outline: style.outline, shadow: style.shadow, opacity: more.opacity ?? 1, outlineShown: 1, shadowShown: 1, ...(style.box && { plates: platesOf(runs, style.outline) }) }
}
const platesOf = (runs: TextEvent['runs'], outline: number) => runs.map(({ left, bottom, width, size }) => ({ left: left - outline, top: bottom - size - outline, width: width + 2 * outline, height: size + 2 * outline }))

export type TextScreen = { format: FrameFormat; presets: FinishCapabilities['textPresets'] }

function caption(document: SequenceDocument, item: TrackItem, segment: Segment, at: number, edits: CutEdits, { format, presets }: TextScreen, measure: Measure): TextEvent[] {
  const entry = document.assembly?.segments.find(candidate => candidate.input.id === segment.id)
  const { captionStyle: custom, highlight } = entry?.textFinish?.settings ?? {}
  const cue = cueOf(entry, item)
  const widest = format.width - 2 * (format.captionArea?.left ?? 70)
  const cut = cutLetters(editOf(segment, edits)?.captions)
  const resting = format.captionArea && presets['clean-caption']
  if (resting) { cut.size = resting.size; cut.y = Math.trunc(resting.y) }
  const letters: Letters = custom ? lettersOf(custom) : { family: cut.family, bold: true, size: cut.size, tracking: 0 }
  const place = cue?.position ?? (custom ? { x: custom.x, y: custom.y } : null)
  const text = !custom && cut.upper ? (item.text ?? '').toUpperCase() : item.text ?? ''
  const style: LitStyle = custom
    ? { color: custom.color, outline: custom.outline, shadow: custom.shadow, align: custom.align, x: custom.x, y: custom.y, plate: custom.box, outlineShown: 207 / 255, shadowShown: 135 / 255, custom: true }
    : { color: cut.color, outline: cut.outline, shadow: 1, align: 'center', x: format.width / 2, y: cut.y, plate: cut.plate, outlineShown: 111 / 255, shadowShown: 135 / 255, custom: false }
  if (highlight && cue?.words) {
    const words = litWords(cue, item.start - segment.startFrame, item.end - segment.startFrame)
    return litCaption(text, words, highlight, at - segment.startFrame, letters, { ...style, ...place }, widest, measure)
  }
  const runs = placedText(text, letters, { x: style.x, y: style.y, ...place, align: style.align, hang: 'bottom', widest, color: style.color }, measure)
  // A place of its own is written with an opacity, which takes the place of the one of the outline and of the shadow.
  return [{ letters, runs, outline: style.outline, shadow: style.shadow, opacity: 1, ...(place ? { outlineShown: 1, shadowShown: 1 } : { outlineShown: style.outlineShown, shadowShown: style.shadowShown }),
    ...(style.plate && { plates: platesOf(runs, style.outline) }) }]
}

export function timedPlace({ keys, startFrame, endFrame, style, fadeInFrames = 0, fadeOutFrames = 0 }: Omit<TimedTitle, 'id' | 'text'>, at: number) {
  const now = (name: string, otherwise: number) => keys?.[name]?.length ? sampleKeys(keys[name], at - startFrame) : otherwise
  return { x: now('x', style.x), y: now('y', style.y),
    opacity: Math.min(1, Math.max(0, now('opacity', 1))) * faded({ inFrames: fadeInFrames, outFrames: fadeOutFrames }, at - startFrame, endFrame - startFrame) }
}

/** What is written on the screen at a frame, from the bottom to the top: the captions with a lit word, the others, and the titles. */
export function textAt(document: SequenceDocument, at: number, edits: CutEdits, screen: TextScreen, measure: Measure): TextEvent[] {
  const [lit, plain, titles]: TextEvent[][] = [[], [], []]
  const widest = screen.format.width - 2 * (screen.format.textArea?.left ?? 70)
  for (const track of document.tracks) for (const item of track.items) {
    if (item.start > at || item.end <= at || !item.text) continue
    if (track.id === titlesTrackId) {
      const title = document.assembly?.titles?.find(candidate => candidate.id === item.segmentId)
      if (!title) continue
      const { opacity, ...place } = timedPlace(title, at)
      if (opacity > 0) titles.push(written(title.text, title.style, place, 'middle', widest, measure, { opacity, ...(title.lineColors && { lineColors: title.lineColors }) }))
      continue
    }
    const segment = document.segments.find(candidate => candidate.id === item.segmentId)
    if (!segment) continue
    if (track.kind === 'captions') {
      const events = caption(document, item, segment, at, edits, screen, measure)
      ;(document.assembly?.segments.find(entry => entry.input.id === segment.id)?.textFinish?.settings.highlight && cueOf(document.assembly?.segments.find(entry => entry.input.id === segment.id), item)?.words ? lit : plain).push(...events)
    } else if (track.kind === 'titles') {
      const finish = document.assembly?.segments.find(entry => entry.input.id === segment.id)?.textFinish
      const style = finish?.settings.titleStyle ?? screen.presets['safe-title']
      if (!style) continue
      const now = (name: string, otherwise: number) => finish?.settings.keys?.[name]?.length ? sampleKeys(finish.settings.keys[name], finish.offset + at - item.start) : otherwise
      titles.push(written(item.text, style, { x: now('x', style.x), y: now('y', style.y) }, 'middle', widest, measure, { opacity: now('opacity', 1) }))
    }
  }
  return [...lit, ...plain, ...titles]
}

