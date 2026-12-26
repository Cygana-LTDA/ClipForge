/**
 * What the scopes measure in the picture that is on the screen (docs/index.html#cor-tela). Counting only: no colour is changed here.
 * `pixels` has four bytes each, rows from the bottom, as `ColorStage.read` gives them.
 */
export const LEVELS = 128

/** How many pixels of each column have each level, for red, green, blue and light. Level 0 is the first row. */
export function waveform(pixels: Uint8Array, width: number, height: number): Record<'red' | 'green' | 'blue' | 'luma', Uint32Array> {
  const count = { red: new Uint32Array(width * LEVELS), green: new Uint32Array(width * LEVELS), blue: new Uint32Array(width * LEVELS), luma: new Uint32Array(width * LEVELS) }
  for (let index = 0; index < width * height; index++) {
    const [r, g, b] = [pixels[4 * index], pixels[4 * index + 1], pixels[4 * index + 2]]
    const x = index % width
    count.red[(r >> 1) * width + x]++
    count.green[(g >> 1) * width + x]++
    count.blue[(b >> 1) * width + x]++
    count.luma[Math.min(LEVELS - 1, Math.round((.2126 * r + .7152 * g + .0722 * b) / 2)) * width + x]++
  }
  return count
}

/** Where a colour is on the vectorscope, from −1 to 1, with y up: the Cb and Cr of BT.709 over their largest value. */
export const vectorPlace = (r: number, g: number, b: number) => {
  const luma = .2126 * r + .7152 * g + .0722 * b
  return { x: (b - luma) / (.9278 * 255), y: (r - luma) / (.7874 * 255) }
}

export function vectorscope(pixels: Uint8Array, size: number): Uint32Array {
  const count = new Uint32Array(size * size)
  for (let index = 0; index < pixels.length; index += 4) {
    const { x, y } = vectorPlace(pixels[index], pixels[index + 1], pixels[index + 2])
    count[Math.min(size - 1, Math.floor((1 - y) / 2 * size)) * size + Math.min(size - 1, Math.floor((x + 1) / 2 * size))]++
  }
  return count
}

/** Share of the picture without detail: a channel at the top, or all of them at the bottom. */
export function clippedShares(pixels: Uint8Array): { lights: number; shadows: number } {
  let [lights, shadows] = [0, 0]
  for (let index = 0; index < pixels.length; index += 4) {
    const most = Math.max(pixels[index], pixels[index + 1], pixels[index + 2])
    if (most >= 255) lights++
    else if (most <= 0) shadows++
  }
  const total = Math.max(1, pixels.length / 4)
  return { lights: lights / total, shadows: shadows / total }
}

export const shareText = (share: number) => (share > 0 && share < .001 ? 'menos de 0,1%' : `${(share * 100).toFixed(1).replace('.', ',')}%`)
/** Dark enough to see one pixel and never white with many. */
export const brightness = (count: number, scale: number) => (count ? Math.min(1, .18 + .82 * Math.log1p(count) / Math.log1p(scale)) : 0)
