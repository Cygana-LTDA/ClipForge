import { navigate, projectPath, readLocation, replaceLocation, staysOnPage } from '../shared/navigation'
import { editorClientHeader } from '../shared/editorActivity'

export const editSelection = (method: 'POST' | 'PUT', body: object): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: JSON.stringify(body),
})

export function revisionLink(projectId: string, id?: string, anchor = 'editing-sequence') {
  return projectPath(projectId) + (id ? '?sequenceRevision=' + encodeURIComponent(id) : '') + '#' + anchor
}

/** Which project and version an address shows, whatever the area: '' is the current version. */
const shownAt = (address: string) => {
  const { pathname, searchParams } = new URL(address)
  return `${pathname}?${searchParams.get('sequenceRevision') ?? ''}`.toLowerCase()
}

/**
 * Shows a version that was just saved or chosen, when the person is still where they asked for it. Another area is still there: it is kept,
 * and only another project or another version means that they went elsewhere.
 */
export function showVersion(projectId: string, id: string, from: string) {
  const now = readLocation()
  if (shownAt(now) === shownAt(from)) navigate(revisionLink(projectId, id, new URL(now).hash.slice(1) || undefined))
}

/** After a gesture, an address that named the version before it names the new one. It is the same place, so «Voltar» of the browser does not stop at each gesture. */
export function followVersion(projectId: string, before: string | null, id: string) {
  const now = new URL(readLocation())
  if (now.searchParams.get('sequenceRevision') !== before || !staysOnPage(now, projectPath(projectId))) return
  now.searchParams.set('sequenceRevision', id)
  replaceLocation(now)
}

/** Whether an address still shows the current version of the project, which is the one that takes changes. */
export const showsCurrent = (to: URL, projectId: string, current: string) =>
  staysOnPage(to, projectPath(projectId)) &&
  ['', current].includes(to.searchParams.get('sequenceRevision') ?? '')
