/**
 * Plays the edited video on the page (docs/index.html#palco-editado): it reads the version, asks the files for what it says and draws the result at each
 * frame, without any render. Nothing here writes to the version.
 */
import type { ColorCapabilities } from '../../color/sequenceColor'
import type { ColourOnStage } from '../../color/colorOnStage'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import type { FrameFormat } from '../../shared/frameFormats'
import { API } from '../../shared/projectMedia'
import type { FinishCapabilities, SequenceDocument } from '../base/sequenceAssembly'
import { opaquePicture } from './opaquePicture'
import { StageColour } from './stageColour'
import type { ColourAddress } from './stageColour'
import { Film } from './stageFilms'
import { measureLetters, StagePainter } from './stagePainter'
import type { Drawn, Picture } from './stagePainter'
import { coversAll, layersAt, shapeOfRecording, storedSize, throughShader } from './stagePlan'
import type { CutEdits, Recorded, StageLayer } from './stagePlan'
import { Comeback, reach } from './stageReach'
import { joined, needKey, Reels } from './stageReels'
import type { Need } from './stageReels'
import { heardAt, musicGain, musicPlace, speechUnder } from './stageSound'
import type { Speech } from './stageSound'
import { textAt } from './stageText'

export type StageWord = { startSeconds: number; endSeconds: number }
export type StageVersion = {
  document: SequenceDocument; format: FrameFormat; edits: CutEdits
  /** The pixels of the recording, as the file has them. */
  recording: { width: number; height: number }
  /** The recording says that it is HDR. The browser would show it as such, and the render uses its numbers as they are until someone converts it. */
  hdr: boolean
  presets: FinishCapabilities['textPresets']; colours?: ColorCapabilities; address: ColourAddress
  music: MusicAsset | null; words: ReadonlyMap<string, StageWord[]>
}
/**
 * `slow`: the files are still arriving, and the video waits for them. `away`: the server did not answer, and what is missing comes when it does.
 * `lost`: animations, `broken`: images over the video and the music, that this browser does not open. `mixed`: images whose see-through parts are not as in the render.
 */
export type StageState = { frame: number; playing: boolean; slow: boolean; colour: string; hidden: string[]; unreadable: boolean; away: boolean; lost: string[]; broken: string[]; mixed: string[] }
export const nothingYet: StageState = { frame: 0, playing: false, slow: false, colour: '', hidden: [], unreadable: false, away: false, lost: [], broken: [], mixed: [] }
/** The music among the files that are not opened, which are known by the asset. */
export const songFile = 'song'

const root = (projectId: string) => `${API}/projects/${projectId}`
/**
 * The stage reads the picture, not only shows it, so it asks for its files with permission from the server. The rest of the app asks for the same ones
 * without it, and the browser would hand the stage that copy, kept without the permission, and refuse it. An address of its own keeps them apart.
 */
const readable = (url: string) => `${url}?stage`

export class StagePlayer {
  private version: StageVersion | null = null
  private readonly painter: StagePainter
  private readonly changed: () => void
  private readonly canvas: HTMLCanvasElement
  private recording: Reels | null = null
  private song: Reels | null = null
  private readonly covers = new Map<string, Reels>()
  /** `drawn`: the picture as it goes to the stage, once it arrived. */
  private readonly images = new Map<string, { image: HTMLImageElement; drawn: CanvasImageSource | null }>()
  private readonly films = new Map<string, Film>()
  private colour: StageColour | null = null
  private hand: ColourOnStage | null = null
  /** The last pictures of the segments that end in a transition, kept while the next one passes over them. */
  private readonly lasts = new Map<string, ImageBitmap>()
  private context: AudioContext | null = null
  private speech: Speech[] = []
  private needs: { recording: Need[]; song: Need[]; covers: Map<string, Need[]> } = { recording: [], song: [], covers: new Map() }
  private drawing = 0
  private repaint = 0
  /** The clock while it plays: at `began`, in ms of the page, the video was at `from`, in seconds. */
  private began = 0
  private from = 0
  private pressed = 0
  private seconds = 0
  /** Server stills of a recording that this browser cannot open, by frame. */
  private still: { at: string; image: HTMLImageElement } | null = null
  /** How fast the clock walks: 1, unless a proof runs faster. */
  speed = 1
  state = nothingYet
  private readonly comeback = new Comeback(async () => !this.version || await reach(this.recordingFile()) !== 'away', () => this.retry())

  constructor(canvas: HTMLCanvasElement, screen: { width: number; height: number }, changed: () => void) {
    this.canvas = canvas
    this.painter = new StagePainter(canvas, screen)
    this.changed = changed
  }

  get last() { return Math.max(0, (this.version?.document.durationFrames ?? 1) - 1) }

  /** Another version, or the same with a control in the middle of its way. What is on the screen changes at once. */
  show(version: StageVersion) {
    const before = this.version
    this.version = version
    const { document } = version
    if (before?.document.source.projectId !== document.source.projectId) { this.recording?.close(); this.recording = null }
    if (version.colours && !this.colour) this.colour = new StageColour(version.address, version.colours, this.again, this.lose)
    if (this.colour) this.colour.address = version.address
    if (before?.music?.id !== version.music?.id) { this.song?.close(); this.song = null }
    if (before?.document !== document || before.words !== version.words) this.speech = speechUnder(document, id => version.words.get(id) ?? [])
    if (before?.document !== document || before.music !== version.music) this.needs = this.plan(version)
    this.forget(document)
    if (this.state.frame > this.last) { this.seconds = this.last / 30; this.from = this.seconds; this.began = performance.now() }
    this.again()
    this.tell({ frame: Math.min(this.state.frame, this.last) })
  }

  /** What is not in the version any more leaves the memory. */
  private forget(document: SequenceDocument) {
    const covers = new Set(document.broll?.items.map(item => item.asset.id))
    for (const [id, reels] of this.covers) if (!covers.has(id)) { reels.close(); this.covers.delete(id) }
    for (const id of this.images.keys()) if (!covers.has(id)) this.images.delete(id)
    const films = new Set(document.graphics?.items.map(item => item.overlay.renderJobId))
    for (const [id, film] of this.films) if (!films.has(id)) { film.close(); this.films.delete(id) }
  }

  private plan({ document, music }: StageVersion): StagePlayer['needs'] {
    const recording: Need[] = []
    const samples = document.audioSampleRate / 30
    for (const track of document.tracks) for (const item of track.items) {
      if (!item.source || (track.kind !== 'video' && track.kind !== 'audio')) continue
      const unit = track.kind === 'audio' ? samples : 1
      const base = document.source.streams.find(stream => stream.index === item.source!.streamIndex)?.timeBase
      if (!base) continue
      const [from, to] = [item.start / unit / 30, item.end / unit / 30]
      const shift = item.source.startPts * base.numerator / base.denominator - from
      recording.push({ key: needKey(shift), shift, from, to })
    }
    const covers = new Map<string, Need[]>()
    for (const { asset, startFrame, endFrame } of document.broll?.items ?? []) {
      if (asset.media.extension !== 'mp4') continue
      const shift = -startFrame / 30
      covers.set(asset.id, [...covers.get(asset.id) ?? [], { key: needKey(shift), shift, from: startFrame / 30, to: endFrame / 30 }])
    }
    const song: Need[] = []
    const bed = document.assembly?.music
    if (bed && music) {
      const [start, end, whole] = [bed.startFrame / 30, bed.endFrame / 30, music.media.samples / 48_000]
      const period = whole - bed.fromSeconds
      // Each turn of a song that repeats is a run of its own: the next one is already running when this one ends.
      for (let turn = 0; period > .5 && start + turn * period < end && (bed.loop || !turn); turn++) {
        const from = start + turn * period
        song.push({ key: needKey(bed.fromSeconds - from), shift: bed.fromSeconds - from, from, to: Math.min(end, from + period) })
      }
    }
    return { recording: joined(recording), song, covers }
  }

  private readonly again = () => {
    if (this.repaint || this.state.playing) return
    this.repaint = requestAnimationFrame(() => { this.repaint = 0; if (!this.state.playing) this.stand() })
  }

  private tell(news: Partial<StageState>) {
    const next = { ...this.state, ...news }
    if ((Object.keys(next) as (keyof StageState)[]).every(key => String(next[key]) === String(this.state[key]))) return
    this.state = next
    this.changed()
  }

  // ---- The files ----

  private recordingFile() { return readable(`${root(this.version!.document.source.projectId)}/video`) }

  /** The server did not answer. What did not come is asked for again when it does. */
  readonly lose = () => { if (this.version) { this.tell({ away: true }); this.comeback.lose() } }

  /** An element goes on trying for a long time before it says that there was no answer. */
  private doubt: ReturnType<typeof setTimeout> | undefined
  private wonder() {
    this.doubt ??= setTimeout(async () => {
      this.doubt = undefined
      if (this.waits() && this.version && await reach(this.recordingFile()) === 'away') this.lose()
    }, 2000)
  }
  /** Whether what is on the screen is not yet the picture of this moment. */
  private waits() { return !this.state.away && (this.state.slow || this.canvas.dataset.frame !== String(this.state.frame)) }

  /** Everything that did not arrive is asked for once more. */
  retry() {
    this.comeback.stop()
    this.tell({ away: false })
    for (const reels of [this.recording, this.song, ...this.covers.values()]) reels?.revive()
    for (const [id, { image }] of this.images) if (image.complete && !image.naturalWidth) this.images.delete(id)
    for (const [id, film] of this.films) if (film.away) { film.close(); this.films.delete(id) }
    if (this.still?.image.complete && !this.still.image.naturalWidth) this.still = null
    this.colour?.retry()
    this.again()
  }

  /** A file did not open: either the server is away, or this browser does not know how. `what`: the recording, or the name of the file in `broken`. */
  private async failed(url: string, what: string | null) {
    const found = await reach(readable(url))
    if (!this.version) return
    if (found === 'away') { this.lose(); return }
    if (what === null) this.tell({ unreadable: true })
    else if (!this.state.broken.includes(what)) this.tell({ broken: [...this.state.broken, what] })
    this.again()
  }

  private reels(kind: 'recording' | 'song', url: string, tag: 'video' | 'audio'): Reels {
    const known = this[kind]
    if (known) return known
    const made = this.film(url, tag, kind === 'song' ? songFile : null)
    this[kind] = made
    return made
  }
  private film(url: string, tag: 'video' | 'audio', what: string | null): Reels {
    const made = new Reels(() => {
      const element = document.createElement(tag)
      // Without this the picture could be drawn but not coloured, and the sound could not have a volume of its own.
      element.crossOrigin = 'anonymous'
      element.src = readable(url)
      element.addEventListener('error', () => { if (element.error && element.error.code !== MediaError.MEDIA_ERR_ABORTED && element.hasAttribute('src')) void this.failed(url, what) })
      return element
    }, this.again)
    if (this.context) made.listen(this.context, this.context.destination)
    return made
  }
  private files() {
    const { document, music } = this.version!
    const sequence = `${root(document.source.projectId)}/sequence`
    return {
      recording: this.reels('recording', `${root(document.source.projectId)}/video`, 'video'),
      song: music && this.needs.song.length && !this.state.broken.includes(songFile) ? this.reels('song', `${sequence}/music-assets/${music.id}/content`, 'audio') : null,
      covers: [...this.needs.covers].filter(([id]) => !this.state.broken.includes(id)).map(([id, needs]) => {
        if (!this.covers.has(id)) this.covers.set(id, this.film(`${sequence}/broll-assets/${id}/content`, 'video', id))
        return { reels: this.covers.get(id)!, needs }
      }),
    }
  }

  /** The place on the screen has another size. */
  redraw() { this.again() }
  /** The colour that a hand is changing goes over the one of the version. */
  follow(hand: ColourOnStage) {
    this.hand = hand
    let { cuts } = hand
    return hand.subscribe(() => {
      if (hand.cuts !== cuts) { ({ cuts } = hand); this.colour?.retry() }
      this.again()
    })
  }

  // ---- Moving ----

  /** `of`: a version that comes in the next drawing, and may be longer than this one. */
  seek(frame: number, of?: SequenceDocument) {
    const to = Math.min(of ? of.durationFrames - 1 : this.last, Math.max(0, Math.round(frame)))
    this.seconds = this.from = to / 30
    this.began = performance.now()
    this.tell({ frame: to })
    this.again()
  }

  async play() {
    if (this.state.playing || !this.version) return
    if (this.state.frame >= this.last) this.seek(0)
    if (!this.context) {
      this.context = new AudioContext({ latencyHint: 'interactive' })
      for (const reels of [this.recording, this.song, ...this.covers.values()]) reels?.listen(this.context, this.context.destination)
    }
    void this.context.resume()
    this.tell({ playing: true })
    this.seconds = this.from = this.state.frame / 30
    // The clock only starts when the first pictures are there.
    this.began = this.pressed = 0
    this.step()
  }

  pause() {
    if (!this.state.playing) return
    cancelAnimationFrame(this.drawing)
    for (const reels of [this.recording, this.song, ...this.covers.values()]) { reels?.loud(new Map()); reels?.pause() }
    this.seconds = this.from = this.state.frame / 30
    this.tell({ playing: false, slow: false })
    this.again()
  }

  private readonly step = () => {
    this.drawing = requestAnimationFrame(this.step)
    const { version } = this
    if (!version) return
    const now = performance.now()
    const files = this.files()
    if (!this.began) {
      if (!this.pressed) {
        files.recording.hold(this.now(this.needs.recording, this.from), this.from)
        files.song?.hold(this.now(this.needs.song, this.from), this.from)
        for (const { reels, needs } of files.covers) reels.hold(this.now(needs, this.from), this.from)
        const ready = files.recording.ready(this.needs.recording, this.from) && files.covers.every(({ reels, needs }) => reels.ready(needs, this.from))
        if (!this.state.unreadable && !ready) { this.tell({ slow: true }); this.wonder(); return }
        this.pressed = now
      }
      files.recording.follow(this.needs.recording, this.from, this.speed)
      // An element takes a moment to start, and the clock starts with it.
      const gone = files.recording.gone(this.needs.recording, this.from)
      if (gone === null && now - this.pressed < 700 && !this.state.unreadable) return
      this.began = now - (gone ?? 0) * 1000 / this.speed
      this.pressed = 0
    }
    this.seconds = this.from + (now - this.began) / 1000 * this.speed
    const frame = Math.floor(this.seconds * 30 + 1e-6)
    if (frame > this.last) {
      this.seconds = this.last / 30
      this.tell({ frame: this.last })
      this.pause()
      return
    }
    const run = (reels: Reels, needs: Need[]) => reels.follow(needs, this.seconds, this.speed)
    run(files.recording, this.needs.recording)
    if (files.song) run(files.song, this.needs.song)
    for (const { reels, needs } of files.covers) run(reels, needs)
    // A slow disk stops the clock instead of showing the pictures of another time.
    if (!this.state.unreadable && now - this.began > 500 && !this.running(files.recording)) { this.from = this.seconds; this.began = this.pressed = 0; return }
    this.sound(files.recording, files.song)
    if (frame !== this.state.frame || this.state.slow) this.draw(frame, true)
    this.tell({ frame, slow: false, colour: this.colour?.problem ?? '', hidden: this.colour?.hidden ?? [] })
  }
  private now(needs: Need[], at: number) { return needs.filter(need => need.from <= at + 1e-6 && need.to > at + 1e-6) }
  private stalled = 0
  /** Whether what is on now has a picture. A moment without one, as when a cut comes, is not a wait. */
  private running(reels: Reels) {
    const fine = this.now(this.needs.recording, this.seconds).every(need => (reels.find(need.shift)?.element.readyState ?? 0) >= 2)
    this.stalled = fine ? 0 : this.stalled || performance.now()
    return fine || performance.now() - this.stalled < 400
  }

  private sound(recording: Reels, song: Reels | null) {
    const { document, edits, music } = this.version!
    // The volume walks to where it will be at the next drawing, so that no step of it is heard.
    const soon = this.seconds + .016
    const volumes = new Map<string, { left: number; right: number }>()
    for (const { seconds, left, right } of heardAt(document, soon * 30, edits)) {
      const key = needKey(seconds - soon)
      const other = volumes.get(key)
      volumes.set(key, { left: left + (other?.left ?? 0), right: right + (other?.right ?? 0) })
    }
    recording.loud(volumes)
    const bed = document.assembly?.music
    if (!song || !bed || !music) return
    const whole = music.media.samples / 48_000
    const gain = musicGain(bed, whole, this.speech, soon)
    song.loud(new Map([[needKey(musicPlace(bed, whole, soon) - soon), { left: gain, right: gain }]]))
  }

  // ---- Drawing ----

  private stand() {
    if (!this.version) return
    const at = this.state.frame / 30
    const files = this.files()
    const { frame } = this.state
    const layers = this.layers(frame)
    const stills = layers.flatMap(layer => layer.kind === 'recorded' ? [{ key: needKey(layer.seconds - at), shift: layer.seconds - at, from: at, to: at + 1 }] : [])
    files.recording.hold(stills, at)
    files.song?.pause()
    for (const { reels, needs } of files.covers) reels.hold(this.now(needs, at), at)
    this.draw(frame, false)
    if (this.waits()) this.wonder()
    this.tell({ colour: this.colour?.problem ?? '', hidden: this.colour?.hidden ?? [] })
  }

  private layers(frame: number): StageLayer[] {
    const { document, edits, format } = this.version!
    const layers = layersAt(document, frame, edits, format)
    // What a picture covers whole is not drawn, nor asked for.
    return layers.slice(Math.max(0, layers.findLastIndex(coversAll)))
  }

  private draw(frame: number, playing: boolean) {
    const { document, format, edits, presets } = this.version!
    this.painter.resize(Math.min(1, (this.canvas.clientWidth || format.width / 3) * (window.devicePixelRatio || 1) / format.width))
    const drawn: Drawn[] = []
    this.copied = 0
    for (const layer of this.layers(frame)) {
      if (layer.kind === 'plate') drawn.push(layer)
      else if (layer.kind === 'graphics') {
        const id = layer.item.overlay.renderJobId
        if (!this.films.has(id)) this.films.set(id, new Film(readable(`${API}/animation/renders/${id}/video`), this.again, this.lose))
        const film = this.films.get(id)!
        const image = film.at(layer.frame, playing)
        if (image) drawn.push({ kind: 'whole', opacity: layer.opacity, picture: { source: image, size: image } })
      } else if (layer.kind === 'broll') {
        const picture = this.covering(layer.item.asset, layer.item.startFrame)
        if (picture) drawn.push({ kind: 'cover', picture, fit: layer.item.picture?.fit, background: layer.item.picture?.background })
      } else {
        const picture = this.recorded(layer, frame, playing)
        // The colour is drawn on one canvas for all of them, so each picture goes to the stage before the next one is coloured.
        if (picture) { drawn.push({ kind: 'recorded', picture, finish: layer.finish, clock: layer.clock, opacity: layer.opacity, shift: layer.shift }) } else if (!playing && !this.state.unreadable) return
      }
    }
    const lost = [...this.films].flatMap(([id, film]) => film.failed ? [id] : [])
    if (String(lost) !== String(this.state.lost)) this.tell({ lost })
    this.painter.paint(drawn, textAt(document, frame, edits, { format, presets }, measureLetters))
    this.canvas.dataset.frame = String(frame)
  }

  private covering(asset: { id: string; media: { extension: string } }, startFrame: number): Picture | null {
    if (asset.media.extension === 'mp4') {
      const element = this.covers.get(asset.id)?.find(-startFrame / 30)?.element as HTMLVideoElement | undefined
      return element && element.readyState >= 2 ? { source: element, size: { width: element.videoWidth, height: element.videoHeight } } : null
    }
    const known = this.images.get(asset.id)
    if (known) return known.drawn && { source: known.drawn, size: { width: known.image.naturalWidth, height: known.image.naturalHeight }, clear: known.drawn === known.image ? undefined : known.image }
    const image = new Image()
    const url = `${root(this.version!.document.source.projectId)}/sequence/broll-assets/${asset.id}/content`
    const entry = { image, drawn: null as CanvasImageSource | null }
    this.images.set(asset.id, entry)
    image.crossOrigin = 'anonymous'
    image.onload = () => {
      // A photo has nothing to see through.
      const opaque = asset.media.extension === 'jpg' ? image : opaquePicture(image)
      if (!opaque && !this.state.mixed.includes(asset.id)) this.tell({ mixed: [...this.state.mixed, asset.id] })
      entry.drawn = opaque ?? image
      this.again()
    }
    image.onerror = () => void this.failed(url, asset.id)
    image.src = readable(url)
    return null
  }

  /** The coloured pictures of one drawing. */
  private readonly copies: CanvasRenderingContext2D[] = []
  private copied = 0
  private recorded(layer: Recorded, frame: number, playing: boolean): Picture | null {
    let source: CanvasImageSource & TexImageSource, size: { width: number; height: number }
    // A video goes to the colour with the pixels of the file. On a canvas of another size one of them would be doubled, in the middle of the picture.
    let pixels: { width: number; height: number } | undefined
    const lastKey = `${layer.itemId} ${layer.seconds.toFixed(3)}`
    const kept = playing && layer.still ? this.lasts.get(lastKey) : undefined
    if (kept) { source = kept; size = kept }
    else if (this.state.unreadable) {
      const image = this.fromServer(layer.seconds)
      if (!image) return null
      source = image; size = { width: image.naturalWidth, height: image.naturalHeight }
    } else {
      const element = this.recording?.find(layer.seconds - frame / 30)?.element as HTMLVideoElement | undefined
      if (!element || element.readyState < 2 || (!playing && element.seeking)) return null
      source = element; size = { width: element.videoWidth, height: element.videoHeight }
      pixels = storedSize(this.version!.recording, size)
      if (playing) this.keep(layer, frame, element)
      else if (layer.still && !this.lasts.has(lastKey)) this.store(lastKey, element)
    }
    const shape = shapeOfRecording(this.version!.document, this.version!.recording, size)
    const steps = this.colour?.steps(layer, this.version!.document.assembly?.grade, frame, playing, this.hand?.value) ?? []
    if (!throughShader(steps.length, this.version!.hdr, Boolean(pixels)) || !this.colour) return { source, size, shape }
    const { width, height } = pixels ?? size
    const coloured = this.colour.paint(source, width, height, steps)
    if (!coloured) return { source, size, shape }
    // The canvas of the colour is one, and there may be another picture to colour in this same frame.
    const copy = this.copies[this.copied++] ??= document.createElement('canvas').getContext('2d')!
    if (copy.canvas.width !== width || copy.canvas.height !== height) { copy.canvas.width = width; copy.canvas.height = height }
    copy.drawImage(coloured, 0, 0)
    return { source: copy.canvas, size: { width, height }, shape }
  }

  /** The end of a segment stays for the transition that comes over it: by then its element is already somewhere else. */
  private keep(layer: Recorded, frame: number, element: HTMLVideoElement) {
    const { document } = this.version!
    const track = document.tracks.find(candidate => candidate.items.some(item => item.id === layer.itemId))!
    const item = track.items.find(candidate => candidate.id === layer.itemId)!
    if (item.end - frame > 2) return
    const next = track.items.find(candidate => candidate.start === item.end)
    if (!document.assembly?.segments.find(entry => entry.input.id === next?.segmentId)?.videoFinish?.settings.transition) return
    const key = `${item.id} ${(layer.seconds + (item.end - 1 - frame) / 30).toFixed(3)}`
    this.store(key, element)
  }
  private store(key: string, element: HTMLVideoElement) {
    void createImageBitmap(element, this.version?.hdr ? { colorSpaceConversion: 'none' } : undefined).then(image => {
      this.lasts.get(key)?.close()
      this.lasts.set(key, image)
      for (const [old, bitmap] of this.lasts) if (this.lasts.size > 3) { bitmap.close(); this.lasts.delete(old) } else break
    }).catch(() => undefined)
  }

  private fromServer(seconds: number): HTMLImageElement | null {
    const at = seconds.toFixed(3)
    if (this.still?.at !== at && (this.still?.image.complete ?? true)) {
      const image = new Image()
      image.crossOrigin = 'anonymous'
      image.onload = this.again
      image.onerror = this.lose
      image.src = `${root(this.version!.document.source.projectId)}/source-frame?seconds=${at}&stage`
      this.still = { at, image }
    }
    return this.still?.image.naturalWidth ? this.still.image : null
  }

  close() {
    this.comeback.stop()
    clearTimeout(this.doubt)
    cancelAnimationFrame(this.drawing)
    cancelAnimationFrame(this.repaint)
    for (const reels of [this.recording, this.song, ...this.covers.values()]) reels?.close()
    for (const film of this.films.values()) film.close()
    for (const image of this.lasts.values()) image.close()
    this.colour?.close()
    void this.context?.close()
    this.version = null
  }
}
