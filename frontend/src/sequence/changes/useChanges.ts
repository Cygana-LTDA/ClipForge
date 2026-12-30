import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { editorClientHeader } from '../../shared/editorActivity'
import type { RecordActivity } from '../../shared/editorActivity'
import { keepWork } from '../../shared/navigation'
import { RequestError, isRefusal, request } from '../../shared/projectMedia'
import type { AssemblyResult, CaptionLayout, Operation, RevisionInfo, SequenceDocument, SequenceRevision } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import { nameOfChanges } from './operationNames'
import { SequenceWriter } from './sequenceWriter'
import type { Asked, Listener, Server } from './sequenceWriter'
import type { Trial } from './waitingChanges'

/** The browser has words of its own, in English, for a server that did not answer. */
const told = (problem: Error) => problem instanceof TypeError ? 'O ClipForge não respondeu.' : problem.message
export const focusChanges = () => document.getElementById('sequence-batch')?.focus({ preventScroll: true })
/** The request as the API reads it. The pictures of the changes are asked for with the same one. */
export const bodyOf = (asked: Asked) => JSON.stringify({ contract: 'clipforge.sequence-operations', version: 1, ...asked })

const serverAt = (path: string): Server => ({
  async ask(action, asked) {
    try {
      return { result: await request<AssemblyResult>(`${path}/operations/${action}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: bodyOf(asked),
      }) }
    } catch (reason) { return { problem: { message: told(reason as Error), refusal: isRefusal(reason), overtaken: reason instanceof RequestError && reason.status === 409, cause: reason } } }
  },
  read: id => request<SequenceRevision>(`${path}/revisions/${id}`).then(({ document }) => document, () => null),
})

/** Lets go of what is in the hand, which is saved then. False: it still waits for the server. Asked again, it says how it is now. */
export type Settle = () => boolean | void
/** Why something was not done while the hand still waits. */
export const handWaiting = 'O que você acabou de mudar ainda está sendo gravado. Tente de novo em um instante.'

/**
 * The current version, what is on its way to it and what waits for «Aplicar» (SequenceWriter). A gesture of the timeline is saved at once; the
 * change of a form is tried on the server, shown on the timeline, and only written by «Aplicar».
 */
export function useChanges({ path, basis, history, stays, onWritten, onActivity }: {
  path: string; basis: SequenceRevision; history: RevisionInfo[]; onActivity: RecordActivity
  /** Whether a version is still on the screen at an address, with what waits here. */
  stays: (to: URL, revisionId: string) => boolean
  onWritten: Listener['onWritten']
}) {
  const { setVersion } = useDesk()
  const [writer] = useState(() => new SequenceWriter(basis, history, serverAt(path), { onActivity, onWritten, nameOf: nameOfChanges }))
  const writing = useSyncExternalStore(writer.subscribe, writer.read)
  const release = useRef(() => {})
  /** Lets go of what the hand is still changing in a form. */
  const hand = useRef<Settle | null>(null)
  /** Takes away what the hand let go and could not save yet. False when there is no such thing. */
  const takeBack = useRef<(() => boolean) | null>(null)
  /** Why a button of the top or of the strip did nothing. A gesture says it on the timeline. */
  const [unable, setUnable] = useState('')
  useEffect(() => {
    if (!unable) return
    const timer = window.setTimeout(() => setUnable(''), 6000)
    return () => window.clearTimeout(timer)
  }, [unable])
  /** What the hand still has goes before anything else that is done. False while it waits for the server: nothing may pass in front of it. */
  const handFirst = () => hand.current?.() !== false
  const [held, setHeld] = useState(false)
  /** Gives up what the timeline is still preparing for a gesture, which has nothing to save yet and would be lost all the same. */
  const preparing = useRef<(() => void) | null>(null)
  const [prepares, setPrepares] = useState(false)
  useEffect(() => {
    writer.listen({ onActivity, nameOf: nameOfChanges, onWritten: (revision, how) => {
      // With everything saved, showing the new version loses nothing.
      if (writer.clean && !hand.current && !preparing.current) release.current()
      onWritten(revision, how)
    } })
  })
  useEffect(() => { writer.start(); return () => writer.stop() }, [writer])
  const [question, setQuestion] = useState<{ go: () => void; overtaken: boolean; misses: number } | null>(null)
  /** For who began before the question was there. */
  const asking = useRef(false)
  useEffect(() => { asking.current = question !== null })
  const [hintedFrames, setHintedFrames] = useState(() => new Map<CaptionLayout, number>())
  const { list, saving, undo, redo } = writing
  const waits = list.length > 0 || saving || held || prepares

  const stay = useRef(stays)
  useEffect(() => { stay.current = stays })
  useEffect(() => {
    if (!waits) return
    release.current = keepWork({ keeps: to => stay.current(to, writer.read().saved.revision.id), ask: (go, overtaken) => { hand.current?.(); writer.settle(); setQuestion({ go, overtaken, misses: writer.read().misses }) } })
    return () => release.current()
  }, [waits, writer])
  useEffect(() => {
    setVersion({ kind: 'current', undo: undo || held ? () => {
      setUnable('')
      // The last thing that the person did is not in any version yet: that is what goes.
      if (takeBack.current?.()) return
      hand.current?.()
      if (writer.read().undo) writer.undo(); else setUnable(writer.read().busy === 'apply' ? handWaiting : 'Não há nada para desfazer.')
    } : undefined, redo: redo ? () => {
      const waits = hand.current?.() === false
      setUnable(waits ? handWaiting : writer.read().redo ? '' : 'Não há mais o que refazer, porque você mudou outra coisa depois.')
      if (!waits) writer.redo()
    } : undefined })
  }, [setVersion, writer, undo, redo, held])

  const leave = () => { setQuestion(null); question?.go() }
  // Something that was on its way was not done: the person stays, with the strip of the changes or the form saying why.
  const missed = question !== null && question.misses !== writing.misses
  if (missed) setQuestion(null)
  // Everything that was on its way arrived while the question was there: nothing is lost any more, and the person had asked to go.
  const free = question !== null && !missed && !waits
  const leaveNow = useRef(leave)
  useEffect(() => { leaveNow.current = leave })
  useEffect(() => { if (free) leaveNow.current() }, [free])

  return {
    ...writing, hintedFrames, unable,
    /** Answers whether there was room for them. Several operations that are one thing for the person come with its name, and are undone together. */
    add(steps: Operation[], name?: string) {
      const taken = handFirst() && writer.add(steps, name)
      // The strip of the changes says what happened, and the button that was pressed may be gone with its form.
      if (taken) focusChanges()
      return taken
    },
    /** `run`: one more step of the same gesture, that is only saved with `settle` (SequenceWriter). */
    gesture: (name: string, steps: Operation[], document?: SequenceDocument, run?: string) => handFirst() && writer.gesture(name, steps, document, undefined, run),
    settle: () => writer.settle(),
    /** A gesture that nobody tried yet. */
    tried: (name: string, steps: Operation[], trial: Trial) => handFirst() && writer.gesture(name, steps, undefined, trial),
    /** Whether something is in the hand, and whether it could not be saved yet: then nothing else goes in. */
    handFull: () => hand.current !== null,
    handWaits: () => !handFirst(),
    holdHand: (settle: Settle | null, back?: () => boolean) => { hand.current = settle; takeBack.current = back ?? null; setHeld(settle !== null) },
    holdPreparation: (giveUp: (() => void) | null) => { preparing.current = giveUp; setPrepares(giveUp !== null) },
    prepares,
    /** What was being prepared did not go into the version. The timeline says it, but on the way out nobody may be looking there. */
    unmade: (name: string, why: string) => { if (asking.current) writer.lose(name, why) },
    /** The same as this, at this very moment: what one gesture changed is there before the screen draws it. */
    now: () => writer.read(),
    remove(id: string) {
      writer.remove(id)
      focusChanges()
    },
    apply() {
      // With no room left, what is in the hand waits for exactly this.
      const goes = handFirst() || writer.read().room < 1
      setUnable(goes ? '' : handWaiting)
      if (goes) writer.apply()
    },
    again: () => writer.again(),
    dismiss: () => { writer.dismiss(); focusChanges() },
    setName: (name: string) => writer.rename(name),
    question: question && {
      overtaken: question.overtaken,
      stay: () => setQuestion(null),
      discard: () => { preparing.current?.(); while (takeBack.current?.()); writer.discard() },
      /** A problem in the saving stays on the strip, with the person on the page. */
      async save() {
        if (!await writer.finish()) setQuestion(null)
      },
    },
    /** Another panel writes its own operations at once, while nothing waits here. The answer is why it was not done. */
    async save(steps: Operation[]) {
      if (!writing.name.trim()) return new Error('Dê um nome a esta versão antes de gravar.')
      if (!handFirst()) return new Error(handWaiting)
      const problem = await writer.save(steps)
      return problem && problem.cause as Error
    },
    hint: (operation: CaptionLayout, frame: number) => setHintedFrames(previous => new Map(previous).set(operation, frame)),
  }
}
export type Changes = ReturnType<typeof useChanges>
