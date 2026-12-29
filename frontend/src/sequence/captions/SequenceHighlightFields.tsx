import { useEffect, useRef, useState } from 'react'
import type { FinishCapabilities, FinishType } from '../base/sequenceAssembly'
import NumberField from '../base/NumberField'
import { formColors, medianColor, weakPairs, weakText } from './captionContrast'
import { requestResponse } from '../../shared/projectMedia'
import { readHighlight } from '../base/sequenceFinishForm'
import { entranceScale, placeWords } from './sequenceWordBox'
import type { WordHighlight } from './sequenceWordBox'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { TimeField } from '../base/SequenceTimeFields'

const sample = 'cada palavra falada acende na sua hora'
const framesPerWord = 14

/** Colour, size and box of the word being spoken, with the movement playing beside the fields. */
export default function SequenceHighlightFields({ initial, capabilities, resting, styled, cues, background }: {
  initial?: WordHighlight; capabilities: FinishCapabilities['wordCaptions']; styled: boolean
  /** The caption of this screen when nobody styled it. */
  resting: FinishType
  /** Texts of the captions this segment already has, for the preview. */
  cues: string[]
  /** Address of the frames of this stretch without captions, side by side. */
  background?: string
}) {
  const [boxed, setBoxed] = useState(Boolean(initial?.box))
  const [hollow, setHollow] = useState(initial?.box?.border !== undefined)
  const [enter, setEnter] = useState(initial?.box?.enterScale !== undefined)
  const { box } = capabilities
  const from = initial?.box
  const field = (label: string, name: string, value: number, min: number, max: number) => <NumberField label={label} name={name} initial={value} min={min} max={max} />
  return <>
    <div className="assembly-pair">
      <label>Cor da palavra falada<input name="highlightColor" type="color" defaultValue={initial?.color ?? '#ffffff'} /></label>
      {field('Tamanho da palavra falada (%)', 'highlightScale', Math.round((initial?.scale ?? 1) * 100), 100, capabilities.maxHighlightScale * 100)}
    </div>
    <label className="assembly-check"><input type="checkbox" name="wordBox" checked={boxed}
      onChange={event => setBoxed(event.target.checked)} /> Pôr uma caixa em volta da palavra falada</label>
    {boxed && <>
      {!styled && <p role="alert">A caixa precisa de «Escolher a letra das legendas deste trecho» ligado, sem «Fundo atrás do texto».</p>}
      <div className="assembly-pair">
        <label>Cor da caixa<input name="boxColor" type="color" defaultValue={from?.color ?? '#000000'} /></label>
        {field('Cantos arredondados', 'boxRadius', from?.radius ?? 12, 0, box.maxRadius)}
        {field('Folga nos lados', 'boxPaddingX', from?.paddingX ?? 14, 0, box.maxPadding)}
        {field('Folga em cima e embaixo', 'boxPaddingY', from?.paddingY ?? 4, 0, box.maxPadding)}
        <TimeField label="O movimento dura" name="boxMoveFrames" initial={from?.moveFrames ?? 6} max={box.maxMoveFrames} />
        {field('Quanto passa do tamanho antes de assentar (%)', 'boxOvershoot', Math.round((from?.overshoot ?? .1) * 100), 0, box.maxOvershoot * 100)}
      </div>
      <label className="assembly-check"><input type="checkbox" name="boxHollow" checked={hollow}
        onChange={event => setHollow(event.target.checked)} /> Só o contorno da caixa</label>
      {hollow && field('Espessura do contorno', 'boxBorder', from?.border ?? 6, 2, box.maxBorder)}
      <label className="assembly-check"><input type="checkbox" name="boxEnter" checked={enter}
        onChange={event => setEnter(event.target.checked)} /> Palavra sozinha na tela entra menor</label>
      {enter && field('Tamanho ao entrar (%)', 'boxEnterScale', Math.round((from?.enterScale ?? .7) * 100), box.minEnterScale * 100, 100)}
    </>}
    <HighlightPreview cues={cues} background={background} resting={resting} />
  </>
}

/** The frames behind the captions, or null while there is none to show. */
function useBackground(address?: string) {
  const [loaded, setLoaded] = useState<{ address: string; image: HTMLImageElement | null }>()
  useEffect(() => {
    if (!address) return
    const request = new AbortController()
    let url = ''
    // Read as a file: pixels of an image from another origin could be drawn but not measured.
    void (async () => {
      try {
        const answer = await requestResponse(address, { signal: request.signal })
        url = URL.createObjectURL(await answer.blob())
        const image = new Image()
        image.src = url
        await image.decode()
        if (!request.signal.aborted) setLoaded({ address, image })
      } catch { if (!request.signal.aborted) setLoaded({ address, image: null }) }
    })()
    return () => { request.abort(); URL.revokeObjectURL(url) }
  }, [address])
  return !address ? null : loaded?.address === address ? loaded.image : undefined
}

/**
 * The movement over the frames of the stretch, read from the form on every frame, so nothing has to be saved to try a value. The
 * words and the timing are only an illustration; the exact frames come from the review, which is the render itself.
 */
function HighlightPreview({ cues, background, resting }: { cues: string[]; background?: string; resting: FinishType }) {
  const { format } = useSequenceScreen()
  // The width shown: the whole screen in the vertical, the middle of it, where captions go, in the horizontal.
  const shown = format.captionArea ? format.captionArea.right - format.captionArea.left : format.width
  const canvas = useRef<HTMLCanvasElement>(null)
  const picture = useBackground(background)
  const [weak, setWeak] = useState<string[]>([])
  const texts = cues.length ? cues.slice(0, 6).join('\n') : sample
  const alone = cues.length > 0 && cues.every(cue => !cue.trim().includes(' '))
  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    const form = canvas.current?.closest('form')
    if (!context || !form) return
    const blocks = alone || cues.length ? texts.split('\n').map(text => text.split(/\s+/).filter(Boolean).slice(0, 4)) :
      [sample.split(' ').slice(0, 3), sample.split(' ').slice(3)]
    const words = blocks.flatMap((block, at) => block.map((_, index) => ({ at, index })))
    const began = performance.now()
    let request = 0
    const { width, height } = context.canvas
    // Each frame has the shape of the screen; the strip shown is the height where the captions of the form are.
    const shotWidth = picture ? picture.naturalHeight * format.width / format.height : 0
    const shot = picture ? { width: shotWidth, count: Math.max(1, Math.round(picture.naturalWidth / shotWidth)) } : null
    const probe = shot && document.createElement('canvas').getContext('2d', { willReadFrequently: true })
    let judged = ''
    const strip = (target: CanvasRenderingContext2D, index: number, middle: number) => {
      if (!picture || !shot) return
      const zoom = shot.width / format.width
      const top = Math.min(format.height - height, Math.max(0, middle - height / 2)) * zoom
      target.drawImage(picture, index * shot.width + (format.width - width) / 2 * zoom, top, width * zoom, height * zoom, 0, 0, target.canvas.width, target.canvas.height)
    }
    const judge = (data: FormData, highlight: WordHighlight, middle: number, size: number) => {
      const type = data.has('customCaptions') ? { color: String(data.get('captionColor')), box: data.has('captionBox'),
        outline: Number(data.get('captionOutline')) + Number(data.get('captionShadow')) } : null
      const asked = JSON.stringify([highlight, type, middle, size])
      if (asked === judged) return
      judged = asked
      const colors = formColors(highlight, type)
      const behind: string[] = []
      if (probe && shot) {
        const [across, down] = [width / 4, height / 4];
        [probe.canvas.width, probe.canvas.height] = [across, down]
        for (let index = 0; index < shot.count; index++) {
          strip(probe, index, middle)
          // The height of the words, in the middle 80% of the width.
          const tall = Math.min(down, Math.max(4, Math.round(size * 1.2 / 4)))
          behind.push(medianColor(probe.getImageData(Math.round(across * .1), Math.round((down - tall) / 2), Math.round(across * .8), tall).data))
        }
      }
      const next = colors ? weakPairs(colors, behind).map(item => weakText(item, behind.length)) : []
      setWeak(now => now.join() === next.join() ? now : next)
    }
    // Someone who asked for less motion sees the settled word.
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const draw = (now: number) => {
      request = requestAnimationFrame(draw)
      const data = new FormData(form)
      const styled = data.has('customCaptions')
      const highlight = readHighlight(data)
      const size = Number(data.get('captionSize')) || resting.size
      const outline = styled ? Number(data.get('captionOutline')) + Number(data.get('captionShadow')) : 4
      // The render's grid: one drawing for each frame of the 30 fps clip.
      // The first callback can carry the time of a frame that began before this effect ran.
      const clock = Math.floor(Math.max(0, now - began) * 30 / 1000)
      const { at, index } = words[Math.floor(clock / framesPerWord) % words.length]
      const uneven = [highlight.scale, ...Object.values(highlight.box ?? {})].some(value => typeof value === 'number' && !Number.isFinite(value))
      if (uneven) return
      context.setTransform(1, 0, 0, 1, 0, 0)
      context.clearRect(0, 0, width, height)
      const middle = (styled ? Number(data.get('captionY')) : resting.y) - size * .6
      judge(data, highlight, middle, size)
      if (shot) strip(context, at % shot.count, middle)
      context.font = `${data.has('captionHeavy') ? 900 : styled && !data.has('captionBold') ? 400 : 700} ${size * .9}px Arial, sans-serif`
      context.textAlign = 'center'
      context.textBaseline = 'alphabetic'
      context.lineJoin = 'round'
      const placed = placeWords(context, blocks[at], highlight, outline)
      const last = placed[placed.length - 1]
      const shrink = Math.min(1, (width - 60) / ((last.x + last.width) * 2 + 80))
      context.setTransform(shrink, 0, 0, shrink, width / 2, height / 2)
      const color = styled ? String(data.get('captionColor')) : '#ffffff'
      placed.forEach((word, position) => { if (position !== index) letters(word.text, word.x + word.width / 2, 1, color, outline) })
      const lit = placed[index]
      const box = highlight.box
      const scale = box && !calm ? entranceScale(placed.length === 1 ? box.enterScale ?? 1 : 1, highlight.scale, box.overshoot, box.moveFrames,
        clock % framesPerWord) : highlight.scale
      if (box) {
        const [w, h] = [scale * (lit.width + 2 * box.paddingX), scale * (size + 2 * box.paddingY)]
        const inset = (box.border ?? 0) * scale / 2
        context.beginPath()
        context.roundRect(lit.x + lit.width / 2 - w / 2 + inset, -h / 2 + inset, w - 2 * inset, h - 2 * inset, Math.max(0, box.radius * scale - inset))
        if (box.border === undefined) { context.fillStyle = box.color; context.fill() }
        else { context.strokeStyle = box.color; context.lineWidth = box.border * scale; context.stroke() }
      }
      letters(lit.text, lit.x + lit.width / 2, scale, highlight.color, box && box.border === undefined ? 0 : outline)

      function letters(text: string, x: number, scale: number, color: string, outline: number) {
        if (!context) return
        context.save()
        context.translate(x, 0)
        context.scale(scale, scale)
        if (outline > 0) { context.strokeStyle = '#000'; context.lineWidth = outline * 2; context.strokeText(text, 0, size * .32) }
        context.fillStyle = color
        context.fillText(text, 0, size * .32)
        context.restore()
      }
    }
    request = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(request)
  }, [alone, cues.length, format, picture, resting, texts])
  return <figure className="word-box-preview">
    <canvas ref={canvas} width={shown} height={300} role="img" aria-label="Exemplo do movimento da palavra falada com estes valores" />
    <figcaption>{picture ? 'Exemplo sobre imagens deste trecho, na altura da legenda.' : picture === undefined ? 'Buscando imagens deste trecho…' :
      'Exemplo sobre cinza: ainda não há imagem deste trecho para mostrar.'} A fonte é a do navegador. O resultado exato sai em «Assistir a um pedaço».</figcaption>
    {weak.length > 0 && <ul className="word-box-weak" role="status" aria-label="Cores difíceis de ver">
      {weak.map(text => <li key={text}>{text}</li>)}
      <li>Você decide: o vídeo sai com as cores que escolher.</li>
    </ul>}
  </figure>
}
