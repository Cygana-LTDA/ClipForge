export const productionPath = '/production'
const projectsEndpoint = '/production-projects'
const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

/** Production language: English or Brazilian Portuguese (clipforge.production-brief v2). */
export type ProductionLanguage = 'en' | 'pt-BR'

export type Brief = {
  title: string
  language: ProductionLanguage
  audience: string
  format: '16:9'
  targetDurationSeconds: number
}

export type RevisionStatus = 'pending_review' | 'approved' | 'rejected'

export type ProductionState = {
  contract: 'clipforge.production-state'
  version: 1
  id: string
  status: 'active' | 'cancelled'
  stage: 'brief'
  stageStatus: RevisionStatus
  createdAt: string
  updatedAt: string
  currentRevisionId: string
  approvedRevisionId: string | null
  brief: Brief
  capabilities: { createRevision: boolean; reviewRevision: boolean; cancel: boolean }
  pendingHumanGate: { kind: 'brief_review'; revisionId: string } | null
}

export type ProductionDetail = ProductionState & {
  revisions: {
    id: string
    number: number
    brief: Brief
    status: RevisionStatus | 'superseded'
    createdAt: string
    artifact: { path: string; sha256: string }
  }[]
  audit: { action: string; requestId: string; revisionId: string | null }[]
}

export type ProductionPlanSource = {
  planId: string
  revision: {
    number: number
    document: {
      title: string
      theme: string
      script: string | null
      materials: {
        id: string
        title: string
        description?: string | null
        reference?: string | null
        source?: string | null
        license?: string | null
        authorization?: string | null
      }[]
    }
  }
}

export type ProductionMutation =
  | { operation: 'create'; brief: Brief }
  | { operation: 'revise'; projectId: string; expectedRevisionId: string; brief: Brief }
  | { operation: 'review'; projectId: string; revisionId: string; decision: 'approved' | 'rejected'; reason?: string }
  | { operation: 'cancel'; projectId: string; reason?: string }

export type PendingMutation = { key: string; mutation: ProductionMutation }

const pendingStorageKey = `clipforge.production.pending.v1:${api}`

export function loadPendingProduction(): PendingMutation | null {
  try {
    const value = sessionStorage.getItem(pendingStorageKey)
    if (!value) return null
    const pending = JSON.parse(value) as Partial<PendingMutation> | null
    return pending?.key && pending.mutation ? { key: pending.key, mutation: pending.mutation } : null
  } catch {
    return null
  }
}

export function storePendingProduction(pending: PendingMutation | null) {
  try {
    if (pending) sessionStorage.setItem(pendingStorageKey, JSON.stringify(pending))
    else sessionStorage.removeItem(pendingStorageKey)
  } catch {
    // A blocked session store still allows retries while this page stays open.
  }
}

export class ProductionApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(status: number, code: string | undefined, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const timeout = AbortSignal.timeout(15000)
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  const response = await fetch(api + path, { ...init, signal })
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { code?: string; error?: string }
    throw new ProductionApiError(response.status, body.code, body.error || `A API local retornou ${response.status}.`)
  }
  return response.json() as Promise<T>
}

function verifyVersion<T extends ProductionState>(value: T): T {
  if (value.contract !== 'clipforge.production-state' || value.version !== 1) {
    throw new Error('A versão retornada pela API é incompatível com este estúdio.')
  }
  return value
}

export async function listProductions(signal?: AbortSignal) {
  return (await request<ProductionState[]>(projectsEndpoint, { signal })).map(verifyVersion)
}

export async function readProduction(projectId: string, signal?: AbortSignal) {
  return verifyVersion(await request<ProductionDetail>(`${projectsEndpoint}/${projectId}`, { signal }))
}

export async function readProductionPlanSource(projectId: string, signal?: AbortSignal) {
  try {
    return await request<ProductionPlanSource>(`${projectsEndpoint}/${projectId}/video-plan`, { signal })
  } catch (error) {
    if (error instanceof ProductionApiError && error.status === 404) return null
    throw error
  }
}

export async function submitProduction({ key, mutation }: PendingMutation) {
  let path = projectsEndpoint
  let payload: object
  switch (mutation.operation) {
    case 'create':
      payload = { brief: mutation.brief }
      break
    case 'revise':
      path += `/${mutation.projectId}/revisions`
      payload = { brief: mutation.brief, expectedRevisionId: mutation.expectedRevisionId }
      break
    case 'review':
      path += `/${mutation.projectId}/revisions/${mutation.revisionId}/review`
      payload = { decision: mutation.decision, confirmed: true, reason: mutation.reason }
      break
    case 'cancel':
      path += `/${mutation.projectId}/cancel`
      payload = { confirmed: true, reason: mutation.reason }
      break
  }
  return verifyVersion(await request<ProductionDetail>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
    body: JSON.stringify({ ...payload, actor: { requestId: key } }),
  }))
}

export async function verifyProductionMutation(pending: PendingMutation) {
  const receipt = await submitProduction(pending)
  const current = await readProduction(receipt.id).catch((error: unknown) => {
    throw new Error('A solicitação foi recebida, mas a consulta de confirmação falhou.', { cause: error })
  })
  const actions = {
    create: 'create_project',
    revise: 'create_revision',
    review: pending.mutation.operation === 'review' && pending.mutation.decision === 'approved'
      ? 'approve_revision' : 'reject_revision',
    cancel: 'cancel_project',
  }
  if (!current.audit.some(entry => entry.requestId === pending.key && entry.action === actions[pending.mutation.operation])) {
    throw new Error('A API ainda não confirmou a operação no histórico da produção.')
  }
  return current
}
