import { ProductionApiError } from './productionApi'

const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')
export const opportunityPath = '/production/opportunities'

export type Source = 'manual' | 'google_trends' | 'vidiq'
export type ReviewDecision = 'approved' | 'rejected'
export type OpportunityStatus = 'pending_review' | ReviewDecision
export type Rank = {
  score: number
  signals: { name: string; value: number; points: number; maximumPoints: number }[]
}
type Cost = {
  observedCredits: number | null
  observedCost: number | null
  currency: string | null
}
export type Observation = Cost & {
  id: string
  observedAt: string
  recordedAt: string
  searchVolume: number | null
  competitionScore: number | null
  providerOverallScore: number | null
  sourceReference: string | null
  payload: { sha256: string; path: string } | null
  rank: Rank
}
export type Opportunity = {
  id: string
  term: string
  source: Source
  region: string | null
  language: string | null
  status: OpportunityStatus
  createdAt: string
  latestObservation: Observation
  canReview: boolean
}
export type OpportunityDetail = {
  opportunity: Opportunity
  observations: Observation[]
  decision: { status: ReviewDecision; at: string; observationId: string; reason: string } | null
}
export type OpportunityList = { items: Opportunity[]; total: number; limit: number; offset: number }
export type TrendsStatus = { scheduleEnabled: boolean; regions: string[]; intervalMinutes: number }
export type IngestResult = {
  payloadSha256: string
  createdOpportunities: number
  createdObservations: number
  skippedObservations: number
  items: (Cost & { term: string; effect: 'new_opportunity' | 'new_observation' | 'duplicate'; rank: Rank })[]
}

export function listOpportunities(query: URLSearchParams, signal?: AbortSignal) {
  return request<OpportunityList>(`?${query}`, { signal })
}

export function readOpportunity(id: string, signal?: AbortSignal) {
  return request<OpportunityDetail>(`/${encodeURIComponent(id)}`, { signal })
}

export function createOpportunity(input: { term: string; region?: string; language?: string }) {
  return command<OpportunityDetail>('', JSON.stringify(input), crypto.randomUUID())
}

export function reviewOpportunity(item: Opportunity, decision: ReviewDecision, reason: string, key: string) {
  return command<OpportunityDetail>(`/${item.id}/review`,
    JSON.stringify({ expectedObservationId: item.latestObservation.id, decision, confirmed: true, reason }), key)
}

export function readTrendsStatus(signal?: AbortSignal) {
  return request<TrendsStatus>('/trends/status', { signal })
}

export function collectTrends(region: string) {
  return command<IngestResult>('/trends/collect', JSON.stringify({ region }))
}

export function previewOpportunityImport(packageText: string) {
  return command<IngestResult>('/imports/preview', packageText)
}

export function applyOpportunityImport(packageText: string, key: string) {
  return command<IngestResult>('/imports/apply', packageText, key)
}

function command<T>(path: string, body: string, key?: string) {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  if (key) headers.set('Idempotency-Key', key)
  return request<T>(path, { method: 'POST', headers, body })
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const deadline = AbortSignal.timeout(path === '/trends/collect' ? 45_000 : 12_000)
  const signal = init.signal ? AbortSignal.any([init.signal, deadline]) : deadline
  const response = await fetch(`${api}/opportunities${path}`, { ...init, signal })
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { code?: string; error?: string } | null
    throw new ProductionApiError(response.status, payload?.code, payload?.error || `A API local retornou HTTP ${response.status}.`)
  }
  return await response.json() as T
}
