import { useCallback, useEffect, useRef, useState } from 'react'
import DragHandle from './DragHandle'
import ColorScopes from './ColorScopes'
import type { ScopePicture } from './ColorScopes'
import { API, isRefusal, request } from './projectMedia'
import { fetchPicture, fetchTables } from './sequenceColorApi'
import { latestOnly } from './sequenceColorLive'
import { ColorStage } from './sequenceColorStage'
import { jsonPost, reviewIsActive, reviewStatusText } from './sequenceReviewApi'
import type { ReviewJob } from './sequenceReviewApi'
import { clamp } from './sequenceColor'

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
  /** The grade as text, or null for none. */
  grade: string | null
  dropping: boolean; onDrop: (pixels: number[][]) => void; onCancelDrop: () => void
  /** The server took this grade, or refused it and said why. */
  onAnswer: (grade: string | null, refusal: string) => void
}

type Compare = 'after' | 'split' | 'before'

/** The picture of the segment with the colour being chosen (docs/index.html#cor-tela). */
export default function ColorPreview({ path, revisionId, segment, item, frame, onFrame, offset, grade, dropping, onDrop, onCancelDrop, onAnswer }: Props) {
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
  const [answer, setAnswer] = useState<{ grade: string | null; clock: number } | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [compare, setCompare] = useState<Compare>('after')
  const [split, setSplit] = useState(.5)
  const [clipping, setClipping] = useState(false)
  const [scopes, setScopes] = useState<ScopePicture | null>(null)
  const [drawn, setDrawn] = useState<{ before: string; after: string }>({ before: '', after: '' })
  const [aim, setAim] = useState({ x: .5, y: .5 })
  const [clip, setClip] = useState<{ start: number; url: string } | null>(null)
  const [started, setPlaying] = useState(false)
  // The dropper reads the still picture.
  const playing = started && !dropping
  const [job, setJob] = useState('')
  const [jobFailure, setJobFailure] = useState('')
  const fromServer = Boolean(plain) || lost
  const picture = `${path}/revisions/${revisionId}/segments/${segment.id}/color/frame?frame=${segment.startFrame + frame}`

  // Read by the callbacks, which live as long as the panel.
  const view = useRef({ split: 0, clipping: false })
  const scoping = useRef(0)
  const answered = useRef(onAnswer)
  const moveTo = useRef(onFrame)
  useEffect(() => { answered.current = onAnswer; moveTo.current = onFrame })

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
  type Ask = { grade: string | null; clock: number; at: number }
  const colors = useRef<ReturnType<typeof latestOnly<Ask, Awaited<ReturnType<typeof fetchTables>>>> | null>(null)
  useEffect(() => {
    const live = latestOnly<Ask, Awaited<ReturnType<typeof fetchTables>>>((ask, signal) => (ask.grade === null ? Promise.resolve([]) : fetchTables(path, ask.grade, ask.clock, signal)), {
      done: (tables, ask) => {
        try { stage.current?.setTables(tables) } catch (reason) { setPlain((reason as Error).message) }
        draw()
        // How long the hand waited, for who measures the panel in the browser.
        if (canvas.current) canvas.current.dataset.waited = (performance.now() - ask.at).toFixed(1)
        setColorFailure('')
        setAnswer(ask)
        answered.current(ask.grade, '')
      },
      failed: (error, ask) => {
        // A refusal is about the colour, and who says it is the control that caused it. Anything else is the connection.
        if (isRefusal(error)) { setColorFailure(''); setAnswer(ask); answered.current(ask.grade, (error as Error).message) } else setColorFailure((error as Error).message)
      },
    })
    colors.current = live
    return () => live.cancel()
  }, [path, draw])
  useEffect(() => {
    colors.current?.ask({ grade, clock: offset + frame, at: performance.now() })
  }, [grade, offset, frame, attempt, path, draw])

  useEffect(() => {
    view.current = { split: compare === 'after' ? 0 : compare === 'before' ? 1 : split, clipping }
    stage.current?.draw(view.current)
  }, [compare, split, clipping])

  // ---- Without the card: both pictures come from the server ----
  const servers = useRef<ReturnType<typeof latestOnly<{ url: string; grade: string | null; clock: number }, [Blob, Blob]>> | null>(null)
  useEffect(() => {
    if (!fromServer) return
    let shown: string[] = []
    const live = latestOnly<{ url: string; grade: string | null; clock: number }, [Blob, Blob]>(({ url, grade: chosen, clock }, signal) => {
      const before = fetchPicture(url, signal)
      return Promise.all([before, chosen === null ? before : fetchPicture(`${url}&clock=${clock}`, signal, chosen)])
    }, {
      done: ([before, after]) => {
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
  useEffect(() => { if (fromServer) servers.current?.ask({ url: picture, grade, clock: offset + frame }) }, [fromServer, picture, grade, offset, frame, attempt])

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
      setClip({ start, url })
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
    if (clip && player && frame >= clip.start && frame < clip.start + LONGEST) {
      // At the end it plays again from the beginning.
      const from = frame >= Math.min(length, clip.start + LONGEST) - 1 ? 0 : frame - clip.start
      if (Math.abs(player.currentTime * 30 - from) > 1) player.currentTime = from / 30
      setPlaying(true)
    } else void prepare()
  }

  function drop(at: { x: number; y: number }) {
    const image = bitmap.current
    // Not here yet: it is asked for again, and the line above the picture says that it is loading.
    if (!image) { setShown(''); setAttempt(attempt + 1); return }
    const small = new OffscreenCanvas(2 * DROP + 1, 2 * DROP + 1).getContext('2d', { willReadFrequently: true })!
    const [x, y] = [clamp(Math.floor(at.x * image.width), DROP, image.width - DROP - 1), clamp(Math.floor(at.y * image.height), DROP, image.height - DROP - 1)]
    small.drawImage(image, DROP - x, DROP - y)
    const { data } = small.getImageData(0, 0, 2 * DROP + 1, 2 * DROP + 1)
    onDrop(Array.from({ length: data.length / 4 }, (_, index) => [data[4 * index], data[4 * index + 1], data[4 * index + 2]]))
  }

  const dividing = compare === 'split'
  const waitsPicture = !playing && shown !== picture && !failure
  const waitsColor = !colorFailure && (answer?.grade !== grade || answer.clock !== offset + frame)
  const status = lost ? 'A placa de vídeo parou de responder. A imagem com cor vem do servidor até ela voltar.' :
    plain ? `Sem prévia ao vivo neste navegador: a imagem com cor vem do servidor, um pouco mais devagar. ${plain}` :
      job ? `Preparando o vídeo do trecho: ${job}` : playing ? 'Em movimento' : waitsPicture ? 'Carregando a imagem…' : waitsColor ? 'Aplicando a cor…' : 'Prévia ao vivo'
  return <section className="color-preview" aria-label="Prévia da cor" data-standing={(size && size.height > size.width) || undefined}>
    <div className="color-toolbar">
      {/* In the place of the other buttons: over the picture it would cover what has to be pointed at. */}
      {dropping ? <div className="color-row"><p role="status">Clique em algo que devia ser cinza ou branco na cena.</p>
        <button type="button" className="mini-button" onClick={() => drop(aim)}>Usar o ponto marcado</button>
        <button type="button" className="mini-button" onClick={onCancelDrop}>Cancelar</button></div> : <>
      <div className="color-row" role="group" aria-label="Antes e depois">
        {([['after', 'Com a cor'], ['split', 'Dividir'], ['before', 'Sem a cor']] as const).map(([key, label]) =>
          <button key={key} type="button" className="mini-button" aria-pressed={compare === key} onClick={() => setCompare(key)}>{label}</button>)}
      </div>
      <button type="button" className="mini-button" aria-pressed={clipping} disabled={fromServer} onClick={() => setClipping(!clipping)}
        title="Pinta de vermelho as luzes sem detalhe e de azul as sombras sem detalhe">Mostrar cortes de luz e sombra</button>
      </>}
      <p className="color-status" role="status">{status}</p>
    </div>
    <div className="color-stage">
      <div className="color-picture" ref={box} data-dropping={dropping || undefined} style={size ? { aspectRatio: `${size.width} / ${size.height}`, '--picture-ratio': size.width / size.height } as React.CSSProperties : undefined}
        onClick={event => {
          if (!dropping) return
          const { left, top, width, height } = event.currentTarget.getBoundingClientRect()
          const at = { x: clamp((event.clientX - left) / width, 0, 1), y: clamp((event.clientY - top) / height, 0, 1) }
          setAim(at)
          drop(at)
        }}>
        {/* Behind the canvas, not `hidden`: of a video that has no place on the page the browser only gives a few frames a second. */}
        {clip && <video ref={video} src={clip.url} muted playsInline tabIndex={-1} aria-hidden="true"
          // The last frames may end without a callback of their own.
          onEnded={() => { setPlaying(false); onFrame(Math.min(length, clip.start + LONGEST) - 1) }} />}
        <canvas ref={canvas} hidden={fromServer} role="img" aria-label={compare === 'before' ? 'Quadro do trecho sem a cor' : 'Quadro do trecho com a cor'} />
        {fromServer && drawn.after && <>
          <img src={compare === 'before' ? drawn.before : drawn.after} alt={compare === 'before' ? 'Quadro do trecho sem a cor' : 'Quadro do trecho com a cor'} />
          {dividing && <img src={drawn.before} alt="" style={{ clipPath: `inset(0 ${(1 - split) * 100}% 0 0)` }} />}
        </>}
        {dividing && !dropping && <>
          <span className="color-split" style={{ left: `${split * 100}%` }} aria-hidden="true" />
          <span className="color-side" aria-hidden="true">Sem a cor</span><span className="color-side is-after" aria-hidden="true">Com a cor</span>
          <DragHandle box={box} shape="across" at={{ x: split, y: .5 }} label="Linha que divide antes e depois" now={Math.round(split * 100)} min={0} max={100} text={`${Math.round(split * 100)}% sem a cor`}
            onDrag={at => setSplit(clamp(at.x, 0, 1))} onNudge={right => setSplit(clamp(split + right / 100, 0, 1))} />
        </>}
        {dropping && <DragHandle box={box} at={aim} label="Ponto que devia ser cinza ou branco" now={Math.round(aim.x * 100)} min={0} max={100}
          text={`${Math.round(aim.x * 100)}% da largura, ${Math.round(aim.y * 100)}% da altura`} onDrag={at => setAim({ x: clamp(at.x, 0, 1), y: clamp(at.y, 0, 1) })}
          onNudge={(right, up) => setAim({ x: clamp(aim.x + right / 100, 0, 1), y: clamp(aim.y - up / 100, 0, 1) })} />}
      </div>
      {(failure || colorFailure) && <div className="color-failure" role="alert"><p>{failure || colorFailure}</p>
        <button type="button" className="secondary" onClick={() => { setFailure(''); setColorFailure(''); setAttempt(attempt + 1) }}>Tentar de novo</button></div>}
    </div>
    <div className="color-time">
      {!plain && <button type="button" className="secondary" disabled={!item || lost || Boolean(job)} onClick={play}>{playing ? 'Pausar' : 'Ver em movimento'}</button>}
      {job && <button type="button" className="mini-button" onClick={() => { polling.current?.abort(); polling.current = null; setJob('') }}>Cancelar o preparo</button>}
      <label>Quadro do trecho<input type="range" min={0} max={length - 1} step={1} value={frame} onChange={event => { setPlaying(false); onFrame(event.target.valueAsNumber) }} /></label>
      <output>{frame} de {length - 1} · {(frame / 30).toFixed(2).replace('.', ',')} s</output>
    </div>
    {jobFailure && <p role="alert" className="color-note">{jobFailure}</p>}
    {fromServer ? <p className="color-note">A forma de onda e o vetorscópio precisam da prévia ao vivo.</p> : <ColorScopes picture={scopes} />}
  </section>
}
