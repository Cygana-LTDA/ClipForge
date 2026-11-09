import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

const API = 'http://127.0.0.1:5187/api'

type Clip = { id: string; title: string; startSeconds: number; endSeconds: number; subtitlesEnabled: boolean; status: string; hasOutput: boolean; errorMessage?: string }
type Project = { id: string; name: string; originalFileName: string; durationSeconds: number; width: number; height: number; fps: number; videoCodec: string; audioCodec?: string; hasAudio: boolean; fileSizeBytes: number; hasTranscript: boolean; originalCreator?: string; sourceReference?: string; authorizationType?: string; authorizationNotes?: string; clips?: Clip[] }
type Segment = { start: number; end: number; text: string }
type Transcript = { language: string; wordTimestamps?: boolean; segments: Segment[] }
type Job = { id: string; kind: string; status: string; progress: number; errorMessage?: string; projectId?: string; stage?: string; downloadedBytes?: number; totalBytes?: number; speedBytesPerSecond?: number; etaSeconds?: number }
type Dependency = { name: string; required: boolean; installed: boolean; version?: string; note?: string }
type YoutubeMetadata = { id: string; title: string; durationSeconds: number; thumbnailUrl?: string; uploader?: string; description?: string; webpageUrl: string; viewCount?: number; availableQualities: string[] }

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

  const loadProjects = useCallback(async () => {
    try { setProjects(await request<Project[]>('/projects')) }
    catch { setError('Não foi possível conectar à API. Inicie o backend na porta 5187.') }
  }, [])

  const loadProject = useCallback(async (id: string) => {
    const project = await request<Project>(`/projects/${id}`)
    setSelected(project)
    if (project.hasTranscript) {
      const response = await fetch(`${API}/projects/${id}/transcript`)
      setTranscript(response.ok ? await response.json() : null)
    } else setTranscript(null)
  }, [])

  // Initial data loading is the external synchronization performed by this effect.
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { void loadProjects() }, [loadProjects])

  async function openImport() {
    setShowImport(true); setError('')
    try { setDependencies(await request<Dependency[]>('/downloads/dependencies')) }
    catch { setDependencies([]) }
  }

  async function watchJob(job: Job, projectId: string) {
    let current = job
    setMessage(`${jobLabel(job.kind)}: na fila`)
    while (current.status === 'queued' || current.status === 'running') {
      await new Promise(resolve => setTimeout(resolve, 1200))
      current = await request<Job>(`/jobs/${current.id}`)
      setMessage(`${jobLabel(current.kind)}: ${current.status} (${current.progress}%)`)
    }
    if (current.status === 'failed') throw new Error(current.errorMessage || 'O processamento falhou.')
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
      let current = await request<Job>('/downloads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: youtubeMetadata.webpageUrl || youtubeUrl, quality: data.get('quality'), authorizationConfirmed: data.get('authorizationConfirmed') === 'on', authorizationType: data.get('authorizationType'), authorizationNotes: data.get('authorizationNotes') }) })
      setActiveJob(current)
      while (current.status === 'queued' || current.status === 'running') {
        await new Promise(resolve => setTimeout(resolve, 700))
        current = await request<Job>(`/jobs/${current.id}`); setActiveJob(current)
      }
      if (current.status === 'failed') throw new Error(current.errorMessage || 'O download falhou.')
      if (current.status === 'cancelled') { setMessage('Download cancelado.'); setActiveJob(null); return }
      setMessage('Download concluído e projeto criado.'); setShowImport(false); setYoutubeMetadata(null); setYoutubeUrl(''); setActiveJob(null)
      await loadProjects(); if (current.projectId) await loadProject(current.projectId)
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
      data.set('authorizationConfirmed', String(data.get('authorizationConfirmed') === 'on'))
      const project = await request<Project>('/projects', { method: 'POST', body: data })
      setShowImport(false); await loadProjects(); await loadProject(project.id); setMessage('Projeto criado com sucesso.')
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

  async function createClip(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return
    setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    try {
      await request(`/projects/${selected.id}/clips`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: data.get('title'), startSeconds: Number(data.get('start')), endSeconds: Number(data.get('end')), subtitlesEnabled: data.get('subtitles') === 'on' }) })
      await loadProject(selected.id); setMessage('Corte criado. Agora você pode renderizá-lo.')
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function render(clip: Clip) {
    if (!selected) return
    setBusy(true); setError('')
    try { await watchJob(await request<Job>(`/clips/${clip.id}/render`, { method: 'POST' }), selected.id) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  return <div className="app-shell">
    <aside>
      <div className="brand"><span className="brand-mark">◆</span><span>ClipForge</span></div>
      <button className="primary full" onClick={openImport}>＋ Importar vídeo</button>
      <div className="side-label">PROJETOS RECENTES</div>
      <nav>
        {projects.map(project => <button key={project.id} className={selected?.id === project.id ? 'project active' : 'project'} onClick={() => loadProject(project.id)}>
          <span className="thumb">▶</span><span><strong>{project.name}</strong><small>{formatTime(project.durationSeconds)} · {project.width}×{project.height}</small></span>
        </button>)}
        {!projects.length && <p className="empty-side">Nenhum projeto ainda.</p>}
      </nav>
      <div className="privacy">⌂ Processamento local<br/><small>Downloads vão direto da fonte para este computador.</small></div>
    </aside>

    <main>
      <header><div><span className="eyebrow">ESTÚDIO LOCAL</span><h1>{selected ? selected.name : 'Transforme vídeos longos em cortes verticais'}</h1></div><span className="online">● API local</span></header>
      {(error || message) && <div className={error ? 'notice error' : 'notice'}>{error || message}<button onClick={() => { setError(''); setMessage('') }}>×</button></div>}

      {!selected ? <section className="welcome">
        <div className="orb">◆</div><h2>Seu fluxo de cortes, em um só lugar</h2>
        <p>Importe um arquivo ou uma URL do YouTube, transcreva, selecione e renderize — sem APIs pagas.</p>
        <button className="primary" onClick={openImport}>Importar primeiro vídeo</button>
        <div className="steps"><span><b>01</b> Importe</span><i>→</i><span><b>02</b> Transcreva</span><i>→</i><span><b>03</b> Crie o corte</span><i>→</i><span><b>04</b> Exporte</span></div>
      </section> : <>
        <section className="workspace-grid">
          <div className="card player-card"><div className="card-title"><span>Vídeo original</span><small>{selected.width}×{selected.height} · {selected.videoCodec}</small></div><video controls src={`${API}/projects/${selected.id}/video`} /></div>
          <div className="card transcript-card"><div className="card-title"><span>Transcrição</span>{transcript && <div className="transcript-tools"><small>{transcript.language?.toUpperCase()} · {transcript.segments.length} segmentos{transcript.wordTimestamps ? ' · palavras sincronizadas' : ''}</small><button className="mini-button" disabled={busy} onClick={transcribe}>Retranscrever</button></div>}</div>
            {transcript ? <div className="segments">{transcript.segments.map((s, i) => <button key={i} onClick={() => navigator.clipboard.writeText(s.text)}><time>{formatTime(s.start)}</time><span>{s.text}</span></button>)}</div> : <div className="empty"><span>≋</span><h3>Transcrição ainda não criada</h3><p>Whisper será executado localmente em CPU.</p><button className="primary" disabled={busy || !selected.hasAudio} onClick={transcribe}>{selected.hasAudio ? 'Transcrever vídeo' : 'Vídeo sem áudio'}</button></div>}
          </div>
        </section>

        <section className="card clip-form"><div><span className="section-kicker">NOVO CORTE</span><h2>Defina o trecho</h2><p>Escolha os timestamps e prepare um vídeo vertical 9:16.</p></div>
          <form onSubmit={createClip}><label>Título<input name="title" placeholder="Ex.: A decisão que mudou tudo" required /></label><label>Início (segundos)<input name="start" type="number" min="0" max={selected.durationSeconds} step="0.1" defaultValue="0" required /></label><label>Fim (segundos)<input name="end" type="number" min="0.1" max={selected.durationSeconds} step="0.1" defaultValue={Math.min(60, Math.floor(selected.durationSeconds))} required /></label><label className="check"><input name="subtitles" type="checkbox" defaultChecked disabled={!selected.hasTranscript}/><span>Incluir legendas{!selected.hasTranscript && <small> Transcreva primeiro</small>}</span></label><button className="primary" disabled={busy}>Criar corte</button></form>
        </section>

        <section className="clips-section"><div className="heading-row"><div><span className="section-kicker">PRODUÇÃO</span><h2>Cortes do projeto</h2></div><span>{selected.clips?.length || 0} cortes</span></div>
          <div className="clips-grid">{selected.clips?.map(clip => <article className="card clip" key={clip.id}>
            {clip.hasOutput ? <video controls src={`${API}/clips/${clip.id}/preview`} /> : <div className="clip-placeholder"><span>9:16</span></div>}
            <div className="clip-body"><span className={`status ${clip.status}`}>{clip.status}</span><h3>{clip.title}</h3><p>{formatTime(clip.startSeconds)} — {formatTime(clip.endSeconds)} · {clip.subtitlesEnabled ? 'com legendas' : 'sem legendas'}</p>{clip.errorMessage && <p className="clip-error">{clip.errorMessage}</p>}
              {clip.hasOutput ? <a className="primary button-link" href={`${API}/clips/${clip.id}/download`}>Baixar MP4</a> : <button className="secondary" disabled={busy} onClick={() => render(clip)}>Renderizar corte</button>}
            </div></article>)}{!selected.clips?.length && <div className="empty-clips">Nenhum corte criado. Use o formulário acima para começar.</div>}</div>
        </section>
      </>}
    </main>

    {showImport && <div className="modal-backdrop" onMouseDown={() => !busy && setShowImport(false)}><div className="modal" onMouseDown={e => e.stopPropagation()}><button className="close" disabled={busy} onClick={() => setShowImport(false)}>×</button><span className="section-kicker">NOVO PROJETO</span><h2>Importar vídeo</h2>
      <div className="import-tabs"><button className={importMode === 'youtube' ? 'active' : ''} onClick={() => setImportMode('youtube')}>URL do YouTube</button><button className={importMode === 'file' ? 'active' : ''} onClick={() => setImportMode('file')}>Arquivo local</button></div>

      {importMode === 'file' ? <><p>MP4, MOV ou MKV. O arquivo será copiado para o armazenamento local do ClipForge.</p>
        <form onSubmit={importProject}><label>Arquivo de vídeo<input name="file" type="file" accept=".mp4,.mov,.mkv,video/mp4,video/quicktime" required /></label><label>Nome do projeto<input name="name" placeholder="Opcional" /></label><div className="form-two"><label>Criador original<input name="originalCreator" placeholder="Nome ou canal" /></label><label>Tipo de autorização<select name="authorizationType" required><option value="">Selecione</option><option>Conteúdo próprio</option><option>Licença do criador</option><option>Creative Commons</option><option>Domínio público</option><option>Outra</option></select></label></div><label>URL ou referência da fonte<input name="sourceReference" placeholder="https://…" /></label><label>Observações sobre a licença<textarea name="authorizationNotes" rows={3} /></label><label className="check legal"><input name="authorizationConfirmed" type="checkbox" required/><span>Confirmo que tenho autorização para usar este conteúdo e entendo que isso não garante monetização.</span></label><button className="primary full" disabled={busy}>{busy ? 'Importando…' : 'Criar projeto'}</button></form>
      </> : <><p>Cole uma URL para consultar os metadados antes de baixar. O yt-dlp salva um MP4 diretamente neste computador.</p>
        {!!dependencies.length && <div className="dependencies">{dependencies.map(item => <span className={item.installed ? 'ok' : item.required ? 'missing' : ''} key={item.name}>{item.installed ? '✓' : item.required ? '!' : '○'} {item.name}<small>{item.version || item.note}</small></span>)}</div>}
        <form className="url-lookup" onSubmit={inspectYoutube}><label>URL do vídeo<input type="url" value={youtubeUrl} onChange={e => { setYoutubeUrl(e.target.value); setYoutubeMetadata(null) }} placeholder="https://www.youtube.com/watch?v=…" required disabled={busy} /></label><button className="secondary" disabled={busy}>{busy && !activeJob ? 'Consultando…' : 'Consultar'}</button></form>
        {youtubeMetadata && !activeJob && <div className="youtube-result">{youtubeMetadata.thumbnailUrl && <img src={youtubeMetadata.thumbnailUrl} alt="Thumbnail do vídeo" />}<div><h3>{youtubeMetadata.title}</h3><p>{youtubeMetadata.uploader || 'Canal não informado'} · {formatTime(youtubeMetadata.durationSeconds)}{youtubeMetadata.viewCount ? ` · ${youtubeMetadata.viewCount.toLocaleString('pt-BR')} visualizações` : ''}</p></div></div>}
        {youtubeMetadata && !activeJob && <form onSubmit={downloadYoutube}><div className="form-two"><label>Qualidade<select name="quality" defaultValue={youtubeMetadata.availableQualities.includes('1080p') ? '1080p' : 'best'}>{youtubeMetadata.availableQualities.map(value => <option key={value} value={value}>{value === 'best' ? 'Melhor disponível' : `Até ${value}`}</option>)}</select></label><label>Tipo de autorização<select name="authorizationType" required><option value="">Selecione</option><option>Conteúdo próprio</option><option>Licença do criador</option><option>Creative Commons</option><option>Domínio público</option><option>Outra</option></select></label></div><label>Observações sobre a licença<textarea name="authorizationNotes" rows={2} /></label><label className="check legal"><input name="authorizationConfirmed" type="checkbox" required/><span>Confirmo que tenho autorização para baixar e usar este conteúdo.</span></label><button className="primary full" disabled={busy}>Baixar e criar projeto</button></form>}
        {activeJob && <div className="download-progress"><div><strong>{activeJob.stage === 'postprocessing' ? 'Preparando MP4' : activeJob.stage === 'validating' ? 'Validando mídia' : 'Baixando vídeo'}</strong><span>{activeJob.progress}%</span></div><progress max="100" value={activeJob.progress}/><p>{formatBytes(activeJob.downloadedBytes)}{activeJob.totalBytes ? ` de ${formatBytes(activeJob.totalBytes)}` : ''} · {activeJob.speedBytesPerSecond ? `${formatBytes(activeJob.speedBytesPerSecond)}/s` : 'calculando velocidade'}{activeJob.etaSeconds != null ? ` · ${activeJob.etaSeconds}s restantes` : ''}</p>{(activeJob.status === 'queued' || activeJob.status === 'running') && <button className="danger-button" type="button" onClick={cancelDownload}>Cancelar download</button>}</div>}
      </>}
    </div></div>}
  </div>
}

export default App
