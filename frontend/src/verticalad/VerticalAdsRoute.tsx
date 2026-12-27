import { Suspense, lazy, useEffect } from 'react'

// The vertical ads area is loaded on demand so it does not grow the bundle of the other screens.
const VerticalAdsStudio = lazy(() => import('./VerticalAdsStudio.tsx'))

export default function VerticalAdsRoute({ slug }: { slug?: string }) {
  // Set before the lazy chunk loads so the tab never shows index.html's placeholder title; the studio refines it later.
  useEffect(() => { document.title = 'Anúncios verticais · ClipForge' }, [slug])
  const fallback = <div className="production-studio"><main className="production-main">
    <p className="production-feedback" role="status">Carregando anúncios verticais…</p>
  </main></div>
  return <Suspense fallback={fallback}>
    <VerticalAdsStudio slug={slug} />
  </Suspense>
}
