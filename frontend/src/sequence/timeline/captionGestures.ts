import { cueOfItem } from '../base/captionItems.ts'
import { onGrid } from '../base/projectOperations.ts'
import type { Operation, SequenceDocument } from '../base/sequenceAssembly'
import type { Edge, Moved, Subject } from './gestures'
import { nearestFree, short, still } from './places.ts'

/** The time of a caption, which never leaves its piece, is never over another one and never leaves out a word that it is made of. */
type Caption = Subject & { kind: 'caption' }

/** A caption where it is in the version, with the ones that share its piece. `from` and `to` hold its words, also the frame that the next caption takes from what is seen. */
function captionOf(document: SequenceDocument, { id, cue, start, end }: Caption) {
  const segment = document.segments.find(entry => entry.id === id)!
  const found = document.assembly?.segments.find(entry => entry.input.id === id)?.input.captions.find(entry => entry.id === cue)
  if (!found) return null
  const frame = (seconds: number, round: (frames: number) => number) => segment.startFrame + onGrid(seconds, round)
  const words = found.words?.length ? found.words : null
  const first = words?.reduce((one, other) => other.startSeconds < one.startSeconds ? other : one), last = words?.reduce((one, other) => other.endSeconds > one.endSeconds ? other : one)
  const spoken = first && last && { first: first.text, from: frame(first.startSeconds, Math.floor), last: last.text, to: frame(last.endSeconds, Math.ceil) }
  return { segment, text: found.text, from: start, to: Math.min(segment.endFrame, Math.max(end, frame(found.endSeconds, Math.ceil), spoken?.to ?? 0)), spoken,
    others: document.tracks.filter(track => track.kind === 'captions').flatMap(track => track.items).filter(item => item.segmentId === id && cueOfItem(item.id) !== cue) }
}

export function captionLimits(document: SequenceDocument, subject: Caption, edge: Edge): [number, number] {
  const { start, end } = subject
  const caption = captionOf(document, subject)
  if (!caption) return [start, end]
  const { segment, spoken, others } = caption
  return edge === 'start' ? [Math.max(segment.startFrame, ...others.filter(item => item.end <= start).map(item => item.end)), Math.max(start, Math.min(end - 1, spoken?.from ?? end))]
    : [Math.min(end, Math.max(start + 1, spoken?.to ?? start)), Math.min(segment.endFrame, ...others.filter(item => item.start >= end).map(item => item.start))]
}

const unread = 'Para mudar o tempo desta legenda, use «Escrever ou corrigir».'
/** Why an edge stops at `frame`, as in `edgeStop` (gestures.ts). */
export function captionStop(document: SequenceDocument, subject: Caption, edge: Edge, frame: number, out: boolean) {
  const starts = edge === 'start'
  const caption = captionOf(document, subject)
  if (!caption) return unread
  const { segment, spoken } = caption
  if (!out) return spoken ? `A palavra «${short(starts ? spoken.first : spoken.last)}» ${starts ? 'começa' : 'termina'} aqui, e a legenda feita da fala não pode deixar palavra de fora.` : 'Não sobraria nada da legenda.'
  return frame === (starts ? segment.startFrame : segment.endFrame) ? `O trecho ${starts ? 'começa' : 'termina'} aqui, e a legenda não sai dele.` : `Outra legenda ${starts ? 'termina' : 'começa'} aqui, e as duas ficariam juntas na tela.`
}

export function putCaption(document: SequenceDocument, subject: Caption, startFrame: number, endFrame: number, edge?: Edge): Operation {
  const { segment, text, from, to } = captionOf(document, subject)!
  const by = edge ? 0 : startFrame - from
  return { op: 'put-caption', segmentId: subject.id, cueId: subject.cue, text, fromFrame: (edge === 'start' ? startFrame : from + by) - segment.startFrame, toFrame: (edge === 'end' ? endFrame : to + by) - segment.startFrame }
}

/** Carries a caption inside its piece. The words that it is made of may not be left out, so one of them has only the room that it has around the speech. */
export function moveCaption(document: SequenceDocument, subject: Caption, wanted: number): Moved {
  const caption = captionOf(document, subject)
  if (!caption) return { why: unread }
  const { segment, spoken, others, from, to } = caption
  const length = to - from
  const [first, last] = [Math.max(segment.startFrame, (spoken?.to ?? 0) - length), Math.min(segment.endFrame - length, spoken?.from ?? Infinity)]
  const start = nearestFree(wanted, subject.end - from, others, last, first)
  if (start === null || (start === subject.start && wanted === start)) return { why: still }
  const why = start === wanted ? '' : spoken && (wanted < first || wanted > last) ? 'A legenda feita da fala não pode deixar palavra de fora: ela só anda até onde as palavras dela cabem.'
    : wanted < segment.startFrame || wanted > segment.endFrame - length ? 'A legenda não sai do trecho dela.' : 'Outra legenda está neste lugar, e as duas ficariam juntas na tela.'
  if (start === subject.start) return { why }
  return { name: `Mover · ${subject.called}`, start, end: start + subject.end - subject.start, at: start, steps: [putCaption(document, subject, start, start + length)], ...why && { warns: why } }
}
