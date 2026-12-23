import { useEffect, useRef, useState } from 'react'
import type { FinishCapabilities } from './sequenceAssembly'
import { readHighlight } from './sequenceFinishForm'
import { entranceScale, placeWords } from './sequenceWordBox'
import type { WordHighlight } from './sequenceWordBox'

const sample = 'cada palavra falada acende na sua hora'
const framesPerWord = 14

/** Colour, size and box of the word being spoken, with the movement playing beside the fields. */
export default function SequenceHighlightFields({ initial, capabilities, styled, cues }: {
  initial?: WordHighlight; capabilities: FinishCapabilities['wordCaptions']; styled: boolean
  /** Texts of the captions this segment already has, for the preview. */
  cues: string[]
}) {
  const [boxed, setBoxed] = useState(Boolean(initial?.box))
  const [hollow, setHollow] = useState(initial?.box?.border !== undefined)
  const [enter, setEnter] = useState(initial?.box?.enterScale !== undefined)
  const { box } = capabilities
  const from = initial?.box
  const field = (label: string, name: string, value: number, min: number, max: number, step: number | 'any' = 'any') =>
    <label>{label}<input name={name} type="number" min={min} max={max} step={step} defaultValue={value} required /></label>
  return <>
    <div className="assembly-pair">
      <label>Cor da palavra falada<input name="highlightColor" type="color" defaultValue={initial?.color ?? '#ffffff'} /></label>
      {field('Tamanho da palavra falada (%)', 'highlightScale', Math.round((initial?.scale ?? 1) * 100), 100, capabilities.maxHighlightScale * 100)}
    </div>
    <label className="assembly-check"><input type="checkbox" name="wordBox" checked={boxed}
      onChange={event => setBoxed(event.target.checked)} /> Pôr uma caixa em volta da palavra falada</label>
    {boxed && <>
      {!styled && <p role="alert">A caixa precisa de «Personalizar tipografia das legendas» ligado, sem «Fundo do texto».</p>}
      <div className="assembly-pair">
        <label>Cor da caixa<input name="boxColor" type="color" defaultValue={from?.color ?? '#000000'} /></label>
        {field('Cantos arredondados (px)', 'boxRadius', from?.radius ?? 12, 0, box.maxRadius)}
        {field('Folga nos lados (px)', 'boxPaddingX', from?.paddingX ?? 14, 0, box.maxPadding)}
        {field('Folga em cima e embaixo (px)', 'boxPaddingY', from?.paddingY ?? 4, 0, box.maxPadding)}
        {field('Duração do movimento (quadros)', 'boxMoveFrames', from?.moveFrames ?? 6, 0, box.maxMoveFrames, 1)}
        {field('Quanto passa do tamanho antes de assentar (%)', 'boxOvershoot', Math.round((from?.overshoot ?? .1) * 100), 0, box.maxOvershoot * 100)}
      </div>
      <label className="assembly-check"><input type="checkbox" name="boxHollow" checked={hollow}
        onChange={event => setHollow(event.target.checked)} /> Só o contorno da caixa</label>
      {hollow && field('Espessura do contorno (px)', 'boxBorder', from?.border ?? 6, 2, box.maxBorder)}
      <label className="assembly-check"><input type="checkbox" name="boxEnter" checked={enter}
        onChange={event => setEnter(event.target.checked)} /> Palavra sozinha na tela entra menor</label>
      {enter && field('Tamanho ao entrar (%)', 'boxEnterScale', Math.round((from?.enterScale ?? .7) * 100), box.minEnterScale * 100, 100)}
    </>}
    <HighlightPreview cues={cues} />
  </>
}

/**
 * The movement over a flat colour, read from the form on every frame, so nothing has to be saved to try a value. The words and the
 * timing are only an illustration; the exact frames come from the review, which is the render itself.
 */
function HighlightPreview({ cues }: { cues: string[] }) {
  const canvas = useRef<HTMLCanvasElement>(null)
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
    // Someone who asked for less motion sees the settled word.
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const draw = (now: number) => {
      request = requestAnimationFrame(draw)
      const data = new FormData(form)
      const styled = data.has('customCaptions')
      const highlight = readHighlight(data)
      const size = Number(data.get('captionSize')) || 64
      const outline = styled ? Number(data.get('captionOutline')) + Number(data.get('captionShadow')) : 4
      // The render's grid: one drawing for each frame of the 30 fps clip.
      // The first callback can carry the time of a frame that began before this effect ran.
      const clock = Math.floor(Math.max(0, now - began) * 30 / 1000)
      const { at, index } = words[Math.floor(clock / framesPerWord) % words.length]
      const { width, height } = context.canvas
      const uneven = [highlight.scale, ...Object.values(highlight.box ?? {})].some(value => typeof value === 'number' && !Number.isFinite(value))
      if (uneven) return
      context.setTransform(1, 0, 0, 1, 0, 0)
      context.clearRect(0, 0, width, height)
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
  }, [alone, cues.length, texts])
  return <figure className="word-box-preview">
    <canvas ref={canvas} width={1080} height={300} role="img" aria-label="Exemplo do movimento da palavra falada com estes valores" />
    <figcaption>Exemplo com estes valores, com a fonte do navegador. Os quadros exatos saem na prévia da revisão.</figcaption>
  </figure>
}
