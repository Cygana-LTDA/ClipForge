import type { Composition, Key, Transform } from './types'

export const WIDTH: number
export const HEIGHT: number
export const FPS: number
export function transformAt(keys: Key[], frame: number): Transform
export function loadMedia(kind: string, url: string, cors?: boolean): Promise<HTMLImageElement | HTMLVideoElement>
export function paintFrame(canvas: HTMLCanvasElement, composition: Composition, frame: number,
  assets: Map<string, HTMLImageElement | HTMLVideoElement>): Promise<void>
