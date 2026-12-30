import type { AssemblyEntry, FinishKey, FinishKeys, FinishParameter, Operation, SequenceDocument, VideoFinish } from '../sequence/base/sequenceAssembly'
import { currentFinish } from '../sequence/base/sequenceFinishForm.ts'
import type { CurrentFinish } from '../sequence/base/sequenceFinishForm'
import { plainMask, shiftMask, withoutGaps } from './sequenceColorMask.ts'
import type { ColorMask, MaskCapabilities } from './sequenceColorMask'
import { sampleKeys } from '../sequence/base/sequenceEasing.ts'

/**
 * The document `clipforge.grade` as the screen edits it (docs/index.html#cor-tela). Names, limits and defaults come from the
 * capabilities of the API, and no colour is computed here: the server makes the table and the picture goes through it.
 */
export type ColorPoint = { x: number; y: number }
export type ColorLayer = {
  id: string; type: string
  /** What the person calls it. Without one, the screen makes a title from the id. */
  name?: string
  enabled?: boolean; strength?: number
  values?: Record<string, number>; curves?: Record<string, ColorPoint[]>; options?: Record<string, string>
  grids?: Record<string, number[][]>; keys?: FinishKeys; mask?: ColorMask; blend?: string; input?: string
  /** The formulas of this layer, when they are not the ones of the grade. */
  mathVersion?: number
}
/** Halation or grain. Off is not the same as absent: a segment without grain also refuses the one of the sequence. */
export type ColorEffect = { enabled?: boolean; values?: Record<string, number> }
export type EffectName = 'halation' | 'grain'
export type Grade = { version: number; mathVersion: number; layers: ColorLayer[] } & Partial<Record<EffectName, ColorEffect>>

export type ColorCurveSpec = {
  minX: number; maxX: number; minY: number; maxY: number
  /** The height that changes nothing; null on the diagonal. */
  neutral: number | null
  ends: 'extend' | 'hold' | 'around'; minGap: number; unitX: string; unitY: string
  /** The formulas that last changed what this curve draws. Absent, the first ones. */
  mathVersion?: number
}
export type ColorGridSpec = { rows: number; columns: number; default: number; min: number; max: number; unit: string }
export type ColorLayerType = {
  values: Record<string, FinishParameter>; curves: Record<string, ColorCurveSpec>
  options: Record<string, { choices: string[] | null }>; grids: Record<string, ColorGridSpec>
  /** A conversion of the recording, which comes before the other layers. */
  first: boolean; takesStrength: boolean
}
export type ColorCapabilities = {
  version: number; mathVersion: number; maxLayers: number; maxLayerName: number; maxCurvePoints: number; maxKeys: number
  strength: FinishParameter; blends: string[]; inputs: string[]; types: Record<string, ColorLayerType>
  /** Absent in an API that has none. */
  masks?: MaskCapabilities
} & Partial<Record<EffectName, { values: Record<string, FinishParameter> }>>

/** The correction itself. The other types are styles, conversions and imported tables. */
export const ADJUST = 'adjust'
export const STRENGTH = 'strength'

// ---- Names -------------------------------------------------------------------------------------------------------------

/** What a person reads: what it does, in simple words. `english` is the name that other editors use, which only goes small beside it. */
export const layerTypeNames: Record<string, { name: string; english: string; about: string }> = {
  adjust: { name: 'Correção', english: 'Primary', about: 'Luz, branco, tintas, curvas e quantidade de cor.' },
  'split-toning': { name: 'Claro e escuro tingidos', english: 'Split Toning', about: 'Uma cor nas partes escuras e outra nas claras.' },
  'teal-orange': { name: 'Azul e laranja', english: 'Teal and Orange', about: 'Pele quente e fundo azulado.' },
  'bleach-bypass': { name: 'Contraste duro', english: 'Bleach Bypass', about: 'Muito contraste e pouca cor.' },
  sepia: { name: 'Foto antiga', english: 'Sepia', about: 'A imagem inteira num tom marrom.' },
  duotone: { name: 'Duas cores', english: 'Duotone', about: 'Só duas cores: uma no escuro e outra no claro.' },
  'color-isolation': { name: 'Uma cor só', english: 'Color Isolation', about: 'Uma cor fica, e o resto vai para o preto e branco.' },
  'film-fade': { name: 'Filme desbotado', english: 'Film Fade', about: 'Pretos e brancos suaves, como filme velho.' },
  cinematic: { name: 'Cinema', english: 'Cinematic Grading', about: 'Contraste suave, escuro frio e claro quente.' },
  'film-emulation': { name: 'Película', english: 'Film Emulation', about: 'Cores de filme revelado, sem imitar marca.' },
  'color-warper': { name: 'Trocar uma cor', english: 'Color Warper', about: 'Arraste uma cor para mudar o tom e a força dela.' },
  hdr: { name: 'Conversão da gravação', english: 'Tone Mapping', about: 'Passa uma gravação HDR para vídeo comum.' },
  log: { name: 'Conversão da gravação', english: 'Color Space Transform', about: 'Passa a imagem cinzenta da câmera (Log) para vídeo comum.' },
  lut: { name: 'Arquivo de cor', english: 'LUT', about: 'Uma cor feita em outro programa.' },
}
/** The names from before 30/12/2026. The id of a layer is made of the name of its type, and the ones that were saved with these are still of a type and not of a person. */
const formerNames: Record<string, string> = {
  'split-toning': 'Sombras e luzes tingidas', 'teal-orange': 'Azul-esverdeado e laranja', 'bleach-bypass': 'Prata retida', sepia: 'Sépia', cinematic: 'Contraste de cinema', 'film-emulation': 'Inspirado em película',
  'color-warper': 'Malha de cor', hdr: 'HDR para vídeo comum', log: 'Log para vídeo comum', lut: 'LUT importada',
}
export const typeName = (type: string) => layerTypeNames[type]?.name ?? type

/** The name of a control and, after it, the one that other editors use, when there is one worth saying. */
const controlNames: Record<string, [name: string, technical?: string]> = {
  exposure: ['Luz', 'Exposição'], temperature: ['Quente ou frio', 'Temperatura'], tint: ['Verde ou rosa', 'Matiz do branco'],
  contrast: ['Contraste'], contrastPivot: ['Brilho que o contraste não muda', 'Pivot'], highlights: ['Partes claras', 'Altas-luzes'], shadows: ['Partes escuras', 'Sombras'],
  whites: ['O branco', 'Whites'], blacks: ['O preto', 'Blacks'], saturation: ['Cor', 'Saturação'], vibrance: ['Avivar as cores fracas', 'Vibração'],
  skinProtection: ['Poupar a pele'], skinHue: ['Tom de pele a poupar'], skinWidth: ['Quantos tons de pele poupar'],
  shadowHue: ['Cor das partes escuras'], shadowAmount: ['Tinta nas partes escuras'], highlightHue: ['Cor das partes claras'], highlightAmount: ['Tinta nas partes claras'],
  balance: ['Mais para o escuro ou para o claro'], blending: ['Suavidade da passagem'], tealHue: ['Tom do azul'], orangeHue: ['Tom do laranja'], pull: ['Quanto puxa as cores'],
  silver: ['Dureza do contraste', 'Prata'], hue: ['Qual cor'], amount: ['Quantidade'], shadowSaturation: ['Força da cor no escuro'], shadowLight: ['Brilho do escuro'],
  highlightSaturation: ['Força da cor no claro'], highlightLight: ['Brilho do claro'], width: ['Quantos tons parecidos'], softness: ['Suavidade da borda'],
  rest: ['Cor que sobra no resto'], black: ['Quanto o preto clareia'], white: ['Até onde vai o branco'], shoulder: ['Suavidade das partes claras'], endsDesaturation: ['Menos cor no claro e no escuro'],
  crossover: ['Escuro frio e claro quente'], density: ['Peso das cores fortes'], peak: ['Brilho máximo da gravação', 'Pico'], highlightsStart: ['Onde começam as partes claras'],
  shadowsStart: ['Onde começam as partes escuras'], strength: ['Força'], style: ['Tipo'], soft: ['Suave'], classic: ['Clássico'], transfer: ['Tipo de HDR'], profile: ['Câmera e perfil'],
  levels: ['Níveis do arquivo'], full: ['Faixa cheia'], video: ['Faixa de vídeo'], role: ['Para que o arquivo serve'], technical: ['Converte a gravação', 'LUT técnica'], creative: ['Dá um estilo', 'LUT criativa'],
  'apple-log': ['Apple Log'], 'apple-log-2': ['Apple Log 2'], 's-log3': ['Sony S-Log3 com S-Gamut3'], 's-log3-cine': ['Sony S-Log3 com S-Gamut3.Cine'], 'v-log': ['Panasonic V-Log'],
  'c-log2': ['Canon Log 2'], 'c-log3': ['Canon Log 3'], 'd-log': ['DJI D-Log'], 'd-log-m': ['DJI D-Log M'], 'f-log2': ['Fujifilm F-Log2'], logc3: ['ARRI LogC3 (EI 800)'], logc4: ['ARRI LogC4'],
  'bmd-film-gen5': ['Blackmagic Film Gen 5'],
  expects: ['A cor que ele espera'], produces: ['A cor que ele entrega'], table: ['Identidade do arquivo'], bt709: ['Cor comum', 'BT.709'], unknown: ['Não sei'], hlg: ['HDR', 'HLG'], pq: ['HDR', 'PQ'],
  lift: ['Tinta do escuro', 'Lift'], gamma: ['Tinta do meio', 'Gamma'], gain: ['Tinta do claro', 'Gain'], offset: ['Tinta em tudo', 'Offset'],
}
const channels: Record<string, string> = { Red: 'vermelho', Green: 'verde', Blue: 'azul' }
export function controlName(name: string): string {
  if (controlNames[name]) return controlNames[name][0]
  const [, wheel, channel] = /^([a-z]+)(Red|Green|Blue)$/.exec(name) ?? []
  return wheel && controlNames[wheel] ? `${controlNames[wheel][0]}, ${channels[channel]}` : name
}
export const technicalName = (name: string) => controlNames[name]?.[1]
/** For a list, where nothing can be written small. */
export const choiceName = (name: string) => { const technical = technicalName(name); return controlName(name) + (technical ? ` · ${technical}` : '') }

const units: Record<string, string> = { stops: '', deg: '°', nits: 'nits' }
export const unitName = (unit: string) => units[unit] ?? ''

export const blendNames: Record<string, string> = {
  normal: 'No lugar do que estava · Normal', multiply: 'Escurecer · Multiply', screen: 'Clarear · Screen', overlay: 'Mais contraste · Overlay', 'soft-light': 'Contraste leve · Soft Light',
  color: 'Só a cor · Color', luminosity: 'Só o brilho · Luminosity',
}
export const curveChoices: Record<string, { name: string; technical: string; x: string; y: string }> = {
  master: { name: 'Luz e contraste', technical: 'RGB', x: 'Antes', y: 'Depois' }, red: { name: 'Só o vermelho', technical: 'Red', x: 'Antes', y: 'Depois' },
  green: { name: 'Só o verde', technical: 'Green', x: 'Antes', y: 'Depois' }, blue: { name: 'Só o azul', technical: 'Blue', x: 'Antes', y: 'Depois' },
  luma: { name: 'Só a luz, sem mudar a cor', technical: 'Luma', x: 'Antes', y: 'Depois' },
  hueHue: { name: 'Trocar o tom de uma cor', technical: 'Hue vs. Hue', x: 'Cor', y: 'Giro' },
  hueSaturation: { name: 'Mais ou menos força numa cor', technical: 'Hue vs. Saturation', x: 'Cor', y: 'Força' },
  hueLuma: { name: 'Clarear ou escurecer uma cor', technical: 'Hue vs. Luma', x: 'Cor', y: 'Brilho' },
  lumaSaturation: { name: 'Mais ou menos cor no claro e no escuro', technical: 'Luma vs. Saturation', x: 'Brilho', y: 'Força da cor' },
  saturationSaturation: { name: 'Mais ou menos cor nas cores fortes', technical: 'Saturation vs. Saturation', x: 'Força atual', y: 'Força da cor' },
}
/** The curves that change one colour and leave the others. */
export const isOfOneColour = (curve: string) => curve.startsWith('hue')

/** The controls of a correction by what the person wants to do. A control of the API that is in no group still shows, at the end. */
export const adjustGroups = {
  simple: ['exposure', 'contrast', 'saturation', 'temperature'],
  light: ['tint', 'highlights', 'shadows', 'whites', 'blacks', 'contrastPivot'],
  skin: ['vibrance', 'skinProtection', 'skinHue', 'skinWidth'],
} as const
export const wheels = ['lift', 'gamma', 'gain', 'offset'] as const
export const wheelChannels = ['Red', 'Green', 'Blue'] as const
const grouped = new Set<string>([...Object.values(adjustGroups).flat(), ...wheels, ...wheels.flatMap(wheel => wheelChannels.map(channel => wheel + channel))])
export const ungrouped = (type: ColorLayerType) => Object.keys(type.values).filter(name => !grouped.has(name))

// ---- Numbers ----------------------------------------------------------------------------------------------------------

/** One press of an arrow: a round number near one two-hundredth of the range. */
export function stepOf({ min, max }: { min: number; max: number }): number {
  const raw = (max - min) / 200
  const power = 10 ** Math.floor(Math.log10(raw) + 1e-9)
  const lead = raw / power
  return Number((power * (lead < 1.5 ? 1 : lead < 3.5 ? 2 : lead < 7.5 ? 5 : 10)).toPrecision(1))
}
export const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))
/** Four decimals are finer than any level of the picture, and the document stays readable. */
export const tidy = (value: number) => Number(value.toFixed(4)) + 0
export const written = (value: number) => String(tidy(value)).replace('.', ',')

// ---- Layers -----------------------------------------------------------------------------------------------------------

export const emptyGrade = ({ version, mathVersion }: ColorCapabilities): Grade => ({ version, mathVersion, layers: [] })
export const isOn = (layer: ColorLayer) => layer.enabled !== false

/** The id takes letters, numbers, hyphen and underscore, and stays the same while the layer lives: the name of the person is another field. */
export function layerId(text: string, taken: readonly string[]): string {
  const base = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9_]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60) || 'camada'
  let id = base
  for (let copy = 2; taken.includes(id); copy++) id = `${base}-${copy}`
  return id
}
/** How the id of a layer that came with a style begins. */
export const BROUGHT = 'estilo-'
/** The id has no accents; a layer nobody named takes them back from the name of its type. */
export function layerTitle({ id, type, name }: ColorLayer): string {
  if (name) return name
  const own = id.startsWith(BROUGHT) ? id.slice(BROUGHT.length) : id
  const [, base, copy] = /^(.*?)(?:-(\d+))?$/.exec(own)!
  if (base === layerId(typeName(type), []) || (formerNames[type] && base === layerId(formerNames[type], []))) return typeName(type) + (copy ? ` ${copy}` : '')
  const text = own.replace(/[-_]+/g, ' ').trim()
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export const newLayer = (type: string, grade: Grade): ColorLayer => ({ id: layerId(typeName(type), grade.layers.map(layer => layer.id)), type })

/** As it was typed, without the blanks at the ends. Nothing, or the title the layer has by itself, takes the name away. */
export function nameLayer(layer: ColorLayer, text: string, most: number): ColorLayer {
  const { name: _, ...plain } = layer
  const name = text.replace(/\s+/g, ' ').trim().slice(0, most).trim()
  return name && name !== layerTitle(plain) ? { ...plain, name } : plain
}
/** Layers from elsewhere, with ids that do not repeat the ones that are here. */
export function freshIds(layers: readonly ColorLayer[], grade: Grade): ColorLayer[] {
  const taken = grade.layers.map(layer => layer.id)
  return layers.map(layer => {
    const id = taken.includes(layer.id) ? layerId(layer.id.replace(/-\d+$/, ''), taken) : layer.id
    taken.push(id)
    return { ...structuredClone(layer), id }
  })
}

/** What turns the recording into ordinary colour: a formula of this program, or an imported table whose maker says so. */
export const isConversion = (layer: ColorLayer, { types }: ColorCapabilities) => Boolean(types[layer.type]?.first) || (layer.type === 'lut' && layer.options?.role === 'technical')

/** A formula goes after the other formulas, a technical table right after them, and everything else on top of the list. */
export function addLayer(grade: Grade, layer: ColorLayer, known: ColorCapabilities): Grade {
  const at = isConversion(layer, known) ? grade.layers.filter(item => known.types[item.type]?.first).length : grade.layers.length
  return { ...grade, layers: [...grade.layers.slice(0, at), layer, ...grade.layers.slice(at)] }
}

/** The grade with these conversions in the place of the ones it had. */
export function convertGrade(grade: Grade, conversions: readonly ColorLayer[], known: ColorCapabilities): Grade {
  const rest = { ...grade, layers: grade.layers.filter(layer => !isConversion(layer, known)) }
  return { ...rest, layers: [...freshIds(conversions, rest), ...rest.layers] }
}

/**
 * The parts whose tables are asked for apart. The one of a conversion has 26 MB and takes tenths of a second, and stands still while the hand moves the
 * other layers. The server also divides here when the colour moves along the time (docs/index.html#cor-previa).
 */
export function gradeParts(grade: Grade, known: ColorCapabilities): Grade[] {
  const first = grade.layers.filter(layer => known.types[layer.type]?.first)
  const rest = grade.layers.filter(layer => !known.types[layer.type]?.first)
  // A technical table after a formula of Log would be taken for the first of the picture, and the first one also puts the matrix right.
  if (!first.length || !rest.length || rest.some(layer => isConversion(layer, known))) return [grade]
  // The halation is of the second: it comes after the conversion, and the server may refuse it because of the layers there.
  const { halation: _, grain: __, ...colours } = grade
  return [{ ...colours, layers: first }, { ...grade, layers: rest }]
}
/** The frame only matters to a grade that moves: without keys, or with keys that all say the same, one table serves the whole video. */
export const partClock = (grade: Grade, clock: number) =>
  (grade.layers.some(layer => Object.values(layer.keys ?? {}).some(points => points.some(point => point.value !== points[0].value))) ? clock : 0)

/** Null where the layer cannot go: past an end, or between a conversion and what comes after it. */
export function moveLayer(grade: Grade, id: string, by: -1 | 1, { types }: ColorCapabilities): Grade | null {
  const from = grade.layers.findIndex(layer => layer.id === id)
  const to = from + by
  if (from < 0 || !grade.layers[to] || Boolean(types[grade.layers[from].type]?.first) !== Boolean(types[grade.layers[to].type]?.first)) return null
  const layers = [...grade.layers]
  ;[layers[from], layers[to]] = [layers[to], layers[from]]
  return { ...grade, layers }
}

export function duplicateLayer(grade: Grade, id: string): Grade {
  const at = grade.layers.findIndex(layer => layer.id === id)
  if (at < 0) return grade
  const [copy] = freshIds([grade.layers[at]], grade)
  if (copy.name) {
    const base = copy.name.replace(/ \d+$/, '')
    let count = 2
    while (grade.layers.some(layer => layer.name === `${base} ${count}`)) count++
    copy.name = `${base.slice(0, 56).trim()} ${count}`
  }
  return { ...grade, layers: [...grade.layers.slice(0, at + 1), copy, ...grade.layers.slice(at + 1)] }
}

export const removeLayer = (grade: Grade, id: string): Grade => ({ ...grade, layers: grade.layers.filter(layer => layer.id !== id) })
export const changeLayer = (grade: Grade, id: string, change: (layer: ColorLayer) => ColorLayer): Grade =>
  ({ ...grade, layers: grade.layers.map(layer => (layer.id === id ? change(layer) : layer)) })

const without = <T>(group: Record<string, T> | undefined, name: string): Record<string, T> | undefined => {
  const rest = Object.fromEntries(Object.entries(group ?? {}).filter(([key]) => key !== name))
  return Object.keys(rest).length ? rest : undefined
}
/** Writes a group back, or leaves it out of the document when nothing is left in it. */
const put = <K extends keyof ColorLayer>(layer: ColorLayer, key: K, group: ColorLayer[K] | undefined): ColorLayer => {
  const next = { ...layer, [key]: group }
  if (group === undefined) delete next[key]
  return next
}

/** A layer nobody touched: the one the area opens with is not a change by itself. */
const untouched = (layer: ColorLayer) => layer.type === ADJUST && Object.keys(layer).every(key => key === 'id' || key === 'type')
export const isTouched = (layer: ColorLayer) => !untouched(layer)
/**
 * The same text for the same colour. The server writes the fields in an order of its own and says the defaults, and neither is a change that the person made.
 */
export function gradeText(grade: Grade | null): string | null {
  const plain = ({ id, type, name, enabled, strength, values, curves, options, grids, keys, mask, blend, input, mathVersion }: ColorLayer): ColorLayer =>
    JSON.parse(JSON.stringify({ id, type, name, enabled: enabled === false ? false : undefined, strength: strength === 1 ? undefined : strength, values, curves, options, grids, keys, mask: plainMask(mask), blend, input, mathVersion },
      (_, value: unknown) => value ?? undefined)) as ColorLayer
  const effect = (item?: ColorEffect | null) => (item ? { enabled: item.enabled !== false, values: Object.fromEntries(Object.entries(item.values ?? {}).sort(([one], [two]) => (one < two ? -1 : 1))) } : undefined)
  return grade && JSON.stringify({ version: grade.version, mathVersion: grade.mathVersion, layers: grade.layers.map(plain), halation: effect(grade.halation), grain: effect(grade.grain) })
}
/** What is written in the segment. Null takes the colour away. */
export const gradeToSave = (grade: Grade): Grade | null => (!grade.layers.every(untouched) ? grade : hasEffects(grade) ? { ...grade, layers: [] } : null)

// ---- Halation and grain --------------------------------------------------------------------------------------------------

export const hasEffects = (grade: Grade) => Boolean(grade.halation || grade.grain)
export const isOnEffect = (grade: Grade, name: EffectName) => Boolean(grade[name]) && grade[name]!.enabled !== false
export function putEffect(grade: Grade, name: EffectName, effect: ColorEffect | undefined): Grade {
  const next = { ...grade, [name]: effect }
  if (!effect) delete next[name]
  return next
}

export const effectNames: Record<EffectName, { title: string; technical: string; short: string; about: string; controls: Record<string, string> }> = {
  halation: { title: 'Halo nas luzes', technical: 'Halation', short: 'halo ligado', about: 'Um brilho avermelhado em volta das luzes fortes, como no filme. Não alcança textos, gráficos nem B-roll.',
    controls: { [STRENGTH]: 'Força do halo', size: 'Largura do halo', threshold: 'A partir de que brilho', hue: 'Cor do halo', saturation: 'Quanta cor no halo' } },
  grain: { title: 'Grão de filme', technical: 'Film Grain', short: 'grão ligado', about: 'A textura do filme sobre a imagem. Não alcança textos, gráficos nem B-roll. O arquivo do vídeo fica maior.',
    controls: { amount: 'Quantidade de grão', size: 'Tamanho do grão', color: 'Cor no grão', shadows: 'Grão no escuro', midtones: 'Grão no meio', highlights: 'Grão no claro' } },
}
/** In the order of the names above; one that this screen does not know comes last. */
export function effectSpecs(known: ColorCapabilities, name: EffectName): Record<string, FinishParameter> {
  const { values } = known[name]!
  const order = [...Object.keys(effectNames[name].controls).filter(key => values[key]), ...Object.keys(values).filter(key => !effectNames[name].controls[key])]
  return Object.fromEntries(order.map(key => [key, { ...values[key], unit: values[key].unit === 'degrees' ? 'deg' : values[key].unit }]))
}
/** As the controls read it. In a layer, `strength` has a field of its own. */
export const effectLayer = (name: EffectName, { values: { [STRENGTH]: strength, ...values } = {} }: ColorEffect): ColorLayer => ({ id: name, type: name, values, ...(strength !== undefined && { strength }) })
export function effectFrom({ values, strength }: ColorLayer): ColorEffect {
  const all = { ...values, ...(strength !== undefined && { [STRENGTH]: strength }) }
  return { enabled: true, ...(Object.keys(all).length > 0 && { values: all }) }
}
/** What the live preview leaves out, of what the server said about the two colours. There is one grain only: the one of the segment, also when it is off. */
export function missingEffects(segment: Grade | null, ofSegment: readonly string[], ofSequence: readonly string[]): EffectName[] {
  const grain = segment?.grain ? ofSegment : [...ofSegment, ...ofSequence]
  return [...([...ofSegment, ...ofSequence].includes('halation') ? ['halation' as const] : []), ...(grain.includes('grain') ? ['grain' as const] : [])]
}

// ---- Values and keys ---------------------------------------------------------------------------------------------------

export const isMoving = (layer: ColorLayer, name: string) => Boolean(layer.keys?.[name])

/** The number of a control at a frame of the clock of the keys. */
export function valueAt(layer: ColorLayer, name: string, spec: FinishParameter, clock: number): number {
  const keys = layer.keys?.[name]
  if (keys) return tidy(sampleKeys(keys, clock))
  return (name === STRENGTH ? layer.strength : layer.values?.[name]) ?? spec.default
}

const stillValue = (layer: ColorLayer, name: string, value: number, spec: FinishParameter): ColorLayer => name === STRENGTH
  ? put(layer, 'strength', value === spec.default ? undefined : value)
  : put(layer, 'values', value === spec.default ? without(layer.values, name) : { ...layer.values, [name]: value })

export function placeKey(points: readonly FinishKey[], frame: number, value: number): FinishKey[] {
  const before = points.findLast(point => point.frame <= frame)
  return [...points.filter(point => point.frame !== frame), { frame, value, curve: before?.curve ?? 'linear' }].sort((a, b) => a.frame - b.frame)
}

/** A control that moves gets its key at this frame; one that stands still, its number. The default of the type is left out. */
export function setValue(layer: ColorLayer, name: string, value: number, spec: FinishParameter, clock: number): ColorLayer {
  const number = tidy(clamp(value, spec.min, spec.max))
  const keys = layer.keys?.[name]
  return keys ? put(layer, 'keys', { ...layer.keys, [name]: placeKey(keys, clock, number) }) : stillValue(layer, name, number, spec)
}

/** Back to the default, with its animation gone. */
export const resetValue = (layer: ColorLayer, name: string, spec: FinishParameter): ColorLayer =>
  stillValue(put(layer, 'keys', without(layer.keys, name)), name, spec.default, spec)

/** Starts the animation of a control with the number it has now, or stops it there. */
export function toggleMoving(layer: ColorLayer, name: string, spec: FinishParameter, clock: number): ColorLayer {
  const value = valueAt(layer, name, spec, clock)
  if (isMoving(layer, name)) return stillValue(put(layer, 'keys', without(layer.keys, name)), name, value, spec)
  return put(stillValue(layer, name, spec.default, spec), 'keys', { ...layer.keys, [name]: [{ frame: clock, value, curve: 'linear' }] })
}

/** Without points the control stops moving and keeps the number of the last one. */
export function setKeys(layer: ColorLayer, name: string, points: FinishKey[], spec: FinishParameter): ColorLayer {
  if (points.length) return put(layer, 'keys', { ...layer.keys, [name]: [...points].sort((a, b) => a.frame - b.frame) })
  return stillValue(put(layer, 'keys', without(layer.keys, name)), name, layer.keys?.[name]?.at(-1)?.value ?? spec.default, spec)
}

export const setCurve = (layer: ColorLayer, name: string, points: ColorPoint[] | null): ColorLayer =>
  put(layer, 'curves', points?.length ? { ...layer.curves, [name]: points } : without(layer.curves, name))
export const setOption = (layer: ColorLayer, name: string, choice: string | null): ColorLayer =>
  put(layer, 'options', choice === null ? without(layer.options, name) : { ...layer.options, [name]: choice })

/** The curves of the layer that two versions of the formulas read in different ways (docs/index.html#cor). The server says which. */
const changed = (layer: ColorLayer, known: ColorCapabilities) => Object.keys(layer.curves ?? {}).filter(name => (known.types[layer.type]?.curves[name]?.mathVersion ?? 1) > 1)
/** The curves of the layer drawn with formulas from before the last change in them. */
export const oldCurves = (layer: ColorLayer, grade: Grade, known: ColorCapabilities) =>
  changed(layer, known).filter(name => (layer.mathVersion ?? grade.mathVersion) < known.types[layer.type].curves[name].mathVersion!)
/** A curve that begins now uses the formulas of today, also in an old grade. One that was already there keeps its own, and with them its colours. */
export function currentMath(before: ColorLayer, after: ColorLayer, grade: Grade, known: ColorCapabilities): ColorLayer {
  if (!changed(after, known).length) return after.mathVersion === undefined ? after : put(after, 'mathVersion', undefined)
  return changed(before, known).length ? after : put(after, 'mathVersion', grade.mathVersion === known.mathVersion ? undefined : known.mathVersion)
}
/** Layers that go to another grade take the formulas they were made with. */
const withMath = (layers: readonly ColorLayer[], from: Grade, to: Grade, known: ColorCapabilities): ColorLayer[] => layers.map(layer => {
  const own = changed(layer, known).length ? layer.mathVersion ?? from.mathVersion : undefined
  return own === undefined && layer.mathVersion === undefined ? layer : put(layer, 'mathVersion', own === to.mathVersion ? undefined : own)
})
/** The words that are the default are left out, so that a document that never chose them keeps its bytes. */
export const setChoice = (layer: ColorLayer, key: 'blend' | 'input', word: string, standard: string): ColorLayer => put(layer, key, word === standard ? undefined : word)
/**
 * A conversion is of the whole picture, before everything else: without a way of joining, another picture to read, a mask or a strength, which the server refuses.
 * `left`: what the layer had to lose, in the words of the area. A layer that is no conversion stays as it is.
 */
export function asConversion(layer: ColorLayer, known: ColorCapabilities): { layer: ColorLayer; left: string[] } {
  if (!isConversion(layer, known)) return { layer, left: [] }
  const { blend, input, mask, strength, ...rest } = layer
  const left = [blend && blend !== known.blends[0] && 'o jeito de juntar', input && input !== known.inputs[0] && '«Partir da imagem original»', mask && 'a parte escolhida da imagem',
    ((strength ?? 1) !== 1 || layer.keys?.[STRENGTH]) && 'a força'].filter(word => typeof word === 'string')
  return { layer: put(rest, 'keys', without(layer.keys, STRENGTH)), left }
}

export const setEnabled = (layer: ColorLayer, on: boolean): ColorLayer => put(layer, 'enabled', on ? undefined : false)

export const setGrids = (layer: ColorLayer, grids: Record<string, number[][]>, specs: Record<string, ColorGridSpec>): ColorLayer => {
  const kept = Object.fromEntries(Object.entries({ ...layer.grids, ...grids }).filter(([name, rows]) => rows.some(row => row.some(value => value !== specs[name]?.default))))
  return put(layer, 'grids', Object.keys(kept).length ? kept : undefined)
}

// ---- Wheels ------------------------------------------------------------------------------------------------------------

/** Where each channel is on the wheel, near its place in the vectorscope: red up, blue to the right, green down to the left. */
const channelAngles = [105, 225, 345].map(degrees => degrees * Math.PI / 180)
/** How far a channel goes from the middle at the rim. */
export const wheelReach = (spec: FinishParameter) => Math.min(spec.default - spec.min, spec.max - spec.default)
/** The middle of the wheel is finer than the rim, where a small move of the hand would be a strong colour. */
const FINER = 2

/** The place of the three channels on the wheel, from −1 to 1, with y up. What the three have in common has no direction and does not show here. */
export function wheelPlace(numbers: readonly number[], reach: number): ColorPoint {
  const x = numbers.reduce((sum, value, index) => sum + value * Math.cos(channelAngles[index]), 0) * 2 / 3
  const y = numbers.reduce((sum, value, index) => sum + value * Math.sin(channelAngles[index]), 0) * 2 / 3
  const size = Math.hypot(x, y)
  if (size < 1e-9) return { x: 0, y: 0 }
  const far = Math.min(1, size / reach) ** (1 / FINER)
  return { x: x / size * far, y: y / size * far }
}

/** The numbers of a place: the opposite of the above. What the three channels had in common stays. */
export function wheelNumbers({ x, y }: ColorPoint, before: readonly number[], spec: FinishParameter, reach: number): number[] {
  const common = before.reduce((sum, value) => sum + value - spec.default, 0) / before.length
  const far = Math.hypot(x, y)
  const push = reach * Math.min(1, far) ** FINER
  return channelAngles.map(angle => tidy(clamp(spec.default + common + (far ? push * (x * Math.cos(angle) + y * Math.sin(angle)) / far : 0), spec.min, spec.max)))
}

// ---- The mesh of the Color Warper ---------------------------------------------------------------------------------------

/** Rings, one each .06 of chroma, and columns, one each 30° of hue (docs/index.html#cor-estilos). */
export const RING = .06
export type MeshPoint = { row: number; column: number }
/** The rim of the drawing: a little past the last ring, so that a stronger colour still has where to go. */
export const MESH_RIM = .4

export const meshDegrees = (columns: number) => 360 / columns
export const meshHome = ({ row, column }: MeshPoint, columns: number) => ({ hue: column * meshDegrees(columns), chroma: (row + 1) * RING })
export const meshRows = (grids: ColorLayer['grids'], name: string, { rows, columns, default: standard }: ColorGridSpec): number[][] =>
  grids?.[name] ?? Array.from({ length: rows }, () => Array<number>(columns).fill(standard))

/** How much a neighbour goes along: all of it at the point, nothing past `reach` steps, and an even fall between them. */
export function meshShare(from: MeshPoint, to: MeshPoint, columns: number, reach: number): number {
  const across = Math.abs(from.column - to.column)
  const far = Math.hypot(Math.min(across, columns - across), from.row - to.row)
  return far >= reach + 1 ? 0 : 1 - far / (reach + 1)
}

/**
 * Takes a point to a turn and a factor, with its neighbours. One point alone turns 18° at most, because farther than that one colour would
 * pass over the other: the more neighbours go along, the farther it can go. Who decides is the server.
 */
export function moveMesh(start: { hue: number[][]; saturation: number[][] }, point: MeshPoint, to: { hue: number; saturation: number }, reach: number,
  specs: { hue: ColorGridSpec; saturation: ColorGridSpec }): { hue: number[][]; saturation: number[][] } {
  const move = (name: 'hue' | 'saturation') => {
    const { min, max, columns } = specs[name]
    const by = clamp(to[name], min, max) - start[name][point.row][point.column]
    return start[name].map((row, r) => row.map((value, c) => tidy(clamp(value + by * meshShare(point, { row: r, column: c }, columns, reach), min, max))))
  }
  return { hue: move('hue'), saturation: move('saturation') }
}

// ---- The segment -------------------------------------------------------------------------------------------------------

/** The three colour controls the finishing always had. The API refuses them together with a grade. */
export const oldColors = ['brightness', 'contrast', 'saturation'] as const
export const usesOldColors = (finish?: VideoFinish) => oldColors.some(name => finish?.keys?.[name])

/** Operations of the batch that change which frames a segment has, or its picture, in a way only the server can tell. */
const reshaping = new Set<Operation['op']>(['split', 'trim', 'extend', 'delete', 'undo', 'zoom'])
export const batchBlocksColor = (batch: Operation[]) => batch.some(operation => reshaping.has(operation.op))

type CutLook = { layout: { scale: number; positionX: number; positionY: number; cropX: number; cropY: number; cropWidth: number; cropHeight: number }
  appearance?: { background: string } }

/**
 * The framing a saved cut gives to its segment while it has no finishing of its own. The first finishing replaces it whole, so it has to say the
 * same: this is `SequenceService.CutFraming` in C#, which the zoom uses for the same reason.
 */
export function cutFinish({ layout, appearance }: CutLook, screen: { width: number; height: number }, original?: SequenceDocument['original']): VideoFinish {
  const fills = appearance?.background === 'full-screen'
  const lying = screen.width > screen.height
  const still = (value: number): FinishKey[] => [{ frame: 0, value, curve: 'linear' }]
  return {
    // The horizontal takes from the sequence what stays around the picture. Left out, the API fills it in.
    ...(lying ? { ...(original?.fit && { fit: original.fit }), ...(original?.background && { background: original.background }) }
      : { fit: fills ? 'fill' : 'fit', background: fills ? 'black' : 'blur' }),
    crop: { left: layout.cropX, top: layout.cropY, right: Math.max(0, 1 - layout.cropX - layout.cropWidth), bottom: Math.max(0, 1 - layout.cropY - layout.cropHeight) },
    keys: { x: still(layout.positionX * screen.width / 2), y: still(layout.positionY * screen.height / 2), scaleX: still(layout.scale), scaleY: still(layout.scale) },
  }
}

/** The whole finishing of the picture goes in the operation, so everything that was there goes back with the colour. */
export function colorOperation(document: SequenceDocument, segmentId: string, batch: Operation[], grade: Grade | null, framing?: VideoFinish): Extract<Operation, { op: 'finish-video' }> {
  const current = currentFinish('finish-video', document, segmentId, batch)
  const { grade: _, ...settings } = current?.settings ?? framing ?? {}
  const keys = grade && settings.keys ? Object.fromEntries(Object.entries(settings.keys).filter(([name]) => !(oldColors as readonly string[]).includes(name))) : settings.keys
  return {
    op: 'finish-video', segmentId, ...(current && { preserveClock: true }),
    settings: { ...settings, ...(keys && { keys }), ...(grade && { grade }) },
  }
}

/** The frame of the sequence with a picture that is the nearest to this one. The picture of a segment may begin after its sound, or end before it. */
export function picturedAt(document: SequenceDocument, segmentId: string, frame: number) {
  const items = document.tracks.filter(({ kind }) => kind === 'video').flatMap(track => track.items).filter(item => item.segmentId === segmentId && !item.assetId)
  const places = items.map(({ start, end }) => clamp(frame, start, end - 1))
  return places.length ? places.reduce((best, place) => (Math.abs(place - frame) < Math.abs(best - frame) ? place : best)) : frame
}

/** The segment on top at a frame of the sequence, and the frame inside it. In a gap, the nearest picture there is. Null when no segment has a picture. */
export function pictureAt(document: SequenceDocument, at: number): { segmentId: string; frame: number } | null {
  let best: { segmentId: string; frame: number; far: number } | null = null
  // The tracks go up in the order of the document, so among the ones that show this frame the last one is on top.
  for (const track of document.tracks) if (track.kind === 'video') for (const item of track.items) {
    const segment = document.segments.find(candidate => candidate.id === item.segmentId)
    if (!segment || item.assetId) continue
    const near = clamp(at, item.start, item.end - 1)
    const far = Math.abs(near - at)
    if (!best || far < best.far || far === 0) best = { segmentId: segment.id, frame: near - segment.startFrame, far }
  }
  return best && { segmentId: best.segmentId, frame: best.frame }
}

/** The colour of the whole sequence with what the batch already changed. */
export const sequenceGrade = (document: SequenceDocument, batch: Operation[]): Grade | null =>
  batch.reduce<Grade | null>((grade, operation) => (operation.op === 'grade-sequence' ? operation.settings : grade), document.assembly?.grade ?? null)

/** Why the conversion of the recording cannot enter a segment, or null. One that is already there is a choice of the person, and is never replaced from here. */
export function convertRefusal(document: SequenceDocument, segmentId: string, batch: Operation[], conversions: readonly ColorLayer[], known: ColorCapabilities): string | null {
  const entry = document.assembly?.segments.find(item => item.input.id === segmentId)
  if (entry && !entry.video) return 'não tem imagem'
  const settings = currentFinish('finish-video', document, segmentId, batch)?.settings
  if (usesOldColors(settings)) return 'usa os controles antigos de brilho e contraste: escolha esse trecho e passe para o ajuste novo'
  if (settings?.grade?.layers.some(layer => isConversion(layer, known))) return 'já tem outra conversão: escolha esse trecho para trocar'
  return convertGrade(settings?.grade ?? emptyGrade(known), conversions, known).layers.length > known.maxLayers ? `já tem ${known.maxLayers} ajustes` : null
}
/** True when the segment already has exactly these conversions, whatever their ids. */
export function hasConversions(grade: Grade | null | undefined, conversions: readonly ColorLayer[], known: ColorCapabilities): boolean {
  const plain = (layers: readonly ColorLayer[]) => gradeText({ ...emptyGrade(known), layers: layers.map(layer => ({ ...layer, id: '' })) })
  return plain((grade?.layers ?? []).filter(layer => isConversion(layer, known))) === plain(conversions)
}

// ---- Styles ------------------------------------------------------------------------------------------------------------

/** What is kept as a style. The keys count from the start of the segment, so that the style enters any other; `text` says why it cannot. */
export function styleOf(grade: Grade | null, offset: number, withConversion: boolean, known: ColorCapabilities): Grade | string {
  const layers = (grade?.layers ?? []).filter(layer => !untouched(layer) && (withConversion || !isConversion(layer, known)))
  if (!layers.length && !(['halation', 'grain'] as const).some(name => grade && isOnEffect(grade, name))) return 'Não há cor para guardar. Faça um ajuste primeiro.'
  const style = shiftGrade(withoutGaps({ ...grade!, layers }), -offset)
  return keysOf(style).some(points => points[0].frame < 0) ? 'A animação desta cor começa antes do trecho. Traga os pontos no tempo para dentro dele.' : style
}

/** The layers of a style copied into a grade, with its halation and grain. The conversion of the recording stays unless the style brings its own. `text` says why it does not fit. */
export function applyStyle(grade: Grade, style: Grade, how: 'add' | 'replace', offset: number, known: ColorCapabilities): Grade | string {
  const [own, brought] = [grade.layers.filter(layer => !untouched(layer)), withMath(shiftGrade(style, offset).layers, style, grade, known)]
  const kept = own.filter(layer => (isConversion(layer, known) ? !brought.some(other => isConversion(other, known)) : how === 'add'))
  const base = { ...grade, layers: kept }
  const fresh = freshIds(brought, base)
  const conversions = fresh.filter(layer => isConversion(layer, known))
  const layers = [...conversions, ...kept, ...fresh.filter(layer => !conversions.includes(layer))]
  return layers.length > known.maxLayers ? `São no máximo ${known.maxLayers} ajustes numa cor, e com este estilo seriam ${layers.length}.` :
    (['halation', 'grain'] as const).reduce((made, name) => putEffect(made, name, style[name] ?? (how === 'add' ? grade[name] : undefined)), { ...grade, layers })
}

export const lengthOf = ({ startFrame, endFrame }: { startFrame: number; endFrame: number }) => endFrame - startFrame

/** Why the colour cannot be copied to a segment as it is, or null. */
export function copyRefusal(document: SequenceDocument, segmentId: string, batch: Operation[], grade: Grade | null, clockHere: number): string | null {
  const entry: AssemblyEntry | undefined = document.assembly?.segments.find(item => item.input.id === segmentId)
  if (entry && !entry.video) return 'não tem imagem'
  const current = currentFinish('finish-video', document, segmentId, batch)
  if (usesOldColors(current?.settings)) return 'usa os controles antigos de brilho e contraste: escolha esse trecho e passe para o ajuste novo'
  const segment = document.segments.find(item => item.id === segmentId)
  const frames = grade ? keysOf(grade).flatMap(points => points.map(point => point.frame)) : []
  const last = Math.max(-1, ...frames)
  if (segment && last - clockHere >= lengthOf(segment)) return 'é mais curto que a animação da cor'
  const first = Math.min(...frames)
  // A stretched segment begins before zero on its clock, and its own beginning is as far as a key goes.
  const there = current?.offset ?? 0
  return first - clockHere + there < Math.min(0, there) ? 'começa antes da animação da cor' : null
}

/** The segments marked to receive the colour that still can. One that was marked and stopped being able shows its reason and is not sent. */
export const copyTargets = (document: SequenceDocument, copies: readonly string[], batch: Operation[], grade: Grade | null, clockHere: number): string[] =>
  copies.filter(id => copyRefusal(document, id, batch, grade, clockHere) === null)

/** Everything that moves along the time: the controls of the layers and the windows of their masks. */
export const keysOf = (grade: Grade): FinishKey[][] => grade.layers.flatMap(({ keys, mask }) => [keys, ...mask?.parts.map(part => part.keys) ?? []].flatMap(group => Object.values(group ?? {})))

/**
 * Where the animation of the picture of a segment ends, on its own clock, and whether its colour moves there: a preset of framing changes the rest, and
 * the colour, with its windows, has to stay on the clock where its keys are.
 */
export function videoClock(image: CurrentFinish<VideoFinish> | undefined, length: number): { extent: number; colourMoves: boolean } {
  const { keys, framing, grade } = image?.settings ?? {}
  const colour = grade ? keysOf(grade) : []
  const frames = [...Object.values(keys ?? {}), framing?.points ?? [], ...colour].flatMap(points => points.map(({ frame }) => frame + 1))
  return { extent: frames.reduce((last, frame) => Math.max(last, frame), length + (image?.offset ?? 0)), colourMoves: colour.length > 0 }
}

/**
 * A segment that was stretched begins before zero on the clock of its keys (docs/index.html#esticar-trecho), and these routes count from zero: it is the same
 * moment with the keys that much later.
 */
export const fromZero = <T extends { grade: Grade; frame: number }>(ask: T): T => (ask.frame < 0 ? { ...ask, grade: shiftGrade(ask.grade, -ask.frame), frame: 0 } : ask)
/** The same for a picture, whose clock is in the address and whose colours are one grade, or the one of the segment and the one of the sequence. */
export function pictureFromZero(url: string, colors: string): [string, string] {
  const [clock, before] = /clock=-(\d+)/.exec(url) ?? []
  if (!clock) return [url, colors]
  const asked = JSON.parse(colors) as Grade | { segment: Grade | null; sequence: Grade | null }
  const later = (grade: Grade) => shiftGrade(grade, Number(before))
  // The sequence has a clock of its own.
  return [url.replace(clock, 'clock=0'), JSON.stringify('layers' in asked ? later(asked) : { ...asked, segment: asked.segment && later(asked.segment) })]
}

/** The keys count from the start of each segment, wherever it is on its own clock. */
export function shiftGrade(grade: Grade, by: number): Grade {
  if (!by) return grade
  return { ...grade, layers: grade.layers.map(layer => ({ ...layer, ...(layer.keys && { keys: Object.fromEntries(Object.entries(layer.keys)
    .map(([name, points]) => [name, points.map(point => ({ ...point, frame: point.frame + by }))])) }), ...(layer.mask && { mask: shiftMask(layer.mask, by) }) })) }
}
