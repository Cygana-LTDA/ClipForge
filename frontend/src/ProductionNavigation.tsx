import { productionPath } from './productionApi'

type ProductionSection = 'projects' | 'opportunities' | 'planning'

export default function ProductionNavigation({ section }: { section: ProductionSection }) {
  return <header className="production-header">
    <div className="production-header-inner">
      <a className="production-brand" href="/">ClipForge</a>
      <nav aria-label="Navegação principal">
        <a href="/">Cortes verticais</a>
        <a href={productionPath} aria-current={section === 'projects' ? 'page' : undefined}>Produções</a>
        <a href={`${productionPath}/opportunities`} aria-current={section === 'opportunities' ? 'page' : undefined}>Oportunidades</a>
        <a href={`${productionPath}/planning`} aria-current={section === 'planning' ? 'page' : undefined}>Planejamento</a>
      </nav>
    </div>
  </header>
}
