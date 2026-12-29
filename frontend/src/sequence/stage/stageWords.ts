/**
 * The caption whose spoken word is lit (docs/index.html#legenda-por-palavra, #legenda-caixa): when each word is, and where it and the others go. The same as
 * `SequenceWordCaptions.Highlights` and `SequenceWordLayer` in C#; the fixture sequence-stage.json holds both to the same places.
 */
import type { Cue } from '../base/sequenceAssembly'
import { entranceScale } from '../captions/sequenceWordBox.ts'
import type { WordHighlight } from '../captions/sequenceWordBox'
import { pieces, plainText } from './stageLetters.ts'
import type { Letters, Measure, Run, TextEvent } from './stageLetters'

/** The frames, inside the segment, in which a word is lit, and the pieces of the text that it owns. */
export type Lit = { first: number; pieces: number; from: number; to: number }
const holdFrames = 3
/** What is left between a box at the peak of its movement and the next letters. */
const clearance = 6
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
/** The document writes seconds in decimals, and 1.1 × 30 is not 33 in the numbers of the browser. */
const near = (seconds: number, round: (value: number) => number) => { const frames = seconds * 30; const whole = Math.round(frames); return Math.abs(frames - whole) < 1e-6 ? whole : round(frames) }

export function litWords(cue: Cue, from: number, to: number): Lit[] {
  const result: Lit[] = []
  let piece = 0
  for (const word of cue.words ?? []) {
    const count = word.shown ?? 1
    let start = clamp(near(word.startSeconds, Math.floor), from, to)
    const end = clamp(Math.max(near(word.endSeconds, Math.ceil), start + 1), from, to)
    const last = result[result.length - 1]
    if (last) {
      // Words of the same breath touch or overlap by a few hundredths: the next one always takes the frame.
      start = Math.max(start, last.from)
      if (count === 0) { last.to = Math.max(last.to, end); continue }
      last.to = last.to > start || start - last.to <= holdFrames ? start : last.to
    }
    if (count) result.push({ first: piece, pieces: count, from: start, to: end })
    piece += count
  }
  const last = result[result.length - 1]
  if (last && to - last.to <= holdFrames) last.to = to
  return result.filter(item => item.from < item.to)
}

export type LitStyle = { color: string; outline: number; shadow: number; align: string; x: number; y: number; plate: boolean; outlineShown: number; shadowShown: number; custom: boolean }

/** The whole caption at a frame: the block, always in the same place, and the word that is lit over it. `frame`: inside the segment. */
export function litCaption(text: string, words: Lit[], highlight: WordHighlight, frame: number, letters: Letters, style: LitStyle, widest: number, measure: Measure): TextEvent[] {
  const { size, tracking } = letters
  const { box } = highlight
  const edge = style.custom ? style.outline + style.shadow : 0
  const active = words.findIndex(word => frame >= word.from && frame < word.to)
  const width = (of: string) => measure(of, letters)
  const halfWidth = (run: string) => width(run) / 2 + (box ? Math.min(box.paddingX, Math.max(2, (widest - width(run)) / 2)) : 0)
  const scaleOf = (run: string) => Math.max(1, Math.min(highlight.scale, widest / Math.max(1, 2 * halfWidth(run))))
  const overshoot = (run: string) => box ? clamp(widest / Math.max(1, 2 * halfWidth(run)) - scaleOf(run), 0, box.overshoot) : 0
  const halfHeight = size / 2 + (box?.paddingY ?? 0)

  /** The words of a line, from `first` of the text on, with how far each one goes past its own place while it is lit. */
  const growth = (line: string[], first: number) => words.flatMap(word => {
    const [from, to] = [Math.max(0, word.first - first), Math.min(line.length, word.first + word.pieces - first)]
    if (from >= to) return []
    const run = line.slice(from, to).join(' ')
    return [{ from, to, run, by: (scaleOf(run) + overshoot(run)) * halfWidth(run) - width(run) / 2 }]
  })
  const gapsOf = (line: string[], first: number) => {
    const gaps = line.map(() => 0)
    for (const { from, to, run, by } of growth(line, first)) {
      const room = box ? Math.max(scaleOf(run) * halfWidth(run) - width(run) / 2 + edge, by + edge + clearance - width(' ')) : by
      if (from > 0) gaps[from - 1] = Math.max(gaps[from - 1], room)
      if (to < line.length) gaps[to - 1] = Math.max(gaps[to - 1], room)
    }
    return gaps
  }
  const endRoom = (line: string[], first: number) => growth(line, first).filter(word => word.from === 0 || word.to === line.length).reduce((most, { by }, index) => index ? Math.max(most, by) : by, 0)
  const sum = (numbers: number[]) => numbers.reduce((total, value) => total + value, 0)

  const written = plainText(text).split('\n').map(pieces).filter(line => line.length)
  const lines = evenLines(written, widest, (line, first) => width(line.join(' ')) + sum(gapsOf(line, first)) + 2 * endRoom(line, first))
  const lineHeight = box ? Math.max(size, size / 2 + (highlight.scale + box.overshoot) * halfHeight + edge) : size
  const starts = lines.map((_, index) => sum(lines.slice(0, index).map(line => line.length)))
  // Without a box, only one for the whole block, so that a plate behind it covers the words that grow at both ends.
  const ends = Math.max(0, ...lines.map((line, index) => endRoom(line, starts[index])))
  const block: Run[] = []
  const over: TextEvent[] = []
  const plates: NonNullable<TextEvent['plates']> = []
  const event: TextEvent = { letters, runs: block, outline: style.outline, shadow: style.shadow, opacity: 1, outlineShown: style.outlineShown, shadowShown: style.shadowShown }
  lines.forEach((line, index) => {
    const first = starts[index]
    const gaps = gapsOf(line, first)
    const whole = width(line.join(' ')) + sum(gaps)
    const room = endRoom(line, first)
    const left = box ? style.x + (style.align === 'left' ? room : style.align === 'right' ? -room - whole : -whole / 2)
      : style.x - whole * (style.align === 'left' ? 0 : style.align === 'right' ? 1 : .5)
    const bottom = style.y - (lines.length - 1 - index) * lineHeight
    const placeOf = (at: number) => left + (at ? width(line.slice(0, at).join(' ') + ' ') + sum(gaps.slice(0, at)) : 0)
    const word = words[active]
    const [from, to] = word ? [Math.max(0, word.first - first), Math.min(line.length, word.first + word.pieces - first)] : [0, 0]
    line.forEach((piece, at) => {
      if (at >= from && at < to) return
      block.push({ text: piece, left: placeOf(at), bottom, width: width(piece), size, tracking, color: style.color, scale: 1 })
    })
    if (style.plate && !box) plates.push({ left: left - ends - style.outline, top: bottom - size - style.outline, width: whole + 2 * (ends + style.outline), height: size + 2 * style.outline })
    if (from >= to) return
    const run = line.slice(from, to).join(' ')
    const scale = !box ? scaleOf(run) : frame - word.from >= box.moveFrames ? scaleOf(run)
      : entranceScale(words.length === 1 ? box.enterScale ?? 1 : 1, scaleOf(run), overshoot(run), box.moveFrames, frame - word.from)
    const lit: Run = { text: run, left: placeOf(from), bottom, width: width(run), size, tracking, color: highlight.color, scale }
    const [halfW, halfH] = [scale * halfWidth(run), scale * halfHeight]
    // Over a filled box the outline would be a dark halo around the letters, and over a plate it would be a second box.
    const bare = box ? box.border === undefined : style.plate
    over.push({ ...event, runs: [lit], ...(bare && { outline: 0, shadow: 0 }),
      ...(box && { box: { left: lit.left + lit.width / 2 - halfW, top: bottom - size / 2 - halfH, width: 2 * halfW, height: 2 * halfH, radius: box.radius * scale, color: box.color, ...(box.border !== undefined && { border: box.border * scale }) } }) })
  })
  if (plates.length) event.plates = plates
  return [event, ...over]
}

/** The lines that were written stay; one that is too wide is divided into the fewest lines, as even as possible. */
function evenLines(lines: string[][], widest: number, reserved: (line: string[], first: number) => number): string[][] {
  const result: string[][] = []
  let first = 0
  for (const line of lines) {
    type Best = { lines: number; slack: number; next: number }
    const best: Best[] = Array.from({ length: line.length + 1 }, () => ({ lines: 0, slack: 0, next: 0 }))
    for (let from = line.length - 1; from >= 0; from--) {
      best[from] = { lines: Infinity, slack: 0, next: from + 1 }
      for (let next = from + 1; next <= line.length; next++) {
        const width = reserved(line.slice(from, next), first + from)
        // Not a stop: the room kept at the ends depends on which word is there, so a longer line can need less.
        if (width > widest && next > from + 1) continue
        const option = { lines: best[next].lines + 1, slack: best[next].slack + (widest - width) ** 2, next }
        if (option.lines < best[from].lines || (option.lines === best[from].lines && option.slack < best[from].slack)) best[from] = option
      }
    }
    for (let from = 0; from < line.length; from = best[from].next) result.push(line.slice(from, best[from].next))
    first += line.length
  }
  return result
}
