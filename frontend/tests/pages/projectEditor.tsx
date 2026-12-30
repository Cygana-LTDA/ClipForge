/** The page of a project in Edição, with a server of make-believe: one cut, `?clip=` says its status, `?away` that nobody answers until `window.away` is false, and a render that `window.drawn` moves (tests/projectEditor.test.ts). */
import { createRoot } from 'react-dom/client'
import EditingShell from '../../src/editing/EditingShell'
import ProjectEditor from '../../src/editing/ProjectEditor'
import '../../src/index.css'
import '../../src/App.css'
import '../../src/Workspace.css'

const query = new URLSearchParams(location.search)
declare global { interface Window { ready?: boolean; away: boolean; listed: number; drawn: number; asked: { url: string; body: unknown }[] } }
window.drawn = 5
window.away = query.has('away')
window.listed = 0
// The page asks how the render goes every 1.2 s: here it does not wait.
const wait = window.setTimeout.bind(window)
window.setTimeout = ((act: () => void, delay = 0) => wait(act, Math.min(delay, 20))) as typeof window.setTimeout
window.asked = []
let status = query.get('clip') ?? 'queued'
const clip = (number: number) => ({ id: `c${number}`, sequenceNumber: number, title: 'Abertura', description: '', startSeconds: 0, endSeconds: 9, subtitlesEnabled: true, captionStyle: 'karaoke',
  captionStyleOptions: {}, status, hasOutput: false })
const job = () => ({ id: 'j', kind: 'render', status: 'running', progress: window.drawn })
const project = () => ({ id: 'p', name: 'Gravação', originalFileName: 'fonte.mp4', durationSeconds: 12.5125, width: 1920, height: 1080, fps: 30, videoCodec: 'h264', hasAudio: true, fileSizeBytes: 1,
  hasTranscript: false, clips: Array.from({ length: Number(query.get('clips') ?? 1) }, (_, index) => clip(index + 1)) })
window.fetch = async (url, init) => {
  if (window.away) throw new TypeError('Failed to fetch')
  const path = String(url).replace(/^.*\/api/, '')
  if (init?.method === 'POST') window.asked.push({ url: path, body: init.body ? JSON.parse(init.body as string) : null })
  if (path === '/projects/p') return Response.json(project())
  if (path === '/projects/p/jobs/active') return Response.json({ job: status === 'cancelled' ? null : job() })
  if (path === '/clips/c1/render') { status = 'queued'; return Response.json(job()) }
  if (path === '/jobs/j') return Response.json(job())
  if (path === '/projects/p/clips/batch') return Response.json({ clips: [{}], failures: [{}] })
  if (path === '/projects/p/clips') return Response.json(clip(9))
  // The sequence and the candidates are of other tests: here they only say that they did not open.
  return Response.json({ error: 'Fora deste teste.' }, { status: 503 })
}
createRoot(document.getElementById('root')!).render(<EditingShell><ProjectEditor projectId="p" onChanged={async () => { window.listed++ }} /></EditingShell>)
document.fonts.ready.then(() => { window.ready = true })
