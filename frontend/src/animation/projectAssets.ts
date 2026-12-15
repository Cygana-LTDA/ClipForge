import { useCallback, useEffect, useMemo, useState } from 'react'
import type { BootAsset, ResolvedComposition } from '@clipforge/animation'
import { animationApi, apiUrl, errorText, isAbort } from './animationApi'
import type { AnimationAsset, PlayerAssetsResponse } from './animationApi'

/**
 * The project's asset store (F5) as the Studio sees it: the list (null while loading), a visible error and the
 * import, which refreshes the list. The local validator gets the same `{ assetId, kind }` the API puts in its context.
 */
export function useProjectAssets(projectId: string) {
  const [list, setList] = useState<AnimationAsset[] | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    animationApi.assets(projectId, controller.signal).then(
      assets => { setList(assets); setError('') },
      err => { if (!isAbort(err)) setError(errorText(err)) })
    return () => controller.abort()
  }, [projectId, attempt])

  const importFile = useCallback(async (file: File, onProgress: (fraction: number) => void, signal: AbortSignal) => {
    const { asset } = await animationApi.importAsset(projectId, file, onProgress, signal)
    // Same bytes return the existing asset: merge by id instead of appending.
    setList(current => [...(current ?? []).filter(item => item.assetId !== asset.assetId), asset])
    return asset
  }, [projectId])

  return { list, error, importFile, retry: () => setAttempt(n => n + 1) }
}

/** Lowercase ids of the project's assets that appear as a string value anywhere in the composition's props. */
function referencedAssets(composition: ResolvedComposition, list: AnimationAsset[]): string[] {
  const known = new Set(list.map(asset => asset.assetId.toLowerCase()))
  const found = new Set<string>()
  const visit = (value: unknown) => {
    if (typeof value === 'string') { if (known.has(value.toLowerCase())) found.add(value.toLowerCase()) }
    else if (Array.isArray(value)) value.forEach(visit)
    else if (value && typeof value === 'object') Object.values(value).forEach(visit)
  }
  for (const scene of composition.scenes) visit(scene.kind === 'template' ? scene.props : scene.layers.map(layer => layer.props))
  return [...found].sort()
}

function toBoot(response: PlayerAssetsResponse): Record<string, BootAsset> {
  const assets: Record<string, BootAsset> = {}
  for (const [id, asset] of Object.entries(response.assets)) {
    assets[id] = asset.frames
      // apiUrl only rewrites the /api prefix, so the %06d token of the pattern survives untouched.
      ? { kind: asset.kind, url: apiUrl(asset.url), frames: { ...asset.frames, urlPattern: apiUrl(asset.frames.urlPattern) } }
      : { kind: asset.kind, url: apiUrl(asset.url) }
  }
  return assets
}

const DEBOUNCE_MS = 400

/**
 * The Player's boot assets for the document `text` (whose valid composition is `composition`): only requested when
 * the composition uses a project asset, debounced, and aborted when the text changes or the Studio unmounts. The
 * API validates the text with the project's context and extracts the video frames the composition shows, with the
 * renderer's rule, so the Player and the render show the same images. While a new request runs, the last assets
 * stay (a video keeps its frames instead of blinking); `loading` and `error` are for the visible status.
 */
export function usePlayerAssets(projectId: string, text: string, composition: ResolvedComposition | null, list: AnimationAsset[] | null) {
  const referenced = useMemo(() => (composition && list ? referencedAssets(composition, list) : []), [composition, list])
  const key = referenced.length > 0 ? text : ''
  const [state, setState] = useState<{ assets: Record<string, BootAsset>; loading: boolean; error: string }>({ assets: {}, loading: false, error: '' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setState(current => ({ ...current, loading: true, error: '' }))
      animationApi.playerAssets(projectId, key, controller.signal).then(
        response => setState({ assets: toBoot(response), loading: false, error: '' }),
        err => { if (!isAbort(err)) setState(current => ({ ...current, loading: false, error: errorText(err) })) })
    }, DEBOUNCE_MS)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [projectId, key, attempt])

  return {
    assets: key ? state.assets : EMPTY,
    loading: !!key && state.loading,
    error: key ? state.error : '',
    retry: () => setAttempt(n => n + 1),
  }
}

const EMPTY: Record<string, BootAsset> = {}
