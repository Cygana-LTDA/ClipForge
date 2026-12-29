import { framesOf } from '../../sequence/base/sequenceTime.ts'
import type { ListeningItem, VerticalAdDetail } from './adApi'

// The value import carries its extension: frontend/tests runs this file directly in Node, without the bundler.

/** A piece of the timeline of an ad, in frames of 30 per second, which is how the timeline of Edição counts. */
export type AdSpan = { id: string; start: number; end: number; name: string }
export type AdPoint = AdSpan & { item: ListeningItem; row: number }
export type AdMusic = {
  file: string
  /** Where the music turns, when the plan says the time of it. */
  turn: number | null
  /** The take of the word it turns at: the plan names the word, and only the montage knows its moment. */
  within: AdSpan | null
  /** The word, or the name of the point. */
  at: string
}
export type AdTimeline = { total: number; takes: AdSpan[]; ends: AdSpan[]; captions: AdSpan[]; music: AdMusic | null; points: AdPoint[]; rows: number }

/** The text of a take without the signs of the plan: `|` breaks the caption and `*` marks the word in evidence. */
export const captionText = (text: string | null | undefined) => (text ?? '').replace(/\|/g, ' ').replace(/\*/g, '').replace(/\s+/g, ' ').trim()

const anchorPattern = /^([^:+\s]+?)(?::([^+\s]+?))?([+-]\d+(?:\.\d+)?)?$/

function musicOf(ad: VerticalAdDetail, takes: AdSpan[], total: number): AdMusic | null {
  if (!ad.music) return null
  const file = ad.music.file.split(/[\\/]/).pop() ?? ad.music.file
  const found = anchorPattern.exec(ad.music.dropOn ?? '')
  if (!found) return { file, turn: null, within: null, at: '' }
  const [, place, word, offset] = found
  const shift = framesOf(Number(offset ?? 0))
  const inside = (frame: number) => Math.min(Math.max(0, frame + shift), total)
  if (place === 'end' && ad.timeline) return { file, turn: inside(framesOf(ad.timeline.endCard)), within: null, at: 'tela final' }
  const take = takes.find(entry => entry.id === place)
  if (!take) return { file, turn: null, within: null, at: '' }
  if (word) return { file, turn: null, within: take, at: `«${word.replace(/#\d+$/, '')}», no trecho ${place}` }
  return { file, turn: inside(take.start), within: null, at: `começo do trecho ${place}` }
}

/** The timeline of an ad, only to read. `length`: seconds of the video on the stage, for an ad whose plan does not say the length. */
export function adTimeline(ad: VerticalAdDetail, items: ListeningItem[], length = 0): AdTimeline {
  const placed = ad.takes.flatMap(take => take.out == null || take.outEnd == null || take.outEnd <= take.out ? []
    : [{ id: take.id, start: framesOf(take.out), end: framesOf(take.outEnd), name: take.id, text: captionText(take.text) }])
  const total = framesOf(ad.timeline?.total ?? 0) || Math.max(framesOf(length), ...placed.map(take => take.end), 0)
  const takes: AdSpan[] = placed.map(({ id, start, end, name }) => ({ id, start, end, name }))
  const ends: AdSpan[] = []
  if (ad.timeline && total) {
    const [intro, card] = [framesOf(ad.timeline.intro), framesOf(ad.timeline.endCard)]
    if (intro > 0) ends.push({ id: 'intro', start: 0, end: Math.min(intro, total), name: 'Abertura' })
    if (card > 0 && card < total) ends.push({ id: 'end', start: card, end: total, name: 'Tela final' })
  }
  // Points that meet go one under the other, so each can be clicked.
  const free: number[] = []
  const points = [...items].sort((a, b) => a.start - b.start).flatMap(item => {
    if (!total) return []
    const start = Math.min(Math.max(0, framesOf(item.start)), total - 1)
    const end = Math.min(Math.max(start + 1, framesOf(item.end)), total)
    const found = free.findIndex(busy => busy <= start)
    const row = found < 0 ? free.length : found
    free[row] = end
    return [{ id: item.id, start, end, name: item.expected ?? item.note ?? item.id, item, row }]
  })
  return { total, takes, ends, points, rows: Math.max(1, free.length), music: total ? musicOf(ad, takes, total) : null,
    captions: placed.filter(take => take.text).map(({ id, start, end, text }) => ({ id, start, end, name: text })) }
}
