import type { SourceOrigin } from '../../../animation/src/composition/types.ts'

export type { SourceOrigin }

/** What a person reads for each origin of a source that is not a web page. */
export const sourceOrigins: Record<SourceOrigin, string> = { document: 'documento', calculation: 'conta própria' }

/** The title of a source: a link when it is a web page, or what it is when it has no address. */
export function SourceTitle({ source }: { source: { title: string; url?: string | null; origin?: SourceOrigin | null } }) {
  if (source.url) return <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
  return <span>{source.title}{source.origin && ` (${sourceOrigins[source.origin]})`}</span>
}
