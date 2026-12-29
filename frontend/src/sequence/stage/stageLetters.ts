/**
 * How the text of a version breaks in lines and where each word goes, as the text library of the render does it (libass, by the styles of
 * SequenceAss.cs). The width of the letters comes from outside: the canvas in the page, a table in the tests.
 */
export type Letters = { family: string; bold: boolean; size: number; tracking: number }
/** The width of a text, spaces included, with the tracking after each letter. */
export type Measure = (text: string, letters: Letters) => number
/** Where the text hangs from its point: its bottom, as a caption, or its middle, as a title. */
export type Hang = 'bottom' | 'middle'
/** Words drawn together. `left` and `bottom` are of their line, whose height is `size`; `scale` grows them around their middle. */
export type Run = { text: string; left: number; bottom: number; width: number; size: number; tracking: number; color: string; scale: number }
export type Box = { left: number; top: number; width: number; height: number; radius: number; color: string; border?: number }
/** One text as it is painted: the shadows first, then the outlines, then the letters. */
export type TextEvent = {
  letters: Letters; runs: Run[]
  outline: number; shadow: number; opacity: number
  /** How much of the outline and of the shadow is seen. A text with a place of its own has both whole. */
  outlineShown: number; shadowShown: number
  /** Behind the whole line, one for each, in the colour of the outline. */
  plates?: { left: number; top: number; width: number; height: number }[]
  /** Around the lit word, below its letters. */
  box?: Box
}

export const pieces = (text: string) => text.split(/\s+/u).filter(Boolean)
/** A text of the render is code there, so these three are written with their lookalikes. */
export const plainText = (text: string) => text.replaceAll('\\', '＼').replaceAll('{', '｛').replaceAll('}', '｝').replace(/\r\n?/g, '\n')

/**
 * The lines of a text: the ones that were written stay, and one that is too wide breaks at its spaces, as late as it can. Then the last word
 * of a line goes to the next one while that leaves the two more alike.
 */
export function brokenLines(text: string, letters: Letters, widest: number, measure: Measure): { text: string; from: number }[] {
  return plainText(text).split('\n').flatMap((written, from) => {
    const words = written.split(' ')
    const lines: string[][] = [[]]
    for (const word of words) {
      const line = lines[lines.length - 1]
      if (line.length && word && measure([...line, word].join(' '), letters) >= widest) lines.push([word])
      else line.push(word)
    }
    const wide = (line: string[]) => measure(line.join(' ').trimEnd(), letters)
    for (let moved = true; moved;) {
      moved = false
      for (let index = 0; index + 1 < lines.length; index++) {
        const [upper, lower] = [lines[index], lines[index + 1]]
        if (upper.length < 2) continue
        const next = [upper.slice(0, -1), [upper[upper.length - 1], ...lower]]
        if (Math.abs(wide(next[0]) - wide(next[1])) >= Math.abs(wide(upper) - wide(lower))) continue
        lines.splice(index, 2, ...next)
        moved = true
      }
    }
    return lines.map(line => ({ text: line.join(' ').trim(), from }))
  })
}

export type Placing = { x: number; y: number; align: string; hang: Hang; widest: number; color: string; lineColors?: string[] }
/** A text without a lit word, around its point. */
export function placedText(text: string, letters: Letters, { x, y, align, hang, widest, color, lineColors }: Placing, measure: Measure): Run[] {
  const lines = brokenLines(text, letters, widest, measure)
  const { size, tracking } = letters
  const bottom = hang === 'bottom' ? y : y + lines.length * size / 2
  return lines.flatMap(({ text, from }, index) => {
    const width = measure(text, letters)
    return text ? [{ text, width, size, tracking, scale: 1, color: lineColors?.[from] ?? color,
      left: x - width * (align === 'left' ? 0 : align === 'right' ? 1 : .5), bottom: bottom - (lines.length - 1 - index) * size }] : []
  })
}
