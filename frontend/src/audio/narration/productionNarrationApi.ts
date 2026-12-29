import { mediaPost, mediaRequest, productionMediaApi } from '../../shared/productionMediaApi'
import { productionMediaPath } from '../../production/base/productionApi'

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
  /** The API is verifying this model's files for the first time; its voices are all in `unavailableVoices` meanwhile. */
  checking?: boolean | null;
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
  /** False when no pass without the script as a hint heard the voice: the transcript may write the script over a voice mistake. */
  speechChecked?: boolean;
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
  seeds?: { paragraphId: string; seed: number }[]; takes?: { paragraphId: string; segmentId: string }[];
}

/** One audio of a paragraph: `segmentId` is what a new revision names to use it again. */
export type NarrationTake = {
  segmentId: string; revisionId: string; revisionNumber: number; seed: number | null; durationMilliseconds: number; audioSha256: string;
  current: boolean; review: NarrationReview | null;
}
export type NarrationParagraphTakes = { paragraphId: string; number: number; text: string; takes: NarrationTake[] }

export type NarrationPreview = { paragraphCount: number; requestedRegenerationCount: number; estimatedReusedCount: number; estimatedRenderCount: number }
type NarrationOperation =
  | { action: 'profile'; expectedScriptRevisionId: string; modelId: string | null; voice: string | null; speed: number; language?: string;
      seed?: number; style?: string }
  | { action: 'transcribe'; revisionId: string }
  | ({ action: 'generate' } & NarrationGeneration)
  | { action: 'review'; revisionId: string; segmentId?: string; decision: NarrationDecision; reason?: string }
export type PendingNarration = { key: string; operation: NarrationOperation }

export const voiceLanguageLabels: Record<NarrationLanguage, string> = {
  'en-us': 'Inglês (Estados Unidos)', 'en-gb': 'Inglês (Reino Unido)', 'pt-br': 'Português (Brasil)',
}

export type VoiceOption = { key: string; model: NarrationModel; voice: string; reason?: string }

/** Installed and unavailable voices of the models that speak `language` (or do not say), as the API catalog lists them. */
export function voiceOptions(models: NarrationModel[], language: NarrationLanguage): VoiceOption[] {
  return models.filter(model => !model.languages || model.languages.includes(language)).flatMap(model => [
    ...model.voices.map(voice => ({ key: `${model.id}|${voice}`, model, voice })),
    ...Object.entries(model.unavailableVoices ?? {}).map(([voice, reason]) => ({ key: `${model.id}|${voice}`, model, voice, reason })),
  ])
}

/** `clipforge.narration-test`: a voice test, outside every production. `document.kind` is always `test`. */
export type NarrationTest = {
  id: string; number: number; createdAt: string;
  document: { kind: 'test'; profile: NarrationProfile['document']; texts: string[]; pauseAfterMilliseconds: number; transcribe: boolean };
  job: { id: string; status: string; progress: number; errorMessage: string | null };
  audio: { durationMilliseconds: number; loudnessLufs: number; truePeakDb: number } | null;
  transcript?: Pick<NarrationTranscriptStatus, 'status'>;
}

/** The voice is always named: a test has no default, which could be a real person's clone. */
export type NarrationTestRequest = {
  modelId: string; voice: string; language: NarrationLanguage; texts: string[]; speed: number; seed?: number; style?: string;
}

/** Limits of NarrationTests.cs. */
export const narrationTestLimits = { texts: 30, characters: 600, total: 6000 }

/** One sentence per line, with the reason when the API would refuse them. */
export function narrationTestTexts(value: string): { texts: string[]; problem?: string } {
  const texts = value.split(/\r?\n/).map(line => line.trim()).filter(Boolean)
  const { texts: count, characters, total } = narrationTestLimits
  const problem = !texts.length ? 'Escreva ao menos uma fala.'
    : texts.length > count ? `São ${texts.length} falas; o teste aceita até ${count}.`
    : texts.some(text => text.length > characters) ? `Cada fala pode ter até ${characters} caracteres.`
    : texts.reduce((sum, text) => sum + text.length, 0) > total ? `O teste aceita até ${total} caracteres no total.` : undefined
  return { texts, problem }
}

export function readNarrationTests(signal?: AbortSignal) { return mediaRequest<NarrationTest[]>('/narration-tests', { signal }) }
export function createNarrationTest(request: NarrationTestRequest, key: string) {
  return mediaPost<NarrationTest>('/narration-tests', { ...request, actor: { requestId: key } }, key)
}
export function deleteNarrationTest(testId: string) {
  return mediaRequest<{ id: string; deleted: boolean }>(`/narration-tests/${encodeURIComponent(testId)}`, { method: 'DELETE' })
}
export function narrationTestAudio(testId: string, segment?: number) {
  const base = `${productionMediaApi}/narration-tests/${encodeURIComponent(testId)}`
  return segment ? `${base}/segments/${segment}/audio` : `${base}/audio`
}

function route(projectId: string) { return productionMediaPath(projectId, 'narration') }

export function narrationAudio(projectId: string, revisionId: string, segmentId?: string) {
  const revisionPath = `${productionMediaApi}${route(projectId)}/revisions/${encodeURIComponent(revisionId)}`
  return segmentId ? `${revisionPath}/segments/${encodeURIComponent(segmentId)}/audio` : `${revisionPath}/audio`
}

export function narrationJobActive(job: Pick<NarrationJob, 'status'>) {
  return ['queued', 'running', 'cancelling', 'cancel_requested'].includes(job.status)
}

export function transcriptionActive(transcript?: NarrationTranscriptStatus | null) {
  return transcript?.status === 'queued' || transcript?.status === 'running'
}

export function readNarration(projectId: string, signal?: AbortSignal) { return mediaRequest<NarrationState>(route(projectId), { signal }) }
/** Answers soon: a model whose files were never verified comes with `checking`, and `followNarrationModels` waits for it. */
export function readNarrationModels(signal?: AbortSignal) { return mediaRequest<NarrationModel[]>('/narration-models?wait=false', { signal }) }
export function readNarrationRevision(projectId: string, revisionId: string, signal?: AbortSignal) {
  return mediaRequest<NarrationRevision>(`${route(projectId)}/revisions/${encodeURIComponent(revisionId)}`, { signal })
}
export function readNarrationTakes(projectId: string, revisionId: string, signal?: AbortSignal) {
  return mediaRequest<NarrationParagraphTakes[]>(`${route(projectId)}/revisions/${encodeURIComponent(revisionId)}/takes`, { signal })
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
    const { scriptRevisionId, profileId, expectedRevisionId, regenerateParagraphIds, seeds, takes } = operation
    const result = await mediaPost<NarrationJob>(`${route(projectId)}/jobs`,
      { scriptRevisionId, profileId, expectedRevisionId, regenerateParagraphIds, seeds, takes, actor }, key)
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
