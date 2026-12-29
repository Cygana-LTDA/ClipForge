import { useCallback, useEffect, useMemo, useState } from 'react'
import { request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { RecordActivity } from '../shared/editorActivity'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import { sequenceScreen } from './base/sequenceFormat'
import { SequenceScreenContext } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import { Docked } from './desk/DeskPanel'
import type { Written } from './changes/sequenceWriter'
import SequenceEditor from './SequenceEditor'
import SequenceOldVersion from './SequenceOldVersion'

export default function SequenceRevisionView({ path, id, projectId, current, clips, history, capabilities, busy, onSaved, onWritten, onReload, onActivity, onRestore }: {
  path: string; id: string; projectId: string; current: string | null; clips: Clip[]; onSaved: () => Promise<void>
  history: RevisionInfo[]; capabilities: CapabilitiesState; busy: boolean
  onReload: () => Promise<void>; onActivity: RecordActivity
  onWritten: (revision: RevisionInfo, how: Written) => void
  /** Makes this version the current one. */
  onRestore: () => void
}) {
  // The current version goes on from here by itself, through the ones that the screen writes.
  const [opened] = useState(id)
  const [data, setData] = useState<SequenceRevision | null>(null)
  const [failure, setFailure] = useState('')
  const formats = capabilities.value?.formats
  const screen = useMemo(() => sequenceScreen(data?.document.format, formats), [data, formats])
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const response = await request<SequenceRevision>(`${path}/revisions/${opened}`, { signal })
      if (!signal?.aborted) { setData(response); setFailure('') }
    } catch (reason) { if (!signal?.aborted) setFailure((reason as Error).message) }
  }, [path, opened])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  if (failure) return <>
    <Docked to="stage"><p>A montagem não abriu. A gravação está em «Original».</p></Docked>
    <Docked to="pending"><div className="sequence-feedback"><p role="alert">{failure}</p>
      <button type="button" className="secondary" onClick={() => void load()}>Tentar abrir de novo</button></div></Docked>
  </>
  if (!data) return <Docked to="timeline"><p className="timeline-empty" role="status">Abrindo a versão…</p></Docked>
  return <SequenceScreenContext value={screen}>
    {id === current ? <SequenceEditor path={path} projectId={projectId} basis={data} clips={clips} history={history} capabilities={capabilities}
        onSaved={onSaved} onWritten={onWritten} onReload={onReload} onActivity={onActivity} />
      : <SequenceOldVersion path={path} revision={data} history={history} capabilities={capabilities.value} busy={busy} onRestore={onRestore} />}
  </SequenceScreenContext>
}
