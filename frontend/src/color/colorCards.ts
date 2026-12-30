import { ColorStage } from './sequenceColorStage'
import type { StageMask } from './sequenceColorStage'
import { lastOnes } from './sequenceColorLive'
import { both, fetchPicture, tablesOf } from './sequenceColorApi'
import { gradeSteps, readMask } from './sequenceColorSteps'
import { isOnEffect } from './sequenceColor'
import type { ColorCapabilities, Grade } from './sequenceColor'
import { maskAsk, needsServer } from './sequenceColorMask'

/** What a card shows: the two colours of the render, on their clocks. */
export type CardColours = { segment: string | null; sequence: string | null }
/** The frame of all the cards: `place` is the address of the colour of the segment, `frame` is of the sequence and `clock` of the keys of the segment. */
export type CardMoment = { place: string; frame: number; clock: number }
type Card = { canvas: HTMLCanvasElement; colours: CardColours; seen: boolean; drawn: string; failed: string; onState: (state: 'waiting' | 'ready' | 'failed') => void }

/** Wide enough for the card on a dense screen. */
const WIDE = 360

/**
 * The frame of the video in each style (docs/index.html#cor-tela). One picture of the recording serves them all: for each card the server makes the table of the
 * render, and the card of the machine applies it, as in the live preview. The halation, which no table takes, comes from the server as a picture. Only the
 * cards that are on the screen are asked for, behind what the hand asks for (ColourRequests), and what nobody waits for any more is given up.
 */
export class ColourCards {
  private readonly cards = new Map<string, Card>()
  private readonly running = new Map<string, { key: string; controller: AbortController }>()
  private readonly known: ColorCapabilities
  private readonly keep
  private readonly requests
  private readonly masks = lastOnes<StageMask>(8)
  private stage: ColorStage | null = null
  /** This browser draws no table, and the server makes every card. */
  private plain = false
  private picture: ImageBitmap | null = null
  private pictures = 0
  private asked = 0
  /** The recording could not be read: a card that comes now says so too. */
  private lost = false
  private moment: CardMoment | null = null
  private paused = true

  constructor(path: string, known: ColorCapabilities) {
    this.known = known
    const tables = tablesOf(path)
    this.keep = tables.keeper(60 * 2 ** 20, true)
    this.requests = tables.requests
  }

  /** The recording at a moment. It is copied small, because the area closes its own. */
  setPicture(image: ImageBitmap, moment: CardMoment) {
    // The same one again, as when the area comes back: every card would be made once more.
    if (this.picture && JSON.stringify(moment) === JSON.stringify(this.moment)) { this.asked++; return }
    const mine = ++this.asked
    void createImageBitmap(image, { resizeWidth: Math.min(WIDE, image.width), resizeQuality: 'high', colorSpaceConversion: 'none', premultiplyAlpha: 'none' }).then(small => {
      if (mine !== this.asked) { small.close(); return }
      this.picture?.close()
      this.picture = small
      this.pictures++
      this.moment = moment
      this.lost = false
      this.stale()
    }, () => {})
  }
  /** While the hand is on a control, or the video plays, nothing else asks the server for anything. */
  pause(on: boolean) {
    if (on === this.paused) return
    this.paused = on
    if (on) this.stop(() => true); else this.next()
  }

  put(id: string, canvas: HTMLCanvasElement, colours: CardColours, onState: Card['onState']) {
    const before = this.cards.get(id)
    this.cards.set(id, { canvas, colours, onState, seen: before?.seen ?? false, drawn: before?.canvas === canvas ? before.drawn : '', failed: before?.failed ?? '' })
    if (this.lost && !this.picture) onState('failed')
    this.stop((other, key) => other === id && key !== this.keyOf(this.cards.get(id)!))
    this.next()
  }
  see(id: string, seen: boolean) {
    const card = this.cards.get(id)
    if (!card || card.seen === seen) return
    card.seen = seen
    if (!seen) this.stop(other => other === id)
    this.next()
  }
  take(id: string) { this.stop(other => other === id); this.cards.delete(id) }
  /** The recording could not be read, and a card without a picture yet has nothing to show. */
  lose() { this.lost = true; if (!this.picture) for (const card of this.cards.values()) card.onState('failed') }
  /** Asked for once more, after a failure. */
  retry() { this.lost = false; for (const card of this.cards.values()) { card.failed = ''; if (!card.drawn) card.onState('waiting') } this.next() }
  /** The area is out of sight: the tables and the place on the graphics card go, and the pictures that are ready stay on the cards. */
  release() {
    this.pause(true)
    this.keep.clear()
    this.masks.clear()
    this.stage?.close()
    this.stage = null
  }
  close() {
    this.release()
    this.keep.close()
    this.cards.clear()
    this.asked++
    this.picture?.close()
    this.picture = null
  }

  private keyOf({ colours }: Card) { return `${this.pictures} ${JSON.stringify([this.moment, colours])}` }
  private stop(which: (id: string, key: string) => boolean) {
    for (const [id, { key, controller }] of this.running) if (which(id, key)) { controller.abort(); this.running.delete(id) }
  }
  private stale() { this.stop((id, key) => key !== this.keyOf(this.cards.get(id)!)); this.next() }

  private next() {
    if (this.paused || !this.picture || !this.moment) return
    for (const [id, card] of this.cards) {
      const key = this.keyOf(card)
      if (!card.seen || this.running.has(id) || card.drawn === key || card.failed === key) continue
      const controller = new AbortController()
      this.running.set(id, { key, controller })
      if (!card.drawn) card.onState('waiting')
      this.draw(card, controller.signal).then(() => { card.drawn = key; card.onState('ready') }, () => { if (!controller.signal.aborted) { card.failed = key; card.onState('failed') } })
        .finally(() => { if (this.running.get(id)?.controller === controller) this.running.delete(id); this.next() })
    }
  }

  private async draw({ canvas, colours }: Card, signal: AbortSignal) {
    const { place, frame, clock } = this.moment!
    const grades = [colours.segment, colours.sequence].map(text => text === null ? null : JSON.parse(text) as Grade)
    if (this.plain || grades.some(grade => grade && (isOnEffect(grade, 'halation') || needsServer(grade)))) { await this.fromServer(canvas, colours, signal); return }
    const moment = { clock, frame, moving: false }
    const tools = { known: this.known, keep: this.keep, maskOf: (colour: Grade, layer: string, at: number, of: number, stop: AbortSignal) => {
      const { body, key } = maskAsk(colour, layer, at, of)!
      const mask = `${place} ${key}`
      return this.masks(mask, () => this.requests.ask(mask, gone => readMask(place, layer, at, of, body, gone), stop, true))
    } }
    const [segment, sequence] = await Promise.all([gradeSteps(colours.segment, moment, signal, true, tools), gradeSteps(colours.sequence, { ...moment, clock: frame }, signal, true, tools)])
    signal.throwIfAborted()
    const picture = this.picture!
    try {
      this.stage ??= new ColorStage(document.createElement('canvas'), lost => { if (!lost) this.stale() })
      this.stage.setTables([...segment.tables, ...sequence.tables])
      this.stage.setPicture(picture, picture.width, picture.height)
      this.stage.draw({ split: 0, clipping: false })
    } catch {
      this.plain = true
      await this.fromServer(canvas, colours, signal)
      return
    }
    this.show(canvas, this.stage.canvas, picture)
  }

  private async fromServer(canvas: HTMLCanvasElement, { segment, sequence }: CardColours, signal: AbortSignal) {
    const { place, frame, clock } = this.moment!
    const bare = segment === null && sequence === null
    const [url, colours] = [`${place}/frame?frame=${frame}${bare ? '' : `&clock=${clock}`}`, bare ? undefined : both(segment, sequence)]
    const image = await createImageBitmap(await this.requests.ask(`${url} ${colours}`, gone => fetchPicture(url, gone, colours), signal, true), { resizeWidth: WIDE, resizeQuality: 'high' })
    if (!signal.aborted) this.show(canvas, image, image)
    image.close()
    signal.throwIfAborted()
  }

  private show(canvas: HTMLCanvasElement, image: CanvasImageSource, { width, height }: { width: number; height: number }) {
    if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height }
    canvas.getContext('2d')!.drawImage(image, 0, 0)
  }
}
