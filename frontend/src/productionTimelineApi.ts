import { mediaPost, mediaRequest, productionMediaApi } from './productionMediaApi'

export type TimelineMotion = 'none' | 'zoom-in' | 'zoom-out' | 'pan-left' | 'pan-right'
export type TimelineTransition = 'cut' | 'dip'
export type TimelineMode = 'preview' | 'final'
export type TimelineDecision = 'approved' | 'rejected'
export type TimelineCrop = { x: number; y: number; width: number; height: number }
export type TimelineKeyframe = { frame: number; x: number; y: number; scale: number }
export type TimelineScene = {
  paragraphId: string; visualSelectionId: string; visualAssetId: string; imageMotion: TimelineMotion
  sourceInMilliseconds: number; crop: TimelineCrop | null; keyframes: TimelineKeyframe[]
  transition: TimelineTransition; transitionFrames: number
}
export type TimelineDocument = {
  contract: 'clipforge.timeline-document'; version: 1; narrationRevisionId: string; scenes: TimelineScene[]
  music: { assetId: string; volume: number } | null
}
export type TimelineSpan = {
  paragraphId: string; startFrame: number; frameCount: number; speechFrameCount: number
  text: string; visualTitle: string; visualKind: 'image' | 'video'
}
export type TimelineTemplate = { document: TimelineDocument; sceneSpans: TimelineSpan[] }
export type TimelineRevisionSummary = {
  id: string; number: number; narrationRevisionId: string; scriptRevisionId: string; documentSha256: string; createdAt: string
}
export type TimelineRevision = TimelineRevisionSummary & TimelineTemplate
export type TimelineJob = {
  id: string; revisionId: string; mode: TimelineMode; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
  progress: number; errorMessage: string | null; outputId: string | null; createdAt: string; completedAt: string | null
}
export type TimelineOutput = {
  id: string; revisionId: string; mode: TimelineMode; videoSha256: string; durationFrames: number; framesPerSecond: number
  width: number; height: number; reusedScenes: number; createdAt: string
  review: { decision: TimelineDecision; reason?: string; reviewedAt: string } | null
}
export type TimelineMusic = {
  id: string; title: string; creator: string; license: string; authorization: string; sourceUrl?: string; sha256: string; createdAt: string
}
export type TimelineState = {
  productionProjectId: string; currentNarrationRevisionId: string | null; currentScriptRevisionId: string | null
  currentRevisionId: string | null; currentRevision: TimelineRevision | null; revisions: TimelineRevisionSummary[]
  jobs: TimelineJob[]; outputs: TimelineOutput[]; effectiveApprovedOutputId: string | null; musicAssets: TimelineMusic[]
  canCreateRevision: boolean; blockers: string[]
  audit: { requestId: string; action: string; revisionId?: string; jobId?: string; outputId?: string; musicId?: string }[]
}
export type TimelineRenderPlan = { revisionId: string; mode: TimelineMode; sceneCount: number; durationFrames: number; framesPerSecond: number }
export type TimelineMusicMetadata = {
  title: string; creator: string; license: string; authorization: string; sourceUrl?: string; authorized: boolean
}
export type TimelineCommand =
  | { kind: 'revision'; expectedRevisionId: string | null; document: TimelineDocument }
  | { kind: 'render'; revisionId: string; mode: TimelineMode }
  | { kind: 'review'; outputId: string; decision: TimelineDecision; reason?: string }
  | { kind: 'music'; file: File; metadata: TimelineMusicMetadata }

export function timelineTime(frame: number) {
  const fps = 30
  const minutes = Math.floor(frame / fps / 60)
  const seconds = Math.floor(frame / fps) % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(frame % fps).padStart(2, '0')}`
}

const routes = (projectId: string) => `/production-projects/${encodeURIComponent(projectId)}/timeline`
const revisionRoute = (projectId: string, revisionId: string) => `${routes(projectId)}/revisions/${encodeURIComponent(revisionId)}`
const outputRoute = (projectId: string, outputId: string) => `${routes(projectId)}/outputs/${encodeURIComponent(outputId)}`

export function readTimeline(projectId: string, signal?: AbortSignal) {
  return mediaRequest<TimelineState>(routes(projectId), { signal })
}

export function readTimelineTemplate(projectId: string) {
  return mediaRequest<TimelineTemplate>(`${routes(projectId)}/template`)
}

export function readTimelineRevision(projectId: string, revisionId: string) {
  return mediaRequest<TimelineRevision>(revisionRoute(projectId, revisionId))
}

export function timelineDocumentUrl(projectId: string, revisionId: string) {
  return `${productionMediaApi}${revisionRoute(projectId, revisionId)}/document`
}

export function timelineVideoUrl(projectId: string, outputId: string) {
  return `${productionMediaApi}${outputRoute(projectId, outputId)}/video`
}

export function simulateTimelineJob(projectId: string, revisionId: string, mode: TimelineMode) {
  return mediaPost<TimelineRenderPlan>(`${routes(projectId)}/jobs?dryRun=true`, { revisionId, mode })
}

export function cancelTimelineJob(jobId: string) {
  return mediaPost(`/jobs/${encodeURIComponent(jobId)}/cancel`, {})
}

export async function applyTimelineCommand(projectId: string, command: TimelineCommand, key: string, retry: boolean) {
  const base = routes(projectId)
  const actor = { requestId: key }
  if (retry) {
    const current = await readTimeline(projectId)
    if (current.audit.some(event => event.requestId === key)) return current
  }
  switch (command.kind) {
    case 'revision': {
      const { expectedRevisionId, document } = command
      await mediaPost(`${base}/revisions`, { expectedRevisionId, document, actor }, key)
      break
    }
    case 'render': {
      const { revisionId, mode } = command
      await mediaPost(`${base}/jobs`, { revisionId, mode, actor }, key)
      break
    }
    case 'review': {
      const { decision, reason, outputId } = command
      await mediaPost(`${outputRoute(projectId, outputId)}/review`, { decision, reason, confirmed: true, actor }, key)
      break
    }
    case 'music': {
      const form = new FormData()
      form.set('file', command.file)
      form.set('metadata', JSON.stringify({ ...command.metadata, actor }))
      await mediaRequest(`${base}/music`, { method: 'POST', headers: { 'Idempotency-Key': key }, body: form }, 120_000)
      break
    }
  }
  const state = await readTimeline(projectId)
  if (!state.audit.some(event => event.requestId === key)) throw new Error('A API ainda precisa confirmar a operação no histórico.')
  return state
}
