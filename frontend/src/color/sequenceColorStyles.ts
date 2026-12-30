import { ADJUST, BROUGHT, addLayer, applyStyle, freshIds, gradeText, isConversion, isOn, newLayer, putEffect } from './sequenceColor.ts'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'

/**
 * The styles that one click puts on and takes off (docs/index.html#cor-tela): the types of layer that only give a look, as the contract has them, and the
 * ones that the person kept. The correction and the conversion of the recording are of the person, and no style touches them.
 */
const READY = ['cinematic', 'teal-orange', 'film-emulation', 'bleach-bypass', 'sepia', 'film-fade', 'duotone', 'split-toning', 'color-isolation']
export const readyStyles = (known: ColorCapabilities) => READY.filter(type => known.types[type])
/** With a mask it is an adjustment of a part of the picture, and not the style of the video. */
const isStyle = (layer: ColorLayer) => READY.includes(layer.type) && !layer.mask

type Kept = { id: string; grade: Grade }
/** The same layer whatever its id. */
const plain = (layer: ColorLayer, of: Grade) => gradeText({ version: of.version, mathVersion: layer.mathVersion ?? of.mathVersion, layers: [{ ...layer, id: '' }] })

/** The style that a colour has. `kept`: the id of one of the person. `layers`: the ones that go away with it. */
export type StyleOn = { type?: string; kept?: string; layers: string[]; effects?: boolean }
export function styleOn(grade: Grade, kept: readonly Kept[], known: ColorCapabilities): StyleOn | null {
  for (const { id, grade: style } of kept) {
    const taken: ColorLayer[] = []
    const all = style.layers.length > 0 && style.layers.every(layer => {
      const found = grade.layers.find(item => !taken.includes(item) && plain(item, grade) === plain(layer, style))
      if (found) taken.push(found)
      return found
    })
    // The conversion of the recording stays when the style goes: without it the colours would be washed out.
    if (all) return { kept: id, layers: taken.filter(layer => !isConversion(layer, known)).map(layer => layer.id), effects: Boolean(style.halation || style.grain) }
  }
  const mine = grade.layers.filter(isStyle)
  return mine.length ? { type: mine.findLast(isOn)?.type, layers: mine.map(layer => layer.id) } : null
}

export function withoutStyle(grade: Grade, on: StyleOn | null): Grade {
  if (!on) return grade
  const rest = { ...grade, layers: grade.layers.filter(({ id }) => !on.layers.includes(id)) }
  return on.effects ? putEffect(putEffect(rest, 'halation', undefined), 'grain', undefined) : rest
}

/** The colour with this style in the place of the one it had. `text` says why it does not fit. */
export function withStyle(grade: Grade, on: StyleOn | null, style: { type: string } | { kept: Grade }, offset: number, known: ColorCapabilities): Grade | string {
  const base = withoutStyle(grade, on)
  if ('kept' in style) return applyStyle(base, brought(style.kept), 'add', offset, known)
  return base.layers.length >= known.maxLayers ? `São no máximo ${known.maxLayers} ajustes nesta cor. Tire um antes.` : addLayer(base, newLayer(style.type, base), known)
}

/** A style as it goes into a colour. Its corrections say in their ids that they came with it, so that they are never taken for the one of the person. */
export const brought = (style: Grade): Grade => ({ ...style, layers: style.layers.map(layer => (layer.type !== ADJUST || layer.id.startsWith(BROUGHT) ? layer : { ...layer, id: (BROUGHT + layer.id).slice(0, 64) })) })

/**
 * The correction that the simple controls move and show: the first one of the whole picture, which is the one that the person made. What the program proposed
 * comes after it, as a step of its own in «Tudo o que está aplicado», and moves nothing here; without one of the person, it is the one of the program. The
 * one that a style brought is of the style. A correction that was kept as a style is still the one of the person.
 */
export const correctionOf = (grade: Grade): ColorLayer | undefined =>
  grade.layers.find(layer => layer.type === ADJUST && isOn(layer) && !layer.mask && !layer.id.startsWith(BROUGHT))

/** A new correction comes before the style, which then acts on a picture that is already right, and after the conversion. */
export function withCorrection(grade: Grade, layer: ColorLayer, known: ColorCapabilities): Grade {
  const at = grade.layers.findIndex(item => isStyle(item) && !isConversion(item, known))
  const [fresh] = freshIds([layer], grade)
  return at < 0 ? { ...grade, layers: [...grade.layers, fresh] } : { ...grade, layers: [...grade.layers.slice(0, at), fresh, ...grade.layers.slice(at)] }
}
