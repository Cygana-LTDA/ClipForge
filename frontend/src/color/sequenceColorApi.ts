import { request, RequestError, requestResponse } from '../shared/projectMedia'
import { fromZero, pictureFromZero } from './sequenceColor'
import type { ColorLayer, Grade } from './sequenceColor'
import type { ColorProposal, Task } from './sequenceColorAuto'
import { reasonIn } from './sequenceColorWords'
import { ColourTables } from './colorTables'
import { readTables } from './sequenceColorLive'
import type { ColorSteps, ColorTable } from './sequenceColorLive'

/** The colour routes of the sequence (docs/index.html#api-cor). `path` is `/projects/{id}/sequence`. */
const json = { 'Content-Type': 'application/json' }
const post = (body: string) => ({ method: 'POST', headers: json, body })

/** `draft`: a conversion with fewer points, in milliseconds, for while its controls move. */
async function fetchTables(path: string, grade: string, clock: number, signal: AbortSignal, draft = false): Promise<ColorTable[]> {
  const ask = clock < 0 ? fromZero({ grade: JSON.parse(grade) as Grade, frame: clock }) : null
  const response = await requestResponse(`${path}/color/table?frame=${ask?.frame ?? clock}${draft ? '&draft=true' : ''}`, { ...post(ask ? JSON.stringify(ask.grade) : grade), signal })
  const [first, ...rest] = readTables(response.headers.get('X-Color-Table-Size'), await response.arrayBuffer())
  const steps = response.headers.get('X-Color-Steps')
  return [{ ...first, effects: (response.headers.get('X-Color-Effects') ?? '').split(',').map(name => name.trim()).filter(Boolean), ...(steps && { steps: JSON.parse(steps) as ColorSteps }) }, ...rest]
}

const places = new Map<string, ColourTables>()
/** The tables of a project, which the area of the colour and the stage of the edited video share. */
export function tablesOf(path: string): ColourTables {
  const tables = places.get(path) ?? new ColourTables((text, clock, signal, draft) => fetchTables(path, text, clock, signal, draft))
  places.set(path, tables)
  return tables
}

/** The two grades as the server draws them, in the order of the render. */
export const both = (segment: string | null, sequence: string | null) => `{"segment":${segment ?? 'null'},"sequence":${sequence ?? 'null'}}`

/** Without `colors`, the picture as it was recorded; with them, the one FFmpeg coloured: a grade, or `{ segment, sequence }`. */
export async function fetchPicture(url: string, signal: AbortSignal, colors?: string): Promise<Blob> {
  const [place, body] = colors === undefined ? [url] : pictureFromZero(url, colors)
  const response = await requestResponse(place, { signal, ...(body !== undefined && post(body)) })
  return response.blob()
}

/** The temperature and the tint that turn these pixels of the recording grey. The calculation is the inverse of the white of the server. */
export const pickWhite = (path: string, body: { grade: Grade; layer: string; frame: number; pixels: number[][] }) =>
  request<{ temperature: number; tint: number }>(`${path}/color/white`, post(JSON.stringify(fromZero(body))))

/** The values of a range of colours that takes these pixels of the recording, as they arrive at the layer. */
export const pickRange = (path: string, body: { grade: Grade; layer: string; frame: number; pixels: number[][] }) =>
  request<{ values: Record<string, number> }>(`${path}/color/range`, post(JSON.stringify(fromZero(body)))).then(({ values }) => values)

/** The picture cannot be made yet because the person was not cut out of this segment. It is a work to ask for, and not a colour that was refused. */
export const isUncut = (error: unknown) => error instanceof RequestError && error.refusal?.code === 'person-missing'

/** What the file of the recording says about itself, and the conversions ready to be accepted. Nobody applies them but the person. */
export type RecordingColor = {
  source: { transfer?: string | null; primaries?: string | null; matrix?: string | null; range?: string | null; bitDepth?: number | null; make?: string | null; model?: string | null
    maxContentLight?: number | null; masteringPeak?: number | null; isHdr?: boolean; saysOrdinary?: boolean }
  hint: { type: 'hdr' | 'log'; certain: boolean; reason: string; profiles: string[] } | null
  layers: ColorLayer[]; logLayers: ColorLayer[]
}
export const readRecording = (path: string) => request<RecordingColor>(`${path}/color/source`)

export type ColorNotice = { layerId: string | null; code: string; message: string }
/** `size`: of the exported file, whose loss is measured. */
export const readNotices = (path: string, grade: Grade, signal: AbortSignal, size?: number) =>
  request<{ conversions: ColorNotice[]; export: ColorNotice[]; video?: ColorNotice[] }>(`${path}/color/notices${size ? `?size=${size}` : ''}`, { ...post(JSON.stringify(grade)), signal })

export async function makeCube(path: string, grade: Grade, clock: number, size: number, licenseConfirmed: boolean): Promise<Blob> {
  const ask = fromZero({ grade, frame: clock })
  const response = await requestResponse(`${path}/color/cube?frame=${ask.frame}&size=${size}${licenseConfirmed ? '&licenseConfirmed=true' : ''}`, post(JSON.stringify(ask.grade)))
  return response.blob()
}

/** Measures the recording and proposes numbers, for one segment at a time: so the screen can say how far it is. Leaving the request stops the reading on the server. */
export const propose = (path: string, revisionId: string, task: Task, body: object, signal: AbortSignal) =>
  request<{ segments: ColorProposal[] }>(`${path}/revisions/${revisionId}/color/${task}`, { ...post(JSON.stringify(body)), signal }).then(({ segments }) => segments[0])

/** Why a request failed, in the words of the screen. `grades`: the colours it was about, whose layers the server may name. */
export const reasonOf = reasonIn

// ---- What the computer keeps for every project ----

export type ColorLut = { sha256: string; fileName: string; bytes: number; is3D: boolean; size: number; title: string; creator: string; license: string
  licenseUrl?: string | null; sourceUrl?: string | null; authorization: string; restrictions?: string | null; role: string; expects: string; produces: string; notes: string[] }
export const listLuts = () => request<ColorLut[]>('/color/luts')
export const retireLut = (sha256: string) => request<ColorLut>(`/color/luts/${sha256}`, { method: 'DELETE' })
export function importLut(file: File, answers: Record<string, string | boolean | null>): Promise<ColorLut> {
  const body = new FormData()
  body.set('metadata', JSON.stringify(answers))
  body.set('file', file)
  return request<ColorLut>('/color/luts', { method: 'POST', body })
}

export type ColorStyle = { id: string; name: string; grade: Grade; missingTables: string[] }
export const listStyles = () => request<ColorStyle[]>('/color/styles')
export const putStyle = (id: string, change: { name?: string; grade?: Grade }) => request<ColorStyle>(`/color/styles/${id}`, { method: 'PUT', headers: json, body: JSON.stringify(change) })
export const retireStyle = (id: string) => request<ColorStyle>(`/color/styles/${id}`, { method: 'DELETE' })
