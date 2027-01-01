/** The start page, to send a video, with a server of make-believe: it keeps the `requestId` of each upload, makes one project for each, and its answer is lost while `window.broken` (tests/projectImport.test.ts). */
import { createRoot } from 'react-dom/client'
import App from '../../src/App'
import '../../src/index.css'

declare global { interface Window { ready?: boolean; broken: boolean; sent: string[] } }
window.broken = true
window.sent = []
const made = new Map<string, string>()
window.fetch = async (url, init) => {
  const path = String(url).replace(/^.*\/api/, '')
  if (path !== '/projects') return Response.json({ error: 'Fora deste teste.' }, { status: 503 })
  if (init?.method !== 'POST') return Response.json([])
  const form = init.body as FormData, id = String(form.get('requestId'))
  window.sent.push(id)
  const known = made.get(id)
  if (!known) made.set(id, String(form.get('name')))
  return window.broken ? Response.json({ code: 'internal_error', error: 'A API falhou.' }, { status: 500 }) : Response.json({ id, name: made.get(id) }, { status: known === undefined ? 201 : 200 })
}
createRoot(document.getElementById('root')!).render(<App view="projects" />)
document.fonts.ready.then(() => { window.ready = true })
