import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'
import DownloadBatchPanel from './projects/DownloadBatchPanel'
import LocalSourceForm from './projects/LocalSourceForm'
import ProjectFrame from './projects/ProjectFrame'
import ProjectLibrary from './projects/ProjectLibrary'
import { projectPath, workspacePaths } from './shared/navigation'
import { API, formatTime, request, requestResponse } from './shared/projectMedia'
import type { Project } from './shared/projectMedia'

const LOCAL_AUTHORIZATION_TYPE = 'Uso próprio'

type AppView = 'dashboard' | 'projects'

function Icon({ name }: { name: 'dashboard' | 'projects' | 'import' | 'spark' | 'video' | 'vertical' | 'captions' | 'export' | 'trash' }) {
  const paths = {
    dashboard: <><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></>,
    projects: <><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H10l2 2h5.5A2.5 2.5 0 0 1 20 9.5v7A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5z"/><path d="m10 11 5 3-5 3z"/></>,
    import: <><path d="M12 16V4m0 0L7 9m5-5 5 5"/><path d="M5 15v4h14v-4"/></>,
    spark: <path d="m12 3 1.6 5.4L19 10l-5.4 1.6L12 17l-1.6-5.4L5 10l5.4-1.6z"/>,
    video: <><rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/></>,
    vertical: <><rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="m11 9.5 3 2.5-3 2.5z"/></>,
    captions: <><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M9 10a2 2 0 1 0 0 4m6-4a2 2 0 1 0 0 4"/></>,
    export: <><path d="M12 4v11m0 0 4-4m-4 4-4-4"/><path d="M5 18v2h14v-2"/></>,
    trash: <><path d="M4 7h16"/><path d="m9 7 .5-3h5l.5 3"/><path d="m6.5 7 .8 13h9.4l.8-13"/><path d="M10 11v5m4-5v5"/></>
  }
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>
}

function App({ view }: { view: AppView }) {
  const [projects, setProjects] = useState<Project[]>([])
  const [projectsLoading, setProjectsLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [importedProjectId, setImportedProjectId] = useState<string>()
  const [error, setError] = useState('')
  const [showImport, setShowImport] = useState(false)
  const [hasOpenedImport, setHasOpenedImport] = useState(false)
  const [importMode, setImportMode] = useState<'file' | 'links'>('links')
  const fileTab = useRef<HTMLButtonElement>(null)
  // Kept until the project is made or another file is chosen, so sending again after a failed answer makes one project.
  const uploadId = useRef('')
  const [deletingProject, setDeletingProject] = useState<Project | null>(null)
  const loadProjects = useCallback(async () => {
    try { setProjects(await request<Project[]>('/projects')) }
    catch { setError(`Não foi possível conectar à API em ${API}. Confira se o backend está em execução.`) }
    finally { setProjectsLoading(false) }
  }, [])

  // Initial data loading is the external synchronization performed by this effect.
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { void loadProjects() }, [loadProjects])

  function importFile() {
    setImportMode('file')
    fileTab.current?.focus()
  }

  function openImport() {
    setHasOpenedImport(true)
    setShowImport(true)
    setError('')
    setImportedProjectId(undefined)
  }

  async function importProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('Enviando e analisando o vídeo…')
    uploadId.current ||= crypto.randomUUID()
    try {
      const data = new FormData(event.currentTarget)
      data.set('requestId', uploadId.current)
      data.set('authorizationConfirmed', data.get('authorizationConfirmed') === 'true' ? 'true' : 'false')
      data.set('authorizationType', LOCAL_AUTHORIZATION_TYPE)
      const response = await requestResponse('/projects', { method: 'POST', body: data })
      const project = await response.json() as Project
      uploadId.current = ''
      setShowImport(false); setImportedProjectId(project.id)
      // 201 is a new project. 200 is the one that an earlier attempt made before its answer was lost: what was typed since then is not in it.
      setMessage(response.status === 201 ? 'Projeto criado com sucesso.'
        : `Este vídeo já tinha chegado na tentativa anterior. O projeto “${project.name}” ficou com os dados daquela vez.`)
      await loadProjects()
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function deleteProject() {
    if (!deletingProject) return
    setBusy(true); setError('')
    try {
      const result = await request<{ name: string; filesRemoved: boolean; warning?: string }>(`/projects/${deletingProject.id}`, { method: 'DELETE' })
      setDeletingProject(null)
      setMessage(result.warning || `Projeto “${result.name}” excluído permanentemente.`)
      await loadProjects()
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  const clipCount = projects.reduce((total, project) => total + (project.clips?.length ?? 0), 0)
  const renderedCount = projects.reduce((total, project) => total + (project.clips?.filter(clip => clip.hasOutput).length ?? 0), 0)
  const transcribedCount = projects.filter(project => project.hasTranscript).length
  const pageTitle = view === 'dashboard' ? 'Visão geral' : 'Projetos'

  return <div className="app-shell">
    <main className={view === 'projects' ? 'projects-main' : 'dashboard-main'}>
      <header className="topbar">
        <h1>{pageTitle}</h1>
        {view === 'projects' && <button className="topbar-import" type="button" onClick={openImport}><Icon name="import"/>Importar vídeo</button>}
      </header>
      {(error || message) && <div className={error ? 'notice error' : 'notice'}>
        <span role={error ? 'alert' : 'status'}>{error || message}</span>
        <div className="notice-actions">
          {!error && importedProjectId && <a href={projectPath(importedProjectId)} onClick={event => {
            if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
              setImportedProjectId(undefined)
              setMessage('')
            }
          }}>Abrir na edição</a>}
          <button type="button" aria-label="Dispensar aviso" onClick={() => { setError(''); setMessage(''); setImportedProjectId(undefined) }}>×</button>
        </div>
      </div>}

      {view === 'dashboard' && <section className="dashboard-page">
        <div className="dashboard-hero">
          <div><h2>Do vídeo longo ao corte pronto.</h2><p>Organize projetos, revise sugestões editoriais e finalize vídeos verticais sem sair do seu computador.</p><div className="hero-actions"><button className="primary" onClick={openImport}><Icon name="import"/>Importar vídeo</button><a className="secondary" href={workspacePaths.projects}>Abrir projetos</a></div></div>
          <div className="hero-visual" aria-hidden="true"><div className="frame frame-back"/><div className="frame frame-front"><span>9:16</span><i/><b/></div></div>
        </div>
        <div className="metric-grid">
          <article><span><Icon name="projects"/></span><div><strong>{projects.length}</strong><small>projetos</small></div></article>
          <article><span><Icon name="captions"/></span><div><strong>{transcribedCount}</strong><small>transcritos</small></div></article>
          <article><span><Icon name="video"/></span><div><strong>{clipCount}</strong><small>cortes criados</small></div></article>
          <article><span><Icon name="export"/></span><div><strong>{renderedCount}</strong><small>prontos para exportar</small></div></article>
        </div>
        <div className="dashboard-grid">
          <section className="card workflow-card"><h2>Produção em quatro etapas</h2><div className="workflow-steps"><article><b>1</b><span><strong>Importe</strong><small>Arquivo local ou link de vídeo autorizado.</small></span></article><article><b>2</b><span><strong>Transcreva</strong><small>Whisper local com palavras sincronizadas.</small></span></article><article><b>3</b><span><strong>Revise e edite</strong><small>Candidatos sugeridos e editor que não altera o original.</small></span></article><article><b>4</b><span><strong>Renderize</strong><small>1080×1920 com FFmpeg e legendas.</small></span></article></div></section>
          <section className="card next-card">{projects[0] ? <><div className="mini-project-visual" aria-hidden="true"><ProjectFrame project={projects[0]} eager /></div><h2>{projects[0].name}</h2><p>{formatTime(projects[0].durationSeconds)} · {projects[0].hasTranscript ? 'transcrição pronta' : 'aguardando transcrição'} · {projects[0].clips?.length ?? 0} cortes</p><a className="secondary full" href={projectPath(projects[0].id)}>Abrir na edição <span aria-hidden="true">→</span></a></> : <><div className="mini-project-visual empty"><Icon name="video"/></div><h2>Seu primeiro projeto começa aqui</h2><p>Importe um vídeo autorizado para iniciar o fluxo local.</p><button className="secondary full" onClick={openImport}>Importar vídeo <span>→</span></button></>}</section>
        </div>
      </section>}

      {view === 'projects' && <ProjectLibrary projects={projects} loading={projectsLoading} failed={!!error}
        formatDuration={formatTime} onDelete={setDeletingProject} deleteIcon={<Icon name="trash" />} />}


    </main>

    {hasOpenedImport && <div hidden={!showImport}><div className="modal-backdrop" onMouseDown={() => !busy && setShowImport(false)}><div className={'modal' + (importMode === 'links' ? ' download-batch-modal' : '')} role="dialog" aria-modal="true" aria-labelledby="import-media-title" onMouseDown={e => e.stopPropagation()}>
      <button className="close" type="button" disabled={busy} aria-label="Fechar importação" onClick={() => setShowImport(false)}>×</button><h2 id="import-media-title">Importar mídia</h2>
      <div className="import-tabs"><button type="button" disabled={busy} className={importMode === 'links' ? 'active' : ''} aria-pressed={importMode === 'links'} onClick={() => setImportMode('links')}>Links de vídeo</button><button type="button" disabled={busy} ref={fileTab} className={importMode === 'file' ? 'active' : ''} aria-pressed={importMode === 'file'} onClick={() => setImportMode('file')}>Arquivo local</button></div>
      {error && <p className="import-error" role="alert">{error}</p>}

      <div hidden={importMode !== 'file'}><LocalSourceForm onVideoAvailable={loadProjects} /></div>
      {importMode === 'file' ? <><p>MP4, MOV ou MKV. O arquivo será copiado para o armazenamento local do ClipForge.</p>
        <form onSubmit={importProject}><label>Arquivo de vídeo<input name="file" type="file" accept=".mp4,.mov,.mkv,video/mp4,video/quicktime" required onChange={() => { uploadId.current = '' }} /></label><label>Nome do projeto<input name="name" placeholder="Opcional" /></label><label>Criador original<input name="originalCreator" placeholder="Nome ou canal" /></label><label>URL ou referência da fonte<input name="sourceReference" placeholder="https://…" /></label><label>Observações sobre a licença<textarea name="authorizationNotes" rows={3} /></label><label className="local-import-authorization"><input type="checkbox" name="authorizationConfirmed" value="true" required />Tenho autorização para usar este vídeo</label><button className="primary full" disabled={busy}>{busy ? 'Importando…' : 'Criar projeto'}</button></form>
      </> : null}
      <div hidden={importMode !== 'links'}><DownloadBatchPanel open={showImport} onVideoAvailable={loadProjects} onImportFile={importFile} /></div>
    </div></div></div>}
    {deletingProject && <div className="modal-backdrop" onMouseDown={() => !busy && setDeletingProject(null)}><div className="modal delete-project-modal" role="alertdialog" aria-modal="true" aria-labelledby="delete-project-title" onMouseDown={event => event.stopPropagation()}><button className="close" type="button" aria-label="Fechar" disabled={busy} onClick={() => setDeletingProject(null)}>×</button><h2 id="delete-project-title">Excluir “{deletingProject.name}”?</h2><p>O vídeo original, a transcrição, os candidatos, cortes, revisões, renders e métricas vinculadas serão removidos deste computador. Esta ação não pode ser desfeita.</p><div className="delete-modal-actions"><button className="secondary" disabled={busy} onClick={() => setDeletingProject(null)}>Cancelar</button><button className="danger-confirm" disabled={busy} onClick={deleteProject}>{busy ? 'Excluindo…' : 'Excluir projeto'}</button></div></div></div>}
  </div>
}

export default App
