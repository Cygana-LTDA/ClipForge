import { captionItemId, cueOfItem, isCaptionItem } from './captionItems.ts'
import { brollTrackId, graphicsTrackId, titlesTrackId } from './sequenceAssembly.ts'
import { reach, withEdges } from './segmentEdges.ts'
import type { Range } from './segmentEdges.ts'
import type { AssemblyEntry, AvKind, Cue, Fade, Operation, Segment, SequenceDocument, TrackItem } from './sequenceAssembly'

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
  /** Music that goes to the end of the video goes on to the end when a cut or a stretch moves it. */
  private musicToEnd: boolean
  private readonly kindOf: Map<string, string>

  constructor(document: SequenceDocument) {
    this.document = document
    this.duration = document.durationFrames
    this.musicToEnd = document.assembly?.music?.endFrame === document.durationFrames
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
        this.pieces.splice(at, 1, this.slice(half(piece, 'outFrames'), 0, cut, startFrame), named(this.slice(half(piece, 'inFrames'), cut, length, operation.atFrame), operation.newSegmentId))
        return
      }
      case 'trim': {
        if (!('fromFrame' in operation) || operation.fromFrame < 0 || operation.toFrame > length || operation.toFrame <= operation.fromFrame) return
        const closes = operation.gap === 'close'
        this.pieces[at] = this.slice(piece, operation.fromFrame, operation.toFrame, closes ? startFrame : startFrame + operation.fromFrame)
        if (closes) this.close(endFrame, length - (operation.toFrame - operation.fromFrame), at)
        return
      }
      case 'extend': {
        const { startFrames, endFrames, placement } = operation
        const range = { start: piece.segment.sourceStartSeconds, end: piece.segment.sourceEndSeconds }
        const to = startFrames >= 0 && endFrames >= 0 && startFrames + endFrames > 0 ? reach(piece.entry, range, startFrames, endFrames, (this.document.source.durationMicroseconds ?? 0) / 1e6) : null
        const others = this.pieces.filter(other => other !== piece)
        const ripples = placement === 'ripple'
        const from = ripples ? startFrame : startFrame - startFrames
        if (!to || from < 0 || ripples && others.some(({ segment }) => segment.startFrame < endFrame && segment.endFrame > startFrame)) return
        const before = this.duration
        this.pieces[at] = this.stretch(piece, to, from, startFrames, length + startFrames + endFrames)
        if (ripples) this.close(endFrame, -(startFrames + endFrames), at)
        const { assembly } = this.document
        const longer = Math.max(this.duration, from + length + startFrames + endFrames)
        // Only the server knows how much sound the file of the music has.
        if (this.musicToEnd && assembly?.music && assembly.music.endFrame >= before) this.document = { ...this.document, assembly: { ...assembly, music: { ...assembly.music, endFrame: longer } } }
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
      case 'put-caption': {
        const { cueId, text, fromFrame, toFrame } = operation
        const cue = piece.entry?.input.captions.find(cue => cue.id === cueId)
        // Only its time. How another text is shared among the words, only the server knows.
        if (!cue || text !== cue.text || fromFrame === undefined || toFrame === undefined || fromFrame < 0 || toFrame <= fromFrame || toFrame > length) return
        const { sourceStartSeconds, sourceEndSeconds } = piece.segment
        const timed = { ...cue, startSeconds: fromFrame / 30, endSeconds: toFrame === length ? sourceEndSeconds - sourceStartSeconds : toFrame / 30 }
        this.pieces[at] = captioned({ ...piece, entry: { ...piece.entry!, input: { ...piece.entry!.input, captions: piece.entry!.input.captions.map(other => other === cue ? timed : other) } } })
        return
      }
      case 'delete-caption':
        this.pieces[at] = captioned({ ...piece,
          entry: piece.entry && { ...piece.entry, input: { ...piece.entry.input, captions: piece.entry.input.captions.filter(cue => cue.id !== operation.cueId) } } })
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
    } else if (assembly?.music && operation.op === 'put-music') {
      const { op: _, ...music } = operation
      this.document = { ...this.document, assembly: { ...assembly, music }, tracks: this.document.tracks.map(track => track.kind !== 'music' ? track
        : { ...track, items: track.items.map(item => ({ ...item, start: music.startFrame, end: music.endFrame, assetId: music.assetId })) }) }
      this.musicToEnd = music.endFrame === this.duration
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
    return captioned({ ...piece, items, segment: { ...segment, startFrame: at, endFrame: at + to - from, sourceStartSeconds, sourceEndSeconds: whole ? segment.sourceEndSeconds : segment.sourceStartSeconds + to / 30 },
      entry: entry && { ...withEdges(entry, rangeOf(segment), { start: sourceStartSeconds, end: whole ? segment.sourceEndSeconds : segment.sourceStartSeconds + to / 30 }),
        startFrame: at, input: { ...entry.input, captions: entry.input.captions.flatMap(cue => cueWithin(cue, from / 30, to / 30)) },
        videoFinish: later(entry.videoFinish, from), audioFinish: later(entry.audioFinish, from), textFinish: later(entry.textFinish, from) } })
  }

  /** A segment with more of the recording. What it has inside stays at its moment, `startFrames` later; the words that come in, only the server knows. */
  private stretch(piece: Piece, to: Range, at: number, startFrames: number, length: number): Piece {
    const { segment, entry } = piece
    const moved = this.shift(piece, at - segment.startFrame + startFrames)
    const seconds = to.end - to.start
    const longer = (item: TrackItem, unit: number): TrackItem => {
      const [start, end] = [at * unit, unit === 1 ? at + length : at * unit + Math.ceil(seconds * this.document.audioSampleRate - 1e-3)]
      return { ...item, start, end, source: item.source && { ...item.source, ...along(item, start, end) } }
    }
    const spans = ({ trackId, item }: Placed) => item.source || this.kindOf.get(trackId) === 'titles'
    return captioned({ ...moved, segment: { ...segment, startFrame: at, endFrame: at + length, sourceStartSeconds: to.start, sourceEndSeconds: to.end },
      items: moved.items.map(placed => spans(placed) ? { ...placed, item: longer(placed.item, this.unit(placed.trackId)) } : placed),
      hidden: Object.fromEntries(Object.entries(moved.hidden).map(([kind, item]) => [kind, item && longer(item, kind === 'audio' ? this.document.audioSampleRate / 30 : 1)])),
      entry: entry && { ...withEdges(entry, rangeOf(segment), to), startFrame: at,
        input: { ...entry.input, captions: entry.input.captions.map(cue => ({ ...cue, startSeconds: cue.startSeconds + startFrames / 30, endSeconds: cue.endSeconds + startFrames / 30 })) },
        videoFinish: later(entry.videoFinish, -startFrames), audioFinish: later(entry.audioFinish, -startFrames), textFinish: later(entry.textFinish, -startFrames) } })
  }

  done(): SequenceDocument {
    // The order in which the server writes them.
    const pieces = [...this.pieces].sort((a, b) => a.segment.startFrame - b.segment.startFrame || (a.segment.id < b.segment.id ? -1 : 1))
    const own = new Set(this.document.segments.map(segment => segment.id))
    const { music } = this.document.assembly ?? {}
    const settled = music && this.musicToEnd && music.endFrame > this.duration ? { ...music, endFrame: this.duration } : music
    return { ...this.document, durationFrames: this.duration, segments: pieces.map(({ segment }) => segment),
      assembly: this.document.assembly && { ...this.document.assembly, ...(settled && { music: settled }), segments: pieces.flatMap(({ entry }) => entry ?? []) },
      tracks: this.document.tracks.map(track => {
        if (track.kind === 'music') return settled ? { ...track, items: track.items.map(item => ({ ...item, end: settled.endFrame })) } : track
        const mine = pieces.flatMap(({ items }) => items.flatMap(({ trackId, item }) => trackId === track.id ? item : []))
        if (!mine.length && !track.items.some(item => own.has(item.segmentId))) return track
        return { ...track, items: [...track.items.filter(item => item.assetId || !own.has(item.segmentId)), ...mine].sort((a, b) => a.start - b.start || (a.id < b.id ? -1 : 1)) }
      }) }
  }
}

/** The part of the recording of an item that stays, when only a part of it stays. */
function along({ start, end, source }: TrackItem, from: number, to: number) {
  const at = (place: number) => Math.round(source!.startPts + (place - start) / (end - start) * (source!.endPts - source!.startPts))
  return { startPts: at(from), endPts: at(to) }
}

/** A place in seconds on the grid of frames. What was cut at a frame may come back from the seconds a hair beside it. */
export const onGrid = (seconds: number, round: (frames: number) => number) => { const near = Math.round(seconds * 30); return Math.abs(seconds * 30 - near) < 1e-6 ? near : round(seconds * 30) }
/**
 * The captions of a piece in frames, from their seconds, by the rule of the server (`Project`, SequenceAssembly.cs): a block of words leaves the frame that it
 * would share with the next one, and the later of two that start in the same frame waits for the following one. Cutting the items would keep that place
 * empty after the next block went to the other piece.
 */
function captioned(piece: Piece): Piece {
  const { segment, entry } = piece
  if (!entry) return piece
  const cues = entry.captionsEnabled ? entry.input.captions : []
  const blocks = cues.filter(cue => cue.words).sort((a, b) => a.startSeconds - b.startSeconds)
  const starts = blocks.map(cue => onGrid(cue.startSeconds, Math.floor))
  const length = segment.endFrame - segment.startFrame
  for (let i = 1; i < starts.length; i++) starts[i] = Math.max(starts[i], starts[i - 1] + 1)
  for (let i = starts.length - 1, end = length; i >= 0 && starts[i] >= end; i--) starts[i] = end -= 1
  const old = new Map(piece.items.map(({ item }) => [cueOfItem(item.id), item]))
  const items = cues.flatMap((cue): Placed[] => {
    const place = blocks.indexOf(cue)
    const from = starts[place] ?? onGrid(cue.startSeconds, Math.floor), end = onGrid(cue.endSeconds, Math.ceil)
    const to = place < 0 ? end : Math.min(Math.max(end, from + 1), starts[place + 1] ?? length)
    return from >= 0 && from < to ? [{ trackId: 'captions', item: { id: captionItemId(plain(segment.id), cue.id), segmentId: segment.id, source: null, text: cue.text, ...old.get(cue.id),
      start: segment.startFrame + from, end: segment.startFrame + to } }] : []
  })
  return { ...piece, items: [...piece.items.filter(({ item }) => !isCaptionItem(item.id)), ...items] }
}

/** One of the pieces of a split, before it is cut: the fade of the other end belongs to the other piece, also when an edge is pulled back out. */
function half(piece: Piece, lost: keyof Fade): Piece {
  const { entry } = piece
  const own = (fade: Fade) => ({ ...fade, [lost]: 0 })
  const route = (of: AssemblyEntry['video']) => of?.fade ? { ...of, fade: own(of.fade) } : of
  return { ...piece, entry: entry && { ...entry, video: route(entry.video), audio: route(entry.audio),
    rest: entry.rest && { ...entry.rest, steps: undefined, video: entry.rest.video && own(entry.rest.video), audio: entry.rest.audio && own(entry.rest.audio) } } }
}

const named = ({ segment, entry, items, hidden }: Piece, id: string): Piece => ({ hidden, segment: { ...segment, id }, entry: entry && { ...entry, input: { ...entry.input, id } },
  items: items.map(({ trackId, item }) => ({ trackId, item: { ...item, segmentId: id, id: plain(id) + item.id.slice(item.id.indexOf(':')) } })) })

const rangeOf = ({ sourceStartSeconds, sourceEndSeconds }: Segment): Range => ({ start: sourceStartSeconds, end: sourceEndSeconds })

const later = <T extends { offset: number }>(finish: T | undefined, by: number) => finish && { ...finish, offset: finish.offset + by }

function cueWithin(cue: Cue, from: number, to: number): Cue[] {
  const [startSeconds, endSeconds] = [Math.max(cue.startSeconds, from) - from, Math.min(cue.endSeconds, to) - from]
  return endSeconds > startSeconds ? [{ ...cue, startSeconds, endSeconds }] : []
}
