/**
 * A vertical ad in Edição, with a server and a video of make-believe (tests/adDesk.test.ts). The video obeys as a real one: it plays at the speed of
 * `window.speed` and says every change by its events, and it goes to 0 with another address. `?ad=broken`: a plan that does not open. `?sheet`: the ads
 * have a sheet of frames. `?closed`: the video only opens with `window.openVideo()`. `?list`: the list of the ads in the place of one.
 * `window.lost`: the next request gets no answer. `window.held`: what is asked waits for `window.release()`. `window.refused`: the code of the refusal.
 * `window.goTo`: another ad, as the choice at the top of the screen does. `window.made`: when the files of the ad were written.
 */
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import AdDesk from '../../src/editing/ad/AdDesk'
import AdList from '../../src/editing/ad/AdList'
import { useAds } from '../../src/editing/ad/useAds'
import EditingShell from '../../src/editing/EditingShell'
import '../../src/index.css'
import '../../src/App.css'
import '../../src/Workspace.css'
import '../../src/editing/EditingStudio.css'

const query = new URLSearchParams(location.search)
type Asked = { url: string; key: string | null; body: unknown }
declare global { interface Window { ready?: boolean; asked: Asked[]; lost: boolean; held: boolean; refused: string; speed: number; played: number[]; made: string
  release: () => void; openVideo: () => void; goTo: (place: string) => void; lists: number } }
Object.assign(window, { asked: [], lost: false, held: false, refused: '', speed: 20, played: [], made: 'Tue, 29 Dec 2026 10:00:00 GMT', lists: 0, release: () => {}, openVideo: () => {} })

const clocks = new WeakMap<HTMLMediaElement, { at: number; since: number; playing: boolean }>()
const of = (video: HTMLMediaElement) => { if (!clocks.has(video)) clocks.set(video, { at: 0, since: 0, playing: false }); return clocks.get(video)! }
const isOpen = (video: HTMLMediaElement) => video.dataset.opened === video.src
const now = (video: HTMLMediaElement) => { const clock = of(video); return !isOpen(video) ? 0 : clock.playing ? Math.min(7, clock.at + (performance.now() - clock.since) / 1000 * window.speed) : clock.at }
const say = (video: HTMLMediaElement, name: string) => video.dispatchEvent(new Event(name))
Object.defineProperties(HTMLMediaElement.prototype, {
  currentTime: { get() { return now(this) }, set(at: number) { if (isOpen(this)) Object.assign(of(this), { at, since: performance.now() }); say(this, 'seeked') } },
  duration: { get: () => 7 }, readyState: { get() { return isOpen(this) ? 4 : 0 } }, paused: { get() { return !of(this).playing } },
  play: { value(this: HTMLMediaElement) { const clock = of(this); window.played.push(clock.at); if (!clock.playing) { Object.assign(clock, { playing: true, since: performance.now() }); say(this, 'play') } return Promise.resolve() } },
  pause: { value(this: HTMLMediaElement) { const clock = of(this); if (clock.playing) { Object.assign(clock, { at: now(this), playing: false }); say(this, 'pause') } } },
})
// The address of the video leads nowhere here: what the browser says of it is not heard, and it opens when it comes to the page.
window.addEventListener('error', event => { if (event.target instanceof HTMLMediaElement) event.stopImmediatePropagation() }, true)
new MutationObserver(all => { for (const { target } of all) for (const video of (target as Element).querySelectorAll?.('video') ?? []) if (!isOpen(video) && video.dataset.asked !== video.src) {
  video.dataset.asked = video.src
  Object.assign(of(video), { at: 0, playing: false })
  for (const sign of ['emptied', 'timeupdate']) say(video, sign)
  const openVideo = () => { video.dataset.opened = video.src; say(video, 'loadedmetadata') }
  if (query.has('closed')) window.openVideo = openVideo; else openVideo()
} })
  .observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['src'] })

const item = (id: string, kind: string, start: number, end: number, expected: string | null, heard: string | null) =>
  ({ id, kind, take: id.split(':')[0], start, end, expected, heard, note: null, resolved: false, pending: true, decision: null as object | null })
const queue = () => [item('R1:caption:1', 'caption', 1, 2, 'Seu cliente chama', 'Seu cliente me chama'), item('R2:cut-edge:1', 'cut-edge', 3.2, 3.8, null, null), item('R2:caption:1', 'caption', 4, 5, 'Na mesma hora', 'Na mesma ora')]
const items: Record<string, ReturnType<typeof queue>> = { oferta: queue(), segunda: queue() }
const take = (id: string, out: number, outEnd: number, text: string) => ({ id, source: 'A', start: out, end: outEnd, zoom: 1, text, frame: null, frameOverride: null, out, outEnd })
const ad = (slug: string) => ({ slug, title: slug === 'oferta' ? 'Oferta' : 'Segunda', brand: 'exemplo', version: 2, fps: 30, workPath: 'artifacts/vertical-ad/oferta/build', sources: [{ id: 'A', file: 'bruto.mp4', exists: true }],
  takes: [take('R1', 0, 3, 'Seu cliente|*chama'), take('R2', 3, 6, 'Na mesma *hora')], music: null, colors: { destaque: '#ff0066' }, output: { path: 'entrega/001 - Oferta.mp4', exists: true }, stems: null,
  listening: { available: true, error: null, items: items[slug].map(entry => ({ ...entry })) }, hasSpeakerMap: true, hasPreview: query.has('sheet'), timeline: { fps: 30, intro: 0, endCard: 6, total: 7, frames: 210 } })
const word = (text: string, start: number, speaker: string) => ({ text, start, end: start + .4, p: 1, db: speaker === 'presenter' ? -20 : -34, speaker, gaze: null })
const voices = { schema: 'clipforge.speaker-map', version: 1, sourceVersion: 1, source: 'bruto.mp4', threshold: -28, floorDb: -40, split: true, face: null, regions: [],
  words: [word('Seu', .5, 'presenter'), word('fala', 3, 'offscreen')], phrases: [{ speaker: 'presenter', start: .5, end: 1, text: 'Seu cliente', db: -20 }] }
const track = { id: 'calma', file: 'calma.mp3', title: 'Calma', author: 'Casa', licenseNote: 'calma.txt', contentIdFree: true, duration: 30, bpm: 100, dropAt: 4, applicable: true }

const real = window.fetch
window.fetch = async (url, init) => {
  if (String(url).startsWith('blob:')) return real(url)
  const path = String(url).replace(/^.*\/api/, '')
  if (init?.method === 'POST') {
    window.asked.push({ url: path, key: new Headers(init.headers).get('Idempotency-Key'), body: init.body ? JSON.parse(init.body as string) : null })
    if (window.lost) { window.lost = false; throw new TypeError('Failed to fetch') }
    if (window.held) await new Promise<void>(done => { window.release = done })
    if (window.refused) { const code = window.refused; window.refused = ''; return Response.json({ error: 'Recusado.', code }, { status: 409 }) }
  }
  if (path.includes('/broken')) return Response.json({ error: 'edit.json inválido: $.version A versão 7 não é suportada.', code: 'invalid_edit' }, { status: 422 })
  const file = { headers: { 'Last-Modified': window.made, 'Content-Length': '7' } }
  if (/^\/vertical-ads\/\w+\/video/.test(path)) return new Response('video', file)
  if (path === '/vertical-ads/oferta/preview') return new Response(`<svg xmlns="http://www.w3.org/2000/svg" width="90" height="160"><title>${window.made}</title></svg>`, { headers: { 'Content-Type': 'image/svg+xml' } })
  if (path === '/vertical-ads') { window.lists++; return Response.json([{ slug: 'oferta', title: 'Oferta', brand: 'exemplo', outputExists: true, listening: { total: 3, pending: 3 - (window.lists - 1) } },
    { slug: 'quebrado', title: null, brand: null, outputExists: false, listening: null, error: 'edit.json inválido: $.version' }]) }
  const slug = /^\/vertical-ads\/(oferta|segunda)$/.exec(path)?.[1]
  if (slug) return Response.json(ad(slug))
  if (path === '/vertical-ads/oferta/speakers') return Response.json(voices)
  if (path === '/vertical-ads/tracks') return Response.json({ tracks: [track, { ...track, id: 'sem', title: 'Sem nota', licenseNote: null }, { ...track, id: 'perdida', title: 'Nota perdida', licenseNote: 'perdida.txt', licenseNoteExists: false }] })
  if (path === '/vertical-ads/oferta/music-jobs?dryRun=true') return Response.json({ outputPath: 'entrega/002 - Oferta.mp4', appliedDropOn: 'R2', appliedDropOnSource: 'request', warnings: [] })
  if (path === '/vertical-ads/oferta/music-jobs') return init?.method === 'POST' ? Response.json({ error: 'Já existe', code: 'output_exists' }, { status: 409 }) : Response.json({ jobs: [{ jobId: 'v1', status: 'completed', progress: 100, errorMessage: null, trackId: 'calma', outputName: 'Oferta com música.mp4', output: { path: 'x', exists: true } }] })
  const decided = /\/listening\/([^/]+)\/decision$/.exec(path)
  if (decided) {
    const { decision, caption = null } = JSON.parse(init!.body as string)
    const found = items[path.split('/')[2]].find(entry => entry.id === decodeURIComponent(decided[1]))!
    Object.assign(found, { pending: false, decision: { decision, caption, decidedAt: '2026-12-29T12:00:00Z' } })
    return Response.json(found.decision)
  }
  return Response.json({ error: 'Fora deste teste.' }, { status: 404 })
}
sessionStorage.clear()
function Screen() {
  const [place, setPlace] = useState(query.get('ad') ?? 'oferta')
  useEffect(() => { window.goTo = place => { setPlace(place) } }, [])
  const ads = useAds(place)
  return query.has('list') ? <AdList {...ads} /> : <AdDesk key={place} slug={place} />
}
createRoot(document.getElementById('root')!).render(<EditingShell><main className="editing-main"><Screen /></main></EditingShell>)
document.fonts.ready.then(() => { window.ready = true })
