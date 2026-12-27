import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { DEFAULT_FRAME_FORMAT, FRAME_FORMATS, frameFormat } from '../shared/frameFormats'
import type { FrameFormatName } from '../shared/frameFormats'
import { navigate } from '../shared/navigation'
import { AnimationApiError, animationApi, errorText, isAbort } from './animationApi'
import type { AnimationProject } from './animationApi'
import AnimationWorkspace from './AnimationWorkspace'
import { formatLabel, limitLabel } from './documentFormat'
import { starterDocument } from './documentModel'
import './animation.css'

/**
 * Studio of the animation engine (/animation), separate from the /motion
 * carousel composer. Projects and immutable revisions live in the local API
 * (/api/animation); this page authors, previews and renders them.
 */

export const animationPath = '/animation'

const formatUses: Record<FrameFormatName, string> = {
  vertical: 'Tela em pé: Reels, TikTok e Shorts.',
  horizontal: 'Tela deitada: vídeo longo para YouTube, computador e TV.',
}

function ProjectList() {
  const [projects, setProjects] = useState<AnimationProject[] | null>(null)
  const [error, setError] = useState('')
  const [name, setName] = useState('')
  const [format, setFormat] = useState<FrameFormatName>(DEFAULT_FRAME_FORMAT)
  const [busy, setBusy] = useState(false)
  /** A project created whose first revision was not saved: trying again finishes it instead of creating another. */
  const [pending, setPending] = useState<{ id: string; text: string } | null>(null)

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
      let id = pending?.id
      if (!id) {
        // The API keeps the format only in the document, and a project without a revision is vertical. So any other
        // format is saved at once as revision 1, made before the project so that a missing engine leaves nothing behind.
        const text = format === DEFAULT_FRAME_FORMAT ? null : starterDocument(JSON.parse(await animationApi.manifestText()), frameFormat(format))
        if (text && !(JSON.parse(text) as { scenes: unknown[] }).scenes.length) {
          throw new Error('O motor de animação desta máquina ainda não tem peças para a tela deitada. Rode npm run build em animation/ e tente de novo. Nada foi criado.')
        }
        id = (await animationApi.createProject(name.trim())).id
        if (text) {
          setPending({ id, text })
          await animationApi.saveRevision(id, text, null)
        }
      } else if (pending) {
        await animationApi.saveRevision(id, pending.text, null).catch(err => {
          // Conflict: the first try did reach the API and only its answer was lost. The revision is there.
          if (!(err instanceof AnimationApiError && err.status === 409)) throw err
        })
      }
      navigate(animationPath + '/' + id, from)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return <main className="animation-studio animation-home">
    <h1>Animação</h1>
    <p className="animation-muted">Peças verticais ou horizontais desenhadas pelo motor de animação: documento versionado, prévia quadro a quadro e render local.</p>
    <div className="animation-home-grid">
    <form className="animation-create" onSubmit={event => void create(event)}>
      <label className="animation-field">
        <span className="animation-field-label">Nome da animação</span>
        <input type="text" required maxLength={100} value={name} disabled={!!pending} onChange={event => setName(event.target.value)} />
      </label>
      <fieldset className="animation-formats" disabled={busy || !!pending}>
        <legend>Formato</legend>
        {FRAME_FORMATS.map(item => <label key={item.name} className="animation-format">
          <input type="radio" name="animation-format" value={item.name} checked={format === item.name} onChange={() => setFormat(item.name)} />
          <span className="animation-format-shape" data-format={item.name} aria-hidden="true" />
          <span>
            <strong>{formatLabel(item)}</strong>
            <span className="animation-muted">{formatUses[item.name]} Até {limitLabel(item)}.</span>
          </span>
        </label>)}
        <p className="animation-muted">O formato fica fixo depois de criado. Para trocar, crie outra animação.</p>
      </fieldset>
      <button className="animation-primary" disabled={busy || !name.trim()}>{busy ? 'Criando…' : pending ? 'Tentar gravar de novo' : 'Criar animação'}</button>
    </form>
    <div>
    {pending && error && <p className="animation-note">A animação foi criada, mas o formato horizontal ainda não foi gravado nela. Tente de novo aqui antes de abri-la: sem isso, ela abre como vertical.</p>}
    {error && <p role="alert" className="animation-error">{error}</p>}
    {!projects && !error && <p role="status" className="animation-muted">Carregando as animações…</p>}
    {projects && projects.length === 0 && <p className="animation-muted">Nenhuma animação ainda.</p>}
    {projects && projects.length > 0 && <ul className="animation-project-list">
      {projects.map(project => <li key={project.id}>
        <a href={animationPath + '/' + project.id}>{project.name}</a>
        <span className="animation-muted">{formatLabel(frameFormat(project.format))} · {project.revisionCount} {project.revisionCount === 1 ? 'revisão' : 'revisões'} · atualizada em {new Date(project.updatedAt).toLocaleString('pt-BR')}</span>
      </li>)}
    </ul>}
    </div>
    </div>
  </main>
}

export default function AnimationStudio({ projectId }: { projectId?: string }) {
  return projectId ? <AnimationWorkspace key={projectId} projectId={projectId} /> : <ProjectList />
}
