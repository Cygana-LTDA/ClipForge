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
  motion: '/motion',
  animation: '/animation',
} as const

export type WorkspaceSection = keyof typeof workspacePaths
/** `ad`: the folder of a vertical ad, which opens in Edição. */
export type WorkspaceRoute = { section: WorkspaceSection | 'missing'; detail?: string; ad?: string }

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

  // The vertical ads had a screen of their own until 29/12/2026, and its links lead to where they are now.
  if (path === '/vertical-ads') return { section: 'editing' }
  const ad = /^\/(?:editing\/ads|vertical-ads)\/([^/]+)$/.exec(path)
  if (ad) {
    try { return { section: 'editing', ad: decodeURIComponent(ad[1]) } }
    catch { return { section: 'missing' } }
  }
  return { section: 'missing' }
}

const navigationEvent = 'clipforge:navigation'

/** The address of what is on the screen. Empty until somebody follows it. */
let shown = ''
const remember = () => { shown = window.location.href }
/**
 * «Voltar» of the browser has already changed the address when it says so. While somebody would lose work with it, the address comes back until
 * the answer, and the page never sees it go.
 */
function travel(event: Event) {
  if (!keeper || keeper.keeps(new URL(window.location.href))) { remember(); return }
  event.stopImmediatePropagation()
  window.history.pushState(null, '', shown)
  keeper.ask(() => window.history.back(), false)
}

export function subscribeLocation(onChange: () => void) {
  if (!shown) {
    remember()
    // Before everybody who follows the address: the window calls its listeners in the order they came.
    window.addEventListener('popstate', travel)
    window.addEventListener(navigationEvent, remember)
  }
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

/** Whether an address leads to `path` or to the page on the screen, which old links open with another path. In «Voltar» the window already says the next one. */
export const staysOnPage = (to: URL, path: string) =>
  [path, new URL(shown || window.location.href).pathname].some(known => known.toLowerCase() === to.pathname.toLowerCase())

export function navigate(to: string, from?: string) {
  if (from && window.location.href !== from) return
  const next = new URL(to, window.location.href)
  if (next.href === window.location.href) return
  beforeLeaving(() => {
    window.history.pushState(null, '', next)
    window.dispatchEvent(new Event(navigationEvent))
    window.scrollTo(0, 0)
  }, { to: next })
}

export function replaceLocation(to: string | URL) {
  window.history.replaceState(null, '', to)
  window.dispatchEvent(new Event(navigationEvent))
}

export function projectPath(id: string) {
  return workspacePaths.editing + '/' + encodeURIComponent(id)
}

/** Where an ad is in Edição. `?aba=` says which tool is open. */
export const adPath = (slug: string) => `${workspacePaths.editing}/ads/${encodeURIComponent(slug)}`
export const adsAnchor = 'anuncios'
/** The place, today, of an address of the old screen of the vertical ads, or nothing for any other address. */
export function movedAd(location: string) {
  const url = new URL(location)
  if (!/^\/vertical-ads(\/|$)/.test(url.pathname)) return
  const { ad } = resolveRoute(url.pathname)
  return ad ? adPath(ad) + url.search : `${workspacePaths.editing}#${adsAnchor}`
}

/** Whoever has work on the screen that nothing saved yet, while it does. */
export type Keeper = {
  /** Whether the work is still on the screen at this address. */
  keeps: (to: URL) => boolean
  /**
   * Asks the person, and calls `go` once there is nothing to lose. `overtaken`: another version was saved somewhere else, so this work can no
   * longer be saved over it.
   */
  ask: (go: () => void, overtaken: boolean) => void
}
let keeper: Keeper | null = null

/** Runs what takes the work off the screen, after asking when there is some. `to`: the address that it leads to, when it is only that. */
export function beforeLeaving(go: () => void, { to, overtaken = false }: { to?: URL; overtaken?: boolean } = {}) {
  if (!keeper || (to && keeper.keeps(to))) go()
  else keeper.ask(go, overtaken)
}
export const workWaits = () => keeper !== null

/** Keeps the work until the answer is called: a link and a button of the app ask in the page, and closing the tab asks with the window of the browser. */
export function keepWork(next: Keeper) {
  const mine: Keeper = { keeps: next.keeps, ask: (go, overtaken) => next.ask(() => { release(); go() }, overtaken) }
  // A download by a link looks like leaving to the browser, and the page stays.
  let download = -Infinity
  const click = (event: Event) => { if ((event.target as Element).closest?.('a[download]')) download = performance.now() }
  const unload = (event: Event) => { if (performance.now() - download > 1000) event.preventDefault() }
  function release() {
    if (keeper === mine) keeper = null
    window.removeEventListener('click', click, true)
    window.removeEventListener('beforeunload', unload)
  }
  keeper = mine
  window.addEventListener('click', click, true)
  window.addEventListener('beforeunload', unload)
  return release
}
