import { useState } from 'react'
import type { ReactNode } from 'react'
import { projectPath } from '../shared/navigation'
import ProjectFrame from './ProjectFrame'

type LibraryProject = {
  id: string
  name: string
  originalFileName: string
  originalCreator?: string
  durationSeconds: number
  createdAt?: string
  hasTranscript: boolean
  clips?: { hasOutput: boolean; status: string }[]
}

function situation(project: LibraryProject) {
  if (project.clips?.some(clip => clip.status === 'queued' || clip.status === 'running')) return { label: 'Renderizando', state: 'rendering' }
  if (project.clips?.some(clip => clip.hasOutput)) return { label: 'Exportado', state: 'exported' }
  if (project.clips?.length) return { label: 'Em edição', state: 'editing' }
  if (project.hasTranscript) return { label: 'Transcrição pronta', state: 'ready' }
  return { label: 'Aguardando transcrição', state: 'pending' }
}

const searchKey = (value: string) => value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('pt-BR')
const dateFormat = new Intl.DateTimeFormat('pt-BR', { day: 'numeric', month: 'short' })
const clipCount = (project: LibraryProject) => {
  const count = project.clips?.length ?? 0
  return count + (count === 1 ? ' corte' : ' cortes')
}

function Situation({ project }: { project: LibraryProject }) {
  const { label, state } = situation(project)
  return <span className="library-situation" data-state={state}>{label}</span>
}

export default function ProjectLibrary<T extends LibraryProject>({ projects, loading, failed, formatDuration, onDelete, deleteIcon }: {
  projects: T[]
  loading: boolean
  failed: boolean
  formatDuration: (duration: number) => string
  onDelete: (project: T) => void
  deleteIcon: ReactNode
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [focusId, setFocusId] = useState('')
  const focused = projects.find(project => project.id === focusId) ?? projects[0]
  const search = searchKey(query.trim())
  const visible = projects.filter(project => {
    const exported = situation(project).state === 'exported'
    return searchKey(project.name).includes(search) && (filter === 'all' || (filter === 'exported' ? exported : !exported))
  })

  return <section className="projects-page">
    {loading && <p className="workspace-loading" role="status">Carregando projetos…</p>}
    {focused && <section className="project-focus" aria-labelledby="project-in-focus">
      <div className="project-artwork" aria-hidden="true">
        <ProjectFrame project={focused} eager />
        <span className="project-duration">{formatDuration(focused.durationSeconds)}</span>
      </div>
      <div className="project-focus-copy">
        <div>
          <p className="project-context">Projeto em foco</p>
          <h2 id="project-in-focus">{focused.name}</h2>
          <p className="project-context">{focused.originalCreator || focused.originalFileName} · {clipCount(focused)}</p>
        </div>
        <div className="project-focus-actions">
          <Situation project={focused} />
          <a className="primary" href={projectPath(focused.id)}>Abrir na edição</a>
        </div>
      </div>
    </section>}
    {!!projects.length && <section className="project-library" aria-labelledby="project-library-title">
      <div className="project-library-heading">
        <div><h2 id="project-library-title">Biblioteca</h2><span aria-live="polite">{visible.length} {visible.length === 1 ? 'projeto' : 'projetos'}</span></div>
        <div className="project-library-filters">
          <input type="search" aria-label="Buscar projetos" placeholder="Buscar projetos" value={query} onChange={event => setQuery(event.target.value)} />
          <select aria-label="Filtrar por situação" value={filter} onChange={event => setFilter(event.target.value)}>
            <option value="all">Todos</option>
            <option value="progress">Em andamento</option>
            <option value="exported">Exportados</option>
          </select>
        </div>
      </div>
      <div className="project-library-labels" aria-hidden="true"><span>Projeto</span><span>Situação</span><span>Importado</span></div>
      <ul className="project-library-list">
        {visible.map(project => <li key={project.id} data-current={project.id === focused?.id}>
          <button type="button" className="project-library-select" aria-pressed={project.id === focused?.id} onClick={() => setFocusId(project.id)}>
            <span className="project-library-identity">
              <ProjectFrame project={project} />
              <span><strong>{project.name}</strong><small>{formatDuration(project.durationSeconds)} · {clipCount(project)}</small></span>
            </span>
            <Situation project={project} />
            <span className="project-library-date">{project.createdAt ? dateFormat.format(new Date(project.createdAt)) : '—'}</span>
          </button>
          <button type="button" className="delete-project-button" aria-label={'Excluir ' + project.name} onClick={() => onDelete(project)}>{deleteIcon}</button>
        </li>)}
      </ul>
      {!visible.length && <p className="project-library-empty">Nenhum projeto encontrado.</p>}
    </section>}
    {!loading && !projects.length && !failed && <p className="project-library-empty">Importe um vídeo autorizado para criar seu primeiro projeto.</p>}
  </section>
}
