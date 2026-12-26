import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { rm } from 'node:fs/promises'
import { homedir, tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import react from '@vitejs/plugin-react'
import { build } from 'vite'

/** The browser with a fixed version that the animation also uses. Empty when it is not installed. */
const installed = join(homedir(), '.cache', 'clipforge', 'chrome-headless-shell', 'browser.json')
export const browser = process.env.CHROME_PATH ?? (existsSync(installed) ? (JSON.parse(readFileSync(installed, 'utf8')) as { executable: { path: string } }).executable.path : '')

type Answer = { result?: { value?: unknown }; exceptionDetails?: { exception?: { description?: string }; text: string } }

/**
 * A page with one component, in a real browser, driven by real keys and a real mouse: what the browser itself does with Esc and with the focus is
 * exactly what no imitation of the page knows. `entry` is a module of tests/pages, built as the app is.
 */
export async function openPage(entry: string, { width = 1366, height = 768, lang = 'pt-BR' } = {}) {
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-page-'))
  const root = fileURLToPath(new URL('../..', import.meta.url))
  const built = await build({
    root, configFile: false, logLevel: 'silent', plugins: [react()], define: { 'process.env.NODE_ENV': '"production"' },
    build: { write: false, minify: false, cssMinify: false, rollupOptions: { input: join(root, 'tests', 'pages', entry), output: { format: 'iife' } } },
  })
  const files = (Array.isArray(built) ? built : [built]).flatMap(result => ('output' in result ? result.output : []))
  const code = files.flatMap(file => (file.type === 'chunk' ? [file.code] : [])).join('\n')
  const css = files.flatMap(file => (file.type === 'asset' && file.fileName.endsWith('.css') ? [String(file.source)] : [])).join('\n')
  writeFileSync(join(folder, 'page.js'), code)
  writeFileSync(join(folder, 'page.css'), css)
  writeFileSync(join(folder, 'page.html'), '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><link rel="stylesheet" href="page.css"><div id="root"></div><script src="page.js"></script></html>')

  const child = spawn(browser, ['--headless', '--remote-debugging-port=0', `--user-data-dir=${join(folder, 'profile')}`, `--window-size=${width},${height}`, `--lang=${lang}`,
    '--disable-gpu', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] })
  const gone = new Promise<void>(resolve => child.once('exit', () => resolve()))
  let text = ''
  const address = await new Promise<string>((resolve, reject) => {
    child.stderr.on('data', (part: Buffer) => {
      text += part
      const found = /DevTools listening on (ws:\S+)/.exec(text)
      if (found) resolve(found[1])
    })
    child.once('exit', () => reject(new Error(`O navegador fechou: ${text}`)))
  })
  const targets = await (await fetch(`http://${new URL(address).host}/json/list`)).json() as { type: string; webSocketDebuggerUrl: string }[]
  const socket = new WebSocket(targets.find(target => target.type === 'page')!.webSocketDebuggerUrl)
  await new Promise(resolve => socket.addEventListener('open', resolve, { once: true }))
  const waiting = new Map<number, { resolve: (value: Answer) => void; reject: (error: Error) => void }>()
  let last = 0
  socket.addEventListener('message', event => {
    const { id, result, error } = JSON.parse(String(event.data)) as { id?: number; result: Answer; error?: { message: string } }
    const asked = id === undefined ? undefined : waiting.get(id)
    if (!asked) return
    waiting.delete(id!)
    if (error) asked.reject(new Error(error.message))
    else asked.resolve(result)
  })
  const send = (method: string, params: object = {}) => new Promise<Answer>((resolve, reject) => {
    waiting.set(++last, { resolve, reject })
    socket.send(JSON.stringify({ id: last, method, params }))
  })

  /** The value of an expression in the page, once it is one. */
  async function evaluate<T>(expression: string): Promise<T> {
    const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text)
    return result?.value as T
  }
  /** Until the page has drawn what the last act caused. */
  const settle = () => evaluate('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done))))')
  async function until(expression: string) {
    const answer = await evaluate<boolean>(`new Promise(done => { const end = performance.now() + 2000
      const look = () => { const now = ${expression}; if (now || performance.now() > end) done(Boolean(now)); else requestAnimationFrame(look) }; look() })`)
    if (!answer) throw new Error(`Não aconteceu na página: ${expression}`)
  }
  const codes: Record<string, number> = { Escape: 27, Delete: 46, Enter: 13, Tab: 9, ArrowUp: 38, ArrowRight: 39 }
  async function key(name: string, { ctrl = false, shift = false } = {}) {
    const press = { key: name, code: name.length === 1 ? `Key${name.toUpperCase()}` : name, windowsVirtualKeyCode: codes[name] ?? name.toUpperCase().charCodeAt(0), modifiers: (ctrl ? 2 : 0) + (shift ? 8 : 0) }
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...press })
    await send('Input.dispatchKeyEvent', { type: 'keyUp', ...press })
    await settle()
  }
  const mouse = (type: string, x: number, y: number, held = false) => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !held ? 'none' : 'left', buttons: held ? 1 : 0, clickCount: 1 })
  /** A drag through some places of the page, in pixels: the hand stops at each one. */
  async function drag(places: { x: number; y: number }[]) {
    await mouse('mouseMoved', places[0].x, places[0].y)
    await mouse('mousePressed', places[0].x, places[0].y, true)
    await settle()
    for (const { x, y } of places.slice(1)) { await mouse('mouseMoved', x, y, true); await settle() }
    const { x, y } = places.at(-1)!
    await mouse('mouseReleased', x, y)
    await settle()
  }
  /** Where an element is, once it stops there: an answer that arrives puts lines above it, and the click would fall on what took its place. */
  const middle = (selector: string) => evaluate<{ x: number; y: number }>(`new Promise((done, fail) => { let last = ''
    const look = () => { try { const all = ${selector}
      all.scrollIntoView({ block: 'nearest' }); const { left, top, width, height } = all.getBoundingClientRect(); const now = [left, top, width, height].join()
      if (now === last) done({ x: left + width / 2, y: top + height / 2 }); else { last = now; requestAnimationFrame(look) } } catch (error) { fail(error) } }; look() })`)
  return {
    evaluate, settle, until, key, drag, middle,
    /** `element`: an expression of the page that gives an element. */
    async click(element: string) {
      const { x, y } = await middle(element)
      await mouse('mouseMoved', x, y)
      await mouse('mousePressed', x, y, true)
      await mouse('mouseReleased', x, y)
      await settle()
    },
    /** As fingers do it, one key at a time: what a field refuses, or does at each letter, is part of the test. */
    write: async (words: string) => {
      for (const letter of words) for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: letter, ...(type === 'keyDown' && { text: letter }) })
      await settle()
    },
    /** Another size for the window, or none for the one it opened with. */
    resize: async (size?: { width: number; height: number }) => {
      await (size ? send('Emulation.setDeviceMetricsOverride', { ...size, deviceScaleFactor: 1, mobile: false }) : send('Emulation.clearDeviceMetricsOverride'))
      await settle()
    },
    type: async (words: string) => { await send('Input.insertText', { text: words }); await settle() },
    async open(query = '') {
      await send('Page.navigate', { url: `${pathToFileURL(join(folder, 'page.html')).href}${query}` })
      await until('document.readyState === "complete" && window.ready === true')
    },
    async close() {
      socket.close()
      child.kill()
      await gone
      // The helpers of the browser let go of the profile a moment later. `rmSync` of Node 26 gives up at the first refusal on Windows, whatever the retries.
      await rm(folder, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 })
    },
  }
}
