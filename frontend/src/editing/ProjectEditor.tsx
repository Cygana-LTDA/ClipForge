import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import AutomationPanel from '../clip/AutomationPanel'
import CandidateReviewPanel from '../clip/CandidateReviewPanel'
import { chosenAppearance, classicAppearance } from '../clip/clipAppearance'
import ClipAppearanceFields from '../clip/ClipAppearanceFields'
import ClipEditor from '../clip/ClipEditor'
import EditingSequence from '../sequence/EditingSequence'
import JobWaitReason from '../shared/JobWaitReason'
import { API, formatTime, request } from '../shared/projectMedia'
import type { CaptionStyle, CaptionStyleOptions, Job, Project } from '../shared/projectMedia'

type Transcript = { language: string; wordTimestamps?: boolean; segments: { start: number; end: number; text: string }[] }

const captionStyles: Record<CaptionStyle, string> = {
  karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean', custom: 'Personalizado',
}
const defaultCaptionOptions: CaptionStyleOptions = { fontName: 'Arial', textColor: '#FFFFFF', highlightColor: '#FFE800', fontSize: 68, position: 'bottom' }
const transcriptionStages: Record<string, string> = {
  extracting_audio: 'Extraindo áudio', loading_model: 'Carregando modelo Whisper', finalizing: 'Finalizando arquivos',
}
const clipStatuses: Record<string, string> = {
  draft: 'Rascunho', queued: 'Na fila', rendering: 'Renderizando', completed: 'Pronto', failed: 'Falhou', cancelled: 'Cancelado',
}
const clipCount = (count: number) => count + (count === 1 ? ' corte' : ' cortes')
const activeJob = (job: Job) => job.status === 'queued' || job.status === 'running'
const json = (body: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

function CaptionStylePreview({ style, options }: { style: CaptionStyle; options: CaptionStyleOptions }) {
  const custom = style === 'custom' ? {
    color: options.textColor, fontFamily: options.fontName, fontSize: Math.max(12, (options.fontSize ?? 68) / 3),
    top: options.position === 'top' ? '18%' : options.position === 'center' ? '48%' : undefined,
    bottom: options.position === 'bottom' ? '15%' : undefined,
  } : undefined
  return <div className={'caption-style-preview style-' + style}>
    <span style={custom}>LEGENDAS <b style={custom ? { color: options.highlightColor } : undefined}>DINÂMICAS</b></span>
  </div>
}

export default function ProjectEditor({ projectId, onChanged }: { projectId: string; onChanged: () => Promise<void> }) {
  const path = '/projects/' + projectId
  const [project, setProject] = useState<Project | null>(null)
  const [transcript, setTranscript] = useState<Transcript | null>(null)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [editingClipId, setEditingClipId] = useState('')
  const [captionStyle, setCaptionStyle] = useState<CaptionStyle>('karaoke')
  const [captionOptions, setCaptionOptions] = useState(defaultCaptionOptions)
  const [appearance, setAppearance] = useState(classicAppearance)
  const player = useRef<HTMLVideoElement>(null)
  const previewEnd = useRef<number | null>(null)
  const [timelineDock, setTimelineDock] = useState<HTMLElement | null>(null)
  const [inspectorDock, setInspectorDock] = useState<HTMLElement | null>(null)
  const sourceSeconds = project?.durationSeconds ?? 0
  const docks = useMemo(() => ({ timeline: timelineDock, inspector: inspectorDock, sourceSeconds }), [timelineDock, inspectorDock, sourceSeconds])

  const load = useCallback(async (signal?: AbortSignal) => {
    const [next, processing] = await Promise.all([
      request<Project>(path, { signal }),
      request<{ job: Job | null }>(path + '/jobs/active', { signal }),
    ])
    const response = next.hasTranscript ? await fetch(API + path + '/transcript', { signal }) : null
    const nextTranscript = response?.ok ? await response.json() as Transcript : null
    if (signal?.aborted) return
    setProject(next)
    setJob(processing.job)
    setTranscript(nextTranscript)
    setLoadError('')
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    // Preview and processing state must correspond to the selected project.
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal).catch(reason => { if (!controller.signal.aborted) setLoadError((reason as Error).message) })
    return () => controller.abort()
  }, [load])

  useEffect(() => {
    if (!job || !activeJob(job)) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const next = await request<Job>('/jobs/' + job.id, { signal: controller.signal })
        if (controller.signal.aborted) return
        if (activeJob(next)) {
          setJob(next)
          return
        }
        if (next.status === 'failed') setError(next.errorMessage || 'O processamento falhou.')
        else setMessage(next.status === 'cancelled' ? 'Processamento cancelado.' : 'Processamento concluído.')
        // A terminal status stops polling this job. Refresh to pick up the next queued render, if any.
        await load(controller.signal)
        if (!controller.signal.aborted) await onChanged()
      } catch (reason) {
        if (!controller.signal.aborted) { setJob(null); setError((reason as Error).message) }
      }
    }, 1200)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [job, load, onChanged])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')
    try { await action() }
    catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function refresh() {
    await load()
    await onChanged()
  }

  async function cancelProcessing() {
    if (!job) return
    const updated = await request<Job>('/jobs/' + job.id + '/cancel', { method: 'POST' })
    setJob(updated)
    if (activeJob(updated)) setMessage('Cancelamento solicitado…')
    else {
      setMessage(updated.status === 'cancelled' ? 'Processamento cancelado.' : 'Processamento encerrado.')
      await refresh()
    }
  }

  async function createClip(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const caption = { subtitlesEnabled: true, captionStyle, captionStyleOptions: captionStyle === 'custom' ? captionOptions : null,
      appearance: chosenAppearance(appearance) ?? null }
    await run(async () => {
      const batch = String(data.get('batch') ?? '').trim()
      if (batch) {
        const clips = batch.split(/\r?\n/).filter(line => line.trim()).map((line, index) => {
          const [start, end, ...title] = line.split('|').map(value => value.trim())
          if (!start || !end || !Number.isFinite(Number(start)) || !Number.isFinite(Number(end)))
            throw new Error('Linha ' + (index + 1) + ' inválida. Use início | fim | título opcional.')
          return { title: title.join(' | ') || null, startSeconds: Number(start), endSeconds: Number(end), ...caption }
        })
        const result = await request<{ clips: unknown[]; failures: unknown[] }>(path + '/clips/batch', json({ clips }))
        setMessage(clipCount(result.clips.length) + (result.clips.length === 1 ? ' enviado' : ' enviados') + ' para renderização.')
        if (result.failures.length) setError(clipCount(result.failures.length) + (result.failures.length === 1 ? ' do lote não pôde ser criado.' : ' do lote não puderam ser criados.'))
      } else {
        await request(path + '/clips', json({
          title: data.get('title') || null, startSeconds: Number(data.get('start')), endSeconds: Number(data.get('end')), ...caption,
        }))
        setMessage('Corte criado e enviado para renderização.')
      }
      form.reset()
      await refresh()
    })
  }

  function previewCandidate(start: number, end: number) {
    if (!player.current || !Number.isFinite(start) || !Number.isFinite(end) || end <= start) return
    previewEnd.current = end
    player.current.currentTime = start
    void player.current.play().catch(() => undefined)
    player.current.scrollIntoView({ block: 'center' })
  }

  function inspectSequenceSource(start: number, end: number) {
    previewCandidate(start, end)
    player.current?.focus({ preventScroll: true })
  }

  function transcribe() {
    return run(async () => {
      setJob(await request<Job>(path + '/transcribe', { method: 'POST' }))
      setMessage('Transcrição na fila.')
    })
  }

  if (!project) return loadError
    ? <p className="notice error" role="alert">{loadError}</p>
    : <p className="workspace-loading" role="status">Carregando projeto…</p>

  const clips = project.clips ?? []
  const transcriptionJob = job?.kind === 'transcribe' && activeJob(job) ? job : null
  const renderJob = job?.kind === 'render' && activeJob(job) ? job : null

  return <section className="editor-page" aria-label={'Edição de ' + project.name}>
    {(error || message) && <p className={error ? 'notice error' : 'notice'} role={error ? 'alert' : 'status'}>{error || message}</p>}
    <div className="project-summary">
      <h2>{project.name}</h2>
      <p>{project.originalCreator || project.originalFileName} · {formatTime(project.durationSeconds)} · {project.width}×{project.height} · {clipCount(clips.length)} · {project.hasTranscript ? 'Transcrição pronta' : 'Sem transcrição'}</p>
      <nav className="editor-jumps" aria-label="Etapas de edição">
        <a href="#editing-transcription">Mesa de edição</a>
        <a href="#editing-sequence">Sequência</a>
        <a href="#editing-candidates">Candidatos</a>
        <a href="#editing-cut">Novo corte</a>
        <a href="#editing-renders">Cortes</a>
      </nav>
    </div>
    <section className="edit-desk" id="editing-transcription" tabIndex={-1} aria-label="Fonte e transcrição">
      <div className="player-card">
        <div className="card-title"><span>Vídeo original</span><small>{project.width}×{project.height} · {project.videoCodec}</small></div>
        <video ref={player} controls src={API + path + '/video'} onTimeUpdate={event => {
          if (previewEnd.current !== null && event.currentTarget.currentTime >= previewEnd.current) {
            event.currentTarget.pause()
            previewEnd.current = null
          }
        }} />
      </div>
      <div className="transcript-card">
        <div className="card-title"><span>Transcrição</span>{transcript && <div className="transcript-tools">
          <small>{transcript.language?.toUpperCase()} · {transcript.segments.length} segmentos{transcript.wordTimestamps ? ' · palavras sincronizadas' : ''}</small>
          <button type="button" className="mini-button" disabled={busy || !!transcriptionJob} onClick={transcribe}>Retranscrever</button>
        </div>}</div>
        {transcriptionJob && <div className="transcription-progress">
          <div><strong>{transcriptionJob.status === 'queued' ? 'Transcrição na fila' : transcriptionStages[transcriptionJob.stage ?? ''] ?? 'Transcrevendo áudio'}</strong><span>{transcriptionJob.progress}%</span></div>
          <progress aria-label="Progresso da transcrição" max={100} value={transcriptionJob.progress} />
          <JobWaitReason jobId={transcriptionJob.id} status={transcriptionJob.status} />
          {transcriptionJob.activityAt && <p>Último sinal às {new Date(transcriptionJob.activityAt).toLocaleTimeString('pt-BR')}{transcriptionJob.etaSeconds != null && ' · cerca de ' + formatTime(transcriptionJob.etaSeconds) + ' restantes'}</p>}
          <button className="danger-button" type="button" disabled={busy} onClick={() => void run(cancelProcessing)}>Cancelar transcrição</button>
        </div>}
        {transcript ? <div className="segments">{transcript.segments.map((segment, index) => <button type="button" key={index} onClick={() => void navigator.clipboard.writeText(segment.text)}>
          <time>{formatTime(segment.start)}</time><span>{segment.text}</span>
        </button>)}</div> : transcriptionJob ? <p className="transcription-waiting">A transcrição aparecerá quando o processamento terminar.</p> : <div className="empty">
          <h3>Transcrição ainda não criada</h3><p>O ClipForge transcreve localmente com Whisper.</p>
          <button type="button" className="primary" disabled={busy || !project.hasAudio} onClick={transcribe}>{project.hasAudio ? 'Transcrever vídeo' : 'Vídeo sem áudio'}</button>
        </div>}
      </div>
      {/* Filled by the sequence: the version on screen shows its timeline and the selected piece next to the video. */}
      <aside className="edit-inspector" aria-label="Trecho selecionado" ref={setInspectorDock} />
      <div className="edit-timeline" ref={setTimelineDock} />
    </section>

    <div className="editor-panels">
    <EditingSequence projectId={projectId} clips={clips} docks={docks} onInspectSource={inspectSequenceSource} />
    <div id="editing-candidates" tabIndex={-1}>
      <CandidateReviewPanel projectId={projectId} onPreview={previewCandidate} onPromoted={refresh} />
    </div>

    <section className="card clip-form" id="editing-cut" tabIndex={-1} aria-labelledby="editing-cut-title">
      <div><h2 id="editing-cut-title">Novo corte</h2><p>Cortes criados entram na fila de renderização local.</p></div>
      <form onSubmit={createClip}>
        <label>Título opcional<input name="title" placeholder="Gerado pela transcrição quando vazio" /></label>
        {/* Milliseconds, as the batch and the editor of the cut take them: FFmpeg receives three decimals. */}
        <label>Início (segundos)<input name="start" type="number" min="0" max={project.durationSeconds} step="0.001" defaultValue="0" required /></label>
        <label>Fim (segundos)<input name="end" type="number" min="0.1" max={project.durationSeconds} step="0.001" defaultValue={Math.floor(Math.min(60, project.durationSeconds) * 10) / 10} required /></label>
        <label>Layout da legenda<select value={captionStyle} onChange={event => setCaptionStyle(event.target.value as CaptionStyle)}>
          {(Object.keys(captionStyles) as CaptionStyle[]).map(style => <option key={style} value={style}>{captionStyles[style]}</option>)}
        </select></label>
        <div className="caption-preset-preview"><CaptionStylePreview style={captionStyle} options={captionOptions} /><small>Prévia do layout selecionado</small></div>
        {captionStyle === 'custom' && <div className="caption-custom-options">
          <label>Fonte<input value={captionOptions.fontName} maxLength={60} onChange={event => setCaptionOptions(value => ({ ...value, fontName: event.target.value }))} /></label>
          <label>Texto<input type="color" value={captionOptions.textColor} onChange={event => setCaptionOptions(value => ({ ...value, textColor: event.target.value }))} /></label>
          <label>Destaque<input type="color" value={captionOptions.highlightColor} onChange={event => setCaptionOptions(value => ({ ...value, highlightColor: event.target.value }))} /></label>
          <label>Tamanho<input type="number" min="32" max="100" value={captionOptions.fontSize} onChange={event => setCaptionOptions(value => ({ ...value, fontSize: Number(event.target.value) }))} /></label>
          <label>Posição<select value={captionOptions.position} onChange={event => setCaptionOptions(value => ({ ...value, position: event.target.value as CaptionStyleOptions['position'] }))}>
            <option value="top">Topo</option><option value="center">Centro</option><option value="bottom">Inferior</option>
          </select></label>
        </div>}
        <ClipAppearanceFields value={appearance} onChange={setAppearance} />
        <label className="batch-input">Criar em lote <small>Uma linha por corte: início | fim | título opcional</small>
          <textarea name="batch" rows={4} placeholder={'0 | 28 | Abertura\n42.5 | 75 | Virada'} />
        </label>
        <span className="automatic-features">Legendas animadas com destaque de palavras</span>
        <button className="primary" disabled={busy}>Criar e renderizar</button>
      </form>
    </section>

    <section className="clips-section" id="editing-renders" tabIndex={-1} aria-labelledby="editing-renders-title">
      <div className="heading-row"><h2 id="editing-renders-title">Cortes do projeto</h2><span>{clipCount(clips.length)}</span></div>
      {renderJob && <div className="render-feedback">
        <div><span role="status">{renderJob.status === 'queued' ? 'Render na fila' : 'Renderizando'} · {renderJob.progress}%</span>
          <button className="danger-button" type="button" disabled={busy} onClick={() => void run(cancelProcessing)}>Cancelar render</button></div>
        <progress aria-label="Progresso do render" max={100} value={renderJob.progress} />
        <JobWaitReason jobId={renderJob.id} status={renderJob.status} />
      </div>}
      <div className="clips-grid">
        {clips.map(clip => <Fragment key={clip.id}>
          <article className="card clip">
            {clip.hasOutput ? <video controls src={API + '/clips/' + clip.id + '/preview'} /> : <div className="clip-placeholder"><span>9:16</span></div>}
            <div className="clip-body">
              <span className={'status ' + clip.status}>{clipStatuses[clip.status] ?? clip.status}</span>
              <h3>#{String(clip.sequenceNumber).padStart(2, '0')} · {clip.title}</h3>
              <p>{clip.description}</p>
              <p>{formatTime(clip.startSeconds)} — {formatTime(clip.endSeconds)} · {clip.subtitlesEnabled ? 'legendas ' + (captionStyles[clip.captionStyle] || clip.captionStyle) : 'motion graphics'}</p>
              {clip.errorMessage && <p className="clip-error">{clip.errorMessage}</p>}
              <div className="clip-actions">
                <button type="button" className="mini-button" aria-expanded={editingClipId === clip.id} onClick={() => setEditingClipId(editingClipId === clip.id ? '' : clip.id)}>
                  {editingClipId === clip.id ? 'Fechar editor' : 'Editar'}
                </button>
                {clip.hasOutput ? <a className="primary button-link" href={API + '/clips/' + clip.id + '/download'}>Baixar MP4</a>
                  : clip.status === 'failed' || clip.status === 'cancelled' ?
                    <button type="button" className="secondary" disabled={busy} onClick={() => void run(async () => {
                      setJob(await request<Job>('/clips/' + clip.id + '/render', { method: 'POST' }))
                      setMessage('Render na fila.')
                    })}>Tentar novamente</button>
                    : <span className="render-pending">Render automático em andamento</span>}
              </div>
            </div>
          </article>
          {editingClipId === clip.id && <ClipEditor clipId={clip.id} projectId={projectId}
            projectDuration={project.durationSeconds} title={clip.title} number={clip.sequenceNumber} segments={transcript?.segments} hasAudio={project.hasAudio} onChanged={refresh} />}
        </Fragment>)}
        {!clips.length && <p className="empty-clips">Nenhum corte criado.</p>}
      </div>
    </section>
    <AutomationPanel clipIds={clips.map(clip => clip.id)} />
    </div>
  </section>
}
