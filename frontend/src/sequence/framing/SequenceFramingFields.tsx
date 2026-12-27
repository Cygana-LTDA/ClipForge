import { useEffect, useRef, useState } from 'react'
import SequenceCurveField from '../base/SequenceCurveField'
import SourceStage from './SourceStage'
import type { Picture, StageMedia } from './SourceStage'
import type { Segment } from '../base/sequenceAssembly'
import { framedPicture, framingWindow, grabWindow, holdWindow, placePoint } from './sequenceFraming'
import type { FramingPoint, PicturePoint, SourceFraming } from './sequenceFraming'
import { framingAspects } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'

export type FramingCapabilities = { maxPoints: number; minSize: number; minAspect: number; maxAspect: number; canvasAspect: number }
const round = (value: number) => Math.round(value * 10_000) / 10_000

/** Framing on the source: the window is drawn over the original and, beside it, what the render cuts out at that frame. */
export default function SequenceFramingFields({ initial, capabilities, segment, projectId, offset, length, extent, curves, shapes }: {
  initial?: SourceFraming; capabilities: FramingCapabilities; segment: Segment; projectId: string
  /** Frame of the animation clock on which the segment starts, its length and the last editable frame + 1. */
  offset: number; length: number; extent: number; curves: string[]; shapes: string[]
}) {
  const { format } = useSequenceScreen()
  const aspects = framingAspects(format)
  const [points, setPoints] = useState<FramingPoint[]>(initial?.points ?? [{ frame: 0, x: .5, y: .5, curve: 'linear' }])
  const [size, setSize] = useState(initial?.size ?? 1)
  const [aspect, setAspect] = useState(initial?.aspect ?? capabilities.canvasAspect)
  const [customAspect, setCustomAspect] = useState(false)
  const [local, setLocal] = useState(0)
  const [picture, setPicture] = useState<Picture | null>(null)
  const [still, setStill] = useState(false)
  const [playing, setPlaying] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const shown = useRef<StageMedia>(null)
  // Distance between the finger and the centre of the window, kept while it is dragged.
  const grip = useRef<PicturePoint>({ x: 0, y: 0 })
  const result = useRef<HTMLCanvasElement>(null)
  const frame = local + offset
  const framing = { points: [...points].sort((a, b) => a.frame - b.frame), size, aspect }
  const frameWindow = picture && framingWindow(framing, frame, picture.width, picture.height)
  const known = aspects.find(item => item.value === aspect)?.key
  const full = points.length >= capabilities.maxPoints

  function draw() {
    const context = result.current?.getContext('2d')
    if (!context || !shown.current || !frameWindow) return
    const size = framedPicture(aspect, false, format)
    const scale = context.canvas.width / format.width
    context.fillStyle = '#000'
    context.fillRect(0, 0, context.canvas.width, context.canvas.height)
    context.drawImage(shown.current, frameWindow.left, frameWindow.top, frameWindow.width, frameWindow.height,
      (format.width - size.width) / 2 * scale, (format.height - size.height) / 2 * scale, size.width * scale, size.height * scale)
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
    video.current?.pause()
    setPlaying(false)
    setLocal(next)
  }
  function play() {
    if (playing) { video.current?.pause(); return }
    if (local >= length - 1 && video.current) { setLocal(0); video.current.currentTime = segment.sourceStartSeconds + .0005 }
    // A pause before the first frame rejects the promise; a file that cannot play is reported by the stage.
    void video.current?.play().catch(() => undefined)
  }
  const closed = full && !points.some(point => point.frame === frame)
  function centre(x: number, y: number) {
    // The point stops where the window stops, so a drag that went past the edge comes back at once.
    if (closed || !picture || !frameWindow) return
    const at = holdWindow({ x, y }, frameWindow, picture)
    setPoints(placePoint(framing.points, frame, round(at.x), round(at.y)))
  }
  function drag(phase: 'start' | 'move' | 'end', at: PicturePoint) {
    if (!picture || !frameWindow) return
    if (phase === 'start') {
      video.current?.pause()
      grip.current = grabWindow(at, frameWindow, picture)
      // Holding the window is not a change yet: a tap on it must not leave a point behind.
      if (grip.current.x || grip.current.y) return
    }
    centre(at.x + grip.current.x, at.y + grip.current.y)
  }
  function addHere() {
    if (!frameWindow || !picture) return
    setPoints(placePoint(framing.points, frame, round((frameWindow.left + frameWindow.width / 2) / picture.width),
      round((frameWindow.top + frameWindow.height / 2) / picture.height)))
  }
  const edit = (index: number, change: Partial<FramingPoint>) =>
    setPoints(points.map((point, position) => position === index ? { ...point, ...change } : point))

  /** From this point to the next one in time. */
  function stretchOf(point: FramingPoint) {
    const next = framing.points.findIndex(other => other.frame > point.frame)
    if (next < 0) return null
    const frames = framing.points[next].frame - point.frame
    const now = (frame - point.frame) / frames
    return { from: `ponto ${next}`, to: `ponto ${next + 1}`, frames, now: now >= 0 && now <= 1 ? now : null }
  }

  return <div className="framing-fields">
    <input type="hidden" name="framing" value={JSON.stringify(framing)} />
    <div className="framing-stage" data-format={format.name}>
      <SourceStage projectId={projectId} video={video} playing={playing} seconds={segment.sourceStartSeconds + local / 30}
        label="Imagem original. Arraste a janela do recorte ou use as setas do teclado" onPicture={setPicture} onFrame={setStill}
        onShown={media => { shown.current = media; draw() }} onPlaying={setPlaying} onDrag={drag}
        onNudge={(x, y) => frameWindow && picture && centre((frameWindow.left + frameWindow.width / 2) / picture.width + x,
          (frameWindow.top + frameWindow.height / 2) / picture.height + y)}>
        {frameWindow && picture && <span className="framing-window" style={{
          left: `${frameWindow.left / picture.width * 100}%`, top: `${frameWindow.top / picture.height * 100}%`,
          width: `${frameWindow.width / picture.width * 100}%`, height: `${frameWindow.height / picture.height * 100}%`,
        }} />}
      </SourceStage>
      <canvas ref={result} width={format.width / 4} height={format.height / 4} className="framing-result" role="img" aria-label="Enquadramento resultante neste quadro" />
    </div>
    <label>Quadro no trecho · {local}<input type="range" min={0} max={Math.max(0, length - 1)} step={1} value={local}
      onChange={event => seek(Number(event.target.value))} /></label>
    <div className="assembly-actions">
      <button type="button" className="secondary" disabled={!picture || still} onClick={play}>{playing ? 'Pausar' : 'Ver o movimento'}</button>
      <button type="button" className="secondary" disabled={!picture || full} onClick={addHere}>Marcar ponto neste quadro</button>
    </div>
    <p>Arraste a janela sobre a imagem, ou toque fora dela para levá-la até ali. Isso marca ou muda o ponto deste quadro. O recorte para na borda da imagem.</p>
    {still && <p>O navegador não toca este arquivo: a imagem é um quadro parado. Confira o movimento na prévia da revisão.</p>}
    {closed && <p role="status">O limite de {capabilities.maxPoints} pontos foi atingido. Vá a um ponto que já existe ou remova um.</p>}
    <div className="assembly-pair">
      <label>Tamanho do recorte (fração)<input type="number" min={capabilities.minSize} max={1} step="any" required value={size}
        onChange={event => setSize(Number(event.target.value))} /></label>
      <label>Formato do recorte<select value={customAspect ? 'other' : known ?? 'other'} onChange={event => {
        const chosen = aspects.find(item => item.key === event.target.value)
        setCustomAspect(!chosen)
        if (chosen) setAspect(chosen.value)
      }}>{aspects.map(({ key, label }) => <option key={key} value={key}>{label}</option>)}<option value="other">Outra</option></select></label>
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
        <SequenceCurveField label="Curva até o próximo ponto" value={point.curve} simple={curves} shapes={shapes} stretch={stretchOf(point)} onChange={curve => edit(index, { curve })} />
        <button type="button" className="mini-button" disabled={point.frame < offset || point.frame >= offset + length}
          aria-label={`Ir ao ponto ${index + 1}`} onClick={() => seek(point.frame - offset)}>Ir</button>
        <button type="button" className="mini-button" disabled={points.length === 1} aria-label={`Remover ponto ${index + 1}`}
          onClick={() => setPoints(points.filter((_, position) => position !== index))}>Remover</button>
      </div>)}
    </fieldset>
  </div>
}
