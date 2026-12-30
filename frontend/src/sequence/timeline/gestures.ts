import type { MusicBed } from '../../audio/sequence/sequenceMusic'
import { onGrid, projectOperations } from '../base/projectOperations.ts'
import { brollTrackId, mostOperations } from '../base/sequenceAssembly.ts'
import type { GraphicsItem, Operation, Segment, SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime.ts'

/**
 * What the person does on the timeline, as operations of clipforge.sequence-operations (docs/index.html#gestos-linha-do-tempo). Nothing here
 * knows the screen: the mouse, the keys, the bar and the menu ask for the same gesture and get the same operations.
 */
type Track = SequenceDocument['tracks'][number]
export type Edge = 'start' | 'end'
/**
 * `at`: where the video goes after it, in frames of the version that results. `warns`: what the person has to check after it, or why it stopped before
 * where the hand went. `draws`: the animation has to be drawn for its new size before this can be saved (useResizing.ts).
 */
export type Gesture = { name: string; steps: Operation[]; at?: number; warns?: string; draws?: boolean }
/** `why`, in words for the screen, when it cannot be done. */
export type Answer = Gesture | { why: string }
type Piece = Subject & { id: string }
export const refused = (answer: Answer): answer is { why: string } => 'why' in answer

/** What an item of the timeline is for a gesture. The picture and the sound of a piece are the same piece. */
export type Subject = { start: number; end: number; called: string } & (
  | { kind: 'segment' | 'title' | 'broll'; id: string }
  /** `frames`: how long the saved animation is. `samples`: how long the file of the music is, at 48 kHz. Absent while the screen has not read them. */
  | { kind: 'graphics'; id: string; frames?: number }
  | { kind: 'music'; id: string; samples?: number }
  | { kind: 'caption'; id: string; cue: string }
  | { kind: 'fixed'; why: string })

/** What the document does not have and a gesture needs: how long the animations are, by their revision, and the file of the music. */
export type Lengths = { animations?: ReadonlyMap<string, number>; music?: number }

/** The API takes this many in one version (SequenceAssemblyContract.cs). */
const mostSegments = 50
const short = (text: string) => { const line = text.replace(/\s+/g, ' ').trim(); return line.length > 32 ? `${line.slice(0, 31).trimEnd()}…` : line }
const pieceName = (document: SequenceDocument, id: string) => `trecho ${document.segments.findIndex(segment => segment.id === id) + 1}`
const inTime = (document: SequenceDocument) => [...document.segments].sort((a, b) => a.startFrame - b.startFrame)
const meets = (a: { start: number; end: number }, b: { start: number; end: number }) => a.start < b.end && b.start < a.end
const spanOf = ({ startFrame, endFrame }: { startFrame: number; endFrame: number }) => ({ start: startFrame, end: endFrame })

export function subjectOf(document: SequenceDocument, track: Track, item: TrackItem, lengths: Lengths = {}): Subject {
  const id = item.segmentId
  const { assembly, broll, graphics } = document
  if (track.id === brollTrackId) {
    const placed = broll?.items.find(entry => entry.id === id)
    return { kind: 'broll', id, start: item.start, end: item.end, called: `B-roll «${short(placed?.asset.credit.title ?? 'imagem')}»` }
  }
  if (track.kind === 'graphics') return { kind: 'graphics', id, frames: lengths.animations?.get(graphics?.items.find(entry => entry.id === id)?.animationRevisionId ?? ''),
    start: item.start, end: item.end, called: `animação${(graphics?.items.length ?? 0) > 1 ? ` ${graphics!.items.findIndex(entry => entry.id === id) + 1}` : ''}` }
  if (track.kind === 'music') return { kind: 'music', id: item.id, samples: lengths.music, start: item.start, end: item.end, called: 'música' }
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

/** A caption where it is in the version, with the ones that share its piece. `from` and `to` hold its words, also the frame that the next caption takes from what is seen. */
function captionOf(document: SequenceDocument, { id, cue, start, end }: Subject & { kind: 'caption' }) {
  const segment = document.segments.find(entry => entry.id === id)!
  const found = document.assembly?.segments.find(entry => entry.input.id === id)?.input.captions.find(entry => entry.id === cue)
  if (!found) return null
  const frame = (seconds: number, round: (frames: number) => number) => segment.startFrame + onGrid(seconds, round)
  const words = found.words?.length ? found.words : null
  const first = words?.reduce((one, other) => other.startSeconds < one.startSeconds ? other : one), last = words?.reduce((one, other) => other.endSeconds > one.endSeconds ? other : one)
  const spoken = first && last && { first: first.text, from: frame(first.startSeconds, Math.floor), last: last.text, to: frame(last.endSeconds, Math.ceil) }
  return { segment, text: found.text, from: start, to: Math.min(segment.endFrame, Math.max(end, frame(found.endSeconds, Math.ceil), spoken?.to ?? 0)), spoken,
    others: document.tracks.filter(track => track.kind === 'captions').flatMap(track => track.items).filter(item => item.segmentId === id && item.id.slice(item.id.indexOf(':caption:') + 9) !== cue) }
}

/** Samples of the file in a frame of the version. */
const frameSamples = 1600
const enteringAt = (music: MusicBed) => Math.round(music.fromSeconds * 48_000)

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
    case 'graphics': {
      const { fromFrame, toFrame } = document.graphics!.items.find(item => item.id === subject.id)!
      const others = document.graphics!.items.filter(item => item.id !== subject.id)
      return edge === 'start' ? [Math.max(0, start - fromFrame, ...others.filter(item => item.endFrame <= start).map(item => item.endFrame)), end - 1]
        // Without knowing how long the animation is, it only gets shorter.
        : [start + 1, Math.min(document.durationFrames, end + Math.max(0, (subject.frames ?? toFrame) - toFrame), ...others.filter(item => item.startFrame >= end).map(item => item.startFrame))]
    }
    case 'music': {
      const music = document.assembly!.music!
      if (subject.samples === undefined) return edge === 'start' ? [start, start] : [end, end]
      return edge === 'start' ? [Math.max(0, start - Math.floor(enteringAt(music) / frameSamples)), end - 1]
        : [start + 1, Math.max(end, music.loop ? document.durationFrames : Math.min(document.durationFrames, start + Math.floor((subject.samples - enteringAt(music)) / frameSamples)))]
    }
    case 'caption': {
      const caption = captionOf(document, subject)
      if (!caption) return [start, end]
      const { segment, spoken, others } = caption
      return edge === 'start' ? [Math.max(segment.startFrame, ...others.filter(item => item.end <= start).map(item => item.end)), Math.max(start, Math.min(end - 1, spoken?.from ?? end))]
        : [Math.min(end, Math.max(start + 1, spoken?.to ?? start)), Math.min(segment.endFrame, ...others.filter(item => item.start >= end).map(item => item.start))]
    }
    default: return edge === 'start' ? [start, start] : [end, end]
  }
}

const videoEnds = 'O vídeo termina aqui.', videoStarts = 'O vídeo começa aqui.'
/** Why an edge stops where it does, when the hand goes on: `frame` is the place, and `out` says that the hand was going away from the item. */
function edgeStop(document: SequenceDocument, subject: Subject, edge: Edge, frame: number, out: boolean): string {
  const starts = edge === 'start'
  if (subject.kind === 'caption') {
    const caption = captionOf(document, subject)
    if (!caption) return 'Para mudar o tempo desta legenda, use «Escrever ou corrigir».'
    const { segment, spoken } = caption
    if (!out) return spoken ? `A palavra «${short(starts ? spoken.first : spoken.last)}» ${starts ? 'começa' : 'termina'} aqui, e a legenda feita da fala não pode deixar palavra de fora.` : 'Não sobraria nada da legenda.'
    return frame === (starts ? segment.startFrame : segment.endFrame) ? `O trecho ${starts ? 'começa' : 'termina'} aqui, e a legenda não sai dele.` : `Outra legenda ${starts ? 'termina' : 'começa'} aqui, e as duas ficariam juntas na tela.`
  }
  const total = document.durationFrames
  if (subject.kind === 'music') {
    if (subject.samples === undefined) return 'Não deu para ler o tamanho do arquivo da música. Recarregue a página e tente de novo.'
    if (!out) return 'Não sobraria nada da música.'
    if (starts) return frame === 0 ? videoStarts : 'O arquivo da música começa aqui. Para ela começar antes no vídeo, arraste pelo meio.'
    return frame === total ? videoEnds : 'O arquivo da música acaba aqui. Para ir além, marque «Repetir a música se ela acabar antes» em «Música de fundo».'
  }
  if (subject.kind === 'graphics') {
    if (!out) return 'Não sobraria nada da animação.'
    if (frame === (starts ? 0 : total)) return starts ? videoStarts : videoEnds
    if (document.graphics!.items.some(item => item.id !== subject.id && (starts ? item.endFrame : item.startFrame) === frame)) return 'Há outra animação ao lado.'
    return !starts && subject.frames === undefined ? 'Não deu para ler o tamanho da animação gravada. Recarregue a página e tente de novo.' : `A animação gravada ${starts ? 'começa' : 'termina'} aqui.`
  }
  return ''
}

/**
 * Takes an edge to a frame of the version. Past where a piece ends, the recording around it comes back (docs/index.html#esticar-trecho): the pieces after it
 * move away, or with `keepsSpace` it only takes the free space.
 */
export function trim(document: SequenceDocument, subject: Subject, edge: Edge, to: number, keepsSpace = false): Answer {
  const { start, end, called } = subject
  if (subject.kind === 'fixed') return { why: subject.why }
  const [least, most] = edgeLimits(document, subject, edge, keepsSpace)
  const frame = Math.min(most, Math.max(least, to))
  const now = edge === 'start' ? start : end
  const stop = frame === to ? '' : edgeStop(document, subject, edge, frame, edge === 'start' ? to < frame : to > frame)
  if (frame === now) return { why: subject.kind === 'segment' ? stopped(document, subject, edge) : stop || (to === now ? still : 'Não dá para passar daqui.') }
  const out = edge === 'start' ? frame < start : frame > end
  if (subject.kind === 'segment' && out) return stretch(document, subject, edge, frame, keepsSpace)
  const ofItsOwn = subject.kind === 'caption' || subject.kind === 'music' || subject.kind === 'graphics'
  const name = `${out && ofItsOwn ? 'Esticar' : 'Aparar'} o ${edge === 'start' ? 'começo' : 'fim'} · ${called}`
  const [from, until] = edge === 'start' ? [frame, end] : [start, frame]
  if (subject.kind !== 'segment') {
    const warns = [stop, subject.kind === 'music' && edge === 'start' ? turnsElsewhere(document.assembly!.music!, subject.samples!, from) : ''].filter(text => text && text !== videoEnds && text !== videoStarts).join(' ')
    return { name, steps: placed(document, subject, from, until, edge), at: edge === 'start' ? from : until - 1, ...warns && { warns }, ...subject.kind === 'graphics' && { draws: true } }
  }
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
  const shorter = within(music, music.startFrame, end)
  if (music.endFrame === document.durationFrames && shorter.fadeInFrames === music.fadeInFrames && shorter.fadeOutFrames === music.fadeOutFrames) return gesture
  return { ...gesture, steps: [...steps, { op: 'put-music', ...shorter }] }
}

/** The music in another stretch of the video. Its entrance and exit get shorter when they do not fit. */
function within(music: MusicBed, startFrame: number, endFrame: number): MusicBed {
  const length = endFrame - startFrame
  const fadeInFrames = Math.min(length, music.fadeInFrames)
  return { ...music, startFrame, endFrame, fadeInFrames, fadeOutFrames: Math.min(length - fadeInFrames, music.fadeOutFrames) }
}

/** Where in the file the music enters when it begins at another frame and what is heard stays where it was. One that repeats is still in one of its turns. */
function enteringFrom(music: MusicBed, samples: number, startFrame: number) {
  const first = enteringAt(music), turn = samples - first
  const passed = (startFrame - music.startFrame) * frameSamples
  const at = first + (passed < turn ? passed : passed % turn)
  // The contract asks for a second before it repeats. With less than that, it is already the next turn.
  return music.loop && samples - at < 48_000 ? first : at
}

/** The contract keeps one point, where the music enters and where it comes back to. Past the first turn, what is heard changes, and the person has to know. */
const turnsElsewhere = (music: MusicBed, samples: number, startFrame: number) => {
  const at = enteringFrom(music, samples, startFrame)
  return music.loop && at !== enteringAt(music) && (music.endFrame - startFrame) * frameSamples > samples - at ? 'Quando a música repete, ela agora volta para este ponto, e não para o de antes. Escute a repetição.' : ''
}

/** The operation that puts something with a time of its own at another time, with all the rest that it had. `edge`: only that one moved, and what is inside stays where it was. */
function placed(document: SequenceDocument, subject: Subject, startFrame: number, endFrame: number, edge?: Edge): Operation[] {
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
    const { animationProjectId, animationRevisionId, opacity, ...item } = document.graphics!.items.find(entry => entry.id === subject.id)!
    const fromFrame = item.fromFrame + (edge === 'start' ? startFrame - item.startFrame : 0)
    return [{ op: 'put-graphics', id: subject.id, animationProjectId, animationRevisionId, fromFrame, toFrame: fromFrame + endFrame - startFrame, startFrame, ...(opacity !== undefined && { opacity }) }]
  }
  if (subject.kind === 'music') {
    const music = document.assembly!.music!
    // Five decimals tell every sample of the file apart, and are still a number that the panel can show.
    const fromSeconds = edge === 'start' ? Math.round(enteringFrom(music, subject.samples!, startFrame) / 48_000 * 1e5) / 1e5 : music.fromSeconds
    return [{ op: 'put-music', ...within(music, startFrame, endFrame), fromSeconds }]
  }
  if (subject.kind === 'caption') {
    const { segment, text, from, to } = captionOf(document, subject)!
    const by = edge ? 0 : startFrame - from
    return [{ op: 'put-caption', segmentId: subject.id, cueId: subject.cue, text, fromFrame: (edge === 'start' ? startFrame : from + by) - segment.startFrame, toFrame: (edge === 'end' ? endFrame : to + by) - segment.startFrame }]
  }
  return []
}

/** Where something of `length` frames fits, among others that it cannot be over: the free place nearest to `to`, starting from `first` to `last`. */
function nearestFree(to: number, length: number, others: { start: number; end: number }[], last: number, first = 0) {
  const inOrder = [...others].sort((a, b) => a.start - b.start)
  const places = [first, ...inOrder.map(item => item.end)].map((from, index) => [Math.max(first, from), Math.min(last, (inOrder[index]?.start ?? Infinity) - length)] as const).filter(([from, until]) => until >= from)
  const near = places.map(([from, until]) => Math.min(until, Math.max(from, to)))
  return near.length ? near.reduce((best, now) => Math.abs(now - to) < Math.abs(best - to) ? now : best) : null
}

const still = 'Está no mesmo lugar.'
/** Whether the answer only says that nothing changed, which nobody has to be told. */
export const isStill = (answer: Answer) => refused(answer) && answer.why === still

/** The last frame where something may begin. Music that goes to the end of the video goes on to the end, and gets shorter. */
export const lastStart = ({ durationFrames }: SequenceDocument, { kind, start, end }: Subject) => Math.max(0, durationFrames - (kind === 'music' && end === durationFrames ? 1 : end - start))

/** Carries a caption inside its piece. The words that it is made of may not be left out, so one of them has only the room that it has around the speech. */
function moveCaption(document: SequenceDocument, subject: Subject & { kind: 'caption' }, wanted: number): Moved {
  const caption = captionOf(document, subject)
  if (!caption) return { why: edgeStop(document, subject, 'start', subject.start, true) }
  const { segment, spoken, others, from, to } = caption
  const length = to - from
  const [first, last] = [Math.max(segment.startFrame, (spoken?.to ?? 0) - length), Math.min(segment.endFrame - length, spoken?.from ?? Infinity)]
  const start = nearestFree(wanted, subject.end - from, others, last, first)
  if (start === null || (start === subject.start && wanted === start)) return { why: still }
  const why = start === wanted ? '' : spoken && (wanted < first || wanted > last) ? 'A legenda feita da fala não pode deixar palavra de fora: ela só anda até onde as palavras dela cabem.'
    : wanted < segment.startFrame || wanted > segment.endFrame - length ? 'A legenda não sai do trecho dela.' : 'Outra legenda está neste lugar, e as duas ficariam juntas na tela.'
  if (start === subject.start) return { why }
  return { name: `Mover · ${subject.called}`, start, end: start + subject.end - subject.start, at: start, steps: placed(document, subject, start, start + length), ...why && { warns: why } }
}

type Moved = (Gesture & { start: number; end?: number; beside?: string }) | { why: string }
/**
 * Takes something to a frame. Over another piece it changes the order, and everything settles; in a free place it stays there. `start` of the
 * answer is where it ends up, and `end` too when it did not only change places. `beside`: what it is now next to, for who is dragging.
 */
export function move(document: SequenceDocument, subject: Subject, to: number): Moved {
  const length = subject.end - subject.start
  const total = document.durationFrames
  if (subject.kind === 'fixed') return { why: subject.why }
  const name = `Mover · ${subject.called}`
  const wanted = Math.min(lastStart(document, subject), Math.max(0, to))
  if (subject.kind === 'caption') return moveCaption(document, subject, wanted)
  if (subject.kind === 'music') {
    const end = Math.min(total, wanted + length)
    return wanted === subject.start ? { why: still } : { name, start: wanted, end, at: wanted, steps: placed(document, subject, wanted, end) }
  }
  if (subject.kind !== 'segment') {
    const others = subject.kind === 'title' ? [] : (subject.kind === 'broll' ? document.broll!.items : document.graphics!.items).filter(item => item.id !== subject.id).map(spanOf)
    const start = nearestFree(wanted, length, others, total - length)
    return start === null || start === subject.start ? { why: still } : { name, start, at: start, steps: placed(document, subject, start, start + length) }
  }
  const row = rowOf(document, subject.id)
  const free = !row.some(segment => meets(spanOf(segment), { start: wanted, end: wanted + length }))
  if (free) return wanted === subject.start ? { why: still } : { name, start: wanted, at: wanted, steps: [{ op: 'move', segmentId: subject.id, atFrame: wanted }] }
  // The edge that goes ahead says it: past the middle of a neighbour, this one takes its place. A long piece passes a short one as easily.
  const place0 = row.filter(segment => segment.startFrame < subject.start).length
  const half = (segment: Segment) => (segment.startFrame + segment.endFrame) / 2
  const place = wanted > subject.start ? place0 + row.slice(place0).filter(segment => half(segment) < wanted + length).length
    : row.slice(0, place0).filter(segment => half(segment) <= wanted).length
  if (place === place0) {
    // Not enough to pass the neighbour: it leans on it.
    const start = nearestFree(wanted, length, [row[place - 1], row[place]].filter(segment => segment !== undefined).map(spanOf), total - length)
    return start === null || start === subject.start || row.some(segment => meets(spanOf(segment), { start, end: start + length })) ? { why: still }
      : { name, start, at: start, steps: [{ op: 'move', segmentId: subject.id, atFrame: start }] }
  }
  return reorder(document, subject, row, place0, place)
}

/** So many places earlier or later: among the pieces, a change of order; for the rest, `by` frames each. */
export function step(document: SequenceDocument, subject: Subject | null, way: number, by: number): Moved {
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
  if (steps.length > mostOperations) return { why: `São trechos demais para passar de uma vez: ${passed.length}. Leve este em duas vezes.` }
  if (collides(projectOperations(document, steps))) return { why: 'Outra camada usa este espaço, e os trechos ficariam um por cima do outro.' }
  const beside = row[to] ? `antes do ${pieceName(document, row[to].id)}` : 'no fim'
  return { name: `Mover · ${subject.called}`, steps, start, at: start, beside }
}

const collides = (document: SequenceDocument) => document.assembly!.tracks.some(track => {
  const mine = inTime(document).filter(segment => { const entry = document.assembly!.segments.find(entry => entry.input.id === segment.id); return entry?.[track.kind]?.trackId === track.id })
  return mine.some((segment, index) => index > 0 && segment.startFrame < mine[index - 1].endFrame)
})

/** What an animation is when its new size did not go in. */
export const stays = 'A animação ficou do tamanho que estava.'
const same = (one: GraphicsItem, other: GraphicsItem) => one.animationRevisionId === other.animationRevisionId && one.animationProjectId === other.animationProjectId &&
  one.fromFrame === other.fromFrame && one.toFrame === other.toFrame && one.startFrame === other.startFrame && (one.opacity ?? 1) === (other.opacity ?? 1)

/** Why an animation that got ready does not go into the version as it is now, or nothing. The person went on working meanwhile. */
export function overtaken(document: SequenceDocument, { before, step }: { before: GraphicsItem; step: Extract<Operation, { op: 'put-graphics' }> }) {
  const now = document.graphics?.items.find(item => item.id === step.id)
  if (!now) return 'A animação saiu do vídeo enquanto o tamanho novo era preparado, e nada foi gravado.'
  if (!same(now, before)) return 'A animação mudou enquanto o tamanho novo era preparado. Ficou como você deixou por último.'
  const end = step.startFrame + step.toFrame - step.fromFrame
  if (end > document.durationFrames || document.graphics!.items.some(item => item.id !== step.id && item.startFrame < end && step.startFrame < item.endFrame))
    return `O tamanho novo não cabe mais no vídeo como ele está agora. ${stays}`
  return ''
}
