import { useEffect, useRef, useState } from 'react'
import { keepWork, readLocation } from '../../shared/navigation'
import { isRefusal, request } from '../../shared/projectMedia'
import { editorClientHeader } from '../../shared/editorActivity'
import type { RecordActivity } from '../../shared/editorActivity'
import type { AssemblyResult, CaptionLayout, Operation, SequenceRevision } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import { fits, most, sameChanges, stepsOf } from './waitingChanges'
import type { Change } from './waitingChanges'

type Trying = 'preview' | 'apply' | 'undo'
/** `again`: what failed without the server saying no to the change itself, so it can be tried once more. */
type Failure = { message: string; refusal: boolean; again: Trying | null }
/** The browser has words of its own, in English, for a server that did not answer. */
const told = (problem: Error) => problem instanceof TypeError ? 'O ClipForge não respondeu.' : problem.message
export const focusChanges = () => document.getElementById('sequence-batch')?.focus({ preventScroll: true })

/**
 * The changes that wait to be saved. Each one is tried on the server as soon as it is made, so the timeline and the forms already show the
 * version as it will be; nothing is written before «Aplicar».
 */
export function useChanges({ path, basis, canUndo, stays, onSaved, onActivity }: {
  path: string; basis: SequenceRevision; canUndo: boolean; onActivity: RecordActivity
  /** Whether this version is still on the screen at an address, with what waits here. */
  stays: (to: URL) => boolean
  /** `from`: where the person asked for it. Null when they are on their way out, and nothing has to be shown. */
  onSaved: (revisionId: string, from: string | null) => Promise<void>
}) {
  const { setVersion } = useDesk()
  const [changes, setChanges] = useState<Change[]>([])
  const [preview, setPreview] = useState<{ result: AssemblyResult; body: string } | null>(null)
  const [name, setName] = useState(basis.revision.name)
  const [busy, setBusy] = useState<Exclude<Trying, 'undo'> | ''>('')
  const [failure, setFailure] = useState<Failure | null>(null)
  /** The last list that the server took: what is on the screen, and what says whose fault a refusal is. */
  const [taken, setTaken] = useState<Change[]>([])
  /** The change that the server did not take. The next one takes its place, so correcting a form does not leave the mistake behind. */
  const [refused, setRefused] = useState('')
  const [question, setQuestion] = useState<{ go: () => void; overtaken: boolean } | null>(null)
  const [hintedFrames, setHintedFrames] = useState(() => new Map<CaptionLayout, number>())
  const latest = useRef<{ content: string; requestId: string } | null>(null)
  const kept = changes.filter(change => change.id !== refused)
  const operations = stepsOf(changes)
  const waits = changes.length > 0

  const release = useRef(() => {})
  const stay = useRef(stays)
  useEffect(() => { stay.current = stays })
  useEffect(() => {
    if (!waits) return
    release.current = keepWork({ keeps: to => stay.current(to), ask: (go, overtaken) => setQuestion({ go, overtaken }) })
    return () => release.current()
  }, [waits])

  async function send(action: 'preview' | 'apply', steps: Operation[], leaving = false): Promise<Error | null> {
    const from = readLocation()
    setBusy(action)
    setFailure(null)
    const body = {
      contract: 'clipforge.sequence-operations', version: 1, expectedCurrentRevisionId: basis.revision.id,
      // An empty name only stops the saving: what the change does is seen all the same.
      name: name.trim() || basis.revision.name, operations: steps,
    }
    const content = JSON.stringify(body)
    if (latest.current?.content !== content) latest.current = { content, requestId: crypto.randomUUID() }
    const payload = JSON.stringify({ ...body, requestId: latest.current.requestId })
    try {
      const result = await request<AssemblyResult>(`${path}/operations/${action}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: payload,
      })
      if (action === 'preview') setPreview({ result, body: payload })
      else if (result.revision) {
        for (const operation of steps) onActivity('command', operation.op, basis.revision.id)
        // They are saved: from here on, showing the new version loses nothing.
        release.current()
        await onSaved(result.revision.id, leaving ? null : from)
        forget()
      }
      return null
    } catch (reason) {
      if (isRefusal(reason)) onActivity('refusal', `${action}-batch`, basis.revision.id)
      return reason as Error
    } finally { setBusy('') }
  }

  function forget() {
    setChanges([])
    setTaken([])
    setPreview(null)
    setRefused('')
    setFailure(null)
  }

  /** Shows what a new list does. Only a refusal that came with `added` over a list that the server had taken is the fault of `added`. */
  async function change(next: Change[], added?: Change) {
    if (!next.length) { forget(); return }
    setChanges(next)
    setRefused('')
    const sure = added !== undefined && sameChanges(next.filter(one => one !== added), taken)
    const problem = await send('preview', stepsOf(next))
    if (!problem) { setTaken(next); return }
    const refusal = isRefusal(problem)
    if (refusal && sure) setRefused(added.id)
    setFailure({ message: told(problem), refusal, again: refusal && sure ? null : 'preview' })
  }

  const room = busy ? 0 : most - stepsOf(kept).length
  /** Answers whether there was room for them. Several operations that are one thing for the person come with its name, and are undone together. */
  function add(steps: Operation[], name?: string) {
    if (busy || !fits(kept, steps)) return false
    const added = { id: crypto.randomUUID(), name, steps }
    void change([...kept, added], added)
    // The strip of the changes says what happened, and the button that was pressed may be gone with its form.
    focusChanges()
    return true
  }

  async function write(steps: Operation[], again: Trying, leaving = false) {
    const problem = await send('apply', steps, leaving)
    if (problem) setFailure({ message: told(problem), refusal: isRefusal(problem), again: isRefusal(problem) ? null : again })
    return !problem
  }
  const apply = () => write(operations, 'apply')

  const undo = useRef(() => {})
  useEffect(() => {
    undo.current = () => { if (waits) void change(changes.slice(0, -1)); else void write([{ op: 'undo' }], 'undo') }
  })
  const undoable = !busy && (waits || canUndo)
  useEffect(() => { setVersion({ kind: 'current', undo: undoable ? () => undo.current() : null }) }, [setVersion, undoable])

  /** The answer to what the person is asked before the changes go off the screen. */
  function answer(leaves: boolean) {
    setQuestion(null)
    if (leaves) question?.go()
  }

  return {
    list: changes, operations, preview, name, setName, busy, failure, refused, room, hintedFrames, add, apply,
    /** Whether the server has already taken the list as it is, so that saving it does what the screen shows. */
    ready: !busy && waits && Boolean(preview) && sameChanges(changes, taken) && Boolean(name.trim()),
    remove(id: string) {
      void change(changes.filter(one => one.id !== id))
      focusChanges()
    },
    again() {
      if (failure?.again === 'preview') void change(changes)
      else if (failure?.again === 'undo') undo.current()
      else void apply()
    },
    question: question && {
      overtaken: question.overtaken,
      stay: () => answer(false),
      discard() { forget(); answer(true) },
      /** A problem in the saving stays on the strip, with the person on the page. */
      apply: () => void write(operations, 'apply', true).then(answer),
    },
    /** Another panel writes its own operations at once, while nothing waits here. The answer is why it was not done. */
    save: (steps: Operation[]) => name.trim() ? send('apply', steps) : Promise.resolve(new Error('Dê um nome a esta versão antes de gravar.')),
    hint: (operation: CaptionLayout, frame: number) => setHintedFrames(previous => new Map(previous).set(operation, frame)),
  }
}
export type Changes = ReturnType<typeof useChanges>
