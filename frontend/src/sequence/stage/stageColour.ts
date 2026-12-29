/**
 * The colour of a moment of the recording on the stage: the tables that the server makes for the render, applied by the same card and the same shader as the
 * panel of the colour (docs/index.html#cor-tela). What takes a while to arrive shows the last colour of the segment meanwhile.
 */
import { gradeText, partClock } from '../../color/sequenceColor'
import type { ColorCapabilities, Grade } from '../../color/sequenceColor'
import { fetchTables } from '../../color/sequenceColorApi'
import { lastOnes, tableKeeper } from '../../color/sequenceColorLive'
import { maskAsk } from '../../color/sequenceColorMask'
import { ColorStage } from '../../color/sequenceColorStage'
import type { StageMask, StageStep, StageTable } from '../../color/sequenceColorStage'
import { gradeSteps, readMask } from '../../color/sequenceColorSteps'
import type { VideoFinish } from '../base/sequenceAssembly'
import type { Recorded } from './stagePlan'
import { valueOf } from './stageMotion.ts'

type Step = StageTable | StageStep
/** Brightness, contrast and saturation are one straight map of the three colours, so a table of two points on each side says all of it. The numbers are of the `eq` of FFmpeg, in the range of a video. */
export function toneTable(finish: VideoFinish, clock: number): StageTable | null {
  if (!['brightness', 'contrast', 'saturation'].some(name => finish.keys?.[name])) return null
  const [brightness, contrast, saturation] = ['brightness', 'contrast', 'saturation'].map(name => valueOf(finish, name, clock))
  const lift = ((contrast - 1) * -111.5 + 255 * brightness) / 219
  const values = new Float32Array(24)
  for (let corner = 0; corner < 8; corner++) {
    const color = [corner & 1, corner >> 1 & 1, corner >> 2]
    const luma = .2126 * color[0] + .7152 * color[1] + .0722 * color[2]
    color.forEach((value, index) => { values[3 * corner + index] = contrast * luma + lift + saturation * (value - luma) })
  }
  return { size: 2, values }
}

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
  private readonly keep
  private readonly masks = lastOnes<StageMask>(16)
  private readonly made = new Map<string, Step[]>()
  private readonly asked = new Map<string, AbortController>()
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

  constructor(address: ColourAddress, known: ColorCapabilities, changed: () => void) {
    this.address = address
    this.known = known
    this.changed = changed
    this.keep = tableKeeper((text, clock, signal) => fetchTables(this.address.path, text, clock, signal))
  }

  private ask(key: string, text: string, moment: { clock: number; frame: number; moving: boolean }, segmentId: string) {
    if (this.asked.has(key)) return
    // A drag along a colour that moves asks for a table at each frame: the ones that nobody waits for any more are given up.
    if (this.asked.size > 5) { const [oldest, controller] = this.asked.entries().next().value!; controller.abort(); this.asked.delete(oldest) }
    const controller = new AbortController()
    this.asked.set(key, controller)
    const { path, revisionId } = this.address
    const place = `${path}/revisions/${revisionId}/segments/${segmentId}/color`
    void gradeSteps(text, moment, controller.signal, true, { path, known: this.known, keep: this.keep,
      maskOf: (colour, layer, frame, clock, signal) => { const { body, key } = maskAsk(colour, layer, frame, clock)!; return this.masks(`${place} ${key}`, () => readMask(place, layer, frame, clock, body, signal)) } })
      .then(({ tables, hidden }) => {
        this.made.set(key, tables)
        for (const old of this.made.keys()) if (this.made.size > 60) this.made.delete(old); else break
        this.problem = ''
        this.hidden = hidden
        this.changed()
      }, (reason: Error) => { if (!controller.signal.aborted) { this.problem = reason.message; this.made.set(key, []); this.changed() } })
      .finally(() => { if (this.asked.get(key) === controller) this.asked.delete(key) })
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

  /** What changes the colour of this moment, in the order of the render: the one of the whole sequence comes after everything of the segment. */
  steps(layer: Recorded, sequence: Grade | undefined, at: number, moving: boolean): Step[] {
    const segment = this.part(layer.finish.grade, layer.clock, layer, at, moving, layer.segmentId)
    const whole = this.part(sequence, at, layer, at, moving, `sequence ${sequence?.layers.some(item => item.mask) ? layer.segmentId : ''}`)
    const tone = this.tone(layer)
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

  /** The picture with these colours. It is drawn on the same canvas each time, so it has to be used before the next one. */
  paint(picture: TexImageSource, width: number, height: number, steps: Step[]): CanvasImageSource | null {
    if (!steps.length) return null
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

  close() { for (const controller of this.asked.values()) controller.abort(); this.card?.close(); this.card = null }
}
