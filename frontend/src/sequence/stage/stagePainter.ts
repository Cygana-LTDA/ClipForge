/** Draws a frame of the sequence on a canvas: the pictures of stagePlan.ts, one over the other, and the text of stageText.ts. */
import type { VideoFinish } from '../base/sequenceAssembly'
import { fitted, laid, movement } from './stageMotion.ts'
import type { Size } from './stageMotion'
import type { Letters, Measure, Run, TextEvent } from './stageLetters'

/**
 * `shape`: the size by which it is laid on the screen, when that is not the one that the browser gives it. `clear`: the same picture with its see-through
 * parts, when `source` has them filled.
 */
export type Picture = { source: CanvasImageSource; size: Size; shape?: Size; clear?: CanvasImageSource }
/** What is ready to be drawn, from the bottom to the top. */
export type Drawn =
  | { kind: 'recorded'; picture: Picture; finish: VideoFinish; clock: number; opacity: number; shift: number }
  | { kind: 'plate'; color: string }
  | { kind: 'cover'; picture: Picture; fit?: string; background?: string }
  | { kind: 'whole'; picture: Picture; opacity: number }

const canvasOf = ({ width, height }: Size) => {
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(width))
  canvas.height = Math.max(1, Math.round(height))
  return canvas.getContext('2d')!
}
/** The background of the render is a box of 41 pixels ten times over, which is this much of a gaussian, and twice as much for the colour alone. */
const backgroundBlur = 37.4
/** The background is drawn this much smaller: nothing of what is lost there survives the blur. */
const shrunk = 8

// ---- Letters ----

const shapes = new Map<string, { up: number; down: number }>()
/** The size at which a font is measured: its own grid, where the heights that the browser rounds are whole. */
const square = 2048
let ruler: CanvasRenderingContext2D | null = null
const fontOf = ({ family, bold }: Letters, pixels: number) => `${bold ? 'bold ' : ''}${pixels}px "${family}", Arial, sans-serif`
/** The render sizes a text by the height of its line, and the browser by its square: the font says how one becomes the other. */
function shapeOf(letters: Letters) {
  ruler ??= canvasOf({ width: 1, height: 1 })
  const key = `${letters.family} ${letters.bold}`
  let shape = shapes.get(key)
  ruler.font = fontOf(letters, square)
  ruler.fontKerning = 'none'
  if (!shape) {
    const { fontBoundingBoxAscent: up, fontBoundingBoxDescent: down } = ruler.measureText('Hg')
    shape = { up: up / (up + down), down: down / (up + down) }
    shapes.set(key, shape)
    shapes.set(`${key} square`, { up: square / (up + down), down: 0 })
  }
  return { ...shape, size: shapes.get(`${key} square`)!.up }
}
const widths = new Map<string, number>()
export const measureLetters: Measure = (text, letters) => {
  const key = `${letters.family} ${letters.bold} ${text}`
  const { size } = shapeOf(letters)
  let width = widths.get(key)
  if (width === undefined) {
    if (widths.size > 5000) widths.clear()
    width = ruler!.measureText(text).width / square
    widths.set(key, width)
  }
  return width * size * letters.size + letters.tracking * [...text].length
}

export class StagePainter {
  readonly context: CanvasRenderingContext2D
  private readonly screen: Size
  private scale = 1
  /** Canvases for what has to be ready before it is seen through or softened. */
  private readonly spare = new Map<string, CanvasRenderingContext2D>()
  /** The last picture with see-through parts that was joined to its own blur: it stands still for as long as it is on the screen. */
  private through: { of: CanvasImageSource; canvas: HTMLCanvasElement } | null = null
  private text: { key: string; context: CanvasRenderingContext2D } | null = null

  constructor(canvas: HTMLCanvasElement, screen: Size) {
    this.context = canvas.getContext('2d', { alpha: false })!
    this.screen = screen
  }

  /** How many pixels of the canvas there are in one of the finished video. */
  resize(scale: number) {
    const { canvas } = this.context
    const [width, height] = [Math.round(this.screen.width * scale), Math.round(this.screen.height * scale)]
    if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; this.spare.clear(); this.text = null; this.through = null }
    this.scale = width / this.screen.width
  }

  private clean(name: string, size: Size = this.context.canvas): CanvasRenderingContext2D {
    let context = this.spare.get(name)
    if (!context || context.canvas.width !== Math.round(size.width) || context.canvas.height !== Math.round(size.height)) { context = canvasOf(size); this.spare.set(name, context) }
    context.setTransform(1, 0, 0, 1, 0, 0)
    context.globalAlpha = 1
    context.globalCompositeOperation = 'source-over'
    context.filter = 'none'
    context.clearRect(0, 0, context.canvas.width, context.canvas.height)
    return context
  }

  paint(layers: Drawn[], text: TextEvent[]) {
    const { context, scale, screen } = this
    context.setTransform(scale, 0, 0, scale, 0, 0)
    context.globalAlpha = 1
    context.fillStyle = '#000'
    context.fillRect(0, 0, screen.width, screen.height)
    context.imageSmoothingQuality = 'high'
    for (const layer of layers) {
      if (layer.kind === 'plate') { context.fillStyle = layer.color; context.fillRect(0, 0, screen.width, screen.height) }
      else if (layer.kind === 'whole') { context.globalAlpha = layer.opacity; context.drawImage(layer.picture.source, 0, 0, screen.width, screen.height); context.globalAlpha = 1 }
      else if (layer.kind === 'cover') this.cover(layer)
      else this.recorded(layer)
    }
    this.write(text)
  }

  private cover({ picture, fit, background }: Extract<Drawn, { kind: 'cover' }>) {
    const whole = fit === 'fit'
    if (whole && background === 'blur') {
      this.blurred(this.context, picture)
      if (picture.clear) { this.context.drawImage(this.joined(picture, picture.clear), 0, 0, this.screen.width, this.screen.height); return }
    } else { this.context.fillStyle = '#000'; this.context.fillRect(0, 0, this.screen.width, this.screen.height) }
    this.centred(this.context, picture, fitted(picture.size, this.screen, !whole))
  }

  /**
   * The only place where the render looks at the transparency of an image: a picture over its own blur. It mixes the two by how much of each can be seen, and
   * only then lets go of it, which leaves the colour of the mixture with nothing of the black behind.
   */
  private joined(picture: Picture, clear: CanvasImageSource) {
    if (this.through?.of === clear) return this.through.canvas
    const layer = (name: string, draw: (context: CanvasRenderingContext2D, picture: Picture, mask: boolean) => void) => {
      const [filled, mask] = [this.clean(name), this.clean('mask')]
      for (const context of [filled, mask]) { context.setTransform(this.scale, 0, 0, this.scale, 0, 0); context.imageSmoothingQuality = 'high' }
      draw(filled, picture, false)
      draw(mask, { ...picture, source: clear }, true)
      filled.setTransform(1, 0, 0, 1, 0, 0)
      filled.globalCompositeOperation = 'destination-in'
      filled.drawImage(mask.canvas, 0, 0)
      filled.globalCompositeOperation = 'source-over'
      return filled
    }
    const both = layer('through', (context, one, mask) => this.blurred(context, one, mask))
    both.drawImage(layer('front', (context, one) => this.centred(context, one, fitted(picture.size, this.screen, false))).canvas, 0, 0)
    const pixels = both.getImageData(0, 0, both.canvas.width, both.canvas.height)
    // With almost nothing of either, what is left to divide has no colour any more, and the blur that is already there is the answer.
    for (let at = 3; at < pixels.data.length; at += 4) pixels.data[at] = pixels.data[at] > 3 ? 255 : 0
    both.putImageData(pixels, 0, 0)
    this.through = { of: clear, canvas: both.canvas }
    return both.canvas
  }

  private centred(context: CanvasRenderingContext2D, { source }: Picture, { width, height }: Size) {
    context.drawImage(source, (this.screen.width - width) / 2, (this.screen.height - height) / 2, width, height)
  }

  private recorded({ picture: sharp, finish, clock, opacity, shift }: Extract<Drawn, { kind: 'recorded' }>) {
    if (opacity <= 0) return
    // Seen through, the background and the picture fade as one, so they are joined first.
    const joined = opacity < 1 && finish.background !== 'transparent'
    const context = joined ? this.clean('joined') : this.context
    context.setTransform(this.scale, 0, 0, this.scale, joined ? 0 : shift * this.scale, 0)
    context.imageSmoothingQuality = 'high'
    const { screen } = this
    const picture = finish.blur ? this.softened(sharp, finish.blur) : sharp
    const shape = sharp.shape ?? sharp.size
    const place = laid(finish, clock, shape, screen)
    const moved = movement(finish, clock, screen)
    const covered = !moved && place.onScreen.width >= screen.width - .01 && place.onScreen.height >= screen.height - .01
    if (finish.background === 'blur' && !covered) this.blurred(context, picture)
    else if (finish.background !== 'transparent') { context.fillStyle = '#000'; context.fillRect(0, 0, screen.width, screen.height) }
    context.save()
    context.beginPath()
    context.rect(0, 0, screen.width, screen.height)
    context.clip()
    if (!joined) context.globalAlpha = opacity
    if (moved) context.transform(...moved)
    if (place.cut) { context.beginPath(); context.rect(0, 0, screen.width, screen.height); context.clip() }
    const { width, height } = place.onScreen
    context.drawImage(picture.source, place.left * picture.size.width / shape.width, place.top * picture.size.height / shape.height,
      place.width * picture.size.width / shape.width, place.height * picture.size.height / shape.height, (screen.width - width) / 2, (screen.height - height) / 2, width, height)
    context.restore()
    if (joined) {
      this.context.setTransform(1, 0, 0, 1, shift * this.scale, 0)
      this.context.globalAlpha = opacity
      this.context.drawImage(context.canvas, 0, 0)
      this.context.globalAlpha = 1
    }
    this.context.setTransform(this.scale, 0, 0, this.scale, 0, 0)
  }

  /** The recording out of focus. The render does it at the size of the file, so the strength follows the size here. */
  private softened({ source, size, shape }: Picture, strength: number): Picture {
    const smaller = Math.min(1, 1080 / Math.max(size.width, size.height), 2 / strength + .15)
    const context = this.clean('soft', { width: size.width * smaller, height: size.height * smaller })
    const { width, height } = context.canvas
    // The sharp one stays under it: the edge of a softened picture is not see-through.
    context.drawImage(source, 0, 0, width, height)
    context.filter = `blur(${strength * smaller}px)`
    context.drawImage(source, 0, 0, width, height)
    context.filter = 'none'
    return { source: context.canvas, size: { width, height }, shape }
  }

  /** The same picture filling the screen, out of focus. Past its edges it goes on mirrored, as the blur of the render reads it. `mask`: only how much of it can be seen matters. */
  private blurred(context: CanvasRenderingContext2D, { source, size, shape = size }: Picture, mask = false) {
    const { screen } = this
    const [width, height] = [Math.ceil(screen.width / shrunk), Math.ceil(screen.height / shrunk)]
    const margin = Math.ceil(5 * backgroundBlur / shrunk)
    const small = this.clean('small', { width, height })
    small.imageSmoothingQuality = 'high'
    const full = fitted(shape, { width, height }, true)
    small.drawImage(source, (width - full.width) / 2, (height - full.height) / 2, full.width, full.height)
    const wide = this.clean('wide', { width: width + 2 * margin, height: height + 2 * margin })
    for (const column of [-1, 0, 1]) for (const row of [-1, 0, 1]) {
      const [flipX, flipY] = [column ? -1 : 1, row ? -1 : 1]
      wide.setTransform(flipX, 0, 0, flipY, margin + column * width + (column ? width : 0), margin + row * height + (row ? height : 0))
      wide.drawImage(small.canvas, 0, 0)
    }
    const soft = this.clean('background', { width, height })
    // The colour of a video has half of the points of its light, and the same box goes twice as far on it.
    if (!mask) {
      soft.filter = `blur(${2 * backgroundBlur / shrunk}px)`
      soft.drawImage(wide.canvas, -margin, -margin)
      soft.globalCompositeOperation = 'luminosity'
    }
    soft.filter = `blur(${backgroundBlur / shrunk}px)`
    soft.drawImage(wide.canvas, -margin, -margin)
    soft.filter = 'none'
    soft.globalCompositeOperation = 'source-over'
    context.drawImage(soft.canvas, 0, 0, screen.width, screen.height)
  }

  // ---- Text ----

  private write(events: TextEvent[]) {
    if (!events.length) return
    const key = JSON.stringify(events)
    // A caption stands still for many frames, and its outlines are the slowest thing to draw.
    if (this.text?.key !== key) {
      const context = this.clean('text')
      for (const event of events) this.event(context, event)
      this.text = { key, context }
    }
    this.context.setTransform(1, 0, 0, 1, 0, 0)
    this.context.drawImage(this.text.context.canvas, 0, 0)
  }

  private event(target: CanvasRenderingContext2D, event: TextEvent) {
    const { outline, shadow, opacity, plates, box, runs } = event
    const { scale } = this
    /** Something of one opacity: what overlaps inside it does not add up. */
    const seen = (share: number, draw: (context: CanvasRenderingContext2D) => void) => {
      if (share <= 0) return
      const context = share < 1 ? this.clean('share') : target
      context.setTransform(scale, 0, 0, scale, 0, 0)
      draw(context)
      if (context === target) return
      target.setTransform(1, 0, 0, 1, 0, 0)
      target.globalAlpha = share
      target.drawImage(context.canvas, 0, 0)
      target.globalAlpha = 1
    }
    if (box) seen(opacity, context => {
      context.fillStyle = box.color
      context.beginPath()
      context.roundRect(box.left, box.top, box.width, box.height, Math.min(box.radius, box.width / 2, box.height / 2))
      const inside = box.border === undefined ? 0 : Math.min(box.border, Math.min(box.width, box.height) / 2 - .5)
      if (inside) context.roundRect(box.left + inside, box.top + inside, box.width - 2 * inside, box.height - 2 * inside, Math.max(0, Math.min(box.radius - inside, box.width / 2 - inside, box.height / 2 - inside)))
      context.fill('evenodd')
    })
    const behind = (context: CanvasRenderingContext2D, by: number) => {
      context.fillStyle = context.strokeStyle = '#000'
      if (plates) for (const plate of plates) context.fillRect(plate.left + by, plate.top + by, plate.width, plate.height)
      else for (const run of runs) this.letters(context, event.letters, run, by, outline)
    }
    if (shadow) seen(opacity * event.shadowShown, context => behind(context, shadow))
    if (outline || plates) seen(opacity * event.outlineShown, context => {
      behind(context, 0)
      // Seen through, the letters show the picture and not their own outline.
      if (opacity >= 1 || plates) return
      context.globalCompositeOperation = 'destination-out'
      for (const run of runs) this.letters(context, event.letters, run, 0, 0)
      context.globalCompositeOperation = 'source-over'
    })
    seen(opacity, context => { for (const run of runs) { context.fillStyle = run.color; this.letters(context, event.letters, run, 0, 0) } })
  }

  private letters(context: CanvasRenderingContext2D, letters: Letters, run: Run, by: number, outline: number) {
    const { down, size } = shapeOf(letters)
    context.save()
    // It grows from its own middle, and its outline does not.
    context.translate(run.left + run.width / 2 + by, run.bottom - run.size / 2 + by)
    context.scale(run.scale, run.scale)
    context.font = fontOf(letters, size * run.size)
    context.fontKerning = 'none'
    context.textRendering = 'geometricPrecision'
    context.letterSpacing = `${run.tracking}px`
    const [x, y] = [-run.width / 2, run.size / 2 - down * run.size]
    if (outline) {
      context.lineJoin = 'round'
      context.lineWidth = 2 * outline / run.scale
      context.strokeText(run.text, x, y)
    }
    context.fillText(run.text, x, y)
    context.restore()
  }
}
