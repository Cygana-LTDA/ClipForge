import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import OpportunityStudio from './OpportunityStudio.tsx'
import ProductionNavigation from './ProductionNavigation.tsx'
import ProductionStudio from './ProductionStudio.tsx'
import VideoPlanningStudio from './VideoPlanningStudio.tsx'
import { productionPath } from './productionApi'

function currentScreen() {
  const pathname = window.location.pathname.replace(/\/$/, '')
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

  if (pathname === productionPath || pathname.startsWith(`${productionPath}/`)) return <ProductionStudio />
  return <App />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {currentScreen()}
  </StrictMode>,
)
