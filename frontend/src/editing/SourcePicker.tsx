import { adPath, navigate, projectPath } from '../shared/navigation'
import type { Project } from '../shared/projectMedia'
import type { VerticalAdSummary } from './ad/adApi'

/** What is open, at the top of the screen, and the way to any other project or ad. `current`: its address. */
export default function SourcePicker({ current, name, projects, ads }: { current: string; name: string; projects: Project[]; ads: VerticalAdSummary[] }) {
  const known = projects.some(project => projectPath(project.id.toLowerCase()) === current) || ads.some(ad => adPath(ad.slug) === current)
  return <label className="desk-picker"><span className="visually-hidden">Projeto ou anúncio para editar</span>
    <select value={current} onChange={event => navigate(event.target.value)}>
      {!known && <option value={current}>{name}</option>}
      {projects.length > 0 && <optgroup label="Projetos">{projects.map(project => <option key={project.id} value={projectPath(project.id.toLowerCase())}>{project.name}</option>)}</optgroup>}
      {ads.length > 0 && <optgroup label="Anúncios verticais">{ads.map(ad => <option key={ad.slug} value={adPath(ad.slug)}>{ad.title ?? ad.slug}{ad.error ? ' (não pode ser lido)' : ''}</option>)}</optgroup>}
    </select>
  </label>
}
