import { Component, lazy, Suspense, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { MouseEvent, ReactNode } from 'react'
import App from './App'
import Radar from './radar/RadarRoute'
import Ads from './verticalad/VerticalAdsRoute'
import { navigate, readLocation, resolveRoute, subscribeLocation, workspacePaths } from './shared/navigation'
import type { WorkspaceRoute, WorkspaceSection } from './shared/navigation'
import './shared/ProductionStudio.css'
import './Workspace.css'

const Editing = lazy(() => import('./editing/EditingStudio'))
const Narrative = lazy(() => import('./production/ProductionStudio'))
const Opportunities = lazy(() => import('./opportunities/OpportunityStudio'))
const Planning = lazy(() => import('./planning/VideoPlanningStudio'))
const Motion = lazy(() => import('./motion/MotionStudio'))
const Animation = lazy(() => import('./animation/AnimationStudio'))
const AssetLibrary = lazy(() => import('./library/AssetLibrary'))

const labels: Record<WorkspaceSection, string> = {
  projects: 'Projetos',
  editing: 'Edição',
  library: 'Acervo',
  overview: 'Visão geral',
  radar: 'Radar de Conteúdo',
  narrative: 'Produção narrativa',
  opportunities: 'Oportunidades',
  planning: 'Planejamento',
  ads: 'Anúncios verticais',
  motion: 'Carrossel em vídeo',
  animation: 'Animação',
}

const groups: { label: string; sections: WorkspaceSection[] }[] = [
  { label: 'Biblioteca', sections: ['projects', 'library', 'overview'] },
  { label: 'Produção', sections: ['editing', 'radar', 'narrative', 'opportunities', 'planning', 'ads', 'motion', 'animation'] },
]

type IconName = WorkspaceSection | 'menu' | 'storage'

const iconPaths: Record<IconName, string> = {
  projects: 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z',
  editing: 'M3 5h18v14H3zM3 9h18M7 5v4m10-4v4M6 13h5m-5 3h9',
  library: 'M4 4h4v16H4zM10 4h4v16h-4zM16.5 5l3.5-1 3 15-3.5 1zM4 8h4m2 8h4',
  overview: 'M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v5H3zM14 15h7v5h-7z',
  radar: 'M12 12l8-8M20.7 9A9 9 0 1 1 15 3.5M16.3 9A5 5 0 1 1 15 16',
  narrative: 'M4 5h16v14H4zM4 9h16M8 12h8M8 15h5',
  opportunities: 'M4 19V5m0 14h16M7 14l4-4 3 2 5-6m-3 0h3v3',
  planning: 'M5 5h14a2 2 0 0 1 2 2v12H3V7a2 2 0 0 1 2-2ZM3 10h18M8 3v4m8-4v4M7 14h3m4 0h3',
  ads: 'M8 3h8a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm2 14h4',
  motion: 'm12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5',
  animation: 'M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm3 6v6l5-3-5-3Z',
  menu: 'M4 7h16M4 12h16M4 17h16',
  storage: 'M6 5h12l3 9v5H3v-5l3-9Zm-3 9h18m-14 3h.01m4 0h.01',
}

function WorkspaceIcon({ name }: { name: IconName }) {
  return <svg className="workspace-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={iconPaths[name]} />
  </svg>
}

function Screen({ route, entry }: { route: WorkspaceRoute; entry: string }) {
  switch (route.section) {
    case 'projects':
      return <App view="projects" />
    case 'editing':
      return <Editing projectId={route.detail} />
    case 'overview':
      return <App view="dashboard" />
    case 'library':
      return <AssetLibrary />
    case 'radar':
      return <Radar />
    case 'narrative':
      return <Narrative projectId={route.detail} />
    case 'opportunities':
      return <div className="production-studio"><main className="production-main"><Opportunities key={entry} /></main></div>
    case 'planning':
      return <div className="production-studio"><Planning key={entry} planId={route.detail} /></div>
    case 'ads':
      return <Ads key={route.detail} slug={route.detail} />
    case 'motion':
      return <Motion key={route.detail} projectId={route.detail} />
    case 'animation':
      return <Animation key={route.detail} projectId={route.detail} />
    case 'missing':
      return <main className="workspace-missing">
        <h1>Página não encontrada</h1>
        <p>Use o menu para retomar seu trabalho.</p>
        <a className="workspace-action" href={workspacePaths.projects}>Abrir Projetos</a>
      </main>
  }
}

class ContentBoundary extends Component<{ entry: string; children: ReactNode }, { entry: string; failed: boolean }> {
  state = { entry: this.props.entry, failed: false }

  static getDerivedStateFromProps({ entry }: { entry: string }, state: { entry: string }) {
    return entry !== state.entry ? { entry, failed: false } : null
  }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed ? <main className="workspace-missing">
      <h1>Não foi possível carregar esta página</h1>
      <p role="alert">Tente carregar a página novamente ou escolha outro módulo no menu.</p>
      <button className="workspace-action" type="button" onClick={() => window.location.reload()}>Tentar novamente</button>
    </main> : this.props.children
  }
}

function RouteAnchor({ hash }: { hash: string }) {
  useEffect(() => {
    if (!hash) return
    let id: string
    try { id = decodeURIComponent(hash.slice(1)) }
    catch { return }
    const target = document.getElementById(id)
    target?.scrollIntoView()
    target?.focus({ preventScroll: true })
  }, [hash])

  return null
}

export default function Workspace() {
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const url = new URL(location)
  const route = resolveRoute(url.pathname)
  const [menuPath, setMenuPath] = useState('')
  const menuOpen = menuPath === url.pathname
  const main = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const lastPath = useRef(url.pathname)
  const title = route.section === 'missing' ? 'Página não encontrada' : labels[route.section]

  useEffect(() => { document.title = title + ' · ClipForge' }, [title])
  useEffect(() => {
    if (lastPath.current === url.pathname) return
    lastPath.current = url.pathname
    if (!url.hash) main.current?.focus({ preventScroll: true })
  }, [url.hash, url.pathname])

  function followLink(event: MouseEvent<HTMLDivElement>) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    const target = event.target
    const anchor = target instanceof Element ? target.closest('a[href]') : null
    if (!(anchor instanceof HTMLAnchorElement) || anchor.hasAttribute('download') || (anchor.target && anchor.target !== '_self')) return
    const destination = new URL(anchor.href)
    if (destination.origin !== url.origin || resolveRoute(destination.pathname).section === 'missing') return
    if (destination.hash && destination.pathname === url.pathname && destination.search === url.search) return

    event.preventDefault()
    if (menuOpen && destination.href === url.href) toggle.current?.focus()
    setMenuPath('')
    navigate(destination.href)
  }

  return <div className="workspace-shell" onClick={followLink} onKeyDown={event => {
    if (event.key === 'Escape' && menuOpen) {
      setMenuPath('')
      toggle.current?.focus()
    }
  }}>
    <a className="workspace-skip" href="#conteudo-principal">Ir para o conteúdo</a>
    <header className="workspace-bar">
      <a className="workspace-brand" href={workspacePaths.projects}>
        {/* The same mark as public/favicon.svg. */}
        <svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="11" fill="#38383a" /><rect x="9" y="12" width="30" height="7" rx="2.5" fill="#8d8d92" /><rect x="9" y="22" width="19" height="14" rx="3" fill="#ffb224" /><rect x="31" y="22" width="8" height="14" rx="3" fill="#8d8d92" /></svg>
        ClipForge
      </a>
      <span className="workspace-here" aria-hidden="true">{title}</span>
      <button ref={toggle} type="button" className="workspace-menu" aria-label="Menu do ClipForge"
        aria-controls="workspace-navigation" aria-expanded={menuOpen} onClick={() => setMenuPath(menuOpen ? '' : url.pathname)}>
        <WorkspaceIcon name="menu" />
      </button>
      <nav id="workspace-navigation" aria-label="Navegação principal" className="workspace-nav" data-open={menuOpen}>
        {groups.map(group => <div className="workspace-nav-group" key={group.label}>
          <p>{group.label}</p>
          <ul>{group.sections.map(section => <li key={section}>
            <a href={workspacePaths[section]} aria-current={section === route.section ? 'page' : undefined}>
              <WorkspaceIcon name={section} /> <span>{labels[section]}</span>
            </a>
          </li>)}</ul>
        </div>)}
      </nav>
      <div className="workspace-local"><WorkspaceIcon name="storage" /> Armazenamento local</div>
    </header>
    <div className="workspace-content" id="conteudo-principal" tabIndex={-1} ref={main}>
      <ContentBoundary entry={url.pathname + url.search}>
        <Suspense fallback={<p className="workspace-loading" role="status">Carregando {title}…</p>}>
          <Screen route={route} entry={url.pathname + url.search} />
          <RouteAnchor key={url.pathname + url.search} hash={url.hash} />
        </Suspense>
      </ContentBoundary>
    </div>
  </div>
}
