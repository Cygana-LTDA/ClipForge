import { useEffect, useRef, useState } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'
import { projectOperations } from '../base/projectOperations'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { clockText, lengthText } from '../base/sequenceTime'
import type { SpokenWord } from '../base/spokenWords'
import { useDesk } from '../desk/sequenceDesk'
import { edgeLimits, isStill, lastStart, move, refused, trim } from './gestures'
import type { Answer, Edge, Subject } from './gestures'
import { hold, marksBeyond, marksOf } from './magnet'
import { sourceOfFrame } from './timelineMap'
import type { Gestures } from './useGestures'

type Track = SequenceDocument['tracks'][number]
/** Pixels before a press is a drag and not a click, and the ones from which an edge jumps to a mark. */
const slack = 4, reach = 7
/** The strip of each edge, as in timeline.css. */
const grab = 10
/** Near the side of the timeline it scrolls, this many pixels at each drawing. */
const border = 28, pace = 9

/** What the timeline shows while the mouse holds something. */
export type Drag = {
  subject: Subject; edge: Edge | null
  /** Where the thing is now, in frames of the version, and the version around it. */
  start: number; end: number; document: SequenceDocument
  label: string; mark: number | null; bad: boolean
}

/**
 * Carrying an item, or one of its edges, with the mouse. Nothing is saved before the button is let go, and Esc gives it up. The listeners are
 * on the window: what is carried changes places in the page while the order changes, and an element that moves loses the pointer.
 */
export function useDrag({ document, words, magnet, gestures, onTake }: {
  document: SequenceDocument; words: () => SpokenWord[]; magnet: boolean; gestures: Gestures | null; onTake: (track: Track, item: TrackItem) => void
}) {
  const { source } = useDesk()
  const [drag, setDrag] = useState<Drag | null>(null)
  /** The click that comes with the end of a drag chooses nothing. */
  const dragged = useRef(false)
  const stop = useRef<(() => void) | null>(null)
  useEffect(() => () => stop.current?.(), [])

  function take(event: ReactPointerEvent<HTMLElement>, track: Track, item: TrackItem) {
    dragged.current = false
    if (!gestures || event.button !== 0 || stop.current) return
    const lane = event.currentTarget.closest<HTMLElement>('.timeline-items')!
    const scroller = event.currentTarget.closest<HTMLElement>('.timeline-scroll')!
    const edge = edgeUnder(event.currentTarget, event.clientX)
    const subject = gestures.subject(track, item)
    const total = document.durationFrames
    const frameAt = (x: number) => { const { left, width } = lane.getBoundingClientRect(); return (x - left) / width * total }
    const first = event.clientX
    const grip = frameAt(first)
    const before = { place: source.place(), seconds: source.read(), frame: source.frame() }
    let marks: number[] = [], x = first, wide = event.shiftKey, going = false, answer: Answer | null = null, drawing = 0, shown = -1, carried = document

    const watch = (frame: number, of = document) => {
      const own = of.segments.filter(segment => subject.kind === 'segment' && segment.id === subject.id)
      const place = sourceOfFrame(own.length ? own : of.segments, frame)
      // The edited video shows the version as it would be. An edge that comes in still has its picture in the version as it is.
      const at = own.length ? place?.frame ?? frame : frame
      if (before.frame !== null) { if (at !== shown || of !== carried) { shown = at; carried = of; source.show(at, of) } return }
      if (!place || place.seconds === shown) return
      shown = place.seconds
      source.goTo(place)
    }
    const look = () => {
      const by = frameAt(x) - grip
      const { width } = lane.getBoundingClientRect()
      const near = (edges: number[], places = marks) => magnet ? hold(edges, places, reach / width * total) : null
      if (edge) {
        const [least, most] = edgeLimits(document, subject, edge, wide)
        const asked = Math.round((edge === 'start' ? subject.start : subject.end) + by)
        const out = subject.kind === 'segment' && (edge === 'start' ? asked < subject.start : asked > subject.end)
        const held = near([asked], out ? marksBeyond(document, subject.id, edge, gestures.line(), words(), wide) : marks)
        const wanted = held?.mark ?? asked
        const frame = Math.min(most, Math.max(least, wanted))
        answer = trim(document, subject, edge, wanted, wide)
        if (!refused(answer) && answer.steps[0].op === 'extend') {
          // What comes back pushes the rest away, so the version is shown as it will be: the start of a piece stays, and its end moves away.
          const longer = projectOperations(document, answer.steps)
          const { startFrame, endFrame } = longer.segments.find(segment => 'id' in subject && segment.id === subject.id)!
          setDrag({ subject, edge, document: longer, start: startFrame, end: endFrame, bad: false, mark: held?.mark === frame ? edge === 'start' ? startFrame : endFrame : null,
            label: `mais ${lengthText(edge === 'start' ? subject.start - frame : frame - subject.end)} · fica com ${lengthText(endFrame - startFrame)}` })
          watch(edge === 'start' ? startFrame : endFrame - 1, longer)
          return
        }
        const [start, end] = edge === 'start' ? [frame, subject.end] : [subject.start, frame]
        const past = subject.kind === 'segment' ? asked < subject.start - 1 || asked > subject.end + 1
          : (subject.kind === 'caption' || subject.kind === 'music' || subject.kind === 'graphics') && Math.abs(asked - (edge === 'start' ? subject.start : subject.end)) > 1
        const bad = refused(answer) && (past || start !== subject.start || end !== subject.end)
        setDrag({ subject, edge, document, bad, mark: held?.mark === frame ? frame : null, start, end,
          label: bad && refused(answer) ? answer.why : `${clockText(frame)} · fica com ${lengthText(end - start)}${!refused(answer) && answer.warns ? ` · ${answer.warns}` : ''}` })
        watch(edge === 'start' ? frame : frame - 1)
        return
      }
      const length = subject.end - subject.start
      const asked = Math.round(subject.start + by)
      const held = near([asked, asked + length])
      const start = Math.min(lastStart(document, subject), Math.max(0, asked + (held?.by ?? 0)))
      const moved = move(document, subject, start)
      answer = moved
      const still = start === subject.start || isStill(moved)
      const bad = refused(moved) && !still
      const beside = !refused(moved) && moved.beside
      // What changes the order goes with the hand, over the others already settled. The rest is shown where it will be.
      const at = refused(moved) || beside ? start : moved.start
      const end = refused(moved) ? Math.min(total, at + length) : moved.end ?? at + length
      setDrag({ subject, edge, bad, start: at, end, mark: held && !beside && at === asked + held.by ? held.mark : null,
        document: beside ? projectOperations(document, moved.steps) : document,
        label: bad && refused(moved) ? moved.why : [clockText(refused(moved) ? at : moved.start), beside, end - at < length && `fica com ${lengthText(end - at)}`, !refused(moved) && moved.warns].filter(Boolean).join(' · ') })
      watch(subject.kind === 'segment' ? subject.start : at)
    }
    const scroll = () => {
      drawing = requestAnimationFrame(scroll)
      const { left, right } = scroller.getBoundingClientRect()
      const names = lane.offsetLeft - scroller.offsetLeft
      const way = x > right - border ? pace : x < left + names + border ? -pace : 0
      const was = scroller.scrollLeft
      if (way) scroller.scrollLeft += way
      if (scroller.scrollLeft !== was) look()
    }
    const over = (keeps: boolean) => {
      window.removeEventListener('pointermove', moves)
      window.removeEventListener('pointerup', lets)
      window.removeEventListener('pointercancel', gives)
      window.removeEventListener('keydown', keys, true)
      window.removeEventListener('blur', gives)
      cancelAnimationFrame(drawing)
      stop.current = null
      if (!going) return
      setDrag(null)
      gestures.setCarrying(false)
      if (keeps && answer && !refused(answer) && gestures.finish(answer)) return
      // The video goes back to where the person had it.
      if (keeps && answer && refused(answer) && !isStill(answer)) gestures.say(answer.why, true)
      if (before.frame !== null) { source.show(before.frame); return }
      if (before.place) source.goTo(before.place, true)
      source.seek(before.seconds)
    }
    const moves = (event: PointerEvent) => {
      x = event.clientX
      wide = event.shiftKey
      if (!going && Math.abs(x - first) < slack) return
      if (!going) {
        going = dragged.current = true
        gestures.setCarrying(true)
        // A caption is known by its piece, and that one stays where it is.
        marks = marksOf(document, gestures.line(), words(), edge || !('id' in subject) || subject.kind === 'caption' ? [] : [subject.id])
        onTake(track, item)
        drawing = requestAnimationFrame(scroll)
      }
      look()
    }
    const lets = () => over(true)
    const gives = () => over(false)
    const keys = (event: KeyboardEvent) => {
      // Any other key would change what is being carried.
      if (event.key !== 'Shift') { event.preventDefault(); event.stopPropagation() }
      if (event.key === 'Shift') return
      if (event.key === 'Escape') over(false)
    }
    window.addEventListener('pointermove', moves)
    window.addEventListener('pointerup', lets)
    window.addEventListener('pointercancel', gives)
    window.addEventListener('keydown', keys, true)
    window.addEventListener('blur', gives)
    stop.current = gives
  }

  return { drag, take, wasDrag: () => { const was = dragged.current; dragged.current = false; return was } }
}

/** The edge of an item under the mouse, when it has edges to take. By the place and not by what was hit: the line between two pieces is of the first. */
function edgeUnder(item: HTMLElement, x: number): Edge | null {
  if (!item.querySelector('[data-edge]')) return null
  const { left, right, width } = item.getBoundingClientRect()
  const strip = Math.min(grab, width / 3)
  return x < left + strip ? 'start' : x >= right - strip ? 'end' : null
}
