import type { SpeakerMap, VerticalAdDetail } from './adApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

/** The API names a gaze strip by its path (`/api/…`), and the page is served from another origin than the API. */
export function withStripAddresses(map: SpeakerMap, api: string): SpeakerMap {
  return { ...map, phrases: map.phrases.map(phrase => phrase.gazeStripUrl
    ? { ...phrase, gazeStripUrl: new URL(phrase.gazeStripUrl, api).href } : phrase) }
}

export const speakerNames = { presenter: 'Quem apresenta', offscreen: 'Fora do quadro' }

/** Legacy maps (batch of 30/11) predate `floorDb`, `split`, `face` and gaze. */
export function isLegacy(map: SpeakerMap) {
  if (map.sourceVersion != null) return map.sourceVersion === 0
  return map.legacy === true || map.version === 0 || (map.schema == null && map.floorDb == null && map.split == null)
}

const baseName = (path: string) => path.split(/[\\/]/).pop()?.toLowerCase() ?? ''

/** What the map shows: the seconds of the recording it covers, the takes that came from it and how tall each level is. */
export function voiceMapView(map: SpeakerMap, ad: Pick<VerticalAdDetail, 'takes' | 'sources'>) {
  const times = [...map.words, ...map.phrases, ...map.regions].flatMap(entry => [entry.start, entry.end])
  // One at a time: a long recording has more words than a call takes arguments.
  const lowest = times.reduce((least, time) => Math.min(least, time), Infinity)
  const start = Math.max(0, Math.floor((times.length ? lowest : 0) - .5))
  const end = Math.ceil((times.length ? times.reduce((most, time) => Math.max(most, time), 0) : 1) + .5)
  // Take ranges are raw-source seconds too, so they are drawn only for the source this map analysed.
  const takes = ad.takes.filter(take => {
    if (!map.source || take.end <= start || take.start >= end) return false
    const source = ad.sources.find(entry => entry.id === take.source) ?? (ad.sources.length === 1 ? ad.sources[0] : undefined)
    return !!source && baseName(source.file) === baseName(map.source)
  })
  // The level scale follows the map (legacy maps sit around -40 dB) but always shows the threshold and the floor.
  const levels = [...map.words.map(word => word.db), map.threshold, map.floorDb].filter((value): value is number => value != null)
  // Clamped so a silent word (around -100 dB) does not flatten every other bar.
  const floor = Math.max(-60, Math.floor((levels.length ? levels.reduce((least, level) => Math.min(least, level), 0) : -50) - 3))
  const ceiling = Math.min(0, Math.max(floor + 10, Math.ceil((levels.length ? levels.reduce((most, level) => Math.max(most, level), -Infinity) : -5) + 3)))
  return { start, end, takes, floor, ceiling, level: (db: number | null) => db == null ? 0 : Math.min(1, Math.max(0, (db - floor) / (ceiling - floor))) }
}
