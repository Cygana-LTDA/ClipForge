import { useEffect, useState } from 'react'
import { request } from '../../shared/projectMedia'
import { brollTrackId, trackName } from '../base/sequenceAssembly'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { lengthText } from '../base/sequenceTime'
import { describeMusic, musicTrackId } from '../../audio/sequence/sequenceMusic'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import type { FormOpening, ToolId } from '../tools/tools'
import type { Desk, Selection } from '../desk/sequenceDesk'

type Track = SequenceDocument['tracks'][number]
/** The item that the person chose, or the first piece of video of the version. */
export type ChosenItem = { track: Track; item: TrackItem | undefined }

/** `under`: the segment where the video is, which stands for the choice while the person has made none. */
export function chosenItem(document: SequenceDocument, selection: Selection | null, under?: string): ChosenItem {
  const track = document.tracks.find(candidate => candidate.id === selection?.trackId)
  const item = track?.items.find(candidate => candidate.id === selection?.itemId)
  if (track && item) return { track, item }
  const pictures = document.tracks.filter(candidate => candidate.kind === 'video' && candidate.id !== brollTrackId && candidate.items.length)
  for (const layer of pictures) {
    const there = layer.items.find(candidate => candidate.segmentId === under)
    if (there) return { track: layer, item: there }
  }
  const first = pictures[0] ?? document.tracks[0]
  return { track: first, item: first.items[0] }
}

/** The segment of an item, when it has one: a B-roll, a graphic, a music or a title with its own time does not. */
export const segmentOf = (document: SequenceDocument, item: TrackItem | undefined) =>
  item && !item.assetId ? document.segments.find(segment => segment.id === item.segmentId) : undefined

const samples = (document: SequenceDocument) => document.audioSampleRate / 30
export const framesOfItem = (document: SequenceDocument, track: Track, item: TrackItem) =>
  track.unit === 'sample' ? { start: Math.round(item.start / samples(document)), end: Math.round(item.end / samples(document)) } : { start: item.start, end: item.end }

export function itemLabel(document: SequenceDocument, item: TrackItem, music?: MusicAsset | null) {
  if (document.assembly?.music && item.id === musicTrackId) return `${music?.credit.title ?? 'Música'} · ${describeMusic(document.assembly.music)}`
  if (item.text != null) return item.text
  if (item.assetId) return document.broll?.items.find(entry => entry.id === item.segmentId)?.asset.credit.title ?? 'Imagem por cima'
  const index = document.segments.findIndex(segment => segment.id === item.segmentId)
  if (index >= 0) return `Trecho ${index + 1}`
  const graphic = document.graphics?.items.find(entry => entry.id === item.segmentId)
  return graphic ? `Animação de ${lengthText(graphic.toFrame - graphic.fromFrame)}` : ''
}

/** For a reader of the screen and for the list of items: what it is, and when. */
export const itemName = (document: SequenceDocument, track: Track, item: TrackItem, music?: MusicAsset | null) =>
  `${trackName(document, track.id, track.kind)} · ${itemLabel(document, item, music)}`

/** What opens when an item is chosen: its options, or the shelf where it came from. */
export function openingOf(document: SequenceDocument, track: Track, item: TrackItem): { form: FormOpening; tool?: ToolId } | { shelf: ToolId } {
  if (track.id === brollTrackId) return { shelf: 'broll' }
  switch (track.kind) {
    case 'graphics': return { shelf: 'graphics' }
    case 'music': return { shelf: 'music' }
    case 'audio': return { form: { op: 'finish-audio' }, tool: 'voice' }
    case 'captions': return { form: { op: 'put-caption' }, tool: 'put-caption' }
    case 'titles': return document.assembly?.titles?.some(title => title.id === item.segmentId)
      ? { form: { op: 'put-title' }, tool: 'title' } : { form: { op: 'finish-text', focus: 'title' }, tool: 'segment-title' }
    default: return { form: { op: 'finish-video', focus: 'fit' } }
  }
}

/** Something is about this item without opening anything: a form of the same kind of item goes on, and any other is about nothing now. */
export function followItem(desk: Desk, document: SequenceDocument, track: Track, item: TrackItem) {
  if (desk.selection?.itemId === item.id && desk.selection.trackId === track.id) return
  const before = chosenItem(document, desk.selection).track
  const same = before.kind === track.kind && (before.id === brollTrackId) === (track.id === brollTrackId)
  desk.select({ trackId: track.id, itemId: item.id }, same ? undefined : null)
}

export function chooseItem(desk: Desk, document: SequenceDocument, track: Track, item: TrackItem) {
  const before = chosenItem(document, desk.selection).track
  const opening = openingOf(document, track, item)
  const selection = { trackId: track.id, itemId: item.id }
  if ('shelf' in opening) { desk.select(selection, null); desk.openTool(opening.shelf); return }
  // Going to another piece of the same kind keeps the tool: a zoom on this one and then on the next.
  desk.select(selection, before.kind === track.kind && before.id !== brollTrackId ? undefined : opening)
}

/** The document keeps only the ID of the music; its name and credit come from the catalog of the project. */
export function useMusicAsset(path: string, id?: string) {
  const [asset, setAsset] = useState<MusicAsset | null>(null)
  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    void request<MusicAsset[]>(`${path}/music-assets`, { signal: controller.signal })
      .then(assets => setAsset(assets.find(candidate => candidate.id === id) ?? null))
      .catch(() => { /* The timeline still shows the volume, and the listening says what is wrong with the file. */ })
    return () => controller.abort()
  }, [path, id])
  return asset?.id === id ? asset : null
}
