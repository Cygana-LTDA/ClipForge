
import { lazy, Suspense, useEffect } from 'react'

const RadarStudio = lazy(() => import('./RadarStudio'))

export default function RadarRoute() {
  useEffect(() => { document.title = 'Radar de Conteúdo · ClipForge' }, [])

  return <Suspense fallback={<p role="status">Carregando Radar…</p>}>
    <RadarStudio />
  </Suspense>
}
