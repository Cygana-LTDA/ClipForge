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
export type Project = { id: string; name: string; revisionId: string; updatedAt: string }
export type Asset = { id: string; name: string; kind: 'image' | 'video' | 'audio'; contentType: string; durationFrames: number }
export type Workspace = { project: Project; document: Composition; assets: Asset[]; renderJobId?: string }
export type Card = { index: number; sceneId: string; name: string; durationFrames: number; video: string; poster: string }
export type Job = { id: string; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'; progress: number; errorMessage?: string }
