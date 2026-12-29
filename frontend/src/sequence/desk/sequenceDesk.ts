import { createContext, useContext } from 'react'
import type { ReviewMode } from '../base/sequenceReviewApi'
import type { Area, FormOpening, GestureAct } from '../tools/tools'

/**
 * What the parts of the editing screen share. The page (src/editing/desk) lays the regions out; the sequence, which knows the version,
 * fills them through `docks`, so its state lives in one place however the screen is arranged.
 */
export type DockName = 'shelf' | 'options' | 'changes' | 'pending' | 'timeline' | 'color' | 'check' | 'review'
export type Selection = { trackId: string; itemId: string }
export type ReviewAsked = ReviewMode | 'context' | 'accounts'

/** Where the person last took the video in the version, and the moment of the recording there. */
export type Place = { segmentId: string; frame: number; seconds: number }

/** The original video on the stage: where it is now, and a way to take it elsewhere. */
export type SourceClock = {
  read: () => number; subscribe: (onChange: () => void) => () => void; seek: (seconds: number) => void
  /** The place of the version where the person last took the video: the timeline reads it with `frameOfSource`. */
  place: () => Place | null
  /** `stay`: the video already shows that moment, and only the place is another. */
  goTo: (place: Place, stay?: boolean) => void
}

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
  /** Whether the stage shows what the changes will do, instead of the original. */
  changes: boolean
  showChanges: (on: boolean) => void
  sourceSeconds: number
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
