/**
 * The whole of a project in Edição, with a server of make-believe: a version with three stretches, that takes the changes and saves them
 * (tests/editingDesk.test.ts, tests/waitingChanges.test.ts, tests/timelineGestures.test.ts, tests/liveControls.test.ts). `?empty`: no version yet. `?layers`: with a title, an image and an animation
 * over the video. `?named`: the first stretch has a title of its own. `?words`: the recording has a transcript. `?twice`: a second layer uses a part of the recording again,
 * and comes first in the list of stretches. `?music`: a song that repeats to the end, below everything; `?music=20` begins at 20 s. `?colour`: the area Cor works, with the answers of colorServer.ts. `window.refuse`: what the server answers to the next change,
 * as an error. `window.drop`: the next one does not reach it. `window.hold`: they wait until `window.letGo()`. `window.overtake()`: another version is
 * saved somewhere else. `window.files`: the files that the server has, by their path, as addresses that the page opens; `window.away`: it does not answer at all.
 * `?unread`: the first version, which «Desfazer» brings back, is only read after `window.letGo()`. `?files`: `sessionStorage.files` has them before the page opens. `?soft`: the first stretch has its own picture, blurred, behind it. `?logo`: the image of `?layers` is a PNG.
 * `?captions`: the first stretch has two captions, and the second one a caption made of what was said. The animation of `?layers` has 90 frames saved, and `window.drawn` is what was asked to be
 * drawn of it: it waits in the queue until `window.draw()` says how it goes.
 */
import { createRoot } from 'react-dom/client'
import EditingShell from '../../src/editing/EditingShell'
import ProjectEditor from '../../src/editing/ProjectEditor'
import { grade } from './colorCapabilities'
import { colourAnswer } from './colorServer'
import { projectOperations } from '../../src/sequence/base/projectOperations'
import type { Cue, Operation, Segment, SequenceDocument } from '../../src/sequence/base/sequenceAssembly'
import { undoTargets } from '../../src/sequence/base/sequenceUndo'
import { navigate } from '../../src/shared/navigation'
import '../../src/index.css'
import '../../src/App.css'
import '../../src/Workspace.css'
import '../../src/editing/EditingStudio.css'

/** The second layer of `?twice`: from 25 s of the version, with the recording from 12 s. */
const again: Segment = { id: 'z', label: 'fonte.mp4', startFrame: 750, endFrame: 900, sourceStartSeconds: 12, sourceEndSeconds: 17, editRevisionId: null, clipId: null, transcript: null }
type Stretch = [id: string, start: number, end: number]
declare global { interface Window {
  ready?: boolean; refuse: string; drop: boolean; hold: boolean; holdPack: boolean; letGo: () => void; overtake: () => void; go: (to: string) => void
  /** The versions that a video or a check was asked of. */
  checked: string[]
  files: Record<string, string>; away: boolean
  asked: { url: string; operations: Operation[]; name: string }[]; saved: () => SequenceDocument
  /** The end of a drawing that was given up waits until `window.letGo()`. */
  holdCancel: boolean
  drawn: { profile: string; startFrame: number; endFrame: number; status: string; progress: number; stage?: string; errorMessage?: string }[]; draw: (how: { status: string; progress?: number; stage?: string; errorMessage?: string }) => void
} }
const query = new URLSearchParams(location.search)
window.asked = []
window.checked = []
window.drawn = []
const drawing: (() => void)[] = []
window.draw = how => { Object.assign(window.drawn.at(-1)!, how); drawing.splice(0).forEach(go => go()) }
window.files = query.has('files') ? JSON.parse(sessionStorage.files as string) as Record<string, string> : {}
window.away = false
/** The path of a file of the server, without what the stage adds to it. */
const pathOf = (url: string) => url.replace(/^.*\/api/, '').replace(/\?.*$/, '')
// A page that is a file has no server for its images, videos and sounds: what they ask for is one of `window.files`, or does not come.
const sources = new WeakMap<Element, string>()
for (const { prototype } of [HTMLMediaElement, HTMLImageElement]) {
  const own = Object.getOwnPropertyDescriptor(prototype, 'src')!
  const put = (element: Element) => own.set!.call(element, window.away ? 'missing' : window.files[pathOf(sources.get(element)!)] ?? 'missing')
  Object.defineProperty(prototype, 'src', { ...own, set(this: Element, url: string) { if (url.includes('/api/')) { sources.set(this, url); put(this) } else own.set!.call(this, url) } })
  if (prototype instanceof HTMLImageElement || !('load' in prototype)) continue
  const load = prototype.load
  prototype.load = function () { if (sources.has(this)) put(this); else load.call(this) }
}
// The page is a file, and its address may only change after the «?».
const push = history.pushState.bind(history)
history.pushState = (state, unused, to) => { const { search, hash } = new URL(String(to), 'http://page'); push(state, unused, search + hash) }
window.refuse = ''
window.go = to => navigate(to)
window.overtake = () => { write(versions[0].document) }
window.saved = () => versions[current - 1].document
const held: (() => void)[] = []
window.letGo = () => { window.hold = window.holdCancel = false; held.splice(0).forEach(go => go()) }
const versionOf = (number: number) => { const { parent, restored, name } = versions[number - 1]; return { id: `r${number}`, number, name, parentRevisionId: parent ? `r${parent}` : null, restoredFromRevisionId: restored ? `r${restored}` : null, createdAt: '' } }
const letters = { font: 'Anton', size: 80, color: '#ffffff', outline: 4, shadow: 0, box: false, bold: true, align: 'center', x: 540, y: 400, tracking: 0 }
const own = query.has('layers')
const over = { title: { id: 't', text: 'Olha isso', startFrame: 60, endFrame: 150, style: letters, fadeInFrames: 10, fadeOutFrames: 10 },
  image: { id: 'i', startFrame: 330, endFrame: 420, asset: { id: 'file', media: { sha256: '', extension: query.has('logo') ? 'png' : 'mp4', bytes: 1, durationSeconds: 5 }, credit: { title: 'Praia', creator: 'Equipe', license: 'Própria', authorization: 'Equipe', accessedAt: '2026-12-29', restrictions: null, sourceUrl: null, licenseUrl: null, reviewFlags: [] } } },
  graphic: { id: 'g', animationProjectId: 'ap', animationRevisionId: 'ar', fromFrame: 0, toFrame: 60, startFrame: 500, endFrame: 560, overlay: {} } }
const song = query.has('music') ? { assetId: 'm', startFrame: Number(query.get('music')) * 30, endFrame: 900, fromSeconds: 0, gainDb: -10, fadeInFrames: 15, fadeOutFrames: 45, loop: true } : undefined
const item = (id: string, start: number, end: number, more = {}) => ({ id: `${id}:item`, segmentId: id, start, end, source: null, text: null, ...more })
const layers = own ? [{ id: 'titles:timed', kind: 'titles', items: [item('t', 60, 150, { text: 'Olha isso' })] }, { id: 'broll:video', kind: 'video', items: [item('i', 330, 420, { assetId: 'file' })] },
  { id: 'graphics:overlay', kind: 'graphics', items: [item('g', 500, 560)] }] : [{ id: 'titles', kind: 'titles', items: [] }, { id: 'broll:video', kind: 'video', items: [] }, { id: 'graphics:overlay', kind: 'graphics', items: [] }]
const said = (index: number, startSeconds: number, endSeconds: number, text: string) => ({ index, startSeconds, endSeconds, text })
const cues: Record<string, Cue[]> = query.has('captions') ? { a: [{ id: 'um', startSeconds: 1, endSeconds: 3, text: 'Primeira legenda' }, { id: 'dois', startSeconds: 5, endSeconds: 7, text: 'Segunda legenda' }],
  b: [{ id: 'fala', startSeconds: 2, endSeconds: 6, text: 'olha isso', words: [said(0, 3, 3.5, 'olha'), said(1, 3.6, 4, 'isso')] }] } : {}
const cueItems = (stretches: Stretch[]) => stretches.flatMap(([id, from]) => cues[id]?.map(cue => ({ id: `${id}:caption:${cue.id}`, segmentId: id, start: from + cue.startSeconds * 30, end: from + cue.endSeconds * 30, source: null, text: cue.text })) ?? [])
const documentOf = (stretches: Stretch[]) => ({
  schema: 'clipforge.sequence-document', version: 2, sequenceId: 's', name: 'x', frameRate: { numerator: 30, denominator: 1 }, audioSampleRate: 48000, durationFrames: 900,
  source: { projectId: 'p', fileName: 'fonte.mp4', sha256: 'abc', originMicroseconds: 0, durationMicroseconds: 3e7, streams: [{ index: 0, kind: 'video', timeBase: { numerator: 1, denominator: 30 }, startPts: 0, durationTicks: 900 }, { index: 1, kind: 'audio', timeBase: { numerator: 1, denominator: 48000 }, startPts: 0, durationTicks: 1440000, sampleRate: 48000 }] },
  segments: [...query.has('twice') ? [again] : [], ...stretches.map(([id, startFrame, endFrame]) => ({ id, label: query.has('colour') ? 'Crash_Replay 2026-11-19 00-37-20 gravação inteira.mp4' : 'fonte.mp4', startFrame, endFrame, sourceStartSeconds: startFrame / 30, sourceEndSeconds: endFrame / 30, editRevisionId: null, clipId: null, transcript: null }))],
  tracks: [
    { id: 'video', kind: 'video', unit: 'frame', items: stretches.map(([id, start, end]) => ({ id: `${id}:video`, segmentId: id, start, end, source: { streamIndex: 0, startPts: start, endPts: end } })) },
    ...query.has('twice') ? [{ id: 'video-2', kind: 'video', unit: 'frame', items: [{ id: 'z:video', segmentId: 'z', start: 750, end: 900, source: { streamIndex: 0, startPts: 360, endPts: 510 } }] }] : [],
    { id: 'audio', kind: 'audio', unit: 'sample', items: stretches.map(([id, start, end]) => ({ id: `${id}:audio`, segmentId: id, start: start * 1600, end: end * 1600, source: { streamIndex: 1, startPts: start * 1600, endPts: end * 1600 } })) },
    ...query.has('named') ? [{ id: 'finish:titles', kind: 'titles', unit: 'frame', items: [item('a', 0, 300, { text: 'Do trecho' })] }] : [],
    ...[{ id: 'captions', kind: 'captions', items: cueItems(stretches) }, { id: 'music:bed', kind: 'music', items: song ? [{ id: 'music:bed', segmentId: '0', start: song.startFrame, end: 900, source: null, text: null, assetId: 'm' }] : [] }, ...layers].map(track => ({ ...track, unit: 'frame' }))],
  ...(own && { broll: { baseVersion: 1, items: [over.image] }, graphics: { baseVersion: 1, items: [over.graphic] } }),
  assembly: { ...(own && { titles: [over.title] }), ...(song && { music: song }), durationFrames: 900, tracks: [{ id: 'video', kind: 'video', name: 'Vídeo' }, { id: 'audio', kind: 'audio', name: 'Áudio' }],
    segments: stretches.map(([id, startFrame]) => ({ input: { id, label: 'fonte.mp4', captions: cues[id] ?? [] }, startFrame, video: { trackId: 'video', fade: null }, audio: { trackId: 'audio', fade: null }, captionsEnabled: true,
      ...(query.has('soft') && startFrame === 0 && { videoFinish: { settings: { fit: 'fit', background: 'blur' } } }),
      ...(query.has('forgot') && { rest: { startSeconds: 0, endSeconds: 30, forgot: [{ startSeconds: Number(query.get('forgot')), endSeconds: 30 }] } }) })) },
}) as unknown as SequenceDocument
type Version = { document: SequenceDocument; name: string; parent: number; restored: number }
const versions: Version[] = []
let current = 0
function write(document: SequenceDocument, name = `Versão ${versions.length + 1}`, restored = 0) {
  versions.push({ document, name, parent: current, restored })
  current = versions.length
}
if (!query.has('empty')) {
  write(documentOf([['a', 0, 900]]), 'Primeira')
  write(documentOf([['a', 0, 300], ['b', 300, 600], ['c', 600, 900]]))
}
const project = { id: 'p', name: 'Gravação', originalFileName: 'fonte.mp4', durationSeconds: 30, width: 1920, height: 1080, fps: 30, videoCodec: 'h264', hasAudio: true, fileSizeBytes: 1, hasTranscript: true, clips: [] }

const capabilities = {
  music: { minGainDb: -60, maxGainDb: 12, minDuckDb: 1, maxDuckDb: 40, formats: ['wav'] },
  finishing: { ...(query.has('colour') && { grade, gradeMotion: { maxFrames: 1800 } }), video: {}, audio: {}, title: {}, timedTitle: {}, motion: { curves: [], maxFrames: 900 }, curves: ['linear'], transitions: [], fonts: ['Anton'], heavyFonts: [], maxKeys: 8, maxTransition: 60,
    maxAnimatedTitle: 900, maxTimedTitles: 20, maxTitleFade: 90, wordCaptions: { maxWordsPerBlock: 8 }, videoPresets: { 'full-screen': { fit: 'fill', background: 'black', crop: null, blur: 0, transition: null, keys: null } }, textPresets: { 'safe-title': letters }, mixPresets: {}, framing: {}, voice: { parts: ['lowCut'], minStrength: 1, maxStrength: 100, presets: {} } },
  zoom: { presets: { in: { factor: 1.5, rampFrames: 30, requiresReturn: false }, 'punch-in': { factor: 1.5, rampFrames: 0, requiresReturn: true } } },
}

/** The settings that the tests change, which only the real server knows how to put in a version. */
const withSettings = (document: SequenceDocument, operations: Operation[]) => operations.reduce((made, step) => {
  const assembly = made.assembly!
  if (step.op === 'mix-track') return { ...made, assembly: { ...assembly, tracks: assembly.tracks.map(track => track.id === step.trackId ? { ...track, mix: step.settings ?? undefined } : track) } }
  if (step.op === 'finish-video') return { ...made, assembly: { ...assembly, segments: assembly.segments.map(entry => entry.input.id === step.segmentId ? { ...entry, videoFinish: step.settings ? { settings: step.settings } : undefined } : entry) } }
  if (step.op === 'grade-sequence') return { ...made, assembly: { ...assembly, grade: step.settings ?? undefined } }
  if (step.op !== 'put-title') return made
  const { op: _, ...title } = step
  return { ...made, assembly: { ...assembly, titles: [...assembly.titles?.filter(({ id }) => id !== title.id) ?? [], title] } }
}, document)

window.fetch = async (url, init) => {
  const path = String(url).replace(/^.*\/api/, '')
  if (window.away) throw new TypeError('Failed to fetch')
  if (/\/(video|content)$/.test(pathOf(path))) return new Response(null, { status: window.files[pathOf(path)] ? 206 : 404 })
  if (query.has('colour') && path.includes('/color/')) return await colourAnswer(path, init, []) ?? Response.json([])
  if (path === '/projects/p/sequence/capabilities') return Response.json(capabilities)
  if (path === '/projects/p') return Response.json(project)
  if (path === '/projects/p/jobs/active') return Response.json({ job: null })
  if (path === '/projects/p/transcript') return Response.json({ language: 'pt', segments: [{ start: 2, end: 4, text: 'Primeira frase.' }, { start: 12, end: 15, text: 'Segunda frase.' }] })
  if (path === '/projects/p/sequence') return Response.json({ id: current ? 's' : null, currentRevisionId: current ? `r${current}` : null, history: versions.map((_, index) => versionOf(index + 1)).reverse() })
  if (path === '/projects/p/sequence/current') { current = Number((JSON.parse(init!.body as string) as { revisionId: string }).revisionId.slice(1)); return Response.json({}) }
  if (path === '/projects/p/sequence/revisions') return Response.json({ error: 'Dê outro nome.' }, { status: 400 })
  const revision = /^\/projects\/p\/sequence\/revisions\/r(\d+)$/.exec(path)
  if (revision && revision[1] === '1' && query.has('unread')) await new Promise<void>(resolve => held.push(resolve))
  if (revision) return Response.json({ revision: versionOf(Number(revision[1])), document: versions[Number(revision[1]) - 1].document })
  if (query.has('words') && /\/transcripts$/.test(path)) return Response.json([{ id: 'w', contentHash: 'h', wordCount: 2, isCurrent: true }])
  if (query.has('words') && path.includes('/transcripts/w/words')) return Response.json({ words: [{ index: 0, startSeconds: 12, endSeconds: 12.5, text: 'olha' }, { index: 1, startSeconds: 12.6, endSeconds: 13, text: 'isso' }] })
  const reviews = /^\/projects\/p\/sequence\/revisions\/(r\d+)\/reviews$/.exec(path)
  if (reviews && init?.method === 'POST') {
    window.checked.push(reviews[1])
    return Response.json({ id: `job${window.checked.length}`, status: 'completed', progress: 100, spec: { ...JSON.parse(init.body as string) as object, startFrame: 0, endFrame: 30 } })
  }
  if (reviews) return Response.json([])
  const pack = /\/revisions\/r(\d+)\/review-context\?startFrame=(\d+)&endFrame=(\d+)/.exec(path)
  if (pack) {
    if (window.holdPack) await new Promise<void>(resolve => held.push(resolve))
    return Response.json({ revision: { id: `r${pack[1]}`, number: Number(pack[1]) }, source: { fileName: 'fonte.mp4', sha256: '' }, window: { startFrame: Number(pack[2]), endFrame: Number(pack[3]) },
      changes: null, speech: [], frames: [], jobs: [], perception: null, qc: null, omitted: [], links: { self: '/api/x', transcripts: '/api/x', reviews: `/api/projects/p/sequence/revisions/r${pack[1]}/reviews`, maxFrames: 900 } })
  }
  if (query.has('music') && path.endsWith('/music-assets')) return Response.json([{ id: 'm', media: { sha256: '', extension: 'wav', bytes: 1, samples: 480000, loudnessLufs: -14 }, credit: over.image.asset.credit }])
  if (/\/operations\/(preview|apply)$/.test(path)) {
    const { operations, name, expectedCurrentRevisionId } = JSON.parse(init!.body as string) as { operations: Operation[]; name: string; expectedCurrentRevisionId: string }
    window.asked.push({ url: path.split('/').at(-1)!, operations, name })
    if (window.drop) { window.drop = false; throw new TypeError('Failed to fetch') }
    if (window.hold) await new Promise<void>(resolve => held.push(resolve))
    if (expectedCurrentRevisionId !== `r${current}`) return Response.json({ error: 'A montagem mudou em outro lugar.' }, { status: 409 })
    if (window.refuse) { const error = window.refuse; window.refuse = ''; return Response.json({ error }, { status: 400 }) }
    const [{ op }] = operations
    const back = op === 'undo' || op === 'redo' ? undoTargets(versions.map((_, index) => versionOf(index + 1)), `r${current}`)[op] : undefined
    const next = back ? versions[back.number - 1].document : withSettings(projectOperations(versions[current - 1].document, operations), operations)
    if (path.endsWith('apply')) write(next, name, back?.number)
    return Response.json({ revision: path.endsWith('apply') ? versionOf(current) : null, document: next, diff: { beforeFrames: 900, afterFrames: 900, segments: { added: ['x'], removed: [], changed: [] }, tracks: { added: [], removed: [], changed: [] } } })
  }
  if (own && path === '/animation/projects/ap') return Response.json({ project: { id: 'ap', name: 'Gráfico' }, revisions: [{ id: 'ar', number: 1, durationFrames: 90 }] })
  const drawingAt = (index: number) => { const { status, progress, stage, errorMessage } = window.drawn[index]; return Response.json({ job: { id: `d${index}`, status, progress, stage, errorMessage }, profile: 'overlay' }) }
  if (own && path === '/animation/projects/ap/revisions/ar/renders') return drawingAt(window.drawn.push({ ...JSON.parse(init!.body as string) as { profile: string; startFrame: number; endFrame: number }, status: 'queued', progress: 0 }) - 1)
  const render = /^\/animation\/renders\/d(\d+)(\/wait|\/cancel|$)/.exec(path)
  if (render) {
    const index = Number(render[1])
    if (render[2] === '/cancel') { if (window.holdCancel) await new Promise<void>(resolve => held.push(resolve)); window.drawn[index].status = 'cancelled' }
    if (render[2] === '/wait') await new Promise<void>((resolve, reject) => { drawing.push(resolve); init?.signal?.addEventListener('abort', () => reject(new DOMException('', 'AbortError'))) })
    return drawingAt(index)
  }
  return Response.json({ error: 'Fora deste teste.' }, { status: 503 })
}
createRoot(document.getElementById('root')!).render(<EditingShell><main className="editing-main"><ProjectEditor projectId="p" onChanged={async () => {}} /></main></EditingShell>)
document.fonts.ready.then(() => { window.ready = true })
