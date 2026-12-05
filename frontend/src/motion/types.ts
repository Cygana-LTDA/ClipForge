export type Kind = 'shape' | 'text' | 'image' | 'video'
export type Easing = 'linear' | 'ease-out' | 'ease-in-out'
export type Transform = { x: number; y: number; scale: number; opacity: number }
export type Key = Transform & { frame: number; easing: Easing }
export type Layer = {
  id: string; name: string; kind: Kind; startFrame: number; endFrame: number
  width: number; height: number; fill: string; radius: number; fontSize: number
  text?: string; assetId?: string; sourceStartFrame: number; keys: Key[]
}
export type Composition = {
  contract: 'clipforge.motion-document'; version: 1; durationFrames: number; background: string; layers: Layer[]
}
export type Project = { id: string; name: string; revisionId: string; updatedAt: string }
export type Asset = { id: string; name: string; kind: 'image' | 'video'; contentType: string; durationFrames: number }
export type Workspace = { project: Project; document: Composition; assets: Asset[]; renderJobId?: string }
export type Job = { id: string; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'; progress: number; errorMessage?: string }
