import { useEffect, useRef, useState } from 'react'
import type { MouseEvent, ReactNode } from 'react'
import { API } from './projectMedia'
import type { Segment } from './sequenceAssembly'
import { framedPicture, framingWindow, placePoint } from './sequenceFraming'
import type { FramingPoint, SourceFraming } from './sequenceFraming'

export type FramingCapabilities = { maxPoints: number; minSize: number; minAspect: number; maxAspect: number; canvasAspect: number }
const aspects = [['full', 'Tela inteira (9:16)'], ['half', 'Meia tela (9:8)'], ['wide', 'Quadro largo (16:9)'], ['other', 'Outra']] as const
const aspectValues: Record<string, number> = { full: 9 / 16, half: 9 / 8, wide: 16 / 9 }
const round = (value: number) => Math.round(value * 10_000) / 10_000

/** Framing on the source: the window is drawn over the original and, beside it, what the render cuts out at that frame. */
export default function SequenceFramingFields({ initial, capabilities, segment, projectId, offset, length, extent, curves }: {
  initial?: SourceFraming; capabilities: FramingCapabilities; segment: Segment; projectId: string
  /** Frame of the animation clock on which the segment starts, its length and the last editable frame + 1. */
  offset: number; length: number; extent: number; curves: ReactNode
}) {
  const [points, setPoints] = useState<FramingPoint[]>(initial?.points ?? [{ frame: 0, x: .5, y: .5, curve: 'linear' }])
  const [size, setSize] = useState(initial?.size ?? 1)
  const [aspect, setAspect] = useState(initial?.aspect ?? capabilities.canvasAspect)
  const [customAspect, setCustomAspect] = useState(false)
  const [local, setLocal] = useState(0)
  const [picture, setPicture] = useState<{ width: number; height: number } | null>(null)
  const [failed, setFailed] = useState(false)
  const [playing, setPlaying] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const result = useRef<HTMLCanvasElement>(null)
  const frame = local + offset
  const framing = { points: [...points].sort((a, b) => a.frame - b.frame), size, aspect }
  const frameWindow = picture && framingWindow(framing, frame, picture.width, picture.height)
  const known = aspects.find(([key]) => aspectValues[key] === aspect)?.[0]
  const full = points.length >= capabilities.maxPoints

  function draw() {
    const context = result.current?.getContext('2d')
    if (!context || !video.current || !frameWindow) return
    const shown = framedPicture(aspect, false)
    const scale = context.canvas.width / 1080
    context.fillStyle = '#000'
    context.fillRect(0, 0, context.canvas.width, context.canvas.height)
    context.drawImage(video.current, frameWindow.left, frameWindow.top, frameWindow.width, frameWindow.height,
      (1080 - shown.width) / 2 * scale, (1920 - shown.height) / 2 * scale, shown.width * scale, shown.height * scale)
  }
  // The canvas mirrors the video element, which is outside React: redraw whenever the window or the frame changes.
  useEffect(draw)

  useEffect(() => {
    if (!playing) return
    const player = video.current
    let request = 0
    const follow = () => {
      if (!player) return
      const next = Math.floor((player.currentTime - segment.sourceStartSeconds) * 30 + .01)
      if (next >= length - 1) { player.pause(); setLocal(length - 1); return }
      setLocal(Math.max(0, next))
      request = requestAnimationFrame(follow)
    }
    request = requestAnimationFrame(follow)
    return () => cancelAnimationFrame(request)
  }, [playing, length, segment.sourceStartSeconds])

  function seek(next: number) {
    setLocal(next)
    if (!video.current) return
    video.current.pause()
    // Half a millisecond past the boundary, so rounding never shows the previous frame.
    video.current.currentTime = segment.sourceStartSeconds + next / 30 + .0005
  }
  function play() {
    if (playing) { video.current?.pause(); return }
    if (local >= length - 1) seek(0)
    void video.current?.play().catch(() => setFailed(true))
  }
  function place(event: MouseEvent<HTMLButtonElement>) {
    // A keyboard press has no position on the picture; the fields below cover that case.
    if (event.detail === 0 || full && !points.some(point => point.frame === frame)) return
    const area = event.currentTarget.getBoundingClientRect()
    setPoints(placePoint(framing.points, frame, round((event.clientX - area.left) / area.width), round((event.clientY - area.top) / area.height)))
  }
  function addHere() {
    if (!frameWindow || !picture) return
    setPoints(placePoint(framing.points, frame, round((frameWindow.left + frameWindow.width / 2) / picture.width),
      round((frameWindow.top + frameWindow.height / 2) / picture.height)))
  }
  const edit = (index: number, change: Partial<FramingPoint>) =>
    setPoints(points.map((point, position) => position === index ? { ...point, ...change } : point))

  return <div className="framing-fields">
    <input type="hidden" name="framing" value={JSON.stringify(framing)} />
    <div className="framing-stage">
      <button type="button" className="framing-source" onClick={place} aria-label="Imagem original: clique no centro do enquadramento neste quadro">
        <video ref={video} src={`${API}/projects/${projectId}/video`} preload="auto" playsInline muted
          onLoadedMetadata={event => {
            setPicture({ width: event.currentTarget.videoWidth, height: event.currentTarget.videoHeight }); setFailed(false); seek(local)
          }}
          onSeeked={draw} onLoadedData={draw} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onError={() => setFailed(true)} />
        {frameWindow && picture && <span className="framing-window" style={{
          left: `${frameWindow.left / picture.width * 100}%`, top: `${frameWindow.top / picture.height * 100}%`,
          width: `${frameWindow.width / picture.width * 100}%`, height: `${frameWindow.height / picture.height * 100}%`,
        }} />}
      </button>
      <canvas ref={result} width={270} height={480} className="framing-result" role="img" aria-label="Enquadramento resultante neste quadro" />
    </div>
    {failed && <p role="alert">O navegador não abriu o vídeo original. Preencha os pontos pelos campos e confira na prévia da revisão.</p>}
    <label>Quadro no trecho · {local}<input type="range" min={0} max={Math.max(0, length - 1)} step={1} value={local}
      onChange={event => seek(Number(event.target.value))} /></label>
    <div className="assembly-actions">
      <button type="button" className="secondary" disabled={!picture} onClick={play}>{playing ? 'Pausar' : 'Ver o movimento'}</button>
      <button type="button" className="secondary" disabled={!picture || full} onClick={addHere}>Marcar ponto neste quadro</button>
    </div>
    <p>Clique na imagem para pôr o centro ali. O recorte para na borda da imagem e nunca mostra fundo.</p>
    <div className="assembly-pair">
      <label>Tamanho do recorte (fração)<input type="number" min={capabilities.minSize} max={1} step="any" required value={size}
        onChange={event => setSize(Number(event.target.value))} /></label>
      <label>Formato do recorte<select value={customAspect ? 'other' : known ?? 'other'} onChange={event => {
        setCustomAspect(event.target.value === 'other')
        if (event.target.value !== 'other') setAspect(aspectValues[event.target.value])
      }}>{aspects.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      {(customAspect || !known) && <label>Largura dividida pela altura<input type="number" min={capabilities.minAspect} max={capabilities.maxAspect}
        step="any" required value={aspect} onChange={event => setAspect(Number(event.target.value))} /></label>}
    </div>
    <fieldset className="finish-keys">
      <legend>Pontos do enquadramento · {points.length} de {capabilities.maxPoints}</legend>
      {points.map((point, index) => <div className="finish-key framing-point" key={index}>
        <label>{offset ? 'Quadro no relógio da animação' : 'Quadro no trecho'}<input type="number" min={0} max={extent - 1} step={1} required value={point.frame}
          onChange={event => edit(index, { frame: Number(event.target.value) })} /></label>
        <label>Centro horizontal (0 a 1)<input type="number" min={0} max={1} step="any" required value={point.x}
          onChange={event => edit(index, { x: Number(event.target.value) })} /></label>
        <label>Centro vertical (0 a 1)<input type="number" min={0} max={1} step="any" required value={point.y}
          onChange={event => edit(index, { y: Number(event.target.value) })} /></label>
        <label>Curva até o próximo ponto<select value={point.curve} onChange={event => edit(index, { curve: event.target.value })}>{curves}</select></label>
        <button type="button" className="mini-button" disabled={points.length === 1} aria-label={`Remover ponto ${index + 1}`}
          onClick={() => setPoints(points.filter((_, position) => position !== index))}>Remover</button>
      </div>)}
    </fieldset>
  </div>
}
