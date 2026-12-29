/** The document counts in frames and the person counts in seconds: this is the only place that goes from one to the other. */
const framesPerSecond = 30
/** Three decimals tell every frame of 30 fps apart, so a time goes to the form and back to the same frame. */
export const secondsOf = (frame: number) => Math.round(frame / framesPerSecond * 1000) / 1000
export const framesOf = (seconds: number) => Math.round(seconds * framesPerSecond)

const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
const tenths = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1, minimumIntegerDigits: 2 })
export const lengthText = (frames: number) => `${number.format(frames / framesPerSecond)} s`
/** A moment of the video, as the ruler of the timeline says it: 1:04,5. */
export function clockText(frame: number) {
  const all = Math.round(frame / framesPerSecond * 10)
  return `${Math.floor(all / 600)}:${tenths.format(all % 600 / 10)}`
}
export const spanText = (start: number, end: number) => `${clockText(start)} a ${clockText(end)}`
