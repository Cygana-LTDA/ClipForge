import type { Composition, FontFamily, Key, Scene, Transform } from './types'

export const WIDTH: number
export const HEIGHT: number
export const FPS: number
export const AUDIO_RATE: number
export const FRAME_SIZES: [number, number][]
export const FONT_FAMILIES: FontFamily[]
export function frameSize(composition: Composition): { width: number; height: number }
export function loadFonts(sources: { family: string; source: string | ArrayBuffer }[]): Promise<void>
export function usedFonts(composition: Composition): string[]
type SamplePlan = { start: number; length: number; source: number; volume: number; fadeIn: number; fadeOut: number; total: number }
export function audioPlan(composition: Composition): SamplePlan | null
export function audioVolumeAt(plan: SamplePlan, sample: number): number
export function activeSceneAt(composition: Composition, frame: number): { scene: Scene; previous?: Scene; relative: number } | null
export function transformAt(keys: Key[], frame: number): Transform
export function loadMedia(kind: string, url: string, cors?: boolean): Promise<HTMLImageElement | HTMLVideoElement>
export function paintFrame(canvas: HTMLCanvasElement, composition: Composition, frame: number,
  assets: Map<string, HTMLImageElement | HTMLVideoElement>): Promise<void>
export function paintSceneFrame(canvas: HTMLCanvasElement, composition: Composition, scene: Scene, relative: number,
  assets: Map<string, HTMLImageElement | HTMLVideoElement>): Promise<void>
