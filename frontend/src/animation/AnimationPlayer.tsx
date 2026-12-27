import { Component, memo, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { AD_FREE_AREA, CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS, Composition, MINIMUM_MARGINS, components, createWaapiAdapter, findActiveScene } from '@clipforge/animation'
import type { RenderEnvironment, ResolvedComposition } from '@clipforge/animation'
import type { FrameArea, FrameFormat } from '../shared/frameFormats'
import { clock } from './documentModel'
import type { StageView } from './layerClock'

/**
 * Studio Player: draws the resolved composition with the SAME <Composition>
 * and component registry the renderer bundles (animation/src).
 *
 * Determinism (docs/index.html#animacao-principios and #animacao-pacote): the composition only ever
 * receives a frame number. Browser time is used here, in the host, to advance
 * that number while playing; templates and elements never see a clock, so the
 * frame shown for N is the frame the renderer captures for N.
 */

// Safe areas of docs/index.html#animacao-lint, in the units of the layout, so the guides always show the zones the lint
// judges: the vertical ones come from the lint (animation/src/lint/math.ts), the horizontal ones from the shared format.
const MINIMUM = MINIMUM_MARGINS
const CONSERVATIVE = CONSERVATIVE_MARGINS

export type Guides = { minimum: boolean; conservative: boolean }

class StageBoundary extends Component<{ resetKey: string; children: ReactNode }, { resetKey: string; error: Error | null }> {
  state = { resetKey: this.props.resetKey, error: null as Error | null }

  static getDerivedStateFromProps(props: { resetKey: string }, state: { resetKey: string }) {
    return props.resetKey !== state.resetKey ? { resetKey: props.resetKey, error: null } : null
  }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  render() {
    return this.state.error
      ? <div className="animation-stage-error" role="alert"><strong>Falha ao desenhar o quadro</strong><span>{this.state.error.message}</span></div>
      : this.props.children
  }
}

type Size = { width: number; height: number }

function guideRect(margins: typeof MINIMUM, { width, height }: Size) {
  return { x: margins.left, y: margins.top, width: width - margins.left - margins.right, height: height - margins.top - margins.bottom }
}

const areaRect = ({ left, top, right, bottom }: FrameArea) => ({ x: left, y: top, width: right - left, height: bottom - top })

const outsideOf = (r: ReturnType<typeof areaRect>, { width, height }: Size) =>
  `M0 0H${width}V${height}H0Z M${r.x} ${r.y}V${r.y + r.height}H${r.x + r.width}V${r.y}Z`

/** The horizontal has one text area, which blocks, and the band of the caption. */
function HorizontalGuides({ guides, size, text, caption }: { guides: Guides; size: Size; text: FrameArea; caption: FrameArea }) {
  const inside = areaRect(text)
  const band = areaRect(caption)
  return <svg className="animation-guides" viewBox={`0 0 ${size.width} ${size.height}`} aria-hidden="true">
    {guides.minimum && <g>
      <path d={outsideOf(inside, size)} fill="#ff3b3b" fillOpacity="0.16" fillRule="evenodd" />
      <rect {...inside} fill="none" stroke="#ff5c5c" strokeWidth="4" />
      <text x={inside.x + 12} y={inside.y + 38} fill="#ff8a8a" fontSize="32">área de texto (fora dela, bloqueia)</text>
    </g>}
    {guides.conservative && <g>
      <rect {...band} fill="none" stroke="#ffc94d" strokeWidth="4" strokeDasharray="22 14" />
      <text x={band.x + 12} y={band.y - 14} fill="#ffd77a" fontSize="32">faixa da legenda</text>
    </g>}
  </svg>
}

function SafeAreaGuides({ guides, ad, format }: { guides: Guides; ad: boolean; format: FrameFormat }) {
  if (!guides.minimum && !guides.conservative) return null
  if (format.textArea && format.captionArea) return <HorizontalGuides guides={guides} size={format} text={format.textArea} caption={format.captionArea} />
  const minimum = guideRect(MINIMUM, format)
  const conservative = guideRect(CONSERVATIVE, format)
  return <svg className="animation-guides" viewBox={`0 0 ${format.width} ${format.height}`} aria-hidden="true">
    {guides.minimum && <g>
      <path d={outsideOf(minimum, format)} fill="#ff3b3b" fillOpacity="0.16" fillRule="evenodd" />
      <rect {...minimum} fill="none" stroke="#ff5c5c" strokeWidth="4" />
      <text x={minimum.x + 10} y={minimum.y - 14} fill="#ff8a8a" fontSize="34">área mínima (bloqueia)</text>
    </g>}
    {guides.conservative && ad && <g>
      <rect x={AD_FREE_AREA.left} y={AD_FREE_AREA.top} width={AD_FREE_AREA.right - AD_FREE_AREA.left} height={AD_FREE_AREA.bottom - AD_FREE_AREA.top}
        fill="none" stroke="#ffc94d" strokeWidth="4" strokeDasharray="22 14" />
      <text x={AD_FREE_AREA.left + 10} y={AD_FREE_AREA.bottom + 40} fill="#ffd77a" fontSize="34">área livre do anúncio (aviso)</text>
    </g>}
    {guides.conservative && !ad && <g>
      <rect {...conservative} fill="none" stroke="#ffc94d" strokeWidth="4" strokeDasharray="22 14" />
      <text x={conservative.x + 10} y={conservative.y - 14} fill="#ffd77a" fontSize="34">área conservadora (aviso)</text>
      <line x1={CONSERVATIVE.left} x2={format.width - CONSERVATIVE.right} y1={CAPTION_LIMIT_Y} y2={CAPTION_LIMIT_Y} stroke="#ffc94d" strokeWidth="3" strokeDasharray="6 10" />
      <text x={conservative.x + 10} y={CAPTION_LIMIT_Y + 40} fill="#ffd77a" fontSize="30">legendas até y≈{CAPTION_LIMIT_Y}</text>
    </g>}
  </svg>
}

/**
 * Scales the layout to the box width; the composition keeps its own units. The size goes to animation.css, which gives the
 * box the proportion of the format and keeps it whole on the screen.
 */
export function ScaledStage({ children, label, size, view, sheet }: {
  children: ReactNode; label: string; size: Size
  /** More than the size, for who draws over it something that is outside of the screen. */
  view?: StageView | null
  /** Takes what is drawn over the picture, in the pixels of the page: a handle does not shrink with it. */
  sheet?: (element: HTMLDivElement | null) => void
}) {
  const { x, y, width } = view ?? { x: 0, y: 0, width: size.width }
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.25)
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const update = () => setScale(element.clientWidth / width || 0.25)
    update()
    const observer = new ResizeObserver(update)
    observer.observe(element)
    return () => observer.disconnect()
  }, [width])
  return <div className="animation-stage-box" ref={box} style={{ '--stage-width': size.width, '--stage-height': size.height } as CSSProperties}>
    <div className="animation-stage-scale" role="img" aria-label={label} style={{ transform: `scale(${scale}) translate(${-x}px, ${-y}px)` }}>{children}</div>
    {sheet && <div className="animation-stage-sheet" ref={sheet} />}
  </div>
}

type StripProps = { scenes: ResolvedComposition['scenes']; activeId: string | undefined; onSeek: (frame: number) => void }

/** Memoized: a horizontal animation may have hundreds of scenes, and the Player draws again at every frame. */
const SceneStrip = memo(function SceneStrip({ scenes, activeId, onSeek }: StripProps) {
  const strip = useRef<HTMLDivElement>(null)
  // Only the strip moves (scrollIntoView would also move the page).
  useLayoutEffect(() => {
    const element = strip.current
    const active = element?.querySelector<HTMLElement>('[aria-current="true"]')
    if (element && active) element.scrollLeft = active.offsetLeft - (element.clientWidth - active.offsetWidth) / 2
  }, [activeId, scenes])
  return <div className="animation-scene-strip" role="group" aria-label="Cenas na linha do tempo" data-many={scenes.length > 20 ? 'true' : undefined} ref={strip}>
    {scenes.map(item => <button key={item.id} type="button" style={{ flexGrow: item.durationFrames }}
      aria-current={item.id === activeId ? 'true' : undefined} title={item.name + ' · quadros ' + item.startFrame + '–' + (item.endFrame - 1)}
      onClick={() => onSeek(item.startFrame)}>{item.name}</button>)}
  </div>
})

type PlayerProps = {
  format: FrameFormat
  composition: ResolvedComposition | null
  environment: RenderEnvironment | null
  /** Why there is nothing to draw yet (fonts loading, invalid document…). */
  blocked?: ReactNode
  frame: number
  onFrameChange: (frame: number) => void
  onEditScene: (id: string) => void
  guides: Guides
  view: StageView | null
  onSheet: (over: HTMLDivElement | null) => void
  onBelow: (below: HTMLDivElement | null) => void
  /** Drawn above the composition and below the guides (parity overlay). */
  overlay?: ReactNode
  note?: ReactNode
}

export default function AnimationPlayer({ format, composition, environment, blocked, frame, onFrameChange, onEditScene, guides, view, onSheet, onBelow, overlay, note }: PlayerProps) {
  const [playing, setPlaying] = useState(false)
  const [loop, setLoop] = useState(true)
  const [playFrame, setPlayFrame] = useState(frame)
  // Frame where the current playback started; set by the play button only, so
  // the clock does not restart on every frame it reports.
  const [anchor, setAnchor] = useState(0)
  const stage = useRef<HTMLDivElement>(null)
  const duration = composition?.durationFrames ?? 0
  const fps = composition?.fps ?? 30
  const last = Math.max(0, duration - 1)
  const shown = Math.min(playing ? playFrame : frame, last)

  // Host-side clock: only turns elapsed time into a frame number.
  useEffect(() => {
    if (!playing || duration === 0) return
    const startFrame = Math.min(anchor, last)
    let start = 0
    let handle = 0
    const tick = (now: number) => {
      if (!start) start = now
      let next = startFrame + Math.floor(((now - start) * fps) / 1000)
      if (next > last) {
        if (!loop) {
          setPlaying(false)
          onFrameChange(last)
          return
        }
        next %= duration
      }
      setPlayFrame(next)
      handle = requestAnimationFrame(tick)
    }
    handle = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(handle)
  }, [playing, anchor, duration, last, fps, loop, onFrameChange])

  // CSS/WAAPI animations inside the stage are paused and positioned from the
  // frame, with the runtime's own adapter, scoped to the stage so the Studio's
  // UI animations are left alone.
  useLayoutEffect(() => {
    const element = stage.current
    if (!element || !composition) return
    const scoped = { getAnimations: () => element.getAnimations({ subtree: true }) } as unknown as Document
    createWaapiAdapter(scoped, composition.fps).seek(shown)
  }, [composition, shown])

  function pause() {
    setPlaying(false)
    onFrameChange(shown)
  }

  function play() {
    const from = frame >= last ? 0 : frame
    setAnchor(from)
    setPlayFrame(from)
    setPlaying(true)
  }

  const seek = useCallback((next: number) => {
    setPlaying(false)
    onFrameChange(Math.max(0, Math.min(last, Math.round(next))))
  }, [last, onFrameChange])

  const scene = composition ? findActiveScene(composition, shown) : undefined
  // From a minute on, one step of the bar is many frames: the time shows minutes and there are jumps.
  const long = duration >= 60 * fps
  const scenes = composition?.scenes ?? []
  const sceneAt = scene ? scenes.findIndex(item => item.id === scene.id) : -1

  return <section className="animation-player" aria-label="Player">
    <ScaledStage label={'Prévia do quadro ' + shown} size={format} view={view} sheet={onSheet}>
      {composition && environment
        ? <StageBoundary resetKey={(composition.documentSha256 ?? '') + ':' + shown}>
          {/* lang matches the renderer page (<html lang="pt-BR">). <Composition>
              provides composition.data to dataRef props itself, as in the renderer. */}
          <div className="animation-stage-host" lang="pt-BR" ref={stage}>
            <Composition composition={composition} frame={shown} environment={environment} components={components} />
          </div>
        </StageBoundary>
        : <div className="animation-stage-blocked">{blocked ?? 'Sem composição para desenhar.'}</div>}
      {overlay}
      <SafeAreaGuides guides={guides} ad={composition?.destination === 'ad'} format={format} />
    </ScaledStage>
    <div className="animation-stage-below" ref={onBelow} />
    {note}
    <div className="animation-transport">
      <button type="button" onClick={() => (playing ? pause() : play())}
        disabled={!composition} aria-pressed={playing}>{playing ? 'Pausar' : 'Reproduzir'}</button>
      <button type="button" onClick={() => seek(shown - 1)} disabled={!composition || shown <= 0} aria-label="Quadro anterior">‹</button>
      <button type="button" onClick={() => seek(shown + 1)} disabled={!composition || shown >= last} aria-label="Próximo quadro">›</button>
      <label className="animation-inline">Quadro
        <input type="number" min={0} max={last} value={shown} disabled={!composition}
          onChange={event => { if (event.target.value !== '') seek(Number(event.target.value)) }} />
      </label>
      <span className="animation-muted">/ {last} · {clock(shown, fps, long)}{long && ' de ' + clock(duration, fps, true)}</span>
      <label className="animation-inline"><input type="checkbox" checked={loop} onChange={event => setLoop(event.target.checked)} /> Repetir</label>
      {long && <>
        <button type="button" onClick={() => seek(shown - 10 * fps)} disabled={shown <= 0} aria-label="Voltar 10 segundos">−10 s</button>
        <button type="button" onClick={() => seek(shown + 10 * fps)} disabled={shown >= last} aria-label="Avançar 10 segundos">+10 s</button>
        <button type="button" onClick={() => seek(scenes[sceneAt - 1].startFrame)} disabled={sceneAt <= 0}>Cena anterior</button>
        <button type="button" onClick={() => seek(scenes[sceneAt + 1].startFrame)} disabled={sceneAt < 0 || sceneAt >= scenes.length - 1}>Próxima cena</button>
        <button type="button" onClick={() => { if (scene) onEditScene(scene.id) }} disabled={!scene}>Editar cena {sceneAt + 1} de {scenes.length}</button>
      </>}
    </div>
    <input className="animation-scrubber" type="range" min={0} max={last} step={1} value={shown} disabled={!composition}
      aria-label="Quadro da prévia" onChange={event => seek(Number(event.target.value))} />
    {composition && <SceneStrip scenes={composition.scenes} activeId={scene?.id} onSeek={seek} />}
  </section>
}
