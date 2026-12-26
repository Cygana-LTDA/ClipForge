import { request, requestResponse } from './projectMedia'
import type { Grade } from './sequenceColor'
import { readTables } from './sequenceColorLive'
import type { ColorTable } from './sequenceColorLive'

/** The colour routes of the sequence (docs/index.html#api-cor). `path` is `/projects/{id}/sequence`. */
const json = { 'Content-Type': 'application/json' }

export async function fetchTables(path: string, grade: string, clock: number, signal: AbortSignal): Promise<ColorTable[]> {
  const response = await requestResponse(`${path}/color/table?frame=${clock}`, { method: 'POST', headers: json, body: grade, signal })
  return readTables(response.headers.get('X-Color-Table-Size'), await response.arrayBuffer())
}

/** Without `grade`, the picture as it was recorded; with it, the one FFmpeg coloured. */
export async function fetchPicture(url: string, signal: AbortSignal, grade?: string): Promise<Blob> {
  const response = await requestResponse(url, { signal, ...(grade !== undefined && { method: 'POST', headers: json, body: grade }) })
  return response.blob()
}

/** The temperature and the tint that turn these pixels of the recording grey. The calculation is the inverse of the white of the server. */
export const pickWhite = (path: string, body: { grade: Grade; layer: string; frame: number; pixels: number[][] }) =>
  request<{ temperature: number; tint: number }>(`${path}/color/white`, { method: 'POST', headers: json, body: JSON.stringify(body) })
