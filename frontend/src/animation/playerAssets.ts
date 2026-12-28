import type { BootAsset, ResolvedComposition } from '@clipforge/animation'
import type { AnimationAsset, PlayerAssetsResponse } from './animationApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

/** Answer of POST …/player-assets as the Player's boot. `absolute` turns a path of the API into its full URL. */
export function toBoot(response: PlayerAssetsResponse, absolute: (path: string) => string): Record<string, BootAsset> {
  const assets: Record<string, BootAsset> = {}
  for (const [id, asset] of Object.entries(response.assets)) {
    const boot: BootAsset = { kind: asset.kind, url: absolute(asset.url) }
    // `absolute` only rewrites the /api prefix, so the %06d token of the pattern survives untouched.
    if (asset.frames) boot.frames = { ...asset.frames, urlPattern: absolute(asset.frames.urlPattern) }
    // A Lottie is drawn from its parsed animation: the element refuses to draw from the URL alone.
    if (asset.data != null) boot.data = asset.data
    assets[id] = boot
  }
  return assets
}

/** The props of everything a scene draws: of its template, of its layers, or of both. */
const drawnProps = (scene: ResolvedComposition['scenes'][number]): unknown[] =>
  [...(scene.kind === 'template' ? [scene.props] : []), ...(scene.layers ?? []).map(layer => layer.props)]

/** Ids of the data series some prop of the composition reads. */
export function referencedData(composition: ResolvedComposition | null): Set<string> {
  const ids = new Set<string>()
  const visit = (value: unknown) => {
    if (Array.isArray(value)) value.forEach(visit)
    else if (value && typeof value === 'object') Object.entries(value).forEach(([key, item]) => { if (key === 'dataRef' && typeof item === 'string') ids.add(item); else visit(item) })
  }
  composition?.scenes.forEach(scene => visit(drawnProps(scene)))
  return ids
}

/** Lowercase ids of the project's assets that appear as a string value anywhere in the composition's props. */
export function referencedAssets(composition: ResolvedComposition, list: AnimationAsset[]): string[] {
  const known = new Set(list.map(asset => asset.assetId.toLowerCase()))
  const found = new Set<string>()
  const visit = (value: unknown) => {
    if (typeof value === 'string') { if (known.has(value.toLowerCase())) found.add(value.toLowerCase()) }
    else if (Array.isArray(value)) value.forEach(visit)
    else if (value && typeof value === 'object') Object.values(value).forEach(visit)
  }
  for (const scene of composition.scenes) visit(drawnProps(scene))
  return [...found].sort()
}

/** Whether the composition uses a project asset that did not arrive yet: drawing it now would only fail. */
export function awaitsAssets(composition: ResolvedComposition, list: AnimationAsset[], assets: Record<string, BootAsset>): boolean {
  const arrived = new Set(Object.keys(assets).map(id => id.toLowerCase()))
  return referencedAssets(composition, list).some(id => !arrived.has(id))
}

const decimal = (value: number) => value.toFixed(1).replace('.', ',')

/** One line for the asset picker: name, kind, picture size, duration and file size. */
export function describeAsset(asset: AnimationAsset): string {
  const parts: string[] = [asset.kind]
  const picture = asset.video ?? asset.lottie
  if (picture) parts.push(picture.width + '×' + picture.height)
  const seconds = asset.video ? asset.video.durationSeconds : asset.lottie ? asset.lottie.frames / asset.lottie.frameRate : null
  if (seconds !== null) parts.push(decimal(seconds) + ' s')
  parts.push(asset.bytes >= 1024 * 1024 ? decimal(asset.bytes / (1024 * 1024)) + ' MB' : Math.ceil(asset.bytes / 1024) + ' KB')
  return asset.fileName + ' (' + parts.join(' · ') + ')'
}

export type RefusalReason = { path: string; message: string; hint?: string }

/**
 * Reasons of a refused import (`issues` of `animation.asset_invalid`), each one once. The body is not trusted to be
 * complete. `shown` is the error text already on screen: the API repeats the first reason in it, so a single reason
 * that is there is not listed again.
 */
export function refusalReasons(issues: unknown, shown = ''): RefusalReason[] {
  if (!Array.isArray(issues)) return []
  const seen = new Set<string>()
  const reasons: RefusalReason[] = []
  for (const issue of issues as (Partial<Record<'path' | 'message' | 'hint', unknown>> | null)[]) {
    if (typeof issue?.message !== 'string') continue
    const path = typeof issue.path === 'string' ? issue.path : ''
    const key = path + '\n' + issue.message
    if (seen.has(key)) continue
    seen.add(key)
    reasons.push({ path, message: issue.message, ...(typeof issue.hint === 'string' ? { hint: issue.hint } : {}) })
  }
  return reasons.length === 1 && !reasons[0].hint && shown.includes(reasons[0].message) && shown.includes(reasons[0].path) ? [] : reasons
}
