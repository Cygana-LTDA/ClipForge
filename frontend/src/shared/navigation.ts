const idPattern = '[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}'

export const workspacePaths = {
  projects: '/',
  editing: '/editing',
  library: '/library',
  overview: '/overview',
  radar: '/radar',
  narrative: '/production',
  opportunities: '/production/opportunities',
  planning: '/production/planning',
  ads: '/vertical-ads',
  motion: '/motion',
  animation: '/animation',
} as const

export type WorkspaceSection = keyof typeof workspacePaths
export type WorkspaceRoute = { section: WorkspaceSection | 'missing'; detail?: string }

const detailRoutes = (['editing', 'narrative', 'opportunities', 'planning', 'motion', 'animation'] as const)
  .map(section => ({
    section,
    pattern: new RegExp('^' + workspacePaths[section] + '/(' + idPattern + ')$', 'i'),
  }))

export function resolveRoute(pathname: string): WorkspaceRoute {
  const path = pathname.replace(/\/+$/, '') || '/'
  if (path === '/projects') return { section: 'projects' }
  // Deep links created when editing lived under Projetos stay usable.
  const legacyProject = new RegExp('^/projects/(' + idPattern + ')$', 'i').exec(path)
  if (legacyProject) return { section: 'editing', detail: legacyProject[1].toLowerCase() }

  const section = (Object.keys(workspacePaths) as WorkspaceSection[]).find(key => workspacePaths[key] === path)
  if (section) return { section }

  for (const entry of detailRoutes) {
    const match = entry.pattern.exec(path)
    if (match) return { section: entry.section, detail: match[1].toLowerCase() }
  }

  const ad = /^\/vertical-ads\/([^/]+)$/.exec(path)
  if (ad) {
    try { return { section: 'ads', detail: decodeURIComponent(ad[1]) } }
    catch { return { section: 'missing' } }
  }
  return { section: 'missing' }
}

const navigationEvent = 'clipforge:navigation'

export function subscribeLocation(onChange: () => void) {
  window.addEventListener('popstate', onChange)
  window.addEventListener('hashchange', onChange)
  window.addEventListener(navigationEvent, onChange)
  return () => {
    window.removeEventListener('popstate', onChange)
    window.removeEventListener('hashchange', onChange)
    window.removeEventListener(navigationEvent, onChange)
  }
}

export function readLocation() {
  return window.location.href
}

export function navigate(to: string, from?: string) {
  if (from && window.location.href !== from) return
  const next = new URL(to, window.location.href)
  if (next.href === window.location.href) return
  window.history.pushState(null, '', next)
  window.dispatchEvent(new Event(navigationEvent))
  window.scrollTo(0, 0)
}

export function replaceLocation(to: string | URL) {
  window.history.replaceState(null, '', to)
  window.dispatchEvent(new Event(navigationEvent))
}

export function projectPath(id: string) {
  return workspacePaths.editing + '/' + encodeURIComponent(id)
}
