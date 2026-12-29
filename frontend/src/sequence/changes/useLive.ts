import { useEffect, useMemo, useRef, useState } from 'react'
import { editorClientHeader } from '../../shared/editorActivity'
import { latestOnly } from '../../shared/latestOnly'
import { RequestError, isRefusal, request } from '../../shared/projectMedia'
import type { Live } from '../base/live'
import type { AssemblyResult, Operation, SequenceDocument } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import { describeOperation } from './operationNames'
import { whereItShows } from './whereItShows'
import { bodyOf } from './useChanges'
import type { Changes } from './useChanges'
import { most } from './waitingChanges'

/** The document has the name of its version too, and a change that only gives it another one is no change. */
const same = (one: SequenceDocument, other: SequenceDocument) => JSON.stringify({ ...one, name: '' }) === JSON.stringify({ ...other, name: '' })
type Seen = { document: SequenceDocument; over: SequenceDocument }

/** What the controls do while the hand is on them (docs/index.html#palco-editado): the server tries the change, writes nothing, and the stage has the answer. */
export function useLive(path: string, changes: Changes): { live: Live; shown: SequenceDocument | null } {
  const { source, showView } = useDesk()
  const [seen, setSeen] = useState<Seen | null>(null)
  const wanted = useRef<Operation | null>(null)
  /** The last look that came back, and at what. */
  const looked = useRef<{ step: string; found: Seen } | null>(null)
  const latest = useRef(changes)
  useEffect(() => { latest.current = changes })

  const [{ trial, looking }] = useState(() => {
    /** The version with one more change over everything that is on its way. Null when the server is not there yet to be asked. */
    async function trial(step: Operation, signal?: AbortSignal): Promise<Seen | null> {
      const { coming, saved, draft } = latest.current.now()
      if (!coming) return null
      const { id, name } = saved.revision
      const { document } = await request<AssemblyResult>(`${path}/operations/preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader }, signal,
        body: bodyOf({ requestId: crypto.randomUUID(), expectedCurrentRevisionId: id, name, operations: [...coming, step] }),
      })
      return { document, over: draft }
    }
    return { trial, looking: latestOnly<Operation, Seen | null>(trial, {
      done: (found, step) => {
        if (!found) return
        looked.current = { step: JSON.stringify(step), found }
        if (wanted.current) setSeen(found)
      },
      // What the fields say halfway may not be possible, and the last one that was stays. Letting go says why.
      failed: () => undefined,
    }) }
  })
  // Something else was done meanwhile: what the hand holds goes over it.
  useEffect(() => { if (wanted.current) looking.ask(wanted.current) }, [changes.draft, looking])
  useEffect(() => () => looking.cancel(), [looking])

  const live = useMemo<Live>(() => {
    let line: Promise<unknown> = Promise.resolve()
    const pace = { going: 0 }
    const stop = () => { wanted.current = null; looking.cancel(); setSeen(null) }
    /** Puts it in the line of the gestures. `document`: how it comes out over the draft, when that is known. */
    function put(step: Operation, document?: SequenceDocument): Awaited<ReturnType<Live['keep']>> {
      const { draft } = latest.current.now()
      // It was already so.
      if (document && same(document, draft)) return { document }
      return latest.current.gesture(describeOperation(step, [draft]).slice(0, 120), [step], document) ? { document: document ?? latest.current.now().draft }
        : { problem: `Não cabe junto com as mudanças que esperam: são ${most} de uma vez. Aplique essas antes.` }
    }
    async function save(step: Operation): ReturnType<Live['keep']> {
      for (let turn = 0; ; turn++) {
        let found: Seen | null = null
        let lost = false
        try { found = await trial(step) } catch (reason) {
          // A version that was saved in the meantime is another start, and without an answer the gesture itself waits to be sent again.
          const moved = reason instanceof RequestError && reason.status === 409
          lost = !moved
          if (isRefusal(reason) && !moved) return { problem: (reason as Error).message.replace(/^Operação \d+: /, '') }
        }
        const { draft, coming } = latest.current.now()
        if (coming && found?.over !== draft && !lost && turn < 5) continue
        return put(step, found?.over === draft ? found.document : undefined)
      }
    }
    return {
      look(step) {
        if (!step) { stop(); return }
        if (!wanted.current) {
          const { draft } = latest.current.now()
          const place = whereItShows(step, draft)
          const at = source.frame()
          if (place && at === null) showView('edited')
          // The hand changes something that is elsewhere in the video, and would not see it.
          else if (place && at !== null && !source.playing() && (at < place.from || at >= place.to)) source.show(place.at)
        }
        wanted.current = step
        looking.ask(step)
      },
      // One by one, so that each is tried over the one before. What the person has just seen is not tried again: it goes in the line now, before the next gesture.
      keep(step) {
        const text = JSON.stringify(step)
        const { found, step: seenStep } = looked.current ?? {}
        const known = !pace.going && seenStep === text && found?.over === latest.current.now().draft ? put(step, found.document) : null
        pace.going++
        const done = (known ? Promise.resolve(known) : line.then(() => save(step))).finally(() => { pace.going--; if (JSON.stringify(wanted.current) === text) stop() })
        line = done.catch(() => undefined)
        return done
      },
    }
  }, [looking, source, showView, trial])
  return { live, shown: seen?.document ?? null }
}
