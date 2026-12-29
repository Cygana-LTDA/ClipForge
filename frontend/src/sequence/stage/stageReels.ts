/**
 * The players behind the stage. A cut is only smooth when what comes after it is already running, so a file plays in several hidden elements at once: one for
 * each stretch that is seen or heard now, and one that starts a little before its cut, in silence, to be on time when the cut arrives.
 */

/** A stretch of a file on the clock of the sequence: at `at` seconds of the sequence it is `at + shift` in the file. Two pieces with the same shift are one run of the recording. */
export type Need = { key: string; shift: number; from: number; to: number }
export const needKey = (shift: number) => String(Math.round(shift * 1000))
/** What goes on from one piece to the next, or comes back soon after a hole, is one run: the element just keeps going, in silence through the hole. */
export function joined(needs: Need[], hole = 3): Need[] {
  const runs: Need[] = []
  for (const need of [...needs].sort((a, b) => a.from - b.from)) {
    const same = runs.findLast(run => run.key === need.key)
    if (same && need.from <= same.to + hole) same.to = Math.max(same.to, need.to)
    else runs.push({ ...need })
  }
  return runs
}

type Element = HTMLVideoElement | HTMLAudioElement
export type Reel = {
  element: Element; key: string; shift: number
  /** The place asked for while another one was still on its way. */
  next: number | null
  /** How late it runs, in seconds, over the last drawings: one reading alone is wrong by a whole block of sound. `chasing`: it is being brought back. */
  late: number
  chasing: boolean
  /** The left and the right volume, once there is sound. */
  sides?: [GainNode, GainNode]
  used: number
}

/** How long before a cut the next stretch opens, and how long it runs in silence, in seconds. */
const opening = 2.5, running = .45
/** Farther from its place than this, a reel jumps. Nearer, it walks a little faster or slower, which nobody hears. */
const jump = .3
const most = 7
/** The picture that an element gives is the one before the moment that it says, and its sound takes as long to come out. */
const shown = .02

export class Reels {
  private readonly reels: Reel[] = []
  private readonly make: () => Element
  private readonly changed: () => void
  private context: AudioContext | null = null
  private out: AudioNode | null = null
  private turn = 0
  /** A file of one channel goes to both sides 3 dB lower, as in the render. Only its sound says that it is one. */
  private level = 1
  private ears: [AnalyserNode, AnalyserNode] | null = null

  constructor(make: () => Element, changed: () => void) {
    this.make = make
    this.changed = changed
  }

  /** From here on the elements sound through this, each with its own volume. */
  listen(context: AudioContext, out: AudioNode) {
    this.context = context
    this.out = out
    for (const reel of this.reels) this.wire(reel)
  }

  private wire(reel: Reel) {
    if (!this.context || !this.out || reel.sides) return
    const context = this.context
    const [stereo, split, merge] = [context.createGain(), context.createChannelSplitter(2), context.createChannelMerger(2)]
    stereo.channelCount = 2
    stereo.channelCountMode = 'explicit'
    const sides: [GainNode, GainNode] = [context.createGain(), context.createGain()]
    const source = context.createMediaElementSource(reel.element)
    source.connect(stereo).connect(split)
    if (this.level === 1 && !this.ears) {
      const [apart, ears] = [context.createChannelSplitter(2), [context.createAnalyser(), context.createAnalyser()] as [AnalyserNode, AnalyserNode]]
      source.connect(apart)
      ears.forEach((ear, index) => { ear.fftSize = 256; apart.connect(ear, index) })
      this.ears = ears
    }
    sides.forEach((side, index) => { side.gain.value = 0; split.connect(side, index); side.connect(merge, 0, index) })
    merge.connect(this.out)
    reel.sides = sides
    // The volume is the one of the nodes from now on.
    reel.element.muted = false
  }

  private open(need: Need): Reel {
    this.turn++
    const own = this.reels.find(reel => reel.key === need.key)
    if (own) { own.used = this.turn; return own }
    const idle = this.reels.filter(reel => !this.wanted.has(reel.key)).sort((a, b) => a.used - b.used)[0]
    const reel = idle && (this.reels.length >= 3 || idle.key === '') ? idle : this.reels.length < most ? this.add() : idle ?? this.reels[0]
    reel.element.pause()
    reel.key = need.key
    reel.shift = need.shift
    reel.next = null
    reel.used = this.turn
    return reel
  }
  private wanted = new Set<string>()

  private add(): Reel {
    const element = this.make()
    element.muted = true
    element.preload = 'auto'
    const reel: Reel = { element, key: '', shift: 0, next: null, late: 0, chasing: false, used: 0 }
    element.addEventListener('seeked', () => {
      if (reel.next !== null) { const to = reel.next; reel.next = null; element.currentTime = to }
      else this.changed()
    })
    element.addEventListener('loadeddata', this.changed)
    this.reels.push(reel)
    this.wire(reel)
    return reel
  }

  /** The reel of a stretch, when it is ready to be seen. */
  find(shift: number): Reel | undefined { return this.reels.find(reel => reel.key === needKey(shift)) }

  private seek(reel: Reel, to: number) {
    const { element } = reel
    const place = Math.max(0, to)
    // While it goes to one place, only the newest of the others is kept: dragging the line would otherwise queue all of them.
    if (element.seeking) { reel.next = place; return }
    reel.next = null
    if (Math.abs(element.currentTime - place) > 1e-4) element.currentTime = place
  }

  /** Standing still: each stretch at exactly this moment. */
  hold(needs: Need[], at: number) {
    this.wanted = new Set(needs.map(need => need.key))
    for (const need of needs) {
      const reel = this.open(need)
      reel.element.pause()
      reel.element.playbackRate = 1
      // A thousandth inside the frame: the browser rounds the time of the file down.
      this.seek(reel, at + need.shift + .001)
    }
    for (const reel of this.reels) if (!this.wanted.has(reel.key)) reel.element.pause()
  }

  /** Whether what is needed at this moment can already be drawn. */
  ready(needs: Need[], at: number) {
    return needs.filter(need => need.from <= at && need.to > at).every(need => { const reel = this.reels.find(own => own.key === need.key); return reel && !reel.element.seeking && reel.next === null && reel.element.readyState >= 2 })
  }

  /** Playing: what is on now follows the clock, and what comes next gets ready. `speed` is how fast the clock walks. */
  follow(needs: Need[], at: number, speed = 1) {
    const near = needs.filter(need => need.to > at && need.from - opening * speed <= at).sort((a, b) => a.from - b.from).slice(0, most)
    this.wanted = new Set(near.map(need => need.key))
    for (const [index, need] of near.entries()) {
      // The same run may come back later, and it has one element.
      if (near.findIndex(other => other.key === need.key) < index) continue
      const reel = this.open(need)
      const { element } = reel
      const [want, first] = [at + need.shift + shown * speed, need.from + need.shift]
      const lead = Math.min(running * speed, first)
      if (at < need.from - lead) { element.pause(); this.seek(reel, first - lead); continue }
      if (element.seeking) continue
      const late = want - element.currentTime
      if (Math.abs(late) > jump * speed) { this.seek(reel, want + (element.paused ? 0 : .05)); reel.late = 0; continue }
      if (element.paused) { element.playbackRate = speed; reel.late = 0; reel.chasing = false; void element.play().catch(() => undefined); continue }
      // Before its cut nobody hears it, and it may hurry. After it, it is left alone until it is a whole frame away, because each change of pace is a small wound in the sound.
      const early = at < need.from
      reel.late = early ? late : reel.late + (late - reel.late) * .1
      const away = Math.abs(reel.late)
      reel.chasing = away > (reel.chasing ? .006 : early ? .012 : .034)
      const most = early ? .5 : .04
      const rate = speed * (reel.chasing ? 1 + Math.max(-most, Math.min(most, reel.late * 2.5)) : 1)
      // Tiny differences are not worth another change.
      if (Math.abs(element.playbackRate - rate) > (reel.chasing ? .01 : 0) * speed) element.playbackRate = rate
    }
    for (const reel of this.reels) if (!this.wanted.has(reel.key) && !reel.element.paused) reel.element.pause()
  }

  /** The volume of each stretch a little ahead, by its key. The others are silent. */
  loud(volumes: ReadonlyMap<string, { left: number; right: number }>) {
    if (!this.context) return
    this.count()
    const now = this.context.currentTime
    for (const { key, sides } of this.reels) {
      const volume = volumes.get(key)
      sides?.forEach(({ gain }, index) => {
        const to = volume ? this.level * (index ? volume.right : volume.left) : 0
        gain.cancelScheduledValues(now)
        gain.setValueAtTime(gain.value, now)
        gain.linearRampToValueAtTime(to, now + .016)
      })
    }
  }

  private count() {
    if (!this.ears) return
    const [left, right] = this.ears.map(ear => { const wave = new Float32Array(ear.fftSize); ear.getFloatTimeDomainData(wave); return wave.some(value => Math.abs(value) > 1e-4) })
    if (!left && !right) return
    this.ears = null
    if (!right) this.level = Math.SQRT1_2
  }

  /** How far what is on now has already gone past this moment, in seconds, or null while nothing has moved. */
  gone(needs: Need[], at: number): number | null {
    const past = needs.filter(need => need.from <= at && need.to > at).flatMap(need => { const reel = this.reels.find(own => own.key === need.key); return reel ? [reel.element.currentTime - at - need.shift] : [] })
    return past.length ? Math.max(...past) > .004 ? Math.max(...past) : null : 0
  }

  /** What failed, or is still waiting for the server, is asked for again. What is needed goes to its place in the next drawing. */
  revive() { for (const reel of this.reels) if (reel.element.error || reel.element.seeking || reel.element.readyState < 2) { reel.next = null; reel.element.load() } }

  pause() { for (const { element } of this.reels) element.pause() }

  close() {
    for (const { element } of this.reels) { element.pause(); element.removeAttribute('src'); element.load() }
    this.reels.length = 0
  }
}
