import assert from 'node:assert/strict'
import test from 'node:test'
import { MAX_STEPS, record, redo, seal, startHistory, undo } from '../src/animation/documentHistory.ts'

test('undoing everything gives back the bytes that were opened', () => {
  const opened = '{ "x":1.0 }'
  let history = record(record(startHistory(opened), 'b'), 'c')
  history = undo(undo(undo(history)))
  assert.equal(history.present, opened)
  assert.deepEqual(redo(redo(redo(history))).present, 'c')
})

test('one drag is one step, and the next one is another', () => {
  const handle = {}
  let history = startHistory('0')
  for (const text of ['1', '2', '3']) history = record(history, text, handle)
  assert.deepEqual(history.past, ['0'])
  history = record(seal(history), '4', handle)
  assert.deepEqual(history.past, ['0', '3'])
  assert.equal(undo(history).present, '3')
})

test('a drag that came back leaves no step, and a change drops what was undone', () => {
  const handle = {}
  assert.deepEqual(record(record(startHistory('0'), '1', handle), '0', handle).past, [])
  const undone = undo(record(startHistory('0'), '1'))
  assert.deepEqual(undone.future, ['1'])
  assert.deepEqual(record(undone, '2').future, [])
  assert.equal(record(undone, '0'), undone)
})

test('the steps kept have a limit', () => {
  let history = startHistory('start')
  for (let index = 0; index < MAX_STEPS + 5; index++) history = record(history, String(index))
  assert.equal(history.past.length, MAX_STEPS)
})
