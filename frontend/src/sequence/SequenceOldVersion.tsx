import { useEffect } from 'react'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import type { SequenceCapabilities } from './base/useSequenceScreen'
import { Docked } from './desk/DeskPanel'
import { useDesk } from './desk/sequenceDesk'
import SequenceOptions from './options/SequenceOptions'
import SequenceReviewPanels from './review/SequenceReviewPanels'
import EditedStage from './stage/EditedStage'
import SequenceTimeline from './timeline/SequenceTimeline'
import { chosenItem, useMusicAsset } from './timeline/timelineItems'

/** A version that is not the current one: seen, checked and exported, and only changed after it becomes the current again. */
export default function SequenceOldVersion({ path, revision, history, capabilities, busy, onRestore }: {
  path: string; revision: SequenceRevision; history: RevisionInfo[]; capabilities: SequenceCapabilities | null; busy: boolean; onRestore: () => void
}) {
  const desk = useDesk()
  const { document } = revision
  const music = useMusicAsset(path, document.assembly?.music?.assetId)
  const { setVersion } = desk
  useEffect(() => { setVersion({ kind: 'old' }) }, [setVersion])
  const notice = <div className="old-version">
    <p>Você está vendo a versão {revision.revision.number}, que não é a atual. Para mudar alguma coisa, volte a ela. As outras continuam gravadas.</p>
    <button type="button" className="primary" disabled={busy} onClick={onRestore}>Voltar a esta versão</button>
  </div>
  return <>
    <Docked to="stage"><EditedStage document={document} path={path} revisionId={revision.revision.id} music={music} finishing={capabilities?.finishing} /></Docked>
    <Docked to="timeline"><SequenceTimeline document={document} title={`v${revision.revision.number} · ${revision.revision.name}`} music={music} /></Docked>
    <Docked to="options"><SequenceOptions document={document} chosen={chosenItem(document, desk.selection)} music={music} notice={notice} /></Docked>
    <Docked to="color" when={desk.area === 'color'}>{notice}</Docked>
    <SequenceReviewPanels path={`${path}/revisions/${revision.revision.id}`} revision={revision} history={history} />
  </>
}
