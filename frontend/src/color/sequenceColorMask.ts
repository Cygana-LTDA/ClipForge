import type { FinishKey, FinishKeys, FinishParameter, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { clamp, layerId, setValue, tidy, toggleMoving, valueAt } from './sequenceColor.ts'
import type { ColorLayer, Grade } from './sequenceColor'

/**
 * Where in the picture a layer acts (docs/index.html#cor-mascaras), as the screen edits it. The server draws every mask; the only shape computed here is the
 * outline that the hand holds.
 */
export type MaskPoint = { x: number; y: number }
export type MaskGap = { startFrame: number; endFrame: number; reason: string }
export type MaskPart = {
  id: string; type: string; combine?: string; invert?: boolean; strength?: number
  values?: Record<string, number>; keys?: FinishKeys; points?: MaskPoint[]
  /** Where nobody saw the face that the window follows. It only warns. */
  unseen?: MaskGap[]
}
export type ColorMask = { parts: MaskPart[]; invert?: boolean }
export type MaskKind = { values: Record<string, FinishParameter>; keys: boolean; points: { min: number; max: number } | null }
export type MaskCapabilities = { maxParts: number; combine: string[]; strength: FinishParameter; maxKeys: number; maxMovingFrames: number; types: Record<string, MaskKind> }

export const maskNames: Record<string, { name: string; english: string; about: string }> = {
  ellipse: { name: 'Janela redonda', english: 'Circle', about: 'Para um rosto ou um objeto. Pode seguir um rosto.' },
  rectangle: { name: 'Janela reta', english: 'Square', about: 'Para uma placa, uma tela ou uma parede.' },
  polygon: { name: 'Janela de pontos', english: 'Polygon', about: 'Você põe cada canto onde quiser.' },
  gradient: { name: 'Passagem suave', english: 'Gradient', about: 'De um lado age inteira e do outro, nada. Para céu ou chão.' },
  range: { name: 'Faixa de cor', english: 'Qualifier', about: 'Uma roupa ou um objeto de cor própria: aponte a cor na imagem.' },
  person: { name: 'Pessoa recortada', english: 'Person Mask', about: 'Quem aparece na gravação, sem o fundo.' },
}
export const combineNames: Record<string, string> = { add: 'Somar: vale também aqui', subtract: 'Tirar: aqui não vale', intersect: 'Cruzar: só onde as duas valem' }
export const maskControlNames: Record<string, string> = {
  x: 'Centro, da esquerda', y: 'Centro, do alto', width: 'Largura', height: 'Altura', rotation: 'Giro', feather: 'Suavidade da borda',
  hueStart: 'Cor: começo', hueEnd: 'Cor: fim', hueSoftness: 'Cor: suavidade', saturationStart: 'Intensidade: mínimo', saturationEnd: 'Intensidade: máximo', saturationSoftness: 'Intensidade: suavidade',
  lumaStart: 'Brilho: mínimo', lumaEnd: 'Brilho: máximo', lumaSoftness: 'Brilho: suavidade', clean: 'Limpar pontos soltos', blur: 'Suavizar a borda', strength: 'Força desta parte',
}
/** Parts of a side or of a scale are read as percentages. */
export const maskScale = ({ unit }: FinishParameter) => (['fraction', 'side', 'chroma', 'lightness', 'factor'].includes(unit) ? 100 : 1)

export const partTitle = (mask: ColorMask, part: MaskPart) => {
  const same = mask.parts.filter(({ type }) => type === part.type)
  return (maskNames[part.type]?.name ?? part.type) + (same.length > 1 ? ` ${same.indexOf(part) + 1}` : '')
}

// ---- How long the cut-out takes ---------------------------------------------------------------------------------------------

const BLOCK_SECONDS = 10
/** How many blocks of the recording the person is cut out in for this segment, as `PersonCut.Files` counts them: by the time of the recording, with the second before. */
export function personBlocks(document: Pick<SequenceDocument, 'tracks' | 'source'>, segmentId: string): number {
  const blocks = new Set<string>()
  for (const { source } of document.tracks.filter(({ kind }) => kind === 'video').flatMap(({ items }) => items).filter(item => item.segmentId === segmentId)) {
    const base = source && document.source?.streams.find(({ index }) => index === source.streamIndex)?.timeBase
    if (!base) continue
    const block = (pts: number) => Math.floor(Math.max(0, pts * base.numerator / base.denominator) / BLOCK_SECONDS)
    for (let at = block(source.startPts - base.denominator / base.numerator); at <= block(source.endPts - 1); at++) blocks.add(`${source.streamIndex} ${at}`)
  }
  return Math.max(1, blocks.size)
}
/** Measured on this machine: from 25 to 60 seconds for each block of a recording of 30 frames per second. Every frame of the recording is cut out, and one of 60 takes twice that. */
export function personTime(blocks: number, fps?: number): string {
  // Without the number of the recording, both ends are said.
  const [least, most] = [25 * blocks * Math.max(fps ?? 30, 1) / 30, 60 * blocks * Math.max(fps ?? 60, 1) / 30]
  if (most <= 60) return `de ${Math.ceil(least / 5) * 5} a ${Math.ceil(most / 5) * 5} segundos`
  const [from, to] = [Math.max(1, Math.round(least / 60)), Math.ceil(most / 60)]
  return from === to ? `cerca de ${to} minutos` : `de ${from} a ${to} minutos`
}

// ---- The document ----------------------------------------------------------------------------------------------------------

export const isWindow = ({ type }: MaskPart, known: MaskCapabilities) => Boolean(known.types[type]?.keys)
const number = (part: MaskPart, name: string) => part.values?.[name] ?? 0
/** The mask needs a picture of its own. A range that is neither cleaned nor softened goes inside the table of the layer. */
export const isPlaced = (mask: ColorMask) => !mask.parts.every(part => part.type === 'range' && !number(part, 'clean') && !number(part, 'blur'))
export const usesPerson = (mask?: ColorMask) => Boolean(mask?.parts.some(({ type, strength }) => type === 'person' && strength !== 0))
const readsColour = (mask: ColorMask) => mask.parts.some(({ type }) => type === 'range')
const moves = (mask: ColorMask) => mask.parts.some(({ keys }) => Object.values(keys ?? {}).some(points => points.some(({ value }) => value !== points[0].value)))
/** The picture of the mask is another one at each frame, so it cannot follow a video that plays. */
export const isOfOneFrame = (mask: ColorMask) => moves(mask) || readsColour(mask) || usesPerson(mask)

export function newPart(type: string, mask: ColorMask | undefined): MaskPart {
  const id = layerId(maskNames[type]?.name ?? type, mask?.parts.map(part => part.id) ?? [])
  return type === 'polygon' ? { id, type, values: { width: .4, height: .4 }, points: [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: 1 }, { x: 0, y: 1 }] } : { id, type }
}
/** The first part begins the mask, so it has nothing to join. Without parts there is no mask. */
export function putParts(layer: ColorLayer, parts: readonly MaskPart[]): ColorLayer {
  const { mask, ...rest } = layer
  if (!parts.length) return rest
  const [{ combine: _, ...first }, ...others] = parts
  return { ...rest, mask: { ...mask, parts: [first, ...others] } }
}
export const addPart = (layer: ColorLayer, part: MaskPart): ColorLayer => putParts(layer, [...layer.mask?.parts ?? [], part])
export const removePart = (layer: ColorLayer, id: string): ColorLayer => putParts(layer, layer.mask?.parts.filter(part => part.id !== id) ?? [])
export const changePart = (layer: ColorLayer, id: string, change: (part: MaskPart) => MaskPart): ColorLayer =>
  (layer.mask ? { ...layer, mask: { ...layer.mask, parts: layer.mask.parts.map(part => (part.id === id ? change(part) : part)) } } : layer)
/** Off is not written, so that a mask that was turned over and back has the same bytes. */
export function invertPart(part: MaskPart, on: boolean): MaskPart {
  const next = { ...part, invert: true }
  if (!on) delete (next as MaskPart).invert
  return next
}
export const invertMask = ({ mask, ...layer }: ColorLayer, on: boolean): ColorLayer => {
  if (!mask) return layer
  return { ...layer, mask: { parts: mask.parts, ...(on && { invert: true }) } }
}

/** A part has values, keys and strength as a layer has, and the controls are the same ones. */
export const asLayer = (part: MaskPart) => part as ColorLayer
export const fromLayer = (layer: ColorLayer) => layer as MaskPart
export const setNumbers = (part: MaskPart, numbers: Record<string, number>, { values }: MaskKind, clock: number): MaskPart =>
  fromLayer(Object.entries(numbers).reduce((layer, [name, value]) => setValue(layer, name, value, values[name], clock), asLayer(part)))

/** The same mask whatever wrote it. The server says the defaults, and the order of the fields is of whoever wrote. */
export const plainMask = (mask?: ColorMask | null): ColorMask | undefined => mask ? {
  parts: mask.parts.map(({ id, type, combine, invert, strength, values, keys, points, unseen }) => JSON.parse(JSON.stringify({ id, type, combine: combine === 'add' ? undefined : combine,
    invert: invert || undefined, strength: strength === 1 ? undefined : strength, values: values && Object.keys(values).length ? sorted(values) : undefined, keys: keys && Object.keys(keys).length ? sorted(keys) : undefined,
    points: points ?? undefined, unseen: unseen?.length ? unseen : undefined })) as MaskPart),
  ...(mask.invert && { invert: true }),
} : undefined
const sorted = <T>(group: Record<string, T>) => Object.fromEntries(Object.entries(group).sort(([one], [two]) => (one < two ? -1 : 1)))

/** The keys and the warnings on another clock. */
export const shiftMask = (mask: ColorMask, by: number): ColorMask => ({ ...mask, parts: mask.parts.map(part => ({ ...part,
  ...(part.keys && { keys: Object.fromEntries(Object.entries(part.keys).map(([name, points]) => [name, points.map(point => ({ ...point, frame: point.frame + by }))])) }),
  ...(part.unseen && { unseen: part.unseen.map(gap => ({ ...gap, startFrame: gap.startFrame + by, endFrame: gap.endFrame + by })) }) })) })
/** For another segment: where a face was not seen here says nothing of there. */
export const withoutGaps = (grade: Grade): Grade => ({ ...grade, layers: grade.layers.map(layer => (layer.mask?.parts.some(({ unseen }) => unseen)
  ? { ...layer, mask: { ...layer.mask, parts: layer.mask.parts.map(part => { const next = { ...part }; delete next.unseen; return next }) } } : layer)) })

/** The layers whose mask is a place, and not only a colour: what goes along with them to another segment may not fall where it should. */
export const placedLayers = (grade: Grade | null): ColorLayer[] => grade?.layers.filter(({ mask }) => mask && isPlaced(mask)) ?? []

// ---- The live picture --------------------------------------------------------------------------------------------------------

const PLACE: ColorMask = { parts: [{ id: 'lugar', type: 'ellipse' }] }
/** The grade whose tables are asked for: they are the same ones wherever a window is, and it moves many times a second. */
export const tableGrade = (grade: Grade): Grade => ({ ...grade, layers: grade.layers.map(layer => (layer.mask && isPlaced(layer.mask) ? { ...layer, mask: PLACE } : layer)) })

/** What to ask for the picture of the mask of a layer, and what makes it another picture. */
export function maskAsk(grade: Grade, id: string, frame: number, clock: number): { body: string; key: string } | null {
  const at = grade.layers.findIndex(layer => layer.id === id)
  const layer = grade.layers[at]
  if (!layer?.mask) return null
  const { grain: _, ...plain } = grade
  const body: Grade = { ...plain, layers: grade.layers.slice(0, at + 1) }
  const reads = readsColour(layer.mask)
  // A range reads the picture that arrives at the layer. The halation divides the list by what each layer does, and then the layer itself counts too.
  const seen = reads ? grade.halation ? body : { ...body, layers: [...grade.layers.slice(0, at), { id, type: layer.type, input: layer.input }] } : null
  return { body: JSON.stringify(body), key: JSON.stringify([id, layer.mask, seen, reads || usesPerson(layer.mask) ? [frame, clock] : moves(layer.mask) ? clock : null]) }
}
/** Why the browser cannot join the layers by itself, or null: with the halation, a range reads a light that only the server spreads. */
export const needsServer = (grade: Grade | null): string | null => (grade?.halation && grade.halation.enabled !== false && grade.layers.some(({ mask, enabled }) => mask && enabled !== false && readsColour(mask))
  ? 'Com o halo ligado, a faixa de cor lê a imagem já com o brilho, e quem faz essa imagem é o programa do computador.' : null)
/** What can be seen before the person is cut out. */
export const withoutPerson = (grade: Grade): Grade => ({ ...grade, layers: grade.layers.map(layer => (usesPerson(layer.mask) ? { ...layer, enabled: false } : layer)) })

// ---- The window in the hand ----------------------------------------------------------------------------------------------------

export type Size = { width: number; height: number }
/** Everything in pixels of the picture, where a circle is a circle: `half` is from the centre to the side, and `edge` half of the soft passage. */
export type Held = { x: number; y: number; halfX: number; halfY: number; turn: number; edge: number }
export function heldAt(part: MaskPart, { values }: MaskKind, clock: number, { width, height }: Size): Held {
  const value = (name: string) => (values[name] ? valueAt(asLayer(part), name, values[name], clock) : 0)
  return { x: value('x') * width, y: value('y') * height, halfX: value('width') * width / 2, halfY: value('height') * height / 2, turn: value('rotation') * Math.PI / 180, edge: value('feather') * Math.min(width, height) / 2 }
}
/** From the window to the picture, and back. A positive turn is clockwise. */
export const outOf = ({ x, y, turn }: Held, across: number, down: number): MaskPoint => ({ x: x + across * Math.cos(turn) - down * Math.sin(turn), y: y + across * Math.sin(turn) + down * Math.cos(turn) })
export function into({ x, y, turn }: Held, at: MaskPoint): { across: number; down: number } {
  const [dx, dy] = [at.x - x, at.y - y]
  return { across: dx * Math.cos(turn) + dy * Math.sin(turn), down: dy * Math.cos(turn) - dx * Math.sin(turn) }
}
/** The outline as the points of a closed line, `grow` pixels farther out, or closer with a negative one. */
export function outlineOf(part: MaskPart, held: Held, grow = 0): MaskPoint[] {
  const { halfX, halfY } = held
  if (part.type === 'polygon') return part.points!.map(point => outOf(held, (2 * point.x - 1) * halfX, (2 * point.y - 1) * halfY))
  if (part.type === 'ellipse') {
    // The soft edge of an ellipse is another one of the same shape.
    const scale = Math.max(0, 1 + grow / Math.min(halfX, halfY))
    return Array.from({ length: 72 }, (_, index) => index * Math.PI / 36).map(angle => outOf(held, scale * halfX * Math.cos(angle), scale * halfY * Math.sin(angle)))
  }
  const [x, y] = [Math.max(0, halfX + grow), Math.max(0, halfY + grow)]
  return [[-x, -y], [x, -y], [x, y], [-x, y]].map(([across, down]) => outOf(held, across, down))
}
/** The numbers of a window drawn from one point to the other. In a gradient, from where the effect is whole to where it is gone. */
export function drawn(type: string, from: MaskPoint, to: MaskPoint, { width, height }: Size): Record<string, number> {
  const [dx, dy] = [from.x - to.x, from.y - to.y]
  const middle = { x: (from.x + to.x) / 2 / width, y: (from.y + to.y) / 2 / height }
  if (type === 'gradient') return { ...middle, rotation: tidy(Math.atan2(dx, -dy) * 180 / Math.PI), feather: Math.hypot(dx, dy) / Math.min(width, height) }
  return { ...middle, width: Math.max(.01, Math.abs(dx) / width), height: Math.max(.01, Math.abs(dy) / height), rotation: 0 }
}
/** A corner taken to a point: the centre stays, and both sides go along. */
export function sized(held: Held, at: MaskPoint, { width, height }: Size): Record<string, number> {
  const { across, down } = into(held, at)
  return { width: 2 * Math.abs(across) / width, height: 2 * Math.abs(down) / height }
}
/** The turn that points at a place: straight up is zero. */
export const turned = (held: Held, at: MaskPoint) => Math.atan2(at.x - held.x, held.y - at.y) * 180 / Math.PI
export const movePoint = (part: MaskPart, index: number, held: Held, at: MaskPoint): MaskPart => {
  const { across, down } = into(held, at)
  const place = { x: tidy(clamp((across / held.halfX + 1) / 2, -1, 2)), y: tidy(clamp((down / held.halfY + 1) / 2, -1, 2)) }
  return { ...part, points: part.points!.map((point, position) => (position === index ? place : point)) }
}
/** One more corner in the middle of the longest side. */
export function splitSide(part: MaskPart): MaskPart {
  const points = part.points!
  const long = (index: number) => { const [from, to] = [points[index], points[(index + 1) % points.length]]; return Math.hypot(to.x - from.x, to.y - from.y) }
  const at = points.reduce((best, _, index) => (long(index) > long(best) ? index : best), 0)
  const next = points[(at + 1) % points.length]
  return { ...part, points: [...points.slice(0, at + 1), { x: tidy((points[at].x + next.x) / 2), y: tidy((points[at].y + next.y) / 2) }, ...points.slice(at + 1)] }
}

// ---- The window along the time ---------------------------------------------------------------------------------------------------

const PATH = ['x', 'y', 'width', 'height', 'rotation'] as const
export const isMovingWindow = (part: MaskPart) => Object.keys(part.keys ?? {}).length > 0
/** Starts or stops the place, the size and the turn together: they are one movement for who drags. The soft edge has a button of its own. */
export function togglePath(part: MaskPart, { values }: MaskKind, clock: number): MaskPart {
  const on = PATH.some(name => part.keys?.[name])
  return fromLayer(PATH.filter(name => values[name] && Boolean(part.keys?.[name]) === on).reduce((layer, name) => toggleMoving(layer, name, values[name], clock), asLayer(part)))
}
/** The frames where some value has a key. A face that was followed has dozens in each one. */
export const keyFrames = (part: MaskPart): number[] => [...new Set(Object.values(part.keys ?? {}).flatMap(points => points.map(({ frame }) => frame)))].sort((a, b) => a - b)
/** Takes the keys of a frame away. The last one of a value is what it is worth, and stays. */
export const dropKeys = (part: MaskPart, frame: number): MaskPart => ({ ...part, keys: Object.fromEntries(Object.entries(part.keys ?? {})
  .map(([name, points]): [string, FinishKey[]] => [name, points.length > 1 ? points.filter(point => point.frame !== frame) : points])) })

const gapReasons: Record<string, string> = { 'more-than-one': 'apareceu mais de um rosto', 'fast-move': 'o rosto se moveu rápido demais' }
export const gapReason = (reason: string) => gapReasons[reason] ?? 'o rosto não apareceu'

/** What following a face answers (docs/index.html#cor-mascaras). Nothing is applied by itself. */
export type FollowReport = { startFrame: number; endFrame: number; observations: number; seen: number; part?: MaskPart; reason?: string; message?: string; cuts: number[] }
/** The window that was there keeps its edge and the way it joins the others; its place comes from the face. */
export const followed = (part: MaskPart, { keys, values, unseen }: MaskPart): MaskPart => {
  const { keys: _, unseen: __, values: before, ...rest } = part
  const feather = before?.feather ?? values?.feather
  const still = Object.fromEntries(Object.entries(values ?? {}).filter(([name]) => name !== 'feather'))
  return { ...rest, values: { ...still, ...(feather !== undefined && { feather }) }, keys, ...(unseen?.length && { unseen }) }
}
/** `skin`: asked from the form of the skin, where there is no window in the hand. */
export function followProblem({ reason, message }: FollowReport, skin = false): string {
  if (reason === 'too-many-losses') return `O rosto some e volta vezes demais neste trecho para uma janela só. ${skin ? 'Feche esta proposta e divida o trecho, ou escolha «Na pessoa inteira».' : 'Divida o trecho e siga o rosto em cada parte, ou mova a janela à mão com quadros-chave.'}`
  if (skin && (reason === 'more-than-one' || reason === 'no-face')) return `${reason === 'no-face' ? 'O programa não achou o rosto sozinho.' : 'Há mais de um rosto neste trecho.'} Feche esta proposta, ponha uma janela redonda no rosto certo, siga o rosto dela e depois escolha essa janela aqui.`
  return { 'more-than-one': 'Há mais de um rosto neste trecho. Vá ao primeiro quadro, ponha a janela no rosto certo e use «Seguir o rosto desta janela».',
    'no-face': 'O rosto aparece em menos de um terço do trecho. Ponha a janela nele e use «Seguir o rosto desta janela», ou mova a janela à mão com quadros-chave.',
    'internal-cut': 'A gravação muda de cena dentro do trecho. Divida o trecho nesse ponto e siga o rosto em cada parte.' }[reason ?? ''] ?? message ?? 'Não deu para seguir o rosto.'
}
/** The window at a frame as the rectangle that marks a face, inside the picture. */
export function regionOf(held: Held, { width, height }: Size) {
  const side = (centre: number, half: number, whole: number): [number, number] => { const from = clamp((centre - half) / whole, 0, .99); return [tidy(from), tidy(clamp((centre + half) / whole, from + .01, 1) - from)] }
  const [[x, w], [y, h]] = [side(held.x, held.halfX, width), side(held.y, held.halfY, height)]
  return { x, y, width: Math.min(w, 1 - x), height: Math.min(h, 1 - y) }
}
