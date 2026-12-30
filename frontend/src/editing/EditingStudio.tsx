import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { adPath, movedAd, projectPath, readLocation, replaceLocation, workspacePaths } from '../shared/navigation'
import { formatTime, reasonToTell, request } from '../shared/projectMedia'
import type { Project } from '../shared/projectMedia'
import AdList from './ad/AdList'
import { useAds } from './ad/useAds'
import EditingShell from './EditingShell'
import ProjectEditor from './ProjectEditor'
import SourcePicker from './SourcePicker'
import './EditingStudio.css'

// Whoever only edits projects does not load the screen of the ads.
const AdDesk = lazy(() => import('./ad/AdDesk'))

export default function EditingStudio({ projectId, ad }: { projectId?: string; ad?: string }) {
  const [projects, setProjects] = useState<Project[] | null>(null)
  const [error, setError] = useState('')
  const ads = useAds(ad ?? projectId ?? '')
  // An address of the old screen of the ads becomes the one of today, and «Voltar» does not go by it.
  useEffect(() => {
    const moved = movedAd(readLocation())
    if (moved) replaceLocation(moved)
  }, [ad])

  const loadProjects = useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await request<Project[]>('/projects', { signal })
      if (signal?.aborted) return
      setProjects(list)
      setError('')
    } catch (reason) {
      if (!signal?.aborted) setError(reasonToTell(reason))
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    // The list is shared by the editor picker and its per-project route.
    // oxlint-disable-next-line react/set-state-in-effect
    void loadProjects(controller.signal)
    return () => controller.abort()
  }, [loadProjects])

  const failure = error && <div className="notice error">
    <span role="alert">Não foi possível listar os projetos. {error}</span>
    <button type="button" className="secondary" onClick={() => void loadProjects()}>Tentar de novo</button>
  </div>
  const picker = (current: string, name: string) => projects?.length || ads.ads?.length ? <SourcePicker current={current} name={name} projects={projects ?? []} ads={ads.ads ?? []} /> : undefined
  if (ad) return <EditingShell>
    <main className="editing-main">
      <Suspense fallback={<p className="workspace-loading" role="status">Abrindo o anúncio…</p>}><AdDesk key={ad} slug={ad} picker={picker(adPath(ad), 'Anúncio atual')} /></Suspense>
    </main>
  </EditingShell>
  if (projectId) return <EditingShell>
    <main className="editing-main">
      <ProjectEditor key={projectId} projectId={projectId} failure={failure} onChanged={loadProjects} picker={picker(projectPath(projectId), 'Projeto atual')} />
    </main>
  </EditingShell>
  return <EditingShell>
    <main>
      <header className="topbar editing-header"><h1>Edição</h1></header>
      {failure}
      <div className="editing-choices">
        <section className="editing-sources" aria-labelledby="editing-sources-title">
          <header><h2 id="editing-sources-title">Projetos</h2></header>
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
        </section>
        <AdList {...ads} />
      </div>
    </main>
  </EditingShell>
}
