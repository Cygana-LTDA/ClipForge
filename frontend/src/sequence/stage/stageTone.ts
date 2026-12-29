import type { StageTable } from '../../color/sequenceColorStage'
import type { VideoFinish } from '../base/sequenceAssembly'
import { valueOf } from './stageMotion.ts'

/** Brightness, contrast and saturation are one straight map of the three colours, so a table of two points on each side says all of it. The numbers are of the `eq` of FFmpeg, in the range of a video. */
export function toneTable(finish: VideoFinish, clock: number): StageTable | null {
  if (!['brightness', 'contrast', 'saturation'].some(name => finish.keys?.[name])) return null
  const [brightness, contrast, saturation] = ['brightness', 'contrast', 'saturation'].map(name => valueOf(finish, name, clock))
  const lift = ((contrast - 1) * -111.5 + 255 * brightness) / 219
  const values = new Float32Array(24)
  for (let corner = 0; corner < 8; corner++) {
    const color = [corner & 1, corner >> 1 & 1, corner >> 2]
    const luma = .2126 * color[0] + .7152 * color[1] + .0722 * color[2]
    color.forEach((value, index) => { values[3 * corner + index] = contrast * luma + lift + saturation * (value - luma) })
  }
  return { size: 2, values }
}
