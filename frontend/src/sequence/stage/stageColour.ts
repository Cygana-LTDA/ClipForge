/**
 * The colour of a moment of the recording on the stage: the tables that the server makes for the render, applied by the same card and the same shader as the
 * area of the colour (docs/index.html#cor-tela). What takes a while to arrive shows the last colour of the segment meanwhile.
 */
import { gradeText, partClock } from '../../color/sequenceColor'
import type { ColorCapabilities, Grade } from '../../color/sequenceColor'
import { tablesOf } from '../../color/sequenceColorApi'
import { lastOnes } from '../../color/sequenceColorLive'
import { maskAsk } from '../../color/sequenceColorMask'
import { ColorStage } from '../../color/sequenceColorStage'
import type { StageMask, StageStep, StageTable } from '../../color/sequenceColorStage'
import type { HeldColour } from '../../color/colorOnStage'
import { gradeSteps, readMask } from '../../color/sequenceColorSteps'
import { RequestError } from '../../shared/projectMedia'
import type { Recorded } from './stagePlan'
import { toneTable } from './stageTone'

type Step = StageTable | StageStep

/** The words of a colour, which is the same object while the version is. */
const texts = new WeakMap<Grade, string>()
function wordsOf(grade: Grade): string {
  const known = texts.get(grade) ?? gradeText(grade)!
  texts.set(grade, known)
  return known
}

export type ColourAddress = { path: string; revisionId: string }
export class StageColour {
  private readonly known: ColorCapabilities
  private readonly changed: () => void
  private readonly lost: () => void
  private readonly keep
  private readonly requests
  private readonly masks = lastOnes<StageMask>(16)
  private readonly made = new Map<string, Step[]>()
  private readonly asked = new Map<string, AbortController>()
  /** The ones that the server did not answer. They wait for `retry`: asked for at each drawing, they would never stop. */
  private readonly missed = new Set<string>()
  /** The ones that were made without a person who was not cut out yet. */
  private readonly uncut = new Set<string>()
  /** The last colour that was drawn for each segment. */
  private readonly last = new Map<string, Step[]>()
  private card: ColorStage | null = null
  private on: Step[] | null = null
  private readonly tones = new Map<string, StageTable>()
  address: ColourAddress
  /** Why the colour is not on the stage, or an empty text. */
  problem = ''
  /** Layers of the colour that only the render draws while the video plays. */
  hidden: string[] = []

  /** `lost`: the server did not answer. */
  constructor(address: ColourAddress, known: ColorCapabilities, changed: () => void, lost: () => void) {
    this.lost = lost
    this.address = address
    this.known = known
    this.changed = changed
    const tables = tablesOf(address.path)
    this.keep = tables.keeper()
    this.requests = tables.requests
  }

  private ask(key: string, text: string, moment: { clock: number; frame: number; moving: boolean }, segmentId: string) {
    if (this.asked.has(key) || this.missed.has(key)) return
    // A drag along a colour that moves asks for a table at each frame: the ones that nobody waits for any more are given up.
    if (this.asked.size > 5) { const [oldest, controller] = this.asked.entries().next().value!; controller.abort(); this.asked.delete(oldest) }
    const controller = new AbortController()
    this.asked.set(key, controller)
    const { path, revisionId } = this.address
    const place = `${path}/revisions/${revisionId}/segments/${segmentId}/color`
    void gradeSteps(text, moment, controller.signal, true, { known: this.known, keep: this.keep,
      maskOf: (colour, layer, frame, clock, signal) => { const { body, key } = maskAsk(colour, layer, frame, clock)!; const mask = `${place} ${key}`; return this.masks(mask, () => this.requests.ask(mask, stop => readMask(place, layer, frame, clock, body, stop), signal)) } })
      .then(({ tables, hidden, uncut }) => {
        this.made.set(key, tables)
        if (uncut) this.uncut.add(key)
        for (const old of this.made.keys()) if (this.made.size > 60) this.made.delete(old); else break
        this.problem = ''
        this.hidden = hidden
        this.changed()
      }, (reason: Error) => {
        if (controller.signal.aborted) return
        if (!(reason instanceof RequestError)) { this.missed.add(key); this.lost(); return }
        this.problem = reason.message
        this.made.set(key, [])
        this.changed()
      })
      .finally(() => { if (this.asked.get(key) === controller) this.asked.delete(key) })
  }

  /** The colours that did not come, and the ones that waited for a person to be cut out, are asked for again by the next drawing. */
  retry() {
    this.missed.clear()
    for (const key of this.uncut) this.made.delete(key)
    this.uncut.clear()
  }

  private part(grade: Grade | null | undefined, clock: number, layer: Recorded, frame: number, moving: boolean, whose: string): Step[] {
    if (!grade) return []
    const text = wordsOf(grade)
    // A colour that stands still, with masks that do too, is one for the whole segment.
    const masked = grade.layers.some(item => item.mask)
    const at = masked ? clock : partClock(grade, clock)
    const key = `${whose} ${at}${masked ? ` ${frame} ${moving}` : ''} ${text}`
    const found = this.made.get(key)
    if (found) { this.last.set(whose, found); return found }
    this.ask(key, text, { clock: at, frame, moving }, layer.segmentId)
    return this.last.get(whose) ?? []
  }

  /** The colour in the hand. It is also the last one that was drawn, so nothing blinks between letting go and the table of the saved one. */
  private inHand(steps: Step[], whose: string) { this.last.set(whose, steps); return steps }

  /**
   * What changes the colour of this moment, in the order of the render: the one of the whole sequence comes after everything of the segment. `held`: what is
   * in the hand goes in the place of the saved one.
   */
  steps(layer: Recorded, sequence: Grade | undefined, at: number, moving: boolean, held: HeldColour | null = null): Step[] {
    if (held === 'bare') return []
    const sequenceKey = `sequence ${sequence?.layers.some(item => item.mask) ? layer.segmentId : ''}`
    const segment = held?.segmentId === layer.segmentId ? this.inHand(held.steps, layer.segmentId) : this.part(layer.finish.grade, layer.clock, layer, at, moving, layer.segmentId)
    const whole = held?.segmentId === null ? this.inHand(held.steps, sequenceKey) : this.part(sequence, at, layer, at, moving, sequenceKey)
    // A new colour takes the place of the old brightness and contrast, and the version still has them while the hand holds it.
    const tone = held?.segmentId === layer.segmentId ? null : this.tone(layer)
    return !tone ? [...segment, ...whole] : whole.length ? [tone, ...segment, ...whole] : [...segment, tone]
  }

  /** The same numbers give the same table, and the card does not receive it twice. */
  private tone({ finish, clock }: Recorded): StageTable | null {
    const table = toneTable(finish, clock)
    if (!table) return null
    const key = table.values.join()
    const known = this.tones.get(key)
    if (known) return known
    if (this.tones.size > 30) this.tones.clear()
    this.tones.set(key, table)
    return table
  }

  /** Whether the exact colour of this moment has arrived. */
  get waiting() { return this.asked.size > 0 }

  /** The picture with these colours, or with the numbers of its file when there is none. It is drawn on the same canvas each time, so it has to be used before the next one. */
  paint(picture: TexImageSource, width: number, height: number, steps: Step[]): CanvasImageSource | null {
    try {
      this.card ??= new ColorStage(document.createElement('canvas'), () => { this.on = null; this.changed() })
      if (this.card.isLost) return null
      const same = this.on && this.on.length === steps.length && this.on.every((step, index) => step === steps[index])
      if (!same) { this.card.setTables(steps); this.on = steps }
      this.card.setPicture(picture, width, height)
      this.card.draw({ split: 0, clipping: false })
      return this.card.canvas
    } catch (reason) {
      this.problem = (reason as Error).message
      return null
    }
  }

  close() { for (const controller of this.asked.values()) controller.abort(); this.keep.close(); this.card?.close(); this.card = null }
}
