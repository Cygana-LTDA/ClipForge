import type { Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { gradeText, gradeToSave } from './sequenceColor.ts'
import type { Grade } from './sequenceColor'
import { withColours } from './sequenceColorSave.ts'
import type { ColourToSave } from './sequenceColorSave'

/** What the hand needs of the screen, as it is now. */
export type HandScreen = {
  /** Whose colour is in the area: a segment, or the whole video for null. */
  scope: string | null
  /** The colour that the version on the screen has there, and the one that the area starts from, which may have an untouched correction. */
  saved: Grade | null; start: Grade
  document: SequenceDocument; batch: Operation[]
  /** False while something on its way may change the same finishing, which goes whole in the operation: this one waits for it. */
  ready: boolean
  /** Null while something has to be read before, and then `read` reads it. */
  build: (colours: readonly ColourToSave[]) => Operation[] | null
  read: (colours: readonly ColourToSave[]) => Promise<void>
  /** Saves them as one step to undo. `document`: the version with them, or null when only the server knows it. The answer is why it was not done, or an empty text. */
  send: (steps: Operation[], document: SequenceDocument | null) => string
}
export type HandState = {
  /** What the person changed and is not in the version yet. */
  held: Grade | null
  /** Colours that were let go and wait for something of the screen to be saved. */
  waits: boolean
  /** Why the server does not take the colour that is in the area. */
  refusal: Error | null
  error: string
}

/** What is written of a colour, in the words that the picture is asked with. */
export const wordsOf = (grade: Grade) => { const written = gradeToSave(grade); return written && JSON.stringify(written) }

/**
 * The colour while the hand is on it (docs/index.html#cor-tela). The picture follows each move, and letting go saves one version: there is no button for it. A
 * colour that the server refuses is never saved: it stays in the area, with the reason, until the person changes it or gives it up.
 */
export class ColourHand {
  private state: HandState = { held: null, waits: false, refusal: null, error: '' }
  /** Whose colour is in the hand, and whether the person let go. `sent`: it was saved, and the screen does not have it yet. */
  private whose: string | null = null
  private loose = false
  /** What was let go before the hand took the control again, and is not saved yet. */
  private under: Grade | null = null
  private sending = false
  /** Whoever asked to go on does not wait for the answer of the preview. */
  private hurried = false
  private sent: SequenceDocument | null = null
  private answered: { words: string | null; refusal: Error | null } | null = null
  /** Colours of several segments that were accepted at once. */
  private readonly line: { colours: readonly ColourToSave[]; done: (problem: string) => void }[] = []
  private reading = false
  private screen: HandScreen | null = null
  private readonly listeners = new Set<() => void>()

  readonly subscribe = (onChange: () => void) => { this.listeners.add(onChange); return () => { this.listeners.delete(onChange) } }
  readonly read = () => this.state

  private put(change: Partial<HandState>) {
    this.state = { ...this.state, ...change }
    for (const listener of this.listeners) listener()
  }
  private get words() { return this.state.held && wordsOf(this.state.held) }
  private empty() { this.loose = this.hurried = false; this.under = null; this.sent = null; if (this.state.held || this.state.refusal) this.put({ held: null, refusal: null }) }

  /** The colour of now: the one in the hand, or the one of the version. */
  get now(): Grade { return this.state.held ?? this.screen!.start }

  /** The screen changed: another version, another segment, or what was waited for. */
  sync(screen: HandScreen) {
    const before = this.screen
    // What was in the hand belongs to the segment where it was made, whatever is chosen now.
    if (before && before.scope !== screen.scope) {
      this.screen = { ...screen, scope: before.scope, saved: before.saved, start: before.start }
      this.settle(true)
      this.answered = null
      this.drop()
    }
    this.screen = screen
    // Undoing goes back to a saved colour, and a refused one does not stay in front of it.
    if (this.state.refusal && this.state.held && before?.scope === screen.scope && gradeText(before.saved) !== gradeText(screen.saved)) this.empty()
    if (this.sent && screen.ready && screen.document !== this.sent) this.empty()
    this.pump()
  }

  /** `loose`: nothing holds it, as after the click of a button, so it is saved now. */
  change(next: Grade, loose: boolean) {
    this.whose = this.screen!.scope
    if (this.loose && !this.sent) this.under = this.state.held
    this.sent = null
    this.hurried = false
    this.loose = loose
    this.put({ held: next, error: '', refusal: this.answered?.refusal && this.answered.words === wordsOf(next) ? this.answered.refusal : null })
    this.pump()
  }
  /** The hand let go: of the mouse, of a key or of a field. */
  release() { if (this.state.held && !this.sent) { this.loose = true; this.pump() } }

  /** What the server says of a colour that was on the picture. Without a server nothing is said, and the strip of the changes tells what happened to the saving. */
  answer(words: string | null, refusal: Error | null) {
    this.answered = { words, refusal }
    const mine = words === (this.state.held ? this.words : this.screen && wordsOf(this.screen.start))
    if (mine && refusal !== this.state.refusal) this.put({ refusal })
    this.pump()
  }

  /** Gives up what is in the hand. */
  drop() { this.empty(); if (this.state.error) this.put({ error: '' }) }

  /** Esc while the hand holds a control: what was there before comes back. False when nothing is being held. */
  giveBack(): boolean {
    if (!this.state.held || this.loose || this.sent) return false
    const { under } = this
    if (under) { this.under = null; this.change(under, true) } else this.drop()
    return true
  }

  /**
   * Saves what is in the hand without waiting for the answer about it: the person is on the way to somewhere else, or to another change, which goes after it. A
   * refused colour is given up. False while something still waits to be saved: it stays on the screen meanwhile. `parks`: the hand is for something else now, and
   * what waits goes to the line.
   */
  settle(parks = false): boolean {
    // Saving goes by the way of every change, which asks the hand first.
    if (this.sending) return true
    this.letGo(parks)
    return !this.line.length && (!this.state.held || Boolean(this.sent))
  }
  private letGo(parks: boolean) {
    if (!this.state.held || this.sent) return
    if (this.answered?.refusal && this.answered.words === this.words) { this.empty(); return }
    this.loose = this.hurried = true
    this.pump()
    if (!parks || !this.state.held || this.sent) return
    this.line.push({ colours: [{ id: this.whose, grade: gradeToSave(this.state.held) }], done: () => {} })
    this.empty()
    this.tell()
  }

  /**
   * Undoing with a colour that could not be saved yet takes only it away: it was the last thing done. False when nothing waits, and the undo is of a version.
   */
  takeBack(): boolean {
    if (this.state.held && !this.sent) {
      if (this.settle()) return false
      const { under } = this
      this.empty()
      if (under) this.change(under, true)
      return true
    }
    const last = this.line.pop()
    last?.done('Desfeito antes de ser gravado.')
    this.tell()
    return Boolean(last)
  }

  /** Several colours in one step to undo. The answer is why they were not saved, or an empty text. */
  many(colours: readonly ColourToSave[]) {
    this.settle(true)
    return new Promise<string>(done => { this.line.push({ colours, done }); this.pump(); this.tell() })
  }

  private pump() {
    if (!this.screen) return
    // What was let go first goes first, or it would be saved over what is in the hand.
    while (this.line.length) {
      const [{ colours, done }] = this.line
      const problem = this.send(colours)
      if (problem === null) return
      this.line.shift()
      done(problem)
    }
    this.tell()
    const { screen } = this
    const { held } = this.state
    if (held && this.loose && !this.sent) {
      const { words } = this
      // A drag that came back to where it began changed nothing.
      if (this.whose === screen.scope && gradeText(gradeToSave(held)) === gradeText(screen.saved)) this.empty()
      else if (this.hurried || (this.answered?.words === words && !this.answered.refusal)) {
        const problem = this.send([{ id: this.whose, grade: gradeToSave(held) }], true)
        if (problem) { this.loose = this.hurried = false; this.put({ error: problem }) }
      }
    }
  }
  private tell() { if (this.state.waits !== this.line.length > 0) this.put({ waits: this.line.length > 0 }) }

  /** Null while it waits for something. `inHand`: it is what the hand has. */
  private send(colours: readonly ColourToSave[], inHand = false): string | null {
    const screen = this.screen!
    if (!screen.ready) return null
    if (colours.some(({ id }) => id && !screen.document.segments.some(segment => segment.id === id))) return 'Um desses trechos não está mais na montagem.'
    const steps = screen.build(colours)
    if (!steps) {
      if (!this.reading) {
        this.reading = true
        screen.read(colours).then(() => { this.reading = false; this.pump() }, (reason: Error) => {
          this.reading = false
          this.loose = this.hurried = false
          this.line.splice(0).forEach(({ done }) => done(reason.message))
          this.put({ error: reason.message, waits: false })
        })
      }
      return null
    }
    const document = withColours(screen.document, steps, screen.batch)
    this.sending = true
    let problem
    try { problem = screen.send(steps, document) } finally { this.sending = false }
    if (problem) return problem
    // The next one of the line may go before the screen is drawn again, and goes over this one.
    const own = colours.find(({ id }) => id === screen.scope)
    this.screen = { ...screen, ...(own && { saved: own.grade, start: own.grade ?? screen.start }), ...(document && { document }) }
    if (inHand) { if (document) this.empty(); else this.sent = screen.document }
    return ''
  }
}
