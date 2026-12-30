import assert from 'node:assert/strict'
import { test } from 'node:test'
import { ColourHand, wordsOf } from '../src/color/sequenceColorHand.ts'
import type { HandScreen } from '../src/color/sequenceColorHand.ts'
import type { Grade } from '../src/color/sequenceColor.ts'
import type { SequenceDocument } from '../src/sequence/base/sequenceAssembly.ts'

/** The colour while the hand is on it (docs/index.html#cor-tela), without a screen: when it is saved, and when it must not be. */
const light = (exposure: number): Grade => ({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', values: { exposure } }] })
const start: Grade = { version: 1, mathVersion: 1, layers: [] }
const versionOf = (...ids: string[]) => ({ segments: ids.map(id => ({ id })), assembly: { segments: ids.map(id => ({ input: { id } })) } }) as unknown as SequenceDocument

function screenOf() {
  const sent: string[][] = []
  const hand = new ColourHand()
  const screen: HandScreen = { scope: 'a', saved: null, start, document: versionOf('a', 'b'), batch: [], ready: true, read: async () => {},
    build: colours => colours.map(({ id, grade }) => ({ op: 'finish-video', segmentId: id!, settings: { grade } }) as never),
    send: steps => { sent.push(steps.map(step => { const { segmentId, settings } = step as unknown as { segmentId: string; settings: { grade: Grade | null } }; return `${segmentId} ${settings.grade?.layers[0]?.values?.exposure}` })); return '' } }
  const show = (change: Partial<HandScreen>) => { Object.assign(screen, change); hand.sync({ ...screen }) }
  show({})
  return { sent, hand, show, takes: (grade: Grade) => hand.answer(wordsOf(grade), null) }
}

test('letting go saves the last colour once, when the server took it, and a drag that came back saves nothing', () => {
  const { sent, hand, takes } = screenOf()
  for (const exposure of [1, 2, 3]) { hand.change(light(exposure), false); takes(light(exposure)) }
  hand.change(light(4), false)
  hand.release()
  // The answer about the colour before this one says nothing of it.
  takes(light(3))
  assert.deepEqual(sent, [])
  takes(light(4))
  assert.deepEqual(sent, [['a 4']])
  hand.change(light(5), false)
  hand.change(light(4), false)
  hand.release()
  takes(light(4))
  assert.deepEqual([sent.length, hand.read().held], [1, null])
})

test('Esc gives back what was there before the hand took the control, also when that is still waiting to be saved', () => {
  const { sent, hand, takes } = screenOf()
  hand.change(light(1), false)
  assert.equal(hand.giveBack(), true)
  assert.deepEqual([hand.read().held, hand.giveBack()], [null, false])
  hand.change(light(2), true)
  hand.change(light(3), false)
  hand.giveBack()
  takes(light(2))
  assert.deepEqual(sent, [['a 2']])
})

test('who asks to go on is told whether the colour is saved: nothing goes in front of the one that waits', () => {
  const { sent, hand, show } = screenOf()
  hand.change(light(1), false)
  // Saving goes by the way of every change, which asks the hand again.
  const send = (steps: never[]) => { sent.push([`${steps.length} ${hand.settle()}`]); return '' }
  show({ send })
  assert.deepEqual([hand.settle(), sent], [true, [['1 true']]])
  show({ ready: false })
  hand.change(light(2), true)
  // It stays on the screen meanwhile, and goes without the answer of the preview.
  assert.deepEqual([hand.settle(), hand.read().held], [false, light(2)])
  show({ ready: true })
  assert.deepEqual([hand.settle(), hand.read().held, sent.length], [true, null, 2])
})

test('undoing takes away the colour that still waits, which is never saved, and with nothing waiting it is of a version', () => {
  const { sent, hand, show } = screenOf()
  show({ ready: false })
  hand.change(light(1), true)
  // The second one is over the first, and gives it back.
  hand.change(light(2), false)
  assert.deepEqual([hand.takeBack(), hand.read().held], [true, light(1)])
  assert.deepEqual([hand.takeBack(), hand.read().held], [true, null])
  show({ ready: true })
  assert.deepEqual([hand.takeBack(), sent], [false, []])
  hand.change(light(3), false)
  assert.deepEqual([hand.takeBack(), sent], [false, [['a 3']]])
})

test('a colour that waits for another segment goes before the one of the hand', () => {
  const { sent, hand, show } = screenOf()
  show({ ready: false })
  hand.change(light(1), true)
  show({ scope: 'b' })
  hand.change(light(2), true)
  hand.settle()
  show({ ready: true })
  assert.deepEqual(sent, [['a 1'], ['b 2']])
})

test('a refused colour is never saved, by letting go or by leaving, and an undo does not leave it in front', () => {
  const refusal = new Error('não')
  for (const leave of ['release', 'settle', 'undo'] as const) {
    const { sent, hand, show } = screenOf()
    hand.change(light(9), false)
    hand.answer(wordsOf(light(9)), refusal)
    if (leave === 'undo') show({ saved: light(1), start: light(1) }); else hand[leave]()
    assert.deepEqual([sent, Boolean(hand.read().held)], [[], leave === 'release'], leave)
  }
})

test('who chooses another segment, or leaves, before the answer has the colour saved where it was made', () => {
  const { sent, hand, show } = screenOf()
  hand.change(light(1), false)
  show({ scope: 'b' })
  hand.change(light(2), false)
  hand.settle()
  assert.deepEqual([sent, hand.read().held], [[['a 1'], ['b 2']], null])
})

test('while the finishing may still change nothing is saved, and then everything goes in the order it was made', async () => {
  const { sent, hand, show, takes } = screenOf()
  show({ ready: false })
  // The server already took it: it waits only for the screen, and then goes once.
  hand.change(light(3), true)
  takes(light(3))
  assert.deepEqual(sent, [])
  show({ ready: true })
  show({})
  assert.deepEqual(sent.splice(0), [['a 3']])
  show({ ready: false })
  hand.change(light(1), true)
  const many = hand.many([{ id: 'a', grade: light(2) }, { id: 'b', grade: light(2) }])
  assert.deepEqual(sent, [])
  show({ ready: true })
  assert.deepEqual([await many, sent], ['', [['a 1'], ['a 2', 'b 2']]])
})

test('a segment that is gone takes the colour in the hand along, and refuses the one that was accepted for it', async () => {
  const { sent, hand, show } = screenOf()
  show({ ready: false })
  hand.change(light(1), true)
  show({ document: versionOf('b'), scope: 'b' })
  assert.equal(hand.read().held, null)
  show({ ready: true })
  assert.match(await hand.many([{ id: 'a', grade: light(2) }]), /não está mais na montagem/)
  assert.deepEqual(sent, [])
})
