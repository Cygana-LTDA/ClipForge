import { mediaPost, mediaRequest, productionMediaApi, productionMediaPath } from './productionMediaApi'

export type NarrationDecision = 'approved' | 'rejected'
type NarrationReview = { decision: NarrationDecision; reason: string | null; reviewedAt: string }

/** Profile languages (lower case, as the API normalizes them). */
export type NarrationLanguage = 'en-us' | 'en-gb' | 'pt-br'

export type NarrationModel = {
  id: string; version: string; provider: string; modelSha256: string; voicesSha256: string; voices: string[];
  /** Languages the model's voices speak; absent when the provider does not say. */
  languages?: string[] | null;
  /** Voices that exist but cannot be used now, with the API's reason (for example a clone without reference). */
  unavailableVoices?: Record<string, string> | null;
  /** Profile language → this model's voice that is the configured default for that language. */
  defaultVoices?: Record<string, string> | null;
  supportsSeed?: boolean | null; supportsStyle?: boolean | null;
}

export type NarrationProfile = {
  id: string; number: number; createdAt: string; document: {
    modelId: string; modelVersion: string; modelSha256: string; voicesSha256: string; voice: string; speed: number; language: string;
    seed?: number | null; style?: string | null;
  };
}

export type NarrationSegment = {
  id: string; paragraphId: string; number: number; text: string; pauseAfterMilliseconds: number;
  inputSha256: string; audioSha256: string; durationMilliseconds: number; reused: boolean; review: NarrationReview | null;
}

export type NarrationRevisionSummary = {
  id: string; number: number; scriptRevisionId: string; profileId: string; createdAt: string; durationMilliseconds: number;
  loudnessLufs: number | null; truePeakDb: number | null; audioSha256: string; review: NarrationReview | null;
}

/** Whisper transcript of the master WAV: its word indexes and times are the temporal authority of animation captions. */
export type NarrationTranscriptStatus = {
  status: 'completed' | 'missing' | 'queued' | 'running' | 'failed' | 'cancelled' | string;
  transcriptRevisionId: string | null; jobId: string | null; language: string | null; model: string | null;
  wordCount: number | null; errorMessage: string | null;
}

export type NarrationRevision = NarrationRevisionSummary & { segments: NarrationSegment[]; transcript?: NarrationTranscriptStatus }
export type NarrationJob = {
  id: string; status: string; progress: number; errorMessage: string | null; createdAt: string; completedAt: string | null;
  scriptRevisionId: string; profileId: string; resultRevisionId: string | null;
}

export type NarrationState = {
  productionProjectId: string; scriptRevisionId: string | null; currentRevisionId: string | null; approvedRevisionId: string | null;
  effectiveApprovedRevisionId: string | null; currentRevision: NarrationRevision | null; revisions: NarrationRevisionSummary[];
  profiles: NarrationProfile[]; jobs: NarrationJob[]; blockers: string[]; capabilities: {
    canCreateProfile: boolean; canGenerate: boolean; canReviewSegments: boolean; canReview: boolean; canReject: boolean;
  };
  audit: { action: string; requestId: string; revisionId: string | null; segmentId: string | null; jobId: string | null; profileId: string | null }[];
}

export type NarrationGeneration = {
  scriptRevisionId: string; profileId: string; expectedRevisionId: string | null; regenerateParagraphIds?: string[];
}

export type NarrationPreview = { paragraphCount: number; requestedRegenerationCount: number; estimatedReusedCount: number; estimatedRenderCount: number }
type NarrationOperation =
  | { action: 'profile'; expectedScriptRevisionId: string; modelId: string | null; voice: string | null; speed: number; language?: string;
      seed?: number; style?: string }
  | { action: 'transcribe'; revisionId: string }
  | ({ action: 'generate' } & NarrationGeneration)
  | { action: 'review'; revisionId: string; segmentId?: string; decision: NarrationDecision; reason?: string }
export type PendingNarration = { key: string; operation: NarrationOperation }

function route(projectId: string) { return productionMediaPath(projectId, 'narration') }

export function narrationAudio(projectId: string, revisionId: string, segmentId?: string) {
  const revisionPath = `${productionMediaApi}${route(projectId)}/revisions/${encodeURIComponent(revisionId)}`
  return segmentId ? `${revisionPath}/segments/${encodeURIComponent(segmentId)}/audio` : `${revisionPath}/audio`
}

export function narrationJobActive(job: NarrationJob) {
  return ['queued', 'running', 'cancelling', 'cancel_requested'].includes(job.status)
}

export function transcriptionActive(transcript?: NarrationTranscriptStatus | null) {
  return transcript?.status === 'queued' || transcript?.status === 'running'
}

export function readNarration(projectId: string, signal?: AbortSignal) { return mediaRequest<NarrationState>(route(projectId), { signal }) }
export function readNarrationModels(signal?: AbortSignal) { return mediaRequest<NarrationModel[]>('/narration-models', { signal }) }
export function readNarrationRevision(projectId: string, revisionId: string, signal?: AbortSignal) {
  return mediaRequest<NarrationRevision>(`${route(projectId)}/revisions/${encodeURIComponent(revisionId)}`, { signal })
}
export function previewNarration(projectId: string, generation: NarrationGeneration, signal?: AbortSignal) {
  return mediaPost<NarrationPreview>(`${route(projectId)}/jobs?dryRun=true`, generation, undefined, signal)
}
export function cancelNarration(jobId: string) { return mediaPost(`/jobs/${encodeURIComponent(jobId)}/cancel`, {}) }

export async function writeNarration(projectId: string, { key, operation }: PendingNarration) {
  const actor = { requestId: key }
  let action: string
  let profileId: string | undefined
  let jobId: string | undefined
  let revisionId: string | undefined
  let segmentId: string | undefined
  if (operation.action === 'profile') {
    // seed and style stay undefined (omitted) unless chosen: the API's idempotency fingerprint omits them too.
    const { expectedScriptRevisionId, modelId, voice, speed, language, seed, style } = operation
    const result = await mediaPost<NarrationProfile>(`${route(projectId)}/profiles`,
      { expectedScriptRevisionId, modelId, voice, speed, language, seed, style, actor }, key)
    profileId = result.id
    action = 'create_narration_profile'
  } else if (operation.action === 'transcribe') {
    revisionId = operation.revisionId
    await mediaPost(`${route(projectId)}/revisions/${encodeURIComponent(revisionId)}/transcription`, { actor }, key)
    action = 'transcribe_narration'
  } else if (operation.action === 'generate') {
    const { scriptRevisionId, profileId, expectedRevisionId, regenerateParagraphIds } = operation
    const result = await mediaPost<NarrationJob>(`${route(projectId)}/jobs`, { scriptRevisionId, profileId, expectedRevisionId, regenerateParagraphIds, actor }, key)
    jobId = result.id
    action = 'enqueue_narration'
  } else {
    const { decision, reason } = operation
    revisionId = operation.revisionId
    segmentId = operation.segmentId
    const segment = segmentId ? `/segments/${encodeURIComponent(segmentId)}` : ''
    await mediaPost(`${route(projectId)}/revisions/${encodeURIComponent(revisionId)}${segment}/review`, { decision, confirmed: true, reason, actor }, key)
    action = `${decision === 'approved' ? 'approve' : 'reject'}_narration${segmentId ? '_segment' : ''}`
  }

  const current = await readNarration(projectId).catch((error: unknown) => {
    throw new Error('O comando foi recebido e a consulta de confirmação falhou.', { cause: error })
  })
  if (!current.audit.some(event => event.requestId === key && event.action === action && (!profileId || event.profileId === profileId)
    && (!jobId || event.jobId === jobId) && (!revisionId || event.revisionId === revisionId) && (!segmentId || event.segmentId === segmentId))) {
    throw new Error('O histórico ainda não confirmou esta operação de narração.')
  }
  return current
}
