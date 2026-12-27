import { ProductionApiError } from '../shared/productionMediaApi'

export const planningPath = '/production/planning'
const endpoint = '/video-plans'
const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

export type DraftStatus = 'idea' | 'planning' | 'ready_for_review' | 'archived'
export type PlanPriority = 'low' | 'normal' | 'high'
export type MaterialKind = 'link' | 'research' | 'text' | 'visual_reference' | 'local_file' | 'b_roll'

export type PlanMaterial = {
  id: string
  title: string
  kind: MaterialKind
  description?: string | null
  reference?: string | null
  source?: string | null
  license?: string | null
  authorization?: string | null
}

export type PlanChecklistItem = { id: string; label: string; done: boolean }

export type PlanDocument = {
  title: string
  theme: string
  objective?: string | null
  audience?: string | null
  format?: string | null
  language?: string | null
  targetDurationSeconds?: number | null
  series?: string | null
  priority?: PlanPriority | null
  targetDate?: string | null
  owner?: string | null
  synopsis?: string | null
  script?: string | null
  notes?: string | null
  status?: DraftStatus | null
  opportunityId?: string | null
  materials?: PlanMaterial[] | null
  checklist?: PlanChecklistItem[] | null
}

export type PlanStatus = DraftStatus | 'in_production'
export const planStatusLabels: Record<PlanStatus, string> = {
  idea: 'Ideia', planning: 'Em planejamento', ready_for_review: 'Pronto para revisão', in_production: 'Em produção', archived: 'Arquivado',
}
export type PlanSummary = {
  id: string
  title: string
  theme: string
  series: string | null
  priority: PlanPriority | null
  targetDate: string | null
  status: PlanStatus
  opportunityId: string | null
  productionProjectId: string | null
  currentRevisionId: string
  createdAt: string
  updatedAt: string
}

export type ThemeDecision = 'approved' | 'rejected'
type ThemeReview = { decision: ThemeDecision; reason: string | null; reviewedAt: string }
export type PlanRevisionSummary = { id: string; number: number; createdAt: string; themeReview: ThemeReview | null }
export type PlanRevision = PlanRevisionSummary & { document: PlanDocument }

export type PlanDetail = PlanSummary & {
  currentRevision: PlanRevision
  revisions: PlanRevisionSummary[]
  link: { planId: string; revisionId: string; productionProjectId: string; createdAt: string } | null
  audit: {
    action: string
    requestId: string
    revisionId: string
    agentRunId: string | null
    skill: string | null
    skillVersion: string | null
    createdAt: string
    confirmed: boolean | null
    reason: string | null
  }[]
  pendingChecklist: PlanChecklistItem[]
  capabilities: { edit: boolean; reviewTheme: boolean; handoff: boolean; openProduction: boolean }
  handoffBlockers: string[]
}

export type PlanFilters = { q: string; status: PlanStatus | ''; series: string; targetFrom: string; targetTo: string }
export type PlanPreview = { action: string; planId: string | null; expectedRevisionId: string | null; changes: string[]; previewToken: string }
export type PlanningCommand =
  | { action: 'create'; document: PlanDocument }
  | { action: 'revise'; planId: string; expectedRevisionId: string; document: PlanDocument }
  | { action: 'review'; planId: string; expectedRevisionId: string; decision: ThemeDecision; reason?: string }
  | { action: 'handoff'; planId: string; expectedRevisionId: string }
  | { action: 'apply_package'; planId: string; packageJson: string; previewToken: string }
export type PendingPlanningCommand = { key: string; command: PlanningCommand }
export type LocalPlanDraft = { baseRevisionId: string; document: PlanDocument }

export function planPath(planId: string) { return `${planningPath}/${encodeURIComponent(planId)}` }
export function planExportPath(planId: string, format: 'context' | 'package') { return `${api}${endpoint}/${encodeURIComponent(planId)}/${format}` }

export function planningError(error: unknown) {
  if (error instanceof DOMException && error.name === 'TimeoutError') return 'A consulta à API local excedeu o tempo de resposta.'
  if (error instanceof TypeError) return 'A API local está indisponível. Verifique a conexão e tente novamente.'
  return error instanceof Error ? error.message : 'Não foi possível concluir a operação.'
}

const storagePrefix = `clipforge.planning.v1:${api}`

function readStored<T>(storage: Storage, key: string): T | null {
  try { return JSON.parse(storage.getItem(key) ?? 'null') as T | null }
  catch { return null }
}

function writeStored(storage: Storage, key: string, value: unknown): boolean {
  try {
    if (value === null) storage.removeItem(key)
    else storage.setItem(key, JSON.stringify(value))
    return true
  } catch { return false }
}

export function readPlanDraft(planId: string) { return readStored<LocalPlanDraft>(localStorage, `${storagePrefix}:${planId}:draft`) }
export function storePlanDraft(planId: string, draft: LocalPlanDraft | null) { return writeStored(localStorage, `${storagePrefix}:${planId}:draft`, draft) }

export function readPendingPlanning(planId?: string) { return readStored<PendingPlanningCommand>(sessionStorage, `${storagePrefix}:${planId ?? 'new'}:pending`) }
export function storePendingPlanning(planId: string | undefined, pending: PendingPlanningCommand | null) { return writeStored(sessionStorage, `${storagePrefix}:${planId ?? 'new'}:pending`, pending) }

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const timeout = AbortSignal.timeout(15_000)
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  const response = await fetch(api + path, { ...init, signal })
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { code?: string; error?: string; detail?: string }
    throw new ProductionApiError(response.status, error.code, error.error ?? error.detail ?? `A API local retornou ${response.status}.`)
  }
  return response.json() as Promise<T>
}

export function listPlans(filters: PlanFilters, signal?: AbortSignal) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value.trim()) query.set(key, value.trim())
  }
  return request<PlanSummary[]>(`${endpoint}?${query}`, { signal })
}

export function readPlan(planId: string, signal?: AbortSignal) {
  return request<PlanDetail>(`${endpoint}/${encodeURIComponent(planId)}`, { signal })
}

export function readPlanRevision(planId: string, revisionId: string, signal?: AbortSignal) {
  return request<PlanRevision>(`${endpoint}/${encodeURIComponent(planId)}/revisions/${encodeURIComponent(revisionId)}`, { signal })
}

export function previewPlanPackage(planId: string, packageJson: string, signal?: AbortSignal) {
  return request<PlanPreview>(`${endpoint}/${encodeURIComponent(planId)}/package/preview`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: `{"package":${packageJson}}`, signal,
  })
}

export async function verifyPlanningCommand({ key, command }: PendingPlanningCommand) {
  let path = command.action === 'create' ? endpoint : `${endpoint}/${encodeURIComponent(command.planId)}`
  let payload: object
  switch (command.action) {
    case 'create':
      payload = { document: command.document }
      break
    case 'revise':
      path += '/revisions'
      payload = { document: command.document, expectedRevisionId: command.expectedRevisionId }
      break
    case 'review':
      path += '/theme-review'
      payload = { expectedRevisionId: command.expectedRevisionId, confirmed: true, decision: command.decision, reason: command.reason }
      break
    case 'handoff':
      path += '/handoff'
      payload = { expectedRevisionId: command.expectedRevisionId, confirmed: true }
      break
    case 'apply_package':
      path += '/package/apply'
      payload = { previewToken: command.previewToken }
      break
  }
  const envelope = JSON.stringify({ ...payload, actor: { requestId: key } })
  // Preserve package bytes until server validation so duplicate keys cannot be silently collapsed.
  const body = command.action === 'apply_package' ? `{"package":${command.packageJson},${envelope.slice(1)}` : envelope
  const receipt = await request<PlanDetail>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
    body,
  })
  const current = await readPlan(receipt.id).catch((error: unknown) => {
    throw new Error('A API recebeu o comando e a consulta de confirmação falhou.', { cause: error })
  })
  // The write response can be lost or overtaken; the request ID survives later revisions.
  const actions = {
    create: ['create_plan'], revise: ['revise_plan'], apply_package: ['apply_package'],
    review: [command.action === 'review' && command.decision === 'approved' ? 'approve_theme' : 'reject_theme'],
    handoff: ['handoff', 'recover_handoff'],
  }
  const audit = current.audit.find(event => event.requestId === key && actions[command.action].includes(event.action))
  if (!audit || (command.action === 'handoff' && !current.link)) {
    throw new Error('A API ainda não confirmou esta operação no histórico da pauta.')
  }
  return current
}
