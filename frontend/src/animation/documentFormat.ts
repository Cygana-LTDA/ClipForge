import type { AnimationManifest, CatalogEntry } from '@clipforge/animation'
// By relative path, like frameFormats.ts: frontend/tests runs this file in Node, which does not know the alias.
import { entryForFormat } from '../../../animation/src/manifest/entry-formats.ts'
import { frameFormat, frameFormatForSize } from '../shared/frameFormats.ts'
import type { FrameFormat, FrameFormatName } from '../shared/frameFormats.ts'

/**
 * The video format of an animation in the Studio (docs/index.html#formato-video). It is chosen when the animation is
 * created and never changes: every element is arranged for its screen, so another format is another animation. Every
 * size and limit shown comes from the shared table.
 */

export const formatNames: Record<FrameFormatName, string> = { vertical: 'Vertical', horizontal: 'Horizontal' }

export const sizeLabel = ({ width, height }: { width: number; height: number }) => width + ' × ' + height

export const formatLabel = (format: FrameFormat) => formatNames[format.name] + ' (' + sizeLabel(format) + ')'

/** The longest animation of the format, in minutes. */
export const limitLabel = (format: FrameFormat) => String(format.maxFrames / format.fps / 60).replace('.', ',') + ' min'

/** `draft` renders at 2/3 of the size (docs/index.html#animacao-renderer). */
export const draftSize = ({ width, height }: FrameFormat) => ({ width: width * 2 / 3, height: height * 2 / 3 })

/** The format a document says it is, or null when its size is of none (a document being typed, or an invalid one). */
export function documentFormat(doc: { width?: unknown; height?: unknown } | null): FrameFormat | null {
  return doc && typeof doc.width === 'number' && typeof doc.height === 'number' ? frameFormatForSize(doc.width, doc.height) : null
}

/** The format of the text a project opened with. A project that never had a revision is vertical, as before there was a choice. */
export function formatOfText(text: string): FrameFormat {
  try {
    const value: unknown = JSON.parse(text)
    return documentFormat(value as { width?: unknown } | null) ?? frameFormat()
  } catch {
    return frameFormat()
  }
}

/** Why this document cannot be saved in an animation of `format`; null when it can. */
export function formatChange(doc: { width?: unknown; height?: unknown } | null, format: FrameFormat): string | null {
  const found = documentFormat(doc)
  return found && found.name !== format.name
    ? 'Esta animação é ' + formatLabel(format) + ' e o documento está em ' + formatLabel(found) + '. O formato não muda depois de criado: para o outro, crie uma nova animação.'
    : null
}

/** The same question for a `clipforge.animation-import` file, before the API is asked. What cannot be read is left for the API to explain. */
export function importFormatChange(bytes: ArrayBuffer, format: FrameFormat): string | null {
  try {
    const value = JSON.parse(new TextDecoder().decode(bytes)) as { document?: { width?: unknown } } | null
    return formatChange(value?.document ?? null, format)
  } catch {
    return null
  }
}

/** Whether the entry has an arrangement for the screen of the format. */
export const takesFormat = (entry: CatalogEntry, { width, height }: FrameFormat) =>
  entry.constraints.sizes.some(size => size.width === width && size.height === height)

/** The catalogue as a document of this format sees it: durations and limits of the props included. */
export function manifestForFormat(manifest: AnimationManifest, format: FrameFormat): AnimationManifest {
  if (format.name === 'vertical') return manifest
  const own = (entries: CatalogEntry[]) => entries.map(entry => entryForFormat(entry, format.name))
  return { ...manifest, templates: own(manifest.templates), elements: own(manifest.elements) }
}

export type EntryGroups = {
  available: CatalogEntry[]
  /** Another version of the same entry has the arrangement: choose that one. */
  olderVersion: CatalogEntry[]
  /** Drawn for the other screen only. */
  otherScreen: CatalogEntry[]
}

/** What a list of the catalogue offers in this format, and the rest by the reason it cannot be chosen. */
export function groupEntries(entries: readonly CatalogEntry[], format: FrameFormat): EntryGroups {
  const groups: EntryGroups = { available: [], olderVersion: [], otherScreen: [] }
  const ids = new Set(entries.filter(entry => takesFormat(entry, format)).map(entry => entry.id))
  for (const entry of entries) (takesFormat(entry, format) ? groups.available : ids.has(entry.id) ? groups.olderVersion : groups.otherScreen).push(entry)
  return groups
}
