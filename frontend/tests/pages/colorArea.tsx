/**
 * The area Cor alone, in the regions of the screen of Edição, with a server of make-believe: every request is written down in `window.asked` and answered by
 * colorServer.ts. The version, its history and the clock of the video are here, as simple as they can be; what the page does with keys, focus and clicks is what
 * matters (tests/colorArea.test.ts). `?styles`: the region of the styles is there too. `?busy`: something is on its way to the server until `window.endBusy()`.
 */
import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import EditingShell from '../../src/editing/EditingShell'
import ColorArea from '../../src/color/ColorArea'
import { ColourOnStage } from '../../src/color/colorOnStage'
import type { ColorClock } from '../../src/color/useColorDesk'
import type { Grade } from '../../src/color/sequenceColor'
import type { FinishCapabilities, Operation, SequenceDocument } from '../../src/sequence/base/sequenceAssembly'
import { StageColour } from '../../src/sequence/stage/stageColour'
import { isTyped } from '../../src/shared/isTyped'
import { navigate, subscribeLocation } from '../../src/shared/navigation'
import { grade } from './colorCapabilities'
import { colourAnswer, logLayer } from './colorServer'
import '../../src/index.css'
import '../../src/App.css'
import '../../src/Workspace.css'
import '../../src/sequence/tools/tools.css'
import '../../src/sequence/stage/stage.css'
import '../../src/editing/desk/desk.css'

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

declare global { interface Window {
  ready?: boolean; asked: { url: string; body: unknown }[]; saved: Operation[][]; questions: number; endBusy: () => void; leave: () => void; held: ColourOnStage; colourOf: (id: string) => Grade | undefined; unmount: () => void
  /** The video: at which frame it is, and whether it plays. */
  clock: { at: number; plays: boolean; go: (frame: number) => void }
  /** The colour of the edited video, which has no video here. */
  edited: StageColour
} }
window.asked = []
window.edited = new StageColour({ path: '/projects/p/sequence', revisionId: 'r0' }, grade, () => {}, () => {})
window.saved = []
window.questions = 0
// With `?video` a segment plays without a file: a frame of the screen is a frame of the video, and the next still picture waits for the test.
if (query.has('video')) {
  HTMLMediaElement.prototype.play = async () => {}
  HTMLVideoElement.prototype.requestVideoFrameCallback = done => requestAnimationFrame(at => done(at, { mediaTime: 1 } as VideoFrameCallbackMetadata))
  HTMLVideoElement.prototype.cancelVideoFrameCallback = id => cancelAnimationFrame(id)
  for (const [side, size] of [['videoWidth', 64], ['videoHeight', 36]] as const) Object.defineProperty(HTMLVideoElement.prototype, side, { value: size })
}
window.confirm = () => { window.questions++; return query.has('yes') }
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
  return await colourAnswer(path, init, window.asked) ?? Response.json([])
}
// The page is a file, and its address may only change after the «?».
const push = history.pushState.bind(history)
history.pushState = (state, unused, to) => { const { search, hash } = new URL(String(to), 'http://page'); push(state, unused, search + hash) }
window.leave = () => navigate('/library?left')

const listeners = new Set<() => void>()
window.clock = { at: Number(query.get('at') ?? 0), plays: false, go(frame) { this.at = frame; for (const listener of listeners) listener() } }
const clock: ColorClock = { frame: () => window.clock.at, playing: () => window.clock.plays, show: frame => { window.clock.go(frame); return true }, subscribe: onChange => { listeners.add(onChange); return () => { listeners.delete(onChange) } } }
const stage = window.held = new ColourOnStage()

function Page() {
  const [{ versions, at }, setHistory] = useState({ versions: [document_], at: 0 })
  const [selected, setSelected] = useState<string | null>(query.get('piece') ?? 'a')
  const [whole, setWhole] = useState(false)
  const [shown, setShown] = useState(true)
  const [busy, setBusy] = useState(query.has('busy'))
  const [docks, setDocks] = useState<Record<'styles' | 'adjust' | 'over' | 'bar', HTMLElement | null>>({ styles: null, adjust: null, over: null, bar: null })
  const [refs] = useState(() => Object.fromEntries((['styles', 'adjust', 'over', 'bar'] as const).map(name => [name, (element: HTMLElement | null) => setDocks(now => ({ ...now, [name]: element }))])) as Record<keyof typeof docks, (element: HTMLElement | null) => void>)
  // As the fields of Edição that keep a number and not what was typed (ClipEditor.tsx).
  const [kept, setKept] = useState(0)
  const hand = useRef<(() => void) | null>(null)
  const step = (by: number) => { hand.current?.(); setHistory(now => ({ ...now, at: Math.min(now.versions.length - 1, Math.max(0, now.at + by)) })) }
  window.colourOf = id => versions[at].assembly!.segments.find(({ input }) => input.id === id)?.videoFinish?.settings.grade
  window.endBusy = () => setBusy(false)
  useEffect(() => subscribeLocation(() => {}), [])
  useEffect(() => {
    const undo = (event: KeyboardEvent) => { if (!event.defaultPrevented && event.ctrlKey && event.key === 'z' && !isTyped(event.target as Element)) step(-1) }
    window.addEventListener('keydown', undo)
    return () => window.removeEventListener('keydown', undo)
  }, [])
  return <EditingShell><label>Outro número da Edição<input id="other" type="number" step="any" /></label>
    <label>Número guardado<input id="kept" type="number" step="any" value={kept} onChange={event => setKept(Number(event.target.value))} /></label><output id="number">{kept}</output>
    <div role="group" aria-label="Montagem">
      <button type="button" disabled={!at} onClick={() => step(-1)}>Desfazer</button><button type="button" disabled={at === versions.length - 1} onClick={() => step(1)}>Refazer</button>
      {document_.segments.map(({ id, startFrame }) => <button key={id} type="button" aria-pressed={selected === id} onClick={() => { setSelected(id); window.clock.go(startFrame) }}>Trecho {id}</button>)}
      <button type="button" onClick={() => setSelected(null)}>Nenhum trecho</button>
      <button type="button" onClick={() => setShown(!shown)}>Trocar de área</button>
      <button type="button" onClick={() => setHistory(({ versions: all }) => ({ versions: [...all, withoutSegment(all.at(-1)!, 'a')], at: all.length }))}>Apagar o trecho a</button>
    </div>
    <div className="editor-desk" style={{ height: 760 }}><div className="desk" data-area="color">
      {query.has('styles') && <section className="desk-color" ref={refs.styles} hidden={!shown} />}
      <section className="desk-stage"><div className="stage-edited"><div className="stage-screen"><canvas ref={paint} width={320} height={180} /><div className="stage-over" ref={refs.over} /></div><div className="stage-bar"><div className="stage-tools" ref={refs.bar} /></div></div></section>
      <aside className="desk-options" ref={refs.adjust} hidden={!shown} />
    </div></div>
    <ColorArea path="/projects/p/sequence" revisionId={`r${at}`} saved={versions[at]} document={versions[at]} batch={[]} most={50} ready={!busy} blocked="" capabilities={capabilities}
      selected={selected} wantsWhole={whole} onWhole={setWhole} clock={clock} playhead={() => clock.frame()} onLook={() => {}} shown={shown} stage={stage} docks={docks} onHold={settle => { hand.current = settle }}
      onSave={(steps, document) => { window.saved.push(steps); setHistory(now => ({ versions: [...now.versions.slice(0, now.at + 1), document!], at: now.at + 1 })); return '' }} />
  </EditingShell>
}
/** The edited video, as on the real screen. Without a picture there the browser draws the page 60 times a second instead of when it is asked, and every test waits for that. */
const paint = (canvas: HTMLCanvasElement | null) => canvas?.getContext('2d')?.fillRect(0, 0, 320, 180)
const withoutSegment = (document: SequenceDocument, gone: string): SequenceDocument => ({ ...document, segments: document.segments.filter(({ id }) => id !== gone), tracks: document.tracks.map(track => ({ ...track, items: track.items.filter(({ segmentId }) => segmentId !== gone) })),
  assembly: { ...document.assembly!, segments: document.assembly!.segments.filter(({ input }) => input.id !== gone) } })
const root = createRoot(document.getElementById('root')!)
root.render(<Page />)
window.unmount = () => root.unmount()
document.fonts.ready.then(() => { window.ready = true })
