import { reasonOfAnswer } from './plainReason.ts'

export const API = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

/** Look of a simple cut (docs/index.html#aparencia-corte). Without the object the cut keeps the classic look. */
export type ClipAppearance = { background: 'blur' | 'full-screen'; showNumber: boolean; showTitle: boolean; showProgress: boolean }
export type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean' | 'custom'
export type CaptionStyleOptions = { fontName?: string; textColor?: string; highlightColor?: string; fontSize?: number; position?: 'top' | 'center' | 'bottom' }
export type Clip = { id: string; sequenceNumber: number; title: string; description: string; startSeconds: number; endSeconds: number; subtitlesEnabled: boolean; captionStyle: CaptionStyle; captionStyleOptions: CaptionStyleOptions; appearance?: ClipAppearance | null; status: string; hasOutput: boolean; errorMessage?: string }
export type Project = { id: string; name: string; originalFileName: string; durationSeconds: number; width: number; height: number; fps: number; videoCodec: string; audioCodec?: string; hasAudio: boolean; fileSizeBytes: number; hasTranscript: boolean; createdAt?: string; originalCreator?: string; sourceReference?: string; authorizationType?: string; authorizationNotes?: string; clips?: Clip[] }
export type Job = { id: string; kind: string; status: string; progress: number; errorMessage?: string; projectId?: string; stage?: string; downloadedBytes?: number; totalBytes?: number; speedBytesPerSecond?: number; etaSeconds?: number; activityAt?: string }

export class RequestError extends Error {
  readonly status: number
  /** Why the server refused, as data (docs/index.html#cor-recusas): the colour makes its sentence from here, and the others show the message. */
  readonly refusal?: { code: string; layer?: string; part?: string; away?: boolean; values?: Record<string, string | number | boolean> }

  constructor(status: number, message: string, refusal?: RequestError['refusal']) {
    super(message)
    this.status = status
    this.refusal = refusal
  }
}

/** What to say of a request that failed. A browser says only, in English, that nobody answered. */
export const reasonToTell = (reason: unknown) => reason instanceof TypeError ? 'O ClipForge não respondeu. Veja se ele está aberto neste computador e tente de novo.' : (reason as Error).message

/** The API read the request and said no, as opposed to being offline, busy or broken. */
export function isRefusal(error: unknown) {
  return error instanceof RequestError && error.status >= 400 && error.status < 500 && ![408, 425, 429].includes(error.status)
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  return (await requestResponse(url, init)).json() as Promise<T>
}

export async function requestResponse(url: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new RequestError(response.status, reasonOfAnswer(url, body.error || body.detail || `Falha na requisição (${response.status})`), body.refusal)
  }
  return response
}

export function formatTime(seconds: number) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}
