import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, SyntheticEvent } from 'react'
import { boxStyle, chosenAppearance, classicAppearance, clipPicture } from './clipAppearance'
import ClipAppearanceFields from './ClipAppearanceFields'
import { savedCommands } from './clipEdits'
import type { CaptionCue, CaptionStyle, CaptionStyleOptions, EditDocument } from './clipEdits'
import { editorClientHeader, useActivityArea, useEditorActivity } from '../shared/editorActivity'
import EditorActivityStatus from '../shared/EditorActivityStatus'
import { API, isRefusal, request } from '../shared/projectMedia'
import { plainReason } from '../shared/plainReason'
import './ClipEditor.css'

const captionStyleLabels: Record<CaptionStyle, string> = { karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean', custom: 'Personalizado' }
const defaultCaptionOptions: CaptionStyleOptions = { fontName: 'Arial', textColor: '#FFFFFF', highlightColor: '#FFE800', fontSize: 68, position: 'bottom' }
type EditRevision = {
  id?: string; clipId: string; parentRevisionId?: string; revisionNumber: number; isCurrent: boolean
  document: EditDocument; createdAt?: string; warnings?: string[]
}

type TranscriptSegment = { start: number; end: number; text: string }
const inspectorSections = ['Legendas', 'Vídeo', 'Áudio', 'Corte'] as const

function timecode(seconds: number, precise = false) {
  const total = Math.floor(Math.max(0, seconds) * 100 + 0.000001)
  const hours = Math.floor(total / 360_000)
  const minutes = Math.floor(total / 6000) % 60
  const label = `${String(minutes).padStart(2, '0')}:${String(Math.floor(total / 100) % 60).padStart(2, '0')}`
  return `${hours ? `${hours}:` : ''}${label}${precise ? `.${String(total % 100).padStart(2, '0')}` : ''}`
}

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

export default function ClipEditor({ clipId, projectId, projectDuration, title, number, segments, hasAudio, onChanged }: {
  clipId: string; projectId: string; projectDuration: number; title: string; number: number
  segments?: TranscriptSegment[]; hasAudio: boolean; onChanged: () => Promise<void>
}) {
  const [current, setCurrent] = useState<EditRevision | null>(null)
  const [history, setHistory] = useState<EditRevision[]>([])
  const [document, setDocument] = useState<EditDocument | null>(null)
  const [zoom, setZoom] = useState(1)
  const [showSource, setShowSource] = useState(false)
  const [showSafeArea, setShowSafeArea] = useState(true)
  const [section, setSection] = useState<(typeof inspectorSections)[number]>('Legendas')
  const [selectedCueId, setSelectedCueId] = useState<string | null>(null)
  const [playhead, setPlayhead] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [mediaReady, setMediaReady] = useState(false)
  const [mediaError, setMediaError] = useState(false)
  const [source, setSource] = useState({ width: 1920, height: 1080 })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const videoRef = useRef<HTMLVideoElement>(null)
  const backdropRef = useRef<HTMLCanvasElement>(null)
  const studioRef = useRef<HTMLElement>(null)
  const record = useEditorActivity('clip', projectId)
  // A cut never saved has no revision yet: its own id stands for it (docs/index.html#atividade-editor).
  const activityRevision = current && (current.id ?? clipId)
  useActivityArea(studioRef, 'clip', projectId, activityRevision)

  const load = useCallback(async () => {
    const [active, revisions] = await Promise.all([
      request<EditRevision>(`/clips/${clipId}/edit`),
      request<EditRevision[]>(`/clips/${clipId}/edit-revisions`)
    ])
    videoRef.current?.pause()
    if (videoRef.current) videoRef.current.currentTime = active.document.startSeconds
    setCurrent(active); setDocument(active.document); setHistory(revisions); setPlayhead(active.document.startSeconds)
    setSelectedCueId(null)
  }, [clipId])

  // Loading the persisted edit document is the external synchronization for this effect.
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { void load().catch(reason => setError((reason as Error).message)) }, [load])
  // Before the document arrives the editor has no height, and the column has nowhere to scroll to.
  const opened = document !== null
  useEffect(() => { if (opened) studioRef.current?.scrollIntoView({ block: 'start' }) }, [opened])
  const blurred = document !== null && (document.appearance ?? classicAppearance).background === 'blur'
  useEffect(() => {
    const video = videoRef.current, canvas = backdropRef.current
    if (!blurred || !video?.requestVideoFrameCallback || !canvas) return
    let pending = 0
    // The blurred background of the render: the whole source covering the canvas, whatever the crop of the picture.
    const draw = () => {
      const width = Math.min(video.videoWidth, video.videoHeight * 9 / 16), height = width * 16 / 9
      if (width) canvas.getContext('2d')?.drawImage(video, (video.videoWidth - width) / 2, (video.videoHeight - height) / 2, width, height, 0, 0, canvas.width, canvas.height)
      pending = video.requestVideoFrameCallback(draw)
    }
    draw()
    return () => video.cancelVideoFrameCallback(pending)
  }, [blurred, projectId])

  const cutStart = document?.startSeconds ?? 0
  const cutEnd = document?.endSeconds ?? 0
  const duration = Math.max(0, cutEnd - cutStart)
  const excerpt = useMemo(() => segments?.filter(segment =>
    segment.end > cutStart && segment.start < cutEnd) ?? [], [segments, cutStart, cutEnd])
  const activeCue = useMemo(() => document?.captions.cues.find(cue => {
    const local = playhead - document.startSeconds
    return local >= cue.startSeconds && local <= cue.endSeconds
  }), [document, playhead])
  const activeSegment = excerpt.find(segment => segment.start <= playhead && playhead < segment.end)
  const selectedCue = document?.captions.cues.find(cue => cue.id === selectedCueId) ?? activeCue ?? document?.captions.cues[0]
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
    if (!document || !current) return
    setBusy(true); setError('')
    try {
      const saved = await request<EditRevision>(`/clips/${clipId}/edit-revisions`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader },
        body: JSON.stringify({ expectedCurrentRevisionId: current.id || null, document })
      })
      // The commands belong to the revision they changed, not to the one they created.
      for (const command of savedCommands(current.document, document)) record('command', command, activityRevision)
      setCurrent(saved); setDocument(saved.document); await Promise.all([load(), onChanged()]); setNotice(`Versão ${saved.revisionNumber} salva. O vídeo está na fila para gerar.`)
    } catch (reason) {
      if (isRefusal(reason)) record('refusal', 'save-version', activityRevision)
      setError((reason as Error).message)
    }
    finally { setBusy(false) }
  }

  async function selectRevision(revision: EditRevision, command: 'undo' | 'select-version') {
    if (!revision.id) return
    setBusy(true); setError(''); setNotice('')
    try {
      const selected = await request<EditRevision>(`/clips/${clipId}/edit`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revisionId: revision.id, expectedCurrentRevisionId: current?.id || null })
      })
      record('command', command, activityRevision)
      setCurrent(selected); setDocument(selected.document); await Promise.all([load(), onChanged()])
    } catch (reason) {
      if (isRefusal(reason)) record('refusal', command, activityRevision)
      setError((reason as Error).message)
    }
    finally { setBusy(false) }
  }

  function seek(seconds: number) {
    if (!duration) return
    const next = clamp(clamp(seconds, cutStart, cutEnd), 0, projectDuration)
    if (videoRef.current) videoRef.current.currentTime = next
    setPlayhead(next)
  }

  async function togglePlayback() {
    const player = videoRef.current
    if (!player || !mediaReady || !duration) return
    if (!player.paused) {
      player.pause()
      return
    }
    setSelectedCueId(null)
    if (player.currentTime < cutStart || player.currentTime >= cutEnd) seek(cutStart)
    syncVolume(player)
    try {
      await player.play()
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError'))
        setMediaError(true)
    }
  }

  function syncVolume(player: HTMLVideoElement) {
    if (!document || !hasAudio) return
    const { volume, fadeInSeconds, fadeOutSeconds } = document.audio
    const fadeIn = fadeInSeconds ? clamp((player.currentTime - cutStart) / fadeInSeconds, 0, 1) : 1
    const fadeOut = fadeOutSeconds ? clamp((cutEnd - player.currentTime) / fadeOutSeconds, 0, 1) : 1
    // HTMLMediaElement limits preview gain to 100%. FFmpeg applies the full saved gain.
    player.volume = Math.min(1, volume * fadeIn * fadeOut)
  }

  function updatePlayback(event: SyntheticEvent<HTMLVideoElement>) {
    const player = event.currentTarget
    if (player.currentTime < cutStart && duration && cutStart <= projectDuration) {
      player.currentTime = cutStart
    } else if (player.currentTime > cutEnd && duration) {
      player.pause()
      player.currentTime = cutEnd
    } else if (player.currentTime >= cutEnd) {
      player.pause()
    }
    setPlayhead(player.currentTime)
    syncVolume(player)
  }

  function pickCue(cue: CaptionCue) {
    videoRef.current?.pause()
    setSelectedCueId(cue.id)
    setSection('Legendas')
    seek(cutStart + cue.startSeconds)
  }

  function changeCue(id: string, patch: Partial<CaptionCue>) {
    update(value => ({ ...value, captions: { ...value.captions,
      cues: value.captions.cues.map(cue => cue.id === id ? { ...cue, ...patch } : cue)
    } }))
  }

  function addCue() {
    if (!duration) return
    const startSeconds = clamp(playhead - cutStart, 0, Math.max(0, duration - 0.1))
    const cue = { id: crypto.randomUUID(), text: 'Nova legenda', startSeconds, endSeconds: Math.min(startSeconds + 2, duration) }
    update(value => ({ ...value, captions: { ...value.captions, cues: [...value.captions.cues, cue] } }))
    pickCue(cue)
  }

  if (!document) return <section ref={studioRef} className="clip-editor clip-editor-loading" aria-label="Editor do corte">
    {error
      ? <div className="notice error" role="alert">{error}<button className="mini-button" type="button" onClick={() => { setError(''); void load().catch(reason => setError((reason as Error).message)) }}>Tentar novamente</button></div>
      : <p role="status">Carregando editor…</p>}
  </section>

  const timelineStart = showSource ? 0 : cutStart
  const timelineDuration = (showSource ? projectDuration : duration) || 1
  const position = (seconds: number) => clamp((seconds - timelineStart) / timelineDuration, 0, 1) * 100
  const interval = (start: number, end: number): CSSProperties => ({
    left: `${position(start)}%`, width: `${Math.max(0, position(end) - position(start))}%`
  })
  const tickCount = Math.round(4 * zoom)
  const visibleCues = document.captions.cues.filter(cue => cue.endSeconds > cue.startSeconds && cue.startSeconds < duration)
  const captionRows: number[] = []
  const captionBlocks = [...visibleCues].sort((a, b) => a.startSeconds - b.startSeconds).map(cue => {
    // Historical edit documents may have overlapping cues. Keep each selectable in the timeline.
    let row = captionRows.findIndex(end => end <= cue.startSeconds)
    if (row === -1) row = captionRows.length
    captionRows[row] = cue.endSeconds
    return { cue, row }
  })
  const sourceVideo = `${API}/projects/${projectId}/video`
  const layout = document.layout
  const appearance = document.appearance ?? classicAppearance
  const { picture, video } = clipPicture(layout, appearance.background, source.width, source.height)
  const local = playhead - cutStart
  const intro = local >= 0 && local < Math.min(4.5, duration)
  const layoutControls: { key: keyof EditDocument['layout']; label: string; min: number; max: number; step: number }[] = [
    { key: 'scale', label: 'Escala', min: 0.5, max: 3, step: 0.05 },
    { key: 'positionX', label: 'Posição horizontal', min: -1, max: 1, step: 0.02 },
    { key: 'positionY', label: 'Posição vertical', min: -1, max: 1, step: 0.02 },
    { key: 'cropX', label: 'Começa em, na horizontal', min: 0, max: 1 - layout.cropWidth, step: 0.01 },
    { key: 'cropY', label: 'Começa em, na vertical', min: 0, max: 1 - layout.cropHeight, step: 0.01 },
    { key: 'cropWidth', label: 'Largura', min: 0.1, max: 1 - layout.cropX, step: 0.01 },
    { key: 'cropHeight', label: 'Altura', min: 0.1, max: 1 - layout.cropY, step: 0.01 },
  ]
  const setCaptionOption = (patch: CaptionStyleOptions) => update(value => ({
    ...value, captions: { ...value.captions, styleOptions: { ...captionOptions, ...patch } }
  }))

  return <section ref={studioRef} className="clip-editor" aria-label="Editor do corte" aria-busy={busy}>
    <header className="studio-toolbar">
      <div><h3>{title}</h3><span>Versão {current?.revisionNumber ?? 0}</span></div>
      <div className="studio-actions">
        <button type="button" className="mini-button" disabled={busy || !undoRevision} onClick={() => undoRevision && selectRevision(undoRevision, 'undo')}>Desfazer</button>
        <button type="button" className="mini-button" disabled={busy || !redoRevision} onClick={() => redoRevision && selectRevision(redoRevision, 'select-version')}>Refazer</button>
        <button type="button" className="primary" disabled={busy} onClick={save}>{busy ? 'Aguarde…' : 'Salvar e gerar'}</button>
      </div>
    </header>
    {error && <div className="notice error" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    {current?.warnings?.map(warning => <div className="notice" role="status" key={warning}>{plainReason(warning)}</div>)}
    <div className="studio-workspace" inert={busy}>
      <aside className="studio-panel studio-transcript" aria-label="Transcrição do corte">
        <h4 className="studio-heading">Transcrição</h4>
        <div className="studio-segments">
          {excerpt.length ? excerpt.map((segment, index) =>
            <button type="button" key={index} aria-current={segment === activeSegment} onClick={() => { setSelectedCueId(null); seek(segment.start) }}>
              <time>{timecode(segment.start)}</time><span>{segment.text}</span>
            </button>
          ) : <p className="studio-note">{segments ? 'Nenhum trecho transcrito neste intervalo.' : 'Este projeto ainda não tem transcrição disponível.'}</p>}
        </div>
      </aside>
      <section className="studio-panel studio-preview" aria-label="Prévia vertical">
        <div className="studio-heading"><h4>Prévia</h4><span className="studio-format">9:16</span></div>
        <div className="studio-canvas">
          <div className="edit-stage" data-safe-area={showSafeArea}>
            {blurred && <canvas ref={backdropRef} className="edit-backdrop" width={54} height={96} aria-hidden="true"/>}
            <div className="edit-picture" style={boxStyle(picture, { width: 1080, height: 1920 })}><video ref={videoRef} src={sourceVideo} preload="metadata" playsInline
              style={boxStyle(video, picture)}
              onLoadedMetadata={event => {
                setSource({ width: event.currentTarget.videoWidth || 1920, height: event.currentTarget.videoHeight || 1080 })
                setMediaReady(true); setMediaError(false); seek(playhead)
              }}
              onPlay={() => { setPlaying(true); setMediaError(false) }}
              onPause={() => setPlaying(false)}
              onEnded={() => setPlaying(false)}
              onError={() => { setMediaReady(false); setMediaError(true) }}
              onTimeUpdate={updatePlayback}/></div>
            {appearance.showProgress && <div className="edit-progress" style={{ width: `${clamp(duration ? local / duration : 0, 0, 1) * 100}%` }}/>}
            {appearance.showNumber && intro && <div className="edit-number">#{String(number).padStart(2, '0')}</div>}
            {appearance.showTitle && intro && <div className="edit-title"><span>{title}</span></div>}
            {document.captions.enabled && activeCue && <div className={`caption-preview style-${document.captions.style || 'karaoke'}`} style={customCaptionPreview}>{activeCue.text}</div>}
          </div>
          {mediaError && <p className="studio-note" role="alert">Não foi possível reproduzir o vídeo original.</p>}
        </div>
        <div className="studio-transport">
          <output aria-label="Posição na gravação">{timecode(playhead, true)}</output>
          <div>
            <button className="mini-button" type="button" aria-label="Voltar cinco segundos" onClick={() => seek(playhead - 5)}>−5 s</button>
            <button className="mini-button studio-play" type="button" disabled={!mediaReady || !duration} aria-label={playing ? 'Pausar' : 'Reproduzir'} onClick={togglePlayback}><span aria-hidden="true">{playing ? 'Ⅱ' : '▶'}</span></button>
            <button className="mini-button" type="button" aria-label="Avançar cinco segundos" onClick={() => seek(playhead + 5)}>+5 s</button>
          </div>
          <span title="Duração do corte">{timecode(duration, true)}</span>
        </div>
      </section>
      <aside className="studio-panel studio-inspector" aria-label="Opções do corte">
        <h4 className="studio-heading">Opções</h4>
        <div className="studio-switcher" role="group" aria-label="Controles de edição">
          {inspectorSections.map(item => <button type="button" key={item} aria-pressed={item === section} onClick={() => setSection(item)}>{item}</button>)}
        </div>
        <div className="studio-inspector-body">
          {section === 'Corte' && <>
            <div className="studio-fields">
              <label>Começa em (s da gravação)<input type="number" min={0} max={cutEnd} step="any" value={cutStart} onChange={event => update(value => ({ ...value, startSeconds: Number(event.target.value) }))}/></label>
              <label>Termina em (s da gravação)<input type="number" min={cutStart} max={projectDuration} step="any" value={cutEnd} onChange={event => update(value => ({ ...value, endSeconds: Number(event.target.value) }))}/></label>
            </div>
            <p className="studio-note">Os tempos das legendas contam do começo do corte. Se encurtar o trecho, confira as legendas do fim.</p>
          </>}
          {section === 'Vídeo' && <>
            <label className="check"><input type="checkbox" checked={showSafeArea} onChange={event => setShowSafeArea(event.target.checked)}/> Mostrar área segura</label>
            {layoutControls.slice(0, 3).map(control => <label key={control.key}>{control.label}<output>{layout[control.key].toFixed(2)}</output><input type="range" min={control.min} max={control.max} step={control.step} value={layout[control.key]} onChange={event => update(value => ({ ...value, layout: { ...value.layout, [control.key]: Number(event.target.value) } }))}/></label>)}
            <ClipAppearanceFields value={appearance} onChange={next => update(value => ({ ...value, appearance: chosenAppearance(next) }))} />
            <details className="studio-advanced"><summary>Recortar a imagem</summary><div className="studio-fields">
              {layoutControls.slice(3).map(control => <label key={control.key}>{control.label}<output>{layout[control.key].toFixed(2)}</output><input type="range" min={control.min} max={control.max} step={control.step} value={layout[control.key]} onChange={event => update(value => ({ ...value, layout: { ...value.layout, [control.key]: Number(event.target.value) } }))}/></label>)}
            </div></details>
          </>}
          {section === 'Áudio' && <>
            {!hasAudio && <p className="studio-note">O vídeo original não tem áudio.</p>}
            <label>Volume <output>{Math.round(document.audio.volume * 100)}%</output><input type="range" min="0" max="2" step="0.05" value={document.audio.volume} disabled={!hasAudio} onChange={event => update(value => ({ ...value, audio: { ...value.audio, volume: Number(event.target.value) } }))}/></label>
            <div className="studio-fields">
              <label>Som entra aos poucos (s)<input type="number" min="0" max={duration} step="any" value={document.audio.fadeInSeconds} onChange={event => update(value => ({ ...value, audio: { ...value.audio, fadeInSeconds: Number(event.target.value) } }))}/></label>
              <label>Som some aos poucos (s)<input type="number" min="0" max={duration} step="any" value={document.audio.fadeOutSeconds} onChange={event => update(value => ({ ...value, audio: { ...value.audio, fadeOutSeconds: Number(event.target.value) } }))}/></label>
            </div>
            {hasAudio && document.audio.volume > 1 && <p className="studio-note">Aqui o volume toca até 100%. No vídeo pronto, sai o volume que você escolheu.</p>}
          </>}
          {section === 'Legendas' && <>
            <label className="check"><input type="checkbox" checked={document.captions.enabled} onChange={event => update(value => ({ ...value, captions: { ...value.captions, enabled: event.target.checked } }))}/> Com legendas</label>
            <label>Estilo<select value={document.captions.style || 'karaoke'} onChange={event => update(value => ({ ...value, captions: { ...value.captions, style: event.target.value as CaptionStyle } }))}>
              {Object.entries(captionStyleLabels).map(([style, label]) => <option value={style} key={style}>{label}</option>)}
            </select></label>
            {document.captions.style === 'custom' && <div className="studio-fields">
              <label>Fonte<input value={captionOptions.fontName} maxLength={60} onChange={event => setCaptionOption({ fontName: event.target.value })}/></label>
              <label>Tamanho<input type="number" min="32" max="100" value={captionOptions.fontSize} onChange={event => setCaptionOption({ fontSize: Number(event.target.value) })}/></label>
              <label>Texto<input type="color" value={captionOptions.textColor} onChange={event => setCaptionOption({ textColor: event.target.value })}/></label>
              <label>Destaque<input type="color" value={captionOptions.highlightColor} onChange={event => setCaptionOption({ highlightColor: event.target.value })}/></label>
              <label>Posição<select value={captionOptions.position} onChange={event => setCaptionOption({ position: event.target.value as CaptionStyleOptions['position'] })}><option value="top">Superior</option><option value="center">Centro</option><option value="bottom">Inferior</option></select></label>
            </div>}
            {selectedCue ? <>
              <label>Trecho da legenda<select value={selectedCue.id} onChange={event => {
                const cue = document.captions.cues.find(item => item.id === event.target.value)
                if (cue) pickCue(cue)
              }}>{document.captions.cues.map((cue, index) => <option value={cue.id} key={cue.id}>{index + 1} · {timecode(cue.startSeconds, true)} · {cue.text.slice(0, 45)}</option>)}</select></label>
              <label>Texto do trecho<textarea rows={3} value={selectedCue.text} maxLength={500} onFocus={() => { videoRef.current?.pause(); setSelectedCueId(selectedCue.id) }} onChange={event => changeCue(selectedCue.id, { text: event.target.value, wordTimes: true })}/></label>
              <div className="studio-fields">
                <label>Início no corte (s)<input type="number" min={0} max={duration} step="any" value={selectedCue.startSeconds} onFocus={() => { videoRef.current?.pause(); setSelectedCueId(selectedCue.id) }} onChange={event => changeCue(selectedCue.id, { startSeconds: Number(event.target.value) })}/></label>
                <label>Fim no corte (s)<input type="number" min={0} max={duration} step="any" value={selectedCue.endSeconds} onFocus={() => { videoRef.current?.pause(); setSelectedCueId(selectedCue.id) }} onChange={event => changeCue(selectedCue.id, { endSeconds: Number(event.target.value) })}/></label>
              </div>
            </> : <p className="studio-note">Nenhuma legenda no corte.</p>}
            <div className="studio-actions">
              <button className="mini-button" type="button" disabled={!duration} onClick={addCue}>Adicionar legenda</button>
              {selectedCue && <button className="mini-button" type="button" onClick={() => {
                update(value => ({ ...value, captions: { ...value.captions, cues: value.captions.cues.filter(cue => cue.id !== selectedCue.id) } }))
                setSelectedCueId(null)
              }}>Remover trecho</button>}
            </div>
          </>}
        </div>
      </aside>
    </div>
    <section className="studio-panel studio-timeline" aria-label="Linha do tempo" inert={busy}>
      <div className="studio-heading studio-timeline-toolbar">
        <h4>Linha do tempo</h4>
        <div className="studio-actions">
          <button type="button" className="mini-button" aria-pressed={showSource} onClick={() => setShowSource(value => !value)}>Gravação inteira</button>
          <label>Zoom<input type="range" min="1" max="8" step="0.25" value={zoom} onChange={event => setZoom(Number(event.target.value))}/></label>
        </div>
      </div>
      <div className="studio-timeline-body">
        <div className="studio-track-labels" aria-hidden="true"><span>Vídeo</span>{hasAudio && <span>Áudio</span>}<span>Legendas</span></div>
        <div className="studio-track-scroll">
          <div className="studio-tracks" style={{ width: `${zoom * 100}%` }}>
            <div className="studio-ruler">
              <div className="studio-ticks" aria-hidden="true">
                {Array.from({ length: tickCount + 1 }, (_, index) => <span key={index}>{timecode(timelineStart + timelineDuration * index / tickCount)}</span>)}
              </div>
              <input className="studio-scrub" type="range" aria-label="Posição na linha do tempo" aria-valuetext={timecode(playhead, true)}
                min={timelineStart} max={timelineStart + timelineDuration} step="any" value={clamp(playhead, timelineStart, timelineStart + timelineDuration)}
                disabled={!duration} onChange={event => { setSelectedCueId(null); seek(Number(event.target.value)) }}/>
            </div>
            <div className="studio-track studio-video-track">
              {duration > 0 && <button type="button" className="studio-video-block" style={interval(cutStart, cutEnd)}
                aria-label={`Ir ao início de ${title}`} onClick={() => { setSelectedCueId(null); seek(cutStart) }}>{title}</button>}
            </div>
            {hasAudio && <div className="studio-track studio-audio-track">
              <img alt="" src={`${API}/projects/${projectId}/waveform`}
                style={{ width: `${100 * projectDuration / timelineDuration}%`, left: `${-100 * timelineStart / timelineDuration}%` }}
                onError={event => { event.currentTarget.hidden = true }}/>
            </div>}
            <div className="studio-track studio-caption-track" data-disabled={!document.captions.enabled} style={{ minHeight: Math.max(1, captionRows.length) * 27 }}>
              {captionBlocks.map(({ cue, row }) => <button type="button" key={cue.id} style={{ ...interval(cutStart + cue.startSeconds, cutStart + Math.min(duration, cue.endSeconds)), top: row * 27 }}
                title={cue.text} aria-current={selectedCue?.id === cue.id} onClick={() => pickCue(cue)}>{cue.text}</button>)}
            </div>
            {showSource && <><div className="studio-outside-cut" style={{ left: 0, width: `${position(cutStart)}%` }}/><div className="studio-outside-cut" style={{ left: `${position(cutEnd)}%`, right: 0 }}/></>}
            <div className="studio-playhead" aria-hidden="true" style={{ left: `${position(playhead)}%` }}/>
          </div>
        </div>
      </div>
    </section>
    <EditorActivityStatus surface="clip" projectId={projectId} />
  </section>
}
