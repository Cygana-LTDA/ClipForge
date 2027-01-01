/** The start page, to send a video, with a server of make-believe: it keeps the `requestId` of each upload and fails while `window.broken` (tests/projectImport.test.ts). */
import { createRoot } from 'react-dom/client'
import App from '../../src/App'
import '../../src/index.css'

declare global { interface Window { ready?: boolean; broken: boolean; sent: string[] } }
window.broken = true
window.sent = []
window.fetch = async (url, init) => {
  const path = String(url).replace(/^.*\/api/, '')
  if (path !== '/projects') return Response.json({ error: 'Fora deste teste.' }, { status: 503 })
  if (init?.method !== 'POST') return Response.json([])
  window.sent.push(String((init.body as FormData).get('requestId')))
  return window.broken ? Response.json({ code: 'internal_error', error: 'A API falhou.' }, { status: 500 }) : Response.json({ id: 'p', name: 'Gravação' })
}
createRoot(document.getElementById('root')!).render(<App view="projects" />)
document.fonts.ready.then(() => { window.ready = true })
