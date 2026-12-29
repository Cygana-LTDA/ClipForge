import { useEffect, useRef, useState } from 'react'
import { isRefusal, RequestError } from '../shared/projectMedia'
import { plainReason } from '../shared/plainReason'
import { propose, reasonOf } from './sequenceColorApi'
import { autoBody, basisOf, foundOn, matchBody, skinBody } from './sequenceColorAuto'
import type { ColorProposal, Found, Marks, Pair, Region, Shot, Subject, Task } from './sequenceColorAuto'
import type { Grade } from './sequenceColor'
import type { MaskPart } from './sequenceColorMask'
import type { Away } from './sequenceColorAway'
import type { MarkSource } from './ColorMarker'

/** The two areas that need no window of the person: the whole person, cut out, and a face that the program finds and follows. */
export const PERSON = 'person', FACE = 'face'

/** Where the shot of reference is: none, in this sequence or in another project. */
export type Place = 'none' | 'here' | 'away'
/** Whether this sequence has a shot to compare with. The one that is open is not enough: it cannot be made equal to itself. */
export const hasOther = (segments: readonly { id: string; refusal: string | null }[], segmentId: string) => segments.some(({ id, refusal }) => !refusal && id !== segmentId)

/** A place to be marked on the picture of a segment. */
export type MarkPane = { segmentId: string; title: string; region?: Region
  /** Where the picture comes from, when the segment is not of this sequence. */
  source?: MarkSource }
/** What the marker asks for: one picture, or the two of a pair. */
export type Marking = {
  title: string; about: string; panes: MarkPane[]
  /** Only of a pair: what the two marks have to do with each other, and the names that are taken. */
  pair?: { subject: Subject; name: string; taken: string[] }
  onDone: (regions: Region[], pair: { subject: Subject; name: string }) => void
}

/**
 * The automatic colour of the panel (docs/index.html#cor-tela): what was asked, what was marked, the reading that is running and the proposals. Nothing
 * here changes the colour: who accepts is the person, and then the panel writes ordinary layers.
 */
export function useColorAuto({ path, revisionId, segmentId, order, gradeOf, windowFor }: {
  path: string; revisionId: string; segmentId: string | null
  /** The segments that can be measured, as they come in the sequence. */
  order: string[]; gradeOf: (id: string) => Grade
  /** The window that a choice of `area` stands for, or null when it could not be made. */
  windowFor: (area: string) => Promise<MaskPart | null>
}) {
  const [task, setTask] = useState<Task | null>(null)
  const [targets, setTargets] = useState<string[]>([])
  const [marks, setMarks] = useState<Record<string, Marks>>({})
  const [referenceId, setReferenceId] = useState('')
  /** Where the change of the skin stays: PERSON, FACE or the name of a window that is already in a layer. */
  const [area, setArea] = useState<string>(PERSON)
  // Set only when the reference is of another project; `reference` is then the id that it has there.
  const [away, setAwayShot] = useState<Away | null>(null)
  // A gesture that was on its way may have taken a segment out of the sequence. What was about it goes with it, and the rest stays.
  const reference = away || order.includes(referenceId) ? referenceId : ''
  // The marks of a segment go by its id, and one of another project may have the same id: there the project and the version come before it.
  const referenceMarks = away ? `${away.projectId}/${away.revisionId}/${away.segmentId}` : reference
  const [pairs, setPairs] = useState<Record<string, Pair[]>>({})
  const [asked, setMarking] = useState<Marking | null>(null)
  const marking = asked?.panes.every(pane => pane.source || order.includes(pane.segmentId)) ? asked : null
  const [run, setRun] = useState<{ done: number; total: number; id: string; since: number } | null>(null)
  const [all, setFound] = useState<Found[]>([])
  const found = all.filter(({ answer }) => order.includes(answer.segmentId))
  const [looking, setLooking] = useState('')
  const [refused, setRefused] = useState<string[]>([])
  const [error, setError] = useState('')
  const running = useRef<AbortController | null>(null)
  useEffect(() => () => running.current?.abort(), [])

  const shotOf = (id: string): Shot => ({ segmentId: id, grade: gradeOf(id) })
  const others = order.filter(id => id !== segmentId)
  // The segment of reference cannot be made equal to itself.
  const chosen = task === 'skin' ? [segmentId!] : order.filter(id => targets.includes(id) && (task !== 'match' || away || id !== reference))

  function cancel() {
    running.current?.abort()
    running.current = null
    setRun(null)
  }
  function clear() { cancel(); setFound([]); setRefused([]); setError('') }
  function open(next: Task) {
    clear()
    setTask(next)
    setTargets([segmentId!])
    // Nobody knows which one is right but the person, who may choose another. With two, there is only one.
    const first = next === 'match' && others.length === 1 ? others[0] : ''
    if (first !== reference || away) { setReferenceId(first); setAwayShot(null); setPairs({}) }
  }
  function close() { clear(); setMarking(null); setTask(null) }
  function setReference(id: string) {
    setReferenceId(id)
    setAwayShot(null)
    setPairs({})
    setError('')
  }
  function setAway(shot: Away | null) {
    setReference(shot?.segmentId ?? '')
    setAwayShot(shot)
  }

  async function measure(grades: (id: string) => Shot = shotOf) {
    if (!task) return
    clear()
    const controller = new AbortController()
    running.current = controller
    const face = task === 'skin' && area !== PERSON ? await windowFor(area) : undefined
    if (controller.signal.aborted) return
    if (face === null) { running.current = null; return }
    const since = Date.now()
    const made: Found[] = []
    // Of a shot of another project the screen has no colour to send, and none that can change under the proposal.
    const like = reference ? marks[referenceMarks]?.skin : undefined
    const from = away ? undefined : task === 'match' || (task === 'skin' && like) ? grades(reference) : undefined
    try {
      for (const [done, id] of chosen.entries()) {
        setRun({ done, total: chosen.length, id, since })
        const shot = grades(id)
        const body = task === 'auto' ? autoBody(shot, marks[id]) : task === 'match' ? matchBody(away ?? from!, shot, pairs[id] ?? [])
          : skinBody(shot, marks[id] ?? {}, like && { ...(away ?? from!), skin: like }, face)
        let answer: ColorProposal
        try { answer = await propose(path, revisionId, task, body, controller.signal) } catch (reason) {
          // A request that the server refuses is about this segment. Without a server there is nothing more to ask.
          if (controller.signal.aborted || !isRefusal(reason)) throw reason
          answer = { segmentId: id, status: 'failed', problem: reasonOf(reason, shot.grade), layers: [], grade: null, confidence: 0, notes: [], regions: [] }
        }
        if (controller.signal.aborted) return
        if (answer.problem) answer = { ...answer, problem: reasonOf(new RequestError(422, plainReason(answer.problem), answer.refusal), shot.grade) }
        made.push(foundOn(answer, shot.grade, from?.grade))
      }
      setFound(made)
      setLooking((made.find(({ grade }) => grade) ?? made[0]).answer.segmentId)
    } catch (reason) { if (!controller.signal.aborted) setError(reasonOf(reason)) }
    if (running.current === controller) { running.current = null; setRun(null) }
  }

  const stale = ({ answer, basis, reference: from }: Found) => basisOf(gradeOf(answer.segmentId)) !== basis || (from !== '' && basisOf(gradeOf(reference)) !== from)
  const ready = found.filter(item => item.grade && !stale(item) && !refused.includes(item.answer.segmentId))
  return {
    path, task, open, close, targets: chosen, setTargets, marks, setMarks, area, setArea, reference, referenceMarks, setReference, away, setAway, pairs, setPairs, marking, setMarking,
    run, cancel, measure, found, back: clear, looking: found.find(({ answer }) => answer.segmentId === looking), look: setLooking, stale,
    /** What «Aceitar» will accept. */
    ready, refused, setRefused, error,
    /** A number that the person changed before accepting. */
    change: (id: string, grade: Grade) => setFound(now => now.map(item => (item.answer.segmentId === id ? { ...item, grade } : item))),
  }
}
export type ColorAutoState = ReturnType<typeof useColorAuto>
