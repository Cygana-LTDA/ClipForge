import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { navigate } from '../navigation'
import { animationApi, errorText, isAbort } from './animationApi'
import type { AnimationProject } from './animationApi'
import AnimationWorkspace from './AnimationWorkspace'
import './animation.css'

/**
 * Studio of the animation engine (/animation), separate from the /motion
 * carousel composer. Projects and immutable revisions live in the local API
 * (/api/animation); this page authors, previews and renders them.
 */

export const animationPath = '/animation'

function ProjectList() {
  const [projects, setProjects] = useState<AnimationProject[] | null>(null)
  const [error, setError] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    animationApi.projects(controller.signal)
      .then(setProjects)
      .catch(err => { if (!isAbort(err)) setError(errorText(err)) })
    return () => controller.abort()
  }, [])

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError('')
    const from = window.location.href
    try {
      const project = await animationApi.createProject(name.trim())
      navigate(animationPath + '/' + project.id, from)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return <main className="animation-studio animation-home">
    <h1>Animação</h1>
    <p className="animation-muted">Peças verticais 1080 × 1920 desenhadas pelo motor de animação: documento versionado, prévia quadro a quadro e render local.</p>
    <form className="animation-create" onSubmit={event => void create(event)}>
      <label className="animation-field">
        <span className="animation-field-label">Nome da animação</span>
        <input type="text" required maxLength={100} value={name} onChange={event => setName(event.target.value)} />
      </label>
      <button className="animation-primary" disabled={busy || !name.trim()}>{busy ? 'Criando…' : 'Criar animação'}</button>
    </form>
    {error && <p role="alert" className="animation-error">{error}</p>}
    {!projects && !error && <p role="status" className="animation-muted">Carregando as animações…</p>}
    {projects && projects.length === 0 && <p className="animation-muted">Nenhuma animação ainda.</p>}
    {projects && projects.length > 0 && <ul className="animation-project-list">
      {projects.map(project => <li key={project.id}>
        <a href={animationPath + '/' + project.id}>{project.name}</a>
        <span className="animation-muted">{project.revisionCount} {project.revisionCount === 1 ? 'revisão' : 'revisões'} · atualizada em {new Date(project.updatedAt).toLocaleString('pt-BR')}</span>
      </li>)}
    </ul>}
  </main>
}

export default function AnimationStudio({ projectId }: { projectId?: string }) {
  return projectId ? <AnimationWorkspace key={projectId} projectId={projectId} /> : <ProjectList />
}
