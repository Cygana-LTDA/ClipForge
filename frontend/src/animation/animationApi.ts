import type { ResolvedComposition, ValidationIssue } from '@clipforge/animation'
import type { FrameFormatName } from '../shared/frameFormats'

/**
 * Client of the local animation API (/api/animation, docs/index.html "API local",
 * skills/clipforge-animation-engine/references/api.md). The Studio only talks to
 * this local API: no other host, no runtime AI call.
 */
export const apiRoot = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')
const base = apiRoot + '/animation'

/** Absolute URL of a path returned by the API (output.video, frame urls). */
export function apiUrl(path: string) {
  return path.startsWith('/api/') ? apiRoot + path.slice('/api'.length) : path
}

export type AnimationProject = {
  id: string
  name: string
  currentRevisionId: string | null
  revisionCount: number
  /** Read by the API from the current document; vertical while there is no revision. */
  format: FrameFormatName
  createdAt: string
  updatedAt: string
}

export type AnimationRevision = {
  id: string
  projectId: string
  number: number
  documentSha256: string
  documentBytes: number
  manifestSha256: string
  durationFrames: number
  sceneCount: number
  warnings: ValidationIssue[]
  createdAt: string
}

export type ProjectDetail = { project: AnimationProject; revisions: AnimationRevision[] }

export type RevisionDetail = {
  revision: AnimationRevision
  current: boolean
  renders: { draft?: string; delivery?: string; lint?: string }
}

export type EnvironmentComponent = { name: string; ok: boolean; code: string | null; message: string | null; hint: string | null; detail: string | null }
export type EnvironmentReport = { ready: boolean; components: EnvironmentComponent[] }

export type ValidateResponse = {
  valid: boolean
  documentSha256: string
  manifestSha256: string
  issues: ValidationIssue[]
  composition: ResolvedComposition | null
}

export type SaveResponse = { project: AnimationProject; revision: AnimationRevision; created: boolean }

/** An asset of the project store (F5); `url` is the content route (relative, use apiUrl). */
export type AnimationAsset = {
  assetId: string
  projectId: string
  kind: 'image' | 'video' | 'audio' | 'lottie'
  fileName: string
  mediaType: string
  bytes: number
  sha256: string
  createdAt: string
  video: { width: number; height: number; durationSeconds: number | null } | null
  /** Only on a Lottie; absent on answers of an API older than the kind. */
  lottie?: { width: number; height: number; frameRate: number; frames: number } | null
  url: string
}

export type ImportAssetResponse = { asset: AnimationAsset; created: boolean }

/**
 * POST …/player-assets: the Player's boot assets for a document (relative URLs; `frames.urlPattern` keeps one
 * `%06d` token). Video frames are extracted by the API with the renderer's rule and arguments; a Lottie brings its
 * parsed animation in `data`.
 */
export type PlayerAssetsResponse = {
  assets: Record<string, {
    kind: AnimationAsset['kind']; url: string; frames: { urlPattern: string; count: number; fps: number } | null; data?: unknown
  }>
  extractedFrames: number
}

export type RenderProfile = 'draft' | 'delivery'

export type RenderProbe = {
  videoCodec: string | null; width: number; height: number; pixelFormat: string | null
  frameRate: string | null; averageFrameRate: string | null; frames: number | null; durationSeconds: number
  colorSpace: string | null; colorPrimaries: string | null; colorTransfer: string | null; colorRange: string | null
  audioStreams: number; audioCodec: string | null; audioSampleRate: number | null; audioChannels: number | null
}

export type RenderWarning = { code: string; message: string }

export type RenderFailure = {
  code: string
  message: string
  exitCode: number | null
  detail: unknown
  stderrTail: string[]
  garbageLines: number
  garbageSamples: string[]
  warnings: RenderWarning[]
  failedAt: string
}

/** Also the status of a lint job, which has no `output`: the result is read by asking for the lint again. */
export type RenderStatus = {
  job: { id: string; kind: string; status: string; progress: number; stage: string | null; errorMessage: string | null; createdAt: string; startedAt: string | null; completedAt: string | null; waitReason?: string | null }
  projectId: string
  revisionId: string
  profile: RenderProfile | 'lint'
  output: null | {
    video: string; frameHashes: string; sha256: string; bytes: number; probe: RenderProbe
    encoder: string | null; captureMethod: string | null; elapsedMs: number | null; warnings: RenderWarning[]; completedAt: string
    /** What the mix did; null for a render without sound. */
    audio?: null | { sources: string[]; normalization: string; inputIntegratedLufs: number | null; inputTruePeakDb: number | null
      outputIntegratedLufs: number | null; outputTruePeakDb: number | null }
    /** Frames reused from an interrupted render of the same revision; null when there were none. */
    resumedFrames?: number | null
  }
  failure: RenderFailure | null
  /** The lint this job ran, or the cached one of the revision (a draft never waits for the lint). */
  lint?: { blocking: boolean; errors: number; warnings: number; issues: LintIssue[] } | null
  next: string
}

/** A layout-lint issue (`lint.*` codes): a validation issue plus the frame of its worst occurrence. */
export type LintIssue = ValidationIssue & { frame?: number | null }

/** POST …/lint answered with the result (docs/index.html#animacao-lint); `blocking` means a delivery would be refused. */
export type LintReport = {
  projectId: string
  revisionId: string
  documentSha256: string
  blocking: boolean
  errors: number
  warnings: number
  issues: LintIssue[]
  layoutFrames: number
  motionFrames: number
  captureMethod: string | null
  lintedAt: string
  cached: boolean
  next: string
}

/**
 * API error with the stable body every animation route uses: { code, error, hint?, issues?, failure? }.
 * `animation.lint_blocking` (422 on a delivery request) carries the lint issues, with `frame`, in `issues`;
 * `animation.asset_invalid` (422 on an import) may carry why the file was refused, with the path inside it.
 */
export class AnimationApiError extends Error {
  readonly status: number
  readonly code: string
  readonly hint?: string
  readonly issues?: LintIssue[]
  readonly failure?: RenderFailure

  constructor(status: number, body: { code?: string; error?: string; hint?: string; issues?: LintIssue[]; failure?: RenderFailure }) {
    super(body.error ?? 'Falha na API local (' + status + ').')
    this.status = status
    this.code = body.code ?? 'http.' + status
    this.hint = body.hint ?? undefined
    this.issues = body.issues ?? undefined
    this.failure = body.failure ?? undefined
  }
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(base + path, init)
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new AnimationApiError(0, { code: 'network.unreachable', error: 'A API local não respondeu em ' + apiRoot + '. Inicie o ClipForge (scripts/start.ps1).' })
  }
  if (!response.ok) throw new AnimationApiError(response.status, await response.json().catch(() => ({})))
  return response
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await send(path, init)).json() as Promise<T>
}

const jsonBody = (method: string, payload: unknown, signal?: AbortSignal): RequestInit =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal })

// The document routes take the raw document: the API hashes and stores the
// bytes exactly as sent, so the editor text is sent unchanged (UTF-8).
const documentBody = (text: string, signal?: AbortSignal): RequestInit =>
  ({ method: 'POST', headers: { 'Content-Type': 'application/json; charset=utf-8' }, body: new TextEncoder().encode(text), signal })

// The import routes hash the file as sent (idempotency is by its SHA-256): the bytes read from disk go out untouched.
const fileBody = (bytes: ArrayBuffer, signal?: AbortSignal): RequestInit =>
  ({ method: 'POST', headers: { 'Content-Type': 'application/json; charset=utf-8' }, body: bytes, signal })

export const animationApi = {
  environment: (signal?: AbortSignal) => json<EnvironmentReport>('/environment', { signal }),
  /** The manifest as served (bytes and text), so the Studio can compare it with its own catalog. */
  manifestText: async (signal?: AbortSignal) => (await send('/manifest', { signal })).text(),
  /** With `projectId`, asset props are checked against that project's assets (as saving does). */
  validate: (text: string, signal?: AbortSignal, projectId?: string) =>
    json<ValidateResponse>('/validate?includeComposition=true' + (projectId ? '&projectId=' + projectId : ''), documentBody(text, signal)),
  projects: (signal?: AbortSignal) => json<AnimationProject[]>('/projects', { signal }),
  createProject: (name: string) => json<AnimationProject>('/projects', jsonBody('POST', { name })),
  project: (id: string, signal?: AbortSignal) => json<ProjectDetail>('/projects/' + id, { signal }),
  revision: (project: string, revision: string, signal?: AbortSignal) =>
    json<RevisionDetail>('/projects/' + project + '/revisions/' + revision, { signal }),
  document: async (project: string, revision: string, signal?: AbortSignal) =>
    // Bytes as stored: decoded as UTF-8 text without reformatting.
    new TextDecoder('utf-8', { ignoreBOM: true }).decode(await (await send('/projects/' + project + '/revisions/' + revision + '/document', { signal })).arrayBuffer()),
  saveRevision: (project: string, text: string, expectedCurrentRevisionId: string | null) =>
    json<SaveResponse>('/projects/' + project + '/revisions?expectedCurrentRevisionId=' + (expectedCurrentRevisionId ?? 'none'), documentBody(text)),
  setCurrent: (project: string, revisionId: string, expectedCurrentRevisionId: string | null) =>
    json<AnimationProject>('/projects/' + project + '/current', jsonBody('PUT', { revisionId, expectedCurrentRevisionId })),
  frame: async (project: string, revision: string, frame: number, signal?: AbortSignal) =>
    (await send('/projects/' + project + '/revisions/' + revision + '/frames/' + frame, { signal })).blob(),
  startRender: (project: string, revision: string, profile: RenderProfile) =>
    json<RenderStatus>('/projects/' + project + '/revisions/' + revision + '/renders', jsonBody('POST', { profile })),
  render: (job: string, signal?: AbortSignal) => json<RenderStatus>('/renders/' + job, { signal }),
  /** Long poll: returns when the status changes, the job ends or the timeout passes. */
  waitRender: (job: string, signal?: AbortSignal) => json<RenderStatus>('/renders/' + job + '/wait?timeoutSeconds=20', { signal }),
  cancelRender: (job: string) => json<RenderStatus>('/renders/' + job + '/cancel', { method: 'POST' }),
  assets: (project: string, signal?: AbortSignal) => json<AnimationAsset[]>('/projects/' + project + '/assets', { signal }),
  /** Boot assets of the Player for a document of the project, saved or not (it is validated with the project's context). */
  playerAssets: (project: string, text: string, signal?: AbortSignal) =>
    json<PlayerAssetsResponse>('/projects/' + project + '/player-assets', documentBody(text, signal)),
  /**
   * Imports a file as a project asset: the body is the file, the kind comes from its extension. XMLHttpRequest
   * (not fetch) only because it reports upload progress; same local API, same error body.
   */
  importAsset: (project: string, file: File, onProgress?: (fraction: number) => void, signal?: AbortSignal) =>
    new Promise<ImportAssetResponse>((resolve, reject) => {
      const request = new XMLHttpRequest()
      request.open('POST', base + '/projects/' + project + '/assets?fileName=' + encodeURIComponent(file.name))
      request.responseType = 'text'
      request.upload.onprogress = event => { if (event.lengthComputable) onProgress?.(event.loaded / event.total) }
      request.onload = () => {
        let body: unknown = {}
        try { body = JSON.parse(request.responseText) } catch { /* the status alone is reported */ }
        if (request.status >= 200 && request.status < 300) resolve(body as ImportAssetResponse)
        else reject(new AnimationApiError(request.status, body as { code?: string; error?: string }))
      }
      request.onerror = () => reject(new AnimationApiError(0, { code: 'network.unreachable', error: 'A API local não respondeu em ' + apiRoot + '.' }))
      request.onabort = () => reject(new DOMException('Importação cancelada.', 'AbortError'))
      signal?.addEventListener('abort', () => request.abort(), { once: true })
      request.send(file)
    }),
  /** GPT/Claude exchange (docs/index.html#animacao-intercambio). The package is built from the project's CURRENT revision. */
  exportPackage: async (project: string, request: unknown, signal?: AbortSignal) =>
    (await send('/projects/' + project + '/package', jsonBody('POST', request, signal))).blob(),
  /** Validates an import file without writing; always 200 (the body says valid, stale or already applied). */
  previewImport: (project: string, file: ArrayBuffer, signal?: AbortSignal) =>
    json<unknown>('/projects/' + project + '/imports/preview', fileBody(file, signal)),
  /** Applies the same bytes: 201 new revision, 200 replay of an already applied file, 409 stale, 422 invalid. */
  applyImport: (project: string, file: ArrayBuffer, signal?: AbortSignal) =>
    json<unknown>('/projects/' + project + '/imports/apply', fileBody(file, signal)),
  /** Brand and motion guide of a kit (`clipforge.animation-brand-guide` v1, one brand). */
  brandGuide: (brand: string, signal?: AbortSignal) => json<unknown>('/brands/' + encodeURIComponent(brand) + '/guide', { signal }),
  /** Layout lint of a saved revision: the result when it is known, or the job that makes it (202). */
  lint: (project: string, revision: string, signal?: AbortSignal) =>
    json<LintReport | RenderStatus>('/projects/' + project + '/revisions/' + revision + '/lint', { method: 'POST', signal }),
}

export const isTerminal = (status: string) => status === 'completed' || status === 'failed' || status === 'cancelled'

/**
 * Follows a render or lint job until it ends. The long-poll route only returns early on a STATUS change, so it is used
 * while the job waits in the queue; while it runs, a plain read every second keeps the progress and stage current.
 */
export async function followJob(jobId: string, signal: AbortSignal, onStatus: (status: RenderStatus) => void): Promise<RenderStatus> {
  let current = await animationApi.render(jobId, signal)
  onStatus(current)
  while (!isTerminal(current.job.status)) {
    if (current.job.status === 'queued') current = await animationApi.waitRender(jobId, signal)
    else {
      await new Promise<void>((resolve, reject) => {
        const timer = window.setTimeout(resolve, 1000)
        signal.addEventListener('abort', () => { window.clearTimeout(timer); reject(new DOMException('aborted', 'AbortError')) }, { once: true })
      })
      current = await animationApi.render(jobId, signal)
    }
    onStatus(current)
  }
  return current
}

export function errorText(error: unknown): string {
  if (error instanceof AnimationApiError) return error.code + ': ' + error.message + (error.hint ? ' — ' + error.hint : '')
  return error instanceof Error ? error.message : String(error)
}

export const isAbort = (error: unknown) => error instanceof DOMException && error.name === 'AbortError'
