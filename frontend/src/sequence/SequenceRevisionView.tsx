import { useCallback, useEffect, useMemo, useState } from 'react'
import { request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { RecordActivity } from '../shared/editorActivity'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import { sequenceScreen } from './base/sequenceFormat'
import { SequenceScreenContext } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import { Docked, ShelfPanel } from './desk/DeskPanel'
import type { UndoTargets } from './changes/useChanges'
import SequenceEditor from './SequenceEditor'
import SequenceOldVersion from './SequenceOldVersion'
import SequenceVersionForm from './SequenceVersionForm'

export default function SequenceRevisionView({ path, id, projectId, current, clips, history, capabilities, targets, busy, onSaved, onReload, onActivity, onRestore }: {
  path: string; id: string; projectId: string; current: string | null; clips: Clip[]; onSaved: () => Promise<void>
  targets: UndoTargets; history: RevisionInfo[]; capabilities: CapabilitiesState; busy: boolean
  onReload: () => Promise<void>; onActivity: RecordActivity
  /** Makes this version the current one. */
  onRestore: () => void
}) {
  const [data, setData] = useState<SequenceRevision | null>(null)
  const [failure, setFailure] = useState('')
  const formats = capabilities.value?.formats
  const screen = useMemo(() => sequenceScreen(data?.document.format, formats), [data, formats])
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const response = await request<SequenceRevision>(`${path}/revisions/${id}`, { signal })
      if (!signal?.aborted) { setData(response); setFailure('') }
    } catch (reason) { if (!signal?.aborted) setFailure((reason as Error).message) }
  }, [path, id])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  if (failure) return <Docked to="pending"><div className="sequence-feedback"><p role="alert">{failure}</p>
    <button type="button" className="secondary" onClick={() => void load()}>Tentar abrir de novo</button></div></Docked>
  if (!data) return <Docked to="timeline"><p className="timeline-empty" role="status">Abrindo a versão…</p></Docked>
  return <SequenceScreenContext value={screen}>
    {id === current ? <>
      <SequenceEditor path={path} projectId={projectId} basis={data} clips={clips} history={history} targets={targets} capabilities={capabilities}
        onSaved={onSaved} onReload={onReload} onActivity={onActivity} />
      <ShelfPanel tool="new-version">
        <SequenceVersionForm path={path} projectId={projectId} current={current} clips={clips} capabilities={capabilities} document={data.document} onActivity={onActivity} onSaved={onSaved} />
      </ShelfPanel>
    </> : <SequenceOldVersion path={path} revision={data} history={history} busy={busy} onRestore={onRestore} />}
  </SequenceScreenContext>
}
