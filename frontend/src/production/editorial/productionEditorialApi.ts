import type { SourceOrigin } from '../../shared/SourceTitle'
import { ProductionApiError } from '../../shared/productionMediaApi'

export type EditorialStage = 'research' | 'script'
export type EditorialDecision = 'approved' | 'rejected'
type EditorialReview = { decision: EditorialDecision; reason: string | null; reviewedAt: string }
export type EditorialRevisionSummary = { id: string; number: number; briefRevisionId: string; createdAt: string; review: EditorialReview | null }
export type EditorialAudit = {
  action: string; revisionId: string; requestId: string; agentRunId: string | null; skill: string | null;
  skillVersion: string | null; createdAt: string; confirmed: boolean | null; reason: string | null;
}

/** A web page has `url`; a document or a calculation has `origin` and `note` in its place. */
export type ResearchSource = { id: string; title: string; url?: string | null; accessedAt: string; author?: string | null; note?: string | null; origin?: SourceOrigin | null }
export type ResearchClaim = {
  id: string; text: string; classification: 'verified' | 'conflicting' | 'hypothesis' | 'creative';
  evidence: { sourceId: string; excerpt: string }[]; note?: string | null;
}
export type ResearchDocument = { sources: ResearchSource[]; claims: ResearchClaim[]; gaps: { id: string; description: string }[] }
export type ResearchRevision = EditorialRevisionSummary & { document: ResearchDocument }
export type ResearchDetail = {
  productionProjectId: string; briefRevisionId: string | null; currentRevisionId: string | null; approvedRevisionId: string | null;
  currentRevision: ResearchRevision | null; revisions: EditorialRevisionSummary[]; audit: EditorialAudit[];
  capabilities: { import: boolean; review: boolean; approve: boolean }; blockers: string[];
}

export type ScriptParagraph = {
  id: string; text: string; kind: 'factual' | 'hypothesis' | 'dramatization' | 'editorial'; claimIds: string[]; pauseAfterMilliseconds: number;
}
export type ScriptSection = { id: string; title: string; kind: 'hook' | 'development' | 'payoff' | 'conclusion' | 'section'; paragraphs: ScriptParagraph[] }
export type ScriptDocument = {
  title: string; language: 'en' | 'pt-BR'; sections: ScriptSection[]; glossary: { term: string; pronunciation: string; note?: string | null }[];
  structure?: 'free';
}
export type ScriptDuration = {
  wordCount: number; pauseMilliseconds: number; estimatedMilliseconds: number; wordsPerMinute: number;
  baseline: string; tolerancePercent: number | null;
}
/** The current script timed by the voice of the latest narration profile; `measured` is false when that voice has no rhythm of its own. */
export type ScriptVoiceDuration = { modelId: string; voice: string; speed: number; measured: boolean; duration: ScriptDuration }
export type ScriptRevision = EditorialRevisionSummary & { researchRevisionId: string; document: ScriptDocument; duration: ScriptDuration }
type ScriptRevisionSummary = Omit<ScriptRevision, 'document'> & { title: string; documentSha256: string }
export type ScriptDetail = {
  productionProjectId: string; briefRevisionId: string | null; researchRevisionId: string | null; currentRevisionId: string | null;
  approvedRevisionId: string | null; effectiveApprovedRevisionId: string | null; currentRevision?: ScriptRevision | null;
  revisions: ScriptRevisionSummary[]; audit: EditorialAudit[]; blockers: string[]; capabilities: { canImport: boolean; canReview: boolean };
  pendingHumanGate: { kind: 'script_review'; revisionId: string } | null; voiceDuration?: ScriptVoiceDuration | null;
}

export type ResearchPreview = {
  briefRevisionId: string; expectedResearchRevisionId: string | null; sourceCount: number; claimCount: number; gapCount: number; blockers: string[];
}
export type ScriptPreview = {
  productionProjectId: string; expectedRevisionId: string | null; briefRevisionId: string; researchRevisionId: string;
  nextRevisionNumber: number; duration: ScriptDuration; documentSha256: string;
}

type EditorialCommand =
  | { action: 'import'; packageJson: string; requestId?: string }
  | { action: 'review'; revisionId: string; decision: EditorialDecision; reason?: string }
export type PendingEditorialCommand = { key: string; command: EditorialCommand }

const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

function base(projectId: string, stage: EditorialStage) { return `/production-projects/${encodeURIComponent(projectId)}/${stage}` }
export function editorialExportPath(projectId: string, stage: EditorialStage) { return `${api}${base(projectId, stage)}/package` }

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const timeout = AbortSignal.timeout(15_000)
  const signal = options?.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  const response = await fetch(api + path, { ...options, signal })
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { code?: string; error?: string; detail?: string }
    throw new ProductionApiError(response.status, error.code, error.error ?? error.detail ?? `A API local retornou ${response.status}.`)
  }
  return response.json() as Promise<T>
}

function post<T>(path: string, body: string, key?: string, signal?: AbortSignal) {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  if (key) headers.set('Idempotency-Key', key)
  return request<T>(path, { method: 'POST', headers, body, signal })
}

export function readResearch(projectId: string, signal?: AbortSignal) { return request<ResearchDetail>(base(projectId, 'research'), { signal }) }
export function readScript(projectId: string, signal?: AbortSignal) { return request<ScriptDetail>(base(projectId, 'script'), { signal }) }

export function readResearchRevision(projectId: string, revisionId: string, signal?: AbortSignal) {
  return request<ResearchRevision>(`${base(projectId, 'research')}/revisions/${encodeURIComponent(revisionId)}`, { signal })
}

export function readScriptRevision(projectId: string, revisionId: string, signal?: AbortSignal) {
  return request<ScriptRevision>(`${base(projectId, 'script')}/revisions/${encodeURIComponent(revisionId)}`, { signal })
}

export function previewResearch(projectId: string, packageJson: string, signal?: AbortSignal) {
  // Embed the original package so the server can reject duplicate or unknown keys.
  return post<ResearchPreview>(`${base(projectId, 'research')}/imports?dryRun=true`, `{"package":${packageJson}}`, undefined, signal)
}

export function previewScript(projectId: string, packageJson: string, signal?: AbortSignal) {
  return post<ScriptPreview>(`${base(projectId, 'script')}/imports/preview`, packageJson, undefined, signal)
}

export async function mutateEditorial(projectId: string, stage: 'research', operation: PendingEditorialCommand): Promise<ResearchDetail>
export async function mutateEditorial(projectId: string, stage: 'script', operation: PendingEditorialCommand): Promise<ScriptDetail>
export async function mutateEditorial(projectId: string, stage: EditorialStage, operation: PendingEditorialCommand): Promise<ResearchDetail | ScriptDetail>
export async function mutateEditorial(projectId: string, stage: EditorialStage, { key, command }: PendingEditorialCommand) {
  const route = base(projectId, stage)
  let requestId = key
  let revisionId: string | undefined
  let action: string
  if (command.action === 'import') {
    action = `import_${stage}`
    if (stage === 'research') await post(`${route}/imports`, `{"package":${command.packageJson},"actor":{"requestId":"${key}"}}`, key)
    else {
      requestId = command.requestId ?? key
      const receipt = await post<{ revision: ScriptRevision }>(`${route}/imports/apply`, command.packageJson, key)
      revisionId = receipt.revision.id
    }
  } else {
    revisionId = command.revisionId
    action = `${command.decision === 'approved' ? 'approve' : 'reject'}_${stage}`
    await post(`${route}/revisions/${encodeURIComponent(command.revisionId)}/review`, JSON.stringify({
      decision: command.decision, confirmed: true, reason: command.reason, actor: { requestId: key },
    }), key)
  }

  const current = await request<ResearchDetail | ScriptDetail>(route).catch((error: unknown) => {
    throw new Error('A API recebeu o comando e a leitura de confirmação falhou.', { cause: error })
  })
  if (!current.audit.some(event => event.requestId === requestId && event.action === action
    && (!revisionId || event.revisionId === revisionId))) {
    throw new Error('O histórico ainda não confirmou a operação desta revisão.')
  }
  return current
}
