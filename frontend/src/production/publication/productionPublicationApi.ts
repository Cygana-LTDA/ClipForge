import type { SourceOrigin } from '../../shared/SourceTitle'
import { mediaPost, mediaRequest, productionMediaApi } from '../../shared/productionMediaApi'

export type ThumbnailProposal = { paragraphId: string; overlay: string | null; direction: string }
export type PublicationChapter = { paragraphId: string; title: string }
export type PublicationDocument = {
  language: 'en' | 'pt-BR'; titles: string[]; descriptions: string[]; keywords: string[]; thumbnails: ThumbnailProposal[];
  selectedTitle: number; selectedDescription: number; selectedThumbnail: number; disclosure?: string | null;
  chapters?: PublicationChapter[];
}
export type EditorialChecklist = { copyright: boolean; factuality: boolean; thumbnail: boolean; metadata: boolean }
type EditorialReview = {
  outputId: string | null; decision: 'approved' | 'rejected'; checklist: EditorialChecklist; reason: string | null; reviewedAt: string;
}
type PublicationRevisionSummary = {
  id: string; scriptRevisionId: string; number: number; documentSha256: string; createdAt: string; review: EditorialReview | null;
}
type PublicationRevision = PublicationRevisionSummary & { document: PublicationDocument }
type PublicationOutput = { id: string; timelineRevisionId: string; scriptRevisionId: string; videoSha256: string }
type PublicationPackage = {
  id: string; revisionId: string; outputId: string; timelineRevisionId: string; archiveSha256: string; archiveLength: number; createdAt: string;
}
export type PublicationState = {
  productionProjectId: string; scriptRevisionId: string | null; currentRevision: PublicationRevision | null;
  currentApprovedOutput: PublicationOutput | null; revisions: PublicationRevisionSummary[]; packages: PublicationPackage[];
  audit: { action: string; revisionId: string; packageId: string | null; requestId: string }[];
  blockers: string[]; warnings: string[]; chapters: (PublicationChapter & { startFrame: number; timestamp: string })[]; capabilities: { canPrepareMetadata: boolean; canReview: boolean; canApprove: boolean; canExport: boolean };
}
type SourceCredit = { id: string; title: string; author: string | null; url?: string | null; accessedAt: string; note?: string | null; origin?: SourceOrigin | null }
type VisualCredit = {
  assetId: string; selectionId: string; paragraphId: string; title: string; creator: string; provider: string;
  sourceUrl: string | null; license: string; authorization: string; restrictions: string | null; reviewFlags: string[];
}
/** A paragraph of the approved script, in script order: the places where a chapter can start. */
export type ScriptPlace = { paragraphId: string; sectionTitle: string; excerpt: string }
export type PublicationProposals = { scriptRevisionId: string; researchRevisionId: string; document: PublicationDocument; sources: SourceCredit[]; credits: VisualCredit[]; paragraphs: ScriptPlace[] }
export type PublicationProvenance = {
  outputId: string; research: { sources: SourceCredit[] }; credits: VisualCredit[];
  music: { assetId: string; title: string; creator: string; license: string; authorization: string } | null;
}
type SaveRevision = { expectedRevisionId: string | null; expectedScriptRevisionId: string; document: PublicationDocument }
type ReviewRevision = {
  revisionId: string; expectedOutputId: string | null; decision: 'approved' | 'rejected'; confirmed: boolean; checklist: EditorialChecklist; reason?: string;
}
type ExportRevision = { expectedRevisionId: string; expectedOutputId: string }
export type PublicationIntent = { action: 'save'; body: SaveRevision }
  | { action: 'review'; body: ReviewRevision } | { action: 'export'; body: ExportRevision }
export type PublicationOperation = { key: string; intent: PublicationIntent }

function path(id: string) { return `/production-projects/${encodeURIComponent(id)}/publication` }
function url(id: string, suffix: string) { return `${productionMediaApi}${path(id)}${suffix}` }

export function getPublication(id: string, signal?: AbortSignal) { return mediaRequest<PublicationState>(path(id), { signal }) }
export function getPublicationProposals(id: string, signal?: AbortSignal) {
  return mediaRequest<PublicationProposals>(`${path(id)}/proposals`, { signal })
}
export function getApprovedProvenance(id: string, outputId: string, signal?: AbortSignal) {
  return mediaRequest<PublicationProvenance>(`${path(id)}/outputs/${encodeURIComponent(outputId)}/provenance`, { signal })
}
export function thumbnailUrl(id: string, revisionId: string, outputId: string) {
  return url(id, `/revisions/${encodeURIComponent(revisionId)}/thumbnail/${encodeURIComponent(outputId)}.png`)
}
export function packageUrl(id: string, packageId: string, download = false) {
  return url(id, `/packages/${encodeURIComponent(packageId)}${download ? '/download' : ''}`)
}

export async function writePublication(id: string, { key, intent }: PublicationOperation): Promise<PublicationState> {
  const actor = { requestId: key }
  let revisionId: string
  let packageId: string | undefined
  let action: string
  if (intent.action === 'save') {
    const receipt = await mediaPost<{ revision: PublicationRevision }>(`${path(id)}/revisions`, { ...intent.body, actor }, key)
    revisionId = receipt.revision.id
    action = 'create_publication_revision'
  } else if (intent.action === 'review') {
    const { revisionId: expected, ...review } = intent.body
    const receipt = await mediaPost<{ revision: PublicationRevision }>(`${path(id)}/revisions/${encodeURIComponent(expected)}/review`, { ...review, actor }, key)
    revisionId = receipt.revision.id
    action = review.decision === 'approved' ? 'approve_publication_revision' : 'reject_publication_revision'
  } else {
    const receipt = await mediaPost<{ package: PublicationPackage }>(`${path(id)}/packages`, { ...intent.body, actor }, key, undefined, 300_000)
    revisionId = receipt.package.revisionId
    packageId = receipt.package.id
    action = 'export_publication_package'
  }
  const state = await getPublication(id).catch((error: unknown) => {
    throw new Error('A API recebeu o comando, mas falta consultar a confirmação.', { cause: error })
  })
  const confirmed = state.audit.some(event => event.action === action && event.requestId === key && event.revisionId === revisionId
    && (packageId === undefined || event.packageId === packageId))
  if (!confirmed) throw new Error('O histórico ainda precisa confirmar esta operação.')
  return state
}
