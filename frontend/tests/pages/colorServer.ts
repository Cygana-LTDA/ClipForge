/**
 * The answers about colour of the server of make-believe: the numbers of the tables do not matter, and what the page does with them does. For the page of the
 * area Cor alone (colorArea.tsx) and for the one of the whole Edição (editingDesk.tsx). The address of the page says how it answers.
 */
import type { Grade } from '../../src/color/sequenceColor'

declare global { interface Window { stopped: number; endStill?: () => void; worked?: boolean; endPick?: () => void; endPicture?: () => void; endTable?: () => void; opens?: boolean } }
const query = new URLSearchParams(location.search)
window.stopped = 0
const table = new Float32Array(24).map((_, index) => (Math.floor(index / 3) >> index % 3) & 1)
const picture = (() => { const canvas = document.createElement('canvas'); [canvas.width, canvas.height] = [64, 36]; canvas.getContext('2d')!.fillRect(0, 0, 9, 9); return new Promise<Blob>(done => canvas.toBlob(blob => done(blob!))) })()
export const logLayer = (profile: string) => ({ id: 'log-para-video-comum', type: 'log', options: { profile } })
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
/** The styles that were saved: `?kept` has two, one of them without its file on this machine. */
const kept = !query.has('kept') ? [] : [{ id: 'meu', name: 'Meu azul', missingTables: [], grade: { version: 1, mathVersion: 1, layers: [{ id: 'frio', type: 'adjust', name: 'Frio', values: { temperature: -30 } }] } },
  { id: 'sem', name: 'Sem arquivo', missingTables: ['a'.repeat(64)], grade: { version: 1, mathVersion: 1, layers: [{ id: 't', type: 'lut', name: 'Filme X', options: { table: 'a'.repeat(64), role: 'creative' } }] } }]

/** Undefined for what is not about colour. `asked`: every request until now, with its body. */
export async function colourAnswer(path: string, init: RequestInit | undefined, asked: readonly { body: unknown }[]): Promise<Response | undefined> {
  if (path.includes('/color/table')) {
    const colour = JSON.parse(init!.body as string) as Grade
    // With `?slow` a table comes when the test says so.
    if (query.has('slow')) await new Promise<void>((done, fail) => { window.endTable = done; init!.signal?.addEventListener('abort', () => { window.stopped++; fail(init!.signal!.reason as Error) }) })
    // As the server says it: by the name of the layer, when it has one.
    const wrong = colour.layers.find(({ options, blend, input, mask, enabled }) => enabled !== false && options?.role === 'technical' && (blend || input || mask))
    if (wrong) return Response.json({ error: 'Do servidor.', refusal: { code: 'conversion-takes', layer: wrong.id, values: { what: 'blend' } } }, { status: 400 })
    if (colour.halation && colour.layers.some(({ input }) => input === 'base')) return Response.json({ error: 'Do servidor.', refusal: { code: 'base-under-halation', layer: colour.layers.find(({ input }) => input === 'base')!.id } }, { status: 400 })
    const layer = colour.layers.find(({ mask }) => mask)
    return new Response(table.slice().buffer, { headers: { 'X-Color-Table-Size': '2', ...(layer && { 'X-Color-Steps': JSON.stringify({ base: 0, steps: [{ tables: 1, fromBase: false, layer: layer.id, strength: 1 }] }) }), 'X-Color-Effects': (['halation', 'grain'] as const).filter(name => colour[name]?.enabled).join(',') } })
  }
  // The cut-out exists after its review ran, as in the server.
  if (path.includes('/color/mask')) return init!.body!.toString().includes('"person"') && !asked.some(({ body }) => (body as { mode?: string } | null)?.mode === 'person-mask')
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
  // With `?nopicture` the recording does not open until the test says so.
  if (query.has('nopicture') && !window.opens && path.includes('/color/frame')) return Response.json({ error: 'A gravação não abriu.' }, { status: 400 })
  if (path.includes('/color/frame')) return new Response(await picture)
  if (path.includes('/color/source')) return Response.json({ source: { transfer: query.has('log') ? null : 'bt709' }, layers: query.has('log') ? [logLayer('s-log3')] : [], logLayers: ['s-log3', 'v-log'].map(logLayer),
    hint: query.has('log') ? { type: 'log', certain: false, reason: 'A câmera é Sony.', profiles: ['s-log3'] } : null })
  const measure = /\/color\/(auto|match|skin)$/.exec(path)
  if (measure) return measured(measure[1], JSON.parse(init!.body as string) as Asking, init!.signal!)
  if (path.includes('/color/notices')) return Response.json({ conversions: [], export: [], video: (JSON.parse(init!.body as string) as Grade).grain?.enabled ? [{ layerId: null, code: 'grain-size', message: 'O arquivo cresce.' }] : [] })
  if (path.endsWith('/color/styles')) return Response.json(kept)
  if (path.endsWith('/color/luts')) return Response.json([])
}
