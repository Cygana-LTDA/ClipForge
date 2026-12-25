import { useEffect, useMemo, useRef, useState } from 'react'
import { SIMPLE_CURVES, fitCurve, parseCurve } from '@clipforge/animation'
import type { MotionCurve } from '@clipforge/animation'
import { CurveNumberFields } from '../SequenceCurveField'
import { curveKind, curveNames, curveNumbers, curveOfKind } from '../sequenceCurves'
import { HANDLE_STEP, curveHandles, curveOutline, curveView, moveHandle } from './curveHandles'
import type { CurvePlace } from './curveHandles'

/**
 * Curve of one stretch: the shapes in pictures, the drawing with handles to drag and the numbers beside it. All of them
 * write the same text in the document, the one an agent writes, and every line drawn here is read from the engine's curve
 * (docs/index.html#animacao-studio).
 */

const KINDS = [...SIMPLE_CURVES, ...Object.keys(curveNumbers)]
const number = (value: number) => String(Math.round(value * 10_000) / 10_000).replace('.', ',')

const line = (curve: MotionCurve, { low, high }: { low: number; high: number }, steps?: number) =>
  curveOutline(curve, steps).map(({ u, value }, index) => `${index ? 'L' : 'M'}${(u * 100).toFixed(2)} ${((high - value) / (high - low) * 100).toFixed(2)}`).join('')

/** Each shape with the numbers it starts from. */
const pictures = KINDS.map(kind => {
  const parsed = parseCurve(curveOfKind(kind))
  return { kind, path: parsed.ok ? line(parsed.curve, { low: -.1, high: 1.2 }, 48) : '' }
})

export type CurveStretch = {
  /** Values at the two ends, as they are read by a person. */
  from: string
  to: string
  /** Of the stretch; null when it cannot be told here, as with a word of the narration. */
  frames: number | null
  /** Share of the stretch already gone at the frame of the preview; null outside of it. */
  now: number | null
}

export default function CurveEditor({ name, value, pointer, stretch, onChange }: {
  /** Tells apart the choices of two editors on the same page. */
  name: string
  value: string; pointer: string; stretch: CurveStretch; onChange: (curve: string) => void
}) {
  const kind = curveKind(value)
  const parsed = useMemo(() => parseCurve(value), [value])
  return <div className="animation-curve">
    <div className="animation-curve-kinds" role="radiogroup" aria-label="Forma da curva" data-pointer={pointer} tabIndex={-1}>
      {pictures.map(({ kind: item, path }) => <label key={item}>
        <input type="radio" name={name} checked={kind === item} onChange={() => onChange(curveOfKind(item))} />
        <svg viewBox="-4 -4 108 108" preserveAspectRatio="none" aria-hidden="true"><path d={path} /></svg>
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
  // The place of the handle minus the place of the finger, kept while it is dragged, with the scale of its start.
  const [drag, setDrag] = useState<{ index: number; grip: CurvePlace; view: ReturnType<typeof curveView> } | null>(null)
  // What the video shows: with the frames of the stretch, each hit falls on a whole one.
  const fitted = useMemo(() => (stretch.frames ? fitCurve(curve, stretch.frames) : curve), [curve, stretch.frames])
  const handles = curveHandles(fitted)
  const view = drag?.view ?? curveView(fitted)
  const across = (u: number) => `${u * 100}%`
  const down = (share: number) => `${(view.high - share) / (view.high - view.low) * 100}%`

  function under(event: { clientX: number; clientY: number }): CurvePlace {
    const box = plot.current!.getBoundingClientRect()
    return { u: (event.clientX - box.left) / box.width, value: view.high - (event.clientY - box.top) / box.height * (view.high - view.low) }
  }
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
        {handles.map((handle, index) => {
          const { numbers, u, value } = handle
          const both = numbers.u !== undefined && numbers.value !== undefined
          const shown = both ? `${number(u)} no tempo, ${number(value)} no caminho` : numbers.u !== undefined ? number(u) : number(Math.abs(value - 1))
          return <div key={index} className="animation-curve-handle" role="slider" tabIndex={0} data-gesture="" data-dragging={drag?.index === index || undefined}
            data-shape={curve.kind} aria-label={handle.label} aria-orientation={numbers.u === undefined ? 'vertical' : 'horizontal'}
            aria-valuemin={0} aria-valuemax={numbers.u === undefined ? .5 : 1}
            aria-valuenow={numbers.u === undefined ? Math.abs(value - 1) : u} aria-valuetext={shown}
            style={{ left: across(u), top: down(value) }}
            onPointerDown={event => {
              if (event.button !== 0) return
              event.preventDefault()
              event.currentTarget.focus({ preventScroll: true })
              event.currentTarget.setPointerCapture(event.pointerId)
              const at = under(event)
              setDrag({ index, grip: { u: u - at.u, value: value - at.value }, view })
            }}
            onPointerMove={event => {
              if (drag?.index !== index) return
              const at = under(event)
              move(index, { u: at.u + drag.grip.u, value: Math.min(view.high, Math.max(view.low, at.value + drag.grip.value)) })
            }}
            onPointerUp={() => setDrag(null)} onPointerCancel={() => setDrag(null)}
            onKeyDown={event => {
              const step = HANDLE_STEP * (event.shiftKey ? 10 : 1)
              const [x, y] = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[event.key] ?? []
              if (x === undefined || y === undefined || event.ctrlKey || event.altKey || event.metaKey) return
              event.preventDefault()
              // A handle of one direction takes the four arrows, as any slider does.
              move(index, both ? { u: u + x * step, value: value + y * step }
                : { u: u + (x + y) * step, value: value + (x + y) * step })
            }}>
            <output aria-hidden="true">{both ? number(u) + ' · ' + number(value) : shown}</output>
          </div>
        })}
      </div>
    </div>
    <p className="animation-muted">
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
