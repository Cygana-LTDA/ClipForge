import { brollTrackId, graphicsTrackId, titlesTrackId } from './sequenceAssembly.ts'
import type { AssemblyEntry, AvKind, Cue, Operation, Segment, SequenceDocument, TrackItem } from './sequenceAssembly'

/**
 * What a gesture does to the version, worked out here so that the timeline shows it before the server answers. The answer always takes its
 * place: ClipForge.Core/Editing/SequenceAssembly.cs is the one that counts, and Fixtures/gestures.json holds both to the same result.
 * An operation that is not a gesture changes nothing here.
 */
export function projectOperations(document: SequenceDocument, operations: Operation[]): SequenceDocument {
  const work = new Work(document)
  for (const operation of operations) work.apply(operation)
  return work.done()
}

type Placed = { trackId: string; item: TrackItem }
/** A segment with all that goes with it. `hidden`: the picture or the sound that left its lane, and may come back to one. */
type Piece = { segment: Segment; entry?: AssemblyEntry; items: Placed[]; hidden: Partial<Record<AvKind, TrackItem>> }

const plain = (id: string) => id.replaceAll('-', '')

class Work {
  private document: SequenceDocument
  private pieces: Piece[]
  private duration: number
  private readonly whole: number
  private readonly kindOf: Map<string, string>

  constructor(document: SequenceDocument) {
    this.document = document
    this.duration = this.whole = document.durationFrames
    this.kindOf = new Map(document.tracks.map(track => [track.id, track.kind]))
    this.pieces = document.segments.map(segment => ({
      segment, hidden: {}, entry: document.assembly?.segments.find(entry => entry.input.id === segment.id),
      items: document.tracks.flatMap(track => track.items.filter(item => item.segmentId === segment.id && !item.assetId).map(item => ({ trackId: track.id, item }))),
    }))
  }

  apply(operation: Operation) {
    const at = 'segmentId' in operation ? this.pieces.findIndex(piece => piece.segment.id === operation.segmentId) : -1
    const piece = this.pieces[at]
    if (at >= 0) this.change(operation, piece, at)
    else this.overlay(operation)
    this.duration = Math.max(this.duration, ...this.pieces.map(({ segment }) => segment.endFrame))
  }

  private change(operation: Operation, piece: Piece, at: number) {
    const { startFrame, endFrame } = piece.segment
    const length = endFrame - startFrame
    switch (operation.op) {
      case 'split': {
        const cut = operation.atFrame - startFrame
        if (cut <= 0 || cut >= length) return
        this.pieces.splice(at, 1, this.slice(piece, 0, cut, startFrame), named(this.slice(piece, cut, length, operation.atFrame), operation.newSegmentId))
        return
      }
      case 'trim': {
        if (!('fromFrame' in operation) || operation.fromFrame < 0 || operation.toFrame > length || operation.toFrame <= operation.fromFrame) return
        const closes = operation.gap === 'close'
        this.pieces[at] = this.slice(piece, operation.fromFrame, operation.toFrame, closes ? startFrame : startFrame + operation.fromFrame)
        if (closes) this.close(endFrame, length - (operation.toFrame - operation.fromFrame), at)
        return
      }
      case 'delete':
        this.pieces.splice(at, 1)
        if (operation.gap === 'close') this.close(endFrame, length)
        return
      case 'move':
        this.pieces[at] = this.shift(piece, operation.atFrame - startFrame)
        return
      case 'route': {
        const { kind, trackId } = operation
        const shown = piece.items.find(({ item, trackId }) => this.kindOf.get(trackId) === kind && item.source)
        const item = shown?.item ?? piece.hidden[kind]
        const items = piece.items.filter(placed => placed !== shown)
        this.pieces[at] = { ...piece, hidden: { ...piece.hidden, [kind]: trackId ? undefined : item }, items: trackId && item ? [...items, { trackId, item }] : items,
          entry: piece.entry && { ...piece.entry, [kind]: trackId ? { trackId, fade: piece.entry[kind]?.fade ?? null } : null } }
        return
      }
      case 'fade': {
        const { kind, inFrames, outFrames } = operation
        const route = piece.entry?.[kind]
        if (route) this.pieces[at] = { ...piece, entry: { ...piece.entry!, [kind]: { ...route, fade: { inFrames, outFrames } } } }
        return
      }
      case 'delete-caption':
        this.pieces[at] = { ...piece, items: piece.items.filter(({ item }) => !item.id.endsWith(`:caption:${operation.cueId}`)),
          entry: piece.entry && { ...piece.entry, input: { ...piece.entry.input, captions: piece.entry.input.captions.filter(cue => cue.id !== operation.cueId) } } }
    }
  }

  /** What has a time of its own, over the segments: an image, an animation, a title or the music. Only what is already in the version. */
  private overlay(operation: Operation) {
    const { broll, graphics, assembly } = this.document
    if (broll && (operation.op === 'put-broll' || operation.op === 'delete-broll')) {
      const items = operation.op === 'delete-broll' ? broll.items.filter(item => item.id !== operation.id)
        : broll.items.map(item => item.id === operation.id ? { ...item, startFrame: operation.startFrame, endFrame: operation.endFrame } : item)
      this.document = { ...this.document, broll: items.length ? { ...broll, items } : undefined }
      this.lane(brollTrackId, items)
    } else if (graphics && (operation.op === 'put-graphics' || operation.op === 'delete-graphics')) {
      const items = operation.op === 'delete-graphics' ? graphics.items.filter(item => item.id !== operation.id)
        : graphics.items.map(item => item.id === operation.id ? { ...item, fromFrame: operation.fromFrame, toFrame: operation.toFrame,
          startFrame: operation.startFrame, endFrame: operation.startFrame + operation.toFrame - operation.fromFrame } : item)
      this.document = { ...this.document, graphics: items.length ? { ...graphics, items } : undefined }
      this.lane(graphicsTrackId, items)
    } else if (assembly?.titles && (operation.op === 'put-title' || operation.op === 'delete-title')) {
      const { titles } = assembly
      const items = operation.op === 'delete-title' ? titles.filter(item => item.id !== operation.id)
        : titles.map(item => { const { op: _, ...title } = operation; return item.id === title.id ? title : item })
      this.document = { ...this.document, assembly: { ...assembly, titles: items.length ? items : undefined } }
      this.lane(titlesTrackId, items)
    } else if (assembly?.music && operation.op === 'delete-music') {
      this.document = { ...this.document, assembly: { ...assembly, music: undefined }, tracks: this.document.tracks.filter(track => track.kind !== 'music') }
    }
  }

  /** The lane of these items, whose id is the `segmentId` there. The one that has none of them left goes away, as in the server. */
  private lane(id: string, items: { id: string; startFrame: number; endFrame: number }[]) {
    const placed = (item: TrackItem) => {
      const now = items.find(candidate => candidate.id === item.segmentId)
      return now ? [{ ...item, start: now.startFrame, end: now.endFrame }] : []
    }
    this.document = { ...this.document, tracks: this.document.tracks.flatMap(track => track.id !== id ? track
      : items.length ? { ...track, items: track.items.flatMap(placed).sort((a, b) => a.start - b.start) } : []) }
  }

  /** Everything that starts from `from` on comes `length` earlier. */
  private close(from: number, length: number, except = -1) {
    this.pieces = this.pieces.map((piece, index) => index !== except && piece.segment.startFrame >= from ? this.shift(piece, -length) : piece)
    this.duration -= length
  }

  private unit(trackId: string) { return this.kindOf.get(trackId) === 'audio' ? this.document.audioSampleRate / 30 : 1 }

  private shift(piece: Piece, by: number): Piece {
    const { segment, entry, items } = piece
    return { ...piece, segment: { ...segment, startFrame: segment.startFrame + by, endFrame: segment.endFrame + by },
      entry: entry && { ...entry, startFrame: segment.startFrame + by },
      items: items.map(({ trackId, item }) => ({ trackId, item: { ...item, start: item.start + by * this.unit(trackId), end: item.end + by * this.unit(trackId) } })),
      hidden: Object.fromEntries(Object.entries(piece.hidden).map(([kind, item]) => {
        const unit = kind === 'audio' ? this.document.audioSampleRate / 30 : 1
        return [kind, item && { ...item, start: item.start + by * unit, end: item.end + by * unit }]
      })) }
  }

  /** The frames [from, to) of a segment, starting at `at`. */
  private slice(piece: Piece, from: number, to: number, at: number): Piece {
    const { segment, entry } = piece
    const begin = segment.startFrame
    const sourceStartSeconds = segment.sourceStartSeconds + from / 30
    const whole = to === segment.endFrame - begin
    const items = piece.items.flatMap(({ trackId, item }) => {
      const unit = this.unit(trackId)
      const [start, end] = [Math.max(item.start, (begin + from) * unit), Math.min(item.end, (begin + to) * unit)]
      const source = item.source && { ...item.source, ...along(item, start, end) }
      return start < end ? [{ trackId, item: { ...item, start: start + (at - begin - from) * unit, end: end + (at - begin - from) * unit, source } }] : []
    })
    return { ...piece, items, segment: { ...segment, startFrame: at, endFrame: at + to - from, sourceStartSeconds, sourceEndSeconds: whole ? segment.sourceEndSeconds : segment.sourceStartSeconds + to / 30 },
      entry: entry && { ...entry, startFrame: at, input: { ...entry.input, captions: entry.input.captions.flatMap(cue => cueWithin(cue, from / 30, to / 30)) },
        video: faded(entry.video, from === 0, whole, to - from), audio: faded(entry.audio, from === 0, whole, to - from),
        videoFinish: later(entry.videoFinish, from), audioFinish: later(entry.audioFinish, from), textFinish: later(entry.textFinish, from) } }
  }

  done(): SequenceDocument {
    // The order in which the server writes them.
    const pieces = [...this.pieces].sort((a, b) => a.segment.startFrame - b.segment.startFrame || (a.segment.id < b.segment.id ? -1 : 1))
    const own = new Set(this.document.segments.map(segment => segment.id))
    const { music } = this.document.assembly ?? {}
    // Music that goes to the end of the video keeps going to the end when a cut makes the video shorter.
    const settled = music && music.endFrame === this.whole && music.endFrame > this.duration ? { ...music, endFrame: this.duration } : music
    return { ...this.document, durationFrames: this.duration, segments: pieces.map(({ segment }) => segment),
      assembly: this.document.assembly && { ...this.document.assembly, ...(settled && { music: settled }), segments: pieces.flatMap(({ entry }) => entry ?? []) },
      tracks: this.document.tracks.map(track => {
        if (track.kind === 'music') return settled ? { ...track, items: track.items.map(item => ({ ...item, end: settled.endFrame })) } : track
        const mine = pieces.flatMap(({ items }) => items.flatMap(({ trackId, item }) => trackId === track.id ? item : []))
        if (!mine.length && !track.items.some(item => own.has(item.segmentId))) return track
        return { ...track, items: [...track.items.filter(item => item.assetId || !own.has(item.segmentId)), ...mine].sort((a, b) => a.start - b.start) }
      }) }
  }
}

/** The part of the recording of an item that stays, when only a part of it stays. */
function along({ start, end, source }: TrackItem, from: number, to: number) {
  const at = (place: number) => Math.round(source!.startPts + (place - start) / (end - start) * (source!.endPts - source!.startPts))
  return { startPts: at(from), endPts: at(to) }
}

const named = ({ segment, entry, items, hidden }: Piece, id: string): Piece => ({ hidden, segment: { ...segment, id }, entry: entry && { ...entry, input: { ...entry.input, id } },
  items: items.map(({ trackId, item }) => ({ trackId, item: { ...item, segmentId: id, id: plain(id) + item.id.slice(item.id.indexOf(':')) } })) })

function faded(route: AssemblyEntry['video'], keepsIn: boolean, keepsOut: boolean, length: number): AssemblyEntry['video'] {
  if (!route?.fade) return route
  const inFrames = keepsIn ? Math.min(length, route.fade.inFrames) : 0
  return { ...route, fade: { inFrames, outFrames: keepsOut ? Math.min(length - inFrames, route.fade.outFrames) : 0 } }
}

const later = <T extends { offset: number }>(finish: T | undefined, by: number) => finish && { ...finish, offset: finish.offset + by }

function cueWithin(cue: Cue, from: number, to: number): Cue[] {
  const [startSeconds, endSeconds] = [Math.max(cue.startSeconds, from) - from, Math.min(cue.endSeconds, to) - from]
  return endSeconds > startSeconds ? [{ ...cue, startSeconds, endSeconds }] : []
}
