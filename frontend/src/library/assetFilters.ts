// What the library screen decides without React: the filters and their choices. The search itself belongs to
// `python -m library`, so the screen and the terminal find the same items.
export type LibraryItem = {
  id: string; module: string; kind: string; title: string; summary: string; tags: string[]; style: string
  owner: string; license: string; version: string; source: string; approved: boolean
  hasPicture: boolean
  /** Why there is no picture, when the command that makes them said it. */
  withoutPicture: string
}
export type LibraryAnswer = { kinds: Record<string, string>; items: LibraryItem[]; notices: string[] }
export type LibrarySearch = { ids: string[]; only: string; notice: string }

export const facets = ['kind', 'style', 'owner', 'license'] as const
export type Facet = (typeof facets)[number]
export type Filters = Record<Facet, string>
export const noFilters: Filters = { kind: '', style: '', owner: '', license: '' }
/** A card that says nothing is a choice too; the empty string already means «todos». */
export const unsaid = '?'

/** «CC-BY-4.0, com crédito a Fulano» is one choice of licence, not one per author. */
export function facetValue(item: LibraryItem, facet: Facet) {
  const value = facet === 'license' ? item.license.split(/[;,]/)[0].trim() : item[facet]
  return value || unsaid
}

const ownerNames: Record<string, string> = { livre: 'Livre para qualquer canal', usuario: 'Usuário' }

export function facetLabel(facet: Facet, value: string, kinds: Record<string, string>) {
  if (value === unsaid) return 'Não dito'
  const label = facet === 'kind' ? kinds[value] ?? value : facet === 'owner' ? ownerNames[value] ?? value : value
  return label.charAt(0).toLocaleUpperCase('pt-BR') + label.slice(1)
}

function passes(item: LibraryItem, filters: Filters, except?: Facet) {
  return facets.every(facet => facet === except || !filters[facet] || facetValue(item, facet) === filters[facet])
}

/** The items of the search, in its order, that pass every filter; without a search, all of them in the library's order. */
export function visibleItems(items: LibraryItem[], filters: Filters, found: string[] | null) {
  if (!found) return items.filter(item => passes(item, filters))
  const byId = new Map(items.map(item => [item.id, item]))
  return found.flatMap(id => byId.get(id) ?? []).filter(item => passes(item, filters))
}

/** Choices of one filter with how many items each would show, given the other filters. The chosen one never disappears. */
export function facetChoices(items: LibraryItem[], filters: Filters, facet: Facet, kinds: Record<string, string>) {
  const counts = new Map<string, number>()
  if (filters[facet]) counts.set(filters[facet], 0)
  for (const item of items) {
    if (!passes(item, filters, facet)) continue
    const value = facetValue(item, facet)
    counts.set(value, (counts.get(value) ?? 0) + 1)
  }
  return [...counts].map(([value, count]) => ({ value, count, label: facetLabel(facet, value, kinds) }))
    .sort((a, b) => Number(a.value === unsaid) - Number(b.value === unsaid) || a.label.localeCompare(b.label, 'pt-BR'))
}
