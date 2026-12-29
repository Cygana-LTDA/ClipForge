// The document the painter reads (clipforge.motion-document) and what canvas.mjs offers.
export type Kind = 'shape' | 'text' | 'pill' | 'image' | 'video'
export type FontFamily = 'Arial' | 'Exo 2' | 'Urbanist'
export type Align = 'left' | 'center' | 'right'
export type Easing = 'linear' | 'ease-out' | 'ease-in-out'
export type Transform = { x: number; y: number; scale: number; opacity: number }
export type Key = Transform & { frame: number; easing: Easing }
export type Layer = {
  id: string; name: string; kind: Kind; startFrame: number; endFrame: number
  width: number; height: number; fill: string; radius: number; fontSize: number
  text?: string; assetId?: string; sourceStartFrame: number; keys: Key[]
  // Optional since 08/12/2026; absent means top-left pivot and Arial 700 aligned left.
  anchorX?: number; anchorY?: number; fontFamily?: FontFamily; fontWeight?: number; align?: Align
  color?: string; padding?: number
  // Optional since 10/12/2026: outline inside the box (shape and pill) and extra letter gap in px (text and pill).
  // Colors accept #RRGGBB or #RRGGBBAA.
  strokeColor?: string; strokeWidth?: number; letterSpacing?: number
}
export type Transition = 'cut' | 'fade' | 'slide'
export type Scene = {
  id: string; name: string; durationFrames: number; background: string; layers: Layer[]
  transition: Transition; transitionFrames: number
}
export type AudioTrack = {
  assetId: string; startFrame: number; endFrame: number; sourceStartFrame: number
  volume: number; fadeInFrames: number; fadeOutFrames: number
}
type BaseComposition = {
  contract: 'clipforge.motion-document'; durationFrames: number; background: string; layers: Layer[]
  // Absent means the original 1080 × 1920 frame.
  width?: number; height?: number
  // How the MP4 stores the requested colors. Absent keeps the conversion of documents saved before 23/12/2026.
  color?: 'bt709'
}
export type Carousel = BaseComposition & { version: 2; scenes: Scene[]; audio?: AudioTrack | null }
export type Composition = Carousel | (BaseComposition & { version: 1; scenes?: never; audio?: never })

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
