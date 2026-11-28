import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import ProductionStudio from './ProductionStudio.tsx'
import { productionPath } from './productionApi'

const pathname = window.location.pathname
const isProductionStudio = pathname === productionPath || pathname.startsWith(`${productionPath}/`)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {isProductionStudio ? <ProductionStudio /> : <App />}
  </StrictMode>,
)
