import { navigate, projectPath, readLocation } from '../shared/navigation'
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

/** Whether an address still shows the current version of the project, which is the one that takes changes. */
export const showsCurrent = (to: URL, projectId: string, current: string) =>
  [projectPath(projectId), window.location.pathname].some(path => path.toLowerCase() === to.pathname.toLowerCase()) &&
  ['', current].includes(to.searchParams.get('sequenceRevision') ?? '')
