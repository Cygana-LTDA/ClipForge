import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

const API = 'http://127.0.0.1:5187/api'

type CaptionCue = { id: string; startSeconds: number; endSeconds: number; text: string }
type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean' | 'custom'
type CaptionStyleOptions = { fontName?: string; textColor?: string; highlightColor?: string; fontSize?: number; position?: 'top' | 'center' | 'bottom' }
const captionStyleLabels: Record<CaptionStyle, string> = { karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean', custom: 'Personalizado' }
const defaultCaptionOptions: CaptionStyleOptions = { fontName: 'Arial', textColor: '#FFFFFF', highlightColor: '#FFE800', fontSize: 68, position: 'bottom' }
type EditDocument = {
  schemaVersion: 1
  startSeconds: number
  endSeconds: number
  layout: { scale: number; positionX: number; positionY: number; cropX: number; cropY: number; cropWidth: number; cropHeight: number }
  audio: { volume: number; fadeInSeconds: number; fadeOutSeconds: number }
  captions: { enabled: boolean; cues: CaptionCue[]; style: CaptionStyle; styleOptions?: CaptionStyleOptions }
}
type EditRevision = {
  id?: string; clipId: string; parentRevisionId?: string; revisionNumber: number; isCurrent: boolean
  document: EditDocument; createdAt?: string
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { error?: string; detail?: string }
    throw new Error(body.error || body.detail || `Falha na requisição (${response.status})`)
  }
  return response.json() as Promise<T>
}

export default function ClipEditor({ clipId, projectId, projectDuration, hasAudio, onChanged }: {
  clipId: string; projectId: string; projectDuration: number; hasAudio: boolean; onChanged: () => Promise<void>
}) {
  const [current, setCurrent] = useState<EditRevision | null>(null)
  const [history, setHistory] = useState<EditRevision[]>([])
  const [document, setDocument] = useState<EditDocument | null>(null)
  const [zoom, setZoom] = useState(1)
  const [playhead, setPlayhead] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const videoRef = useRef<HTMLVideoElement>(null)

  const load = useCallback(async () => {
    const [active, revisions] = await Promise.all([
      request<EditRevision>(`/clips/${clipId}/edit`),
      request<EditRevision[]>(`/clips/${clipId}/edit-revisions`)
    ])
    setCurrent(active); setDocument(active.document); setHistory(revisions); setPlayhead(active.document.startSeconds)
  }, [clipId])

  // Loading the persisted edit document is the external synchronization for this effect.
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { void load().catch(reason => setError((reason as Error).message)) }, [load])

  const duration = document ? document.endSeconds - document.startSeconds : 0
  const activeCue = useMemo(() => document?.captions.cues.find(cue => {
    const local = playhead - document.startSeconds
    return local >= cue.startSeconds && local <= cue.endSeconds
  }), [document, playhead])
  const undoRevision = current?.id ? history.find(item => item.id === current.parentRevisionId) : undefined
  const redoRevision = current?.id ? [...history].reverse().find(item => item.parentRevisionId === current.id) : undefined
  const captionOptions = { ...defaultCaptionOptions, ...document?.captions.styleOptions }
  const customCaptionPreview = document?.captions.style === 'custom' ? {
    color: captionOptions.textColor, fontFamily: captionOptions.fontName,
    fontSize: `${Math.max(9, (captionOptions.fontSize || 68) / 6)}px`,
    top: captionOptions.position === 'top' ? '20%' : captionOptions.position === 'center' ? '48%' : undefined,
    bottom: captionOptions.position === 'bottom' ? '22%' : undefined
  } : undefined

  function update(mutator: (value: EditDocument) => EditDocument) {
    setDocument(value => value ? mutator(value) : value)
    setNotice('')
  }

  async function save() {
    if (!document) return
    setBusy(true); setError('')
    try {
      const saved = await request<EditRevision>(`/clips/${clipId}/edit-revisions`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ expectedCurrentRevisionId: current?.id || null, document })
      })
      setCurrent(saved); setDocument(saved.document); await Promise.all([load(), onChanged()]); setNotice(`Revisão ${saved.revisionNumber} salva.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function selectRevision(revision: EditRevision) {
    if (!revision.id) return
    setBusy(true); setError('')
    try {
      const selected = await request<EditRevision>(`/clips/${clipId}/edit`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revisionId: revision.id, expectedCurrentRevisionId: current?.id || null })
      })
      setCurrent(selected); setDocument(selected.document); await Promise.all([load(), onChanged()])
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  function preview() {
    if (!document || !videoRef.current) return
    videoRef.current.currentTime = document.startSeconds
    setPlayhead(document.startSeconds)
    void videoRef.current.play().catch(() => undefined)
  }

  if (!document) return <div className="clip-editor-loading">Carregando editor…</div>

  return <section className="clip-editor">
    <div className="editor-head"><div><span className="section-kicker">EDIT REVISION {current?.revisionNumber || 0}</span><h3>Editor não destrutivo</h3></div><div><button className="mini-button" disabled={busy || !undoRevision} onClick={() => undoRevision && selectRevision(undoRevision)}>↶ Desfazer</button><button className="mini-button" disabled={busy || !redoRevision} onClick={() => redoRevision && selectRevision(redoRevision)}>↷ Refazer</button><button className="primary" disabled={busy} onClick={save}>Salvar revisão</button></div></div>
    {error && <div className="notice error">{error}</div>}{notice && <div className="notice">{notice}</div>}
    <div className="editor-grid">
      <div className="edit-preview"><div className="edit-stage"><video ref={videoRef} src={`${API}/projects/${projectId}/video`} style={{ transform: `translate(${document.layout.positionX * 45}%,${document.layout.positionY * 45}%) scale(${document.layout.scale})`, clipPath: `inset(${document.layout.cropY * 100}% ${(1 - document.layout.cropX - document.layout.cropWidth) * 100}% ${(1 - document.layout.cropY - document.layout.cropHeight) * 100}% ${document.layout.cropX * 100}%)` }} onTimeUpdate={event => {
        const time = event.currentTarget.currentTime; setPlayhead(time)
        if (time >= document.endSeconds) { event.currentTarget.pause(); event.currentTarget.currentTime = document.startSeconds }
        const local = Math.max(0, time - document.startSeconds)
        const fadeIn = document.audio.fadeInSeconds > 0 ? Math.min(1, local / document.audio.fadeInSeconds) : 1
        const fadeOutRemaining = document.endSeconds - time
        const fadeOut = document.audio.fadeOutSeconds > 0 ? Math.min(1, fadeOutRemaining / document.audio.fadeOutSeconds) : 1
        event.currentTarget.volume = Math.min(1, document.audio.volume * fadeIn * fadeOut)
      }}/>{document.captions.enabled && activeCue && <div className={`caption-preview style-${document.captions.style || 'karaoke'}`} style={customCaptionPreview}>{activeCue.text}</div>}</div><button className="secondary" onClick={preview}>▶ Reproduzir edição</button><small className="caption-style-note">A área pontilhada indica a zona segura. O render usa o preset escolhido, com destaque de palavras sincronizado pelo ASS.</small></div>
      <div className="edit-controls">
        <div className="control-pair"><label>Início<input type="number" step="0.1" min="0" max={document.endSeconds - .1} value={document.startSeconds} onChange={event => update(value => ({ ...value, startSeconds: Number(event.target.value) }))}/></label><label>Fim<input type="number" step="0.1" min={document.startSeconds + .1} max={projectDuration} value={document.endSeconds} onChange={event => update(value => ({ ...value, endSeconds: Number(event.target.value) }))}/></label></div>
        <label>Escala <output>{document.layout.scale.toFixed(2)}×</output><input type="range" min="0.5" max="3" step="0.05" value={document.layout.scale} onChange={event => update(value => ({ ...value, layout: { ...value.layout, scale: Number(event.target.value) } }))}/></label>
        <label>Posição horizontal <output>{document.layout.positionX.toFixed(2)}</output><input type="range" min="-1" max="1" step="0.02" value={document.layout.positionX} onChange={event => update(value => ({ ...value, layout: { ...value.layout, positionX: Number(event.target.value) } }))}/></label>
        <label>Posição vertical <output>{document.layout.positionY.toFixed(2)}</output><input type="range" min="-1" max="1" step="0.02" value={document.layout.positionY} onChange={event => update(value => ({ ...value, layout: { ...value.layout, positionY: Number(event.target.value) } }))}/></label>
        <div className="control-pair"><label>Crop X <output>{document.layout.cropX.toFixed(2)}</output><input type="range" min="0" max={1 - document.layout.cropWidth} step="0.01" value={document.layout.cropX} onChange={event => update(value => ({ ...value, layout: { ...value.layout, cropX: Number(event.target.value) } }))}/></label><label>Crop Y <output>{document.layout.cropY.toFixed(2)}</output><input type="range" min="0" max={1 - document.layout.cropHeight} step="0.01" value={document.layout.cropY} onChange={event => update(value => ({ ...value, layout: { ...value.layout, cropY: Number(event.target.value) } }))}/></label></div>
        <div className="control-pair"><label>Largura crop <output>{Math.round(document.layout.cropWidth * 100)}%</output><input type="range" min="0.1" max={1 - document.layout.cropX} step="0.01" value={document.layout.cropWidth} onChange={event => update(value => ({ ...value, layout: { ...value.layout, cropWidth: Number(event.target.value) } }))}/></label><label>Altura crop <output>{Math.round(document.layout.cropHeight * 100)}%</output><input type="range" min="0.1" max={1 - document.layout.cropY} step="0.01" value={document.layout.cropHeight} onChange={event => update(value => ({ ...value, layout: { ...value.layout, cropHeight: Number(event.target.value) } }))}/></label></div>
        <label>Volume <output>{Math.round(document.audio.volume * 100)}%</output><input type="range" min="0" max="2" step="0.05" value={document.audio.volume} disabled={!hasAudio} onChange={event => update(value => ({ ...value, audio: { ...value.audio, volume: Number(event.target.value) } }))}/></label>
        <div className="control-pair"><label>Fade in<input type="number" min="0" max={duration} step="0.1" value={document.audio.fadeInSeconds} onChange={event => update(value => ({ ...value, audio: { ...value.audio, fadeInSeconds: Number(event.target.value) } }))}/></label><label>Fade out<input type="number" min="0" max={duration} step="0.1" value={document.audio.fadeOutSeconds} onChange={event => update(value => ({ ...value, audio: { ...value.audio, fadeOutSeconds: Number(event.target.value) } }))}/></label></div>
      </div>
    </div>
    <div className="timeline-tools"><label>Zoom<input type="range" min="1" max="8" step="0.25" value={zoom} onChange={event => setZoom(Number(event.target.value))}/></label><span>{playhead.toFixed(1)}s / {projectDuration.toFixed(1)}s</span></div>
    <div className="timeline-scroll"><div className="timeline" style={{ width: `${zoom * 100}%`, backgroundImage: hasAudio ? `url(${API}/projects/${projectId}/waveform)` : undefined }} onClick={event => {
      const rect = event.currentTarget.getBoundingClientRect(); const next = Math.max(document.startSeconds, Math.min(document.endSeconds, (event.clientX - rect.left) / rect.width * projectDuration)); setPlayhead(next); if (videoRef.current) videoRef.current.currentTime = next
    }}><i className="timeline-selection" style={{ left: `${document.startSeconds / projectDuration * 100}%`, width: `${duration / projectDuration * 100}%` }}/><b style={{ left: `${playhead / projectDuration * 100}%` }}/></div></div>
    <details className="caption-editor" open><summary>Legendas editáveis ({document.captions.cues.length})</summary><label className="check"><input type="checkbox" checked={document.captions.enabled} onChange={event => update(value => ({ ...value, captions: { ...value.captions, enabled: event.target.checked } }))}/><span>Renderizar legendas</span></label><div className="caption-style-controls"><label>Layout<select value={document.captions.style || 'karaoke'} onChange={event => update(value => ({ ...value, captions: { ...value.captions, style: event.target.value as CaptionStyle } }))}>{(Object.keys(captionStyleLabels) as CaptionStyle[]).map(style => <option value={style} key={style}>{captionStyleLabels[style]}</option>)}</select></label>{document.captions.style === 'custom' && <><label>Fonte<input value={captionOptions.fontName} maxLength={60} onChange={event => update(value => ({ ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, fontName: event.target.value } } }))}/></label><label>Texto<input type="color" value={captionOptions.textColor} onChange={event => update(value => ({ ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, textColor: event.target.value } } }))}/></label><label>Destaque<input type="color" value={captionOptions.highlightColor} onChange={event => update(value => ({ ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, highlightColor: event.target.value } } }))}/></label><label>Tamanho<input type="number" min="32" max="100" value={captionOptions.fontSize} onChange={event => update(value => ({ ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, fontSize: Number(event.target.value) } } }))}/></label><label>Posição<select value={captionOptions.position} onChange={event => update(value => ({ ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, position: event.target.value as CaptionStyleOptions['position'] } } }))}><option value="top">Topo</option><option value="center">Centro</option><option value="bottom">Inferior</option></select></label></>}</div><div>{document.captions.cues.map((cue, index) => <article key={cue.id}><input aria-label={`Início cue ${index + 1}`} type="number" step="0.1" min="0" max={duration} value={cue.startSeconds} onChange={event => update(value => ({ ...value, captions: { ...value.captions, cues: value.captions.cues.map(item => item.id === cue.id ? { ...item, startSeconds: Number(event.target.value) } : item) } }))}/><input aria-label={`Fim cue ${index + 1}`} type="number" step="0.1" min="0" max={duration} value={cue.endSeconds} onChange={event => update(value => ({ ...value, captions: { ...value.captions, cues: value.captions.cues.map(item => item.id === cue.id ? { ...item, endSeconds: Number(event.target.value) } : item) } }))}/><textarea value={cue.text} maxLength={500} onChange={event => update(value => ({ ...value, captions: { ...value.captions, cues: value.captions.cues.map(item => item.id === cue.id ? { ...item, text: event.target.value } : item) } }))}/><button className="mini-button" onClick={() => update(value => ({ ...value, captions: { ...value.captions, cues: value.captions.cues.filter(item => item.id !== cue.id) } }))}>×</button></article>)}</div><button className="mini-button" onClick={() => update(value => ({ ...value, captions: { ...value.captions, cues: [...value.captions.cues, { id: crypto.randomUUID(), startSeconds: 0, endSeconds: Math.min(2, duration), text: 'Nova legenda' }] } }))}>＋ Adicionar cue</button></details>
  </section>
}
