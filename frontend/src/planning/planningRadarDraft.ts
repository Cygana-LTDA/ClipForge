import { modes, radarDownload } from '../radar/radarApi'
import type { IdeaEntry } from '../radar/radarApi'
import type { PlanDocument } from './videoPlanningApi'

export function radarIdeaDraft(entry: IdeaEntry): Partial<PlanDocument> {
  const id = entry.mode + '/' + entry.key + ' · pesquisa ' + entry.runId
  return {
    title: entry.idea.title.slice(0, 160),
    theme: entry.idea.theme.slice(0, 400),
    audience: entry.idea.audience.slice(0, 400),
    synopsis: entry.idea.videoIdea.slice(0, 4000),
    script: entry.idea.script?.slice(0, 65_536),
    notes: ['Gancho: ' + entry.idea.hook, 'Formato: ' + entry.idea.format, entry.idea.rationale].join('\n\n').slice(0, 16_384),
    materials: [{
      id: crypto.randomUUID(), title: 'Pesquisa do Radar de Conteúdo', kind: 'research',
      description: id + ' · ' + entry.researchedAt, reference: radarDownload('/runs/' + entry.runId + '/report'),
      source: 'Radar · ' + modes[entry.mode],
    }],
  }
}
