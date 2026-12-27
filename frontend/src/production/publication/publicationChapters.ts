import type { PublicationChapter, ScriptPlace } from './productionPublicationApi'

/** Limit of PublicationEditorial.cs. */
export const maximumChapters = 100

/** The API only accepts chapters in script order, so every change ends here. */
function inScriptOrder(chapters: PublicationChapter[], places: ScriptPlace[]) {
  const position = new Map(places.map((place, index) => [place.paragraphId, index]))
  return [...chapters].sort((a, b) => (position.get(a.paragraphId) ?? places.length) - (position.get(b.paragraphId) ?? places.length))
}

/** Places where the chapter at `index` can start: its own and the ones no other chapter uses. */
export function chapterPlaces(chapters: PublicationChapter[], places: ScriptPlace[], index = -1) {
  const taken = new Set(chapters.filter((_, position) => position !== index).map(chapter => chapter.paragraphId))
  return places.filter(place => !taken.has(place.paragraphId))
}

/** A new chapter starts at the first free paragraph after the last chapter, or at the first free one of the script. */
export function addChapter(chapters: PublicationChapter[], places: ScriptPlace[]) {
  const free = chapterPlaces(chapters, places)
  if (!free.length || chapters.length >= maximumChapters) return { chapters }
  const last = places.findIndex(place => place.paragraphId === chapters.at(-1)?.paragraphId)
  const place = free.find(item => places.indexOf(item) > last) ?? free[0]
  const added = { paragraphId: place.paragraphId, title: place.sectionTitle.replace(/[<>]/g, '').trim().slice(0, 100) }
  return { chapters: inScriptOrder([...chapters, added], places), added: added.paragraphId }
}

export function moveChapter(chapters: PublicationChapter[], places: ScriptPlace[], index: number, paragraphId: string) {
  return inScriptOrder(chapters.map((chapter, position) => position === index ? { ...chapter, paragraphId } : chapter), places)
}
