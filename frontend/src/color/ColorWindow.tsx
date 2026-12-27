import { useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import DragHandle from '../shared/DragHandle'
import type { BoxPlace } from '../shared/DragHandle'
import { clamp } from './sequenceColor'
import { drawn, heldAt, into, maskNames, movePoint, outlineOf, outOf, setNumbers, sized, turned } from './sequenceColorMask'
import type { MaskKind, MaskPart, MaskPoint, Size } from './sequenceColorMask'

/** How far the handle of the turn is from the window, in parts of the shorter side of the picture. */
const ARM = .09
const path = (points: MaskPoint[]) => `M${points.map(({ x, y }) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L')}Z`
const percent = (value: number) => `${Math.round(100 * value)}%`

/**
 * A window of a mask over the picture (docs/index.html#cor-tela): its outline, and what the hand and the keyboard take to move, size and turn it. Only the
 * outline is drawn here; the mask itself is the picture of the server.
 */
export default function ColorWindow({ size, part, kind, clock, drawing, onDrawn, change }: {
  /** Of the picture, in pixels. */
  size: Size
  part: MaskPart; kind: MaskKind; clock: number
  /** The next drag makes the window, wherever it is. */
  drawing: boolean; onDrawn: () => void
  change: (part: MaskPart) => void
}) {
  /** As large as the picture. */
  const box = useRef<HTMLDivElement>(null)
  const drag = useRef<{ from: MaskPoint; grip: MaskPoint | null } | null>(null)
  const [below, setBelow] = useState<boolean | null>(null)
  const held = heldAt(part, kind, clock, size)
  const { width, height } = size
  const short = Math.min(width, height)
  const name = maskNames[part.type]?.name ?? part.type
  const gradient = part.type === 'gradient'
  const put = (numbers: Record<string, number>) => change(setNumbers(part, numbers, kind, clock))
  const place = ({ x, y }: MaskPoint): BoxPlace => ({ x: x / width, y: y / height })
  const pixels = ({ x, y }: BoxPlace): MaskPoint => ({ x: x * width, y: y * height })
  const under = (event: PointerEvent): MaskPoint => {
    const area = box.current!.getBoundingClientRect()
    return pixels({ x: (event.clientX - area.left) / area.width, y: (event.clientY - area.top) / area.height })
  }
  const move = ({ x, y }: MaskPoint) => put({ x: x / width, y: y / height })

  // The turn is held by an arm above the window or, where that is out of the picture, below it. A drag keeps the side it began with.
  const arm = (gradient ? short * .16 : held.halfY) + short * ARM
  const above = outOf(held, 0, -arm)
  const under_ = outOf(held, 0, arm)
  const outside = ({ x, y }: MaskPoint) => Math.max(-x, x - width, -y, y - height)
  const flipped = below ?? (!gradient && outside(above) > 0 && outside(under_) < outside(above))
  const turnAt = flipped ? under_ : above
  const corner = outOf(held, held.halfX, held.halfY)
  const soft = gradient && outOf(held, 0, held.edge)
  const across = (down: number) => { const [from, to] = [outOf(held, -2 * width, down), outOf(held, 2 * width, down)]; return `M${from.x} ${from.y}L${to.x} ${to.y}` }
  const says = `centro a ${percent(held.x / width)} da esquerda e ${percent(held.y / height)} do alto${gradient ? '' : `, ${percent(2 * held.halfX / width)} de largura por ${percent(2 * held.halfY / height)} de altura`}`
  const degrees = Math.round(held.turn * 180 / Math.PI)

  return <div className="color-window" ref={box} data-drawing={drawing || undefined}
    onPointerDown={event => {
      if (event.button !== 0) return
      // Only the shape itself takes the mouse, or anything while it is being drawn (SequenceColor.css): the rest is of what is under it.
      const from = under(event)
      event.preventDefault()
      // One drag is one step to undo, and the handle of the centre is what says it (documentHistory.ts).
      box.current!.querySelector<HTMLElement>('.drag-handle')?.focus({ preventScroll: true })
      event.currentTarget.setPointerCapture(event.pointerId)
      drag.current = { from, grip: drawing ? null : { x: held.x - from.x, y: held.y - from.y } }
    }}
    onPointerMove={event => {
      if (!drag.current) return
      const [{ from, grip }, at] = [drag.current, under(event)]
      if (grip) move({ x: at.x + grip.x, y: at.y + grip.y })
      // A click that trembled is not a window.
      else if (Math.hypot(at.x - from.x, at.y - from.y) > short * .02) put(drawn(part.type, from, at, size))
    }}
    onPointerUp={event => {
      const start = drag.current
      drag.current = null
      if (start && !start.grip && Math.hypot(under(event).x - start.from.x, under(event).y - start.from.y) > short * .02) onDrawn()
    }} onPointerCancel={() => { drag.current = null }}>
    <svg viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <path className="is-area" d={gradient ? across(0) : path(outlineOf(part, held))} />
      {gradient ? <><path className="is-soft" d={across(-held.edge)} /><path className="is-soft" d={across(held.edge)} /><path className="is-under" d={across(0)} /><path d={across(0)} /></> : <>
        {part.type !== 'polygon' && held.edge > 1 && <><path className="is-soft" d={path(outlineOf(part, held, held.edge))} /><path className="is-soft" d={path(outlineOf(part, held, -held.edge))} /></>}
        <path className="is-under" d={path(outlineOf(part, held))} /><path d={path(outlineOf(part, held))} /></>}
      <path className="is-soft" d={`M${held.x} ${held.y}L${turnAt.x} ${turnAt.y}`} />
    </svg>
    <DragHandle box={box} shape="square" at={place(held)} label={`Mover: ${name}`} now={Math.round(100 * held.x / width)} min={-50} max={150} text={says} bubble="Mover"
      onDrag={at => move(pixels(at))} onNudge={(right, up) => put({ x: held.x / width + right / 200, y: held.y / height - up / 200 })} />
    <DragHandle box={box} shape="node" at={place(turnAt)} label={`Girar: ${name}`} now={degrees} min={-180} max={180} text={`${degrees} graus`} bubble={`${degrees}°`}
      onStart={() => setBelow(flipped)} onEnd={() => setBelow(null)}
      onDrag={at => { const angle = turned(held, pixels(at)) + (flipped ? 180 : 0); put({ rotation: angle > 180 ? angle - 360 : angle }) }}
      onNudge={right => put({ rotation: degrees + right })} />
    {!gradient && part.type !== 'polygon' && <DragHandle box={box} shape="node" selected at={place(corner)} label={`Tamanho: ${name}`} now={Math.round(200 * held.halfX / width)} min={0} max={300} text={says}
      bubble={`${percent(2 * held.halfX / width)} × ${percent(2 * held.halfY / height)}`} onDrag={at => put(sized(held, pixels(at), size))}
      onNudge={(right, up) => put({ width: 2 * held.halfX / width + right / 100, height: 2 * held.halfY / height - up / 100 })} />}
    {soft && <DragHandle box={box} shape="node" selected at={place(soft)} label={`Comprimento da passagem: ${name}`} now={Math.round(200 * held.edge / short)} min={0} max={200} text={percent(2 * held.edge / short)}
      onDrag={at => put({ feather: 2 * Math.abs(into(held, pixels(at)).down) / short })} onNudge={(right, up) => put({ feather: 2 * held.edge / short + (right - up) / 100 })} />}
    {part.points?.map((point, index) => {
      const at = outOf(held, (2 * point.x - 1) * held.halfX, (2 * point.y - 1) * held.halfY)
      const take = (next: MaskPoint) => change(movePoint(part, index, held, next))
      return <DragHandle key={index} box={box} shape="node" selected at={place(at)} label={`Ponto ${index + 1} de ${part.points!.length}: ${name}`} now={Math.round(100 * clamp(at.x / width, 0, 1))} min={0} max={100}
        text={`${percent(at.x / width)} da esquerda e ${percent(at.y / height)} do alto`} bubble={String(index + 1)} onDrag={next => take(pixels(next))}
        onNudge={(right, up) => take({ x: at.x + right * width / 200, y: at.y - up * height / 200 })}
        onRemove={part.points!.length > (kind.points?.min ?? 3) ? () => change({ ...part, points: part.points!.filter((_, position) => position !== index) }) : undefined} />
    })}
  </div>
}
