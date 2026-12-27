import { mediaPost, mediaRequest, productionMediaApi } from '../../shared/productionMediaApi'
import { productionMediaPath } from '../base/productionApi'

export type AssetKind = 'image' | 'video'
/** New assets are always 'local'; the other two are read from assets saved before those searches were removed. */
export type AssetProvider = 'local' | 'pexels' | 'pixabay'
export type AssetOrientation = 'landscape' | 'portrait' | 'square'
export type AssetReviewFlag = 'brand' | 'identifiable_person' | 'sensitive'
export type SceneSelection = { id: string; assetId: string | null; selectedAt: string; reason: string | null }

export type AssetScene = {
  id: string; sectionId: string; sectionTitle: string; text: string; keywords: string[]; selection: SceneSelection | null;
}

type AssetProvenance = {
  id: string; kind: AssetKind; title: string; creator: string; sourceUrl: string | null; license: string; licenseUrl: string | null;
  width: number; height: number; durationSeconds: number | null; orientation: AssetOrientation;
}

export type LocalVisualAsset = AssetProvenance & {
  provider: AssetProvider; accessedAt: string; sha256: string; authorization: string; restrictions: string | null;
  reviewFlags: AssetReviewFlag[]; createdAt: string;
}

export type VisualAssetsState = {
  productionProjectId: string; scriptRevisionId: string | null; scenes: AssetScene[]; library: LocalVisualAsset[]; blockers: string[];
  capabilities: { canCurate: boolean; canImport: boolean };
  audit: { action: string; assetId: string | null; selectionId: string | null; requestId: string }[];
}

export type AssetCreditEntry = Pick<LocalVisualAsset,
  'title' | 'provider' | 'creator' | 'sourceUrl' | 'license' | 'licenseUrl' | 'accessedAt' | 'sha256' | 'authorization' | 'restrictions' | 'reviewFlags'
> & { assetId: string; sceneIds: string[] }
export type VisualAssetCredits = { productionProjectId: string; scriptRevisionId: string | null; credits: AssetCreditEntry[] }

type Authorization = { authorization: string; authorized: true; restrictions?: string; reviewFlags: AssetReviewFlag[] }
export type AssetLocalImport = Authorization & { title: string; creator: string; sourceUrl?: string; license: string; licenseUrl?: string; accessedAt: string }
export type AssetSelection = { sceneId: string; expectedScriptRevisionId: string; expectedSelectionId: string | null; assetId: string | null; confirmed: true; reason?: string }

function route(projectId: string) { return productionMediaPath(projectId, 'assets') }

export function visualAssetContent(projectId: string, assetId: string) {
  return `${productionMediaApi}${route(projectId)}/${encodeURIComponent(assetId)}/content`
}

export function readVisualAssets(projectId: string, signal?: AbortSignal) {
  return mediaRequest<VisualAssetsState>(route(projectId), { signal })
}

export async function readVisualCredits(projectId: string, signal?: AbortSignal) {
  return mediaRequest<VisualAssetCredits>(`${route(projectId)}/credits`, { signal })
}

export async function importVisualFile(projectId: string, file: File, metadata: AssetLocalImport, key: string, signal?: AbortSignal) {
  const input = new FormData()
  input.set('file', file)
  input.set('metadata', JSON.stringify({ ...metadata, actor: { requestId: key } }))
  const { asset } = await mediaRequest<{ asset: LocalVisualAsset }>(`${route(projectId)}/imports/local`, {
    method: 'POST', body: input, headers: { 'Idempotency-Key': key }, signal,
  }, 310_000)
  return verifyLibrary(projectId, asset.id, key)
}

async function verifyLibrary(projectId: string, assetId: string, key: string) {
  const current = await readVisualAssets(projectId).catch((error: unknown) => {
    throw new Error('A API recebeu o material e a consulta de confirmação falhou.', { cause: error })
  })
  if (!current.library.some(asset => asset.id === assetId) || !current.audit.some(event => event.assetId === assetId && event.requestId === key)) {
    throw new Error('A biblioteca ainda não confirmou o recebimento do material.')
  }
  return current
}

export async function chooseVisualAsset(projectId: string, input: AssetSelection, key: string) {
  const { sceneId, ...request } = input
  const { selection } = await mediaPost<{ selection: SceneSelection }>(`${route(projectId)}/scenes/${encodeURIComponent(sceneId)}/selection`, { ...request, actor: { requestId: key } }, key)
  const current = await readVisualAssets(projectId).catch((error: unknown) => {
    throw new Error('A API recebeu a ação e a consulta de confirmação falhou.', { cause: error })
  })
  if (!current.audit.some(event => event.selectionId === selection.id && event.requestId === key)) {
    throw new Error('O histórico ainda não confirmou a decisão sobre a cena.')
  }
  return current
}
