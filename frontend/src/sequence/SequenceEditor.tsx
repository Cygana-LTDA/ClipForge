import { useCallback, useMemo, useState } from 'react'
import type { Clip } from '../shared/projectMedia'
import type { RecordActivity } from '../shared/editorActivity'
import SequenceMusicEditor from '../audio/sequence/SequenceMusicEditor'
import type { StagePause } from '../audio/sequence/SequenceAudioFinishing'
import ColorArea from '../color/ColorArea'
import { ColourOnStage } from '../color/colorOnStage'
import { batchBlocksColor } from '../color/sequenceColor'
import { mostOperations } from './base/sequenceAssembly'
import type { Operation, RevisionInfo, SequenceDocument, SequenceRevision } from './base/sequenceAssembly'
import { finishingOn } from './base/sequenceFormat'
import { PlayheadContext } from './base/usePlayhead'
import { useSequenceScreen } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import type { StageCaptionLayout } from './captions/SequenceCaptionReport'
import { LiveContext } from './base/live'
import { UnansweredContext } from './base/useOpening'
import ChangesPreview from './changes/ChangesPreview'
import { describeOperation } from './changes/operationNames'
import type { Written } from './changes/sequenceWriter'
import PendingChanges from './changes/PendingChanges'
import { handWaiting, useChanges } from './changes/useChanges'
import { useLive } from './changes/useLive'
import { Docked, ShelfPanel } from './desk/DeskPanel'
import { useDesk } from './desk/sequenceDesk'
import type { StageReframe } from './framing/SequenceReframeReport'
import SequenceOptions from './options/SequenceOptions'
import SequenceBrollEditor from './overlays/SequenceBrollEditor'
import SequenceGraphicsEditor from './overlays/SequenceGraphicsEditor'
import SequenceReviewPanels from './review/SequenceReviewPanels'
import EditedStage from './stage/EditedStage'
import SequenceTimeline from './timeline/SequenceTimeline'
import { chosenItem, segmentOf, useMusicAsset } from './timeline/timelineItems'
import { withMusic } from './timeline/musicGestures'
import { lineOf } from './timeline/timelineMap'
import type { Commit } from './timeline/useGestures'
import SequenceVersionForm from './SequenceVersionForm'
import { showsCurrent } from './sequenceVersions'

/** The current version, with everything that changes it. Each part goes to its region of the screen. */
export default function SequenceEditor({ path, projectId, basis: opened, clips, history, capabilities: { value: capabilities, error: capabilitiesError, reload }, onSaved, onWritten, onReload, onActivity }: {
  path: string; projectId: string
  /** The version that was current when the screen opened. The ones after it are in `useChanges`. */
  basis: SequenceRevision; clips: Clip[]; history: RevisionInfo[]; capabilities: CapabilitiesState
  onSaved: () => Promise<void>; onWritten: (revision: RevisionInfo, how: Written) => void; onReload: () => Promise<void>; onActivity: RecordActivity
}) {
  const desk = useDesk()
  const screen = useSequenceScreen()
  const finishing = useMemo(() => capabilities ? finishingOn(screen, capabilities.finishing) : undefined, [capabilities, screen])
  const changes = useChanges({ path, basis: opened, history, onActivity, onWritten, stays: (to, revisionId) => showsCurrent(to, projectId, revisionId) })
  const { operations, preview, draft, batch, saved: basis, shown } = changes
  // What the hand holds in a panel. It is on the stage and nowhere else until it lets go.
  const { live, shown: held } = useLive(path, changes)
  const music = useMusicAsset(path, draft.assembly?.music?.assetId)
  const { source } = desk
  // With nothing chosen, a tool is about the piece where the video was when it opened. It stays on that one: a form half filled is not taken away.
  const [formAt, setFormAt] = useState<{ turn: number; under?: string }>({ turn: -1 })
  if (formAt.turn !== desk.form.turn) {
    // The same answer that the line of the timeline shows, also when the recording is used twice.
    const frame = lineOf(source, draft.segments, segmentOf(draft, chosenItem(draft, null).item)?.id)
    setFormAt({ turn: desk.form.turn, under: draft.segments.find(segment => frame !== null && frame >= segment.startFrame && frame < segment.endFrame)?.id })
  }
  const chosen = chosenItem(draft, desk.selection, formAt.under)
  const segmentId = segmentOf(draft, chosen.item)?.id
  const playhead = useMemo(() => () => lineOf(source, draft.segments, segmentId), [draft, source, segmentId])
  const canStage = changes.room > 0
  // The colour has a hand of its own: the browser makes its picture, and nothing goes to the server at each move.
  const [colour] = useState(() => new ColourOnStage())
  const [overStage, setOverStage] = useState<HTMLElement | null>(null)
  const [barStage, setBarStage] = useState<HTMLElement | null>(null)
  const { showView } = desk
  const look = useCallback(() => showView('edited'), [showView])
  const picked = chosen.track.kind === 'graphics' || chosen.item?.assetId ? chosen.item?.segmentId : undefined

  const stageCaption: StageCaptionLayout = (operation, frame) => {
    if (!changes.add([operation])) return false
    changes.hint(operation, frame)
    return true
  }
  const stageReframe: StageReframe = operation =>
    !operations.some(step => 'segmentId' in step && step.segmentId === operation.segmentId) && changes.add([operation])
  /** The form of an exact time cuts the same as the gesture, and the music goes along in both. */
  const addForm = (steps: Operation[], name?: string) => {
    const cut = { name: name ?? describeOperation(steps[0], [draft]), steps }
    const whole = withMusic(draft, cut)
    changes.add(whole.steps, whole.name === cut.name ? name : whole.name)
  }
  /** Why it was not taken, or an empty text. */
  const answerOf = (taken: boolean) => taken ? '' : changes.handWaits() ? handWaiting : !changes.ready ? 'A tela ainda está abrindo a versão anterior. Tente de novo.'
    : `Não cabe junto com as mudanças que esperam: são ${mostOperations} de uma vez. Aplique essas antes.`
  const commit: Commit = (name, steps, run) => answerOf(changes.gesture(name, steps, undefined, run))
  const saveColour = (steps: Operation[], document: SequenceDocument | null) => {
    const name = colourName(steps, draft)
    // Without the version with it, the server says how it comes out before the screen shows it.
    return answerOf(document ? changes.gesture(name, steps, document) : changes.tried(name, steps, () => false))
  }
  // The cut of a pause was measured on the saved version: another change before it would move the place.
  const stagePause: StagePause = (proposed, name) => !operations.length && changes.add(proposed, name)

  return <PlayheadContext value={playhead}><LiveContext value={live}><UnansweredContext value={changes.uncertain}>
    <Docked to="stage"><EditedStage document={held ?? draft} path={path} revisionId={basis.revision.id} music={music} finishing={capabilities?.finishing} colour={colour} overDock={setOverStage} barDock={setBarStage} /></Docked>
    <Docked to="timeline">
      <SequenceTimeline document={draft} title={`v${shown.number} · ${shown.name}`} state={operations.length ? 'forms' : changes.stalled ? 'stalled' : changes.saving ? 'saving' : undefined} music={music} editor={{ commit, running: () => changes.handFull() ? null : changes.now().running, settle: changes.settle, ready: changes.ready, holdPreparation: changes.holdPreparation, unmade: changes.unmade, transcripts: `${path}/revisions/${opened.revision.id}/transcripts` }} />
    </Docked>
    <Docked to="pending"><PendingChanges changes={changes} onReload={onReload} /></Docked>
    <Docked to="changes" when={desk.changes}><ChangesPreview path={path} changes={changes} /></Docked>
    <Docked to="options">
      <SequenceOptions document={draft} chosen={chosen} music={music} editor={{
        version: `${shown.id} ${preview?.asked.requestId ?? ''}`, path: `${path}/revisions/${basis.revision.id}/transcripts`, clips, finishing, zoom: capabilities?.zoom, batch,
        disabled: !canStage, onAdd: addForm,
      }} notice={capabilitiesError && <div className="assembly-actions"><p role="alert">Parte das ferramentas não abriu. {capabilitiesError}</p>
        <button type="button" className="secondary" onClick={reload}>Tentar de novo</button></div>} />
    </Docked>
    <ColorArea path={path} revisionId={basis.revision.id} saved={basis.document} document={draft} capabilities={finishing} batch={batch} most={changes.room} ready={changes.ready && !changes.uncertain && canStage}
      blocked={changes.stalled ? 'O que você fez ainda não foi gravado. Toque em «Tentar de novo» antes de mexer na cor.' : batchBlocksColor(batch) ? 'Uma mudança que espera mexe nos trechos ou no recorte. Aplique ou tire essa mudança antes de mexer na cor.' : ''}
      selected={desk.selection ? segmentOf(draft, chosenItem(draft, desk.selection).item)?.id ?? null : null} wantsWhole={desk.wholeColour} onWhole={desk.setWholeColour} clock={source} playhead={playhead} onLook={look} shown={desk.area === 'color'}
      stage={colour} docks={{ styles: desk.docks.color, adjust: desk.docks.adjust, over: overStage, bar: barStage }} onSave={saveColour} onHold={changes.holdHand} />
    <ShelfPanel tool="broll"><SequenceBrollEditor path={path} items={draft.broll?.items ?? []} chosen={picked} duration={draft.durationFrames}
      canStage={canStage} /></ShelfPanel>
    <ShelfPanel tool="music"><SequenceMusicEditor path={path} document={draft} capabilities={capabilities?.music} batch={batch}
      canStage={canStage} /></ShelfPanel>
    <ShelfPanel tool="graphics"><SequenceGraphicsEditor items={draft.graphics?.items ?? []} chosen={picked} duration={draft.durationFrames}
      canStage={canStage} /></ShelfPanel>
    <ShelfPanel tool="new-version">
      <SequenceVersionForm path={path} projectId={projectId} current={basis.revision.id} clips={clips}
        capabilities={{ value: capabilities, error: capabilitiesError, reload }} document={basis.document} onActivity={onActivity} onSaved={onSaved} />
    </ShelfPanel>
    <SequenceReviewPanels path={`${path}/revisions/${basis.revision.id}`} revision={basis} history={history} hold={changes.hold}
      stageCaptionLayout={stageCaption} stageReframe={stageReframe} stagePause={stagePause} />
  </UnansweredContext></LiveContext></PlayheadContext>
}

/** One name for the colours that enter at once. It begins as the one of a single change, so that the next version does not take it for a name that the person gave. */
function colourName(steps: Operation[], document: SequenceDocument) {
  const pieces = steps.filter(step => step.op !== 'grade-sequence').length
  return pieces > 1 ? `Ajustar a imagem · cor de ${pieces} trechos` : describeOperation(steps[0], [document])
}
