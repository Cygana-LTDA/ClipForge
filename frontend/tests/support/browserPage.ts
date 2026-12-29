import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { rm } from 'node:fs/promises'
import { homedir, tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { pageBundle } from './pageBundle.ts'

/** The browser with a fixed version that the animation also uses. Empty when it is not installed. */
const installed = join(homedir(), '.cache', 'clipforge', 'chrome-headless-shell', 'browser.json')
export const browser = process.env.CHROME_PATH ?? (existsSync(installed) ? (JSON.parse(readFileSync(installed, 'utf8')) as { executable: { path: string } }).executable.path : '')

type Answer = { result?: { value?: unknown }; exceptionDetails?: { exception?: { description?: string }; text: string } }

/** What a page waits for something before it says that it did not happen. Only a test that fails takes this long: a page is ten times slower on a full machine, and that is not a failure. */
const patience = 15_000

/** What the browser waits before it is taken for stuck. The page gives up before that, and says what did not happen. */
const silence = 2 * patience
async function inTime<T>(work: Promise<T>, what: () => string, limit = silence): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    return await Promise.race([work, new Promise<never>((_, reject) => { timer = setTimeout(() => reject(new Error(`${what()} (esperei ${limit / 1000} s).`)), limit) })])
  } finally { clearTimeout(timer) }
}

/**
 * A page with one component, in a real browser, driven by real keys and a real mouse: what the browser itself does with Esc and with the focus is
 * exactly what no imitation of the page knows. `entry` is a module of tests/pages, built as the app is.
 */
export async function openPage(entry: string, { width = 1366, height = 768, lang = 'pt-BR' } = {}) {
  const { code, css } = await pageBundle(entry)
  const folder = mkdtempSync(join(tmpdir(), 'clipforge-page-'))
  writeFileSync(join(folder, 'page.js'), code)
  writeFileSync(join(folder, 'page.css'), css)
  writeFileSync(join(folder, 'page.html'), '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><link rel="stylesheet" href="page.css"><div id="root"></div><script src="page.js"></script></html>')

  // Without a limit of frames, waiting for the page to draw takes what the drawing takes, and not the next sixtieth of a second: the 48 tests of the colour panel went from 21 s to 10.
  const child = spawn(browser, ['--headless', '--remote-debugging-port=0', `--user-data-dir=${join(folder, 'profile')}`, `--window-size=${width},${height}`, `--lang=${lang}`,
    '--disable-gpu', '--disable-frame-rate-limit', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] })
  const gone = new Promise<void>(resolve => child.once('exit', () => resolve()))
  let text = ''
  const address = await inTime(new Promise<string>((resolve, reject) => {
    child.stderr.on('data', (part: Buffer) => {
      text += part
      const found = /DevTools listening on (ws:\S+)/.exec(text)
      if (found) resolve(found[1])
    })
    child.once('exit', () => reject(new Error(`O navegador fechou: ${text}`)))
  }), () => `O navegador abriu e não disse o endereço dele. ${text}`)
  const targets = await (await fetch(`http://${new URL(address).host}/json/list`, { signal: AbortSignal.timeout(silence) })).json() as { type: string; webSocketDebuggerUrl: string }[]
  const socket = new WebSocket(targets.find(target => target.type === 'page')!.webSocketDebuggerUrl)
  await inTime(new Promise(resolve => socket.addEventListener('open', resolve, { once: true })), () => 'O navegador não aceitou a conversa com o teste')
  const waiting = new Map<number, { resolve: (value: Answer) => void; reject: (error: Error) => void }>()
  let last = 0
  /** Why there will be no more answers. */
  let over = ''
  function finish(why: string) {
    over ||= why
    for (const { reject } of waiting.values()) reject(new Error(over))
    waiting.clear()
  }
  socket.addEventListener('close', () => finish('O navegador fechou no meio do teste.'))
  socket.addEventListener('message', event => {
    const { id, result, error, method } = JSON.parse(String(event.data)) as { id?: number; result: Answer; error?: { message: string }; method?: string }
    // With the machine out of memory the page falls and the browser stays, without ever answering.
    if (method === 'Inspector.targetCrashed') { finish('A página caiu no meio do teste. Costuma ser falta de memória.'); return }
    // «Sair da página?», when a test leaves one with something not saved. The browser of the animation goes on by itself; the installed Chrome waits for somebody.
    if (method === 'Page.javascriptDialogOpening') { void send('Page.handleJavaScriptDialog', { accept: true }).catch(() => {}); return }
    const asked = id === undefined ? undefined : waiting.get(id)
    if (!asked) return
    waiting.delete(id!)
    if (error) asked.reject(new Error(error.message))
    else asked.resolve(result)
  })
  const send = (method: string, params: object = {}) => inTime(new Promise<Answer>((resolve, reject) => {
    if (over) { reject(new Error(over)); return }
    waiting.set(++last, { resolve, reject })
    socket.send(JSON.stringify({ id: last, method, params }))
  }), () => `O navegador não respondeu a ${method}: ${JSON.stringify(params).slice(0, 300)}`)
  await Promise.all([send('Inspector.enable'), send('Page.enable')])

  /** The value of an expression in the page, once it is one. */
  async function evaluate<T>(expression: string): Promise<T> {
    const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text)
    return result?.value as T
  }
  /** Until the page has drawn what the last act caused. */
  const settle = () => evaluate('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done))))')
  async function until(expression: string) {
    const answer = await evaluate<boolean>(`new Promise((done, fail) => { const end = performance.now() + ${patience}
      const look = () => { let now, late = performance.now() > end
        // An element that the expression reads may not be there yet.
        try { now = ${expression} } catch (error) { if (late) return fail(error) }
        if (now || late) done(Boolean(now)); else requestAnimationFrame(look) }; look() })`)
    if (!answer) throw new Error(`Não aconteceu na página: ${expression}`)
    // What one part of the page shows reaches the others in its next drawing.
    await settle()
  }
  const codes: Record<string, number> = { Escape: 27, Delete: 46, Backspace: 8, Home: 36, Enter: 13, Tab: 9, ArrowUp: 38, ArrowRight: 39, ArrowLeft: 37 }
  async function key(name: string, { ctrl = false, shift = false, alt = false } = {}) {
    const press = { key: name, code: name.length === 1 ? `Key${name.toUpperCase()}` : name, windowsVirtualKeyCode: codes[name] ?? name.toUpperCase().charCodeAt(0), modifiers: (alt ? 1 : 0) + (ctrl ? 2 : 0) + (shift ? 8 : 0) }
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...press })
    await send('Input.dispatchKeyEvent', { type: 'keyUp', ...press })
    await settle()
  }
  const mouse = (type: string, x: number, y: number, held = false, button = 'left') => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !held ? 'none' : button, buttons: held ? button === 'right' ? 2 : 1 : 0, clickCount: 1 })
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
  /** A drag in parts, to see what is on the page while the button is down: `press`, any number of `carry`, and `letGo` where it is. */
  let hand = { x: 0, y: 0 }
  async function press({ x, y }: { x: number; y: number }) {
    hand = { x, y }
    await mouse('mouseMoved', x, y)
    await mouse('mousePressed', x, y, true)
    await settle()
  }
  async function carry({ x, y }: { x: number; y: number }) {
    // As a hand does it: through the middle, and not from one place to the other.
    await mouse('mouseMoved', (hand.x + x) / 2, (hand.y + y) / 2, true)
    await mouse('mouseMoved', x, y, true)
    hand = { x, y }
    await settle()
  }
  async function letGo() { await mouse('mouseReleased', hand.x, hand.y); await settle() }
  /** Where an element is, once it is there and stops: an answer that arrives puts lines above it, and the click would fall on what took its place. */
  const middle = (selector: string) => evaluate<{ x: number; y: number }>(`new Promise((done, fail) => { let last = ''; const end = performance.now() + ${patience}
    const look = () => { try { const all = ${selector}
      if (!all && performance.now() < end) return void requestAnimationFrame(look)
      all.scrollIntoView({ block: 'nearest' }); const { left, top, width, height } = all.getBoundingClientRect(); const now = [left, top, width, height].join()
      if (now === last) done({ x: left + width / 2, y: top + height / 2 }); else { last = now; requestAnimationFrame(look) } } catch (error) { fail(error) } }; look() })`)
  return {
    evaluate, settle, until, key, drag, middle, press, carry, letGo,
    /** `element`: an expression of the page that gives an element. */
    async click(element: string, button: 'left' | 'right' = 'left') {
      const { x, y } = await middle(element)
      await mouse('mouseMoved', x, y)
      await mouse('mousePressed', x, y, true, button)
      await mouse('mouseReleased', x, y, false, button)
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
      await inTime(gone, () => 'O navegador não fechou')
      // The helpers of the browser let go of the profile a moment later. `rmSync` of Node 26 gives up at the first refusal on Windows, whatever the retries.
      await rm(folder, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 })
    },
  }
}
