import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import DragHandle from './DragHandle'
import ColorScopes from './ColorScopes'
import type { ScopePicture } from './ColorScopes'
import { API, isRefusal, request } from './projectMedia'
import { both, fetchPicture, fetchTables, reasonOf } from './sequenceColorApi'
import { draftFirst, latestOnly, tableKeeper } from './sequenceColorLive'
import type { ColorTable } from './sequenceColorLive'
import { ColorStage } from './sequenceColorStage'
import { jsonPost, reviewIsActive, reviewStatusText } from './sequenceReviewApi'
import type { ReviewJob } from './sequenceReviewApi'
import { clamp, gradeParts, missingEffects, partClock } from './sequenceColor'
import type { ColorCapabilities, EffectName, Grade } from './sequenceColor'

/** Pixels on each side of the point the dropper reads: one alone would be the noise of the sensor. */
const DROP = 5
/** A light video at a time, as long as the reviews take (docs/index.html#cor-previa). */
const LONGEST = 900

type Props = {
  path: string; revisionId: string
  segment: { id: string; startFrame: number; endFrame: number }
  /** The item of the timeline that shows the segment, for the light video. */
  item: { trackId: string; itemId: string } | null
  frame: number; onFrame: (frame: number) => void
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
  /** The slider walks over the whole sequence, whose frame `at` may have no picture. */
  timeline?: { length: number; at: number; onGo: (at: number) => void }
  /** More buttons for the picture. */
  tools?: ReactNode
  dropping: boolean; onDrop: (pixels: number[][]) => void; onCancelDrop: () => void
  /** The server took the grade that is being chosen, or refused it and said why. */
  onAnswer: (grade: string | null, refusal: string) => void
}

type Compare = 'after' | 'split' | 'before'
type Colors = { segment: string | null; sequence: string | null; against?: string | null; clock: number; frame: number }
const sameColors = (a: Colors | null, b: Colors) => a !== null && a.segment === b.segment && a.against === b.against && a.sequence === b.sequence && a.clock === b.clock && a.frame === b.frame

/** The picture of the segment with the colour being chosen (docs/index.html#cor-tela). */
export default function ColorPreview({ path, revisionId, segment, item, frame, onFrame, offset, known, grade, whole, editing, against, video: finished, timeline, tools, dropping, onDrop, onCancelDrop, onAnswer }: Props) {
  const length = segment.endFrame - segment.startFrame
  const canvas = useRef<HTMLCanvasElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<ColorStage | null>(null)
  const bitmap = useRef<ImageBitmap | null>(null)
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
  const [wantsVideo, setWantsVideo] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [chosen, setChosen] = useState<Compare>('after')
  // A proposal opens divided, and leaves the choice of the person as it was.
  const [judged, setJudged] = useState<Compare>('split')
  const proposing = against !== undefined
  const [compare, setCompare] = proposing ? [judged, setJudged] : [chosen, setChosen]
  const [split, setSplit] = useState(.5)
  const [clipping, setClipping] = useState(false)
  const [scopes, setScopes] = useState<ScopePicture | null>(null)
  const [drawn, setDrawn] = useState<{ before: string; after: string }>({ before: '', after: '' })
  const [aim, setAim] = useState({ x: .5, y: .5 })
  const [clip, setClip] = useState<{ segment: string; start: number; url: string } | null>(null)
  const [started, setPlaying] = useState(false)
  // The dropper reads the still picture.
  const playing = started && !dropping && clip?.segment === segment.id
  const [job, setJob] = useState('')
  const [jobFailure, setJobFailure] = useState('')
  const fromServer = Boolean(plain) || lost
  const picture = `${path}/revisions/${revisionId}/segments/${segment.id}/color/frame?frame=${segment.startFrame + frame}`
  const colors = useMemo<Colors>(() => ({ segment: grade, sequence: whole, against, clock: offset + frame, frame: segment.startFrame + frame }), [grade, whole, against, offset, frame, segment.startFrame])

  // Read by the callbacks, which live as long as the panel.
  const view = useRef({ split: 0, clipping: false })
  const scoping = useRef(0)
  const answered = useRef(onAnswer)
  const moveTo = useRef(onFrame)
  const now = useRef({ known, editing, segment: segment.id })
  useEffect(() => { answered.current = onAnswer; moveTo.current = onFrame; now.current = { known, editing, segment: segment.id } })

  const measure = useCallback(() => {
    cancelAnimationFrame(scoping.current)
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

  useEffect(() => {
    let made: ColorStage | null = null
    try { made = new ColorStage(canvas.current!, isLost => { setLost(isLost); if (!isLost) draw() }) }
    // The reason only exists here, at the first drawing.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    catch (reason) { setPlain((reason as Error).message) }
    stage.current = made
    return () => { cancelAnimationFrame(scoping.current); made?.close(); stage.current = null }
  }, [draw])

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
      },
      failed: error => { setFailure((error as Error).message) },
    }, 4000)
    pictures.current = live
    return () => { live.cancel(); bitmap.current?.close(); bitmap.current = null }
  }, [draw])
  useEffect(() => {
    if (playing) return
    pictures.current?.ask(picture)
    // `draw` too: a stage that was made again has neither the picture nor the tables, and would keep showing the old ones.
  }, [picture, attempt, playing, draw])

  // ---- The colour ----
  type Ask = Colors & { at: number }
  type Tables = { after: ColorTable[]; before: ColorTable[]; left: EffectName[] }
  const tables = useRef<ReturnType<typeof draftFirst<Ask, Tables>> | null>(null)
  useEffect(() => {
    const keep = tableKeeper((text, clock, signal) => fetchTables(path, text, clock, signal))
    const make = async (which: Props['editing'], text: string | null, clock: number, signal: AbortSignal, whole: boolean) => {
      if (text === null) return { tables: [], draft: false }
      let draft = false
      try {
        const tables = await Promise.all(gradeParts(JSON.parse(text) as Grade, now.current.known).map(part => {
          const [words, at] = [JSON.stringify(part), partClock(part, clock)]
          // A conversion takes tenths of a second: first a smaller one, which follows the hand, and the whole one as soon as the hand stops.
          if (whole || keep.has(words, at) || !part.layers.some(layer => now.current.known.types[layer.type]?.first)) return keep.get(words, at, signal)
          draft = true
          return fetchTables(path, words, at, signal, true)
        }))
        return { tables: tables.flat(), draft }
      } catch (error) {
        // Not the colour that the hand is changing: there is no control here to blame.
        if (which !== now.current.editing && isRefusal(error)) throw new Error(`${which === 'segment' ? 'A cor deste trecho' : 'A cor da sequência inteira'} não pôde ser feita. ${(error as Error).message}`, { cause: error })
        throw error
      }
    }
    const chosen = (ask: Ask) => ask[now.current.editing]
    const live = draftFirst<Ask, Tables>(async (ask, whole, signal) => {
      const [segment, sequence, standing] = await Promise.all([make('segment', ask.segment, ask.clock, signal, whole), make('sequence', ask.sequence, ask.frame, signal, whole),
        ask.against === undefined ? null : make('segment', ask.against, ask.clock, signal, whole)])
      const said = (tables: ColorTable[]) => tables.flatMap(({ effects = [] }) => effects)
      return { result: { left: missingEffects(ask.segment === null ? null : JSON.parse(ask.segment) as Grade, said(segment.tables), said(sequence.tables)), after: [...segment.tables, ...sequence.tables], before: standing ? [...standing.tables, ...sequence.tables] : now.current.editing === 'sequence' ? segment.tables : [] },
        draft: segment.draft || sequence.draft || Boolean(standing?.draft) }
    }, {
      done: ({ after, before, left }, ask, { draft, whole }) => {
        setRough(draft)
        setLeft(now => (now.join() === left.join() ? now : left))
        try { stage.current?.setTables(after, before) } catch (reason) { setPlain((reason as Error).message) }
        draw()
        // How long the hand waited, for who measures the panel in the browser.
        if (canvas.current && !whole) canvas.current.dataset.waited = (performance.now() - ask.at).toFixed(1)
        setColorFailure('')
        setAnswer(ask)
        answered.current(chosen(ask), '')
      },
      failed: (error, ask) => {
        // A refusal is about the colour, and who says it is the control that caused it. Anything else is the connection.
        if (isRefusal(error)) { setColorFailure(''); setAnswer(ask); answered.current(chosen(ask), (error as Error).message) } else setColorFailure((error as Error).message)
      },
    })
    tables.current = live
    return () => live.cancel()
  }, [path, draw])
  useEffect(() => {
    tables.current?.ask({ ...colors, at: performance.now() })
  }, [colors, attempt, path, draw])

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
      const drawn = (first: string | null, then: string | null) => (first === null && then === null ? fetchPicture(url, signal) : fetchPicture(`${url}&clock=${clock}`, signal, both(first, then)))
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
      failed: error => { if (!isRefusal(error)) setFailure((error as Error).message) },
    }, 8000)
    servers.current = live
    return () => { live.cancel(); servers.current = null; shown.forEach(url => URL.revokeObjectURL(url)); setDrawn({ before: '', after: '' }) }
  }, [fromServer])
  useEffect(() => { if (fromServer) servers.current?.ask({ url: picture, colors, editing }) }, [fromServer, picture, colors, editing, attempt])

  // ---- In motion: a light video without colour, coloured here ----
  const polling = useRef<AbortController | null>(null)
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
      const reviews = `${path}/revisions/${revisionId}/reviews`
      let current = await request<ReviewJob>(reviews, { ...jsonPost({
        schema: 'clipforge.sequence-review', version: 1, requestId: crypto.randomUUID(), mode: 'color-source', trackId: item.trackId, itemId: item.itemId,
        startFrame: segment.startFrame + start, endFrame: Math.min(segment.endFrame, segment.startFrame + start + LONGEST),
      }), signal })
      while (reviewIsActive(current)) {
        setJob(reviewStatusText(current.status, current.progress))
        await new Promise(resolve => setTimeout(resolve, 700))
        signal.throwIfAborted()
        current = await request<ReviewJob>(`${reviews}/${current.id}`, { signal })
      }
      if (current.status !== 'completed') throw new Error(current.error ?? 'O vídeo do trecho não ficou pronto.')
      const file = await fetch(`${API}${reviews}/${current.id}/artifact`, { signal })
      if (!file.ok) throw new Error('O vídeo do trecho não abriu.')
      const url = URL.createObjectURL(await file.blob())
      if (signal.aborted) { URL.revokeObjectURL(url); return }
      setClip({ segment: segment.id, start, url })
      // The person went on to another segment meanwhile: its picture stays where it is.
      if (now.current.segment !== segment.id) return
      setPlaying(true)
    } catch (reason) { if (!signal.aborted) setJobFailure((reason as Error).message) } finally { if (polling.current === controller) { setJob(''); polling.current = null } }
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
    if (playing) { setPlaying(false); return }
    if (clip?.segment === segment.id && player && frame >= clip.start && frame < clip.start + LONGEST) {
      // At the end it plays again from the beginning.
      const from = frame >= Math.min(length, clip.start + LONGEST) - 1 ? 0 : frame - clip.start
      if (Math.abs(player.currentTime * 30 - from) > 1) player.currentTime = from / 30
      setPlaying(true)
    } else void prepare()
  }

  async function drop(at: { x: number; y: number }) {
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
  const finishing = wantsVideo && missing.length > 0 && !playing && !dropping

  const slider = timeline ?? { length, at: frame, onGo: onFrame }
  const dividing = compare === 'split'
  const waitsPicture = !playing && shown !== picture && !failure
  const waitsColor = !colorFailure && !sameColors(answer, colors)
  const status = lost ? 'A placa de vídeo parou de responder. A imagem com cor vem do servidor até ela voltar.' :
    plain ? `Sem prévia ao vivo neste navegador: a imagem com cor vem do servidor, um pouco mais devagar. ${plain}` :
      job ? `Preparando o vídeo do trecho: ${job}` : playing ? 'Em movimento' : waitsPicture ? 'Carregando a imagem…' : waitsColor ? 'Aplicando a cor…' : rough ? 'Refinando a cor…' : 'Prévia ao vivo'
  const words = proposing ? { after: 'Com a proposta', before: 'Como está' } : editing === 'sequence' ? { after: 'Com a cor da sequência', before: grade === null ? 'Sem a cor da sequência' : 'Só com a cor do trecho' } : { after: 'Com a cor', before: 'Sem a cor' }
  return <section className="color-preview" aria-label="Prévia da cor" data-standing={(size && size.height > size.width) || undefined}>
    <div className="color-toolbar">
      {/* In the place of the other buttons: over the picture it would cover what has to be pointed at. */}
      {dropping ? <div className="color-row"><p role="status">Clique em algo que devia ser cinza ou branco na cena.</p>
        <button type="button" className="mini-button" onClick={() => void drop(aim)}>Usar o ponto marcado</button>
        <button type="button" className="mini-button" onClick={onCancelDrop}>Cancelar</button></div> : <>
      <div className="color-row" role="group" aria-label="Antes e depois">
        {([['after', words.after], ['split', 'Dividir'], ['before', words.before]] as const).map(([key, label]) =>
          <button key={key} type="button" className="mini-button" aria-pressed={compare === key} disabled={finishing} onClick={() => setCompare(key)}>{label}</button>)}
      </div>
      <button type="button" className="mini-button" aria-pressed={clipping} disabled={fromServer || finishing} onClick={() => setClipping(!clipping)}
        title="Pinta de vermelho as luzes sem detalhe e de azul as sombras sem detalhe">Mostrar cortes de luz e sombra</button>
      {tools}
      </>}
      <p className="color-status" role="status" data-long={Boolean(plain) || undefined}>{status}</p>
      {missing.length > 0 && !dropping && <div className="color-missing">
        <p>{finishing ? 'Este é o quadro como sai no vídeo, com o recorte. Textos e gráficos são os da última versão gravada.' : `Esta prévia não mostra ${missing.map(name => ({ halation: 'o halo', grain: 'o grão' })[name]).join(' nem ')}.`}</p>
        <button type="button" className="mini-button" aria-pressed={wantsVideo} onClick={() => { setPlaying(false); setWantsVideo(!wantsVideo) }}>{finishing ? 'Voltar à prévia ao vivo' : 'Ver como sai no vídeo'}</button></div>}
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
          onEnded={() => { setPlaying(false); onFrame(Math.min(length, clip.start + LONGEST) - 1) }} />}
        <canvas ref={canvas} hidden={fromServer} role="img" aria-label={`Quadro do vídeo: ${compare === 'before' ? words.before : words.after}`} />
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
        {dropping && <DragHandle box={box} at={aim} label="Ponto que devia ser cinza ou branco" now={Math.round(aim.x * 100)} min={0} max={100}
          text={`${Math.round(aim.x * 100)}% da largura, ${Math.round(aim.y * 100)}% da altura`} onDrag={at => setAim({ x: clamp(at.x, 0, 1), y: clamp(at.y, 0, 1) })}
          onNudge={(right, up) => setAim({ x: clamp(aim.x + right / 100, 0, 1), y: clamp(aim.y - up / 100, 0, 1) })} />}
      </div>
      {finishing && <FinishedFrame url={`${picture}&final=true`} colors={finished} />}
      {!finishing && (failure || colorFailure) && <div className="color-failure" role="alert"><p>{failure || colorFailure}</p>
        <button type="button" className="secondary" onClick={() => { setFailure(''); setColorFailure(''); setAttempt(attempt + 1) }}>Tentar de novo</button></div>}
    </div>
    <div className="color-time">
      {!plain && <button type="button" className="secondary" disabled={!item || lost || Boolean(job)} onClick={play}>{playing ? 'Pausar' : timeline ? 'Ver este trecho em movimento' : 'Ver em movimento'}</button>}
      {job && <button type="button" className="mini-button" onClick={() => { polling.current?.abort(); polling.current = null; setJob('') }}>Cancelar o preparo</button>}
      <label>{timeline ? 'Quadro da sequência' : 'Quadro do trecho'}<input type="range" min={0} max={slider.length - 1} step={1} value={slider.at} onChange={event => { setPlaying(false); slider.onGo(event.target.valueAsNumber) }} /></label>
      <output>{slider.at} de {slider.length - 1} · {(slider.at / 30).toFixed(2).replace('.', ',')} s</output>
    </div>
    {jobFailure && <p role="alert" className="color-note">{jobFailure}</p>}
    {fromServer ? <p className="color-note">A forma de onda e o vetorscópio precisam da prévia ao vivo.</p> : <ColorScopes picture={scopes} before={proposing ? 'como está' : editing === 'sequence' ? 'antes dela' : 'na gravação'} />}
  </section>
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
        (reason: unknown) => { if (!controller.signal.aborted) setFailure(reasonOf(reason).replace(/^\w+: ./, start => start.slice(-1).toUpperCase())) })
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
