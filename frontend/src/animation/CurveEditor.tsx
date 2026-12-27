import { useEffect, useMemo, useRef, useState } from 'react'
import { SIMPLE_CURVES, fitCurve, parseCurve } from '../../../animation/src/time/curve.ts'
import type { CurveParse, MotionCurve } from '../../../animation/src/time/curve.ts'
import DragHandle from '../shared/DragHandle'
import CurveNumberFields from '../shared/CurveNumberFields'
import { curveKind, curveNames, curveNumbers, curveOfKind } from '../shared/sequenceCurves'
import { HANDLE_STEP, curveHandles, curveOutline, curveView, moveHandle } from './curveHandles'
import type { CurvePlace } from './curveHandles'
import './curve.css'

/**
 * Curve of one stretch: the shapes in pictures, the drawing with handles to drag and the numbers beside it. All of them
 * write the same text in the document, the one an agent writes, and every line drawn here is read from the curve that the
 * preview uses: the engine's in the Studio (docs/index.html#animacao-studio), `editingCurve` in Edição (#ritmo-edicao).
 */

const KINDS = [...SIMPLE_CURVES, ...Object.keys(curveNumbers)]
const number = (value: number) => String(Math.round(value * 10_000) / 10_000).replace('.', ',')

const line = (curve: MotionCurve, { low, high }: { low: number; high: number }, steps?: number) =>
  curveOutline(curve, steps).map(({ u, value }, index) => `${index ? 'L' : 'M'}${(u * 100).toFixed(2)} ${((high - value) / (high - low) * 100).toFixed(2)}`).join('')

/** A shape with the numbers it starts from. */
function picture(kind: string, read: (curve: string) => CurveParse) {
  const parsed = read(curveOfKind(kind))
  return parsed.ok ? line(parsed.curve, { low: -.1, high: 1.2 }, 48) : ''
}

export type CurveStretch = {
  /** Values at the two ends, as they are read by a person. */
  from: string
  to: string
  /** Of the stretch; null when it cannot be told here, as with a word of the narration. */
  frames: number | null
  /** Share of the stretch already gone at the frame of the preview; null outside of it. */
  now: number | null
}

export default function CurveEditor({ name, value, pointer, kinds = KINDS, read = parseCurve, stretch, onChange }: {
  /** Tells apart the choices of two editors on the same page. */
  name: string
  value: string
  /** Of the value in a document of animation, for whoever takes the person to an error. */
  pointer?: string
  /** The shapes on offer, and how their text is read. */
  kinds?: readonly string[]; read?: (curve: string) => CurveParse
  stretch: CurveStretch; onChange: (curve: string) => void
}) {
  const kind = curveKind(value)
  const parsed = useMemo(() => read(value), [value, read])
  return <div className="animation-curve">
    <div className="animation-curve-kinds" role="radiogroup" aria-label="Forma da curva" data-pointer={pointer} tabIndex={-1}>
      {kinds.map(item => <label key={item}>
        <input type="radio" name={name} checked={kind === item} onChange={() => onChange(curveOfKind(item))} />
        <svg viewBox="-4 -4 108 108" preserveAspectRatio="none" aria-hidden="true"><path d={picture(item, read)} /></svg>
        <span>{curveNames[item] ?? item}</span>
      </label>)}
    </div>
    {parsed.ok ? <CurveGraph curve={parsed.curve} stretch={stretch} onChange={onChange} />
      : <p className="animation-curve-broken" role="status">Complete a curva para ver o desenho. O que falta está logo abaixo.</p>}
    <CurveNumberFields value={value} onChange={onChange} />
  </div>
}

function CurveGraph({ curve, stretch, onChange }: { curve: MotionCurve; stretch: CurveStretch; onChange: (curve: string) => void }) {
  const plot = useRef<HTMLDivElement>(null)
  // The scale of the start of a drag: it stands still, or the curve would run from the finger.
  const [held, setHeld] = useState<ReturnType<typeof curveView> | null>(null)
  // What the video shows: with the frames of the stretch, each hit falls on a whole one.
  const fitted = useMemo(() => (stretch.frames ? fitCurve(curve, stretch.frames) : curve), [curve, stretch.frames])
  const handles = curveHandles(fitted)
  const view = held ?? curveView(fitted)
  const across = (u: number) => `${u * 100}%`
  const down = (share: number) => `${(view.high - share) / (view.high - view.low) * 100}%`

  function move(index: number, to: CurvePlace) {
    const next = moveHandle(fitted, index, to)
    if (next !== curve.text) onChange(next)
  }

  return <>
    <Rhythm curve={fitted} frames={stretch.frames} />
    <div className="animation-curve-graph">
      <div className="animation-curve-plot" ref={plot}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label={`Desenho da curva ${curve.text}, de ${stretch.from} a ${stretch.to}`}>
          {curve.ramps && <>
            <rect className="is-ramp" x={0} y={0} width={curve.ramps[0] * 100} height={100} />
            <rect className="is-ramp" x={100 - curve.ramps[1] * 100} y={0} width={curve.ramps[1] * 100} height={100} />
          </>}
          {[0, 1].map(share => <line key={share} className="is-end" x1={0} x2={100} y1={(view.high - share) / (view.high - view.low) * 100} y2={(view.high - share) / (view.high - view.low) * 100} />)}
          {handles.map(({ from, u, value }, index) => from && <line key={index} className="is-arm" x1={from.u * 100} x2={u * 100}
            y1={(view.high - from.value) / (view.high - view.low) * 100} y2={(view.high - value) / (view.high - view.low) * 100} />)}
          <path d={line(fitted, view)} />
        </svg>
        <span className="animation-curve-end" style={{ top: down(1), right: 0 }}>{stretch.to}</span>
        <span className="animation-curve-end is-start" style={{ top: down(0), left: 0 }}>{stretch.from}</span>
        {stretch.now !== null && <span className="animation-curve-now" style={{ left: across(stretch.now), top: down(fitted.at(stretch.now)) }} aria-hidden="true" />}
        {handles.map(({ label, numbers, u, value }, index) => {
          const both = numbers.u !== undefined && numbers.value !== undefined
          const size = Math.abs(value - 1)
          const text = both ? `${number(u)} no tempo, ${number(value)} no caminho` : number(numbers.u === undefined ? size : u)
          return <DragHandle key={index} box={plot} at={{ x: u, y: (view.high - value) / (view.high - view.low) }} label={label}
            shape={both ? undefined : numbers.u === undefined ? 'down' : 'across'}
            now={numbers.u === undefined ? size : u} min={0} max={numbers.u === undefined ? .5 : 1} text={text} bubble={both ? number(u) + ' · ' + number(value) : text}
            onStart={() => setHeld(view)} onEnd={() => setHeld(null)}
            onDrag={at => move(index, { u: at.x, value: Math.min(view.high, Math.max(view.low, view.high - at.y * (view.high - view.low))) })}
            // A handle of one direction takes the four arrows, as any slider does.
            onNudge={(right, up) => move(index, both ? { u: u + right * HANDLE_STEP, value: value + up * HANDLE_STEP }
              : { u: u + (right + up) * HANDLE_STEP, value: value + (right + up) * HANDLE_STEP })} />
        })}
      </div>
    </div>
    <p className="animation-curve-hint">
      {curve.ramps && 'Nas faixas claras ele acelera e freia; no meio, anda na velocidade máxima. '}
      {handles.length > 0 ? 'Arraste as bolinhas, use as setas do teclado (Shift anda dez vezes mais) ou digite os números.' : 'Esta curva não tem números para ajustar.'}
    </p>
  </>
}

/** The stretch in its real time, on a line, for whoever does not read a graph: the same frames and curve of the preview. */
function Rhythm({ curve, frames }: { curve: MotionCurve; frames: number | null }) {
  const [frame, setFrame] = useState<number | null>(null)
  const playing = frame !== null
  // Without the frames of the stretch there is no real time to show.
  const length = frames ?? 0
  useEffect(() => {
    if (!playing || !length) return
    let start = 0
    let request = requestAnimationFrame(function tick(now) {
      start ||= now
      // Half a second standing at the end, or the eye does not see where it stopped.
      const next = Math.floor((now - start) * 30 / 1000) % (length + 15)
      setFrame(Math.min(next, length))
      request = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(request)
  }, [playing, length])
  if (!length) return null
  return <div className="animation-rhythm">
    <button type="button" aria-pressed={playing} onClick={() => setFrame(playing ? null : 0)}>{playing ? 'Parar' : 'Ver o ritmo'}</button>
    <span className="animation-rhythm-track" aria-hidden="true"><span><i style={{ left: `${curve.at((frame ?? 0) / length) * 100}%` }} /></span></span>
  </div>
}
