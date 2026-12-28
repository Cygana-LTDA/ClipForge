/**
 * The colour section of Edição alone, with a server of make-believe: every request is written down in `window.asked` and answered here. The numbers of
 * the tables do not matter; what the page does with keys, focus and clicks does (tests/colorPanel.test.ts).
 */
import { useState } from 'react'
import { createRoot } from 'react-dom/client'
import EditingShell from '../../src/editing/EditingShell'
import SequenceColorSection from '../../src/color/SequenceColorSection'
import type { ColorCapabilities, Grade } from '../../src/color/sequenceColor'
import type { FinishCapabilities, Operation, SequenceDocument } from '../../src/sequence/base/sequenceAssembly'
import '../../src/index.css'
import '../../src/App.css'
import '../../src/Workspace.css'

const range = (min: number, max: number, standard = 0, unit = '') => ({ default: standard, min, max, unit })
const wheel = (name: string) => Object.fromEntries(['', 'Red', 'Green', 'Blue'].map(channel => [name + channel, range(-.25, .25)]))
const nothing = { values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true }
const place = { x: range(-.5, 1.5, .5, 'fraction'), y: range(-.5, 1.5, .5, 'fraction'), width: range(.005, 3, .4, 'fraction'), height: range(.005, 3, .4, 'fraction'), rotation: range(-180, 180, 0, 'deg'), feather: range(0, 2, .1, 'side') }
const masks = { maxParts: 8, combine: ['add', 'subtract', 'intersect'], strength: range(0, 1, 1, 'factor'), maxKeys: 240, maxMovingFrames: 3600, types: {
  ellipse: { values: place, keys: true, points: null }, polygon: { values: place, keys: true, points: { min: 3, max: 32 } },
  range: { values: { hueStart: range(0, 360, 0, 'deg'), hueEnd: range(0, 360, 360, 'deg'), clean: range(0, 100, 0, 'percent') }, keys: false, points: null }, person: { values: { blur: range(0, .1, 0, 'side') }, keys: false, points: null } } }
const grade: ColorCapabilities = {
  version: 1, mathVersion: 1, maxLayers: 16, maxLayerName: 60, maxCurvePoints: 16, maxKeys: 32, strength: range(0, 1, 1), halation: { values: { strength: range(0, 100, 35), size: range(.2, 3, .6) } }, grain: { values: { amount: range(0, 100, 25) } }, masks, blends: ['normal', 'multiply'], inputs: ['previous', 'base'],
  types: {
    adjust: { ...nothing, values: { exposure: range(-4, 4), temperature: range(-100, 100), tint: range(-100, 100), ...wheel('lift') },
      curves: { master: { minX: 0, maxX: 1, minY: 0, maxY: 1, neutral: null, ends: 'extend', minGap: .04, unitX: '', unitY: '' } } },
    'color-warper': { ...nothing, grids: { hue: { rows: 5, columns: 12, ...range(-60, 60, 0, 'deg') }, saturation: { rows: 5, columns: 12, ...range(.25, 2, 1, 'factor') } } },
    log: { ...nothing, values: { exposure: range(-4, 4) }, options: { profile: { choices: ['s-log3', 'v-log'] } }, first: true, takesStrength: false },
    lut: { ...nothing, options: { role: { choices: ['technical', 'creative'] }, table: { choices: null } } },
  },
} as ColorCapabilities
const capabilities = { grade, gradeMotion: { maxFrames: 1800 }, curves: ['linear'], motion: { curves: [], maxFrames: 3600 } } as unknown as FinishCapabilities

const query = new URLSearchParams(location.search)
const segment = (id: string, startFrame: number, endFrame: number) => ({ id, label: `Trecho ${id}`, startFrame, endFrame, editRevisionId: null, clipId: null })
const chosen = JSON.parse(query.get('grade') ?? 'null') as Grade | null
const document_ = {
  durationFrames: 160, segments: [segment('a', 0, 90), segment('b', 90, 150), segment('c', 150, 160)],
  tracks: [{ id: 'video', kind: 'video', unit: 'frame', items: [['a', 0, 90], ['b', 90, 150], ['c', 150, 160]].map(([id, start, end]) => ({ id: `i${id}`, segmentId: id, start, end, source: {} })) }],
  assembly: { grade: JSON.parse(query.get('whole') ?? 'null'), tracks: [], segments: ['a', 'b', 'c'].map(id => ({ input: { id, captions: [] }, video: { trackId: 'video', fade: null }, audio: null, captionsEnabled: false,
    ...(id === 'a' && chosen && { videoFinish: { settings: { grade: chosen }, offset: 0 } }) })) },
} as unknown as SequenceDocument

declare global { interface Window { ready?: boolean; asked: { url: string; body: unknown }[]; saved: Operation[][]; questions: number; stopped: number; endSave?: (problem: Error | null) => void; endStill?: () => void; worked?: boolean; endPick?: () => void; endPicture?: () => void } }
window.asked = []
window.saved = []
window.questions = 0
window.stopped = 0
// With `?video` a segment plays without a file: a frame of the screen is a frame of the video, and the next still picture waits for the test.
if (query.has('video')) {
  HTMLMediaElement.prototype.play = async () => {}
  HTMLVideoElement.prototype.requestVideoFrameCallback = done => requestAnimationFrame(at => done(at, { mediaTime: 1 } as VideoFrameCallbackMetadata))
  HTMLVideoElement.prototype.cancelVideoFrameCallback = id => cancelAnimationFrame(id)
  for (const [side, size] of [['videoWidth', 64], ['videoHeight', 36]] as const) Object.defineProperty(HTMLVideoElement.prototype, side, { value: size })
}
window.confirm = () => { window.questions++; return query.has('yes') }
const table = new Float32Array(24).map((_, index) => (Math.floor(index / 3) >> index % 3) & 1)
const picture = (() => { const canvas = document.createElement('canvas'); [canvas.width, canvas.height] = [64, 36]; canvas.getContext('2d')!.fillRect(0, 0, 9, 9); return new Promise<Blob>(done => canvas.toBlob(blob => done(blob!))) })()
const logLayer = (profile: string) => ({ id: 'log-para-video-comum', type: 'log', options: { profile } })
type Asking = { segmentId?: string; grade?: Grade; segments?: { segmentId: string; grade: Grade }[] }
/** `?auto=` says how the server answers: the proposal, by default; `slow` never ends until it is cancelled; the others are the states. */
async function measured(task: string, body: Asking, signal: AbortSignal) {
  const mode = query.get('auto') ?? 'proposed'
  if (mode === 'slow') return new Promise<Response>((_, fail) => signal.addEventListener('abort', () => { window.stopped++; fail(signal.reason as Error) }))
  const { segmentId, grade: now } = body.segments?.[0] ?? { segmentId: body.segmentId!, grade: body.grade! }
  const converted = now.layers.some(({ type }) => type === 'log')
  const suspect = mode === 'log'
  const status = suspect ? 'proposed' : mode === 'convert' && converted ? 'proposed' : mode === 'convert' ? 'needs-conversion' : mode
  const layer = { id: task === 'match' ? 'igualar' : 'auto', type: 'adjust', enabled: true, strength: 1, values: { temperature: -20 } }
  const proposed = status === 'proposed'
  return Response.json({ segments: [{ segmentId, status, problem: status === 'failed' ? 'A gravação não abriu.' : null, confidence: proposed ? .5 : 0, regions: [], notes: [`Nota de ${status}.`],
    layers: proposed ? [{ layer, controls: [{ name: 'temperature', value: -20, reason: 'A imagem está quente.', confidence: .5 }] }] : [],
    grade: proposed ? { ...now, layers: [...now.layers.filter(({ type }) => type === 'log'), layer, ...now.layers.filter(({ type }) => type !== 'log')] } : null,
    ...(suspect && { conversion: { hint: { type: 'log', reason: 'Parece Log.' }, layers: [] } }),
    ...(status === 'needs-conversion' && { conversion: { hint: { type: 'hdr', reason: 'É HDR.' }, layers: [logLayer('s-log3')] } }) }] })
}
// The project of another camera, `q`: two versions, and one segment that already has a colour there. With `?hdr` its recording is HDR, which only the first version converts; with `?wide` it looks like Log.
const theirs = (converted: boolean) => ({ durationFrames: 100, segments: [segment('x', 20, 100)], tracks: [], assembly: { grade: { version: 1, mathVersion: 1, layers: [{ id: 'visual', type: 'adjust', values: { exposure: .5 } }] }, tracks: [],
  segments: [{ input: { id: 'x' }, video: {}, videoFinish: { settings: { grade: { version: 1, mathVersion: 1, layers: [converted ? { ...logLayer('s-log3') } : { id: 'dela', type: 'adjust', values: { tint: 5 } }] } }, offset: 7 } }] } })
const otherProject: Record<string, unknown> = {
  '/projects': [{ id: 'p', name: 'Este' }, { id: 'q', name: 'Câmera B' }, { id: 'v', name: 'Vazio' }],
  '/projects/v/sequence': { currentRevisionId: null, history: [] },
  '/projects/q/sequence': { currentRevisionId: 'q2', history: [{ id: 'q2', number: 2, name: 'Nova' }, { id: 'q1', number: 1, name: 'Antiga' }] },
  '/projects/q/sequence/revisions/q2': { revision: { id: 'q2', number: 2, name: 'Nova' }, document: theirs(false) },
  '/projects/q/sequence/revisions/q1': { revision: { id: 'q1', number: 1, name: 'Antiga' }, document: theirs(true) },
  '/projects/q/sequence/color/source': query.has('hdr') ? { source: { transfer: 'arib-std-b67' }, hint: { type: 'hdr', certain: true, reason: 'O arquivo declara HDR (HLG).', profiles: [] }, layers: [], logLayers: [] }
    : { source: { transfer: query.has('wide') ? null : 'bt709' }, hint: query.has('wide') ? { type: 'log', certain: false, reason: 'A câmera é ARRI.', profiles: [] } : null, layers: [], logLayers: [] },
}
window.fetch = async (url, init) => {
  const path = String(url).replace(/^.*\/api/, '')
  window.asked.push({ url: path, body: typeof init?.body === 'string' ? JSON.parse(init.body) : null })
  if (otherProject[path]) return Response.json(otherProject[path])
  if (path.includes('/color/table')) {
    const asked = JSON.parse(init!.body as string) as Grade
    // As the server says it: by the name of the layer, when it has one.
    const wrong = asked.layers.find(({ options, blend, input, mask, enabled }) => enabled !== false && options?.role === 'technical' && (blend || input || mask))
    if (wrong) return Response.json({ error: 'Do servidor.', refusal: { code: 'conversion-takes', layer: wrong.id, values: { what: 'blend' } } }, { status: 400 })
    if (asked.halation && asked.layers.some(({ input }) => input === 'base')) return Response.json({ error: 'Do servidor.', refusal: { code: 'base-under-halation', layer: asked.layers.find(({ input }) => input === 'base')!.id } }, { status: 400 })
    const layer = asked.layers.find(({ mask }) => mask)
    return new Response(table.slice().buffer, { headers: { 'X-Color-Table-Size': '2', ...(layer && { 'X-Color-Steps': JSON.stringify({ base: 0, steps: [{ tables: 1, fromBase: false, layer: layer.id, strength: 1 }] }) }), 'X-Color-Effects': (['halation', 'grain'] as const).filter(name => asked[name]?.enabled).join(',') } })
  }
  // The cut-out exists after its review ran, as in the server.
  if (path.includes('/color/mask')) return init!.body!.toString().includes('"person"') && !window.asked.some(({ body }) => (body as { mode?: string } | null)?.mode === 'person-mask')
    ? Response.json({ error: 'Do servidor.', refusal: { code: 'person-missing', values: { review: 'person-mask' } } }, { status: 422 }) : new Response(await picture)
  // With `?picking` the colour under the dropper arrives when the test says so.
  if (path.includes('/color/range') && query.has('picking')) await new Promise<void>((done, fail) => { window.endPick = done; init!.signal?.addEventListener('abort', () => fail(init!.signal!.reason as Error)) })
  if (path.includes('/color/range')) return Response.json({ values: { hueStart: 100, hueEnd: 140 } })
  if (query.has('deaf') && path.endsWith('/cancel')) return Response.json({ error: 'O banco está ocupado.' }, { status: 500 })
  if (path.endsWith('/reviews')) return Response.json({ id: (JSON.parse(init!.body as string) as { mode: string }).mode, status: query.has('stuck') ? 'running' : 'completed', progress: 40 })
  if (/\/reviews\/[^/]+$/.test(path)) return Response.json({ id: path.split('/').at(-1), status: window.worked ? 'completed' : 'running', progress: 40 })
  if (path.endsWith('mask-follow/artifact')) return Response.json({ startFrame: 0, endFrame: 90, observations: 30, seen: 25, cuts: [], ...(query.has('noface') ? { reason: 'more-than-one' }
    : { part: { id: 'rosto', type: 'ellipse', values: { feather: .06 }, keys: { x: [0, 60].map(frame => ({ frame, value: .3 + frame / 200, curve: 'linear' })) }, unseen: [{ startFrame: 20, endFrame: 32, reason: 'person-lost' }] } }) })
  if (query.has('video') && path.includes('/color/frame?frame=30')) await new Promise<void>(done => { window.endPicture = done })
  // `?still=` names the frame that only comes when the test says so.
  if (query.has('still') && path.includes(`/color/frame?frame=${query.get('still')}`)) await new Promise<void>(done => { window.endStill = done })
  if (path.includes('/color/frame')) return new Response(await picture)
  if (path.includes('/color/source')) return Response.json({ source: { transfer: query.has('log') ? null : 'bt709' }, layers: query.has('log') ? [logLayer('s-log3')] : [], logLayers: ['s-log3', 'v-log'].map(logLayer),
    hint: query.has('log') ? { type: 'log', certain: false, reason: 'A câmera é Sony.', profiles: ['s-log3'] } : null })
  const measure = /\/color\/(auto|match|skin)$/.exec(path)
  if (measure) return measured(measure[1], JSON.parse(init!.body as string) as Asking, init!.signal!)
  if (path.includes('/color/notices')) return Response.json({ conversions: [], export: [], video: (JSON.parse(init!.body as string) as Grade).grain?.enabled ? [{ layerId: null, code: 'grain-size', message: 'O arquivo cresce.' }] : [] })
  return Response.json([])
}

function Page() {
  const [batch, setBatch] = useState<Operation[]>([])
  // As the fields of Edição that keep a number and not what was typed (ClipEditor.tsx).
  const [kept, setKept] = useState(0)
  return <EditingShell><label>Outro número da Edição<input id="other" type="number" step="any" /></label>
    <label>Número guardado<input id="kept" type="number" step="any" value={kept} onChange={event => setKept(Number(event.target.value))} /></label><output id="number">{kept}</output>
    <SequenceColorSection path="/projects/p/sequence" revisionId="r" document={document_} capabilities={capabilities} batch={batch} most={50} disabled={false}
    // With `?saving` the server answers when the test says so.
    onSave={async operations => { window.saved.push(operations); return query.has('saving') ? new Promise(done => { window.endSave = done }) : null }} onStage={operations => setBatch([...batch, ...operations])} /></EditingShell>
}
createRoot(document.getElementById('root')!).render(<Page />)
document.fonts.ready.then(() => { document.querySelector('details')!.open = true; window.ready = true })
