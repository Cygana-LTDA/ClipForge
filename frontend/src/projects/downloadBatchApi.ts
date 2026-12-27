import type { Dependency } from './youtubeHealth'

const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')
export const downloadAuthorizationTypes = ['Uso próprio', 'Licença aberta', 'Autorização do titular', 'Domínio público'] as const

export const maxBatchLinks = 20
export const videoQualities = ['best', '2160p', '1440p', '1080p', '720p', '480p', '360p'] as const
export type DownloadFormat = 'audio' | 'video'

export type BatchLink = {
  url: string
  format: DownloadFormat
  quality?: string
  authorizationConfirmed: boolean
  authorizationType: string
  authorizationNotes?: string
  /** Seconds of the video. Both or none: without them the whole video is downloaded. */
  startSeconds?: number
  endSeconds?: number
}

export type BatchSummary = {
  id: string
  createdAt: string
  itemCount: number
}

type DownloadJob = {
  id: string
  status: string
  progress: number
  stage?: string
}

export type DownloadBatch = {
  id: string
  createdAt: string
  items: {
    index: number
    url: string
    format: string
    quality?: string
    status: string
    error?: string
    projectId?: string
    startSeconds?: number
    endSeconds?: number
    job?: DownloadJob
    canRetry: boolean
  }[]
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(api + path, init)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error || body.detail || 'Não foi possível consultar o lote.')
  }
  return (response.headers.get('Content-Type')?.includes('json') ? response.json() : undefined) as Promise<T>
}

const batchesPath = '/downloads/batches'

export const listDependencies = (signal: AbortSignal) => request<Dependency[]>('/downloads/dependencies', { signal })
export const listBatches = (signal: AbortSignal) => request<BatchSummary[]>(batchesPath, { signal })
export const readBatch = (id: string, signal?: AbortSignal) => request<DownloadBatch>(batchesPath + '/' + id, { signal })
export const beginBatch = (id: string, items: BatchLink[]) => request<DownloadBatch>(batchesPath, {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, items }),
})
export const retryLink = (id: string, index: number) => request<void>(batchesPath + '/' + id + '/items/' + index + '/retry', { method: 'POST' })
export const cancelDownloadJob = (id: string) => request<DownloadJob>('/jobs/' + id + '/cancel', { method: 'POST' })
export const audioDownloadHref = (id: string) => api + '/downloads/' + id + '/audio'
