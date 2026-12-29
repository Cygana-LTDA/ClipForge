import { useCallback, useEffect, useMemo, useState } from 'react'
import { navigate } from '../shared/navigation'
import { request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import type { RecordActivity } from '../shared/editorActivity'
import SequenceAssemblyEditor from './SequenceAssemblyEditor'
import SequenceReview from './review/SequenceReview'
import SequenceReviewContext from './review/SequenceReviewContext'
import SequenceTimeline from './SequenceTimeline'
import type { SequenceDocks } from './SequenceTimeline'
import SequenceVersionForm from './SequenceVersionForm'
import { revisionLink } from './sequenceVersions'
import { sequenceScreen } from './base/sequenceFormat'
import { SequenceScreenContext } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'

export default function SequenceRevisionView({ path, id, projectId, docks, current, clips, history, capabilities, canUndo, onSaved, onReload, onActivity, onInspectSource }: {
  path: string; id: string; projectId: string; docks: SequenceDocks; current: string | null; clips: Clip[]; onSaved: () => Promise<void>
  canUndo: boolean; history: RevisionInfo[]; capabilities: CapabilitiesState
  onReload: () => Promise<void>
  onActivity: RecordActivity
  onInspectSource: (start: number, end: number) => void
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

  if (failure) return <div className="sequence-feedback"><p role="alert">{failure}</p>
    <button type="button" className="secondary" onClick={() => void load()}>Recarregar versão</button></div>
  if (!data) return <p role="status">Carregando versão…</p>
  return <SequenceScreenContext value={screen}>
    <SequenceTimeline path={path} projectId={projectId} docks={docks} document={data.document} title={`v${data.revision.number} · ${data.revision.name}`} onInspectSource={onInspectSource} />
    <SequenceReviewContext path={`${path}/revisions/${id}`} revision={data} history={history} />
    {id !== current && <SequenceReview path={`${path}/revisions/${id}/reviews`} revision={data} history={history} />}
    {id === current ? <>
      <SequenceAssemblyEditor renderReview={(stageCaption, stageReframe, stagePause) => <SequenceReview path={path + '/revisions/' + id + '/reviews'}
        revision={data} history={history} stageCaptionLayout={stageCaption} stageReframe={stageReframe}
        stagePause={stagePause} />} path={path} basis={data} clips={clips} canUndo={canUndo} capabilities={capabilities} onReload={onReload} onActivity={onActivity} onSaved={async (revisionId, from) => {
        await onSaved()
        navigate(revisionLink(projectId, revisionId), from)
      }} renderPlan={document => <SequenceTimeline path={path} projectId={projectId} document={document} title="Resultado da simulação" onInspectSource={onInspectSource} />} />
      <details className="sequence-new">
        <summary>Montar nova versão a partir das fontes</summary>
        <SequenceVersionForm path={path} projectId={projectId} current={current} clips={clips} capabilities={capabilities} document={data.document} onActivity={onActivity} onSaved={onSaved} />
      </details>
    </> : <p>Defina a versão como atual no histórico para editar esta montagem.</p>}
  </SequenceScreenContext>
}
