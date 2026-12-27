import { useCallback, useEffect, useState } from 'react'
import { navigate, projectPath, workspacePaths } from '../shared/navigation'
import { formatTime, request } from '../shared/projectMedia'
import type { Project } from '../shared/projectMedia'
import EditingShell from './EditingShell'
import ProjectEditor from './ProjectEditor'
import './EditingStudio.css'

export default function EditingStudio({ projectId }: { projectId?: string }) {
  const [projects, setProjects] = useState<Project[] | null>(null)
  const [error, setError] = useState('')

  const loadProjects = useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await request<Project[]>('/projects', { signal })
      if (signal?.aborted) return
      setProjects(list)
      setError('')
    } catch (reason) {
      if (!signal?.aborted) setError((reason as Error).message)
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    // The list is shared by the editor picker and its per-project route.
    // oxlint-disable-next-line react/set-state-in-effect
    void loadProjects(controller.signal)
    return () => controller.abort()
  }, [loadProjects])

  const selected = projects?.find(project => project.id.toLowerCase() === projectId)
  return <EditingShell>
    <main className={projectId && 'editing-main'}>
      <header className="topbar editing-header">
        {projectId && <a className="back-link" href={workspacePaths.editing}>← Escolher outro projeto</a>}
        <h1>Edição</h1>
        {projectId && projects?.length ? <label className="editing-picker">Projeto para editar
          <select value={projectId} onChange={event => navigate(projectPath(event.target.value))}>
            {!selected && <option value={projectId}>Projeto atual</option>}
            {projects.map(project => <option key={project.id} value={project.id.toLowerCase()}>{project.name}</option>)}
          </select>
        </label> : null}
      </header>
      {error && <div className="notice error">
        <span role="alert">Não foi possível listar os projetos. {error}</span>
        <button type="button" className="secondary" onClick={() => void loadProjects()}>Tentar novamente</button>
      </div>}
      {projectId ? <ProjectEditor key={projectId} projectId={projectId} onChanged={loadProjects} /> : <section className="editing-sources" aria-labelledby="editing-sources-title">
        <h2 id="editing-sources-title">Projetos disponíveis</h2>
        {projects == null && !error && <p className="workspace-loading" role="status">Carregando projetos…</p>}
        {projects?.length === 0 && <p>Importe um vídeo em <a href={workspacePaths.projects}>Projetos</a> para começar a edição.</p>}
        {!!projects?.length && <ul>
          {projects.map(project => <li key={project.id}>
            <a href={projectPath(project.id)}>
              <span><strong>{project.name}</strong><small>{project.originalFileName} · {formatTime(project.durationSeconds)}</small></span>
              <small>{project.hasTranscript ? 'Transcrição pronta' : 'Aguardando transcrição'}</small>
              <span aria-hidden="true">→</span>
            </a>
          </li>)}
        </ul>}
      </section>}
    </main>
  </EditingShell>
}
