import { useRef, useState } from 'react'
import { trackAt, trackTurns } from '@clipforge/animation'
import type { Track } from '@clipforge/animation'
import DragHandle from '../shared/DragHandle'
import { asObj } from './documentModel'
import { frameFor, graphView, holdsTime, holdsValue, onGrid, pointAtFrame, pointAtValue, valueStep } from './trackPoints'
import type { GraphView } from './trackPoints'

/** Pixels before a drag says which way it goes. */
const DECIDES = 5
const written = (value: number) => String(Number(value.toFixed(4))).replace('.', ',')

/** The whole movement of a value, read from the engine frame by frame, with its points to drag. */
export default function TrackGraph({ track, points, frames, chosen, now, last, limits, onChoose, onSeek, onChange, onRemove }: {
  track: Track
  /** As written, and the frame of each one. */
  points: readonly unknown[]; frames: readonly number[]
  chosen: number
  /** Frame of the preview, counted from the start of the layer; null outside of it. */
  now: number | null
  /** Last frame of the layer. */
  last: number
  limits: { min: number; max: number }
  onChoose: (index: number) => void
  onSeek: ((frame: number) => void) | undefined
  onChange: (points: unknown[]) => void
  onRemove: ((index: number) => void) | undefined
}) {
  const plot = useRef<HTMLDivElement>(null)
  // The scale stands still during a gesture, or the points would run from the finger.
  const [held, setHeld] = useState<GraphView | null>(null)
  const way = useRef<'time' | 'value' | null>(null)
  const view = held ?? graphView(track, frames, now, last, limits)
  const step = valueStep(view.high - view.low)
  const x = (frame: number) => (frame - view.first) / (view.last - view.first)
  const y = (value: number) => (view.high - value) / ((view.high - view.low) || 1)
  const frameAt = (place: number) => view.first + place * (view.last - view.first)

  const outline = (from: number, to: number) => {
    const at = Array.from({ length: 241 }, (_, index) => from + (to - from) * index / 240)
    // Every point, the frame before it (a value that stays and jumps) and every extreme.
    for (const frame of [...frames.flatMap(frame => [frame - 1e-4, frame]), ...trackTurns(track).map(turn => turn.frame)]) if (frame > from && frame < to) at.push(frame)
    return at.sort((a, b) => a - b).map((frame, index) => `${index ? 'L' : 'M'}${(x(frame) * 100).toFixed(2)} ${(y(trackAt(track, frame)) * 100).toFixed(2)}`).join('')
  }
  const values = frames.map(frame => trackAt({ ...track, wobble: undefined }, frame))

  /** The preview goes along, or the change would be out of sight at another frame. */
  function toFrame(index: number, frame: number) {
    const next = frameFor(frames, index, frame, last)
    if (next === frames[index]) return
    onChange(pointAtFrame(points, frames, index, next, last))
    onSeek?.(next)
  }
  function seek(event: React.PointerEvent) {
    const box = plot.current!.getBoundingClientRect()
    onSeek?.(Math.max(0, Math.min(last, Math.round(frameAt((event.clientX - box.left) / box.width)))))
  }

  return <div className="animation-curve-graph">
    <div className="animation-curve-plot animation-track-plot" ref={plot} data-seek={onSeek ? '' : undefined}
      onPointerDown={event => {
        if (event.button !== 0 || !onSeek) return
        event.currentTarget.setPointerCapture(event.pointerId)
        setHeld(view)
        seek(event)
      }}
      onPointerMove={event => { if (event.currentTarget.hasPointerCapture(event.pointerId)) seek(event) }}
      onPointerUp={() => setHeld(null)} onPointerCancel={() => setHeld(null)}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label={`Desenho do valor, com ${points.length} ${points.length === 1 ? 'ponto' : 'pontos'}`}>
        <path className="is-rest" d={outline(view.first, view.last)} />
        {frames.length > 1 && <path d={outline(frames[Math.min(chosen, frames.length - 2)], frames[Math.min(chosen, frames.length - 2) + 1])} />}
        {now !== null && <line className="is-now" x1={x(now) * 100} x2={x(now) * 100} y1={0} y2={100} />}
      </svg>
      <span className="animation-curve-end" style={{ top: 0, left: 0 }}>{written(view.high)}</span>
      <span className="animation-curve-end is-start" style={{ top: '100%', left: 0 }}>{written(view.low)}</span>
      <span className="animation-curve-end is-start" style={{ top: '100%', right: 0 }}>quadro {view.last}</span>
      {points.map((raw, index) => {
        const point = asObj(raw)
        const [time, value] = [!holdsTime(point), !holdsValue(point)]
        const text = `quadro ${frames[index]}, valor ${written(values[index])}`
        return <DragHandle key={index} box={plot} at={{ x: x(frames[index]), y: y(values[index]) }} shape="node" selected={index === chosen}
          label={`Ponto ${index + 1}${time ? '' : ', preso a uma palavra'}${value ? '' : ', preso a um nó do caminho'}`}
          now={frames[index]} min={0} max={last} text={text} bubble={`q ${frames[index]} · ${written(values[index])}`}
          onStart={() => { onChoose(index); setHeld(view); way.current = null; onSeek?.(frames[index]) }}
          onDrag={(at, moved) => {
            // One thing at a time: who drags up does not want the time to slip too.
            if (!way.current && Math.max(Math.abs(moved.x), Math.abs(moved.y)) >= DECIDES) way.current = Math.abs(moved.x) > Math.abs(moved.y) ? 'time' : 'value'
            if (way.current === 'time' && time) toFrame(index, frameAt(at.x))
            if (way.current === 'value' && value) onChange(pointAtValue(points, index, onGrid(Math.min(view.high, Math.max(view.low, view.high - at.y * (view.high - view.low))), step)))
          }}
          onEnd={() => setHeld(null)}
          onNudge={(right, up) => {
            onChoose(index)
            if (right && time) toFrame(index, frames[index] + right)
            if (up && value) onChange(pointAtValue(points, index, onGrid(Math.min(limits.max, Math.max(limits.min, values[index] + up * step)), step)))
          }}
          onRemove={onRemove && (() => onRemove(index))} />
      })}
    </div>
  </div>
}
