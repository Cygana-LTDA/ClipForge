import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import OpportunityStudio from './OpportunityStudio.tsx'
import ProductionNavigation from './ProductionNavigation.tsx'
import ProductionStudio from './ProductionStudio.tsx'
import VerticalAdsRoute from './VerticalAdsRoute.tsx'
import MotionStudio, { motionPath } from './motion/MotionStudio'
import VideoPlanningStudio from './VideoPlanningStudio.tsx'
import { productionPath } from './productionApi'
import { verticalAdsPath } from './verticalAdsApi'

function currentScreen() {
  const pathname = window.location.pathname.replace(/\/$/, '')
  if (pathname === motionPath) return <MotionStudio />
  const motionProject = /^\/motion\/([a-f0-9-]{36})$/i.exec(pathname)
  if (motionProject) return <MotionStudio projectId={motionProject[1]} />
  const planning = /^\/production\/planning(?:\/([^/]+))?$/.exec(pathname)

  if (planning) return <div className="production-studio">
    <ProductionNavigation section="planning" />
    <VideoPlanningStudio planId={planning[1]} />
  </div>

  const opportunitiesPath = `${productionPath}/opportunities`
  if (pathname === opportunitiesPath || pathname.startsWith(`${opportunitiesPath}/`)) return <div className="production-studio">
    <ProductionNavigation section="opportunities" />
    <main className="production-main"><OpportunityStudio /></main>
  </div>

  const verticalAd = new RegExp(`^${verticalAdsPath}(?:/([^/]+))?$`).exec(pathname)
  if (verticalAd) {
    let slug: string | undefined
    try { slug = verticalAd[1] ? decodeURIComponent(verticalAd[1]) : undefined }
    catch { slug = undefined }
    return <VerticalAdsRoute slug={slug} />
  }

  if (pathname === productionPath || pathname.startsWith(`${productionPath}/`)) return <ProductionStudio />
  return <App />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {currentScreen()}
  </StrictMode>,
)
