export const API = 'http://127.0.0.1:5187/api'

export type CaptionStyle = 'karaoke' | 'minimal' | 'tiktok' | 'gaming' | 'mrbeast' | 'clean' | 'custom'
export type CaptionStyleOptions = { fontName?: string; textColor?: string; highlightColor?: string; fontSize?: number; position?: 'top' | 'center' | 'bottom' }
export type Clip = { id: string; sequenceNumber: number; title: string; description: string; startSeconds: number; endSeconds: number; subtitlesEnabled: boolean; captionStyle: CaptionStyle; captionStyleOptions: CaptionStyleOptions; status: string; hasOutput: boolean; errorMessage?: string }
export type Project = { id: string; name: string; originalFileName: string; durationSeconds: number; width: number; height: number; fps: number; videoCodec: string; audioCodec?: string; hasAudio: boolean; fileSizeBytes: number; hasTranscript: boolean; createdAt?: string; originalCreator?: string; sourceReference?: string; authorizationType?: string; authorizationNotes?: string; clips?: Clip[] }
export type Job = { id: string; kind: string; status: string; progress: number; errorMessage?: string; projectId?: string; stage?: string; downloadedBytes?: number; totalBytes?: number; speedBytesPerSecond?: number; etaSeconds?: number; activityAt?: string }

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  return (await requestResponse(url, init)).json() as Promise<T>
}

export async function requestResponse(url: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`${API}${url}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error || body.detail || `Falha na requisição (${response.status})`)
  }
  return response
}

export function formatTime(seconds: number) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}
