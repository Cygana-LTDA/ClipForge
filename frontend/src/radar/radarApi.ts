
export const radarPath = '/radar'
const api = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

export const modes = { lotus: 'Lotus', clipes: 'Clipes', 'canal-dark': 'Canal Dark' }
export const platforms = {
  'google-trends': 'Google Trends', youtube: 'YouTube', tiktok: 'TikTok Creative Center',
  instagram: 'Instagram', reddit: 'Reddit', twitch: 'Twitch',
}
export const levels = { high: 'Alta', medium: 'Média', low: 'Baixa' }
export const statuses = {
  suggested: 'Sugerida', planned: 'Planejada', 'in-production': 'Em produção', done: 'Concluída', archived: 'Arquivada',
}
export const urgency = { today: 'No dia da pesquisa', 'this-week': 'Na semana da pesquisa', evergreen: 'Sem prazo imediato' }
export const evidenceStatuses = {
  observed: 'Observado', limited: 'Parcial', blocked: 'Bloqueado', unavailable: 'Indisponível',
  'login-required': 'Exige autenticação', 'not-checked': 'Não consultado',
}
export const windows = { '24h': '24 horas', '7d': '7 dias', '30d': '30 dias', live: 'Ao vivo', other: 'Outro período' }

export type Mode = keyof typeof modes
export type Status = keyof typeof statuses
export type Score = { demand: number; momentum: number; fit: number; differentiation: number; feasibility: number }
export type Evidence = {
  id: string; platform: keyof typeof platforms; url: string; window: keyof typeof windows; checkedAt: string
  query: string; status: keyof typeof evidenceStatuses; observed?: string; limitation?: string; capture?: string
}
export type IdeaEntry = {
  key: string; mode: Mode; runId: string; researchedAt: string; status: Status; priority: keyof typeof levels
  score: number
  idea: {
    theme: string; audience: string; videoIdea: string; title: string; hook: string; format: string
    difficulty: keyof typeof levels; urgency: keyof typeof urgency; score: Score; rationale: string; script?: string; thumbnail?: string
  }
  evidence: Evidence[]
  history: { runId: string; researchedAt: string; theme: string; score: number }[]
}
export type Research = {
  id: string; mode: Mode; researchedAt: string; region: string; language: string; scope: string; summary: string
  ideaCount: number; evidence: Evidence[]; scripts: { key: string; title: string }[]
  captures: { name: string; kind: 'official-export' | 'browser-excerpt'; sha256: string }[]
}
export type Workspace = { ideas: IdeaEntry[]; runs: Research[] }
export type ImportResult = {
  id: string; mode: Mode; alreadyImported: boolean; evidenceCount: number; captureCount: number
  ideas: { key: string; theme: string; effect: 'created' | 'updated' | 'duplicate' }[]
}

export function radarDownload(path: string) {
  return api + radarPath + path
}

export async function radarRequest<T>(path = '', options?: RequestInit): Promise<T> {
  const response = await fetch(radarDownload(path), options)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.error ?? `Falha na API local (${response.status}).`)
  }
  return response.json() as Promise<T>
}

export function importResearch(file: File, action: 'preview' | 'apply') {
  return radarRequest<ImportResult>(`/imports/${action}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: file,
  })
}

export function setIdeaStatus(entry: IdeaEntry, status: Status) {
  return radarRequest<{ status: Status }>(`/ideas/${entry.mode}/${entry.key}/status`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ expectedStatus: entry.status, status }),
  })
}
