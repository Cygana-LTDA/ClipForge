import { useEffect, useMemo, useRef, useState } from 'react'
import { editorClientHeader } from '../../shared/editorActivity'
import { latestOnly } from '../../shared/latestOnly'
import { request } from '../../shared/projectMedia'
import type { Live } from '../base/live'
import { mostOperations } from '../base/sequenceAssembly'
import type { AssemblyResult, Operation, SequenceDocument } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'
import { describeOperation } from './operationNames'
import { whereItShows } from './whereItShows'
import { sameVideo } from './sequenceWriter'
import { bodyOf } from './useChanges'
import type { Changes } from './useChanges'

/** `hand`: the hand still holds it. Let go, it stays on the stage until the server says how it comes out. */
type Seen = { document: SequenceDocument; over: SequenceDocument; hand: boolean }

/** What the controls do while the hand is on them (docs/index.html#palco-editado): the server tries the change, writes nothing, and the stage has the answer. */
export function useLive(path: string, changes: Changes): { live: Live; shown: SequenceDocument | null } {
  const { source, showView } = useDesk()
  const [seen, setSeen] = useState<Seen | null>(null)
  const wanted = useRef<Operation | null>(null)
  /** The last look that came back, and at what. */
  const looked = useRef<{ step: string; found: Seen } | null>(null)
  const latest = useRef(changes)
  useEffect(() => { latest.current = changes })

  const [looking] = useState(() => {
    /** The version with one more change over everything that is on its way. Null when the server is not there yet to be asked. */
    async function trial(step: Operation, signal?: AbortSignal): Promise<Seen | null> {
      const { coming, saved, draft } = latest.current.now()
      if (!coming) return null
      const { id, name } = saved.revision
      const { document } = await request<AssemblyResult>(`${path}/operations/preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...editorClientHeader }, signal,
        body: bodyOf({ requestId: crypto.randomUUID(), expectedCurrentRevisionId: id, name, operations: [...coming, step] }),
      })
      return { document, over: draft, hand: true }
    }
    return latestOnly<Operation, Seen | null>(trial, {
      done: (found, step) => {
        if (!found) return
        looked.current = { step: JSON.stringify(step), found }
        if (wanted.current) setSeen(found)
      },
      // What the fields say halfway may not be possible, and the last one that was stays. Letting go says why.
      failed: () => undefined,
    })
  })
  // Something else was done meanwhile: what the hand holds goes over it.
  useEffect(() => { if (wanted.current) looking.ask(wanted.current) }, [changes.draft, looking])
  useEffect(() => () => looking.cancel(), [looking])

  const live = useMemo<Live>(() => {
    const stop = () => { wanted.current = null; looking.cancel(); setSeen(null) }
    const full = { problem: `Não cabe junto com as mudanças que esperam: são ${mostOperations} de uma vez. Aplique essas antes.` }
    return {
      look(step) {
        // What was let go is not the hand's any more, and stays on the stage until its answer.
        if (!step) { if (wanted.current) stop(); return }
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
      // It goes in the line of the gestures now, before whatever the person does next. What was just seen is known; anything else is tried when its turn comes.
      keep(step, shows = () => false) {
        const { draft, uncertain, trying } = latest.current.now()
        const name = describeOperation(step, [draft]).slice(0, 120)
        const { found, step: last } = looked.current ?? {}
        if (found && !uncertain && found.over === draft && last === JSON.stringify(step)) {
          stop()
          const taken = sameVideo(found.document, draft) || latest.current.gesture(name, [step], found.document)
          return Promise.resolve(taken ? { document: found.document } : full)
        }
        wanted.current = null
        looking.cancel()
        setSeen(seen => seen && (seen.hand || trying) ? { ...seen, hand: false } : null)
        return new Promise(resolve => {
          const taken = latest.current.tried(name, [step], (problem, document) => {
            resolve(problem ? { problem: problem.message.replace(/^Operação \d+: /, '') } : { document })
            // Behind the question of who is leaving nobody reads a form.
            return problem !== null && !latest.current.question && shows()
          })
          if (!taken) resolve(full)
        })
      },
      hold: settle => latest.current.holdHand(settle),
    }
  }, [looking, source, showView])
  return { live, shown: seen && (seen.hand || changes.trying) ? seen.document : null }
}
