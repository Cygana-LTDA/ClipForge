import type { Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { clamp, gradeText, isTouched, layerTitle } from './sequenceColor.ts'
import type { RequestError } from '../shared/projectMedia'
import type { ColorLayer, Grade } from './sequenceColor'
import type { MaskPart } from './sequenceColorMask'

/**
 * What the screen asks of the automatic colour and what it does with the answer (docs/index.html#cor-automatico). The server measures and proposes; nothing
 * here is applied before the person accepts, and what is accepted is an ordinary layer.
 */

/** A rectangle on one frame of the sequence, in parts of the picture from 0 to 1. It is worth only on that frame. */
export type Region = { frame: number; x: number; y: number; width: number; height: number }
export type Subject = 'same-thing' | 'same-person' | 'different-people'
/** The same thing in the shot of reference and in the one that changes. */
export type Pair = { name: string; subject: Subject; reference: Region; shot: Region }
/** What was marked in one segment, for the white and for the skin. */
export type Marks = { neutral?: Region; skin?: Region }
export type Task = 'auto' | 'match' | 'skin'

export type ProposedControl = { name: string; value: number; reason: string; confidence: number }
type Difference = { before: number; after: number }
export type Conversion = { hint: { type: 'hdr' | 'log'; reason: string } | null; layers: ColorLayer[] }
export type ColorProposal = {
  segmentId: string; status: 'proposed' | 'nothing' | 'not-comparable' | 'needs-conversion' | 'failed'; problem: string | null
  /** The problem as data. */
  refusal?: RequestError['refusal']
  layers: { layer: ColorLayer; controls: ProposedControl[] }[]
  grade: Grade | null; confidence: number; notes: string[]
  regions: { name: string; subject: string; before: number[]; after: number[]; reference?: number[]; difference?: Difference }[]
  difference?: Difference; conversion?: Conversion
}
/** An answer with the colour it was measured on. `grade`: with the proposal in its place, and with what the person changed in it; null when there is nothing to accept. */
export type Found = { answer: ColorProposal; grade: Grade | null; basis: string; reference: string }

// ---- Marks ---------------------------------------------------------------------------------------------------------------

/** One in a hundred of the side: smaller than this there is hardly a pixel to measure. */
export const LEAST = .01
const round = (value: number) => Math.round(value * 1e4) / 1e4
type Box = Omit<Region, 'frame'>
type Point = { x: number; y: number }

/** The rectangle between two corners, in any order, inside the picture and never too small. */
export function between(one: Point, two: Point): Box {
  const side = (a: number, b: number): [number, number] => {
    const [from, to] = [clamp(Math.min(a, b), 0, 1 - LEAST), clamp(Math.max(a, b), LEAST, 1)]
    const start = round(from)
    return [start, round(Math.min(1 - start, Math.max(LEAST, to - from)))]
  }
  const [[x, width], [y, height]] = [side(one.x, two.x), side(one.y, two.y)]
  return { x, y, width, height }
}
/** The same rectangle in another place, stopped by the sides of the picture. */
export const moved = <T extends Box>(box: T, x: number, y: number): T => ({ ...box, x: round(clamp(x, 0, 1 - box.width)), y: round(clamp(y, 0, 1 - box.height)) })
export const holds = ({ x, y, width, height }: Box, at: Point) => at.x >= x && at.x <= x + width && at.y >= y && at.y <= y + height

export const subjectNames: Record<Subject, { name: string; about: string }> = {
  'same-thing': { name: 'É a mesma coisa', about: 'parede, roupa, produto, cartão' },
  'same-person': { name: 'É a pele da mesma pessoa', about: 'testa ou bochecha, sem sombra dura nem brilho' },
  'different-people': { name: 'São pessoas diferentes', about: 'a pele fica fora da conta, para ninguém mudar de tom até parecer outro' },
}
/** The first name that no other pair has. */
export function pairName(subject: Subject, taken: readonly string[]): string {
  const base = subject === 'same-thing' ? 'Marca' : 'Pele'
  let count = 1
  while (taken.includes(`${base} ${count}`)) count++
  return `${base} ${count}`
}
export const MOST_PAIRS = 8

// ---- The requests --------------------------------------------------------------------------------------------------------

/** The colour as it is now, saved or not. Without layers it says that there is none, which is not the same as leaving it out. */
const sent = (grade: Grade): Grade => ({ ...grade, layers: grade.layers.filter(isTouched) })
/** As it goes to be measured: the notes of the answer call a layer by its name or, without one, by its id, which nobody sees in the panel. */
const named = (grade: Grade): Grade => { const { layers, ...rest } = sent(grade); return { ...rest, layers: layers.map(layer => (layer.name ? layer : { ...layer, name: layerTitle(layer).slice(0, 60).trim() })) } }
const given = (marks: Marks = {}) => ({ ...(marks.neutral && { neutral: marks.neutral }), ...(marks.skin && { skin: marks.skin }) })

export type Shot = { segmentId: string; grade: Grade }
export const autoBody = ({ segmentId, grade }: Shot, marks?: Marks) => ({ segments: [{ segmentId, grade: named(grade), ...given(marks) }] })
/** A shot of another project goes by its saved version, whose colour the server reads there. `notLog`: the person said that a recording which looks like Log is not. */
type AwayShot = { segmentId: string; projectId: string; revisionId: string; notLog?: boolean }
const from = (shot: Shot | AwayShot) => ('grade' in shot ? { segmentId: shot.segmentId, grade: named(shot.grade) }
  : { projectId: shot.projectId, revisionId: shot.revisionId, segmentId: shot.segmentId, ...(shot.notLog && { notLog: true }) })
export const matchBody = (reference: Shot | AwayShot, { segmentId, grade }: Shot, regions: readonly Pair[]) =>
  ({ reference: from(reference), segments: [{ segmentId, grade: named(grade), ...(regions.length > 0 && { regions }) }] })
/** `face`: the window that keeps the change on a face. Without one it goes to the person, cut out of the background. */
export const skinBody = ({ segmentId, grade }: Shot, marks: Marks, reference?: (Shot | AwayShot) & { skin: Region }, face?: MaskPart) =>
  ({ segmentId, grade: named(grade), ...given(marks), ...(face ? { person: false, face } : { person: true }), ...(reference && { reference: { ...from(reference), skin: reference.skin } }) })

/** Why a segment cannot be measured, or null. The three old controls and the layers do not go together. */
export function measureRefusal(document: SequenceDocument, segmentId: string, old: boolean): string | null {
  const entry = document.assembly?.segments.find(item => item.input.id === segmentId)
  if (entry && !entry.video) return 'não tem imagem'
  return old ? 'usa brilho, contraste ou saturação antigos: abra a cor dele e passe para o ajuste novo' : null
}

// ---- The answer ----------------------------------------------------------------------------------------------------------

const layerNames: Record<string, string> = { auto: 'Correção automática', igualar: 'Igualada à referência', 'branco-da-pele': 'Branco pela pele', pele: 'Só a pele' }

/** The grade of the answer with my own layers as they were written here, and the new one with a name that a person reads. */
export function adopt(mine: Grade, { grade, layers }: Pick<ColorProposal, 'grade' | 'layers'>): Grade | null {
  if (!grade) return null
  const fresh = new Set(layers.map(({ layer }) => layer.id))
  return { ...mine, layers: grade.layers.map(layer => {
    const own = mine.layers.find(({ id }) => id === layer.id)
    if (own && !fresh.has(layer.id)) return own
    // The name in the answer is the title that went with the request, and not one that somebody gave.
    const { enabled: _, strength: __, name: ___, ...rest } = layer
    const name = own?.name ?? layerNames[layer.id]
    return { ...rest, ...(name && { name }) }
  }) }
}

export const foundOn = (answer: ColorProposal, mine: Grade, reference?: Grade): Found =>
  ({ answer, grade: answer.status === 'proposed' ? adopt(mine, answer) : null, basis: basisOf(mine), reference: reference ? basisOf(reference) : '' })
/** The colour that a measure saw. When it is another one, the numbers are no longer about this picture. */
export const basisOf = (grade: Grade) => gradeText(sent(grade))!

/** The layers that the person can accept, and that can still be changed before. */
export const acceptable = ({ answer, grade }: Found): ColorLayer[] => answer.layers.flatMap(({ layer }) => grade?.layers.filter(({ id }) => id === layer.id) ?? [])
/** True when a number is no longer the one that was proposed. A turn of the hue is a curve, and its number is not among the values. */
export const wasChanged = (found: Found) => found.answer.layers.some(({ layer, controls }) => acceptable(found).some(now => now.id === layer.id &&
  controls.some(({ name, value }) => layer.values?.[name] !== undefined && now.values?.[name] !== value)))

export const statusNames: Record<ColorProposal['status'], string> = {
  proposed: 'Proposta pronta', nothing: 'Nada a mudar', 'not-comparable': 'Não dá para comparar', 'needs-conversion': 'Falta converter', failed: 'Não deu para medir',
}
export function confidenceText(value: number): string {
  return `Confiança ${value >= .7 ? 'alta' : value >= .45 ? 'média' : 'baixa'} (${Math.round(100 * value)}%)`
}
const tenth = (value: number) => Math.round(10 * value)
export const tenths = (value: number) => (tenth(value) / 10).toFixed(1).replace('.', ',')
/** What an eye sees side by side is about 2. A tenth is the least that is written, so less than it is not a change. */
export function differenceText({ before, after }: Difference): { text: string; worse: boolean } {
  const worse = tenth(after) > tenth(before)
  return { text: `diferença de ${tenths(before)} para ${tenths(after)}: ${worse ? 'piorou' : tenth(after) < tenth(before) ? 'mais parecida' : 'igual'}`, worse }
}

// ---- What goes to the other segments ----------------------------------------------------------------------------------------

/** What the panel keeps for undo: the colour of the segment that is open and the ones that other segments received here and still have to be saved. */
export type PanelColors = { own: Grade; others: Record<string, Grade> }
export const panelText = ({ own, others }: PanelColors) => JSON.stringify({ own, others })
/** The batch as it will be when these colours are saved, for whoever asks what a segment has. */
export const withOthers = (batch: Operation[], others: Record<string, Grade>, operation: (id: string, grade: Grade) => Operation): Operation[] =>
  (Object.keys(others).length ? [...batch, ...Object.entries(others).map(([id, grade]) => operation(id, grade))] : batch)
