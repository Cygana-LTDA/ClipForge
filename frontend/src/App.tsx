import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'
import CandidateReviewPanel from './CandidateReviewPanel'
import ClipEditor from './ClipEditor'
import AutomationPanel from './AutomationPanel'

const API = 'http://127.0.0.1:5187/api'
const LOCAL_AUTHORIZATION_TYPE = 'Uso próprio'

type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean' | 'custom'
type CaptionStyleOptions = { fontName?: string; textColor?: string; highlightColor?: string; fontSize?: number; position?: 'top' | 'center' | 'bottom' }
type Clip = { id: string; sequenceNumber: number; title: string; description: string; startSeconds: number; endSeconds: number; subtitlesEnabled: boolean; captionStyle: CaptionStyle; captionStyleOptions: CaptionStyleOptions; status: string; hasOutput: boolean; errorMessage?: string }
type Project = { id: string; name: string; originalFileName: string; durationSeconds: number; width: number; height: number; fps: number; videoCodec: string; audioCodec?: string; hasAudio: boolean; fileSizeBytes: number; hasTranscript: boolean; originalCreator?: string; sourceReference?: string; authorizationType?: string; authorizationNotes?: string; clips?: Clip[] }
type Segment = { start: number; end: number; text: string }
type Transcript = { language: string; wordTimestamps?: boolean; segments: Segment[] }
type Job = { id: string; kind: string; status: string; progress: number; errorMessage?: string; projectId?: string; stage?: string; downloadedBytes?: number; totalBytes?: number; speedBytesPerSecond?: number; etaSeconds?: number; activityAt?: string }
type Dependency = { name: string; required: boolean; installed: boolean; version?: string; note?: string }
type YoutubeMetadata = { provider: 'youtube' | 'twitch'; id: string; title: string; durationSeconds: number; thumbnailUrl?: string; uploader?: string; description?: string; webpageUrl: string; viewCount?: number; liveStatus?: string; availableQualities: string[] }
type MonitoredChannel = { id: string; creatorName: string; name: string; canonicalUrl: string; isActive: boolean; pollIntervalMinutes: number; includeShorts: boolean; minimumDurationSeconds: number; nextPollAt: string; lastAttemptAt?: string; lastSuccessAt?: string; lastError?: string; consecutiveFailures: number }
type Discovery = { id: string; monitoredChannelId: string; channelName: string; url: string; title: string; thumbnailUrl?: string; durationSeconds?: number; publishedAt?: string; mediaType: string; liveStatus: string; editorialState: string; priority: number; priorityReason: string; projectId?: string; lastJobId?: string; downloadStatus?: string }

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error || body.detail || `Falha na requisição (${response.status})`)
  }
  return response.json() as Promise<T>
}

function formatTime(seconds: number) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}

function formatBytes(value?: number) {
  if (value == null) return '—'
  const units = ['B', 'KB', 'MB', 'GB']; let unit = 0; let amount = value
  while (amount >= 1024 && unit < units.length - 1) { amount /= 1024; unit++ }
  return `${amount.toFixed(unit ? 1 : 0)} ${units[unit]}`
}

const jobLabel = (kind: string) => kind === 'transcribe' ? 'Transcrição' : kind === 'render' ? 'Renderização' : 'Download'
const transcriptionStage = (stage?: string) => stage === 'extracting_audio' ? 'Extraindo áudio' : stage === 'loading_model' ? 'Carregando modelo Whisper' : stage === 'finalizing' ? 'Finalizando arquivos' : 'Transcrevendo áudio'
const activityLabel = (value?: string) => value ? `último sinal às ${new Date(value).toLocaleTimeString('pt-BR')}` : 'aguardando primeiro sinal'
const captionStyleLabels: Record<CaptionStyle, string> = { karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean', custom: 'Personalizado' }
const defaultCaptionOptions: CaptionStyleOptions = { fontName: 'Arial', textColor: '#FFFFFF', highlightColor: '#FFE800', fontSize: 68, position: 'bottom' }

function CaptionStylePreview({ style, options = defaultCaptionOptions }: { style: CaptionStyle; options?: CaptionStyleOptions }) {
  const custom = style === 'custom' ? { color: options.textColor, fontFamily: options.fontName, fontSize: `${Math.max(12, (options.fontSize || 68) / 3)}px`, top: options.position === 'top' ? '18%' : options.position === 'center' ? '48%' : undefined, bottom: options.position === 'bottom' ? '15%' : undefined } : undefined
  return <div className={`caption-style-preview style-${style}`}><span style={custom}>LEGENDAS <b style={style === 'custom' ? { color: options.highlightColor } : undefined}>DINÂMICAS</b></span></div>
}

type AppView = 'dashboard' | 'projects' | 'editor' | 'monitoring'

function Icon({ name }: { name: 'dashboard' | 'projects' | 'monitoring' | 'import' | 'spark' | 'video' | 'vertical' | 'captions' | 'export' | 'back' | 'trash' }) {
  const paths = {
    dashboard: <><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></>,
    projects: <><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H10l2 2h5.5A2.5 2.5 0 0 1 20 9.5v7A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5z"/><path d="m10 11 5 3-5 3z"/></>,
    monitoring: <><path d="M4 17v-5a8 8 0 0 1 16 0v5"/><path d="M8 17v-5a4 4 0 0 1 8 0v5"/><path d="M12 17v.01"/></>,
    import: <><path d="M12 16V4m0 0L7 9m5-5 5 5"/><path d="M5 15v4h14v-4"/></>,
    spark: <path d="m12 3 1.6 5.4L19 10l-5.4 1.6L12 17l-1.6-5.4L5 10l5.4-1.6z"/>,
    video: <><rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/></>,
    vertical: <><rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="m11 9.5 3 2.5-3 2.5z"/></>,
    captions: <><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M9 10a2 2 0 1 0 0 4m6-4a2 2 0 1 0 0 4"/></>,
    export: <><path d="M12 4v11m0 0 4-4m-4 4-4-4"/><path d="M5 18v2h14v-2"/></>,
    back: <path d="m15 18-6-6 6-6"/>,
    trash: <><path d="M4 7h16"/><path d="m9 7 .5-3h5l.5 3"/><path d="m6.5 7 .8 13h9.4l.8-13"/><path d="M10 11v5m4-5v5"/></>
  }
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>
}

function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [selected, setSelected] = useState<Project | null>(null)
  const [transcript, setTranscript] = useState<Transcript | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [showImport, setShowImport] = useState(false)
  const [importMode, setImportMode] = useState<'file' | 'youtube'>('youtube')
  const [youtubeUrl, setYoutubeUrl] = useState('')
  const [youtubeMetadata, setYoutubeMetadata] = useState<YoutubeMetadata | null>(null)
  const [dependencies, setDependencies] = useState<Dependency[]>([])
  const [activeJob, setActiveJob] = useState<Job | null>(null)
  const [processingJob, setProcessingJob] = useState<Job | null>(null)
  const [view, setView] = useState<AppView>('dashboard')
  const [channels, setChannels] = useState<MonitoredChannel[]>([])
  const [discoveries, setDiscoveries] = useState<Discovery[]>([])
  const [discoveryState, setDiscoveryState] = useState('discovered')
  const [discoveryType, setDiscoveryType] = useState('')
  const [discoveryChannel, setDiscoveryChannel] = useState('')
  const [discoveryMinimum, setDiscoveryMinimum] = useState('')
  const [showChannelForm, setShowChannelForm] = useState(false)
  const [approval, setApproval] = useState<Discovery | null>(null)
  const [editingClipId, setEditingClipId] = useState('')
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>('karaoke')
  const [captionOptions, setCaptionOptions] = useState<CaptionStyleOptions>(defaultCaptionOptions)
  const [deletingProject, setDeletingProject] = useState<Project | null>(null)
  const playerRef = useRef<HTMLVideoElement>(null)
  const previewEndRef = useRef<number | null>(null)

  const loadProjects = useCallback(async () => {
    try { setProjects(await request<Project[]>('/projects')) }
    catch { setError('Não foi possível conectar à API. Inicie o backend na porta 5187.') }
  }, [])

  const loadProject = useCallback(async (id: string) => {
    previewEndRef.current = null
    const [project, active] = await Promise.all([
      request<Project>(`/projects/${id}`),
      request<{ job: Job | null }>(`/projects/${id}/jobs/active`)
    ])
    setSelected(project)
    setProcessingJob(active.job)
    if (project.hasTranscript) {
      const response = await fetch(`${API}/projects/${id}/transcript`)
      setTranscript(response.ok ? await response.json() : null)
    } else setTranscript(null)
  }, [])

  async function openProject(id: string) {
    setView('editor'); setEditingClipId(''); setError('')
    try { await loadProject(id) } catch (reason) { setError((reason as Error).message) }
  }

  // Initial data loading is the external synchronization performed by this effect.
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { void loadProjects() }, [loadProjects])

  useEffect(() => {
    if (!processingJob || busy || !['queued', 'running'].includes(processingJob.status)) return
    let stopped = false
    let timer = 0
    const poll = async () => {
      timer = window.setTimeout(async () => {
        try {
          const current = await request<Job>(`/jobs/${processingJob.id}`)
          if (stopped) return
          setProcessingJob(current)
          if (['queued', 'running'].includes(current.status)) void poll()
          else {
            setProcessingJob(null)
            if (current.status === 'failed') setError(current.errorMessage || 'O processamento falhou.')
            else if (current.status === 'cancelled') setMessage(`${jobLabel(current.kind)} cancelada.`)
            else {
              setMessage('Processamento concluído.')
              if (current.projectId) await loadProject(current.projectId)
              await loadProjects()
            }
          }
        } catch (reason) {
          if (!stopped) { setProcessingJob(null); setError((reason as Error).message) }
        }
      }, 1200)
    }
    void poll()
    return () => { stopped = true; window.clearTimeout(timer) }
  }, [processingJob, busy, loadProject, loadProjects])

  const loadMonitoring = useCallback(async (state = discoveryState, type = discoveryType, channel = discoveryChannel, minimum = discoveryMinimum) => {
    const params = new URLSearchParams()
    if (state) params.set('state', state); if (type) params.set('type', type); if (channel) params.set('channelId', channel)
    if (minimum) params.set('minimumDuration', minimum)
    const [channelList, mediaList] = await Promise.all([
      request<MonitoredChannel[]>('/monitoring/channels'),
      request<Discovery[]>(`/discoveries${params.size ? `?${params}` : ''}`)
    ])
    setChannels(channelList); setDiscoveries(mediaList)
  }, [discoveryState, discoveryType, discoveryChannel, discoveryMinimum])

  async function openMonitoring() {
    setView('monitoring'); setSelected(null); setError('')
    try { await loadMonitoring() } catch (e) { setError((e as Error).message) }
  }

  async function addChannel(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    try {
      await request('/monitoring/channels', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
        url: data.get('url'), creatorName: data.get('creatorName'), includeShorts: data.get('includeShorts') === 'on',
        pollIntervalMinutes: Number(data.get('pollIntervalMinutes')), minimumDurationSeconds: Number(data.get('minimumDurationSeconds'))
      }) })
      setShowChannelForm(false); setMessage('Canal adicionado e publicações recentes descobertas.'); await loadMonitoring()
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  async function updateChannel(channel: MonitoredChannel, updates: Partial<MonitoredChannel>) {
    setBusy(true); setError('')
    try {
      await request(`/monitoring/channels/${channel.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
        isActive: updates.isActive ?? channel.isActive, includeShorts: updates.includeShorts ?? channel.includeShorts,
        pollIntervalMinutes: updates.pollIntervalMinutes ?? channel.pollIntervalMinutes,
        minimumDurationSeconds: updates.minimumDurationSeconds ?? channel.minimumDurationSeconds
      }) }); await loadMonitoring()
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  async function pollChannel(channel: MonitoredChannel) {
    setBusy(true); setError(''); setMessage(`Consultando ${channel.name}…`)
    try { await request(`/monitoring/channels/${channel.id}/poll`, { method: 'POST' }); setMessage('Consulta concluída.'); await loadMonitoring() }
    catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  async function decideDiscovery(item: Discovery, state: 'discovered' | 'ignored') {
    setBusy(true); setError('')
    try { await request(`/discoveries/${item.id}/decision`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ state }) }); await loadMonitoring() }
    catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  async function approveDiscovery(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!approval) return
    const data = new FormData(event.currentTarget); setBusy(true); setError('')
    try {
      let job = await request<Job>(`/discoveries/${approval.id}/approve`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
        quality: data.get('quality'), authorizationConfirmed: true,
        authorizationType: LOCAL_AUTHORIZATION_TYPE, authorizationNotes: data.get('authorizationNotes')
      }) })
      setApproval(null); setMessage('Download autorizado e colocado na fila.'); setActiveJob(job); await loadMonitoring()
      while (job.status === 'queued' || job.status === 'running') {
        await new Promise(resolve => setTimeout(resolve, 700)); job = await request<Job>(`/jobs/${job.id}`); setActiveJob(job)
      }
      if (job.status === 'failed') throw new Error(job.errorMessage || 'O download falhou.')
      if (job.status === 'cancelled') setMessage('Download cancelado; a descoberta pode ser tentada novamente.')
      else setMessage('Download concluído e projeto criado.')
      await loadMonitoring(); await loadProjects(); setActiveJob(null)
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  async function openImport() {
    setShowImport(true); setError('')
    try { setDependencies(await request<Dependency[]>('/downloads/dependencies')) }
    catch { setDependencies([]) }
  }

  async function watchJob(job: Job, projectId: string) {
    let current = job
    setProcessingJob(current)
    setMessage(`${jobLabel(job.kind)}: na fila`)
    while (current.status === 'queued' || current.status === 'running') {
      await new Promise(resolve => setTimeout(resolve, 1200))
      current = await request<Job>(`/jobs/${current.id}`)
      setProcessingJob(current)
      setMessage(`${jobLabel(current.kind)}: ${current.status} (${current.progress}%)`)
    }
    if (current.status === 'failed') { setProcessingJob(null); throw new Error(current.errorMessage || 'O processamento falhou.') }
    if (current.status === 'cancelled') { setProcessingJob(null); setMessage(`${jobLabel(current.kind)} cancelada.`); return }
    setProcessingJob(null)
    setMessage('Processamento concluído.')
    await loadProject(projectId)
    await loadProjects()
  }

  async function inspectYoutube(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setYoutubeMetadata(null)
    try { setYoutubeMetadata(await request<YoutubeMetadata>('/downloads/metadata', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: youtubeUrl }) })) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function downloadYoutube(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!youtubeMetadata) return
    const data = new FormData(event.currentTarget); setBusy(true); setError(''); setMessage('Preparando download…')
    try {
      let current = await request<Job>('/downloads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: youtubeMetadata.webpageUrl || youtubeUrl, quality: data.get('quality'), authorizationConfirmed: true, authorizationType: LOCAL_AUTHORIZATION_TYPE, authorizationNotes: data.get('authorizationNotes') }) })
      setActiveJob(current)
      while (current.status === 'queued' || current.status === 'running') {
        await new Promise(resolve => setTimeout(resolve, 700))
        current = await request<Job>(`/jobs/${current.id}`); setActiveJob(current)
      }
      if (current.status === 'failed') throw new Error(current.errorMessage || 'O download falhou.')
      if (current.status === 'cancelled') { setMessage('Download cancelado.'); setActiveJob(null); return }
      setMessage('Download concluído e projeto criado.'); setShowImport(false); setYoutubeMetadata(null); setYoutubeUrl(''); setActiveJob(null)
      await loadProjects(); if (current.projectId) await openProject(current.projectId)
    } catch (e) { setError((e as Error).message); setActiveJob(null) }
    finally { setBusy(false) }
  }

  async function cancelDownload() {
    if (!activeJob) return
    try { setActiveJob(await request<Job>(`/jobs/${activeJob.id}/cancel`, { method: 'POST' })); setMessage('Cancelamento solicitado…') }
    catch (e) { setError((e as Error).message) }
  }

  async function importProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('Enviando e analisando o vídeo…')
    try {
      const data = new FormData(event.currentTarget)
      data.set('authorizationConfirmed', 'true')
      data.set('authorizationType', LOCAL_AUTHORIZATION_TYPE)
      const project = await request<Project>('/projects', { method: 'POST', body: data })
      setShowImport(false); await loadProjects(); await openProject(project.id); setMessage('Projeto criado com sucesso.')
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function transcribe() {
    if (!selected) return
    setBusy(true); setError('')
    try { await watchJob(await request<Job>(`/projects/${selected.id}/transcribe`, { method: 'POST' }), selected.id) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function cancelProcessing() {
    if (!processingJob) return
    try {
      const updated = await request<Job>(`/jobs/${processingJob.id}/cancel`, { method: 'POST' })
      setProcessingJob(updated); setMessage('Cancelamento solicitado…')
    } catch (e) { setError((e as Error).message) }
  }

  async function createClip(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return
    setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    try {
      const batch = String(data.get('batch') || '').trim()
      if (batch) {
        const clips = batch.split(/\r?\n/).filter(Boolean).map((line, index) => {
          const [start, end, ...title] = line.split('|').map(value => value.trim())
          if (!start || !end || !Number.isFinite(Number(start)) || !Number.isFinite(Number(end))) throw new Error(`Linha ${index + 1} inválida. Use: início | fim | título opcional`)
          return { title: title.join(' | ') || null, startSeconds: Number(start), endSeconds: Number(end), subtitlesEnabled: true, captionStyle, captionStyleOptions: captionStyle === 'custom' ? captionOptions : null }
        })
        await request(`/projects/${selected.id}/clips/batch`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ clips }) })
        setMessage(`${clips.length} cortes criados e enviados para renderização automática.`)
      } else {
        await request(`/projects/${selected.id}/clips`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: data.get('title') || null, startSeconds: Number(data.get('start')), endSeconds: Number(data.get('end')), subtitlesEnabled: true, captionStyle, captionStyleOptions: captionStyle === 'custom' ? captionOptions : null }) })
        setMessage('Corte criado e enviado para renderização automática.')
      }
      event.currentTarget.reset(); await loadProject(selected.id)
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function deleteProject() {
    if (!deletingProject) return
    setBusy(true); setError('')
    try {
      const result = await request<{ name: string; filesRemoved: boolean; warning?: string }>(`/projects/${deletingProject.id}`, { method: 'DELETE' })
      setDeletingProject(null); setSelected(null); setView('projects')
      setMessage(result.warning || `Projeto “${result.name}” excluído permanentemente.`)
      await loadProjects()
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function retryRender(clip: Clip) {
    if (!selected) return
    setBusy(true); setError('')
    try { await watchJob(await request<Job>(`/clips/${clip.id}/render`, { method: 'POST' }), selected.id) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  function previewCandidate(start: number, end: number) {
    const player = playerRef.current
    if (!player || !Number.isFinite(start) || !Number.isFinite(end) || end <= start) return
    previewEndRef.current = end
    player.currentTime = start
    void player.play().catch(() => undefined)
    player.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const clipCount = projects.reduce((total, project) => total + (project.clips?.length ?? 0), 0)
  const renderedCount = projects.reduce((total, project) => total + (project.clips?.filter(clip => clip.hasOutput).length ?? 0), 0)
  const transcribedCount = projects.filter(project => project.hasTranscript).length
  const transcriptionJob = processingJob?.kind === 'transcribe' && processingJob.projectId === selected?.id ? processingJob : null
  const pageTitle = view === 'dashboard' ? 'Visão geral' : view === 'projects' ? 'Projetos' : view === 'monitoring' ? 'Monitoramento' : selected?.name ?? 'Edição'

  return <div className="app-shell">
    <aside className="sidebar">
      <button className="brand" onClick={() => { setView('dashboard'); setSelected(null) }}><span className="brand-mark"><Icon name="spark"/></span><span>ClipForge</span></button>
      <nav className="main-nav" aria-label="Navegação principal">
        <button className={view === 'dashboard' ? 'active' : ''} onClick={() => { setView('dashboard'); setSelected(null) }}><Icon name="dashboard"/><span>Visão geral</span></button>
        <button className={view === 'projects' || view === 'editor' ? 'active' : ''} onClick={() => { setView('projects'); setSelected(null) }}><Icon name="projects"/><span>Projetos</span><small>{projects.length}</small></button>
        <button className={view === 'monitoring' ? 'active' : ''} onClick={openMonitoring}><Icon name="monitoring"/><span>Monitoramento</span></button>
        <a className="production-mode-link" href="/production"><Icon name="video"/><span>Produção narrativa</span></a>
        <a className="production-mode-link" href="/vertical-ads"><Icon name="vertical"/><span>Anúncios verticais</span></a>
        <a className="production-mode-link" href="/motion"><Icon name="vertical"/><span>Composições verticais</span></a>
      </nav>
      <button className="primary import-button" onClick={openImport}><Icon name="import"/>Importar vídeo</button>
      <div className="sidebar-status"><span className="status-dot"/><div><strong>Processamento local</strong><small>API conectada em 127.0.0.1</small></div></div>
    </aside>

    <main>
      <header className="topbar"><div><span className="eyebrow">ESTÚDIO LOCAL</span><h1>{pageTitle}</h1></div><button className="topbar-import" onClick={openImport}><Icon name="import"/>Novo projeto</button></header>
      {(error || message) && <div className={error ? 'notice error' : 'notice'}>{error || message}<button onClick={() => { setError(''); setMessage('') }}>×</button></div>}

      {view === 'dashboard' && <section className="dashboard-page">
        <div className="dashboard-hero">
          <div><span className="section-kicker">CLIPFORGE STUDIO</span><h2>Do vídeo longo ao corte pronto.</h2><p>Organize projetos, revise sugestões editoriais e finalize vídeos verticais sem sair do seu computador.</p><div className="hero-actions"><button className="primary" onClick={openImport}><Icon name="import"/>Importar vídeo</button><button className="secondary" onClick={() => setView('projects')}>Abrir projetos</button></div></div>
          <div className="hero-visual" aria-hidden="true"><div className="frame frame-back"/><div className="frame frame-front"><span>9:16</span><i/><b/></div></div>
        </div>
        <div className="metric-grid">
          <article><span><Icon name="projects"/></span><div><strong>{projects.length}</strong><small>projetos</small></div></article>
          <article><span><Icon name="captions"/></span><div><strong>{transcribedCount}</strong><small>transcritos</small></div></article>
          <article><span><Icon name="video"/></span><div><strong>{clipCount}</strong><small>cortes criados</small></div></article>
          <article><span><Icon name="export"/></span><div><strong>{renderedCount}</strong><small>prontos para exportar</small></div></article>
        </div>
        <div className="dashboard-grid">
          <section className="card workflow-card"><span className="section-kicker">FLUXO DE TRABALHO</span><h2>Produção em quatro etapas</h2><div className="workflow-steps"><article><b>01</b><span><strong>Importe</strong><small>Arquivo local, YouTube ou fonte monitorada.</small></span></article><article><b>02</b><span><strong>Transcreva</strong><small>Whisper local com palavras sincronizadas.</small></span></article><article><b>03</b><span><strong>Revise e edite</strong><small>Candidatos P3 e editor não destrutivo P4.</small></span></article><article><b>04</b><span><strong>Renderize</strong><small>1080×1920 com FFmpeg e legendas.</small></span></article></div></section>
          <section className="card next-card"><span className="section-kicker">CONTINUE PRODUZINDO</span>{projects[0] ? <><div className="mini-project-visual"><Icon name="video"/></div><h2>{projects[0].name}</h2><p>{formatTime(projects[0].durationSeconds)} · {projects[0].hasTranscript ? 'transcrição pronta' : 'aguardando transcrição'} · {projects[0].clips?.length ?? 0} cortes</p><button className="secondary full" onClick={() => openProject(projects[0].id)}>Abrir projeto <span>→</span></button></> : <><div className="mini-project-visual empty"><Icon name="video"/></div><h2>Seu primeiro projeto começa aqui</h2><p>Importe um vídeo autorizado para iniciar o fluxo local.</p><button className="secondary full" onClick={openImport}>Importar vídeo <span>→</span></button></>}</section>
        </div>
      </section>}

      {view === 'projects' && <section className="projects-page">
        <div className="page-intro"><div><span className="section-kicker">BIBLIOTECA LOCAL</span><h2>Projetos recentes</h2><p>Cada vídeo mantém sua transcrição, candidatos, cortes, revisões e métricas em um espaço próprio.</p></div><button className="primary" onClick={openImport}><Icon name="import"/>Importar vídeo</button></div>
        <div className="project-grid">{projects.map(project => <article className="project-card" key={project.id}>
          <button className="project-cover" onClick={() => openProject(project.id)} aria-label={`Abrir ${project.name}`}><span className="project-format">{project.width && project.height ? `${project.width}×${project.height}` : 'VÍDEO'}</span><span className="play-button">▶</span><div className="cover-lines"><i/><i/><i/></div></button>
          <div className="project-card-body"><div className="project-title-row"><div><h3>{project.name}</h3><p>{project.originalCreator || project.originalFileName}</p></div><span>{formatTime(project.durationSeconds)}</span></div><div className="project-progress"><span className={project.hasTranscript ? 'done' : ''}>Transcrição</span><span className={(project.clips?.length ?? 0) > 0 ? 'done' : ''}>{project.clips?.length ?? 0} cortes</span><span className={project.clips?.some(clip => clip.hasOutput) ? 'done' : ''}>Exportação</span></div><div className="project-card-actions"><button className="secondary" onClick={() => openProject(project.id)}>Abrir e editar <span>→</span></button><button className="delete-project-button" onClick={() => setDeletingProject(project)} aria-label={`Excluir ${project.name}`} title="Excluir projeto"><Icon name="trash"/></button></div></div>
        </article>)}{!projects.length && <div className="empty-projects"><span><Icon name="projects"/></span><h2>Nenhum projeto ainda</h2><p>Importe um arquivo local ou uma URL autorizada para começar.</p><button className="primary" onClick={openImport}>Importar primeiro vídeo</button></div>}</div>
      </section>}

      {view === 'monitoring' && <section className="monitoring">
        {activeJob && <div className="download-progress monitoring-progress"><div><strong>{activeJob.stage === 'postprocessing' ? 'Preparando MP4' : activeJob.stage === 'validating' ? 'Validando mídia' : 'Baixando publicação aprovada'}</strong><span>{activeJob.progress}%</span></div><progress max="100" value={activeJob.progress}/><p>{formatBytes(activeJob.downloadedBytes)}{activeJob.totalBytes ? ` de ${formatBytes(activeJob.totalBytes)}` : ''} · {activeJob.speedBytesPerSecond ? `${formatBytes(activeJob.speedBytesPerSecond)}/s` : 'aguardando progresso'}{activeJob.etaSeconds != null ? ` · ${activeJob.etaSeconds}s restantes` : ''}</p>{(activeJob.status === 'queued' || activeJob.status === 'running') && <button className="danger-button" type="button" onClick={cancelDownload}>Cancelar download</button>}</div>}
        <div className="heading-row"><div><span className="section-kicker">CANAIS</span><h2>Fontes monitoradas</h2></div><button className="primary" onClick={() => setShowChannelForm(true)}>＋ Adicionar canal</button></div>
        <div className="channel-grid">{channels.map(channel => <article className="card channel-card" key={channel.id}>
          <div><span className={`status ${channel.isActive ? 'completed' : ''}`}>{channel.isActive ? 'ativo' : 'pausado'}</span><h3>{channel.name}</h3><p>{channel.creatorName} · a cada {channel.pollIntervalMinutes} min{channel.includeShorts ? ' · Shorts incluídos' : ''}</p></div>
          <dl><div><dt>Última consulta</dt><dd>{channel.lastSuccessAt ? new Date(channel.lastSuccessAt).toLocaleString('pt-BR') : '—'}</dd></div><div><dt>Próxima</dt><dd>{new Date(channel.nextPollAt).toLocaleString('pt-BR')}</dd></div></dl>
          {channel.lastError && <p className="channel-error">{channel.lastError}</p>}
          <div className="channel-actions"><button className="secondary" disabled={busy} onClick={() => pollChannel(channel)}>Consultar agora</button><button className="mini-button" disabled={busy} onClick={() => updateChannel(channel, { isActive: !channel.isActive })}>{channel.isActive ? 'Pausar' : 'Ativar'}</button></div>
        </article>)}{!channels.length && <div className="empty-monitor">Nenhum canal monitorado. Adicione uma URL para descobrir publicações sem baixar mídia.</div>}</div>

        <div className="discoveries-heading"><div><span className="section-kicker">PUBLICAÇÕES</span><h2>Descobertas</h2></div><div className="discovery-filters"><select aria-label="Estado" value={discoveryState} onChange={async e => { const state = e.target.value; setDiscoveryState(state); try { await loadMonitoring(state, discoveryType, discoveryChannel, discoveryMinimum) } catch (error) { setError((error as Error).message) } }}><option value="discovered">Pendentes</option><option value="approved">Aprovadas</option><option value="ignored">Ignoradas</option><option value="">Todos os estados</option></select><select aria-label="Tipo" value={discoveryType} onChange={async e => { const type = e.target.value; setDiscoveryType(type); try { await loadMonitoring(discoveryState, type, discoveryChannel, discoveryMinimum) } catch (error) { setError((error as Error).message) } }}><option value="">Todos os tipos</option><option value="video">Vídeos</option><option value="replay">Replays</option><option value="short">Shorts</option><option value="live">Lives</option><option value="unknown">Desconhecidos</option></select><select aria-label="Canal" value={discoveryChannel} onChange={async e => { const channel = e.target.value; setDiscoveryChannel(channel); try { await loadMonitoring(discoveryState, discoveryType, channel, discoveryMinimum) } catch (error) { setError((error as Error).message) } }}><option value="">Todos os canais</option>{channels.map(channel => <option value={channel.id} key={channel.id}>{channel.name}</option>)}</select><select aria-label="Duração mínima" value={discoveryMinimum} onChange={async e => { const minimum = e.target.value; setDiscoveryMinimum(minimum); try { await loadMonitoring(discoveryState, discoveryType, discoveryChannel, minimum) } catch (error) { setError((error as Error).message) } }}><option value="">Qualquer duração</option><option value="300">5+ minutos</option><option value="600">10+ minutos</option><option value="1200">20+ minutos</option></select></div></div>
        <div className="discovery-grid">{discoveries.map(item => <article className="card discovery-card" key={item.id}>
          {item.thumbnailUrl ? <img src={item.thumbnailUrl} alt="" /> : <div className="discovery-placeholder">▶</div>}
          <div className="discovery-body"><div className="discovery-meta"><span className={`status ${item.editorialState === 'approved' ? 'completed' : ''}`}>{item.editorialState}</span><span>{item.mediaType} · {item.durationSeconds == null ? 'duração desconhecida' : formatTime(item.durationSeconds)}</span></div><h3>{item.title}</h3><p>{item.channelName} · {item.priorityReason}</p>
            <div className="discovery-actions">{item.editorialState === 'discovered' && <><button className="primary" disabled={busy || item.liveStatus === 'is_upcoming'} onClick={() => setApproval(item)}>{item.liveStatus === 'is_live' ? 'Baixar desde o início' : 'Aprovar download'}</button><button className="mini-button" disabled={busy} onClick={() => decideDiscovery(item, 'ignored')}>Ignorar</button></>}{item.editorialState === 'ignored' && <button className="secondary" disabled={busy} onClick={() => decideDiscovery(item, 'discovered')}>Restaurar</button>}{item.editorialState === 'approved' && item.downloadStatus && <span className={`status ${item.downloadStatus}`}>download {item.downloadStatus}</span>}{item.editorialState === 'approved' && item.downloadStatus && ['failed','cancelled'].includes(item.downloadStatus) && <button className="secondary" onClick={() => setApproval(item)}>Tentar novamente</button>}</div>
          </div>
        </article>)}{!discoveries.length && <div className="empty-monitor">Nenhuma descoberta neste filtro.</div>}</div>
      </section>}

      {view === 'editor' && selected && <section className="editor-page">
        <button className="back-link" onClick={() => { setView('projects'); setSelected(null) }}><Icon name="back"/>Todos os projetos</button>
        <div className="project-summary"><div><span className="section-kicker">PROJETO ATIVO</span><h2>{selected.name}</h2><p>{selected.originalCreator || selected.originalFileName} · {formatTime(selected.durationSeconds)} · {selected.width}×{selected.height}</p></div><div className="project-summary-status"><span className={selected.hasTranscript ? 'ready' : ''}>{selected.hasTranscript ? 'Transcrição pronta' : 'Sem transcrição'}</span><span>{selected.clips?.length || 0} cortes</span></div></div>
        <section className="workspace-grid">
          <div className="card player-card"><div className="card-title"><span>Vídeo original</span><small>{selected.width}×{selected.height} · {selected.videoCodec}</small></div><video ref={playerRef} controls src={`${API}/projects/${selected.id}/video`} onTimeUpdate={event => { const end = previewEndRef.current; if (end !== null && event.currentTarget.currentTime >= end) { event.currentTarget.pause(); previewEndRef.current = null } }} /></div>
          <div className="card transcript-card"><div className="card-title"><span>Transcrição</span>{transcript && <div className="transcript-tools"><small>{transcript.language?.toUpperCase()} · {transcript.segments.length} segmentos{transcript.wordTimestamps ? ' · palavras sincronizadas' : ''}</small><button className="mini-button" disabled={busy} onClick={transcribe}>Retranscrever</button></div>}</div>
            {transcriptionJob && <div className="transcription-progress"><div><strong>{transcriptionStage(transcriptionJob.stage)}</strong><span>{transcriptionJob.progress}%</span></div><progress max="100" value={transcriptionJob.progress}/><p><span className="activity-dot"/>Processo ativo · {activityLabel(transcriptionJob.activityAt)}{transcriptionJob.etaSeconds != null ? ` · cerca de ${formatTime(transcriptionJob.etaSeconds)} restantes` : ''}</p><button className="danger-button" type="button" onClick={cancelProcessing}>Cancelar transcrição</button></div>}
            {transcript ? <div className="segments">{transcript.segments.map((s, i) => <button key={i} onClick={() => navigator.clipboard.writeText(s.text)}><time>{formatTime(s.start)}</time><span>{s.text}</span></button>)}</div> : transcriptionJob ? <div className="transcription-waiting"><span>≋</span><p>A transcrição aparecerá aqui assim que for finalizada.</p></div> : <div className="empty"><span>≋</span><h3>Transcrição ainda não criada</h3><p>Whisper será executado localmente em CPU.</p><button className="primary" disabled={busy || !selected.hasAudio} onClick={transcribe}>{selected.hasAudio ? 'Transcrever vídeo' : 'Vídeo sem áudio'}</button></div>}
          </div>
        </section>

        <CandidateReviewPanel projectId={selected.id} onPreview={previewCandidate} onPromoted={() => loadProject(selected.id)}/>

        <section className="card clip-form"><div><span className="section-kicker">NOVO CORTE</span><h2>Defina o trecho</h2><p>Ao criar, o corte entra na fila de renderização com título, descrição, legendas animadas, palavras destacadas e motion graphics.</p></div>
          <form onSubmit={createClip}><label>Título opcional<input name="title" placeholder="Gerado pela transcrição quando vazio" /></label><label>Início (segundos)<input name="start" type="number" min="0" max={selected.durationSeconds} step="0.1" defaultValue="0" required /></label><label>Fim (segundos)<input name="end" type="number" min="0.1" max={selected.durationSeconds} step="0.1" defaultValue={Math.min(60, Math.floor(selected.durationSeconds))} required /></label><label>Layout da legenda<select value={captionStyle} onChange={event => setCaptionStyle(event.target.value as CaptionStyle)}>{(Object.keys(captionStyleLabels) as CaptionStyle[]).map(style => <option value={style} key={style}>{captionStyleLabels[style]}</option>)}</select></label><div className="caption-preset-preview"><CaptionStylePreview style={captionStyle} options={captionOptions}/><small>Prévia do layout selecionado</small></div>{captionStyle === 'custom' && <div className="caption-custom-options"><label>Fonte<input value={captionOptions.fontName} maxLength={60} onChange={event => setCaptionOptions(value => ({ ...value, fontName: event.target.value }))}/></label><label>Texto<input type="color" value={captionOptions.textColor} onChange={event => setCaptionOptions(value => ({ ...value, textColor: event.target.value }))}/></label><label>Destaque<input type="color" value={captionOptions.highlightColor} onChange={event => setCaptionOptions(value => ({ ...value, highlightColor: event.target.value }))}/></label><label>Tamanho<input type="number" min="32" max="100" value={captionOptions.fontSize} onChange={event => setCaptionOptions(value => ({ ...value, fontSize: Number(event.target.value) }))}/></label><label>Posição<select value={captionOptions.position} onChange={event => setCaptionOptions(value => ({ ...value, position: event.target.value as CaptionStyleOptions['position'] }))}><option value="top">Topo</option><option value="center">Centro</option><option value="bottom">Inferior</option></select></label></div>}<label className="batch-input">Criar em lote <small>Uma linha por corte: início | fim | título opcional</small><textarea name="batch" rows={4} placeholder={'0 | 28 | Abertura\n42.5 | 75 | Virada'} /></label><span className="automatic-features">Automático: legendas animadas · destaque de palavras · motion graphics</span><button className="primary" disabled={busy}>Criar e renderizar</button></form>
        </section>

        <section className="clips-section"><div className="heading-row"><div><span className="section-kicker">PRODUÇÃO</span><h2>Cortes do projeto</h2></div><span>{selected.clips?.length || 0} cortes</span></div>
          <div className="clips-grid">{selected.clips?.map(clip => <Fragment key={clip.id}><article className="card clip">
            {clip.hasOutput ? <video controls src={`${API}/clips/${clip.id}/preview`} /> : <div className="clip-placeholder"><span>9:16</span></div>}
            <div className="clip-body"><span className={`status ${clip.status}`}>{clip.status}</span><h3>#{String(clip.sequenceNumber).padStart(2, '0')} · {clip.title}</h3><p>{clip.description}</p><p>{formatTime(clip.startSeconds)} — {formatTime(clip.endSeconds)} · {clip.subtitlesEnabled ? `legendas ${captionStyleLabels[clip.captionStyle] || clip.captionStyle}` : 'motion graphics'}</p>{clip.errorMessage && <p className="clip-error">{clip.errorMessage}</p>}
              <div className="clip-actions"><button className="mini-button" onClick={() => setEditingClipId(current => current === clip.id ? '' : clip.id)}>{editingClipId === clip.id ? 'Fechar editor' : 'Editar'}</button>{clip.hasOutput ? <a className="primary button-link" href={`${API}/clips/${clip.id}/download`}>Baixar MP4</a> : clip.status === 'failed' ? <button className="secondary" disabled={busy} onClick={() => retryRender(clip)}>Tentar novamente</button> : <span className="render-pending">Render automático em andamento</span>}</div>
            </div></article>{editingClipId === clip.id && <ClipEditor clipId={clip.id} projectId={selected.id} projectDuration={selected.durationSeconds} hasAudio={selected.hasAudio} onChanged={() => loadProject(selected.id)}/>}</Fragment>)}{!selected.clips?.length && <div className="empty-clips">Nenhum corte criado. Use o formulário acima para começar.</div>}</div>
        </section>
        <AutomationPanel clipIds={selected.clips?.map(clip => clip.id) ?? []} />
      </section>}
    </main>

    {showImport && <div className="modal-backdrop" onMouseDown={() => !busy && setShowImport(false)}><div className="modal" onMouseDown={e => e.stopPropagation()}><button className="close" disabled={busy} onClick={() => setShowImport(false)}>×</button><span className="section-kicker">NOVO PROJETO</span><h2>Importar vídeo</h2>
      <div className="import-tabs"><button className={importMode === 'youtube' ? 'active' : ''} onClick={() => setImportMode('youtube')}>YouTube ou Twitch</button><button className={importMode === 'file' ? 'active' : ''} onClick={() => setImportMode('file')}>Arquivo local</button></div>

      {importMode === 'file' ? <><p>MP4, MOV ou MKV. O arquivo será copiado para o armazenamento local do ClipForge.</p>
        <form onSubmit={importProject}><label>Arquivo de vídeo<input name="file" type="file" accept=".mp4,.mov,.mkv,video/mp4,video/quicktime" required /></label><label>Nome do projeto<input name="name" placeholder="Opcional" /></label><label>Criador original<input name="originalCreator" placeholder="Nome ou canal" /></label><label>URL ou referência da fonte<input name="sourceReference" placeholder="https://…" /></label><label>Observações sobre a licença<textarea name="authorizationNotes" rows={3} /></label><button className="primary full" disabled={busy}>{busy ? 'Importando…' : 'Criar projeto'}</button></form>
      </> : <><p>Cole uma URL de vídeo, VOD ou clip do YouTube/Twitch. O yt-dlp consulta os metadados e salva um MP4 neste computador.</p>
        {!!dependencies.length && <div className="dependencies">{dependencies.map(item => <span className={item.installed ? 'ok' : item.required ? 'missing' : ''} key={item.name}>{item.installed ? '✓' : item.required ? '!' : '○'} {item.name}<small>{item.version || item.note}</small></span>)}</div>}
        <form className="url-lookup" onSubmit={inspectYoutube}><label>URL do vídeo, VOD ou clip<input type="url" value={youtubeUrl} onChange={e => { setYoutubeUrl(e.target.value); setYoutubeMetadata(null) }} placeholder="https://www.twitch.tv/videos/…" required disabled={busy} /></label><button className="secondary" disabled={busy}>{busy && !activeJob ? 'Consultando…' : 'Consultar'}</button></form>
        {youtubeMetadata && !activeJob && <div className="youtube-result">{youtubeMetadata.thumbnailUrl && <img src={youtubeMetadata.thumbnailUrl} alt="Thumbnail do vídeo" />}<div><span className={`status ${youtubeMetadata.liveStatus === 'is_live' ? 'running' : 'completed'}`}>{youtubeMetadata.liveStatus === 'is_live' ? 'AO VIVO' : youtubeMetadata.provider}</span><h3>{youtubeMetadata.title}</h3><p>{youtubeMetadata.uploader || 'Canal não informado'}{youtubeMetadata.liveStatus === 'is_live' ? ' · live em andamento' : ` · ${formatTime(youtubeMetadata.durationSeconds)}`}{youtubeMetadata.viewCount ? ` · ${youtubeMetadata.viewCount.toLocaleString('pt-BR')} visualizações` : ''}</p></div></div>}
        {youtubeMetadata?.liveStatus === 'is_live' && !activeJob && <p className="channel-error">O ClipForge tentará recuperar a live desde o primeiro segmento ainda disponível. Esse recurso do yt-dlp é experimental e o download pode continuar acompanhando a transmissão até ela terminar.</p>}
        {youtubeMetadata && !activeJob && <form onSubmit={downloadYoutube}><label>Qualidade<select name="quality" defaultValue={youtubeMetadata.availableQualities.includes('1080p') ? '1080p' : 'best'}>{youtubeMetadata.availableQualities.map(value => <option key={value} value={value}>{value === 'best' ? 'Melhor disponível' : `Até ${value}`}</option>)}</select></label><label>Observações sobre a licença<textarea name="authorizationNotes" rows={2} /></label><button className="primary full" disabled={busy}>Baixar e criar projeto</button></form>}
        {activeJob && <div className="download-progress"><div><strong>{activeJob.stage === 'postprocessing' ? 'Preparando MP4' : activeJob.stage === 'validating' ? 'Validando mídia' : 'Baixando vídeo'}</strong><span>{activeJob.progress}%</span></div><progress max="100" value={activeJob.progress}/><p>{formatBytes(activeJob.downloadedBytes)}{activeJob.totalBytes ? ` de ${formatBytes(activeJob.totalBytes)}` : ''} · {activeJob.speedBytesPerSecond ? `${formatBytes(activeJob.speedBytesPerSecond)}/s` : 'calculando velocidade'}{activeJob.etaSeconds != null ? ` · ${activeJob.etaSeconds}s restantes` : ''}</p>{(activeJob.status === 'queued' || activeJob.status === 'running') && <button className="danger-button" type="button" onClick={cancelDownload}>Cancelar download</button>}</div>}
      </>}
    </div></div>}
    {showChannelForm && <div className="modal-backdrop" onMouseDown={() => !busy && setShowChannelForm(false)}><div className="modal" onMouseDown={e => e.stopPropagation()}><button className="close" disabled={busy} onClick={() => setShowChannelForm(false)}>×</button><span className="section-kicker">MONITORAMENTO</span><h2>Adicionar canal do YouTube</h2><p>A consulta inicial lê no máximo 30 vídeos e 30 streams. Nada será baixado.</p><form onSubmit={addChannel}><label>URL ou handle do canal<input name="url" placeholder="https://www.youtube.com/@canal ou @canal" required /></label><label>Nome do criador ou grupo<input name="creatorName" placeholder="Opcional; usa o nome do canal" /></label><div className="form-two"><label>Intervalo<select name="pollIntervalMinutes" defaultValue="45"><option value="30">30 minutos</option><option value="45">45 minutos</option><option value="60">60 minutos</option></select></label><label>Duração mínima (segundos)<input name="minimumDurationSeconds" type="number" min="0" defaultValue="0" /></label></div><label className="check legal"><input name="includeShorts" type="checkbox"/><span>Incluir a aba Shorts nas reconciliações.</span></label><button className="primary full" disabled={busy}>{busy ? 'Consultando…' : 'Adicionar sem baixar'}</button></form></div></div>}
    {deletingProject && <div className="modal-backdrop" onMouseDown={() => !busy && setDeletingProject(null)}><div className="modal delete-project-modal" role="alertdialog" aria-modal="true" aria-labelledby="delete-project-title" onMouseDown={event => event.stopPropagation()}><button className="close" disabled={busy} onClick={() => setDeletingProject(null)}>×</button><span className="delete-modal-icon"><Icon name="trash"/></span><span className="section-kicker">EXCLUSÃO PERMANENTE</span><h2 id="delete-project-title">Excluir “{deletingProject.name}”?</h2><p>O vídeo original, a transcrição, os candidatos, cortes, revisões, renders e métricas vinculadas serão removidos deste computador. Esta ação não pode ser desfeita.</p><div className="delete-modal-actions"><button className="secondary" disabled={busy} onClick={() => setDeletingProject(null)}>Cancelar</button><button className="danger-confirm" disabled={busy} onClick={deleteProject}>{busy ? 'Excluindo…' : 'Excluir projeto'}</button></div></div></div>}
    {approval && <div className="modal-backdrop" onMouseDown={() => !busy && setApproval(null)}><div className="modal" onMouseDown={e => e.stopPropagation()}><button className="close" disabled={busy} onClick={() => setApproval(null)}>×</button><span className="section-kicker">IMPORTAR PUBLICAÇÃO</span><h2>{approval.title}</h2><p>{approval.liveStatus === 'is_live' ? 'A live será recuperada desde o primeiro segmento ainda disponível usando o modo experimental do yt-dlp. O download pode acompanhar a transmissão até ela terminar.' : 'A importação cria um download na fila existente. Transcrição e análise continuam manuais.'}</p><form onSubmit={approveDiscovery}><label>Qualidade<select name="quality" defaultValue="1080p"><option value="best">Melhor disponível</option><option value="1080p">Até 1080p</option><option value="720p">Até 720p</option><option value="480p">Até 480p</option></select></label><label>Observações sobre a licença<textarea name="authorizationNotes" rows={3}/></label><button className="primary full" disabled={busy}>{approval.liveStatus === 'is_live' ? 'Baixar live desde o início' : 'Baixar e importar'}</button></form></div></div>}
  </div>
}

export default App
