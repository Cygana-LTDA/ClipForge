import type { BootAsset } from '@clipforge/animation'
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
