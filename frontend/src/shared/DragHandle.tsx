import { useRef, useState } from 'react'
import type { RefObject } from 'react'
import './DragHandle.css'

/** A place on the box where the handle walks: 0 is the left or the top of it and 1 the right or the bottom. */
export type BoxPlace = { x: number; y: number }

const ARROWS: Record<string, readonly [number, number]> = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }

/**
 * Something to drag with the mouse, a finger or the arrows of the keyboard. It only says where it was taken to: what that
 * means is of whoever draws it. `data-gesture` makes one drag, or one key held, a single step to undo
 * (animation/documentHistory.ts).
 */
export default function DragHandle({ box, at, label, now, min, max, text, bubble = text, shape, selected, onStart, onDrag, onEnd, onNudge, onRemove }: {
  box: RefObject<HTMLElement | null>
  at: BoxPlace
  label: string
  /** For a screen reader, which knows one number: the text says it whole. */
  now: number; min: number; max: number; text: string
  /** Shown over the finger. */
  bubble?: string
  /** Look and cursor, in DragHandle.css. */
  shape?: 'across' | 'down' | 'node' | 'square'
  selected?: boolean
  onStart?: () => void
  /** `moved`: in pixels of the screen, from where it was taken. */
  onDrag: (at: BoxPlace, moved: BoxPlace) => void
  onEnd?: () => void
  /** Steps to the right and up, ten times more with Shift. */
  onNudge: (right: number, up: number) => void
  onRemove?: () => void
}) {
  // The place of the handle minus the place of the finger, kept while it is dragged, or it would jump to the finger.
  const drag = useRef<{ grip: BoxPlace; from: BoxPlace } | null>(null)
  const [dragging, setDragging] = useState(false)
  const under = (event: { clientX: number; clientY: number }): BoxPlace => {
    const { left, top, width, height } = box.current!.getBoundingClientRect()
    return { x: (event.clientX - left) / width, y: (event.clientY - top) / height }
  }
  const end = () => {
    if (!drag.current) return
    drag.current = null
    setDragging(false)
    onEnd?.()
  }
  return <div className="drag-handle" role="slider" tabIndex={0} data-gesture="" data-shape={shape} data-dragging={dragging || undefined}
    data-selected={selected || undefined} aria-label={label} aria-valuemin={min} aria-valuemax={max} aria-valuenow={now} aria-valuetext={text}
    style={{ left: `${at.x * 100}%`, top: `${at.y * 100}%` }}
    onPointerDown={event => {
      if (event.button !== 0) return
      event.preventDefault()
      event.stopPropagation()
      event.currentTarget.focus({ preventScroll: true })
      event.currentTarget.setPointerCapture(event.pointerId)
      const place = under(event)
      drag.current = { grip: { x: at.x - place.x, y: at.y - place.y }, from: { x: event.clientX, y: event.clientY } }
      setDragging(true)
      onStart?.()
    }}
    onPointerMove={event => {
      if (!drag.current) return
      const { grip, from } = drag.current
      const place = under(event)
      onDrag({ x: place.x + grip.x, y: place.y + grip.y }, { x: event.clientX - from.x, y: event.clientY - from.y })
    }}
    onPointerUp={end} onPointerCancel={end}
    onKeyDown={event => {
      if (event.ctrlKey || event.altKey || event.metaKey) return
      if (onRemove && (event.key === 'Delete' || event.key === 'Backspace')) {
        event.preventDefault()
        onRemove()
        return
      }
      const [right, up] = ARROWS[event.key] ?? []
      if (right === undefined || up === undefined) return
      event.preventDefault()
      const steps = event.shiftKey ? 10 : 1
      onNudge(right * steps, up * steps)
    }}>
    <output aria-hidden="true">{bubble}</output>
  </div>
}
