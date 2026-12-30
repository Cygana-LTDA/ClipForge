import { useContext, useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { LiveContext } from './live'
import type { Operation, SequenceDocument } from './sequenceAssembly'
import { watchForm } from './watchForm'

/**
 * A form whose changes the stage shows while they are made (docs/index.html#palco-editado). `button`: it is only saved by its button. Without it each change
 * is saved when the hand lets go. `opens`: what the form brings already chosen is a change by itself.
 */
export function useLiveForm(form: RefObject<HTMLFormElement | null>, options: {
  /** What the fields of the form say. It is given, because the last reading is made when the form has already left the page and nothing points to it. */
  read: (form: HTMLFormElement) => Operation | null
  on: boolean; button?: boolean; opens?: boolean
  /** What the fields are about, for a form that stays when it goes to another thing. */
  about?: string
  /** Whether it has to wait for the button after all: the stage cannot show everything that it does. */
  waits?: (step: Operation) => boolean
  onKept?: (step: Operation, document: SequenceDocument) => void
}) {
  const live = useContext(LiveContext)
  const [problem, setProblem] = useState('')
  const [waiting, setWaiting] = useState(false)
  const latest = useRef({ ...options, live })
  useEffect(() => { latest.current = { ...options, live } })
  const watched = useRef<ReturnType<typeof watchForm> | null>(null)
  const { on, about, button = false } = options
  const rest = !button && !options.opens

  useEffect(() => {
    if (!on || !form.current) return
    let gone = false
    const element = form.current
    // The hand is asked for before anything is saved, also by the form that saves what it brings chosen as it opens.
    const made = watched.current = watchForm(element, {
      read: () => latest.current.read(element),
      look: step => {
        const { live, waits } = latest.current
        setWaiting(Boolean(step && waits?.(step)))
        live?.look(step)
      },
      saves: step => !button && !latest.current.waits?.(step),
      keep: async step => {
        const { live, onKept } = latest.current
        const answer = await live?.keep(step, () => !gone) ?? { problem: '' }
        if ('problem' in answer) return answer.problem
        onKept?.(step, answer.document)
        return ''
      },
      hold: on => latest.current.live?.hold(on ? () => void watched.current?.settle() : null),
      onProblem: setProblem,
    }, rest)
    return () => { made.close(); gone = true; watched.current = null }
    // oxlint-disable-next-line react/exhaustive-deps
  }, [on, form, button, about])

  return {
    problem, waiting,
    /** What Enter does in a form without a button. */
    settle: () => void watched.current?.settle(),
    /** Saves what a button asked for. */
    async keep(step: Operation) {
      const answer = await live?.keep(step, () => form.current !== null) ?? { problem: 'A tela ainda está abrindo.' }
      setProblem('problem' in answer ? answer.problem : '')
      if ('document' in answer) options.onKept?.(step, answer.document)
      return !('problem' in answer)
    },
  }
}
