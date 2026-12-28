const origins = { document: 'documento', calculation: 'conta própria' }

/** The title of a source: a link when it is a web page, or what it is when it has no address. */
export function SourceTitle({ source }: { source: { title: string; url?: string | null; origin?: 'document' | 'calculation' | null } }) {
  if (source.url) return <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
  return <span>{source.title}{source.origin && ` (${origins[source.origin]})`}</span>
}
