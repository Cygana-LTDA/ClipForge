import { createContext, useContext } from 'react'
import type { SequenceDocument } from '../base/sequenceAssembly'
import type { ReviewMode } from '../base/sequenceReviewApi'
import type { Area, FormOpening, GestureAct } from '../tools/tools'

/**
 * What the parts of the editing screen share. The page (src/editing/desk) lays the regions out; the sequence, which knows the version,
 * fills them through `docks`, so its state lives in one place however the screen is arranged.
 */
export type DockName = 'stage' | 'shelf' | 'options' | 'changes' | 'pending' | 'timeline' | 'color' | 'adjust' | 'check' | 'review'
/** The video as it is edited, or the recording as it came. */
export type StageView = 'edited' | 'original'
export type Selection = { trackId: string; itemId: string }
export type ReviewAsked = ReviewMode | 'context' | 'accounts'

/** Where the person last took the video in the version, and the moment of the recording there. */
export type Place = { segmentId: string; frame: number; seconds: number }

/** The edited video on the stage, by the frames of the version. */
export type EditedClock = {
  frame: () => number; place: () => Place | null; subscribe: (onChange: () => void) => () => void; pause: () => void; playing: () => boolean
  /** `of`: the version as it would be with what the hand carries. */
  show: (frame: number, of?: SequenceDocument) => void
  /** Where a moment of the recording is in the version, or null when it was cut out. */
  frameOf: (seconds: number) => number | null
}

/** The video on the stage: which moment of the recording it shows, and a way to take it elsewhere. One clock for the edited video and for the original. */
export type SourceClock = {
  read: () => number; subscribe: (onChange: () => void) => () => void; seek: (seconds: number) => void
  /** The place of the version where the person last took the video: the timeline reads it with `frameOfSource`. */
  place: () => Place | null
  /** `stay`: the video already shows that moment, and only the place is another. */
  goTo: (place: Place, stay?: boolean) => void
  /** The frame of the version, which the edited video knows exactly, also where there is no recording. Null while the stage shows the original. */
  frame: () => number | null
  /** Whether the edited video is being watched. */
  playing: () => boolean
  /** Takes the edited video to a frame. False when it is not the one on the stage. */
  show: EditedShow
  /** The edited video keeps the time while it is on the stage, and gives it back with null. */
  follow: (edited: EditedClock | null) => void
}
type EditedShow = (frame: number, of?: SequenceDocument) => boolean

/** What the version on screen lets the person do. `none` is a project without any version yet, and `old` one that is not the current. */
export type VersionState = { kind: 'loading' | 'none' | 'old' | 'current'; undo?: () => void; redo?: () => void }

export type Desk = {
  area: Area
  docks: Partial<Record<DockName, HTMLElement | null>>
  /** The tool that is open; empty when the person only chose an item. */
  tool: string
  openTool: (id: string) => void
  /** The form on the right, and the tool that it is, if it came from one. `turn` changes each time something asks for a form, also for the same one. */
  form: FormOpening & { turn: number; tool: string }
  /** True once for each tool that the person opens: its form takes the keyboard. Drawn again later, as when a change is answered, it does not. */
  claimFocus: () => boolean
  selection: Selection | null
  /** Choosing an item may open what can be done with it, or say, with null, that no form is about it. */
  select: (selection: Selection, opening?: { form: FormOpening; tool?: string } | null) => void
  /** The check of the review that is open. */
  check: ReviewAsked
  /** `keepResult`: the check of the result that a link opened, which stays on screen. */
  openCheck: (check: ReviewAsked, keepResult?: boolean) => void
  /** Which video is on the stage. */
  view: StageView
  showView: (view: StageView) => void
  /** Whether the stage shows the exact pictures of the changes that wait, instead of a video. */
  changes: boolean
  showChanges: (on: boolean) => void
  /** Whether the area Cor is about the whole video, and not about the piece that is chosen. */
  wholeColour: boolean
  setWholeColour: (whole: boolean) => void
  sourceSeconds: number
  /** The pixels of the recording, as the file has them. */
  sourceSize: { width: number; height: number }
  source: SourceClock
  inspectSource: (start: number, end: number) => void
  setVersion: (version: VersionState) => void
  /** The timeline says how it does what needs no form, while there is a version that can be changed. */
  setGestures: (act: ((act: GestureAct) => void) | null) => void
}

export const DeskContext = createContext<Desk | null>(null)
export function useDesk() {
  const desk = useContext(DeskContext)
  if (!desk) throw new Error('Falta a mesa de edição em volta deste painel.')
  return desk
}
