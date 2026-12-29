import assert from 'node:assert/strict'
import test, { beforeEach, mock } from 'node:test'
import { ActivitySession, setActivityEnabled } from '../src/shared/activitySession.ts'
import { captionsInside, savedCommands, startingAt } from '../src/clip/clipEdits.ts'
import type { CaptionCue, EditDocument } from '../src/clip/clipEdits.ts'

type Sent = { url: string; keepalive: boolean; body: { surface: string; sessionId: string; projectId: string; events: { sequence: number; at: string; kind: string; command?: string; revisionId?: string }[] } }
let sent: Sent[]
let answers: (number | Error)[]
let leave: () => void
let tick: () => void
const browser = { webdriver: false }
const start = Date.parse('2026-12-22T10:00:00Z')

beforeEach(() => {
  sent = []
  answers = []
  browser.webdriver = false
  const stored = new Map<string, string>()
  const define = (name: string, value: unknown) => Object.defineProperty(globalThis, name, { value, configurable: true, writable: true })
  define('localStorage', { getItem: (key: string) => stored.get(key) ?? null, setItem: (key: string, value: string) => { stored.set(key, value) } })
  define('navigator', browser)
  define('window', {
    setInterval: (run: () => void) => { tick = run },
    addEventListener: (name: string, run: () => void) => { assert.equal(name, 'pagehide'); leave = run },
  })
  define('fetch', async (url: string, options: { body: string; keepalive: boolean }) => {
    sent.push({ url, keepalive: options.keepalive, body: JSON.parse(options.body) })
    const answer = answers.shift() ?? 200
    if (answer instanceof Error) throw answer
    return new Response('{}', { status: answer })
  })
  mock.timers.reset()
  mock.timers.enable({ apis: ['Date'], now: start })
})

const open = () => new ActivitySession('http://api.test/api', 'clip', 'project')
const sequences = (batch: Sent) => batch.body.events.map(event => event.sequence)

test('a person at work is one event every five seconds, and every command is kept', async () => {
  const session = open()
  session.record('interaction', 'rev-1')
  mock.timers.tick(4_999)
  session.record('interaction', 'rev-1')
  session.record('command', 'rev-1', 'clip-cut')
  session.record('refusal', null, 'save-version')
  mock.timers.tick(1)
  session.record('interaction', 'rev-2')
  mock.timers.setTime(start - 3_600_000) // the clock was set back
  session.record('interaction', 'rev-2')
  await session.flush()

  assert.equal(sent.length, 1)
  assert.equal(sent[0].url, 'http://api.test/api/editor-activity/events')
  const { sessionId, events, ...rest } = sent[0].body
  assert.match(sessionId, /^[0-9a-f-]{36}$/)
  assert.deepEqual(rest, { contract: 'clipforge.editor-activity-events', version: 1, surface: 'clip', projectId: 'project' })
  assert.deepEqual(events, [
    { sequence: 0, at: '2026-12-22T10:00:00.000Z', kind: 'interaction', revisionId: 'rev-1' },
    { sequence: 1, at: '2026-12-22T10:00:04.999Z', kind: 'command', command: 'clip-cut', revisionId: 'rev-1' },
    { sequence: 2, at: '2026-12-22T10:00:04.999Z', kind: 'refusal', command: 'save-version' },
    { sequence: 3, at: '2026-12-22T10:00:05.000Z', kind: 'interaction', revisionId: 'rev-2' },
    { sequence: 4, at: '2026-12-22T09:00:00.000Z', kind: 'interaction', revisionId: 'rev-2' },
  ])
})

test('nothing is recorded with the preference off or in an automated browser', async () => {
  const session = open()
  setActivityEnabled(false)
  session.record('command', null, 'clip-cut')
  setActivityEnabled(true)
  browser.webdriver = true
  session.record('command', null, 'clip-cut')
  await session.flush()
  assert.equal(sent.length, 0)

  browser.webdriver = false
  session.record('command', null, 'clip-cut')
  await session.flush()
  assert.deepEqual(sent.map(sequences), [[0]])
})

test('a batch without an answer is sent again as it was, and a refused one is dropped', async () => {
  const session = open()
  session.record('command', null, 'clip-cut')
  for (const answer of [503, 429, 408, new TypeError('offline')]) {
    answers = [answer]
    await session.flush()
  }
  session.record('command', null, 'clip-audio')
  await session.flush()
  assert.deepEqual(sent.map(sequences), [[0], [0], [0], [0], [0, 1]])
  assert.deepEqual(sent[4].body.events[0], sent[0].body.events[0])

  const warn = mock.method(console, 'warn', () => {})
  answers = [400]
  session.record('command', null, 'undo')
  await session.flush()
  assert.equal(warn.mock.callCount(), 1)
  warn.mock.restore()
  await session.flush()
  assert.equal(sent.length, 6)
})

test('a long queue leaves in batches, overlapping flushes share one send and the oldest events go first when it overflows', async () => {
  const session = open()
  for (let index = 0; index < 5_010; index++) session.record('command', null, 'clip-cut')
  tick()
  await session.flush()
  assert.equal(sent.length, 17)
  assert.ok(sent.every(batch => batch.body.events.length <= 300))
  assert.deepEqual(sent.flatMap(sequences), Array.from({ length: 5_000 }, (_, index) => index + 10))
})

test('leaving the page sends one last batch that outlives it', async () => {
  const session = open()
  for (let index = 0; index < 301; index++) session.record('command', null, 'clip-cut')
  leave()
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(sent.length, 1)
  assert.equal(sent[0].keepalive, true)
  assert.equal(sent[0].body.events.length, 300)
})

test('a saved cut is named by the parts that changed', () => {
  const before: EditDocument = {
    schemaVersion: 1, startSeconds: 1, endSeconds: 9,
    layout: { scale: 1, positionX: 0, positionY: 0, cropX: 0, cropY: 0, cropWidth: 1, cropHeight: 1 },
    audio: { volume: 1, fadeInSeconds: 0, fadeOutSeconds: 0 },
    captions: { enabled: true, style: 'karaoke', cues: [{ id: 'a', startSeconds: 0, endSeconds: 1, text: 'oi' }] },
  }
  assert.deepEqual(savedCommands(before, structuredClone(before)), ['save-version'])
  assert.deepEqual(savedCommands(before, { ...before, endSeconds: 8 }), ['clip-cut'])
  assert.deepEqual(savedCommands(before, {
    ...before, startSeconds: 2, layout: { ...before.layout, scale: 2 }, audio: { ...before.audio, volume: 0 },
    captions: { ...before.captions, cues: [] },
  }), ['clip-cut', 'clip-layout', 'clip-audio', 'clip-captions'])
  // The captions follow the speech when the cut starts somewhere else, and that is still only the cut.
  const said = { ...before, captions: { ...before.captions, cues: [['a', 0, 1], ['b', 2.5, 4], ['c', 7, 8]].map(([id, startSeconds, endSeconds]) => ({ id, startSeconds, endSeconds, text: 'oi' }) as CaptionCue) } }
  const later = startingAt(startingAt(said, 0), 4)
  assert.deepEqual(captionsInside({ ...later, endSeconds: 8.5 }).map(({ id, startSeconds, endSeconds }) => [id, startSeconds, endSeconds]), [['b', 0, 1], ['c', 4, 4.5]])
  assert.deepEqual(savedCommands(said, later), ['clip-cut'])
  assert.deepEqual(startingAt(later, 1), said)
})
