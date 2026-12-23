import { Component, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AD_FREE_AREA, CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS, Composition, MINIMUM_MARGINS, components, createWaapiAdapter, findActiveScene } from '@clipforge/animation'
import type { RenderEnvironment, ResolvedComposition } from '@clipforge/animation'

/**
 * Studio Player: draws the resolved composition with the SAME <Composition>
 * and component registry the renderer bundles (animation/src).
 *
 * Determinism (docs/index.html#animacao-principios and #animacao-pacote): the composition only ever
 * receives a frame number. Browser time is used here, in the host, to advance
 * that number while playing; templates and elements never see a clock, so the
 * frame shown for N is the frame the renderer captures for N.
 */

export const STAGE_WIDTH = 1080
export const STAGE_HEIGHT = 1920

// Safe areas of docs/index.html#animacao-lint, in 1080 × 1920 units, imported from the lint
// (animation/src/lint/math.ts) so the guides always show the zones the lint judges.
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

function guideRect(margins: typeof MINIMUM) {
  return { x: margins.left, y: margins.top, width: STAGE_WIDTH - margins.left - margins.right, height: STAGE_HEIGHT - margins.top - margins.bottom }
}

function SafeAreaGuides({ guides, ad }: { guides: Guides; ad: boolean }) {
  if (!guides.minimum && !guides.conservative) return null
  const minimum = guideRect(MINIMUM)
  const conservative = guideRect(CONSERVATIVE)
  const outside = (r: ReturnType<typeof guideRect>) =>
    `M0 0H${STAGE_WIDTH}V${STAGE_HEIGHT}H0Z M${r.x} ${r.y}V${r.y + r.height}H${r.x + r.width}V${r.y}Z`
  return <svg className="animation-guides" viewBox={`0 0 ${STAGE_WIDTH} ${STAGE_HEIGHT}`} aria-hidden="true">
    {guides.minimum && <g>
      <path d={outside(minimum)} fill="#ff3b3b" fillOpacity="0.16" fillRule="evenodd" />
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
      <line x1={CONSERVATIVE.left} x2={STAGE_WIDTH - CONSERVATIVE.right} y1={CAPTION_LIMIT_Y} y2={CAPTION_LIMIT_Y} stroke="#ffc94d" strokeWidth="3" strokeDasharray="6 10" />
      <text x={conservative.x + 10} y={CAPTION_LIMIT_Y + 40} fill="#ffd77a" fontSize="30">legendas até y≈{CAPTION_LIMIT_Y}</text>
    </g>}
  </svg>
}

/** Scales the 1080 × 1920 layout to the box width; the composition keeps its own units. */
export function ScaledStage({ children, label }: { children: ReactNode; label: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.25)
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const update = () => setScale(element.clientWidth / STAGE_WIDTH || 0.25)
    update()
    const observer = new ResizeObserver(update)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  return <div className="animation-stage-box" ref={box} role="img" aria-label={label}>
    <div className="animation-stage-scale" style={{ transform: `scale(${scale})` }}>{children}</div>
  </div>
}

type PlayerProps = {
  composition: ResolvedComposition | null
  environment: RenderEnvironment | null
  /** Why there is nothing to draw yet (fonts loading, invalid document…). */
  blocked?: ReactNode
  frame: number
  onFrameChange: (frame: number) => void
  guides: Guides
  /** Drawn above the composition and below the guides (parity overlay). */
  overlay?: ReactNode
  note?: ReactNode
}

export default function AnimationPlayer({ composition, environment, blocked, frame, onFrameChange, guides, overlay, note }: PlayerProps) {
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

  function seek(next: number) {
    if (playing) setPlaying(false)
    onFrameChange(Math.max(0, Math.min(last, Math.round(next))))
  }

  const scene = composition ? findActiveScene(composition, shown) : undefined

  return <section className="animation-player" aria-label="Player">
    <ScaledStage label={'Prévia do quadro ' + shown}>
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
      <SafeAreaGuides guides={guides} ad={composition?.destination === 'ad'} />
    </ScaledStage>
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
      <span className="animation-muted">/ {last} · {(shown / fps).toFixed(2).replace('.', ',')} s</span>
      <label className="animation-inline"><input type="checkbox" checked={loop} onChange={event => setLoop(event.target.checked)} /> Repetir</label>
    </div>
    <input className="animation-scrubber" type="range" min={0} max={last} step={1} value={shown} disabled={!composition}
      aria-label="Quadro da prévia" onChange={event => seek(Number(event.target.value))} />
    {composition && <div className="animation-scene-strip" role="group" aria-label="Cenas na linha do tempo">
      {composition.scenes.map(item => <button key={item.id} type="button" style={{ flexGrow: item.durationFrames }}
        aria-current={item.id === scene?.id ? 'true' : undefined} title={item.name + ' · quadros ' + item.startFrame + '–' + (item.endFrame - 1)}
        onClick={() => seek(item.startFrame)}>{item.name}</button>)}
    </div>}
  </section>
}
