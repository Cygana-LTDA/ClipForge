import { problemMessage } from './adProblem'
import type { Problem } from './adProblem'
import { plainAdCode } from '../../shared/plainAdReason'
import { plainReason } from '../../shared/plainReason'
import { ProductionApiError } from '../../shared/productionMediaApi'
import { withStripAddresses } from './adSpeakers'

// Vertical ads are rendered by the `clipforge-vertical-ad` Skill. The app only reads the Skill
// workspaces through the local API, records listening decisions and queues "apply music" jobs.
// It never edits `edit.json`: a caption replacement still needs a new render by the Skill.
const endpoint = '/vertical-ads'
const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

export type VerticalAdSummary = {
  slug: string; title: string | null; brand: string | null; version: number | null
  outputPath: string | null; outputExists: boolean
  hasStems: boolean; hasSpeakerMap: boolean; hasPreview: boolean
  /** Counts of `review/listen.json`; `error` explains an unreadable queue. */
  listening: { total: number; pending: number; error?: string | null } | null
  /** Set when the workspace `edit.json` is invalid; the workspace stays listed so it can be fixed. */
  error?: string | null
}

export type VerticalAdFrame = { scale?: number | null; cropX?: number | null; cropY?: number | null; face?: number[] | null }
export type VerticalAdFrameOverride = { scale?: number | null; cropX?: number | null; cropY?: number | null; faceX?: number | null; faceY?: number | null }
// verified=false: the API never probes UNC/device paths, so `exists` is false without meaning "missing".
// Optional for responses from APIs older than this field (treated as verified).
export type VerticalAdSource = { id: string; file: string; exists: boolean; tonemap?: string | null; verified?: boolean; unverifiedReason?: string | null }
export type VerticalAdTake = {
  id: string; source: string | null; start: number; end: number; zoom: number | null; text: string | null
  /** Effective framing for the take (v2 merges `takes[].frame` over the global `frame`). */
  frame: VerticalAdFrame | null
  /** v2 only: the fields this take overrides. */
  frameOverride?: VerticalAdFrameOverride | null
  /** Seconds of the delivered video where the take starts and ends. */
  out?: number; outEnd?: number
}
export type VerticalAdMusic = { file: string; license: string | null; bpm: number | null; dropAt: number | null; dropOn: string | null }
export type VerticalAdStems = {
  video?: string; voice?: string; sfx?: string; fps?: number; frames?: number; total?: number
  mix?: Record<string, number>; output?: string; createdAt?: string; videoExists?: boolean
}

export type ListeningKind = 'caption' | 'elision' | 'cut-edge' | 'cover'
export type ListeningDecisionKind = 'confirmed' | 'replace-caption'
/** `stale`: the item's expected/heard text changed after this decision, so it must be decided again. */
export type ListeningDecision = { decision: ListeningDecisionKind; caption: string | null; decidedAt: string; stale?: boolean }
/** `clipforge.listening-queue` v1 item; `start`/`end` are seconds of the delivered video. */
export type ListeningItem = {
  id: string; kind: ListeningKind; take: string | null; start: number; end: number
  expected: string | null; heard: string | null; note: string | null; resolved: boolean
  /** Computed by the API: not resolved by review.py and without a current decision. */
  pending?: boolean
  decision: ListeningDecision | null
}
export type ListeningQueue = {
  /** `false` when `review.py` has not produced `review/listen.json` yet. */
  available?: boolean
  createdAt?: string | null; total?: number; pending?: number; error?: string | null
  items: ListeningItem[]
}

export type VerticalAdDetail = {
  slug: string; title: string; brand: string; version: number; fps: number; language?: string
  /** Work folder relative to the repository root (`<slug>/build` when it has `timing.js`). */
  workPath?: string
  sources: VerticalAdSource[]; takes: VerticalAdTake[]
  frame?: VerticalAdFrame | null
  music: VerticalAdMusic | null; colors: Record<string, string>
  output: { path: string | null; exists: boolean }
  stems: VerticalAdStems | null; stemsError?: string | null
  listening: ListeningQueue | null
  hasSpeakerMap?: boolean; hasPreview?: boolean
  timeline?: { fps: number; intro: number; endCard: number; total: number; frames: number }
}

export type SpeakerKind = 'presenter' | 'offscreen'
export type Gaze = 'camera' | 'away' | 'unknown'
export type SpeakerWord = { text: string; start: number; end: number; p: number | null; db: number | null; speaker: SpeakerKind; gaze?: Gaze | null }
export type SpeakerPhrase = { speaker: SpeakerKind; start: number; end: number; text: string; db: number | null; gazeStrip?: string | null
  /** Ready-made API URL for the strip image; null when the map has no strip for this phrase. */
  gazeStripUrl?: string | null }
export type SpeakerRegion = { start: number; end: number; p85: number | null }
/**
 * `clipforge.speaker-map` v1, or a legacy (v0, batch of 30/11) map normalized by the API with the
 * fields it never had (`floorDb`, `split`, `face`, `gaze`) set to null. Times are seconds of the raw source.
 */
export type SpeakerMap = {
  schema?: string | null; version?: number | null; legacy?: boolean
  /** Version of the file on disk: 0 marks a legacy map normalized by the API. */
  sourceVersion?: number
  /** Path of the `speakers.json` relative to the repository root. */
  path?: string
  source: string | null; language?: string | null
  threshold: number | null; floorDb: number | null; split: boolean | null
  face: { x: number | null; y: number | null; method: string } | null
  words: SpeakerWord[]; phrases: SpeakerPhrase[]; regions: SpeakerRegion[]
}

export type Track = {
  id: string; file: string; title: string; author: string; sourceUrl: string | null
  /** A track without a licence note must never be applied (contract `clipforge.track-catalog` v1). */
  licenseNote: string | null; contentIdFree: boolean | null
  duration: number | null; bpm: number | null; dropAt: number | null; measuredAt: string | null
  /** The anchor the track's drop was made for, from the catalog or the licence note. */
  dropOn?: string | null
  /** Computed by the API: licence note on disk and audio file present (same rule as `music.py`). */
  applicable?: boolean; fileExists?: boolean; licenseNoteExists?: boolean
}
export type TrackCatalog = { schema?: string; version?: number; path?: string; tracks: Track[] }

export type MusicJobRequest = { trackId: string; dropOn?: string; dropAt?: number; outputName: string }
/** Dry-run answer. Only the request echo is guaranteed; the remaining fields are shown when present. */
export type MusicJobPlan = Partial<MusicJobRequest> & {
  outputPath?: string; videoSource?: string; warnings?: string[]
  /** The anchor `music.py` will use and who chose it. */
  appliedDropOn?: string; appliedDropOnSource?: string
  [key: string]: unknown
}
export type JobStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
export type VerticalAdMusicOutput = {
  path: string; exists: boolean; lufs?: number | null; truePeak?: number | null; sha256?: string | null; bytes?: number | null
  registeredAt?: string; videoUrl?: string | null
}
export type VerticalAdMusicJob = {
  id: string; status: JobStatus | string; progress: number; errorMessage: string | null
  createdAt?: string; completedAt?: string | null
  /** Why a queued job has not started, in one sentence; null when it is not waiting for the machine. */
  waitReason?: string | null
  trackId?: string | null; dropOn?: string | null; dropAt?: number | null
  outputName?: string | null; outputPath?: string | null; outputExists?: boolean
  /** Registered music output, once the job completed. */
  output?: VerticalAdMusicOutput | null
  /** Playback URL of the music version (`/api/vertical-ads/{slug}/video?output={jobId}`). */
  videoUrl?: string | null
}
type RawMusicJob = Omit<VerticalAdMusicJob, 'id'> & { id?: string; jobId?: string }
export type VerticalAdMusicJobs = { jobs: VerticalAdMusicJob[] }

export type PendingDecision = { key: string; itemId: string; decision: ListeningDecisionKind; caption?: string }
export type PendingMusicJob = { key: string; request: MusicJobRequest }

const workspace = (slug: string) => `${endpoint}/${encodeURIComponent(slug)}`

export function verticalAdVideoUrl(slug: string, job?: VerticalAdMusicJob) {
  if (job?.videoUrl) return /^https?:/i.test(job.videoUrl) ? job.videoUrl : `${api}${job.videoUrl.replace(/^\/api(?=\/)/, '')}`
  return `${api}${workspace(slug)}/video${job ? `?output=${encodeURIComponent(job.id)}` : ''}`
}
export function verticalAdPreviewUrl(slug: string) { return `${api}${workspace(slug)}/preview` }

/** The API answers either `{ error, code }` or RFC 7807 problem+json. */
async function refusalOf(response: Response) {
  const problem = await response.json().catch(() => ({})) as Problem
  return new ProductionApiError(response.status, problem.code, problemMessage(response.status, problem))
}

async function request<T>(path: string, init?: RequestInit, milliseconds = 15_000): Promise<T> {
  const timeout = AbortSignal.timeout(milliseconds)
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  const response = await fetch(api + path, { ...init, signal })
  if (!response.ok) throw await refusalOf(response)
  return response.json() as Promise<T>
}

function post<T>(path: string, value: object, key: string, signal?: AbortSignal) {
  return request<T>(path, {
    method: 'POST', signal, body: JSON.stringify(value),
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
  })
}

/** What went wrong, for the person. `technical`: the answer as it came, for whoever takes it to the agent. */
export type Said = { text: string; technical?: string }

export function adProblem(error: unknown): Said {
  if (error instanceof DOMException && error.name === 'TimeoutError') return { text: 'O ClipForge demorou demais para responder. Tente de novo.' }
  if (error instanceof TypeError) return { text: 'Não deu para falar com o ClipForge neste computador. Veja se ele está aberto.' }
  if (!(error instanceof ProductionApiError)) return { text: error instanceof Error ? error.message : 'Não deu certo. Tente de novo.' }
  const technical = error.code ? `${error.message} (${error.code})` : error.message
  return { text: plainAdCode(error.code) ?? (error.status >= 500 ? 'O ClipForge teve um problema com este pedido. Tente de novo.' : plainReason(error.message)), technical }
}

/** 4xx answers (except timeouts and rate limits) will not change on retry, so the pending key is dropped. */
export function isDefinitiveError(error: unknown) {
  return error instanceof ProductionApiError && error.status >= 400 && error.status < 500 && ![408, 425, 429].includes(error.status)
}

export function isNotFound(error: unknown) { return error instanceof ProductionApiError && error.status === 404 }

export function listVerticalAds(signal?: AbortSignal) { return request<VerticalAdSummary[]>(endpoint, { signal }) }
export function readVerticalAd(slug: string, signal?: AbortSignal) { return request<VerticalAdDetail>(workspace(slug), { signal }) }

/** Returns `null` when the workspace has no `speakers.json` (404). */
export async function readSpeakerMap(slug: string, signal?: AbortSignal) {
  try { return withStripAddresses(await request<SpeakerMap>(`${workspace(slug)}/speakers`, { signal }), api) }
  catch (error) { if (isNotFound(error)) return null; throw error }
}

/** Returns `null` when `Clips/_trilhas/catalogo.json` does not exist (404). */
export async function readTrackCatalog(signal?: AbortSignal) {
  try { return await request<TrackCatalog>(`${endpoint}/tracks`, { signal }) }
  catch (error) { if (isNotFound(error)) return null; throw error }
}

/** Fetches the contact sheet as a blob so a 404 can be told apart from a failure. */
export async function readPreviewImage(slug: string, signal?: AbortSignal) {
  const timeout = AbortSignal.timeout(30_000)
  // Without `no-cache` the browser may give back the sheet that it already has, for as long as it thinks it is new.
  const response = await fetch(verticalAdPreviewUrl(slug), { cache: 'no-cache', signal: signal ? AbortSignal.any([signal, timeout]) : timeout })
  if (response.status === 404) return null
  if (!response.ok) throw await refusalOf(response)
  return response.blob()
}

/** What tells one file from the next at the same address: when it was written and its size. The body does not come. */
export async function readFileStamp(address: string, signal: AbortSignal) {
  const enough = new AbortController()
  try {
    const { ok, headers } = await fetch(address, { cache: 'no-store', signal: AbortSignal.any([signal, enough.signal, AbortSignal.timeout(15_000)]) })
    return ok ? `${headers.get('Last-Modified') ?? ''}-${headers.get('Content-Length') ?? ''}` : undefined
  } finally { enough.abort() }
}

export function submitListeningDecision(slug: string, pending: PendingDecision, signal?: AbortSignal) {
  const body = pending.decision === 'replace-caption' ? { decision: pending.decision, caption: pending.caption } : { decision: pending.decision }
  return post<ListeningDecision & { itemId?: string }>(`${workspace(slug)}/listening/${encodeURIComponent(pending.itemId)}/decision`, body, pending.key, signal)
}

/** The API names the job `jobId` and nests the playable file under `output`; the panel uses one flat shape. */
function normalizeJob(job: RawMusicJob): VerticalAdMusicJob {
  return {
    ...job, id: job.jobId ?? job.id ?? '',
    outputExists: job.output?.exists ?? job.outputExists, videoUrl: job.output?.videoUrl ?? job.videoUrl,
  }
}

export async function readMusicJobs(slug: string, signal?: AbortSignal): Promise<VerticalAdMusicJobs> {
  const value = await request<{ jobs?: RawMusicJob[] } | RawMusicJob[]>(`${workspace(slug)}/music-jobs`, { signal })
  return { jobs: (Array.isArray(value) ? value : value.jobs ?? []).map(normalizeJob) }
}

export function validateMusicJob(slug: string, value: MusicJobRequest) {
  return post<MusicJobPlan>(`${workspace(slug)}/music-jobs?dryRun=true`, value, crypto.randomUUID())
}

export async function submitMusicJob(slug: string, pending: PendingMusicJob) {
  return normalizeJob(await post<RawMusicJob>(`${workspace(slug)}/music-jobs`, pending.request, pending.key))
}

export function cancelVerticalAdJob(jobId: string) {
  return request<unknown>(`/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' })
}

// Pending writes survive a reload in sessionStorage so a retry reuses the same Idempotency-Key
// instead of recording a second decision or queueing a second job.
const storagePrefix = `clipforge.vertical-ads.v1:${api}`

type Kept = 'decision' | 'music' | 'decision-answer' | 'music-answer'

export function readPending<T>(slug: string, kind: Kept): T | null {
  try { return JSON.parse(sessionStorage.getItem(`${storagePrefix}:${slug}:${kind}`) ?? 'null') as T | null }
  catch { return null }
}

export function storePending(slug: string, kind: Kept, value: unknown) {
  try {
    const key = `${storagePrefix}:${slug}:${kind}`
    if (value === null) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, JSON.stringify(value))
  } catch {
    // A blocked session store still allows retries while this page stays open.
  }
}

export const listeningKindLabels: Record<ListeningKind, string> = {
  caption: 'Legenda', elision: 'Palavra encurtada', 'cut-edge': 'Borda do corte', cover: 'Capa',
}

export const jobStatusLabels: Record<JobStatus, string> = {
  queued: 'Na fila', running: 'Fazendo', completed: 'Pronta', failed: 'Não ficou pronta', cancelled: 'Cancelada',
}

/** Paths for the Skill commands shown in empty states; the work folder comes from the API when it is known. */
export function skillPaths(ad: VerticalAdDetail) {
  const work = ad.workPath?.replace(/\\/g, '/').replace(/\/$/, '')
  const folder = work ? work.replace(/\/build$/, '') : `artifacts/vertical-ad/${ad.slug}`
  return { edit: `${folder}/edit.json`, work: work ?? '<pasta de trabalho>', known: !!work }
}

export function isActiveJob(job: VerticalAdMusicJob) { return job.status === 'queued' || job.status === 'running' }

const secondsFormat = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export function seconds(value: number | null | undefined) { return value == null ? '—' : `${secondsFormat.format(value)} s` }

export function decibels(value: number | null | undefined) {
  return value == null ? '—' : `${value.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} dB`
}
