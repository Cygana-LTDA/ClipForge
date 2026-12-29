import { projectOperations } from '../base/projectOperations.ts'
import { brollTrackId } from '../base/sequenceAssembly.ts'
import type { Operation, Segment, SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime.ts'

/**
 * What the person does on the timeline, as operations of clipforge.sequence-operations (docs/index.html#gestos-linha-do-tempo). Nothing here
 * knows the screen: the mouse, the keys, the bar and the menu ask for the same gesture and get the same operations.
 */
type Track = SequenceDocument['tracks'][number]
export type Edge = 'start' | 'end'
/** `at`: where the video goes after it, in frames of the version that results. `warns`: what the person has to check after it. */
export type Gesture = { name: string; steps: Operation[]; at?: number; warns?: string }
/** `why`, in words for the screen, when it cannot be done. */
export type Answer = Gesture | { why: string }
type Piece = Subject & { id: string }
export const refused = (answer: Answer): answer is { why: string } => 'why' in answer

/** What an item of the timeline is for a gesture. The picture and the sound of a piece are the same piece. */
export type Subject = { start: number; end: number; called: string } & (
  | { kind: 'segment' | 'title' | 'broll' | 'graphics' | 'music'; id: string }
  | { kind: 'caption'; id: string; cue: string }
  | { kind: 'fixed'; why: string })

/** The API takes this many of each in one version (SequenceAssemblyContract.cs). */
const mostSegments = 50, mostSteps = 50
const short = (text: string) => { const line = text.replace(/\s+/g, ' ').trim(); return line.length > 32 ? `${line.slice(0, 31).trimEnd()}…` : line }
const pieceName = (document: SequenceDocument, id: string) => `trecho ${document.segments.findIndex(segment => segment.id === id) + 1}`
const inTime = (document: SequenceDocument) => [...document.segments].sort((a, b) => a.startFrame - b.startFrame)
const meets = (a: { start: number; end: number }, b: { start: number; end: number }) => a.start < b.end && b.start < a.end
const spanOf = ({ startFrame, endFrame }: { startFrame: number; endFrame: number }) => ({ start: startFrame, end: endFrame })

export function subjectOf(document: SequenceDocument, track: Track, item: TrackItem): Subject {
  const id = item.segmentId
  const { assembly, broll, graphics } = document
  if (track.id === brollTrackId) {
    const placed = broll?.items.find(entry => entry.id === id)
    return { kind: 'broll', id, start: item.start, end: item.end, called: `B-roll «${short(placed?.asset.credit.title ?? 'imagem')}»` }
  }
  if (track.kind === 'graphics') return { kind: 'graphics', id, start: item.start, end: item.end, called: `animação${(graphics?.items.length ?? 0) > 1 ? ` ${graphics!.items.findIndex(entry => entry.id === id) + 1}` : ''}` }
  if (track.kind === 'music') return { kind: 'music', id: item.id, start: item.start, end: item.end, called: 'música' }
  const title = track.kind === 'titles' && assembly?.titles?.find(entry => entry.id === id)
  if (title) return { kind: 'title', id, start: title.startFrame, end: title.endFrame, called: `título «${short(title.text)}»` }
  if (track.kind === 'titles') return { kind: 'fixed', start: item.start, end: item.end, called: 'título', why: 'Este título dura o trecho inteiro. Mude o trecho, ou o texto em «Título do trecho».' }
  if (track.kind === 'captions') return { kind: 'caption', id, cue: item.id.slice(item.id.indexOf(':caption:') + 9), start: item.start, end: item.end, called: `legenda «${short(item.text ?? '')}»` }
  const segment = document.segments.find(entry => entry.id === id)!
  return { kind: 'segment', id, ...spanOf(segment), called: pieceName(document, id) }
}

const pieceOf = (document: SequenceDocument, segment: Segment): Subject => ({ kind: 'segment', id: segment.id, ...spanOf(segment), called: pieceName(document, segment.id) })

/** The piece at a frame: the one of the item that is chosen, or the one of the first layer that is there. */
function pieceAt(document: SequenceDocument, frame: number, chosen: Subject | null) {
  const there = (segment: Segment) => segment.startFrame <= frame && frame < segment.endFrame
  const mine = document.segments.find(segment => chosen?.kind === 'segment' && segment.id === chosen.id)
  if (mine && there(mine)) return mine
  const layers = document.tracks.filter(track => track.kind === 'video' && track.id !== brollTrackId)
  const ids = layers.flatMap(track => track.items.map(item => item.segmentId))
  return document.segments.find(segment => there(segment) && ids.includes(segment.id)) ?? document.segments.find(there)
}

const nowhere = 'A linha não está em nenhum trecho. Clique na régua para levar a linha até ele.'

export function split(document: SequenceDocument, frame: number | null, chosen: Subject | null, newId: string): Answer {
  const piece = frame === null ? undefined : pieceAt(document, frame, chosen)
  if (frame === null || !piece) return { why: nowhere }
  if (frame === piece.startFrame) return { why: 'A linha está bem no começo do trecho. Leve a linha para dentro dele.' }
  if (document.segments.length >= mostSegments) return { why: `O vídeo já tem ${mostSegments} trechos, o máximo.` }
  return { name: `Dividir · ${pieceName(document, piece.id)}`, steps: [{ op: 'split', segmentId: piece.id, newSegmentId: newId, atFrame: frame }] }
}

/** Trims up to the line of the timeline: what is chosen, or the piece that is there. */
export function trimAtLine(document: SequenceDocument, edge: Edge, frame: number | null, chosen: Subject | null, keepsSpace = false): Answer {
  if (frame === null) return { why: nowhere }
  // With the line out of the piece that is chosen, it is about the one where the line is, as when it divides.
  const piece = chosen && chosen.kind !== 'segment' ? null : pieceAt(document, frame, chosen)
  const subject = piece ? pieceOf(document, piece) : chosen?.kind === 'segment' ? null : chosen
  if (!subject) return { why: nowhere }
  if (frame < subject.start || frame >= subject.end) return { why: 'A linha está fora do que você escolheu. Leve a linha para dentro dele.' }
  if (edge === 'start' && frame === subject.start) return { why: 'A linha já está no começo. Não há o que aparar.' }
  if (edge === 'end' && frame === subject.start) return { why: 'A linha está bem no começo, e não sobraria nada.' }
  // The line is before the picture that it shows, as when it divides: that one is the first that stays, or the first that goes.
  return trim(document, subject, edge, frame, keepsSpace)
}

/** Frames of the recording before and after a piece. The last one may be a piece of a frame, as in a piece that was inserted whole. */
function around(document: SequenceDocument, { startFrame, endFrame, sourceStartSeconds }: Segment) {
  const recording = (document.source.durationMicroseconds ?? 0) / 1e6
  return { before: Math.max(0, Math.floor(sourceStartSeconds * 30 + 1e-6)), after: Math.max(0, Math.ceil((recording - sourceStartSeconds) * 30 - 1e-6) - (endFrame - startFrame)) }
}

/** The least that an edge may leave, and the most that it may reach. With `keepsSpace` the pieces around stay, and are in the way. */
export function edgeLimits(document: SequenceDocument, subject: Subject, edge: Edge, keepsSpace = false): [number, number] {
  const { start, end } = subject
  const { broll } = document
  switch (subject.kind) {
    case 'title': {
      const keys = Object.values(document.assembly?.titles?.find(title => title.id === subject.id)?.keys ?? {})
      const least = Math.max(1, ...keys.map(points => points.at(-1)!.frame + 1))
      return edge === 'start' ? [0, Math.max(0, end - least)] : [start + least, document.durationFrames]
    }
    case 'broll': {
      const placed = broll!.items.find(item => item.id === subject.id)!
      const seconds = placed.asset.media.durationSeconds
      const most = seconds === null ? Infinity : Math.max(end - start, Math.floor((seconds + .000001) * 30))
      const others = broll!.items.filter(item => item.id !== subject.id)
      return edge === 'start' ? [Math.max(0, end - most, ...others.filter(item => item.endFrame <= start).map(item => item.endFrame)), end - 1]
        : [start + 1, Math.min(document.durationFrames, start + most, ...others.filter(item => item.startFrame >= end).map(item => item.startFrame))]
    }
    case 'segment': {
      const { before, after } = around(document, document.segments.find(segment => segment.id === subject.id)!)
      const beside = keepsSpace ? rowOf(document, subject.id) : []
      return edge === 'start' ? [Math.max(start - before, ...keepsSpace ? [0] : [], ...beside.filter(segment => segment.endFrame <= start).map(segment => segment.endFrame)), end - 1]
        : [start + 1, Math.min(end + after, ...beside.filter(segment => segment.startFrame >= end).map(segment => segment.startFrame))]
    }
    default: return [start, end]
  }
}

/**
 * Takes an edge to a frame of the version. Past where a piece ends, the recording around it comes back (docs/index.html#esticar-trecho): the pieces after it
 * move away, or with `keepsSpace` it only takes the free space.
 */
export function trim(document: SequenceDocument, subject: Subject, edge: Edge, to: number, keepsSpace = false): Answer {
  const { start, end, called } = subject
  if (subject.kind === 'fixed') return { why: subject.why }
  if (subject.kind === 'caption') return { why: 'O tempo da legenda é o das palavras. Para mudar, use «Escrever ou corrigir».' }
  if (subject.kind === 'music') return { why: 'A música começa e termina onde o painel «Música de fundo» diz.' }
  if (subject.kind === 'graphics') return { why: 'A animação precisa ser desenhada de novo para mudar de tamanho. Faça isso em «Gráfico animado».' }
  const [least, most] = edgeLimits(document, subject, edge, keepsSpace)
  const frame = Math.min(most, Math.max(least, to))
  if (frame === (edge === 'start' ? start : end)) return { why: subject.kind === 'segment' ? stopped(document, subject, edge) : 'Não dá para passar daqui.' }
  if (subject.kind === 'segment' && (frame < start || frame > end)) return stretch(document, subject, edge, frame, keepsSpace)
  const name = `Aparar o ${edge === 'start' ? 'começo' : 'fim'} · ${called}`
  const [from, until] = edge === 'start' ? [frame, end] : [start, frame]
  if (subject.kind !== 'segment') return { name, steps: placed(document, subject, from, until), at: edge === 'start' ? from : until - 1 }
  if (!keepsSpace && crowded(document, subject)) return { why: closed }
  return settled(document, { name, at: edge === 'start' && !keepsSpace ? start : frame,
    steps: [{ op: 'trim', segmentId: subject.id, fromFrame: from - start, toFrame: until - start, gap: keepsSpace ? 'keep' : 'close' }] })
}

/** Why the edge of a piece does not go out. */
function stopped(document: SequenceDocument, { id }: Piece, edge: Edge) {
  const { before, after } = around(document, document.segments.find(segment => segment.id === id)!)
  if (edge === 'start' ? before > 0 : after > 0) return 'Não há espaço livre ao lado. Solte o Shift, e os trechos seguintes se afastam.'
  return edge === 'start' ? 'A gravação original começa aqui.' : 'A gravação original termina aqui.'
}

function stretch(document: SequenceDocument, subject: Piece, edge: Edge, frame: number, keepsSpace: boolean): Answer {
  if (!keepsSpace && crowded(document, subject)) return { why: 'Há outra camada ao mesmo tempo, e os trechos seguintes não podem se afastar. Segure Shift para usar só o espaço livre.' }
  const [startFrames, endFrames] = edge === 'start' ? [subject.start - frame, 0] : [0, frame - subject.end]
  const segment = document.segments.find(segment => segment.id === subject.id)!
  const forgot = document.assembly?.segments.find(entry => entry.input.id === subject.id)?.rest?.forgot ?? []
  // Half a frame: the part comes back with the frame that shows it.
  const [from, to] = [segment.sourceStartSeconds - startFrames / 30 + 1 / 60, segment.sourceEndSeconds + endFrames / 30 - 1 / 60]
  const lost = forgot.some(part => part.startSeconds < to && part.endSeconds > from)
  return { ...lost && { warns: forgotten }, name: `Esticar o ${edge === 'start' ? 'começo' : 'fim'} · ${subject.called}`, at: edge === 'end' ? frame - 1 : keepsSpace ? frame : subject.start,
    steps: [{ op: 'extend', segmentId: subject.id, startFrames, endFrames, placement: keepsSpace ? 'gap' : 'ripple' }] }
}

const forgotten = 'O trecho esticou, mas o que você tinha mudado na legenda dessa parte, antes de dividir, não voltou. Confira a legenda.'

export function remove(document: SequenceDocument, subject: Subject | null, keepsSpace = false): Answer {
  if (!subject) return { why: 'Escolha antes, na linha do tempo, o que vai ser apagado.' }
  const name = `Apagar · ${subject.called}`
  switch (subject.kind) {
    case 'fixed': return { why: 'Este título é do trecho. Tire o texto em «Título do trecho».' }
    case 'caption': return { name, steps: [{ op: 'delete-caption', segmentId: subject.id, cueId: subject.cue }] }
    case 'title': return { name, steps: [{ op: 'delete-title', id: subject.id }] }
    case 'broll': return { name, steps: [{ op: 'delete-broll', id: subject.id }] }
    case 'graphics': return { name, steps: [{ op: 'delete-graphics', id: subject.id }] }
    case 'music': return { name, steps: [{ op: 'delete-music' }] }
  }
  if (!keepsSpace && crowded(document, subject)) return { why: closed }
  return settled(document, { name, steps: [{ op: 'delete', segmentId: subject.id, gap: keepsSpace ? 'keep' : 'close' }], at: subject.start })
}

const closed = 'Há outra camada ao mesmo tempo, e o espaço não pode fechar. Segure Shift para deixar o espaço vazio.'
const crowded = (document: SequenceDocument, subject: Subject & { id?: string }) =>
  document.segments.some(segment => segment.id !== subject.id && meets(spanOf(segment), subject))

/** What has a time of its own stays where it is when the pieces under it move, and the video cannot end before it does. */
function settled(document: SequenceDocument, gesture: Gesture): Answer {
  const { durationFrames } = projectOperations(document, gesture.steps)
  const late = [...(document.assembly?.titles ?? []).map(title => ({ end: title.endFrame, what: `O título «${short(title.text)}»` })),
    ...(document.broll?.items ?? []).map(item => ({ end: item.endFrame, what: 'Uma imagem por cima' })),
    ...(document.graphics?.items ?? []).map(item => ({ end: item.endFrame, what: 'Uma animação' }))].find(item => item.end > durationFrames)
  return late ? { why: `${late.what} termina em ${clockText(late.end)}, depois do fim novo do vídeo. Mude isso antes, ou segure Shift para deixar o espaço vazio.` } : withMusic(document, gesture)
}

/**
 * The music gets shorter with the video, in the same version, and keeps everything else (docs/index.html#gestos-linha-do-tempo). The one that goes to the
 * end is shortened by the server, but only here do its entrance and exit fit in what is left. Music that would only begin after the end leaves.
 */
export function withMusic<T extends { name: string; steps: Operation[] }>(document: SequenceDocument, gesture: T): T {
  const { name, steps } = gesture
  const music = document.assembly?.music
  const end = projectOperations(document, steps).durationFrames
  if (!music || music.endFrame <= end || steps.some(step => step.op === 'put-music' || step.op === 'delete-music')) return gesture
  if (music.startFrame >= end) return { ...gesture, name: `${name} · a música saiu junto`, steps: [...steps, { op: 'delete-music' }] }
  const length = end - music.startFrame
  const fadeInFrames = Math.min(length, music.fadeInFrames), fadeOutFrames = Math.min(length - fadeInFrames, music.fadeOutFrames)
  if (music.endFrame === document.durationFrames && fadeInFrames === music.fadeInFrames && fadeOutFrames === music.fadeOutFrames) return gesture
  return { ...gesture, steps: [...steps, { op: 'put-music', ...music, endFrame: end, fadeInFrames, fadeOutFrames }] }
}

/** The operation that puts something with a time of its own at another time, with all the rest that it had. */
function placed(document: SequenceDocument, subject: Subject, startFrame: number, endFrame: number): Operation[] {
  if (subject.kind === 'title') {
    const title = document.assembly!.titles!.find(entry => entry.id === subject.id)!
    const length = endFrame - startFrame
    // The entrance and the exit fit in the new time, as the ones of a piece do when it gets shorter.
    const fadeInFrames = Math.min(length, title.fadeInFrames ?? 0)
    const fades = { ...(title.fadeInFrames !== undefined && { fadeInFrames }), ...(title.fadeOutFrames !== undefined && { fadeOutFrames: Math.min(length - fadeInFrames, title.fadeOutFrames) }) }
    return [{ op: 'put-title', ...title, ...fades, startFrame, endFrame }]
  }
  if (subject.kind === 'broll') {
    const { asset, picture } = document.broll!.items.find(entry => entry.id === subject.id)!
    // It is already in the version: whoever put it there confirmed the credits of the file.
    return [{ op: 'put-broll', id: subject.id, assetId: asset.id, startFrame, endFrame, creditsConfirmed: true, ...(picture && { picture }) }]
  }
  if (subject.kind === 'graphics') {
    const { animationProjectId, animationRevisionId, fromFrame, toFrame, opacity } = document.graphics!.items.find(entry => entry.id === subject.id)!
    return [{ op: 'put-graphics', id: subject.id, animationProjectId, animationRevisionId, fromFrame, toFrame, startFrame, ...(opacity !== undefined && { opacity }) }]
  }
  return []
}

/** Where something of `length` frames fits, among others that it cannot be over: the free place nearest to `to`. */
function nearestFree(to: number, length: number, others: { start: number; end: number }[], total: number) {
  const inOrder = [...others].sort((a, b) => a.start - b.start)
  const places = [0, ...inOrder.map(item => item.end)].map((from, index) => [from, (inOrder[index]?.start ?? total) - length] as const).filter(([from, until]) => until >= from)
  const near = places.map(([from, until]) => Math.min(until, Math.max(from, to)))
  return near.length ? near.reduce((best, now) => Math.abs(now - to) < Math.abs(best - to) ? now : best) : null
}

/**
 * Takes something to a frame. Over another piece it changes the order, and everything settles; in a free place it stays there. `start` of the
 * answer is where it ends up. `order`: what it is now next to, for who is dragging.
 */
export function move(document: SequenceDocument, subject: Subject, to: number): (Gesture & { start: number; beside?: string }) | { why: string } {
  const length = subject.end - subject.start
  const total = document.durationFrames
  const still = { why: 'Está no mesmo lugar.' }
  if (subject.kind === 'fixed') return { why: subject.why }
  if (subject.kind === 'caption') return { why: 'A legenda anda com a fala do trecho. Para mudar o tempo, use «Escrever ou corrigir».' }
  if (subject.kind === 'music') return { why: 'A música começa onde o painel «Música de fundo» diz.' }
  const name = `Mover · ${subject.called}`
  const wanted = Math.min(Math.max(0, total - length), Math.max(0, to))
  if (subject.kind !== 'segment') {
    const others = subject.kind === 'title' ? [] : (subject.kind === 'broll' ? document.broll!.items : document.graphics!.items).filter(item => item.id !== subject.id).map(spanOf)
    const start = nearestFree(wanted, length, others, total)
    return start === null || start === subject.start ? still : { name, start, at: start, steps: placed(document, subject, start, start + length) }
  }
  const row = rowOf(document, subject.id)
  const free = !row.some(segment => meets(spanOf(segment), { start: wanted, end: wanted + length }))
  if (free) return wanted === subject.start ? still : { name, start: wanted, at: wanted, steps: [{ op: 'move', segmentId: subject.id, atFrame: wanted }] }
  // The edge that goes ahead says it: past the middle of a neighbour, this one takes its place. A long piece passes a short one as easily.
  const place0 = row.filter(segment => segment.startFrame < subject.start).length
  const half = (segment: Segment) => (segment.startFrame + segment.endFrame) / 2
  const place = wanted > subject.start ? place0 + row.slice(place0).filter(segment => half(segment) < wanted + length).length
    : row.slice(0, place0).filter(segment => half(segment) <= wanted).length
  if (place === place0) {
    // Not enough to pass the neighbour: it leans on it.
    const start = nearestFree(wanted, length, [row[place - 1], row[place]].filter(segment => segment !== undefined).map(spanOf), total)
    return start === null || start === subject.start || row.some(segment => meets(spanOf(segment), { start, end: start + length })) ? still
      : { name, start, at: start, steps: [{ op: 'move', segmentId: subject.id, atFrame: start }] }
  }
  return reorder(document, subject, row, place0, place)
}

/** One place earlier or later: among the pieces, a change of order; for the rest, `by` frames. */
export function step(document: SequenceDocument, subject: Subject | null, way: -1 | 1, by: number): Answer {
  if (!subject) return { why: 'Escolha antes, na linha do tempo, o que vai mudar de lugar.' }
  if (subject.kind !== 'segment') return move(document, subject, subject.start + way * by)
  const row = rowOf(document, subject.id)
  const place = row.filter(segment => segment.startFrame < subject.start).length
  if (place + way < 0 || place + way > row.length) return { why: way < 0 ? 'Já é o primeiro.' : 'Já é o último.' }
  return reorder(document, subject, row, place, place + way)
}

/** The pieces that share a layer with this one, in time: the ones that it can take the place of. */
function rowOf(document: SequenceDocument, id: string) {
  const layers = (segment: string) => { const entry = document.assembly?.segments.find(entry => entry.input.id === segment); return [entry?.video?.trackId, entry?.audio?.trackId].filter(Boolean) }
  const mine = layers(id)
  return inTime(document).filter(segment => segment.id !== id && layers(segment.id).some(layer => mine.includes(layer)))
}

/**
 * The order is changed without a moment in which two pieces are at the same place, because each operation of a version has to leave it valid:
 * this one leaves its layers, the ones in between take its place, and it comes back in the space that they left.
 */
function reorder(document: SequenceDocument, subject: Subject & { id?: string }, row: Segment[], from: number, to: number): (Gesture & { start: number; beside: string }) | { why: string } {
  const segmentId = subject.id!
  const length = subject.end - subject.start
  const later = to > from
  const passed = later ? row.slice(from, to) : row.slice(to, from).reverse()
  const start = later ? passed.at(-1)!.endFrame - length : passed.at(-1)!.startFrame
  const entry = document.assembly!.segments.find(entry => entry.input.id === segmentId)!
  const layers = (['video', 'audio'] as const).flatMap(kind => entry[kind] ? [{ kind, ...entry[kind] }] : [])
  const steps: Operation[] = [
    ...layers.map(({ kind }): Operation => ({ op: 'route', segmentId, kind, trackId: null })),
    ...passed.map((segment): Operation => ({ op: 'move', segmentId: segment.id, atFrame: segment.startFrame + (later ? -length : length) })),
    { op: 'move', segmentId, atFrame: start },
    ...layers.flatMap(({ kind, trackId, fade }): Operation[] => [{ op: 'route', segmentId, kind, trackId },
      // Out of its layer it forgets how it appears and goes away.
      ...(fade ? [{ op: 'fade', segmentId, kind, inFrames: fade.inFrames, outFrames: fade.outFrames } as const] : [])]),
  ]
  if (steps.length > mostSteps) return { why: `São trechos demais para passar de uma vez: ${passed.length}. Leve este em duas vezes.` }
  if (collides(projectOperations(document, steps))) return { why: 'Outra camada usa este espaço, e os trechos ficariam um por cima do outro.' }
  const beside = row[to] ? `antes do ${pieceName(document, row[to].id)}` : 'no fim'
  return { name: `Mover · ${subject.called}`, steps, start, at: start, beside }
}

const collides = (document: SequenceDocument) => document.assembly!.tracks.some(track => {
  const mine = inTime(document).filter(segment => { const entry = document.assembly!.segments.find(entry => entry.input.id === segment.id); return entry?.[track.kind]?.trackId === track.id })
  return mine.some((segment, index) => index > 0 && segment.startFrame < mine[index - 1].endFrame)
})
