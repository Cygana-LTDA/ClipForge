import type { StageStep, StageTable } from './sequenceColorStage'

/**
 * What the edited video shows in the place of a saved colour: the one of a segment, or the one of the whole video for null. `bare` is no colour at all, while
 * the person holds the button for it.
 */
export type HeldColour = { segmentId: string | null; steps: (StageTable | StageStep)[] } | 'bare'

/**
 * The colour that is still in the hand, on its way to the video in the middle of the screen (docs/index.html#cor-tela). The area already asked the server
 * for its tables, and the stage draws with these same ones. It does not go through React: a drag would draw the whole of Edição again at each move.
 */
export class ColourOnStage {
  value: HeldColour | null = null
  /** How many times a person was cut out while the area was here. */
  cuts = 0
  private readonly listeners = new Set<() => void>()
  readonly subscribe = (onChange: () => void) => { this.listeners.add(onChange); return () => { this.listeners.delete(onChange) } }
  readonly put = (value: HeldColour | null) => {
    if (value === this.value) return
    this.value = value
    for (const listener of this.listeners) listener()
  }
  /** The person of a segment was cut out now: the colours that were made without them are not right any more. */
  readonly cut = () => { this.cuts++; for (const listener of this.listeners) listener() }
}
