import assert from 'node:assert/strict'
import { test } from 'node:test'
import { ColourTables } from '../src/color/colorTables.ts'
import type { ColorTable } from '../src/color/sequenceColorLive.ts'

/** What the picture, the cards and the edited video share when they ask for tables (docs/index.html#cor-tela). Each request ends when the test says so. */
function server() {
  const asked: string[] = []
  const gone: string[] = []
  const ends = new Map<string, () => void>()
  const tables = new ColourTables((text, clock, signal, draft) => new Promise<ColorTable[]>((done, fail) => {
    const name = `${text}${clock || ''}${draft ? ' menor' : ''}`
    asked.push(name)
    ends.set(name, () => done([{ size: 2, values: new Float32Array(24) }]))
    signal.addEventListener('abort', () => { gone.push(name); fail(signal.reason as Error) })
  }))
  const settle = () => new Promise(done => setTimeout(done))
  return { tables, asked, gone, settle, end: async (name: string) => { ends.get(name)!(); await settle() } }
}
const stays = () => new AbortController().signal

test('the same table is asked for once, whoever wants it, and is given up only when nobody waits', async () => {
  const { tables, asked, gone, end } = server()
  const [picture, cards, video] = [tables.keeper(), tables.keeper(undefined, true), tables.keeper()]
  const [one, other] = [new AbortController(), new AbortController()]
  const waits = [picture.get('log', 0, one.signal), cards.get('log', 0, stays())]
  one.abort()
  await assert.rejects(waits[0], { name: 'AbortError' })
  assert.deepEqual([asked, gone], [['log'], []])
  await end('log')
  // One that came late has it from the keeper of another, as the same arrays.
  assert.equal(await video.get('log', 0, stays()), await waits[1])
  const last = video.get('sepia', 0, other.signal)
  other.abort()
  await assert.rejects(last)
  // Given up: whoever comes now asks for it again.
  void picture.get('sepia', 0, stays())
  assert.deepEqual([asked, gone], [['log', 'sepia', 'sepia'], ['sepia']])
})

test('the cards have two requests at a time on the server, and what the hand asks for never waits', async () => {
  const { tables, asked, end } = server()
  const [picture, cards] = [tables.keeper(), tables.keeper(undefined, true)]
  const left = new AbortController()
  for (const style of ['a', 'b', 'c', 'd']) void cards.get(style, 0, stays())
  const unseen = cards.get('e', 0, left.signal)
  left.abort()
  await assert.rejects(unseen)
  assert.deepEqual(asked, ['a', 'b'])
  void picture.draft('log', 0, stays())
  // It was waiting its turn for a card.
  void picture.get('d', 0, stays())
  assert.deepEqual(asked, ['a', 'b', 'log menor', 'd'])
  await end('a')
  await end('b')
  assert.equal(asked.length, 4)
  await end('d')
  assert.deepEqual(asked.slice(4), ['c'])
  await end('log menor')
  await end('c')
  assert.equal(asked.length, 5)
})
