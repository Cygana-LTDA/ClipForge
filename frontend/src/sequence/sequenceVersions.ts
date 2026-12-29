import { projectPath } from '../shared/navigation'
import { editorClientHeader } from '../shared/editorActivity'
import { areas } from './tools/tools'

export const editSelection = (method: 'POST' | 'PUT', body: object): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: JSON.stringify(body),
})

export function revisionLink(projectId: string, id?: string, anchor = 'editing-sequence') {
  return projectPath(projectId) + (id ? '?sequenceRevision=' + encodeURIComponent(id) : '') + '#' + anchor
}

/** The area where the person was, so saving a colour does not leave «Cor». */
export const anchorOf = (location: string) => areas.find(area => new URL(location).hash === '#' + area.anchor)?.anchor
