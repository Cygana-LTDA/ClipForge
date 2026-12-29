import { projectPath } from '../shared/navigation'
import { editorClientHeader } from '../shared/editorActivity'

export const editSelection = (method: 'POST' | 'PUT', body: object): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: JSON.stringify(body),
})

export function revisionLink(projectId: string, id?: string) {
  return projectPath(projectId) + (id ? '?sequenceRevision=' + encodeURIComponent(id) : '') + '#editing-sequence'
}
