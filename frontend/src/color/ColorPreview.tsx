import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import DragHandle from '../shared/DragHandle'
import ColorScopes from './ColorScopes'
import type { ScopePicture } from './ColorScopes'
import { API, isRefusal } from '../shared/projectMedia'
import { both, fetchPicture, isUncut, reasonOf, tablesOf } from './sequenceColorApi'
import { latestOnly } from '../shared/latestOnly'
import { draftFirst, lastOnes } from './sequenceColorLive'
import { gradeSteps, readMask } from './sequenceColorSteps'
import { maskAsk, needsServer, usesPerson, withoutPerson } from './sequenceColorMask'
import type { Size } from './sequenceColorMask'
import { ColorStage, TooManyTextures } from './sequenceColorStage'
import type { StageMask, StageStep, StageTable } from './sequenceColorStage'
import { GAVE_UP, runColorJob } from './colorJob'
import { reviewStatusText } from '../sequence/base/sequenceReviewApi'
import { clamp, isOn, layerTitle, missingEffects } from './sequenceColor'
import type { ColorCapabilities, EffectName, Grade } from './sequenceColor'
import type { ColourOnStage } from './colorOnStage'
import type { CardMoment } from './colorCards'

/** Pixels on each side of the point the dropper reads: one alone would be the noise of the sensor. */
const DROP = 5
/** A light video at a time, as long as the reviews take (docs/index.html#cor-previa). */
const LONGEST = 900

type Props = {
  path: string; revisionId: string
  segment: { id: string; startFrame: number; endFrame: number }
  /** The item of the timeline that shows the segment, for the light video. */
  item: { trackId: string; itemId: string } | null
  /** `onFrame`: the light video walks. `onStill`: it stopped there. */
  /** The frame of the sequence whose picture stands for this one: a segment may have no picture at its ends. */
  pictured: number
  frame: number; onFrame: (frame: number) => void; onStill: (frame: number) => void
  /** Where the segment begins on the clock of the keys. */
  offset: number
  known: ColorCapabilities
  /** The colour of the segment and the one of the whole sequence, which comes after it on the clock of the sequence. As text, or null for none. */
  grade: string | null; whole: string | null
  /** Which of the two is being chosen. The colour of the segment is not what «before» takes away from the one of the sequence. */
  editing: 'segment' | 'sequence'
  /** The colour of the segment as it is, beside a proposal in `grade`, with the one of the sequence over both. Left out, «before» is the recording. */
  against?: string | null
  /** What the finished video is drawn with, saved or not: both colours, also when the one of the sequence is hidden here. */
  video: string
  /** The version that the server has now, for what depends on more than the picture of the recording. `revisionId` may be one before it, with the same picture. */
  currentRevisionId: string
  /** The area is on the screen. Out of it nothing is asked for, and no place on the graphics card is held. */
  active: boolean
  /** The picture covers the edited video. Otherwise this only makes the tables, and the edited video draws with them through `stage`. */
  open: boolean; stage: ColourOnStage
  /** The colour being chosen is in the hand, and not in the version yet. */
  held: boolean
  /** The person is holding the button that shows the picture without the colour. */
  bare: boolean
  /** With the scopes and the buttons to compare. */
  measuring: boolean
  /** The picture of the recording at the frame of now, for whoever also draws it. */
  onPicture: (image: ImageBitmap, moment: CardMoment) => void
  /** It could not be read. `again`: another number asks for it once more. */
  onNoPicture: () => void; again: number
  /** More buttons for the picture. */
  tools?: ReactNode
  dropping: false | 'white' | 'range'; onDrop: (pixels: number[][]) => void; onCancelDrop: () => void
  /** The layer whose mask covers the picture, in black and white. */
  masked?: string | null
  /** What the hand holds over the picture, which is `size` in pixels. */
  overlay?: (size: Size) => ReactNode
  /** The person of this segment has to be cut out before the whole picture can be seen. `renewed` is another number after that was done. */
  onUncut?: (uncut: boolean) => void; renewed?: number
  /** The server took the grade that is being chosen, or refused it and said why. Without a server it is taken too: who saves it says what happened. */
  onAnswer: (grade: string | null, refusal: Error | null) => void
}

type Compare = 'after' | 'split' | 'before'
type Colors = { segment: string | null; sequence: string | null; against?: string | null; clock: number; frame: number
  /** The video is playing: a mask that is of one frame only stays out. */
  moving: boolean }
const sameColors = (a: Colors | null, b: Colors) => a !== null && a.segment === b.segment && a.against === b.against && a.sequence === b.sequence && a.clock === b.clock && a.frame === b.frame && a.moving === b.moving
const dropWords = { white: { ask: 'Clique em algo que devia ser cinza ou branco na cena.', point: 'Ponto que devia ser cinza ou branco' }, range: { ask: 'Clique na cor que você quer separar.', point: 'Ponto com a cor que você quer separar' } }
/** A few frames of a few masks: each one is 4 MB at most. */
const MOST_MASKS = 16

/** The picture of the segment with the colour being chosen (docs/index.html#cor-tela). */
export default function ColorPreview({ path, revisionId, segment, item, frame, pictured, onFrame, offset, known, grade, whole, editing, against, video: finished, currentRevisionId, active, open, stage: edited, held, bare, measuring, onPicture, onNoPicture, again, onStill, tools, dropping, onDrop, onCancelDrop, masked, overlay, onUncut, renewed = 0, onAnswer }: Props) {
  const length = segment.endFrame - segment.startFrame
  const canvas = useRef<HTMLCanvasElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<ColorStage | null>(null)
  const bitmap = useRef<ImageBitmap | null>(null)
  /** The last colours that arrived, for a stage that is made again. */
  const colored = useRef<{ after: (StageTable | StageStep)[]; before: (StageTable | StageStep)[] }>({ after: [], before: [] })
  const video = useRef<HTMLVideoElement>(null)
  /** Without the card the server draws every picture. */
  const [plain, setPlain] = useState('')
  const [lost, setLost] = useState(false)
  const [size, setSize] = useState<{ width: number; height: number } | null>(null)
  const [failure, setFailure] = useState('')
  const [colorFailure, setColorFailure] = useState('')
  const [shown, setShown] = useState('')
  /** The conversion on the screen is the smaller one. */
  const [rough, setRough] = useState(false)
  const [answer, setAnswer] = useState<Colors | null>(null)
  /** What the server said that no table takes: the halation looks at the neighbours and the grain at the screen. */
  const [left, setLeft] = useState<EffectName[]>([])
  /** The layers that are out of the picture while it moves, and whether one waits for the person to be cut out. */
  const [hidden, setHidden] = useState<string[]>([])
  const [uncut, setUncut] = useState(false)
  const [crowded, setCrowded] = useState(false)
  const [wantsVideo, setWantsVideo] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [chosen, setChosen] = useState<Compare>('after')
  // A proposal opens divided, and leaves the choice of the person as it was.
  const [judged, setJudged] = useState<Compare>('split')
  const proposing = against !== undefined
  const [picked, setCompare] = proposing ? [judged, setJudged] : [chosen, setChosen]
  const compare = bare ? 'before' : measuring || proposing ? picked : 'after'
  const [split, setSplit] = useState(.5)
  const [clipping, setClipping] = useState(false)
  const [scopes, setScopes] = useState<ScopePicture | null>(null)
  const [drawn, setDrawn] = useState<{ before: string; after: string }>({ before: '', after: '' })
  const [aim, setAim] = useState({ x: .5, y: .5 })
  const [clip, setClip] = useState<{ segment: string; start: number; url: string } | null>(null)
  const [started, setPlaying] = useState(false)
  // The dropper reads the still picture.
  const playing = started && open && !dropping && clip?.segment === segment.id
  const [job, setJob] = useState('')
  const [jobFailure, setJobFailure] = useState('')
  const indirect = useMemo(() => needsServer(grade === null ? null : JSON.parse(grade) as Grade), [grade])
  const fromServer = Boolean(plain) || lost || (!playing && (crowded || indirect !== null))
  const place = `${path}/revisions/${revisionId}/segments/${segment.id}/color`
  const picture = `${place}/frame?frame=${pictured}`
  const colors = useMemo<Colors>(() => ({ segment: grade, sequence: whole, against, clock: offset + frame, frame: pictured, moving: playing }), [grade, whole, against, offset, frame, pictured, playing])

  // Read by the callbacks, which live as long as the area.
  const view = useRef({ split: 0, clipping: false })
  const scoping = useRef(0)
  const answered = useRef(onAnswer)
  const moveTo = useRef(onFrame)
  const told = useRef(onUncut)
  const drewPicture = useRef(onPicture)
  const noPicture = useRef(onNoPicture)
  const moment = { place, frame: pictured, clock: offset + frame }
  const now = useRef({ known, editing, segment: segment.id, place, held, measuring, picture, moment })
  useEffect(() => { answered.current = onAnswer; moveTo.current = onFrame; told.current = onUncut; drewPicture.current = onPicture; noPicture.current = onNoPicture; now.current = { known, editing, segment: segment.id, place, held, measuring, picture, moment } })
  useEffect(() => { if (!held) edited.put(null) }, [held, edited])
  useEffect(() => () => edited.put(null), [edited])
  useEffect(() => told.current?.(uncut), [uncut])

  const measure = useCallback(() => {
    cancelAnimationFrame(scoping.current)
    if (!now.current.measuring) return
    // After the picture, in the next frame of the screen: the scopes never hold back what the hand is doing.
    scoping.current = requestAnimationFrame(() => {
      const { width, height } = canvas.current ?? { width: 0, height: 0 }
      if (!width || !stage.current) return
      const small = { width: 160, height: clamp(Math.round(160 * height / width), 16, 320) }
      const [pixels, before] = [stage.current.read(true, small.width, small.height), stage.current.read(false, small.width, small.height)]
      if (pixels && before) setScopes({ pixels, before, ...small })
    })
  }, [])
  const draw = useCallback(() => { stage.current?.draw(view.current); measure() }, [measure])
  useEffect(() => { if (measuring) measure() }, [measuring, measure])

  // Before the page is painted: coming back to the area shows the picture with its colour at once.
  useLayoutEffect(() => {
    if (!active) return
    let made: ColorStage | null = null
    try {
      made = new ColorStage(canvas.current!, isLost => { setLost(isLost); if (!isLost) draw() })
      const image = bitmap.current
      if (image) { made.setPicture(image, image.width, image.height); made.setTables(colored.current.after, colored.current.before) }
    // The reason only exists here, at the first drawing.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    } catch (reason) { if (reason instanceof TooManyTextures) setCrowded(true); else setPlain((reason as Error).message) }
    stage.current = made
    if (made) draw()
    return () => { cancelAnimationFrame(scoping.current); made?.close(); stage.current = null; setLost(false) }
  }, [draw, active])

  // ---- The picture of the recording ----
  const pictures = useRef<ReturnType<typeof latestOnly<string, ImageBitmap>> | null>(null)
  useEffect(() => {
    const live = latestOnly<string, ImageBitmap>(async (url, signal) =>
      // The numbers of the file as they are: a colour profile in between would be another colour.
      createImageBitmap(await fetchPicture(url, signal), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }), {
      done: (image, url) => {
        bitmap.current?.close()
        bitmap.current = image
        setSize({ width: image.width, height: image.height })
        setFailure('')
        setShown(url)
        try { stage.current?.setPicture(image, image.width, image.height) } catch (reason) { setPlain((reason as Error).message) }
        draw()
        if (url === now.current.picture) drewPicture.current(image, now.current.moment)
      },
      failed: error => { setFailure(reasonOf(error)); noPicture.current() },
    }, 4000)
    pictures.current = live
    return () => { live.cancel(); bitmap.current?.close(); bitmap.current = null }
  }, [draw])
  useEffect(() => {
    if (playing || !active) return
    pictures.current?.ask(picture)
  }, [picture, attempt, again, playing, draw, active])

  // ---- The colour ----
  /** `place`: where the colour is from. By the time that a part of the picture is asked for, the area may be at another segment. */
  type Ask = Colors & { at: number; place: string }
  type Tables = { after: (StageTable | StageStep)[]; before: (StageTable | StageStep)[]; own: (StageTable | StageStep)[]; left: EffectName[]; hidden: string[]; uncut: boolean }
  const keptMasks = useRef(lastOnes<StageMask>(MOST_MASKS))
  const maskAt = useCallback((place: string) => (colour: Grade, layer: string, frame: number, clock: number, signal: AbortSignal): Promise<StageMask> => {
    const { body, key } = maskAsk(colour, layer, frame, clock)!
    const mask = `${place} ${key}`
    return keptMasks.current(mask, () => tablesOf(path).requests.ask(mask, stop => readMask(place, layer, frame, clock, body, stop), signal))
  }, [path])
  const maskOf = useMemo(() => maskAt(place), [maskAt, place])
  const tables = useRef<ReturnType<typeof draftFirst<Ask, Tables>> | null>(null)
  useEffect(() => {
    const keep = tablesOf(path).keeper()
    const make = async (which: Props['editing'], text: string | null, moment: Ask, signal: AbortSignal, whole: boolean) => {
      try { return await gradeSteps(text, moment, signal, whole, { known: now.current.known, keep, maskOf: maskAt(moment.place) }) } catch (error) {
        // Not the colour that the hand is changing: there is no control here to blame.
        if (which !== now.current.editing && isRefusal(error)) throw new Error(`${which === 'segment' ? 'A cor deste trecho' : 'A cor do vídeo inteiro'} não pôde ser feita. ${reasonOf(error, JSON.parse(text!) as Grade)}`, { cause: error })
        throw error
      }
    }
    const chosen = (ask: Ask) => ask[now.current.editing]
    const live = draftFirst<Ask, Tables>(async (ask, whole, signal) => {
      const [segment, sequence, standing] = await Promise.all([make('segment', ask.segment, ask, signal, whole), make('sequence', ask.sequence, { ...ask, clock: ask.frame }, signal, whole),
        ask.against === undefined ? null : make('segment', ask.against, ask, signal, whole)])
      return { result: { left: missingEffects(ask.segment === null ? null : JSON.parse(ask.segment) as Grade, segment.effects, sequence.effects), hidden: segment.hidden, uncut: segment.uncut || Boolean(standing?.uncut), own: now.current.editing === 'segment' ? segment.tables : sequence.tables, after: [...segment.tables, ...sequence.tables], before: standing ? [...standing.tables, ...sequence.tables] : now.current.editing === 'sequence' ? segment.tables : [] },
        draft: segment.draft || sequence.draft || Boolean(standing?.draft) }
    }, {
      done: ({ after, before, own, left, hidden, uncut }, ask, { draft, whole }) => {
        setRough(draft)
        setHidden(now => (now.join() === hidden.join() ? now : hidden))
        setUncut(uncut)
        setLeft(now => (now.join() === left.join() ? now : left))
        colored.current = { after, before }
        try { stage.current?.setTables(after, before); setCrowded(false) } catch (reason) { if (reason instanceof TooManyTextures) setCrowded(true); else setPlain((reason as Error).message) }
        draw()
        const { editing, segment, held } = now.current
        if (held) edited.put({ segmentId: editing === 'segment' ? segment : null, steps: own })
        // How long the hand waited, for who measures the area in the browser.
        if (canvas.current && !whole) canvas.current.dataset.waited = (performance.now() - ask.at).toFixed(1)
        setColorFailure('')
        setAnswer(ask)
        answered.current(chosen(ask), null)
      },
      failed: (error, ask) => {
        // A refusal is about the colour, and who says it is the control that caused it. Anything else is the connection.
        if (isRefusal(error)) { setColorFailure(''); setAnswer(ask); answered.current(chosen(ask), error as Error) } else { setColorFailure((error as Error).message); answered.current(chosen(ask), null) }
      },
    })
    tables.current = live
    return () => { live.cancel(); keep.close() }
  }, [path, draw, maskAt, edited])
  useEffect(() => {
    if (active) tables.current?.ask({ ...colors, place, at: performance.now() })
  }, [colors, place, attempt, path, draw, renewed, active])

  useEffect(() => {
    view.current = { split: compare === 'after' ? 0 : compare === 'before' ? 1 : split, clipping }
    stage.current?.draw(view.current)
  }, [compare, split, clipping])

  // ---- Without the card: both pictures come from the server ----
  type Draw = { url: string; colors: Colors; editing: Props['editing'] }
  const servers = useRef<ReturnType<typeof latestOnly<Draw, [Blob, Blob]>> | null>(null)
  const beforeBlob = useRef<Blob | null>(null)
  useEffect(() => {
    if (!fromServer) return
    let shown: string[] = []
    const live = latestOnly<Draw, [Blob, Blob]>(({ url, colors: { segment, sequence, against, clock }, editing: which }, signal) => {
      const under = which === 'sequence' ? segment : null
      const drawn = async (first: string | null, then: string | null): Promise<Blob> => {
        if (first === null && then === null) return fetchPicture(url, signal)
        try { return await fetchPicture(`${url}&clock=${clock}`, signal, both(first, then)) } catch (error) {
          if (first === null || !isUncut(error)) throw error
          // The rest of the colour can be seen already, and the line above the picture says what is missing.
          setUncut(true)
          return fetchPicture(`${url}&clock=${clock}`, signal, both(JSON.stringify(withoutPerson(JSON.parse(first) as Grade)), then))
        }
      }
      const before = against === undefined ? drawn(under, null) : drawn(against, sequence)
      return Promise.all([before, against === undefined && segment === under && sequence === null ? before : drawn(segment, sequence)])
    }, {
      done: ([before, after]) => {
        beforeBlob.current = before
        shown.forEach(url => URL.revokeObjectURL(url))
        shown = [URL.createObjectURL(before), URL.createObjectURL(after)]
        setDrawn({ before: shown[0], after: shown[1] })
      },
      // The table says why a colour was refused; here only the picture is missing.
      failed: error => { if (!isRefusal(error)) setFailure(reasonOf(error)) },
    }, 8000)
    servers.current = live
    return () => { live.cancel(); servers.current = null; shown.forEach(url => URL.revokeObjectURL(url)); setDrawn({ before: '', after: '' }) }
  }, [fromServer])
  useEffect(() => { if (fromServer && open) servers.current?.ask({ url: picture, colors, editing }) }, [fromServer, open, picture, colors, editing, attempt, renewed])

  // ---- In motion: a light video without colour, coloured here ----
  const polling = useRef<AbortController | null>(null)
  // Closing the area only stops waiting: the light video is kept for when it opens again.
  useEffect(() => () => polling.current?.abort(), [])
  useEffect(() => () => { if (clip) URL.revokeObjectURL(clip.url) }, [clip])
  async function prepare() {
    if (!item) return
    const controller = new AbortController()
    polling.current?.abort()
    polling.current = controller
    const { signal } = controller
    const start = clamp(frame - Math.floor(LONGEST / 2), 0, Math.max(0, segment.endFrame - segment.startFrame - LONGEST))
    setJobFailure('')
    setJob('Na fila')
    try {
      const current = await runColorJob(path, currentRevisionId, {
        mode: 'color-source', trackId: item.trackId, itemId: item.itemId,
        startFrame: segment.startFrame + start, endFrame: Math.min(segment.endFrame, segment.startFrame + start + LONGEST),
      }, signal, ({ status, progress }) => setJob(reviewStatusText(status, progress)), setJobFailure)
      if (current.status !== 'completed') throw new Error(current.error ?? 'O vídeo do trecho não ficou pronto.')
      const file = await fetch(`${API}${path}/revisions/${currentRevisionId}/reviews/${current.id}/artifact`, { signal })
      if (!file.ok) throw new Error('O vídeo do trecho não abriu.')
      const url = URL.createObjectURL(await file.blob())
      if (signal.aborted) { URL.revokeObjectURL(url); return }
      setClip({ segment: segment.id, start, url })
      // The person went on to another segment meanwhile: its picture stays where it is.
      if (now.current.segment !== segment.id) return
      setPlaying(true)
    } catch (reason) { if (!signal.aborted) setJobFailure(reasonOf(reason)) } finally { if (polling.current === controller) { setJob(''); polling.current = null } }
  }
  useEffect(() => {
    const player = video.current
    if (!playing || !clip || !player) return
    let next = 0
    const show = (_: number, { mediaTime }: { mediaTime: number }) => {
      if (stage.current && player.videoWidth) {
        try { stage.current.setPicture(player, player.videoWidth, player.videoHeight) } catch (reason) { setPlain((reason as Error).message) }
        draw()
      }
      // Animated colours follow: the clock moves with the video and the newest table wins.
      moveTo.current(clip.start + Math.round(mediaTime * 30))
      next = player.requestVideoFrameCallback(show)
    }
    next = player.requestVideoFrameCallback(show)
    void player.play().catch((reason: Error) => { setPlaying(false); setJobFailure(reason.message) })
    return () => { player.cancelVideoFrameCallback(next); player.pause() }
  }, [playing, clip, draw])
  function play() {
    const player = video.current
    if (playing) { setPlaying(false); onStill(frame); return }
    if (clip?.segment === segment.id && player && frame >= clip.start && frame < clip.start + LONGEST) {
      // At the end it plays again from the beginning.
      const from = frame >= Math.min(length, clip.start + LONGEST) - 1 ? 0 : frame - clip.start
      if (Math.abs(player.currentTime * 30 - from) > 1) player.currentTime = from / 30
      setPlaying(true)
    } else void prepare()
  }

  /** Where the dropper was pointed before the still picture of this frame arrived: until then the hand holds the one of another, as after the video played. */
  const pointed = useRef<{ x: number; y: number } | null>(null)
  useEffect(() => {
    const at = dropping ? pointed.current : null
    if (at && shown !== picture) return
    pointed.current = null
    if (at) void drop(at)
  })
  async function drop(at: { x: number; y: number }) {
    if (shown !== picture) { pointed.current = at; return }
    let image: ImageBitmap | OffscreenCanvas | null = bitmap.current
    // The colour of the sequence receives the picture that the one of the segment left, and the point is read from there.
    if (editing === 'sequence' && grade !== null && image) image = await underSequence(image.width, image.height)
    // Not here yet: it is asked for again, and the line above the picture says that it is loading.
    if (!image) { setShown(''); setAttempt(attempt + 1); return }
    const small = new OffscreenCanvas(2 * DROP + 1, 2 * DROP + 1).getContext('2d', { willReadFrequently: true })!
    const [x, y] = [clamp(Math.floor(at.x * image.width), DROP, image.width - DROP - 1), clamp(Math.floor(at.y * image.height), DROP, image.height - DROP - 1)]
    small.drawImage(image, DROP - x, DROP - y)
    const { data } = small.getImageData(0, 0, 2 * DROP + 1, 2 * DROP + 1)
    onDrop(Array.from({ length: data.length / 4 }, (_, index) => [data[4 * index], data[4 * index + 1], data[4 * index + 2]]))
  }

  async function underSequence(width: number, height: number) {
    if (fromServer) return beforeBlob.current && createImageBitmap(beforeBlob.current, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
    const pixels = sameColors(answer, colors) ? stage.current?.read(false, width, height) : null
    if (!pixels) return null
    const canvas = new OffscreenCanvas(width, height)
    // The rows of the graphics card come from the bottom.
    const rows = new Uint8ClampedArray(pixels.length)
    for (let row = 0; row < height; row++) rows.set(pixels.subarray(4 * width * row, 4 * width * (row + 1)), 4 * width * (height - 1 - row))
    canvas.getContext('2d')!.putImageData(new ImageData(rows, width, height), 0, 0)
    return canvas
  }

  // Without the card the pictures of the server already have the halation.
  const missing = fromServer ? left.filter(name => name === 'grain') : left
  const joined = useMemo(() => grade !== null && (JSON.parse(grade) as Grade).layers.some(layer => layer.mask && isOn(layer)), [grade])
  // The border of a mask, of a window or of a colour, is only near the one of the video where the browser mixes the layers by itself: up to 12 levels of 255 in a range.
  const near = joined && !fromServer
  const names = missing.map(name => ({ halation: 'o halo', grain: 'o grão' })[name]).join(' nem ')
  // A video cannot wait for the server to draw each frame.
  const moving = [crowded ? 'a imagem não acompanha a cor, porque são muitos ajustes em partes da imagem para a placa de vídeo' : '', names && `a prévia não mostra ${names}`,
    hidden.length ? `${hidden.map(name => `«${name}»`).join(' e ')} não ${hidden.length === 1 ? 'aparece: a parte da imagem dele muda' : 'aparecem: as partes da imagem deles mudam'} a cada quadro` : ''].filter(Boolean)
  const finishing = wantsVideo && (missing.length > 0 || near) && !playing && !dropping

  const dividing = compare === 'split'
  const waitsPicture = !playing && shown !== picture && !failure
  const waitsColor = !colorFailure && !sameColors(answer, colors)
  const layerWithPerson = uncut && grade !== null && (JSON.parse(grade) as Grade).layers.find(({ mask, enabled }) => enabled !== false && usesPerson(mask))
  const status = lost ? 'A placa de vídeo parou de responder. A imagem com cor vem mais devagar até ela voltar.' :
    plain ? `Sem prévia ao vivo neste navegador: a imagem com cor chega um pouco mais devagar. ${plain}` :
      crowded && !playing ? 'São muitos ajustes em partes da imagem para a placa de vídeo: a imagem chega um pouco mais devagar.' : indirect && !playing ? `${indirect} Chega um pouco mais devagar.` :
      job ? `Preparando o vídeo do trecho: ${job}` : playing ? 'Em movimento' : waitsPicture ? 'Carregando a imagem…' : waitsColor ? 'Aplicando a cor…' : rough ? 'Refinando a cor…' : 'Prévia ao vivo'
  const words = proposing ? { after: 'Com a proposta', before: 'Como está' } : editing === 'sequence' ? { after: 'Com a cor do vídeo inteiro', before: grade === null ? 'Sem a cor' : 'Só com a cor do trecho' } : { after: 'Com a cor', before: 'Sem a cor' }
  return <section className="color-preview" aria-label="Prévia da cor" hidden={!open} data-measuring={measuring || undefined}>
    <div className="color-toolbar">
      {/* In the place of the other buttons: over the picture it would cover what has to be pointed at. */}
      {dropping ? <div className="color-row"><p role="status">{dropWords[dropping].ask}</p>
        <button type="button" className="mini-button" onClick={() => void drop(aim)}>Usar o ponto marcado</button>
        <button type="button" className="mini-button" onClick={onCancelDrop}>Cancelar</button></div> : <>
      {(measuring || proposing) && <div className="color-row" role="group" aria-label="Antes e depois">
        {([['after', words.after], ['split', 'Dividir'], ['before', words.before]] as const).map(([key, label]) =>
          <button key={key} type="button" className="mini-button" aria-pressed={compare === key} disabled={finishing} onClick={() => setCompare(key)}>{label}</button>)}
      </div>}
      {measuring && <button type="button" className="mini-button" aria-pressed={clipping} disabled={fromServer || finishing} onClick={() => setClipping(!clipping)}
        title="Pinta de vermelho o claro sem detalhe e de azul o escuro sem detalhe">Onde o detalhe se perde</button>}
      {tools}
      </>}
      {(missing.length > 0 || near) && !dropping && !playing && <div className="color-missing">
        <p>{finishing ? 'Este é o quadro como sai no vídeo, com o recorte. Textos e gráficos são os da última versão gravada.' : missing.length === 0 ? 'A borda da parte escolhida é aproximada nesta prévia.' : `Esta prévia não mostra ${names}.`}</p>
        <button type="button" className="mini-button" aria-pressed={wantsVideo} onClick={() => { setPlaying(false); setWantsVideo(!wantsVideo) }}>{finishing ? 'Voltar à prévia ao vivo' : 'Ver como sai no vídeo'}</button></div>}
      {moving.length > 0 && playing && <p className="color-missing">Em movimento, {moving.join('; ')}. Pause para ver.</p>}
      {!dropping && layerWithPerson && !finishing && <p className="color-missing">«{layerTitle(layerWithPerson)}» ainda não aparece: falta recortar a pessoa.</p>}
    </div>
    <div className="color-stage">
      <div className="color-picture" ref={box} data-dropping={dropping || undefined} style={size ? { aspectRatio: `${size.width} / ${size.height}`, '--picture-ratio': size.width / size.height } as React.CSSProperties : undefined}
        onClick={event => {
          if (!dropping) return
          const { left, top, width, height } = event.currentTarget.getBoundingClientRect()
          const at = { x: clamp((event.clientX - left) / width, 0, 1), y: clamp((event.clientY - top) / height, 0, 1) }
          setAim(at)
          void drop(at)
        }}>
        {/* Behind the canvas, not `hidden`: of a video that has no place on the page the browser only gives a few frames a second. */}
        {clip && <video ref={video} src={clip.url} muted playsInline tabIndex={-1} aria-hidden="true"
          // The last frames may end without a callback of their own.
          onEnded={() => { setPlaying(false); onStill(Math.min(length, clip.start + LONGEST) - 1) }} />}
        {/* Another one each time that the area comes back: a canvas has one place on the graphics card for life. */}
        {active && <canvas ref={canvas} hidden={fromServer} role="img" aria-label={`Quadro do vídeo: ${compare === 'before' ? words.before : words.after}`} />}
        {fromServer && drawn.after && <>
          <img src={compare === 'before' ? drawn.before : drawn.after} alt={`Quadro do vídeo: ${compare === 'before' ? words.before : words.after}`} />
          {dividing && <img src={drawn.before} alt="" style={{ clipPath: `inset(0 ${(1 - split) * 100}% 0 0)` }} />}
        </>}
        {dividing && !dropping && <>
          <span className="color-split" style={{ left: `${split * 100}%` }} aria-hidden="true" />
          <span className="color-side" aria-hidden="true">{words.before}</span><span className="color-side is-after" aria-hidden="true">{words.after}</span>
          <DragHandle box={box} shape="across" at={{ x: split, y: .5 }} label="Linha que divide antes e depois" now={Math.round(split * 100)} min={0} max={100} text={`${Math.round(split * 100)}% da largura: ${words.before}`}
            onDrag={at => setSplit(clamp(at.x, 0, 1))} onNudge={right => setSplit(clamp(split + right / 100, 0, 1))} />
        </>}
        {dropping && <DragHandle box={box} at={aim} label={dropWords[dropping].point} now={Math.round(aim.x * 100)} min={0} max={100}
          text={`${Math.round(aim.x * 100)}% da largura, ${Math.round(aim.y * 100)}% da altura`} onDrag={at => setAim({ x: clamp(at.x, 0, 1), y: clamp(at.y, 0, 1) })}
          onNudge={(right, up) => setAim({ x: clamp(aim.x + right / 100, 0, 1), y: clamp(aim.y - up / 100, 0, 1) })} />}
        {masked && !dropping && !playing && !finishing && grade !== null && size && <MaskPicture key={masked} colour={grade} layer={masked} frame={colors.frame} clock={colors.clock} renewed={renewed} read={maskOf} />}
        {size && !dropping && !playing && !finishing && overlay?.(size)}
      </div>
      {finishing && <FinishedFrame url={`${picture}&final=true`} colors={finished} />}
      {!finishing && (failure || colorFailure) && <div className="color-failure" role="alert"><p>{failure || colorFailure}</p>
        <button type="button" className="secondary" onClick={() => { setFailure(''); setColorFailure(''); setAttempt(attempt + 1) }}>Tentar de novo</button></div>}
    </div>
    <div className="color-time">
      {!plain && !dropping && <button type="button" className="mini-button" disabled={!item || lost || Boolean(job)} onClick={play}>{playing ? 'Pausar' : 'Ver este trecho em movimento'}</button>}
      {job && <button type="button" className="mini-button" onClick={() => { polling.current?.abort(GAVE_UP); polling.current = null; setJob('') }}>Cancelar o preparo</button>}
      <p className="color-status" role="status" data-long={Boolean(plain) || (!playing && (crowded || indirect !== null)) || undefined}>{status}</p>
    </div>
    {jobFailure && <p role="alert" className="color-note">{jobFailure}</p>}
    {measuring && (fromServer ? <p className="color-note">Os medidores precisam da prévia ao vivo.</p> : <ColorScopes picture={scopes} before={proposing ? 'como está' : editing === 'sequence' ? 'antes dela' : 'na gravação'} />)}
  </section>
}

/** The mask of a layer over the picture: white where the layer acts whole and black where it does nothing. */
function MaskPicture({ colour, layer, frame, clock, renewed, read }: { colour: string; layer: string; frame: number; clock: number; renewed: number
  read: (colour: Grade, layer: string, frame: number, clock: number, signal: AbortSignal) => Promise<StageMask> }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [state, setState] = useState<{ of: string; failure: string }>({ of: '', failure: '' })
  const wanted = `${frame} ${clock} ${colour}`
  const asking = useRef<ReturnType<typeof latestOnly<{ colour: string; frame: number; clock: number; of: string }, StageMask>> | null>(null)
  useEffect(() => {
    const live = latestOnly<{ colour: string; frame: number; clock: number; of: string }, StageMask>(async (ask, signal) => read(JSON.parse(ask.colour) as Grade, layer, ask.frame, ask.clock, signal), {
      done: ({ image, width, height }, { of }) => {
        const target = canvas.current!
        ;[target.width, target.height] = [width, height]
        target.getContext('2d')!.drawImage(image as ImageBitmap, 0, 0)
        setState({ of, failure: '' })
      },
      failed: (error, { of, colour }) => setState({ of, failure: isUncut(error) ? 'Falta recortar a pessoa para ver esta parte da imagem.' : reasonOf(error, JSON.parse(colour) as Grade) }),
    }, 8000)
    asking.current = live
    return () => live.cancel()
  }, [layer, read])
  useEffect(() => { asking.current?.ask({ colour, frame, clock, of: wanted }) }, [colour, frame, clock, wanted, renewed])
  return <div className="color-mask-picture">
    <canvas ref={canvas} role="img" aria-label="Parte da imagem: branco onde o ajuste age e preto onde não age" hidden={Boolean(state.failure)} />
    {state.failure ? <p className="color-side" role="alert">{state.failure}</p> : <p className="color-side" role="status">{state.of === wanted ? 'Branco: o ajuste age. Preto: não age' : 'Separando a parte da imagem…'}</p>}
  </div>
}

/** The frame as the export draws it, asked for again when the hand stops. It covers the live picture, which goes on underneath. */
function FinishedFrame({ url, colors }: { url: string; colors: string }) {
  const [shown, setShown] = useState({ picture: '', of: '' })
  // The grain only shows with one point of the video for each one of the screen.
  const [real, setReal] = useState(false)
  const [failure, setFailure] = useState('')
  const [attempt, setAttempt] = useState(0)
  const wanted = `${url} ${colors}`
  useEffect(() => {
    const controller = new AbortController()
    const wait = setTimeout(() => {
      fetchPicture(url, controller.signal, colors).then(blob => { setFailure(''); setShown({ picture: URL.createObjectURL(blob), of: wanted }) },
        (reason: unknown) => { if (!controller.signal.aborted) setFailure(isUncut(reason) ? 'Falta recortar a pessoa. Use «Recortar a pessoa», em «Só uma parte da imagem».' 
          : reasonOf(reason, ...Object.values(JSON.parse(colors) as Record<string, Grade | null>))) })
    }, 350)
    return () => { clearTimeout(wait); controller.abort() }
  }, [url, colors, wanted, attempt])
  useEffect(() => () => URL.revokeObjectURL(shown.picture), [shown.picture])
  return <div className="color-finished">
    {shown.picture && <><div className="color-finished-picture" data-real={real || undefined} {...(real && { tabIndex: 0, role: 'group', 'aria-label': 'Quadro em tamanho real, com rolagem' })}><img src={shown.picture} alt="Quadro do vídeo final" /></div>
      <button type="button" className="mini-button" aria-pressed={real} onClick={() => setReal(!real)}>{real ? 'Caber na tela' : 'Tamanho real'}</button></>}
    {failure ? <div className="color-failure" role="alert"><p>{failure}</p><button type="button" className="secondary" onClick={() => { setFailure(''); setAttempt(attempt + 1) }}>Tentar de novo</button></div>
      : shown.of !== wanted && <p className="color-side" role="status">Fazendo o quadro do vídeo…</p>}
  </div>
}
