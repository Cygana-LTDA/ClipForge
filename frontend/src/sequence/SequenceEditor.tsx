import { useMemo } from 'react'
import { navigate } from '../shared/navigation'
import type { Clip } from '../shared/projectMedia'
import type { RecordActivity } from '../shared/editorActivity'
import SequenceMusicEditor from '../audio/sequence/SequenceMusicEditor'
import type { StagePause } from '../audio/sequence/SequenceAudioFinishing'
import SequenceColorSection from '../color/SequenceColorSection'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import { finishingOn } from './base/sequenceFormat'
import { PlayheadContext } from './base/usePlayhead'
import { useSequenceScreen } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import type { StageCaptionLayout } from './captions/SequenceCaptionReport'
import ChangesPreview from './changes/ChangesPreview'
import PendingChanges from './changes/PendingChanges'
import { useChanges } from './changes/useChanges'
import { Docked, ShelfPanel } from './desk/DeskPanel'
import { useDesk } from './desk/sequenceDesk'
import type { StageReframe } from './framing/SequenceReframeReport'
import SequenceOptions from './options/SequenceOptions'
import SequenceBrollEditor from './overlays/SequenceBrollEditor'
import SequenceGraphicsEditor from './overlays/SequenceGraphicsEditor'
import SequenceReviewPanels from './review/SequenceReviewPanels'
import SequenceTimeline from './timeline/SequenceTimeline'
import { chosenItem, segmentOf, useMusicAsset } from './timeline/timelineItems'
import { frameOfSource } from './timeline/timelineMap'
import { anchorOf, revisionLink } from './sequenceVersions'

/** The current version, with everything that changes it. Each part goes to its region of the screen. */
export default function SequenceEditor({ path, projectId, basis, clips, history, canUndo, capabilities: { value: capabilities, error: capabilitiesError, reload }, onSaved, onReload, onActivity }: {
  path: string; projectId: string; basis: SequenceRevision; clips: Clip[]; history: RevisionInfo[]; canUndo: boolean; capabilities: CapabilitiesState
  onSaved: () => Promise<void>; onReload: () => Promise<void>; onActivity: RecordActivity
}) {
  const desk = useDesk()
  const screen = useSequenceScreen()
  const finishing = useMemo(() => capabilities ? finishingOn(screen, capabilities.finishing) : undefined, [capabilities, screen])
  const changes = useChanges({ path, basis, canUndo, onActivity, onSaved: async (revisionId, from) => {
    await onSaved()
    navigate(revisionLink(projectId, revisionId, anchorOf(from)), from)
  } })
  const { operations, preview, busy } = changes
  const draft = preview?.result.document ?? basis.document
  const music = useMusicAsset(path, draft.assembly?.music?.assetId)
  const chosen = chosenItem(draft, desk.selection)
  const segmentId = segmentOf(draft, chosen.item)?.id
  const { source } = desk
  const playhead = useMemo(() => () => frameOfSource(draft.segments, source.read(), segmentId), [draft, source, segmentId])
  // The forms read the version with the changes already in it. Until the server answers, the changes themselves complete what it has.
  const batch = preview ? [] : operations
  const canStage = changes.room > 0
  const picked = chosen.track.kind === 'graphics' || chosen.item?.assetId ? chosen.item?.segmentId : undefined

  const stageCaption: StageCaptionLayout = (operation, frame) => {
    if (!changes.add([operation])) return false
    changes.hint(operation, frame)
    return true
  }
  const stageReframe: StageReframe = operation =>
    !operations.some(step => 'segmentId' in step && step.segmentId === operation.segmentId) && changes.add([operation])
  // The cut of a pause was measured on the saved version: another change before it would move the place.
  const stagePause: StagePause = proposed => !operations.length && changes.add(proposed)

  return <PlayheadContext value={playhead}>
    <Docked to="timeline">
      <SequenceTimeline document={draft} title={`v${basis.revision.number} · ${basis.revision.name}`} proposed={Boolean(preview)} editable music={music} />
    </Docked>
    <Docked to="pending"><PendingChanges changes={changes} basis={basis.document} onReload={onReload} /></Docked>
    <Docked to="changes" when={desk.changes}><ChangesPreview path={path} changes={changes} /></Docked>
    <Docked to="options">
      <SequenceOptions document={draft} chosen={chosen} music={music} editor={{
        version: preview?.body ?? '', path: `${path}/revisions/${basis.revision.id}/transcripts`, clips, finishing, zoom: capabilities?.zoom, batch,
        disabled: Boolean(busy) || !canStage, onAdd: operation => changes.add([operation]),
      }} notice={capabilitiesError && <div className="assembly-actions"><p role="alert">Parte das ferramentas não abriu. {capabilitiesError}</p>
        <button type="button" className="secondary" onClick={reload}>Tentar de novo</button></div>} />
    </Docked>
    <Docked to="color" when={desk.area === 'color'}>
      <SequenceColorSection path={path} revisionId={basis.revision.id} document={basis.document} capabilities={finishing} batch={operations}
        most={changes.room} disabled={Boolean(busy)} onStage={steps => changes.add(steps)} onSave={changes.save} />
    </Docked>
    <ShelfPanel tool="broll"><SequenceBrollEditor path={path} items={draft.broll?.items ?? []} chosen={picked} duration={draft.durationFrames}
      canStage={canStage} onStage={step => changes.add([step])} /></ShelfPanel>
    <ShelfPanel tool="music"><SequenceMusicEditor path={path} document={draft} capabilities={capabilities?.music} batch={batch}
      canStage={canStage} onStage={step => changes.add([step])} /></ShelfPanel>
    <ShelfPanel tool="graphics"><SequenceGraphicsEditor items={draft.graphics?.items ?? []} chosen={picked} duration={draft.durationFrames}
      canStage={canStage} onStage={step => changes.add([step])} /></ShelfPanel>
    <SequenceReviewPanels path={`${path}/revisions/${basis.revision.id}`} revision={basis} history={history}
      stageCaptionLayout={stageCaption} stageReframe={stageReframe} stagePause={stagePause} />
  </PlayheadContext>
}
