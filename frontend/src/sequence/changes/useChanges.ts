import { useEffect, useRef, useState } from 'react'
import { readLocation } from '../../shared/navigation'
import { isRefusal, request } from '../../shared/projectMedia'
import { editorClientHeader } from '../../shared/editorActivity'
import type { RecordActivity } from '../../shared/editorActivity'
import type { AssemblyResult, CaptionLayout, Operation, SequenceRevision } from '../base/sequenceAssembly'
import { useDesk } from '../desk/sequenceDesk'

/** Operations that one version takes, as the API counts them. */
const most = 50

/**
 * The changes that wait to be saved. Each one is tried on the server as soon as it is made, so the timeline and the forms already show the
 * version as it will be; nothing is written before «Aplicar».
 */
export function useChanges({ path, basis, canUndo, onSaved, onActivity }: {
  path: string; basis: SequenceRevision; canUndo: boolean; onActivity: RecordActivity
  onSaved: (revisionId: string, from: string) => Promise<void>
}) {
  const { setVersion } = useDesk()
  const [operations, setOperations] = useState<Operation[]>([])
  const [preview, setPreview] = useState<{ result: AssemblyResult; body: string } | null>(null)
  const [name, setName] = useState(basis.revision.name)
  const [busy, setBusy] = useState<'preview' | 'apply' | ''>('')
  const [error, setError] = useState('')
  /** The change that the server did not take. The next one takes its place, so correcting a form does not leave the mistake behind. */
  const [refused, setRefused] = useState<Operation | null>(null)
  const [hintedFrames, setHintedFrames] = useState(() => new Map<CaptionLayout, number>())
  const latest = useRef<{ content: string; requestId: string } | null>(null)
  const undoing = operations.some(operation => operation.op === 'undo')
  const room = busy || undoing ? 0 : most - operations.length + (refused ? 1 : 0)

  async function send(action: 'preview' | 'apply', steps: Operation[]): Promise<Error | null> {
    const from = readLocation()
    setBusy(action)
    setError('')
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
        await onSaved(result.revision.id, from)
      }
      return null
    } catch (reason) {
      if (isRefusal(reason)) onActivity('refusal', `${action}-batch`, basis.revision.id)
      return reason as Error
    } finally { setBusy('') }
  }

  async function change(steps: Operation[]) {
    setOperations(steps)
    setRefused(null)
    setError('')
    if (!steps.length) { setPreview(null); return }
    const problem = await send('preview', steps)
    if (!problem) return
    setError(problem.message)
    setRefused(steps.at(-1)!)
  }

  /** Answers whether there was room for them. */
  function add(steps: Operation[]) {
    if (room < steps.length) return false
    void change([...operations.filter(operation => operation !== refused), ...steps])
    // The strip of the changes says what happened, and the button that was pressed may be gone with its form.
    document.getElementById('sequence-batch')?.focus({ preventScroll: true })
    return true
  }

  async function apply() {
    const problem = await send('apply', operations)
    if (problem) setError(problem.message)
  }

  const undo = useRef(() => {})
  useEffect(() => {
    undo.current = () => {
      if (operations.length) void change(operations.slice(0, -1))
      else void send('apply', [{ op: 'undo' }]).then(problem => { if (problem) setError(problem.message) })
    }
  })
  const undoable = !busy && (operations.length > 0 || canUndo)
  useEffect(() => { setVersion({ kind: 'current', undo: undoable ? () => undo.current() : null }) }, [setVersion, undoable])

  return {
    operations, preview, name, setName, busy, error, refused, room, hintedFrames, add, apply,
    remove: (index: number) => void change(operations.filter((_, position) => position !== index)),
    /** Another panel writes its own operations at once, while nothing waits here. The answer is why it was not done. */
    save: (steps: Operation[]) => name.trim() ? send('apply', steps) : Promise.resolve(new Error('Dê um nome a esta versão antes de gravar.')),
    hint: (operation: CaptionLayout, frame: number) => setHintedFrames(previous => new Map(previous).set(operation, frame)),
  }
}
export type Changes = ReturnType<typeof useChanges>
