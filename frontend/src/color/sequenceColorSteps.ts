import { fetchPicture, isUncut } from './sequenceColorApi'
import { gradeParts, gradeText, layerTitle, partClock } from './sequenceColor'
import type { ColorCapabilities, Grade } from './sequenceColor'
import { stepsOf } from './sequenceColorLive'
import type { TableKeeper } from './colorTables'
import { isOfOneFrame, tableGrade } from './sequenceColorMask'
import type { StageMask, StageStep, StageTable } from './sequenceColorStage'

/** The moment that a colour is made for: the clock of its keys, and the frame of the sequence. `moving`: the video plays, and a mask of one frame alone would be of another. */
export type GradeMoment = { clock: number; frame: number; moving: boolean }
export type GradeTools = {
  known: ColorCapabilities; keep: TableKeeper
  maskOf: (colour: Grade, layer: string, frame: number, clock: number, signal: AbortSignal) => Promise<StageMask>
}
export type GradeSteps = {
  tables: (StageTable | StageStep)[]; effects: string[]
  /** A smaller conversion came first, because the hand still moves. */
  draft: boolean
  /** The layers that are out of the picture while it moves, and whether one waits for the person to be cut out. */
  hidden: string[]; uncut: boolean
}

/** What the card needs to draw one colour, for the area of the colour and for the stage of the edited video. `whole`: no draft. */
export async function gradeSteps(text: string | null, { clock, frame, moving }: GradeMoment, signal: AbortSignal, whole: boolean, { known, keep, maskOf }: GradeTools): Promise<GradeSteps> {
  if (text === null) return { tables: [], effects: [], draft: false, hidden: [], uncut: false }
  let draft = false
  const colour = JSON.parse(text) as Grade
  const tables = await Promise.all(gradeParts(tableGrade(colour), known).map(part => {
    // The area and the edited video write the same colour in ways of their own, and its table is one.
    const [words, at] = [gradeText(part)!, partClock(part, clock)]
    // A conversion takes tenths of a second: first a smaller one, which follows the hand, and the whole one as soon as the hand stops.
    if (whole || keep.has(words, at) || !part.layers.some(layer => known.types[layer.type]?.first)) return keep.get(words, at, signal)
    draft = true
    return keep.draft(words, at, signal)
  }))
  // Only the masks that the server says it mixes: a layer that changes nothing yet has none to wait for.
  const masks = new Map<string, StageMask | null>()
  const [hidden, waiting]: string[][] = [[], []]
  await Promise.all(tables.flatMap(part => part[0]?.steps?.steps ?? []).map(async ({ layer: id }) => {
    const layer = id && colour.layers.find(item => item.id === id)
    if (!layer || !layer.mask) return
    if (moving && isOfOneFrame(layer.mask)) { masks.set(layer.id, null); hidden.push(layerTitle(layer)); return }
    try { masks.set(layer.id, await maskOf(colour, layer.id, frame, clock, signal)) } catch (error) {
      if (!isUncut(error)) throw error
      masks.set(layer.id, null)
      waiting.push(layer.id)
    }
  }))
  return { tables: tables.flatMap(part => stepsOf(part, masks)), effects: tables.flat().flatMap(({ effects = [] }) => effects), draft, hidden, uncut: waiting.length > 0 }
}

/** The picture of the mask of a layer at a frame. `place`: the address of the colour of the segment. */
export async function readMask(place: string, layer: string, frame: number, clock: number, body: string, signal: AbortSignal): Promise<StageMask> {
  const image = await createImageBitmap(await fetchPicture(`${place}/mask?frame=${frame}&layer=${encodeURIComponent(layer)}&clock=${clock}`, signal, body), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
  return { image, width: image.width, height: image.height }
}
