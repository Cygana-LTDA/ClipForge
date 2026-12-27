/**
 * Browser side of the box around the spoken word: the same movement as `SequenceWordCaptions.EntranceScale` in C#
 * (docs/index.html#legenda-caixa). The fixture word-box.json keeps them together.
 */
export type WordBox = {
  color: string; radius: number; paddingX: number; paddingY: number; moveFrames: number; overshoot: number
  border?: number; enterScale?: number
}
export type WordHighlight = { color: string; scale: number; box?: WordBox }

export function entranceScale(from: number, scale: number, overshoot: number, moveFrames: number, frame: number) {
  if (frame >= moveFrames) return scale
  const rise = .6
  const time = (Math.max(0, frame) + 1) / (moveFrames + 1)
  const peak = scale + overshoot
  if (time < rise) return from + (peak - from) * (1 - (1 - time / rise) ** 3)
  const settling = (time - rise) / (1 - rise)
  return peak + (scale - peak) * settling * settling * (3 - 2 * settling)
}

export type PreviewText = { words: string[]; perBlock: number; size: number; color: string; weight: number; outline: number }
type Drawing = Pick<CanvasRenderingContext2D, 'measureText'>
export type PlacedWord = { text: string; x: number; width: number }

/** Room beside each word, as the render keeps it: whichever word is lit, the others stay where they are. */
export function placeWords(context: Drawing, words: string[], highlight: WordHighlight, outline: number): PlacedWord[] {
  const box = highlight.box
  const space = context.measureText(' ').width
  const widths = words.map(word => context.measureText(word).width)
  const room = widths.map(width => {
    const half = width / 2 + (box?.paddingX ?? 0)
    const settled = highlight.scale * half - width / 2
    return box ? Math.max(settled + outline, (highlight.scale + box.overshoot) * half - width / 2 + outline + 6 - space) : settled
  })
  let x = 0
  const placed = words.map((text, index) => {
    const at = { text, x, width: widths[index] }
    x += widths[index] + space + Math.max(room[index], room[index + 1] ?? 0)
    return at
  })
  const last = placed[placed.length - 1]
  const total = last ? last.x + last.width : 0
  return placed.map(word => ({ ...word, x: word.x - total / 2 }))
}
