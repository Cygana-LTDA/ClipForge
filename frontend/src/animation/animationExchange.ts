import type { ValidationIssue } from '@clipforge/animation'
import { AnimationApiError } from './animationApi'
import type { AnimationProject, AnimationRevision } from './animationApi'

/**
 * Pure logic of the GPT/Claude exchange screen (docs/index.html#animacao-intercambio): the package request, the
 * import preview and its verdict, the apply errors and the brand guide. Kept free of React and `fetch` so each rule
 * is small and testable. Nothing here repairs data: a malformed answer from the local API is reported, never patched.
 */

export const packageLanguages = [{ id: 'pt-BR', label: 'Português (pt-BR)' }, { id: 'en', label: 'English' }] as const
export type PackageLanguage = typeof packageLanguages[number]['id']

/** Same limit as `AnimationExchange.MaxBriefLength` in the API. */
export const maxBriefLength = 20_000
/** Import file limit: the API refuses bodies over 4 MiB (`animation.document_too_large`). */
export const maxImportBytes = 4 * 1024 * 1024

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

// --- Package request (POST …/package) ---

/** Body of `POST /projects/{id}/package`; optional members are omitted when empty (the API rejects unknown ones). */
export type PackageRequest = { language: PackageLanguage; brief?: string; brand?: string; narrationRevisionId?: string; transcriptRevisionId?: string }

export type PackageForm = { language: string; brief: string; brand: string; narrationRevisionId: string; transcriptRevisionId: string }

export function buildPackageRequest(form: PackageForm): { ok: true; request: PackageRequest } | { ok: false; error: string } {
  const language = packageLanguages.find(item => item.id === form.language)
  if (!language) return { ok: false, error: 'Escolha o idioma do pacote: pt-BR ou English.' }
  const brief = form.brief.trim()
  if (brief.length > maxBriefLength) return { ok: false, error: 'O briefing tem até ' + maxBriefLength.toLocaleString('pt-BR') + ' caracteres (agora ' + brief.length.toLocaleString('pt-BR') + ').' }
  const narration = form.narrationRevisionId.trim()
  const transcript = form.transcriptRevisionId.trim()
  if (transcript && !narration) return { ok: false, error: 'A transcrição só existe junto da revisão de narração: preencha as duas ou nenhuma.' }
  for (const [label, value] of [['revisão de narração', narration], ['revisão de transcrição', transcript]] as const) {
    if (value && !uuidPattern.test(value)) return { ok: false, error: 'A ' + label + ' precisa ser um UUID (8-4-4-4-12 caracteres hexadecimais).' }
  }
  const request: PackageRequest = { language: language.id }
  if (brief) request.brief = brief
  if (form.brand.trim()) request.brand = form.brand.trim()
  if (narration) request.narrationRevisionId = narration
  if (transcript) request.transcriptRevisionId = transcript
  return { ok: true, request }
}

/** The narration ids a document declares in `audio.narration`, so the package can be built on the same transcript. */
export function narrationOfDocument(doc: unknown): { narrationRevisionId: string; transcriptRevisionId: string } | null {
  const audio = (doc as { audio?: unknown } | null)?.audio
  const narration = (audio as { narration?: unknown } | undefined)?.narration as { narrationRevisionId?: unknown; transcriptRevisionId?: unknown } | undefined
  if (typeof narration?.narrationRevisionId !== 'string' || typeof narration.transcriptRevisionId !== 'string') return null
  return { narrationRevisionId: narration.narrationRevisionId, transcriptRevisionId: narration.transcriptRevisionId }
}

function slug(text: string) {
  const clean = text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')
  return clean.slice(0, 40) || 'animacao'
}

/** `clipforge-animation-package_<projeto>_rev<N>_<idioma>.json`; `rev0` means a project without revisions yet. */
export function packageFileName(project: Pick<AnimationProject, 'name'>, revision: Pick<AnimationRevision, 'number'> | null, language: string) {
  return 'clipforge-animation-package_' + slug(project.name) + '_rev' + (revision?.number ?? 0) + '_' + language + '.json'
}

// --- Import preview (POST …/imports/preview) ---

export type SceneSummary = { index: number; id: string; name: string; kind: string; startFrame: number; durationFrames: number; template: { id: string; version: number } | null; layers: number | null }

export type ImportSummary = {
  durationFrames: number; durationSeconds: number; fps: number; brand: string; documentVersion: number
  narration: boolean; musicTrackId: string | null; sonify: boolean; scenes: SceneSummary[]
}

export type ImportPreview = {
  valid: boolean; stale: boolean; alreadyApplied: boolean
  importSha256: string | null; documentSha256: string | null; manifestSha256: string
  currentRevisionId: string | null; nextRevisionNumber: number
  issues: ValidationIssue[]; summary: ImportSummary | null
}

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)

function readIssues(value: unknown): ValidationIssue[] {
  if (!Array.isArray(value)) throw new Error('A resposta da API não traz a lista de issues.')
  return value.map(item => {
    if (!isObject(item) || typeof item.code !== 'string' || typeof item.message !== 'string') throw new Error('A resposta da API tem uma issue fora do formato.')
    return {
      severity: item.severity === 'error' ? 'error' : 'warning', code: item.code, path: typeof item.path === 'string' ? item.path : '', message: item.message,
      ...(item.expected != null ? { expected: item.expected } : {}), ...(item.actual != null ? { actual: item.actual } : {}),
      ...(typeof item.hint === 'string' ? { hint: item.hint } : {}),
    } as ValidationIssue
  })
}

function readSummary(value: unknown): ImportSummary | null {
  if (value == null) return null
  if (!isObject(value) || !Array.isArray(value.scenes)) throw new Error('O resumo da composição veio fora do formato.')
  return {
    durationFrames: Number(value.durationFrames), durationSeconds: Number(value.durationSeconds), fps: Number(value.fps), brand: String(value.brand),
    documentVersion: Number(value.documentVersion), narration: value.narration === true, musicTrackId: typeof value.musicTrackId === 'string' ? value.musicTrackId : null,
    sonify: value.sonify === true,
    scenes: value.scenes.map((scene: unknown, position) => {
      const item = isObject(scene) ? scene : {}
      const template = isObject(item.template) ? { id: String(item.template.id), version: Number(item.template.version) } : null
      return {
        index: typeof item.index === 'number' ? item.index : position, id: String(item.id ?? ''), name: String(item.name ?? ''), kind: String(item.kind ?? ''),
        startFrame: Number(item.startFrame), durationFrames: Number(item.durationFrames), template, layers: typeof item.layers === 'number' ? item.layers : null,
      }
    }),
  }
}

/** Reads the 200 body of `imports/preview`; a body that is not the documented shape is an error, not a guess. */
export function parseImportPreview(raw: unknown): ImportPreview {
  if (!isObject(raw)) throw new Error('A resposta da prévia da importação não é um objeto JSON.')
  for (const key of ['valid', 'stale', 'alreadyApplied'] as const) {
    if (typeof raw[key] !== 'boolean') throw new Error('A resposta da prévia não traz "' + key + '".')
  }
  if (typeof raw.manifestSha256 !== 'string' || typeof raw.nextRevisionNumber !== 'number') throw new Error('A resposta da prévia não traz o manifesto e o número da próxima revisão.')
  return {
    valid: raw.valid as boolean, stale: raw.stale as boolean, alreadyApplied: raw.alreadyApplied as boolean,
    importSha256: typeof raw.importSha256 === 'string' ? raw.importSha256 : null, documentSha256: typeof raw.documentSha256 === 'string' ? raw.documentSha256 : null,
    manifestSha256: raw.manifestSha256, currentRevisionId: typeof raw.currentRevisionId === 'string' ? raw.currentRevisionId : null,
    nextRevisionNumber: raw.nextRevisionNumber, issues: readIssues(raw.issues), summary: readSummary(raw.summary),
  }
}

export const staleCodes: Record<string, string> = {
  'import.revision_stale': 'A revisão atual do projeto mudou depois que o pacote foi exportado.',
  'import.manifest_changed': 'O catálogo de templates (manifesto) mudou depois que o pacote foi exportado.',
}

export type PreviewVerdict = {
  kind: 'applied' | 'stale' | 'invalid' | 'ready'
  title: string
  detail: string
  /** Only a valid, non-stale, not-yet-applied import may be applied from the screen. */
  canApply: boolean
}

/**
 * What the preview means for the user. Order matters: an import that was already applied is answered before any
 * validation (the API does the same on apply, because its basis is stale by construction: the import itself moved
 * the pointer), so it is never reported as stale.
 */
export function previewVerdict(preview: ImportPreview): PreviewVerdict {
  if (preview.alreadyApplied) {
    return { kind: 'applied', canApply: false, title: 'Este arquivo já foi aplicado', detail: 'A importação é idempotente pelo SHA-256 do arquivo: aplicar de novo devolveria a mesma revisão, sem criar outra.' }
  }
  if (preview.stale) {
    return { kind: 'stale', canApply: false, title: 'Pacote desatualizado', detail: 'O projeto ou o catálogo mudou depois da exportação, então a API recusaria a importação (409). Exporte um pacote novo e peça o documento de novo a partir dele; nada foi gravado.' }
  }
  if (!preview.valid) {
    const errors = preview.issues.filter(issue => issue.severity === 'error').length
    return { kind: 'invalid', canApply: false, title: 'Importação recusada', detail: errors + (errors === 1 ? ' erro impede' : ' erros impedem') + ' a importação. A API nunca conserta um documento: corrija o arquivo (ou peça ao autor) e escolha-o de novo. Nada foi gravado.' }
  }
  return { kind: 'ready', canApply: true, title: 'Importação válida', detail: 'Vai criar a revisão ' + preview.nextRevisionNumber + ' e marcá-la como atual. As revisões anteriores continuam como estão.' }
}

const seconds = (value: number) => value.toFixed(1).replace('.', ',') + ' s'

/** What applying would change, against the project's current revision (frames are 30 fps: `durationFrames / fps`). */
export function describeChange(preview: ImportPreview, current: Pick<AnimationRevision, 'id' | 'number' | 'sceneCount' | 'durationFrames'> | null): string[] {
  const lines = [current && preview.currentRevisionId === current.id
    ? 'A revisão atual passa de ' + current.number + ' para ' + preview.nextRevisionNumber + ' (a ' + current.number + ' continua no histórico).'
    : 'Cria a revisão ' + preview.nextRevisionNumber + (current ? '' : ' (primeira do projeto)') + ' e a marca como atual.']
  const next = preview.summary
  if (next) {
    lines.push('Cenas: ' + (current ? current.sceneCount + ' → ' : '') + next.scenes.length + '.')
    lines.push('Duração: ' + (current ? seconds(current.durationFrames / next.fps) + ' → ' : '') + seconds(next.durationSeconds) + ' (' + next.durationFrames + ' quadros a ' + next.fps + ' fps).')
  }
  return lines
}

/** Short pt-BR reading of each stale cause present in `issues`, then any other error code of the same answer. */
export function staleReasons(issues: ValidationIssue[]): string[] {
  return issues.filter(issue => issue.code in staleCodes).map(issue => staleCodes[issue.code])
}

// --- Apply (POST …/imports/apply) ---

export type ApplyResult = { revisionId: string; revisionNumber: number; created: boolean; replayed: boolean; summary: ImportSummary | null }

export function parseApplyResult(raw: unknown): ApplyResult {
  const body = isObject(raw) ? raw : null
  const revision = body && isObject(body.revision) ? body.revision : null
  if (!body || !revision || typeof revision.id !== 'string' || typeof revision.number !== 'number') throw new Error('A resposta da aplicação não traz a revisão criada.')
  return { revisionId: revision.id, revisionNumber: revision.number, created: body.created === true, replayed: body.replayed === true, summary: readSummary(body.summary) }
}

export function applyResultMessage(result: ApplyResult): string {
  return result.replayed
    ? 'Este arquivo já tinha sido aplicado: a revisão ' + result.revisionNumber + ' é a mesma de antes, nada foi duplicado.'
    : 'Revisão ' + result.revisionNumber + ' criada e marcada como atual.'
}

export type ExchangeError = { title: string; message: string; issues: ValidationIssue[]; tone: 'stale' | 'invalid' | 'other' }

/** 409 and 422 of the exchange routes in pt-BR, with every issue the body carries; any other failure is shown as the API says it. */
export function describeExchangeError(error: unknown, action: 'preview' | 'apply' | 'export'): ExchangeError {
  if (error instanceof AnimationApiError) {
    const issues = (error.issues ?? []) as ValidationIssue[]
    if (error.status === 409 && error.code === 'animation.import_stale') {
      return {
        tone: 'stale', issues, title: 'Pacote desatualizado (409)',
        message: 'O projeto ou o catálogo mudou depois da exportação do pacote; nada foi gravado. Exporte um pacote novo e refaça o documento a partir dele.',
      }
    }
    if (error.status === 409) {
      return { tone: 'stale', issues, title: 'Conflito (409)', message: error.message + ' Recarregue o projeto e tente de novo.' }
    }
    if (error.status === 422 && error.code === 'animation.import_invalid') {
      return { tone: 'invalid', issues, title: 'Importação recusada (422)', message: 'O arquivo não passou na validação e nada foi gravado. Corrija cada item abaixo no arquivo e escolha-o de novo.' }
    }
    if (error.status === 422 && error.code.startsWith('animation.package_')) {
      return { tone: 'invalid', issues, title: 'O pacote não pôde ser montado (422)', message: error.message }
    }
    if (error.status === 413) {
      return { tone: 'other', issues, title: 'Arquivo grande demais', message: 'A API aceita corpos de até 4 MiB (o documento tem até 2 MiB).' }
    }
    return { tone: 'other', issues, title: action === 'export' ? 'Falha ao exportar o pacote' : 'Falha na API local', message: error.code + ': ' + error.message + (error.hint ? ' — ' + error.hint : '') }
  }
  return { tone: 'other', issues: [], title: 'Falha', message: error instanceof Error ? error.message : String(error) }
}

// --- Brand guide (GET /brands/{brand}/guide, clipforge.animation-brand-guide v1) ---

export type BrandGuide = {
  brand: string; name: string; summary: string
  tone: string[]; do: string[]; dont: string[]; pacing: string[]
  colors: { token: string; value: string; use: string }[]
  fonts: { token: string; family: string; weight: { min: number; max: number }; use: string }[]
  motion: { token: string; value: unknown; use: string }[]
  templates: { id: string; versions: number[]; name: string; use: string }[]
  sources: string[]
}

const texts = (value: unknown, label: string): string[] => {
  if (!Array.isArray(value) || value.some(item => typeof item !== 'string')) throw new Error('O guia da marca veio sem a lista "' + label + '".')
  return value as string[]
}

function records(value: unknown, label: string): Record<string, unknown>[] {
  if (!Array.isArray(value) || value.some(item => !isObject(item))) throw new Error('O guia da marca veio sem a lista "' + label + '".')
  return value as Record<string, unknown>[]
}

export function parseBrandGuide(raw: unknown): BrandGuide {
  if (!isObject(raw) || typeof raw.brand !== 'string' || typeof raw.name !== 'string' || typeof raw.summary !== 'string') throw new Error('A resposta não é um guia de marca (clipforge.animation-brand-guide).')
  return {
    brand: raw.brand, name: raw.name, summary: raw.summary,
    tone: texts(raw.tone, 'tone'), do: texts(raw.do, 'do'), dont: texts(raw.dont, 'dont'), pacing: texts(raw.pacing, 'pacing'), sources: texts(raw.sources, 'sources'),
    colors: records(raw.colors, 'colors').map(item => ({ token: String(item.token), value: String(item.value), use: String(item.use) })),
    fonts: records(raw.fonts, 'fonts').map(item => {
      const weight = isObject(item.weight) ? item.weight : {}
      return { token: String(item.token), family: String(item.family), weight: { min: Number(weight.min), max: Number(weight.max) }, use: String(item.use) }
    }),
    motion: records(raw.motion, 'motion').map(item => ({ token: String(item.token), value: item.value, use: String(item.use) })),
    templates: records(raw.templates, 'templates').map(item => ({
      id: String(item.id), versions: Array.isArray(item.versions) ? item.versions.map(Number) : [], name: String(item.name), use: String(item.use),
    })),
  }
}

/** Only a plain `#rgb`/`#rrggbb`/`#rrggbbaa` value becomes a color swatch; anything else is shown as text only. */
export const isHexColor = (value: string) => /^#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(value)

/** Motion tokens as the guide gives them: a number of frames, a cubic-bezier array or a spring object. */
export function motionValueLabel(token: string, value: unknown): string {
  if (typeof value === 'number') return token === 'enterFrames' ? value + ' quadros' : String(value)
  if (Array.isArray(value)) return 'cubic-bezier(' + value.join(', ') + ')'
  if (isObject(value)) return Object.entries(value).map(([key, item]) => key + ' ' + String(item)).join(' · ')
  return String(value)
}
