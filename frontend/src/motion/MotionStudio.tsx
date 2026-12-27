import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { json, request } from './api'
import MotionEditor from './MotionEditor'
import { FRAME_FORMATS, blankComposition, exampleComposition } from './defaults'
import type { FrameFormat } from './defaults'
import type { Project, Workspace } from './types'
import './motion.css'
import { navigate } from '../shared/navigation'

export const motionPath = '/motion'

export default function MotionStudio({ projectId }: { projectId?: string }) {
  const [projects, setProjects] = useState<Project[]>([])
  const [workspace, setWorkspace] = useState<Workspace>()
  const [name, setName] = useState('')
  const [example, setExample] = useState(false)
  const [format, setFormat] = useState<FrameFormat>('4:5')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    const load = projectId
      ? request<Workspace>(motionPath + '/projects/' + projectId, options).then(setWorkspace)
      : request<Project[]>(motionPath + '/projects', options).then(setProjects)
    void load.catch(err => { if (!controller.signal.aborted) setError(err.message) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [projectId])

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError('')
    const from = window.location.href
    try {
      const project = await request<Workspace>(motionPath + '/projects', json('POST', {
        name, document: example ? exampleComposition(format) : blankComposition(format),
      }))
      navigate(motionPath + '/' + project.project.id, from)
      setBusy(false)
    } catch (err) { setError((err as Error).message); setBusy(false) }
  }

  return <main className="motion-studio">
    {projectId && <nav aria-label="Navegação do compositor"><a href={motionPath}>← Todos os carrosséis</a></nav>}
    {loading && <p role="status">Carregando…</p>}
    {error && <p className="motion-error" role="alert">{error}</p>}
    {workspace && <MotionEditor initial={workspace} />}
    {!projectId && <>
      <h1>Carrossel em vídeo</h1>
      <div className="motion-home"><form className="motion-create" onSubmit={event => void create(event)}>
        <label>Nome do carrossel<input type="text" maxLength={100} required value={name} onChange={event => setName(event.target.value)} /></label>
        <label>Formato do quadro<select value={format} onChange={event => setFormat(event.target.value as FrameFormat)}>
          {FRAME_FORMATS.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
        </select></label>
        <label className="motion-check"><input type="checkbox" checked={example} onChange={event => setExample(event.target.checked)} /> Começar com cenas de exemplo</label>
        <button className="motion-primary" disabled={busy}>Criar carrossel</button>
      </form>
      {projects.length > 0 && <ul className="motion-projects">{projects.map(project =>
        <li key={project.id}><a href={motionPath + '/' + project.id}>{project.name}</a></li>,
      )}</ul>}</div>
    </>}
  </main>
}
