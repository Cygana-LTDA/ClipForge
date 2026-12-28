import type { AnimationManifest, CatalogEntry, DurationRule, EnumPropSchema, ItemSchema, PropSchema } from '@clipforge/animation'
import { frameFormat } from '../shared/frameFormats.ts'
import type { FrameFormat } from '../shared/frameFormats.ts'
import { manifestForFormat, takesFormat } from './documentFormat.ts'

/**
 * Editing helpers for `clipforge.animation-document` v1 in the Studio.
 *
 * The editor text is the source of truth: forms parse it, change one value and
 * write it back. Nothing here repairs a document. A blank value created for a
 * new scene, layer or list item may still be invalid on purpose (for example an
 * empty dataRef); the validator reports it and the user fixes it.
 */

export type Obj = Record<string, unknown>

export const isObj = (value: unknown): value is Obj => typeof value === 'object' && value !== null && !Array.isArray(value)
export const asObj = (value: unknown): Obj => (isObj(value) ? value : {})
export const asArr = (value: unknown): unknown[] => (Array.isArray(value) ? value : [])

export type Parsed = { ok: true; doc: Obj } | { ok: false; error: string }

export function parseDocument(text: string): Parsed {
  try {
    const value: unknown = JSON.parse(text)
    return isObj(value) ? { ok: true, doc: value } : { ok: false, error: 'O documento precisa ser um objeto JSON.' }
  } catch (error) {
    return { ok: false, error: (error as Error).message }
  }
}

export const serializeDocument = (doc: Obj) => JSON.stringify(doc, null, 2) + '\n'

/** JSON Pointer (RFC 6901) segments. */
export function pointerSegments(pointer: string): string[] {
  if (!pointer) return []
  return pointer.slice(1).split('/').map(part => part.replace(/~1/g, '/').replace(/~0/g, '~'))
}

/** `audio.narration.captionFixes` by word: the text the caption writes, or null for a hidden word. A broken entry is the validator's to say. */
export function captionFixes(doc: Obj): Map<number, string | null> {
  const fixes = new Map<number, string | null>()
  for (const { word, text, hide } of asArr(asObj(asObj(doc.audio).narration).captionFixes).map(asObj)) {
    if (typeof word === 'number' && (typeof text === 'string' || hide === true)) fixes.set(word, typeof text === 'string' ? text : null)
  }
  return fixes
}

/** Writes one fix (`null` hides the word, `undefined` gives back what was heard) and leaves the others as they are. */
export function setCaptionFix(doc: Obj, word: number, text: string | null | undefined): void {
  const narration = asObj(asObj(doc.audio).narration)
  const others = asArr(narration.captionFixes).filter(item => asObj(item).word !== word)
  const next = text === undefined ? others : [...others, text === null ? { word, hide: true } : { word, text }]
  if (next.length) narration.captionFixes = next.sort((a, b) => Number(asObj(a).word) - Number(asObj(b).word))
  else delete narration.captionFixes
}

export const newId = () => crypto.randomUUID()

export const entryKey = (ref: { id: string; version: number }) => ref.id + '@' + ref.version

export function findEntry(entries: readonly CatalogEntry[], ref: unknown): CatalogEntry | undefined {
  const value = asObj(ref)
  return entries.find(entry => entry.id === value.id && entry.version === value.version)
}

export type BlankContext = {
  dataIds: string[]
  /** Surfaces of the document's brand; absent when the brand is unknown or its manifest does not list them. */
  brandSurfaces?: readonly string[]
}

/** What an enum may take in this document: a field that names a surface has only the ones of its brand, as in the validator. */
export function enumValues(schema: EnumPropSchema, { brandSurfaces }: BlankContext): readonly string[] {
  return schema.brandSurface && brandSurfaces ? schema.values.filter(value => brandSurfaces.includes(value)) : schema.values
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

/** A value of the right type for a new required prop or list item. */
export function blankValue(schema: ItemSchema, context: BlankContext): unknown {
  switch (schema.type) {
    case 'text':
    case 'richText': {
      const label = (schema.label ?? 'Texto').slice(0, schema.maxChars)
      return label.length >= (schema.minChars ?? 1) ? label : 'x'.repeat(schema.minChars ?? 1)
    }
    case 'number': return clamp(0, schema.min, schema.max)
    case 'integer': return Math.ceil(clamp(0, schema.min, schema.max))
    case 'boolean': return false
    case 'enum': return enumValues(schema, context)[0] ?? ''
    case 'color': return 'accent'
    case 'asset': return ''
    case 'dataRef': return context.dataIds[0] ?? ''
    // Which layer goes inside is the author's choice: the validator points at the empty one.
    case 'layerRef': return ''
    // A line inside the screen in both formats: its shape is the author's choice.
    case 'path': return { nodes: [{ x: 240, y: 540 }, { x: 840, y: 540 }] }
    // One copy where the screen has its middle in both formats: how many, where and when is the author's choice.
    case 'pattern': return { count: 1, seed: 0, place: { kind: 'line', from: { x: 540, y: 540 }, to: { x: 540, y: 540 } }, time: { kind: 'together' } }
    case 'track': return { value: clamp(0, schema.min, schema.max) }
    case 'list': return Array.from({ length: schema.min }, () => blankValue(schema.of, context))
    case 'object': return requiredBlanks(schema.fields, context)
  }
}

/** Only the required props: optional ones stay absent so their defaults apply. */
export function requiredBlanks(props: Record<string, PropSchema>, context: BlankContext): Obj {
  const out: Obj = {}
  for (const [name, schema] of Object.entries(props)) if (schema.required) out[name] = blankValue(schema, context)
  return out
}

/** A duration that satisfies the rule for `items` items (perItem), or 90 frames clamped to the rule. */
export function defaultDuration(rule: DurationRule, items = 1): number {
  switch (rule.kind) {
    case 'fixed': return rule.frames
    case 'range': return clamp(90, rule.minFrames, rule.maxFrames)
    case 'perItem': return Math.max(1, items) * clamp(90, rule.minFramesPerItem, rule.maxFramesPerItem)
    case 'fromWords': return 90
  }
}

export function describeRule(rule: DurationRule): string {
  switch (rule.kind) {
    case 'fixed': return 'duração fixa de ' + rule.frames + ' quadros'
    case 'range': return 'de ' + rule.minFrames + ' a ' + rule.maxFrames + ' quadros'
    case 'perItem': return rule.minFramesPerItem + ' a ' + rule.maxFramesPerItem + ' quadros por item de "' + rule.itemsProp + '"'
    case 'fromWords': return 'duração pelas palavras da narração'
  }
}

export const layerCount = (count: number) => count + (count === 1 ? ' camada' : ' camadas')

/** What a scene draws, in a few words: its template, with the layers over it when there are some, or its layers. */
export function sceneContent(scene: Obj, templates: readonly CatalogEntry[]): string {
  const layers = asArr(scene.layers).length
  if (scene.kind !== 'template') return layerCount(layers)
  const template = findEntry(templates, scene.template)?.name ?? String(asObj(scene.template).id ?? 'template?')
  return layers ? template + ' + ' + layerCount(layers) : template
}

/**
 * Whether the editor of a scene shows its layers: over a template too, from v2 on, and whenever they are written, whatever
 * the kind says. A layer the document has and the screen does not show could not be taken out.
 */
export const showsLayers = (scene: Obj, version: unknown) => scene.kind === 'layers' || scene.layers !== undefined || (scene.kind === 'template' && version !== 1)

/** Takes one layer out. Over a template the last one takes the field with it: an empty list is an error there. */
export function removeLayer(scene: Obj, index: number): void {
  const left = asArr(scene.layers).filter((_, i) => i !== index)
  if (left.length || scene.kind === 'layers') scene.layers = left
  else delete scene.layers
}

/** Another template in the scene: its props start again, and the layers over it stay. */
export function changeTemplate(scene: Obj, entry: CatalogEntry, context: BlankContext): void {
  scene.template = { id: entry.id, version: entry.version }
  scene.props = requiredBlanks(entry.props, context)
}

export function uniqueSceneName(doc: Obj, base: string): string {
  const names = new Set(asArr(doc.scenes).map(scene => asObj(scene).name))
  if (!names.has(base)) return base
  for (let n = 2; ; n++) if (!names.has(base + ' ' + n)) return base + ' ' + n
}

export function dataIds(doc: Obj): string[] {
  return asArr(doc.data).map(series => asObj(series).id).filter((id): id is string => typeof id === 'string')
}

export function templateScene(entry: CatalogEntry, name: string, context: BlankContext): Obj {
  const props = requiredBlanks(entry.props, context)
  const rule = entry.durationRule
  const items = rule.kind === 'perItem' ? asArr(props[rule.itemsProp]).length : 1
  return {
    id: newId(),
    name,
    kind: 'template',
    template: { id: entry.id, version: entry.version },
    timing: { durationFrames: defaultDuration(rule, items) },
    props,
  }
}

export function elementLayer(entry: CatalogEntry, sceneFrames: number, context: BlankContext, z = 0): Obj {
  return {
    id: newId(),
    element: { id: entry.id, version: entry.version },
    startFrame: 0,
    endFrame: Math.max(1, sceneFrames),
    z,
    props: requiredBlanks(entry.props, context),
  }
}

export function layersScene(entry: CatalogEntry, name: string, context: BlankContext): Obj {
  return { id: newId(), name, kind: 'layers', timing: { durationFrames: 90 }, layers: [elementLayer(entry, 90, context)] }
}

/**
 * First document of a new project: one scene of the simplest template that has the screen of the format, or a free scene
 * with one element. A catalogue with nothing for it (built before the format existed) gives no scene.
 */
export function starterDocument(catalog: AnimationManifest, format: FrameFormat = frameFormat()): string {
  const manifest = manifestForFormat(catalog, format)
  const pick = (entries: CatalogEntry[], id: string) => {
    const usable = entries.filter(entry => takesFormat(entry, format))
    return usable.find(entry => entry.id === id) ?? usable[0]
  }
  const context = { dataIds: [], brandSurfaces: manifest.brands[0]?.surfaces }
  const template = pick(manifest.templates, 'basic.title-card')
  const element = pick(manifest.elements, 'basic.solid')
  const scenes = template?.id === 'basic.title-card' || (template && !element) ? [templateScene(template, 'Abertura', context)]
    : element ? [layersScene(element, 'Abertura', context)] : []
  return serializeDocument({
    contract: 'clipforge.animation-document',
    // v2 = v1 plus optional audio.music and audio.sonify; new projects start on the current version.
    version: 2,
    width: format.width,
    height: format.height,
    fps: format.fps,
    brand: manifest.brands[0]?.id ?? 'pixel',
    scenes,
  })
}

/** Time of a frame: seconds, or minutes and seconds in an animation of a minute or more. */
export function clock(frames: number, fps: number, long: boolean): string {
  const seconds = frames / fps
  if (!long) return seconds.toFixed(2).replace('.', ',') + ' s'
  // Cut, not rounded: 59,99 s must not show as 0:60,0.
  const tenths = Math.floor(seconds * 10)
  return Math.floor(tenths / 600) + ':' + String(Math.floor(tenths / 10) % 60).padStart(2, '0') + ',' + tenths % 10
}

/** Scene duration as written, for the scene list (frames or a word range). */
export function timingLabel(timing: unknown): string {
  const value = asObj(timing)
  if (typeof value.durationFrames === 'number') return value.durationFrames + ' q · ' + (value.durationFrames / 30).toFixed(2).replace('.', ',') + ' s'
  if (typeof value.wordStart === 'number' || typeof value.wordEnd === 'number') {
    return 'palavras ' + String(value.wordStart ?? '?') + '–' + String(value.wordEnd ?? '?') + (value.tailFrames ? ' + ' + String(value.tailFrames) + ' q' : '')
  }
  return 'sem tempo'
}

/**
 * Offset of the value at `pointer` in the JSON text, for the raw editor
 * ("go to the issue"). A small scanner over valid JSON; returns null when the
 * text does not parse or the pointer does not exist.
 */
export function locatePointer(text: string, pointer: string): { start: number; end: number } | null {
  const target = pointerSegments(pointer)
  let i = 0
  const ws = () => { while (i < text.length && ' \t\n\r﻿'.includes(text[i])) i++ }
  const skipString = () => {
    i++
    while (i < text.length && text[i] !== '"') i += text[i] === '\\' ? 2 : 1
    i++
  }
  const readString = () => {
    const start = i
    skipString()
    return JSON.parse(text.slice(start, i)) as string
  }
  // Walks one value; when `path` matches the target, records its span.
  let found: { start: number; end: number } | null = null
  const value = (depth: number, matching: boolean): void => {
    ws()
    const start = i
    const here = matching && depth === target.length
    const c = text[i]
    if (c === '{') {
      i++; ws()
      if (text[i] === '}') i++
      else for (;;) {
        ws()
        const key = readString()
        ws(); i++ // colon
        value(depth + 1, matching && depth < target.length && target[depth] === key)
        ws()
        if (text[i] === ',') { i++; continue }
        i++; break
      }
    } else if (c === '[') {
      i++; ws()
      if (text[i] === ']') i++
      else for (let index = 0; ; index++) {
        value(depth + 1, matching && depth < target.length && target[depth] === String(index))
        ws()
        if (text[i] === ',') { i++; continue }
        i++; break
      }
    } else if (c === '"') skipString()
    else while (i < text.length && !',}] \t\n\r'.includes(text[i])) i++
    if (here && !found) found = { start, end: i }
  }
  try {
    JSON.parse(text)
    value(0, true)
  } catch {
    return null
  }
  return found
}
