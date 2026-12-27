import type { WordHighlight } from './sequenceWordBox'

/**
 * Browser side of `CaptionContrast` in C# (docs/index.html#legenda-contraste): the same limits while the colours are being
 * chosen. The fixture caption-contrast.json keeps them together. It only says what is hard to see; the person decides.
 */
export type CaptionColors = { text: string | null; spoken: string | null; box: string | null; hollow: boolean; outline: number }
export type WeakPair = { pair: 'spoken-box' | 'text-video' | 'spoken-video' | 'box-video' | 'border-video'; color: string; against: string; contrast: number }

const overBox = 3
const overVideo = 1.6
const shapeDistance = 90
const enoughOutline = 2

const channels = (color: string) => [1, 3, 5].map(at => parseInt(color.slice(at, at + 2), 16))
function luminance(color: string) {
  const [r, g, b] = channels(color).map(value => value / 255 <= .04045 ? value / 255 / 12.92 : ((value / 255 + .055) / 1.055) ** 2.4)
  return .2126 * r + .7152 * g + .0722 * b
}
export function ratio(first: string, second: string) {
  const [a, b] = [luminance(first), luminance(second)]
  return (Math.max(a, b) + .05) / (Math.min(a, b) + .05)
}
const distance = (first: string, second: string) => {
  const other = channels(second)
  return Math.hypot(...channels(first).map((value, index) => value - other[index]))
}

/** Each weak pair once, at its worst frame, with the number of frames where it is weak. */
export function weakPairs(colors: CaptionColors, video: string[]): (WeakPair & { frames: number })[] {
  const found = new Map<string, WeakPair & { frames: number }>()
  const add = (weak: WeakPair) => {
    const known = found.get(weak.pair)
    found.set(weak.pair, { ...(known && known.contrast <= weak.contrast ? known : weak), frames: (known?.frames ?? 0) + 1 })
  }
  const { text, spoken, box, hollow, outline } = colors
  if (spoken && box && !hollow && ratio(spoken, box) < overBox) add({ pair: 'spoken-box', color: spoken, against: box, contrast: ratio(spoken, box) })
  for (const back of video) {
    const letters = (pair: WeakPair['pair'], color: string) => {
      const contrast = ratio(color, back)
      if (contrast < overVideo && !(outline >= enoughOutline && ratio(color, '#000000') >= overBox)) add({ pair, color, against: back, contrast })
    }
    if (text) letters('text-video', text)
    if (spoken && (!box || hollow)) letters('spoken-video', spoken)
    if (box && ratio(box, back) < overVideo && distance(box, back) < shapeDistance)
      add({ pair: hollow ? 'border-video' : 'box-video', color: box, against: back, contrast: ratio(box, back) })
  }
  return [...found.values()]
}

/** What the form asks for, or null when the background of the line covers the video. */
export function formColors(highlight: WordHighlight, type: { color: string; outline: number; box: boolean } | null): CaptionColors | null {
  if (type?.box) return null
  const box = type ? highlight.box : undefined
  return { text: type?.color ?? null, spoken: highlight.color, box: box?.color ?? null, hollow: box?.border !== undefined, outline: type?.outline ?? 4 }
}

export function weakText(weak: WeakPair & { frames: number }, measured: number) {
  const contrast = weak.contrast.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  const part = { 'spoken-box': 'A palavra falada', 'spoken-video': 'A palavra falada', 'text-video': 'O texto da legenda',
    'box-video': 'A caixa', 'border-video': 'O contorno da caixa' }[weak.pair]
  return weak.pair === 'spoken-box' ? `${part} quase some na cor da caixa (contraste ${contrast}, e abaixo de 3 fica difícil de ler).`
    : `${part} quase some no fundo do vídeo ${measured === 1 ? 'no quadro medido' : `em ${weak.frames} de ${measured} quadros medidos`} (contraste ${contrast}).`
}

/** Median of each channel, as the server measures the picture behind the block. */
export function medianColor(pixels: Uint8ClampedArray) {
  const middle = [0, 1, 2].map(channel => {
    const counts = new Uint32Array(256)
    for (let at = channel; at < pixels.length; at += 4) counts[pixels[at]] += 1
    const half = Math.ceil(pixels.length / 8)
    let value = 0
    for (let seen = counts[0]; seen < half; seen += counts[value]) value += 1
    return value
  })
  return '#' + middle.map(value => value.toString(16).padStart(2, '0')).join('')
}
