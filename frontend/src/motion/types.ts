import type { Composition } from '../../../carousel/canvas.mjs'

// The document is of the painter; here is what the API says around it.
export type {
  Align, AudioTrack, Carousel, Composition, Easing, FontFamily, Key, Kind, Layer, Scene, Transform, Transition,
} from '../../../carousel/canvas.mjs'
export type Project = { id: string; name: string; revisionId: string; updatedAt: string }
export type Asset = { id: string; name: string; kind: 'image' | 'video' | 'audio'; contentType: string; durationFrames: number }
export type Workspace = { project: Project; document: Composition; assets: Asset[]; renderJobId?: string }
export type Card = { index: number; sceneId: string; name: string; durationFrames: number; video: string; poster: string }
export type Job = { id: string; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'; progress: number; errorMessage?: string }
